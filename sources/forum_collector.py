"""洛克王国官方论坛采集器(V3.3)。

流程:
    1. 从分类页自动发现主题(跟随网页实际分页导航);
    2. 对指定主题采集全部可访问分页的楼层;
    3. 写 forum_threads.jsonl / forum_posts.jsonl, 并登记来源。

硬约束: 只读公开页面; 不绕过登录/验证码/访问控制; 失败记录错误不静默成功;
同一主机请求间隔 >= 2 秒(由 DiscuzReader 保证)。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sources import forum_parser as fp
from sources import forum_sites
from sources.discuz_reader import DiscuzReader, DiscuzFetchError
from sources.source_registry import SourceRecord, SourceRegistry, write_jsonl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMUNITY_DIR = os.path.join(ROOT, "data", "community")
CACHE_DIR = os.path.join(COMMUNITY_DIR, "cache", "forum")
THREADS_FILE = os.path.join(COMMUNITY_DIR, "forum_threads.jsonl")
POSTS_FILE = os.path.join(COMMUNITY_DIR, "forum_posts.jsonl")


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _load_jsonl(path: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not os.path.isfile(path):
        return rows
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    return rows


def _title_key(text: str) -> str:
    """标题比对用的归一化(去掉空白与装饰符)。"""
    out = []
    for ch in str(text or ""):
        if ch.isalnum() or "\u4e00" <= ch <= "\u9fff":
            out.append(ch)
    return "".join(out).lower()


class ForumCollector:
    """论坛采集器。"""

    def __init__(self, reader: Optional[DiscuzReader] = None,
                 community_dir: str = "", cache_dir: str = "",
                 out_dir: str = ""):
        self.community_dir = community_dir or COMMUNITY_DIR
        self.cache_dir = cache_dir or CACHE_DIR
        self.out_dir = out_dir or self.community_dir
        self.reader = reader or DiscuzReader(snapshot_dir=self.cache_dir)
        self.registry = SourceRegistry()
        self.errors: List[Dict[str, Any]] = []

    # ---------- 分类页发现 ----------
    def discover_threads(self, max_pages: int = 0) -> Dict[str, Any]:
        """扫描分类页(跟随实际分页), 自动发现主题。"""
        found: Dict[str, Dict[str, Any]] = {}
        pages_done: List[int] = []
        moderators: List[str] = []
        page = 1
        while True:
            url = forum_sites.category_url(page)
            try:
                res = self.reader.get(url)
            except DiscuzFetchError as exc:
                self.errors.append({"url": url, "error": str(exc), "at": _now()})
                break
            pages_done.append(page)
            if not moderators:
                moderators = fp.parse_moderator_names(res.html)
            for row in fp.parse_thread_rows(res.html, forum_sites.FORUM_BASE):
                if row.tid not in found:
                    row.collected_at = res.fetched_at
                    found[row.tid] = row.to_dict()
            self.registry.add(self._record("forum_category", url, res,
                                            "分类页第 {} 页".format(page)))
            next_pages = [p for p in fp.parse_category_pagination(res.html) if p > page]
            if not next_pages:
                break
            page = min(next_pages)
            if max_pages and len(pages_done) >= max_pages:
                break
        return {"threads": list(found.values()), "pages": pages_done,
                "moderators": moderators}

    # ---------- 主题采集 ----------
    def collect_thread(self, tid: str, expected_title: str = "",
                         max_pages: int = 0) -> Dict[str, Any]:
        """采集一个主题的全部可访问分页。返回采集结果与实际情况。"""
        tid = str(tid)
        result: Dict[str, Any] = {"tid": tid, "expected_title": expected_title,
                                 "actual_title": "", "title_matches": None,
                                 "pages": [], "posts": 0, "errors": [],
                                 "found": False, "post_rows": []}
        page = 1
        floor_seq = 0
        while True:
            url = forum_sites.thread_url(tid, page)
            try:
                res = self.reader.get(url)
            except DiscuzFetchError as exc:
                result["errors"].append({"url": url, "error": str(exc)})
                self.errors.append({"url": url, "error": str(exc), "at": _now()})
                break
            title = fp.parse_thread_title(res.html)
            if not result["actual_title"] and title:
                result["actual_title"] = title
                result["found"] = True
                if expected_title:
                    result["title_matches"] = (_title_key(expected_title) in _title_key(title))
            posts = fp.parse_posts(res.html, tid, page)
            for post in posts:
                floor_seq += 1
                if post.floor_source == "sequential":
                    post.floor = floor_seq
                post.raw_sha256 = res.raw_sha256
                post.source_url = url
                post.collected_at = res.fetched_at
                result["posts"] += 1
                result["post_rows"].append(post.to_dict())
            result["pages"].append(page)
            note = "主题 {} 第 {} 页, {} 个楼层".format(tid, page, len(posts))
            self.registry.add(self._record("forum_thread", url, res, note))
            candidates = sorted({p for p in fp.parse_thread_pagination(res.html) if p > page})
            if not candidates or (max_pages and len(result["pages"]) >= max_pages):
                break
            page = candidates[0]
        return result

    def _record(self, site_id: str, url: str, res: Any, note: str = ""):
        from sources.official_sites import get_site
        site = get_site(site_id)
        return SourceRecord(
            source_id=url, site_id=site.site_id, url=url, title=note,
            source_level=site.source_level, collected_at=res.fetched_at,
            method="http_text", raw_sha256=res.raw_sha256,
            bytes=len(res.html.encode("utf-8")), charset=res.encoding,
            game_version="UNKNOWN", note=note)


__all__ = ["ForumCollector", "THREADS_FILE", "POSTS_FILE", "COMMUNITY_DIR",
           "CACHE_DIR"]
