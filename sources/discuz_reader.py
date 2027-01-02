"""Discuz! 只读抓取层(V3.3)。

职责:
    * 按主机限速(同一主机两次请求间隔 >= 2 秒);
    * 有限重试 + 超时;
    * 正确识别 UTF-8 / GBK / GB18030;
    * HTML 实体解码;
    * 原始页面落本地快照(便于断点续采与举证), 计算 raw_sha256;
    * 失败**记录错误**, 不静默当作采集成功。

不绕过登录、验证码或访问控制, 只读取公开页面。
"""

from __future__ import annotations

import hashlib
import html as html_lib
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple


class DiscuzFetchError(RuntimeError):
    """抓取失败(网络错误 / 超时 / 被拒)。"""


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@dataclass
class ReadResult:
    """一次页面读取的结果。"""

    url: str
    final_url: str
    status: int
    html: str
    encoding: str
    raw_sha256: str
    fetched_at: str
    from_cache: bool = False
    error: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {"url": self.url, "final_url": self.final_url, "status": self.status,
                "encoding": self.encoding, "raw_sha256": self.raw_sha256,
                "fetched_at": self.fetched_at, "from_cache": self.from_cache,
                "error": self.error}


_META_CHARSET = re.compile(rb"charset=[^A-Za-z0-9]?([\w-]+)", re.I)


def detect_encoding(raw: bytes, content_type: str = "") -> str:
    """按 HTTP 头 -> meta -> 试解 的顺序判定编码。"""
    enc = None
    m = re.search(r"charset=[^A-Za-z0-9]?([\w-]+)", content_type or "", re.I)
    if m:
        enc = m.group(1)
    else:
        m = _META_CHARSET.search(raw[:4096])
        if m:
            enc = m.group(1).decode("ascii", "ignore")
    enc = (enc or "utf-8").lower()
    if enc in ("gb2312", "gbk", "gb18030"):
        return "gb18030"
    if enc in ("utf8",):
        return "utf-8"
    return enc


def decode_html(raw: bytes, content_type: str = "") -> Tuple[str, str]:
    """解码正文, 返回 (文本, 实际编码)。"""
    enc = detect_encoding(raw, content_type)
    try:
        text = raw.decode(enc)
    except (UnicodeDecodeError, LookupError):
        enc = "gb18030"
        try:
            text = raw.decode(enc)
        except UnicodeDecodeError:
            enc = "utf-8"
            text = raw.decode(enc, "replace")
    return text, enc


def unescape(text: str) -> str:
    """HTML 实体解码, 并把不换行空格换成普通空格。"""
    if not text:
        return ""
    out = html_lib.unescape(text)
    return out.replace(" ", " ").replace("　", " ")


class DiscuzReader:
    """带限速、重试、缓存与错误记录的 Discuz 读取器。"""

    def __init__(self, snapshot_dir: str = "", min_interval: float = 2.0,
                 timeout: int = 30, retries: int = 2, offline: bool = False,
                 user_agent: str = ""):
        self.snapshot_dir = snapshot_dir
        self.min_interval = float(min_interval)
        self.timeout = int(timeout)
        self.retries = int(retries)
        self.offline = bool(offline)
        self.user_agent = user_agent or ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                                        "Chrome/126.0 Safari/537.36")
        self._last_request: Dict[str, float] = {}
        self._ctx = ssl.create_default_context()
        self.errors: list = []

    # ---------- 缓存 ----------
    def cache_path(self, url: str) -> str:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
        if not self.snapshot_dir:
            return ""
        return os.path.join(self.snapshot_dir, digest + ".html")

    # ---------- 限速 ----------
    def _throttle(self, host: str) -> None:
        last = self._last_request.get(host)
        if last is not None:
            wait = self.min_interval - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
        self._last_request[host] = time.time()

    # ---------- 读取 ----------
    def get(self, url: str, referer: str = "") -> ReadResult:
        """读取一个页面。失败时抛 DiscuzFetchError, 并记录错误。"""
        if self.offline:
            return self._from_cache(url)
        host = urllib.parse.urlparse(url).netloc.lower()
        headers = {"User-Agent": self.user_agent, "Accept-Language": "zh-CN,zh;q=0.9"}
        if referer:
            headers["Referer"] = referer
        last_error = ""
        for attempt in range(self.retries + 1):
            self._throttle(host)
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=self.timeout,
                                          context=self._ctx) as resp:
                    raw = resp.read()
                    status = getattr(resp, "status", 200)
                    ctype = resp.headers.get("Content-Type", "")
                    final_url = resp.geturl()
                text, enc = decode_html(raw, ctype)
                digest = hashlib.sha256(raw).hexdigest().upper()
                if self.snapshot_dir:
                    path = self.cache_path(url)
                    os.makedirs(self.snapshot_dir, exist_ok=True)
                    with open(path, "wb") as fh:
                        fh.write(raw)
                return ReadResult(url=url, final_url=final_url, status=status,
                                  html=text, encoding=enc, raw_sha256=digest,
                                  fetched_at=_now())
            except urllib.error.HTTPError as exc:
                last_error = "HTTP {}: {}".format(exc.code, exc.reason)
                if exc.code in (403, 404, 410):
                    break
            except Exception as exc:
                last_error = "{}: {}".format(type(exc).__name__, exc)
            if attempt < self.retries:
                time.sleep(1.5 * (attempt + 1))
        self.errors.append({"url": url, "error": last_error, "at": _now()})
        raise DiscuzFetchError("抓取失败 {}: {}".format(url, last_error))

    def _from_cache(self, url: str) -> ReadResult:
        path = self.cache_path(url)
        if not path or not os.path.isfile(path):
            self.errors.append({"url": url, "error": "离线模式没有缓存", "at": _now()})
            raise DiscuzFetchError("离线模式没有缓存: {}".format(url))
        with open(path, "rb") as fh:
            raw = fh.read()
        text, enc = decode_html(raw, "")
        return ReadResult(url=url, final_url=url, status=200, html=text, encoding=enc,
                          raw_sha256=hashlib.sha256(raw).hexdigest().upper(),
                          fetched_at=_now(), from_cache=True)


__all__ = ["DiscuzReader", "ReadResult", "DiscuzFetchError", "decode_html",
           "detect_encoding", "unescape"]
