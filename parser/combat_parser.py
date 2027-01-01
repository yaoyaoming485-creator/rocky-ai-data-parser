"""CombatConfig.xml 解析器。

源文件实测结构: 根节点就是 Weathers, 每个 Weather 规则带 id 与 tooltip 两个属性:
    <Weathers>
      <Weather id="1" tooltip="暴晒天气：火系与神火系技能威力伤害上升，..."/>
      ...
    </Weathers>

规则来源说明:
    源文件中每条规则只有 id 与 tooltip 两个属性; 触发条件与效果均写在 tooltip 的
    中文描述里, 源文件没有独立的条件/效果字段。本解析器因此:
        * 原样输出 id 与 tooltip 全文;
        * 提供 description_clauses —— 仅按中文分号机械切分 tooltip 得到的原文片段,
          不做任何语义标注、不补充源文件没有的规则;
        * conditions / effects 字段置空并注明原因。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from models.combat_rule import CombatRule
from parser.xmlio import iter_top_level

RULE_ROW_HINT = "Weather"
CLAUSE_SEPARATORS = (";", "；")


def split_clauses(text: str) -> List[str]:
    """按中文/英文分号机械切分描述, 保持原文片段, 不改写。"""
    if not text:
        return []
    parts = [text]
    for sep in CLAUSE_SEPARATORS:
        nxt: List[str] = []
        for part in parts:
            nxt.extend(part.split(sep))
        parts = nxt
    return [p.strip() for p in parts if p.strip()]


def _is_rule(elem) -> bool:
    return "id" in elem.attrib and "tooltip" in elem.attrib


def parse_combat_config(path: Path) -> Dict[str, Any]:
    """解析 CombatConfig.xml, 返回规则清单与结构信息。"""
    path = Path(path)
    collections: Dict[str, Dict[str, Any]] = {}
    rules: List[CombatRule] = []
    root_tag = None
    root_children: List[str] = []
    read_meta: Dict[str, Any] = {}

    for block, meta in iter_top_level(path):
        read_meta = meta
        if root_tag is None:
            root_tag = block.tag
            root_children = [c.tag for c in block]
        rows = list(block)
        collections[block.tag] = {
            "row_element_counts": _count_tags(rows),
            "row_count": len(rows),
        }
        for row in rows:
            if row.tag == RULE_ROW_HINT or _is_rule(row):
                rules.append(CombatRule.from_element(row))
            else:
                # 二级容器(源文件中未出现, 保留兼容性)
                for sub in row:
                    if _is_rule(sub):
                        rules.append(CombatRule.from_element(sub))

    rule_dicts = []
    for rule in rules:
        data = rule.to_dict()
        data["description_clauses"] = split_clauses(rule.tooltip or "")
        rule_dicts.append(data)

    rule_fields: List[str] = []
    for rule in rule_dicts:
        for key in rule:
            if key not in rule_fields:
                rule_fields.append(key)

    return {
        "source_file": path.name,
        "source_read_meta": read_meta,
        "root": {
            "tag": root_tag,
            "child_elements": root_children,
        },
        "collections": collections,
        "rule_count": len(rule_dicts),
        "rule_fields": rule_fields,
        "rules": rule_dicts,
        "notes": [
            "规则字段与原始中文描述均照抄源文件, 未改写。",
            "源文件未提供独立的条件/效果字段, 条件与效果仅存在于 tooltip 文本中, "
            "故 conditions/effects 留空; description_clauses 为按分号机械切分的原文片段。",
        ],
        "conditions": [],
        "effects": [],
    }


def _count_tags(elems) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for e in elems:
        counts[e.tag] = counts.get(e.tag, 0) + 1
    return counts


__all__ = ["parse_combat_config", "split_clauses", "RULE_ROW_HINT"]
