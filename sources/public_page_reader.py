"""公开网页读取层: 抓取、解码、快照、离线重放。

设计要点:
    * 只允许访问 sources/official_sites.py 登记过的域名;
    * 每页原始字节都算 SHA256 并可选落快照, 便于复现与举证;
    * 编码识别同时支持 UTF-8 与 GB18030(官方站与 4399 都是 GB 系);
    * 提供离线重放接口, 让单元测试不依赖官网在线。
"""
from __future__ import annotations

import hashlib
import os
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

from sources.official_sites import ALLOWED_HOSTS, site_by_url

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

DEFAULT_TIMEOUT = 30
DEFAULT_RETRIES = 2

_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE


@dataclass
class FetchResult:
    """一次抓取的结果。"""

    url: str
    final_url: str
    status: int
    body: bytes
    charset: Optional[str]
    fetched_at: str
    elapsed_ms: int

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.body).hexdigest().upper()

    @property
    def size(self) -> int:
        return len(self.body)

    def text(self) -> str:
        """按识别出的编码解码正文。"""
        return decode_html(self.body, self.charset)[0]


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def check_url_allowed(url: str) -> None:
    """域名白名单校验: 只允许采集已登记站点。"""
    host = urllib.parse.urlparse(url).netloc.lower()
    if not any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS):
        raise PermissionError(f"域名未登记, 拒绝采集: {host}")


def fetch(url: str, *, timeout: int = DEFAULT_TIMEOUT, retries: int = DEFAULT_RETRIES,
          referer: Optional[str] = None) -> FetchResult:
    """抓取一个公开页面。失败时按 retries 重试(指数退避)。"""
    check_url_allowed(url)
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"}
    if referer:
        headers["Referer"] = referer
    last_error: Optional[Exception] = None
    for attempt in range(retries + 1):
        started = time.time()
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as resp:
                body = resp.read()
                ctype = resp.headers.get("Content-Type", "")
            charset = _charset_from_content_type(ctype)
            return FetchResult(
                url=url,
                final_url=resp.geturl(),
                status=getattr(resp, "status", 200),
                body=body,
                charset=charset,
                fetched_at=_now(),
                elapsed_ms=int((time.time() - started) * 1000),
            )
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"抓取失败: {url}: {last_error}")


_META_CHARSET = re.compile(rb'charset\s*=\s*["\']?\s*([\w-]+)', re.I)


def _charset_from_content_type(content_type: str) -> Optional[str]:
    m = re.search(r"charset=([\w-]+)", content_type or "", re.I)
    return m.group(1).lower() if m else None


def detect_charset(body: bytes) -> str:
    """从 meta 标签与 BOM 推断编码; 推断不出时按 utf-8 -> gb18030 顺序试解。"""
    if body.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    head = body[:4096]
    m = _META_CHARSET.search(head)
    if m:
        enc = m.group(1).decode("ascii", "ignore").lower()
        if enc in ("gb2312", "gbk", "gb18030"):
            return "gb18030"
        if enc in ("utf-8", "utf8"):
            return "utf-8"
        return enc
    try:
        body.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "gb18030"


def decode_html(body: bytes, charset: Optional[str] = None) -> Tuple[str, str]:
    """返回 (正文, 实际使用的编码)。"""
    candidates: list = []
    if charset:
        candidates.append(charset)
    detected = detect_charset(body)
    if detected not in candidates:
        candidates.append(detected)
    candidates += ["utf-8", "gb18030"]
    for enc in candidates:
        try:
            return body.decode(enc), enc
        except (UnicodeDecodeError, LookupError):
            continue
    return body.decode("latin-1"), "latin-1"


def snapshot_name(url: str) -> str:
    """按 URL 生成稳定的快照文件名。"""
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    tail = urllib.parse.urlparse(url).path.rsplit("/", 1)[-1] or "index"
    tail = re.sub(r"[^\w.-]", "_", tail)[:60]
    return f"{tail}.{digest}.html"


def save_snapshot(result: FetchResult, snapshot_dir: str) -> str:
    """把原始字节落盘, 返回相对路径。"""
    os.makedirs(snapshot_dir, exist_ok=True)
    name = snapshot_name(result.final_url or result.url)
    path = os.path.join(snapshot_dir, name)
    with open(path, "wb") as fh:
        fh.write(result.body)
    return os.path.join(os.path.basename(snapshot_dir), name)


def load_snapshot(snapshot_dir: str, relative: str) -> bytes:
    """离线重放: 按快照清单里的相对路径读回原始字节。"""
    path = os.path.join(os.path.dirname(snapshot_dir.rstrip("/\\")), relative.replace("/", os.sep))
    with open(path, "rb") as fh:
        return fh.read()


def strip_tags(html: str) -> str:
    """去标签取纯文本(用于证据摘要)。"""
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&gt;", ">")
    text = text.replace("&lt;", "<").replace("&quot;", chr(34))
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


__all__ = ["FetchResult", "fetch", "decode_html", "detect_charset", "save_snapshot",
           "load_snapshot", "snapshot_name", "check_url_allowed", "strip_tags"]
