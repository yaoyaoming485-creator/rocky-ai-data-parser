"""公开网页读取层: 抓取、解码、快照、离线重放。

安全约束(V3.0.1):
    * 恢复默认 TLS 证书验证与 hostname 校验, 不再关闭校验;
    * 只允许 HTTPS, 禁止降级到 HTTP;
    * 每一次 HTTP 重定向都重新校验目标域名;
    * 只允许 ALLOWED_HOSTS 里登记过的域名(精确匹配或真子域, 拒绝后缀伪装);
    * 抓取结束后校验最终 URL(resp.geturl()), 而不是只校验初始 URL;
    * 拒绝时给出明确原因, 不静默继续。

其它:
    * 每页原始字节都算 SHA256 并可选落快照, 便于复现与举证;
    * 编码识别同时支持 UTF-8 与 GB18030(官方站与 4399 都是 GB 系);
    * 提供离线重放接口, 让单元测试不依赖官网在线。
"""
from __future__ import annotations

import hashlib
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

from sources.official_sites import ALLOWED_HOSTS

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

DEFAULT_TIMEOUT = 30
DEFAULT_RETRIES = 2

#: 只允许的协议。
ALLOWED_SCHEME = "https"


class FetchRejectedError(RuntimeError):
    """请求被安全策略拒绝(协议 / 域名 / 重定向目标)。"""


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


def hostname_of(url: str) -> str:
    """取 URL 的主机名(小写)。不做任何字符串包含判断。"""
    return (urllib.parse.urlparse(url).hostname or "").lower()


def host_allowed(host: str) -> bool:
    """域名白名单判定: 精确匹配, 或真子域(必须带 "." 前缀, 防后缀伪装)。"""
    host = (host or "").lower()
    for allowed in ALLOWED_HOSTS:
        if host == allowed or host.endswith("." + allowed):
            return True
    return False


def check_url_allowed(url: str) -> str:
    """校验 URL 是否可以采集, 返回主机名; 不通过则抛 FetchRejectedError。"""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != ALLOWED_SCHEME:
        raise FetchRejectedError(
            "拒绝非 HTTPS 请求: {} (scheme={!r}, 只允许 {})".format(
                url, parsed.scheme, ALLOWED_SCHEME))
    host = hostname_of(url)
    if not host:
        raise FetchRejectedError("拒绝无主机名的请求: {}".format(url))
    if not host_allowed(host):
        raise FetchRejectedError(
            "域名未登记, 拒绝采集: {} (允许: {})".format(host, ", ".join(ALLOWED_HOSTS)))
    return host


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """重定向处理器: 每一跳都重新校验目标域名, 且禁止 HTTPS 降级到 HTTP。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        original_scheme = urllib.parse.urlparse(req.full_url).scheme
        try:
            check_url_allowed(newurl)
        except FetchRejectedError as exc:
            raise FetchRejectedError(
                "拒绝重定向: {} -> {} ({})".format(req.full_url, newurl, exc))
        if original_scheme == "https" and urllib.parse.urlparse(newurl).scheme != "https":
            raise FetchRejectedError(
                "拒绝 HTTPS 降级到 HTTP 的重定向: {} -> {}".format(req.full_url, newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


#: 使用默认 TLS 校验(opener 默认走 ssl.create_default_context(), 不做任何降级)。
_OPENER = urllib.request.build_opener(SafeRedirectHandler())


def fetch(url: str, *, timeout: int = DEFAULT_TIMEOUT, retries: int = DEFAULT_RETRIES,
          referer: Optional[str] = None) -> FetchResult:
    """抓取一个公开页面。失败时按 retries 重试(指数退避)。

    安全拒绝(协议/域名/重定向)属于硬错误, 直接抛出, 不重试也不静默。
    """
    check_url_allowed(url)
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"}
    if referer:
        headers["Referer"] = referer
    last_error: Optional[Exception] = None
    for attempt in range(retries + 1):
        started = time.time()
        try:
            req = urllib.request.Request(url, headers=headers)
            with _OPENER.open(req, timeout=timeout) as resp:
                body = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                final_url = resp.geturl()
                status = getattr(resp, "status", 200)
            # 抓取完成后校验最终 URL(重定向可能已经换过域名/协议)
            check_url_allowed(final_url)
            return FetchResult(
                url=url,
                final_url=final_url,
                status=status,
                body=body,
                charset=_charset_from_content_type(ctype),
                fetched_at=_now(),
                elapsed_ms=int((time.time() - started) * 1000),
            )
        except FetchRejectedError:
            raise
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(0.8 * (attempt + 1))
    raise RuntimeError("抓取失败: {}: {}".format(url, last_error))


_META_CHARSET = re.compile(rb"charset\s*=\s*[\"']?\s*([\w-]+)", re.I)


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
    return "{}.{}.html".format(tail, digest)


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


__all__ = ["FetchResult", "FetchRejectedError", "fetch", "decode_html", "detect_charset",
           "save_snapshot", "load_snapshot", "snapshot_name", "check_url_allowed",
           "host_allowed", "hostname_of", "strip_tags", "SafeRedirectHandler",
           "ALLOWED_SCHEME"]
