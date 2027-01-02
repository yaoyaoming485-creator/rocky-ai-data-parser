"""多来源冲突解决(V3.0.1)。

三层数据结构(任务书要求):
    client_static_data  客户端静态数据(明曦配置解析结果, 永不修改)
    official_data       外部公开资料(官方 A 级 / 社区 C 级)
    verified_overrides  人工核验过的覆盖(必须自带证据)

硬约束:
    * 禁止 new_data.update(old_data) 这种静默覆盖;
    * 多个来源取值不同 -> 标记冲突, 保留全部候选, 字段值置 UNKNOWN;
    * 没有证据的字段保持 UNKNOWN;
    * 每个取值都能追溯到来源;
    * **C 级外部资料不能自动升格成 verified_overrides** —— 只有走完显式核验流程的
      值才能进 overrides 层;
    * 多条 verified_override 自身互相冲突时, 同样标 UNKNOWN 并报冲突, 不能取第一条。
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from knowledge.rule_evidence import Evidence, FieldValue, LEVEL_ORDER

LAYER_CLIENT = "client_static_data"
LAYER_OFFICIAL = "official_data"
LAYER_OVERRIDE = "verified_overrides"
LAYER_ORDER = (LAYER_OVERRIDE, LAYER_OFFICIAL, LAYER_CLIENT)


@dataclass
class Candidate:
    """某一层给出的一个候选取值。"""

    value: Any
    evidence: Optional[Evidence] = None
    confidence: float = 0.0
    reason: str = ""


@dataclass
class LayerValue:
    """某一层提供的一个字段取值(带层标记)。"""

    layer: str
    value: Any
    evidence: Optional[Evidence] = None
    confidence: float = 0.0
    reason: str = ""


@dataclass
class OverrideRecord:
    """一条人工核验过的覆盖(verified_overrides 层的持久化结构)。"""

    entity_type: str
    entity_id: str
    field: str
    value: Any
    verified_by: str = ""
    verified_at: str = ""
    evidence_url: str = ""
    note: str = ""
    source_level: str = "A"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OverrideRecord":
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in known})

    def evidence(self) -> Evidence:
        return Evidence(url=self.evidence_url,
                        title=self.note or "verified override",
                        source_level=self.source_level,
                        collected_at=self.verified_at,
                        method="manual_verification",
                        game_version="UNKNOWN",
                        excerpt=self.note,
                        confidence=0.95,
                        layer=LAYER_OVERRIDE)


def load_overrides(path: str) -> List[OverrideRecord]:
    """读 verified_overrides 持久化文件; 文件不存在返回空列表。"""
    out: List[OverrideRecord] = []
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(OverrideRecord.from_dict(json.loads(line)))
    return out


def save_overrides(path: str, records: Sequence[OverrideRecord]) -> str:
    """写 verified_overrides 持久化文件。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec.to_dict(), ensure_ascii=False) + "\n")
    return path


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


def _normalize(layer: str, raw: Any) -> List[LayerValue]:
    """把一层的原始取值展开成候选列表。

    支持三种写法:
        * 普通值 -> 单个候选;
        * (值, Evidence) 二元组 -> 单个候选(带证据);
        * Candidate 列表 -> 多个候选(同一层内部就存在冲突, 全部保留)。
    """
    out: List[LayerValue] = []

    def _one(item: Any) -> LayerValue:
        if isinstance(item, Candidate):
            return LayerValue(layer=layer, value=item.value, evidence=item.evidence,
                              confidence=item.confidence, reason=item.reason)
        if isinstance(item, tuple) and len(item) == 2 and isinstance(item[1], Evidence):
            ev = item[1]
            return LayerValue(layer=layer, value=item[0], evidence=ev,
                              confidence=ev.confidence, reason=ev.excerpt)
        return LayerValue(layer=layer, value=item, evidence=None, confidence=0.0)

    if isinstance(raw, Candidate):
        out.append(_one(raw))
    elif isinstance(raw, tuple) and len(raw) == 2 and isinstance(raw[1], Evidence):
        out.append(_one(raw))
    elif isinstance(raw, list) and raw and all(isinstance(x, Candidate) for x in raw):
        out.extend(_one(x) for x in raw)
    else:
        out.append(_one(raw))
    return out


def merge_field(candidates: Sequence[LayerValue]) -> FieldValue:
    """把多层取值合并成一个带证据的字段值。

    规则:
        1. verified_overrides 层存在且只有**一个**不同取值 -> 以它为准,
           但保留其它层的证据与候选;
        2. verified_overrides 层自身有多个不同取值 -> 冲突, 值置 UNKNOWN;
        3. 只有一个不同取值 -> 已知;
        4. 多个不同取值 -> 冲突, 值置 UNKNOWN, 候选全留;
        5. 没有候选 -> UNKNOWN。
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

    override_cands = [c for c in candidates
                      if c.layer == LAYER_OVERRIDE and c.value is not None]
    override_values: List[Any] = []
    for c in override_cands:
        if c.value not in override_values:
            override_values.append(c.value)
    if len(override_values) > 1:
        return FieldValue(value=None, is_known=False, confidence=0.0, conflict=True,
                          reason="多条核验覆盖互相冲突: {}".format(override_values),
                          candidates=override_values, evidence=evidence)
    if len(override_values) == 1:
        chosen = override_cands[0]
        return FieldValue(value=override_values[0], is_known=True,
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
                      reason="多来源取值冲突: {}".format(ordered), candidates=ordered,
                      evidence=evidence)


def merge_records(entity_type: str, entity_id: str, layers: Dict[str, Dict[str, Any]]) -> KnowledgeRecord:
    """按层合并成一条知识记录。

    layers: {"client_static_data": {字段: 取值}, "official_data": {字段: 取值}, ...}
    取值可以是普通值、(值, Evidence) 二元组, 或 Candidate 列表(同层多候选)。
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
            candidates.extend(_normalize(layer, layers[layer][name]))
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


__all__ = ["Candidate", "LayerValue", "KnowledgeRecord", "OverrideRecord", "merge_field",
           "merge_records", "trace", "load_overrides", "save_overrides",
           "LAYER_CLIENT", "LAYER_OFFICIAL", "LAYER_OVERRIDE", "LAYER_ORDER"]
