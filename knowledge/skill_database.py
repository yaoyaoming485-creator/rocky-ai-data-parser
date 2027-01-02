"""技能知识库(V3.0 第一阶段)。

重点: 客户端 SpiritSkillDes 有 6 组重复技能 ID, 其中 5 组记录内容不同。
公开资料若能确认冲突字段, 这里用 verified_overrides 层记录校准结果,
**原始客户端记录始终保留**, 不改写 data/parsed/tables/*.jsonl。
"""
from __future__ import annotations

import os
from typing import Any, Callable, Dict, List, Optional

from knowledge.conflict_resolver import (LAYER_CLIENT, LAYER_OFFICIAL,
                                        KnowledgeRecord, merge_records)
from knowledge.pet_database import ELEMENT_ID_BY_NAME, load_records
from knowledge.rule_evidence import Evidence, FieldValue, make_evidence

EXTERNAL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "data", "external")

#: 客户端 SpiritSkillDes 里出现重复且内容冲突的技能 ID(V2.1.3 诊断结论)。
CLIENT_CONFLICT_SKILL_IDS = ("188", "1317", "1335", "1356", "1358", "1579")


class SkillDatabase:
    """技能知识库。"""

    def __init__(self, external_dir: str = EXTERNAL_DIR,
                 client_lookup: Optional[Callable[[str], List[Dict[str, Any]]]] = None):
        self.external_dir = external_dir
        self.records: List[Dict[str, Any]] = load_records(
            os.path.join(external_dir, "official_skills.jsonl"))
        self._by_id: Dict[str, List[Dict[str, Any]]] = {}
        for rec in self.records:
            if rec.get("entity_id"):
                self._by_id.setdefault(str(rec["entity_id"]), []).append(rec)
        self._client_lookup = client_lookup

    # ---------- 查询 ----------
    def external_by_id(self, skill_id: Any) -> List[Dict[str, Any]]:
        return list(self._by_id.get(str(skill_id), []))

    def client_by_id(self, skill_id: Any) -> List[Dict[str, Any]]:
        if self._client_lookup is None:
            return []
        return list(self._client_lookup(str(skill_id)))

    def element_of(self, skill_id: Any) -> FieldValue:
        """技能 -> 属性 id。"""
        values: List[str] = []
        evidence: List[Evidence] = []
        for rec in self.external_by_id(skill_id):
            ids = [str(i) for i in rec.get("element_ids", [])]
            if len(ids) != 1:
                continue
            if ids[0] not in values:
                values.append(ids[0])
            ev = make_evidence(rec.get("source"))
            if ev is not None:
                evidence.append(ev)
        if not values:
            return FieldValue.unknown("公开资料中没有技能 {} 的系别记录".format(skill_id))
        if len(values) > 1:
            return FieldValue(value=None, is_known=False, confidence=0.0, conflict=True,
                              reason="公开资料给出多个系别: {}".format(values),
                              candidates=sorted(values), evidence=evidence)
        return FieldValue(value=values[0], is_known=True, confidence=0.7,
                          conflict=False, candidates=values, evidence=evidence)

    def owners(self, skill_id: Any) -> List[Dict[str, Any]]:
        """可以学习该技能的精灵清单(来自公开资料详情页的"拥有该技能的精灵")。"""
        for rec in self.external_by_id(skill_id):
            owners = rec.get("owners")
            if owners:
                return list(owners)
        return []

    def skills_of_spirit(self, spirit_id: Any) -> List[Dict[str, Any]]:
        """某只精灵可学习的技能(公开资料里出现过该技能的详情页)。"""
        out = []
        for rec in self.records:
            for owner in rec.get("owners", []) or []:
                if str(owner.get("spirit_id")) == str(spirit_id):
                    out.append({"skill_id": rec.get("entity_id"),
                                "skill_name": rec.get("name"),
                                "source": rec.get("source")})
                    break
        return out

    def _external_field(self, skill_id: str, name: str) -> Optional[tuple]:
        """取外部来源的某字段值与证据(返回 (值, Evidence) 或 None)。"""
        for rec in self.external_by_id(skill_id):
            if name not in rec:
                continue
            value = rec.get(name)
            if value is None:
                continue
            ev = make_evidence(rec.get("source"))
            return value, ev
        return None

    def skill(self, skill_id: Any) -> KnowledgeRecord:
        """把客户端静态数据与公开资料合并成一条技能知识记录。"""
        sid = str(skill_id)
        client: Dict[str, Any] = {}
        client_records = self.client_by_id(sid)
        for rec in client_records:
            for key in ("name", "power", "ppMax", "speed", "attackType", "damageType",
                        "property", "description"):
                if key not in client:
                    client[key] = rec.get(key)
        external: Dict[str, Any] = {}
        for rec in self.external_by_id(sid):
            for src_key, dst_key in (("name", "name"), ("power", "power"), ("pp", "pp"),
                                     ("speed", "speed"), ("skill_type", "skill_type"),
                                     ("type_text", "type_text"),
                                     ("description", "description")):
                if dst_key not in external and rec.get(src_key) is not None:
                    value = rec.get(src_key)
                    ev = make_evidence(rec.get("source"))
                    external[dst_key] = (value, ev)
        element = self.element_of(sid)
        if element.is_known:
            external["element_id"] = (element.value, element.evidence[0] if element.evidence else None)
        return merge_records("skill", sid, {LAYER_CLIENT: client, LAYER_OFFICIAL: external})

    def conflict_report(self, skill_id: Any) -> Dict[str, Any]:
        """对比客户端的重复记录与公开资料, 说明冲突字段的取值来源。"""
        sid = str(skill_id)
        client_records = self.client_by_id(sid)
        out: Dict[str, Any] = {"skill_id": sid,
                               "client_record_count": len(client_records),
                               "client_values": {}, "external_values": {},
                               "conflicts": []}
        for field in ("power", "ppMax", "speed", "description", "property"):
            values = []
            for rec in client_records:
                v = rec.get(field)
                if v is not None and v not in values:
                    values.append(v)
            if len(values) > 1:
                out["client_values"][field] = values
                out["conflicts"].append(field)
        for field in ("power", "pp", "speed", "description"):
            got = self._external_field(sid, field)
            if got is not None:
                out["external_values"][field] = got[0]
        return out

    def coverage(self) -> Dict[str, Any]:
        total = len(self._by_id)
        with_power = sum(1 for recs in self._by_id.values()
                         for r in recs if r.get("power") is not None)
        return {"skills_with_external_records": total,
                "records_with_power": with_power}


__all__ = ["SkillDatabase", "CLIENT_CONFLICT_SKILL_IDS", "ELEMENT_ID_BY_NAME"]
