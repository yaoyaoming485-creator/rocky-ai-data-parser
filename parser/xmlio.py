"""XML 读取工具: 兼容明曦数据文件的非标准封装。

源文件实测形态(全部来自真实文件, 见 integrity.py 的格式体检):
    * AngelConfig.xml 不是良构 XML 文档, 而是
          [0x0B + 2~4 字节二进制头][顶层 XML 元素][0x0B + 二进制头][顶层 XML 元素]...
      共 26 段顶层元素, 正好对应 26 张表。
    * 首个二进制头实测为 0B 81 CA 35; 其余头长度 2~4 字节不等,
      其语义(长度/校验/类型)本次未验证, 因此不做任何断言。
    * 头部字节中夹带 0x01/0x05/0x0F 等 XML 不允许的控制字符。

两种读取模式
------------
segmented (默认)
    真正的分段读取: 按 0x0B 分隔头把文件切成若干段, 每段恰好是一个完整的
    顶层 XML 元素, 逐段独立解析。文件以块(chunk)方式流式读取, 内存占用与
    **单段大小** 成正比, 与文件总大小无关。
    若某段不是良构的单根 XML, 立即抛出 SegmentParseError(大声失败, 不静默降级)。

whole (保留, 用于对照)
    V2.0 的实现: 读入全文, 剥离分隔头, 用合成根节点包裹后流式解析。
    内存占用与**文件总大小**成正比。

两种模式对同一文件必须给出完全一致的结构, 该一致性由 tests/test_xmlio.py 锁定。
"""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

WRAPPER_TAG = "rocky_document_root"
CHUNK_SIZE = 1 << 20

# 0x0B 及其后直到下一个 '<' 的二进制头。
# 用前瞻断言而不是吃掉 '<' : 分隔头之后紧跟的是下一个顶层元素的起始 '<' ,
# 该 '<' 属于 XML 块, 不能被分隔头吞掉。
# 前瞻同时保证跨块读取时, 头部不完整就不匹配(不会误切)。
_SEPARATOR_WITH_TAG_RE = re.compile(rb"\x0b[^\x3c]*(?=\x3c)")
# 仅用于统计/体检
_SEPARATOR_RE = re.compile(rb"\x0b[^\x3c]*")
# XML 1.0 不允许的控制字符(制表/换行/回车除外)
_INVALID_CTRL_RE = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_XML_DECL_RE = re.compile(rb"^\s*<\?xml[^>]*\?>")
_DOCTYPE_RE = re.compile(rb"<!DOCTYPE[^>\[]*(\[[^\]]*\])?[^>]*>", re.S)
_ENCODING_RE = re.compile(r"encoding\s*=\s*['\"]([^'\"]+)['\"]", re.I)


class SegmentParseError(RuntimeError):
    """分段内容不是良构的单根 XML 元素(大声失败, 不静默丢弃)。"""


def describe_container(path: Path) -> Dict[str, Any]:
    """体检源文件的容器格式(只读), 返回可写入完整性报告的事实。"""
    raw = Path(path).read_bytes()
    separators = [m.group(0) for m in _SEPARATOR_RE.finditer(raw)]
    stripped, removed = _SEPARATOR_RE.subn(b"", raw)
    invalid = len(_INVALID_CTRL_RE.findall(stripped))
    starts_with_tag = stripped[:1] == b"<"
    return {
        "source_bytes": len(raw),
        "binary_separator_count": len(separators),
        "binary_separator_lengths": sorted({len(s) for s in separators}),
        "first_binary_separator_hex": separators[0].hex() if separators else None,
        "invalid_control_chars_after_strip": invalid,
        "starts_with_tag_after_strip": starts_with_tag,
        "is_wellformed_single_root": starts_with_tag and _single_root(stripped),
    }


def _single_root(stripped: bytes) -> bool:
    try:
        ET.fromstring(stripped)
        return True
    except ET.ParseError:
        return False


def load_xml_text(path: Path) -> Tuple[str, Dict[str, Any]]:
    """读取并归一化 XML 文本(整体模式使用), 返回 (文本, 元信息)。"""
    raw = Path(path).read_bytes()
    meta: Dict[str, Any] = {"source_bytes": len(raw)}

    separators: List[bytes] = [m.group(0) for m in _SEPARATOR_RE.finditer(raw)]
    if separators:
        meta["binary_separator_count"] = len(separators)
        meta["binary_separator_lengths"] = sorted({len(s) for s in separators})
        meta["first_binary_separator_hex"] = separators[0].hex()
        raw = _SEPARATOR_RE.sub(b"", raw)

    invalid = len(_INVALID_CTRL_RE.findall(raw))
    if invalid:
        meta["invalid_control_chars_removed"] = invalid
        raw = _INVALID_CTRL_RE.sub(b"", raw)

    decl = _XML_DECL_RE.match(raw)
    if decl:
        meta["xml_declaration"] = decl.group(0).decode("utf-8", "replace").strip()
        raw = raw[decl.end():]

    doctype = _DOCTYPE_RE.match(raw)
    if doctype:
        meta["doctype_removed"] = True
        raw = raw[doctype.end():]

    encoding = "utf-8"
    found = _ENCODING_RE.search(meta.get("xml_declaration", ""))
    if found:
        encoding = found.group(1)
    try:
        text = raw.decode(encoding)
    except (LookupError, UnicodeDecodeError):
        meta["decode_fallback"] = "utf-8/replace"
        text = raw.decode("utf-8", errors="replace")

    meta["text_chars"] = len(text)
    meta["text_encoding"] = encoding
    meta["container"] = "concatenated_top_level_elements" if separators else "single_document"
    return text, meta


def wrap_text(text: str) -> str:
    """用合成根节点包裹全文, 得到良构 XML 文档。"""
    return (f"<?xml version='1.0' encoding='utf-8'?>\n"
            f"<{WRAPPER_TAG}>" + text + f"</{WRAPPER_TAG}>")


def iter_segments(path: Path, chunk_size: int = CHUNK_SIZE,
                  stats: Dict[str, Any] = None) -> Iterator[bytes]:
    """按 0x0B 分隔头把文件切成独立段并逐段产出。

    每段内容恰好是一个完整的顶层 XML 元素(分隔头之后紧跟该元素)。
    文件按 chunk 流式读取, 内存占用 O(单段大小 + chunk), 与文件总大小无关。

    stats(可选字典)会被就地更新: binary_separator_count / max_segment_bytes /
    source_bytes。
    """
    buf = bytearray()
    pos = 0
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            buf.extend(chunk)
            while True:
                match = _SEPARATOR_WITH_TAG_RE.search(buf, pos)
                if match is None:
                    break
                if stats is not None:
                    stats["binary_separator_count"] = stats.get("binary_separator_count", 0) + 1
                    if "first_binary_separator_hex" not in stats:
                        stats["first_binary_separator_hex"] = match.group(0).hex()
                if match.start() > pos:
                    segment = bytes(buf[pos:match.start()])
                    if stats is not None:
                        stats["max_segment_bytes"] = max(
                            stats.get("max_segment_bytes", 0), len(segment))
                    yield segment
                pos = match.end()
            if pos:
                del buf[:pos]
                pos = 0
    if pos < len(buf):
        segment = bytes(buf[pos:])
        if stats is not None:
            stats["max_segment_bytes"] = max(stats.get("max_segment_bytes", 0), len(segment))
        yield segment


def _iter_segmented(path: Path) -> Iterator[Tuple[ET.Element, Dict[str, Any]]]:
    meta: Dict[str, Any] = {
        "mode": "segmented",
        "source_bytes": 0,
        "binary_separator_count": 0,
        "segment_count": 0,
        "max_segment_bytes": 0,
    }
    index = 0
    meta["source_bytes"] = path.stat().st_size
    for segment in iter_segments(path, stats=meta):
        index += 1
        meta["segment_count"] = index
        try:
            element = ET.fromstring(segment)
        except ET.ParseError as exc:
            raise SegmentParseError(
                f"segment {index} is not a well-formed single-root XML element: {exc}"
            ) from exc
        yield element, meta
    meta["container"] = ("concatenated_top_level_elements"
                          if meta.get("binary_separator_count") else "single_document")


def _iter_whole(path: Path) -> Iterator[Tuple[ET.Element, Dict[str, Any]]]:
    text, meta = load_xml_text(path)
    meta["mode"] = "whole"
    source = io.BytesIO(wrap_text(text).encode("utf-8"))
    depth = 0
    current: ET.Element | None = None
    for event, elem in ET.iterparse(source, events=("start", "end")):
        if event == "start":
            depth += 1
            if depth == 2:
                current = elem
            continue
        if depth == 2 and current is not None:
            yield current, meta
            current.clear()
            current = None
        depth -= 1


def iter_top_level(path: Path, mode: str = "auto") -> Iterator[Tuple[ET.Element, Dict[str, Any]]]:
    """流式产出源文件的每个顶层元素。

    mode:
        "segmented" 只用分段读取(段解析失败即抛 SegmentParseError)
        "whole"    只用整体读取
        "auto"     优先分段读取; 若在产出任何元素之前就失败, 回退整体读取
    """
    path = Path(path)
    if mode == "whole":
        yield from _iter_whole(path)
        return
    if mode not in ("auto", "segmented"):
        raise ValueError(f"unknown mode: {mode}")

    produced = 0
    try:
        for element, meta in _iter_segmented(path):
            produced += 1
            yield element, meta
        return
    except SegmentParseError:
        if mode == "segmented" or produced:
            raise
        # auto: 尚未产出任何元素, 安全回退到整体读取
        yield from _iter_whole(path)


__all__ = [
    "WRAPPER_TAG", "CHUNK_SIZE", "SegmentParseError",
    "describe_container", "load_xml_text", "wrap_text",
    "iter_segments", "iter_top_level",
]
