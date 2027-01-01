"""AngelConfig.xml 解析器。

源文件实测形态(见 parser/xmlio.py 的说明):
    * 开头 4 字节二进制前缀;
    * 26 个带 name 属性的顶层元素拼接而成;
    * 表格有两层形态:
        - 直接行: 块的子元素就是记录, 例如 SpiritConfig/SpiritDes;
        - 包装行: 块的子元素只有一个包裹元素, 真正的记录是它的子元素,
          例如 ItemConfig/Items/Item。

输出:
    * 根节点(顶层元素)与全部子表
    * 每张表的记录数量
    * 每张表最多 5 条脱敏样本
    * 字段名全部沿用源文件原名, 不做语义推断
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from models import RowSchema, Table
from models.item import Item
from models.skill import Skill, Talent
from models.spirit import NamedId, Spirit, SpiritSkin
from parser.redaction import redact_transform
from parser.xmlio import iter_top_level
from xmlvalue import row_values

MAX_SAMPLES_PER_TABLE = 5

# 需要专门建模的表/行元素; 其余表以通用行字典输出, 不丢数据。
TYPED_TARGETS: Dict[str, Dict[str, Any]] = {
    "spirit_conf": {
        "SpiritDes": Spirit,
        "spiritSkinDes": SpiritSkin,
        "PropertyDes": NamedId,
        "groupTypeDes": NamedId,
    },
    "spiritSkill_conf": {
        "SpiritSkillDes": Skill,
        "talentDes": Talent,
        "PropertyDes": NamedId,
    },
    "ItemConfig": {
        "Item": Item,
    },
}


def _row_to_sample(elem: ET.Element) -> Dict[str, Any]:
    """把一行转成脱敏样本字典(保留原始属性名与子元素名, 递归不截断)。"""
    return {"element": elem.tag, "values": row_values(elem, redact_transform())}


def _absorb_schema(table: Table, elem: ET.Element) -> None:
    """把一行的结构并入表结构(属性名/子元素名/计数)。"""
    schema = table.row_schemas.get(elem.tag)
    if schema is None:
        schema = RowSchema(element=elem.tag)
        table.row_schemas[elem.tag] = schema
    schema.count += 1
    for name in elem.attrib:
        if name not in schema.attributes:
            schema.attributes.append(name)
    for child in elem:
        if child.tag not in schema.children:
            schema.children.append(child.tag)
        attrs = schema.child_attributes.setdefault(child.tag, [])
        for name in child.attrib:
            if name not in attrs:
                attrs.append(name)
        if (child.text or "").strip():
            schema.has_text = True


def _build_typed(table_name: str, row_tag: str, elem: ET.Element,
                 typed_records: Dict[str, List[Any]]) -> bool:
    targets = TYPED_TARGETS.get(table_name)
    if not targets:
        return False
    model = targets.get(row_tag)
    if model is None:
        return False
    # V2.1.1: 类型化模型同样走脱敏变换, 此前这条路径完全绕过了脱敏
    record = model.from_element(elem, transform=redact_transform())
    typed_records.setdefault(f"{table_name}.{row_tag}", []).append(record)
    return True


def _generic_rows(table_name: str, elem: ET.Element,
                  typed_records: Dict[str, List[Any]]) -> None:
    """未专门建模的行, 以通用字典保存(键名保持原样, 子节点递归保留)。"""
    key = f"{table_name}.{elem.tag}"
    typed_records.setdefault(key, []).append(
        {"element": elem.tag, "values": row_values(elem, redact_transform())}
    )


def _is_wrapper_row(row: ET.Element) -> bool:
    """包装行判定: 无属性、且有 2 个以上同标签子元素。

    例: ItemConfig/Items 里的 7628 个 Item —— 真正的记录是 Item 而不是 Items。
    边界: 若某包装元素只含 1 条记录, 会被当作普通行(其记录类型即为该包装元素)。
    真实数据中不存在这种形态; 阈值取 2 是为了不影响已核实的 38273 条记录总数。
    """
    if row.attrib:
        return False
    children = list(row)
    if len(children) < 2:
        return False
    return len({c.tag for c in children}) == 1


def _unique_name(tables: Dict[str, Any], name: str) -> str:
    if name not in tables:
        return name
    index = 2
    while f"{name}#{index}" in tables:
        index += 1
    return f"{name}#{index}"


def parse_angel_config(path: Path, mode: str = "auto") -> Dict[str, Any]:
    """解析 AngelConfig.xml。

    mode 传给 parser.xmlio.iter_top_level:
        "segmented" 分段读取(默认路径), "whole" 整体读取, "auto" 自动选择。
    """
    path = Path(path)
    tables: "OrderedDict[str, Table]" = OrderedDict()
    typed_records: Dict[str, List[Any]] = {}
    root_elements: List[str] = []
    read_meta: Dict[str, Any] = {}

    for block, meta in iter_top_level(path, mode=mode):
        read_meta = meta
        root_elements.append(block.tag)
        name = _unique_name(tables, block.get("name") or block.tag)
        table = Table(name=name, root_tag=block.tag)
        tables[name] = table

        buckets: Dict[str, List[Dict[str, Any]]] = {}
        wrappers: List[str] = []

        for row in list(block):
            if _is_wrapper_row(row):
                wrappers.append(row.tag)
                for child in list(row):
                    _absorb_schema(table, child)
                    _collect_sample(buckets, child)
                    if not _build_typed(name, child.tag, child, typed_records):
                        _generic_rows(name, child, typed_records)
                    child.clear()
                row.clear()
            else:
                _absorb_schema(table, row)
                _collect_sample(buckets, row)
                if not _build_typed(name, row.tag, row, typed_records):
                    _generic_rows(name, row, typed_records)
                row.clear()

        table.samples = _merge_samples(buckets)
        setattr(table, "wrappers", wrappers)

    return {
        "source_file": path.name,
        "source_read_meta": read_meta,
        "root": {
            "note": "源文件由多个顶层元素拼接而成, 无单一根节点",
            "top_level_elements": root_elements,
            "top_level_element_count": len(root_elements),
        },
        "tables": {name: _table_to_dict(t) for name, t in tables.items()},
        "table_order": list(tables.keys()),
        "typed_records": {
            key: [obj.to_dict() if hasattr(obj, "to_dict") else obj for obj in objs]
            for key, objs in typed_records.items()
        },
    }


def _collect_sample(buckets: Dict[str, List[Dict[str, Any]]], elem: ET.Element) -> None:
    bucket = buckets.setdefault(elem.tag, [])
    if len(bucket) < MAX_SAMPLES_PER_TABLE:
        bucket.append(_row_to_sample(elem))


def _merge_samples(buckets: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    merged: List[Dict[str, Any]] = []
    for bucket in buckets.values():
        for sample in bucket:
            if len(merged) >= MAX_SAMPLES_PER_TABLE:
                return merged
            merged.append(sample)
    return merged


def _table_to_dict(table: Table) -> Dict[str, Any]:
    rows = []
    for schema in table.row_schemas.values():
        rows.append({
            "element": schema.element,
            "count": schema.count,
            "attributes": schema.attributes,
            "children": schema.children,
            "child_attributes": schema.child_attributes,
            "has_text": schema.has_text,
        })
    rows.sort(key=lambda r: (-r["count"], r["element"]))
    return {
        "name": table.name,
        "root_tag": table.root_tag,
        "row_count": table.row_count,
        "wrapper_elements": getattr(table, "wrappers", []),
        "row_schemas": rows,
        "samples": table.samples[:MAX_SAMPLES_PER_TABLE],
    }


def build_data_dictionary(angel: Dict[str, Any]) -> Dict[str, Any]:
    """由解析结果生成数据字典(字段名/类型/出现次数), 不含任何语义推断。"""
    dictionary: Dict[str, Any] = {}
    for table_name, table in angel["tables"].items():
        fields: List[Dict[str, Any]] = []
        for row in table["row_schemas"]:
            for attr in row["attributes"]:
                fields.append({
                    "field": attr,
                    "level": "row_attribute",
                    "row_element": row["element"],
                    "value_type": "string",
                })
            for child, attrs in row["child_attributes"].items():
                fields.append({
                    "field": child,
                    "level": "child_element",
                    "row_element": row["element"],
                    "value_type": "string",
                    "attributes": attrs,
                })
        dictionary[table_name] = {
            "root_tag": table["root_tag"],
            "row_count": table["row_count"],
            "wrapper_elements": table.get("wrapper_elements", []),
            "row_elements": [
                {"element": r["element"], "count": r["count"]} for r in table["row_schemas"]
            ],
            "fields": fields,
        }
    return dictionary


__all__ = [
    "MAX_SAMPLES_PER_TABLE", "TYPED_TARGETS", "parse_angel_config",
    "build_data_dictionary",
]
