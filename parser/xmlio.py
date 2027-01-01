"""XML 读取工具: 兼容明曦数据文件的非标准封装。

源文件实测形态(全部来自真实文件, 见 integrity.py 的格式体检):
    * AngelConfig.xml 不是良构 XML 文档, 而是
          [0x0B + 2~4 字节二进制头][顶层 XML 元素][0x0B + 二进制头][顶层 XML 元素]...
      共 26 段顶层元素, 正好对应 26 张表; 各段之间还有空行与制表符。
    * 首个二进制头实测为 0B 81 CA 35; 其余头长度 2~4 字节不等,
      其语义(长度/校验/类型)本次未验证, 因此不做任何断言。
    * 头部字节中夹带 0x01/0x05/0x0F 等 XML 不允许的控制字符。

处理方式(全程只读, 不修改源文件):
    1. 记录并剥离所有 0x0B + 二进制头;
    2. 清理残留的 XML 非法控制字符;
    3. 去掉可选的 XML 声明与 DOCTYPE;
    4. 用合成根节点包裹全文得到良构文档, 再以流式方式产出每个顶层元素。
"""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

WRAPPER_TAG = "rocky_document_root"

# 0x0B 及其后直到下一个 '<' 的二进制头
_SEPARATOR_RE = re.compile(rb"\x0b[^\x3c]*")
# XML 1.0 不允许的控制字符(制表/换行/回车除外)
_INVALID_CTRL_RE = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_XML_DECL_RE = re.compile(rb"^\s*<\?xml[^>]*\?>")
_DOCTYPE_RE = re.compile(rb"<!DOCTYPE[^>\[]*(\[[^\]]*\])?[^>]*>", re.S)
_ENCODING_RE = re.compile(r"encoding\s*=\s*['\"]([^'\"]+)['\"]", re.I)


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
        "is_wellformed_single_root": starts_with_tag and stripped.count(b"<?xml") <= 1
                                     and _single_root(stripped),
    }


def _single_root(stripped: bytes) -> bool:
    try:
        ET.fromstring(stripped)
        return True
    except ET.ParseError:
        return False


def load_xml_text(path: Path) -> Tuple[str, Dict[str, Any]]:
    """读取并归一化 XML 文本, 返回 (文本, 元信息)。"""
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


def iter_top_level(path: Path) -> Iterator[Tuple[ET.Element, Dict[str, Any]]]:
    """流式产出源文件的每个顶层元素, 并附带读取元信息。"""
    text, meta = load_xml_text(path)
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


__all__ = [
    "WRAPPER_TAG", "describe_container", "load_xml_text", "wrap_text", "iter_top_level",
]
