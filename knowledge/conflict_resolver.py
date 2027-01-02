"""多来源冲突解决(V3.0 第一阶段)。

三层数据结构(任务书要求):
    client_static_data  客户端静态数据(明曦配置解析结果, 永不修改)
    official_data       外部公开资料(官方 A 级 / 社区 C 级)
    verified_overrides  人工核验过的覆盖(必须自带证据)

硬约束:
    * 禁止 new_data.update(old_data) 这种静默覆盖;
    * 多个来源取值不同 -> 标记冲突, 保留全部候选, 字段值置 UNKNOWN;
    * 没有证据的字段保持 UNKNOWN;
    * 每个取值都能追溯到来源。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from knowledge.rule_evidence import Evidence, FieldValue, LEVEL_ORDER

LAYER_CLIENT = "client_static_data"
LAYER_OFFICIAL = "official_data"
LAYER_OVERRIDE = "verified_overrides"
LAYER_ORDER = (LAYER_OVERRIDE, LAYER_OFFICIAL, LAYER_CLIENT)


@dataclass
class LayerValue:
    """某一层提供的一个字段取值。"""

    layer: str
    value: Any
    evidence: Optional[Evidence] = None
    confidence: float = 0.0
    reason: str = ""


@dataclass
class KnowledgeRecord:
    """一个实体(精灵/技能/...)的知识记录。"""

    entity_type: str
    entity_id: str
    fields: Dict[str, FieldValue] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {"entity_type": self.entity_type, "entity_id": self.entity_id,
                "fields": {k: v.to_dict() for k, v in self.fields.items()},
                "notes": list(self.notes)}


def merge_field(candidates: Sequence[LayerValue]) -> FieldValue:
    """把多层取值合并成一个带证据的字段值。

    规则:
        1. verified_overrides 层存在时以它为准, 但保留其它层的证据与候选;
        2. 只有一个不同取值 -> 已知;
        3. 多个不同取值 -> 冲突, 值置 UNKNOWN, 候选全留;
        4. 没有候选 -> UNKNOWN。
    """
    if not candidates:
        return FieldValue.unknown("没有任何来源提供该字段")
    evidence: List[Evidence] = []
    for cand in candidates:
        if cand.evidence is not None:
            evidence.append(cand.evidence)
    distinct: List[Any] = []
    for cand in candidates:
        if cand.value is not None and cand.value not in distinct:
            distinct.append(cand.value)
    overrides = [c for c in candidates if c.layer == LAYER_OVERRIDE and c.value is not None]
    if overrides:
        chosen = overrides[0]
        return FieldValue(value=chosen.value, is_known=True,
                          confidence=max(chosen.confidence, 0.9),
                          conflict=len(distinct) > 1,
                          reason=chosen.reason or "人工核验覆盖",
                          candidates=distinct, evidence=evidence)
    if not distinct:
        return FieldValue.unknown("所有来源都未给出取值")
    if len(distinct) == 1:
        best = max(candidates, key=lambda c: (c.confidence, LEVEL_ORDER.get(
            c.evidence.source_level if c.evidence else "C", 0)))
        return FieldValue(value=distinct[0], is_known=True, confidence=best.confidence,
                          conflict=False, reason=best.reason, candidates=distinct,
                          evidence=evidence)
    ordered = sorted(distinct, key=lambda v: (v is None, str(v)))
    return FieldValue(value=None, is_known=False, confidence=0.0, conflict=True,
                      reason=f"多来源取值冲突: {ordered}", candidates=ordered,
                      evidence=evidence)


def merge_records(entity_type: str, entity_id: str, layers: Dict[str, Dict[str, Any]]) -> KnowledgeRecord:
    """按层合并成一条知识记录。

    layers: {"client_static_data": {字段: 取值}, "official_data": {字段: 取值}, ...}
    取值可以是原始值, 也可以是 (值, Evidence) 二元组。
    """
    record = KnowledgeRecord(entity_type=entity_type, entity_id=entity_id)
    field_names: List[str] = []
    for layer in LAYER_ORDER:
        for name in layers.get(layer, {}):
            if name not in field_names:
                field_names.append(name)
    for name in field_names:
        candidates: List[LayerValue] = []
        for layer in LAYER_ORDER:
            if name not in layers.get(layer, {}):
                continue
            raw = layers[layer][name]
            if isinstance(raw, tuple) and len(raw) == 2:
                value, ev = raw
                candidates.append(LayerValue(layer=layer, value=value, evidence=ev,
                                            confidence=ev.confidence if ev else 0.0))
            else:
                candidates.append(LayerValue(layer=layer, value=raw, evidence=None,
                                            confidence=0.0))
        record.fields[name] = merge_field(candidates)
    return record


def trace(field_value: FieldValue) -> List[str]:
    """把一个字段值翻译成人能读的追溯说明。"""
    lines: List[str] = []
    for ev in field_value.evidence:
        lines.append("[{}/{}] 取值 {!r} <- {} ({}) 证据: {}".format(
            ev.layer, ev.source_level, field_value.value, ev.url, ev.collected_at,
            ev.excerpt[:80]))
    if field_value.conflict:
        lines.append("冲突! 候选值: {}".format(field_value.candidates))
    elif not field_value.is_known:
        lines.append("UNKNOWN: {}".format(field_value.reason))
    return lines


__all__ = ["LayerValue", "KnowledgeRecord", "merge_field", "merge_records", "trace",
           "LAYER_CLIENT", "LAYER_OFFICIAL", "LAYER_OVERRIDE", "LAYER_ORDER"]
