"""Discuz! 页面解析(V3.3)。

只做结构解析, 不做语义推断。抽取事实由 knowledge/community_extractor.py 负责。

处理的结构:
    分类页  <tbody id="normalthread_XXXXX"> / <tbody id="stickthread_XXXXX">
    楼层    <div id="post_XXXXXXXX"><td class="t_f" id="postmessage_XXXXXXXX">
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

from sources.discuz_reader import unescape

NL = chr(10)

_ROW_RE = re.compile(r'<tbody id="(normal|stick)thread_(\d+)">(.*?)</tbody>', re.S)
_TITLE_RE = re.compile(r'<a[^>]+href="([^"]*tid=(\d+)[^"]*)"[^>]*class="xst"[^>]*>(.*?)</a>', re.S)
_BY_RE = re.compile(r'<td class="by">\s*<cite>\s*<a href="([^"]+)"[^>]*>(.*?)</a>\s*</cite>\s*(?:<em>\s*<span>(.*?)</span>\s*</em>)?', re.S)
_LAST_RE = re.compile(r'goto=lastpost[^"]*"[^>]*>(.*?)</a>', re.S)
_TPS_RE = re.compile(r'<span class="tps">(.*?)</span>', re.S)
_POST_RE = re.compile(r'<div id="post_(\d+)">', re.S)
_AUTHOR_BLOCK_RE = re.compile(r'<td class="pls".*?</td>', re.S)
_AUTHOR_LINK_RE = re.compile(r'home\.php\?mod=space&(?:amp;)?uid=(\d+)[^"]*"[^>]*>(.*?)</a>', re.S)
_AUTHOR_NAME_RE = re.compile(r'home\.php\?mod=space&(?:amp;)?username=[^"]*"[^>]*>(.*?)</a>', re.S)
_BODY_RE = re.compile(r'<td[^>]*class="t_f"[^>]*id="postmessage_(\d+)"[^>]*>', re.S)
_TIME_RE = re.compile(r'<em id="authorposton(\d+)">(.*?)</em>', re.S)
_ABS_TIME_RE = re.compile(r'title="(\d{4}-\d{1,2}-\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?)"')
_EDITED_RE = re.compile(r'(?:最后)?编辑于[^<]{0,40}', re.S)
_EDITED_ALT_RE = re.compile(r'于\s*(\d{4}-\d{1,2}-\d{1,2}[^<]{0,20}?)\s*编辑', re.S)
_DATE_RE = re.compile(r'(\d{4})-(\d{1,2})-(\d{1,2})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?')
_FLOOR_RE = re.compile(r'<em id="postnum\d+">\s*(\d+)楼', re.S)
_MOD_RE = re.compile(r'<font color="#008000">版主</font>')
_PAGE_RE = re.compile(r"mod=forumdisplay[^\x22]*?page=(\d+)")
_TPAGE_RE = re.compile(r"mod=viewthread[^\x22]*?page=(\d+)")

_SCRIPT_RE = re.compile(r'<script.*?</script>', re.S | re.I)
_STYLE_RE = re.compile(r'<style.*?</style>', re.S | re.I)
_TAG_RE = re.compile(r'<[^>]+>')
_BREAK_RE = re.compile(r'<br\s*/?>|</p>|</div>|</li>|</tr>|</h[1-6]>', re.I)


@dataclass
class ThreadSummary:
    """分类页上的一个主题。"""

    tid: str
    title: str
    url: str
    author: str = ""
    author_uid: str = ""
    posted_at: str = ""
    last_post_at: str = ""
    reply_count: int = 0
    view_count: int = 0
    is_sticky: bool = False
    is_locked: bool = False
    page_count_hint: int = 1
    source_url: str = ""
    collected_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Post:
    """主题里的一个楼层。"""

    post_id: str
    tid: str
    page: int
    floor: int
    floor_source: str = "sequential"
    author: str = ""
    author_uid: str = ""
    posted_at: str = ""
    edited_at: str = ""
    body: str = ""
    body_length: int = 0
    is_moderator: bool = False
    raw_sha256: str = ""
    source_url: str = ""
    collected_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def normalize_time(text: str) -> str:
    """把各种写法的时间统一成 "YYYY-MM-DD HH:MM:SS"(没有秒就补 ":00")。

    论坛里存在 "2023-8-11 10:49:13"、"发表于 2026-12-20 00:03:17" 等写法,
    不统一会让"最新版本"判断出错。
    """
    match = _DATE_RE.search(str(text or ""))
    if not match:
        return ""
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    if month < 1 or month > 12 or day < 1 or day > 31:
        return ""
    out = "{:04d}-{:02d}-{:02d}".format(year, month, day)
    if match.group(4):
        out += " {:02d}:{}".format(int(match.group(4)), match.group(5))
        if match.group(6):
            out += ":" + match.group(6)
        else:
            out += ":00"
    return out


def _text(html: str) -> str:
    """去标签取纯文本。"""
    if not html:
        return ""
    body = _SCRIPT_RE.sub(" ", html)
    body = _STYLE_RE.sub(" ", body)
    body = _BREAK_RE.sub(NL, body)
    body = _TAG_RE.sub(" ", body)
    body = unescape(body)
    lines = [line.strip() for line in body.split(NL)]
    return NL.join(line for line in lines if line)


def _extract_block(html: str, start: int, tag: str = "td") -> str:
    """从 start 处取配对闭合标签的整块内容(处理嵌套)。"""
    open_re = re.compile(r"<" + tag + r"(?:\s[^>]*)?>", re.I)
    close_tag = "</" + tag + ">"
    depth = 0
    pos = start
    while pos < len(html):
        m_open = open_re.search(html, pos)
        m_close = html.find(close_tag, pos)
        if m_close == -1:
            return html[start:]
        if m_open and m_open.start() < m_close:
            depth += 1
            pos = m_open.end()
            continue
        depth -= 1
        pos = m_close + len(close_tag)
        if depth <= 0:
            return html[start:pos]
    return html[start:]


def parse_thread_rows(html: str, base_url: str = "") -> List[ThreadSummary]:
    """解析分类页上的主题行。"""
    out: List[ThreadSummary] = []
    for kind, tid, row in _ROW_RE.findall(html):
        title_m = _TITLE_RE.search(row)
        if not title_m:
            continue
        title = _text(title_m.group(3))
        href = unescape(title_m.group(1))
        url = urllib.parse.urljoin(base_url, href) if base_url else href
        author = author_uid = posted = last = ""
        cells = _BY_RE.findall(row)
        if cells:
            href_a, name_a, date_a = cells[0]
            author = _text(name_a)
            m_uid = re.search(r"uid=(\d+)", href_a)
            author_uid = m_uid.group(1) if m_uid else ""
            posted = (date_a or "").strip()
        if len(cells) >= 2:
            last = (cells[1][2] or "").strip()
        last_m = _LAST_RE.search(row)
        if last_m:
            last = _text(last_m.group(1)).strip() or last
        nums = re.search(r'<td class="num">.*?class="xi2"[^>]*>(\d+)</a><em>(\d+)</em>', row, re.S)
        reply_count = int(nums.group(1)) if nums else 0
        view_count = int(nums.group(2)) if nums else 0
        tps = _TPS_RE.search(row)
        page_hint = 1
        if tps:
            pages = sorted({int(p) for p in _TPAGE_RE.findall(tps.group(1))})
            if pages:
                page_hint = max(pages)
        out.append(ThreadSummary(
            tid=str(tid), title=title, url=url, author=author, author_uid=author_uid,
            posted_at=posted, last_post_at=last, reply_count=reply_count,
            view_count=view_count, is_sticky=(kind == "stick"),
            is_locked="folder_lock" in row,
            page_count_hint=page_hint, source_url=url))
    return out


def parse_category_pagination(html: str) -> List[int]:
    """分类页的分页页码(按网页实际导航, 不假设固定页数)。"""
    return sorted({int(p) for p in _PAGE_RE.findall(html)})


def parse_thread_pagination(html: str) -> List[int]:
    """主题页内的分页页码。"""
    return sorted({int(p) for p in _TPAGE_RE.findall(html)})


def parse_posts(html: str, tid: str, page: int = 1) -> List[Post]:
    """解析主题页的楼层。"""
    posts: List[Post] = []
    marks = list(_POST_RE.finditer(html))
    for index, mark in enumerate(marks):
        post_id = mark.group(1)
        start = mark.end()
        end = marks[index + 1].start() if index + 1 < len(marks) else len(html)
        block = html[start:end]
        author = author_uid = ""
        is_moderator = False
        author_block = _AUTHOR_BLOCK_RE.search(block)
        if author_block:
            ab = author_block.group(0)
            m_uid = _AUTHOR_LINK_RE.search(ab)
            if m_uid:
                author_uid = m_uid.group(1)
                author = _text(m_uid.group(2))
            else:
                m_name = _AUTHOR_NAME_RE.search(ab)
                if m_name:
                    author = _text(m_name.group(1))
            is_moderator = bool(_MOD_RE.search(ab))
        posted = ""
        for tmark in _TIME_RE.finditer(block):
            if tmark.group(1) == post_id:
                abs_m = _ABS_TIME_RE.search(tmark.group(2))
                raw = abs_m.group(1) if abs_m else _text(tmark.group(2)).strip()
                posted = normalize_time(raw) or raw
        edited = ""
        alt_m = _EDITED_ALT_RE.search(block)
        if alt_m:
            edited = normalize_time(alt_m.group(1))
        else:
            ed_m = _EDITED_RE.search(block)
            if ed_m:
                raw = ed_m.group(0).strip()
                edited = normalize_time(raw) or raw
        body = ""
        body_m = _BODY_RE.search(block)
        if body_m:
            body_html = _extract_block(block, body_m.end())
            body = _text(body_html)
        floor_m = _FLOOR_RE.search(block)
        floor_source = "page_marker" if floor_m else "sequential"
        floor = int(floor_m.group(1)) if floor_m else 0
        posts.append(Post(post_id=post_id, tid=str(tid), page=page, floor=floor,
                          floor_source=floor_source, author=author,
                          author_uid=author_uid, posted_at=posted, edited_at=edited,
                          body=body, body_length=len(body),
                          is_moderator=is_moderator))
    return posts


def parse_moderator_names(html: str) -> List[str]:
    """从分类页的"版主:"列表里取版主用户名(用于来源等级判定)。"""
    m = re.search(r'版主:\s*(.*?)</div>', html, re.S)
    if not m:
        return []
    names: List[str] = []
    for nm in re.finditer(r'>([^<>]{1,40})</a>', m.group(1)):
        name = _text(nm.group(1))
        if name and name not in names:
            names.append(name)
    return names


def parse_thread_title(html: str) -> str:
    """从主题页取标题。"""
    m = re.search(r'<span id="thread_subject">(.*?)</span>', html, re.S)
    if m:
        return _text(m.group(1))
    m = re.search(r'<h1[^>]*class="ts"[^>]*>(.*?)</h1>', html, re.S)
    if m:
        return _text(re.sub(r'<a[^>]*>|</a>', " ", m.group(1)))
    m = re.search(r"<title>(.*?)</title>", html, re.S)
    if m:
        title = _text(m.group(1))
        return title.split(" - 游戏服务区")[0].strip()
    return ""


__all__ = ["ThreadSummary", "Post", "parse_thread_rows", "parse_category_pagination",
           "parse_thread_pagination", "parse_posts", "parse_thread_title",
           "parse_moderator_names", "normalize_time"]
