"""页面结构发现: 从 HTML 里找出栏目链接、分页与条目链接。

全部为纯函数(输入 HTML 字符串, 输出结构化列表), 因此可以离线用快照做单元测试。
"""
from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from typing import Dict, List, Optional

from sources.public_page_reader import strip_tags


@dataclass(frozen=True)
class Link:
    """页面上的一条链接。"""

    url: str
    text: str


def absolute(base_url: str, href: str) -> str:
    """把页面里的相对链接补成绝对地址。"""
    return urllib.parse.urljoin(base_url, href)


def extract_links(html: str, base_url: str = "") -> List[Link]:
    """抽出页面全部 <a href>。"""
    out: List[Link] = []
    seen = set()
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
        href = m.group(1).strip()
        if not href or href.startswith("#") or href.lower().startswith("javascript:"):
            continue
        url = absolute(base_url, href) if base_url else href
        if url in seen:
            continue
        seen.add(url)
        out.append(Link(url=url, text=strip_tags(m.group(2))[:80]))
    return out


def extract_title(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    return strip_tags(m.group(1)) if m else ""


def extract_pagination(html: str, base_url: str, pattern: str) -> List[str]:
    """按 URL 正则收集分页地址, 按页码数字排序。"""
    pages = set()
    for m in re.finditer(r'href="([^"]+)"', html, re.I):
        href = m.group(1)
        if re.search(pattern, href):
            pages.add(absolute(base_url, href))
    def page_no(url: str) -> int:
        m2 = re.search(r"[?&]p=(\d+)", url)
        return int(m2.group(1)) if m2 else 1
    return sorted(pages, key=page_no)


def extract_item_links(html: str, base_url: str, pattern: str) -> List[Link]:
    """按 URL 正则收集条目链接(精灵/技能详情页)。"""
    out: List[Link] = []
    seen = set()
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
        href = m.group(1).strip()
        if not re.search(pattern, href):
            continue
        url = absolute(base_url, href)
        if url in seen:
            continue
        seen.add(url)
        out.append(Link(url=url, text=strip_tags(m.group(2))[:80]))
    return out


__all__ = ["Link", "absolute", "extract_links", "extract_title", "extract_pagination",
           "extract_item_links"]
