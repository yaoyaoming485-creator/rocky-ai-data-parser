"""B 站公开视频元数据与公开字幕(V3.3)。

边界:
    * 只用公开可访问的元数据与字幕接口;
    * 不绕过登录 / 验证码 / 访问控制, 不抓取受限制的媒体流;
    * **不使用截图 / OCR / 图像识别**获取战局;
    * UP 主身份以 uid 为准, 名字相近的不同 UP 主**绝不合并**;
    * 没有字幕时**不生成任何回合记录**, 也不猜测战局。
"""

from __future__ import annotations

import json
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMUNITY_DIR = os.path.join(ROOT, "data", "community")
VIDEO_FILE = os.path.join(COMMUNITY_DIR, "video_registry.jsonl")
SAMPLE_FILE = os.path.join(COMMUNITY_DIR, "battle_samples.jsonl")

VIEW_API = "https://api.bilibili.com/x/web-interface/view"
PLAYER_API = "https://api.bilibili.com/x/player/v2"
SEARCH_API = "https://api.bilibili.com/x/web-interface/search/type"

UNKNOWN = "UNKNOWN"


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@dataclass
class VideoMeta:
    """一个公开视频的元数据。"""

    video_id: str = ""
    bvid: str = ""
    cid: int = 0
    title: str = ""
    uploader: str = ""
    uploader_uid: str = UNKNOWN
    published_at: str = ""
    duration: int = 0
    url: str = ""
    game_version: str = UNKNOWN
    subtitle_available: bool = False
    collection_status: str = "unknown"
    identity_status: str = "unverified"
    note: str = ""
    collected_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @property
    def identity_key(self) -> str:
        """身份键: uid 优先。uid 未知时用 bvid, **不按名字合并**。"""
        if self.uploader_uid and self.uploader_uid != UNKNOWN:
            return "uid:" + str(self.uploader_uid)
        return "bvid:" + str(self.bvid)


class BilibiliClient:
    """公开接口客户端(限速 + 重试 + 超时)。"""

    def __init__(self, min_interval: float = 2.0, timeout: int = 20,
                 retries: int = 2, offline: bool = False):
        self.min_interval = float(min_interval)
        self.timeout = int(timeout)
        self.retries = int(retries)
        self.offline = bool(offline)
        self._last: Dict[str, float] = {}
        self._ctx = ssl.create_default_context()
        self.errors: List[Dict[str, Any]] = []

    def _throttle(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            wait = self.min_interval - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
        self._last[host] = time.time()

    def get_json(self, url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """请求公开 JSON 接口。失败抛 RuntimeError 并记录。"""
        if params:
            url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        host = urllib.parse.urlparse(url).netloc.lower()
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0 Safari/537.36",
                   "Referer": "https://www.bilibili.com/"}
        last_error = ""
        for attempt in range(self.retries + 1):
            self._throttle(host)
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=self.timeout, context=self._ctx) as resp:
                    raw = resp.read()
                return json.loads(raw.decode("utf-8", "replace"))
            except Exception as exc:
                last_error = "{}: {}".format(type(exc).__name__, exc)
            if attempt < self.retries:
                time.sleep(1.5 * (attempt + 1))
        self.errors.append({"url": url, "error": last_error, "at": _now()})
        raise RuntimeError("Bilibili 请求失败: {}: {}".format(url, last_error))

    # ---------- 视频元数据 ----------
    def fetch_video(self, bvid: str) -> VideoMeta:
        """取公开视频元数据。"""
        meta = VideoMeta(bvid=str(bvid), collected_at=_now())
        meta.url = "https://www.bilibili.com/video/" + str(bvid)
        try:
            data = self.get_json(VIEW_API, {"bvid": str(bvid)})
        except RuntimeError as exc:
            meta.collection_status = "unavailable"
            meta.note = str(exc)
            return meta
        if data.get("code") != 0:
            meta.collection_status = "error"
            meta.note = "接口返回 code={} message={}".format(data.get("code"), data.get("message"))
            return meta
        info = data.get("data") or {}
        meta.video_id = str(info.get("aid") or UNKNOWN)
        meta.cid = int(info.get("cid") or 0)
        meta.title = str(info.get("title") or "")
        meta.duration = int(info.get("duration") or 0)
        owner = info.get("owner") or {}
        meta.uploader = str(owner.get("name") or "")
        meta.uploader_uid = str(owner.get("mid") or UNKNOWN)
        pub = info.get("pubdate")
        if pub:
            meta.published_at = datetime.fromtimestamp(int(pub)).isoformat(timespec="seconds")
        meta.collection_status = "collected"
        meta.identity_status = "verified" if meta.uploader_uid != UNKNOWN else "unverified"
        return meta

    # ---------- 字幕 ----------
    def fetch_subtitles(self, bvid: str, cid: int) -> List[Dict[str, Any]]:
        """取公开字幕条目。没有字幕返回空列表(不是错误)。"""
        try:
            data = self.get_json(PLAYER_API, {"bvid": str(bvid), "cid": int(cid)})
        except RuntimeError:
            return []
        if data.get("code") != 0:
            return []
        info = data.get("data") or {}
        subtitles = ((info.get("subtitle") or {}).get("subtitles") or [])
        out: List[Dict[str, Any]] = []
        for sub in subtitles:
            url = sub.get("subtitle_url") or ""
            if url.startswith("//"):
                url = "https:" + url
            if not url:
                continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": self._ua()})
                with urllib.request.urlopen(req, timeout=self.timeout, context=self._ctx) as resp:
                    payload = json.loads(resp.read().decode("utf-8", "replace"))
            except Exception:
                continue
            for line in (payload.get("body") or []):
                out.append({"from": line.get("from"), "to": line.get("to"),
                            "content": str(line.get("content") or ""),
                            "location": line.get("location", 0)})
        return out

    @staticmethod
    def _ua() -> str:
        return "Mozilla/5.0 (Windows NT 10.0; Win64; x86_64) Chrome/126.0 Safari/537.36"


def format_timestamp(seconds: Any) -> str:
    """把字幕时间(秒)转成 HH:MM:SS。"""
    try:
        total = float(seconds)
    except (TypeError, ValueError):
        return UNKNOWN
    total = max(0.0, total)
    hours = int(total // 3600)
    minutes = int((total % 3600) // 60)
    secs = int(total % 60)
    return "{:02d}:{:02d}:{:02d}".format(hours, minutes, secs)


def build_battle_samples(video: VideoMeta, subtitle_lines: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """由公开字幕生成战斗样本。

    没有字幕 -> 返回空列表(不伪造回合记录)。
    每条样本只写字幕能支撑的字段, 其余一律 UNKNOWN。
    """
    if not subtitle_lines:
        return []
    samples: List[Dict[str, Any]] = []
    for index, line in enumerate(subtitle_lines):
        content = str(line.get("content") or "").strip()
        if not content:
            continue
        if line.get("from") is None or line.get("to") is None:
            # 没有时间证据的字幕行不生成回合样本(无法定位战局时点)。
            continue
        sample = {
            "battle_id": "{}_sample_{}".format(video.bvid, index),
            "video_id": video.bvid,
            "timestamp_start": format_timestamp(line.get("from")),
            "timestamp_end": format_timestamp(line.get("to")),
            "round_index": UNKNOWN,
            "self_active_spirit": UNKNOWN,
            "enemy_active_spirit": UNKNOWN,
            "self_action": UNKNOWN,
            "enemy_action": UNKNOWN,
            "skill_used": UNKNOWN,
            "switch_event": UNKNOWN,
            "turn_order": UNKNOWN,
            "observed_status": UNKNOWN,
            "weather": UNKNOWN,
            "hp_change": UNKNOWN,
            "pp_change": UNKNOWN,
            "battle_result": UNKNOWN,
            "tactical_tags": [],
            "evidence_note": "字幕原文: " + content[:200],
            "confidence": 0.35,
            "verification_status": "pending",
            "source_url": video.url,
        }
        samples.append(sample)
    return samples


__all__ = ["BilibiliClient", "VideoMeta", "build_battle_samples", "format_timestamp",
           "VIDEO_FILE", "SAMPLE_FILE", "UNKNOWN"]
