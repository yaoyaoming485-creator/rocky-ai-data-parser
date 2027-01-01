"""XML 元素 -> JSON 值 的递归转换。

设计目标: 任何 XML 节点都不被静默丢弃。

转换约定:
  1. 无子节点、无属性的元素  -> 纯文本字符串 (与 V2.0 的简单记录格式一致)
  2. 无子节点、有属性的元素  -> {"#text": 文本, "@attrs": {...}}
  3. 有子节点、无属性的元素  -> {子标签: 值, ...}
  4. 有子节点、有属性的元素  -> {子标签: 值, ..., "@attrs": {...}}
  5. 同名子节点              -> 值收敛为列表, 顺序与源文档一致
  6. 混合内容(元素自身有非空白文本, 或子节点带非空白 tail 文本)
                            -> {"#content": [片段, ...]}; 片段按文档顺序,
                               文本片段为字符串, 元素片段为其转换值
  7. 纯空白文本视为排版空白, 规范化丢弃; 非空白文本 strip() 后保留

命名冲突规则:
  若某子节点标签与行自身属性同名, 该键收敛为列表 [属性值, 子节点值, ...],
  两者都不丢失。

transform 钩子:
  形如 transform(key, value) -> value 的可调用对象, 会在每个叶子值上被调用
  (属性值按属性名, 文本按所在元素标签名), 用于按键名做脱敏。
  不传时不做任何改写。

本模块只做内存中的结构转换, 不读文件、不写文件。
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any, Callable, Dict, List, Optional

TEXT_KEY = "#text"
ATTRS_KEY = "@attrs"
CONTENT_KEY = "#content"

Transform = Optional[Callable[[str, Any], Any]]


def _significant(text: Any) -> bool:
    return bool(text) and bool(str(text).strip())


def _apply(transform: Transform, key: str, value: Any) -> Any:
    return transform(key, value) if transform else value


def element_attributes(elem: ET.Element, transform: Transform = None) -> Dict[str, Any]:
    """取元素属性, 并逐个应用 transform(供各模型统一走脱敏)。"""
    return {k: _apply(transform, k, v) for k, v in elem.attrib.items()}


def element_to_value(elem: ET.Element, transform: Transform = None) -> Any:
    """把一个元素递归转换成可 JSON 化的值(不丢任何节点)。"""
    children = list(elem)
    attrs = {k: _apply(transform, k, v) for k, v in elem.attrib.items()}
    text = elem.text or ""
    has_text = _significant(text)
    tails = [(child, child.tail or "") for child in children]
    has_tail = any(_significant(tail) for _, tail in tails)

    if not children:
        if not attrs:
            return _apply(transform, elem.tag, text.strip() if has_text else "")
        value: Dict[str, Any] = {}
        if has_text:
            value[TEXT_KEY] = _apply(transform, elem.tag, text.strip())
        value[ATTRS_KEY] = attrs
        return value

    if has_text or has_tail:
        content: List[Any] = []
        if has_text:
            content.append(_apply(transform, elem.tag, text.strip()))
        for child, tail in tails:
            content.append(element_to_value(child, transform))
            if _significant(tail):
                content.append(_apply(transform, elem.tag, tail.strip()))
        mixed: Dict[str, Any] = {CONTENT_KEY: content}
        if attrs:
            mixed[ATTRS_KEY] = attrs
        return mixed

    value = {}
    if attrs:
        value[ATTRS_KEY] = attrs
    for child in children:
        child_value = element_to_value(child, transform)
        if child.tag in value:
            existing = value[child.tag]
            if isinstance(existing, list):
                existing.append(child_value)
            else:
                value[child.tag] = [existing, child_value]
        else:
            value[child.tag] = child_value
    return value


def child_values(elem: ET.Element, transform: Transform = None) -> Dict[str, Any]:
    """子节点 -> 值的映射(同名子节点合并为列表), 供模型的 extra 使用。"""
    values: Dict[str, Any] = {}
    for child in elem:
        child_value = element_to_value(child, transform)
        if child.tag in values:
            existing = values[child.tag]
            if isinstance(existing, list):
                existing.append(child_value)
            else:
                values[child.tag] = [existing, child_value]
        else:
            values[child.tag] = child_value
    return values


def row_values(elem: ET.Element, transform: Transform = None) -> Dict[str, Any]:
    """行 -> 值字典: 属性平铺在顶层, 子节点递归转换后并入(同名收敛为列表)。"""
    values: Dict[str, Any] = {k: _apply(transform, k, v) for k, v in elem.attrib.items()}
    for tag, child_value in child_values(elem, transform).items():
        if tag not in values:
            values[tag] = child_value
            continue
        existing = values[tag]
        if isinstance(existing, list):
            existing.append(child_value)
        else:
            values[tag] = [existing, child_value]
    return values


def describe_node(elem: ET.Element) -> Dict[str, Any]:
    """描述一个节点的结构(属性名/子节点名/最大深度), 供无损性校验使用。"""
    max_depth = 0
    attr_names: List[str] = []
    child_names: List[str] = []

    def walk(node: ET.Element, depth: int) -> None:
        nonlocal max_depth
        if depth > max_depth:
            max_depth = depth
        for name in node.attrib:
            if name not in attr_names:
                attr_names.append(name)
        for child in node:
            if child.tag not in child_names:
                child_names.append(child.tag)
            walk(child, depth + 1)

    walk(elem, 0)
    return {
        "element": elem.tag,
        "attributes": attr_names,
        "children": child_names,
        "max_depth": max_depth,
        "child_count": len(list(elem)),
    }


__all__ = [
    "TEXT_KEY", "ATTRS_KEY", "CONTENT_KEY", "Transform",
    "element_attributes", "element_to_value", "child_values", "row_values", "describe_node",
]
