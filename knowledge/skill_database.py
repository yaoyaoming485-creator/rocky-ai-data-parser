"""技能知识库(V3.0.1)。

重点: 客户端 SpiritSkillDes 有 6 组重复技能 ID, 其中 5 组记录内容不同。

V3.0.1 修复:
    * 客户端的**全部**重复记录都参与字段冲突比较(不再只取第一条);
    * 外部资料的同字段多值 -> 保留全部候选并标冲突;
    * verified_overrides 层真正接入合并路径(只有显式核验过的值才能定案);
    * 技能学习关系区分"官方确认"与"C 级资料列出的拥有者"。

原始客户端 JSONL 永不修改。
"""
from __future__ import annotations

import os
from typing import Any, Callable, Dict, List, Optional

from knowledge.conflict_resolver import (LAYER_CLIENT, LAYER_OFFICIAL, LAYER_OVERRIDE,
                                        Candidate, KnowledgeRecord, OverrideRecord,
                                        load_overrides, merge_records)
from knowledge.pet_database import ELEMENT_ID_BY_NAME, load_records
from knowledge.rule_evidence import Evidence, FieldValue, make_evidence

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTERNAL_DIR = os.path.join(ROOT, "data", "external")
#: 人工核验覆盖的持久化文件(只有走完核验流程的值才会写进这里)。
OVERRIDES_PATH = os.path.join(EXTERNAL_DIR, "verified_overrides.jsonl")

#: 客户端 SpiritSkillDes 里出现重复且内容冲突的技能 ID(V2.1.3 诊断结论)。
CLIENT_CONFLICT_SKILL_IDS = ("188", "1317", "1335", "1356", "1358", "1579")

#: 客户端技能记录的字段 -> 知识字段名。
CLIENT_FIELD_MAP = (("name", "name"), ("power", "power"), ("ppMax", "pp"),
                    ("speed", "speed"), ("attackType", "attack_type"),
                    ("damageType", "damage_type"), ("property", "property"),
                    ("description", "description"))

#: 外部技能记录的字段 -> 知识字段名。
EXTERNAL_FIELD_MAP = (("name", "name"), ("power", "power"), ("pp", "pp"),
                       ("speed", "speed"), ("skill_type", "skill_type"),
                       ("type_text", "type_text"), ("description", "description"))


class SkillDatabase:
    """技能知识库。"""

    def __init__(self, external_dir: str = EXTERNAL_DIR,
                 client_lookup: Optional[Callable[[str], List[Dict[str, Any]]]] = None,
                 overrides_path: str = ""):
        self.external_dir = external_dir
        self.records: List[Dict[str, Any]] = load_records(
            os.path.join(external_dir, "official_skills.jsonl"))
        self._by_id: Dict[str, List[Dict[str, Any]]] = {}
        for rec in self.records:
            if rec.get("entity_id"):
                self._by_id.setdefault(str(rec["entity_id"]), []).append(rec)
        self._client_lookup = client_lookup
        self.overrides_path = overrides_path or OVERRIDES_PATH
        self._overrides: List[OverrideRecord] = load_overrides(self.overrides_path)

    # ---------- 核验覆盖 ----------
    def overrides(self) -> List[OverrideRecord]:
        """全部人工核验覆盖记录。"""
        return list(self._overrides)

    def overrides_for(self, skill_id: Any) -> List[OverrideRecord]:
        return [o for o in self._overrides
                if o.entity_type == "skill" and str(o.entity_id) == str(skill_id)]

    # ---------- 查询 ----------
    def external_by_id(self, skill_id: Any) -> List[Dict[str, Any]]:
        return list(self._by_id.get(str(skill_id), []))

    def client_by_id(self, skill_id: Any) -> List[Dict[str, Any]]:
        if self._client_lookup is None:
            return []
        return list(self._client_lookup(str(skill_id)))

    def _evidence_of(self, rec: Dict[str, Any]) -> List[Evidence]:
        """一条外部记录的**全部**来源证据(source + sources)。"""
        out: List[Evidence] = []
        primary = make_evidence(rec.get("source"))
        if primary is not None:
            out.append(primary)
        for extra in rec.get("sources", []) or []:
            ev = make_evidence(extra)
            if ev is not None:
                out.append(ev)
        return out

    def element_of(self, skill_id: Any) -> FieldValue:
        """技能 -> 属性 id 列表(带证据)。不同来源不一致时标冲突。"""
        sets: List[str] = []
        evidence: List[Evidence] = []
        for rec in self.external_by_id(skill_id):
            ids = sorted(str(i) for i in rec.get("element_ids", []))
            if not ids:
                continue
            key = ",".join(ids)
            if key not in sets:
                sets.append(key)
            evidence.extend(self._evidence_of(rec))
        if not sets:
            return FieldValue.unknown("公开资料中没有技能 {} 的系别记录".format(skill_id))
        if len(sets) > 1:
            return FieldValue(value=None, is_known=False, confidence=0.0, conflict=True,
                              reason="不同来源给出的系别不一致: {}".format(sets),
                              candidates=sets, evidence=evidence)
        ids = sets[0].split(",")
        return FieldValue(value=ids, is_known=True, confidence=0.7, conflict=False,
                          candidates=ids, evidence=evidence,
                          reason="双属性" if len(ids) > 1 else "单属性")

    def external_field(self, skill_id: Any, name: str) -> FieldValue:
        """取外部来源的某字段: 同值合并证据, 异值标冲突。"""
        values: List[Any] = []
        evidence: List[Evidence] = []
        for rec in self.external_by_id(skill_id):
            if name not in rec:
                continue
            value = rec.get(name)
            if value is None:
                continue
            if value not in values:
                values.append(value)
            evidence.extend(self._evidence_of(rec))
        if not values:
            return FieldValue.unknown("公开资料没有给出技能 {} 的 {}".format(skill_id, name))
        if len(values) > 1:
            return FieldValue(value=None, is_known=False, confidence=0.0, conflict=True,
                              reason="外部来源对该字段给出多个取值: {}".format(values),
                              candidates=values, evidence=evidence)
        return FieldValue(value=values[0], is_known=True, confidence=0.7, conflict=False,
                          candidates=values, evidence=evidence)

    def _external_field(self, skill_id: str, name: str) -> Optional[tuple]:
        """兼容旧接口: 返回 (取值, 证据); 有冲突时返回 (None, 证据列表)。"""
        fv = self.external_field(skill_id, name)
        if not fv.is_known:
            return None
        return (fv.value, fv.evidence[0] if fv.evidence else None)

    def skill(self, skill_id: Any) -> KnowledgeRecord:
        """把客户端静态数据、外部资料与核验覆盖合并成一条技能知识记录。"""
        sid = str(skill_id)
        client_records = self.client_by_id(sid)
        client: Dict[str, Any] = {}
        for field, target in CLIENT_FIELD_MAP:
            cands: List[Candidate] = []
            for rec in client_records:
                value = rec.get(field)
                if value is None:
                    continue
                if not any(str(c.value) == str(value) for c in cands):
                    cands.append(Candidate(value=value))
            if cands:
                client[target] = cands
        external: Dict[str, Any] = {}
        for rec in self.external_by_id(sid):
            evs = self._evidence_of(rec)
            ev = evs[0] if evs else None
            for src_key, target in EXTERNAL_FIELD_MAP:
                value = rec.get(src_key)
                if value is None:
                    continue
                cands = external.setdefault(target, [])
                if not any(str(c.value) == str(value) for c in cands):
                    cands.append(Candidate(value=value, evidence=ev,
                                          confidence=ev.confidence if ev else 0.0))
        element = self.element_of(sid)
        if element.is_known:
            external["element_id"] = [Candidate(value=element.value, evidence=ev)
                                       for ev in (element.evidence or [])] or None
        overrides: Dict[str, Any] = {}
        for ov in self.overrides_for(sid):
            cands = overrides.setdefault(ov.field, [])
            cands.append(Candidate(value=ov.value, evidence=ov.evidence(),
                                  confidence=0.95, reason="人工核验覆盖"))
        return merge_records("skill", sid, {LAYER_CLIENT: client,
                                          LAYER_OFFICIAL: external,
                                          LAYER_OVERRIDE: overrides})

    def conflict_report(self, skill_id: Any) -> Dict[str, Any]:
        """对比客户端的重复记录与公开资料, 说明冲突字段的取值来源。"""
        sid = str(skill_id)
        client_records = self.client_by_id(sid)
        out: Dict[str, Any] = {"skill_id": sid,
                               "client_record_count": len(client_records),
                               "client_values": {}, "external_values": {},
                               "overrides": [],
                               "conflicts": []}
        for field, target in CLIENT_FIELD_MAP:
            values = []
            for rec in client_records:
                v = rec.get(field)
                if v is not None and v not in values:
                    values.append(v)
            if len(values) > 1:
                out["client_values"][target] = values
                out["conflicts"].append(target)
        for field in ("power", "pp", "speed", "description"):
            fv = self.external_field(sid, field)
            if fv.is_known:
                out["external_values"][field] = fv.value
            elif fv.conflict:
                out["external_values"][field] = fv.candidates
                out["conflicts"].append(field)
        for ov in self.overrides_for(sid):
            out["overrides"].append(ov.to_dict())
        return out

    def learning_relation(self, skill_id: Any) -> Dict[str, Any]:
        """技能学习关系: 区分官方确认 / C 级资料列出的拥有者 / 尚未覆盖。"""
        sid = str(skill_id)
        official: List[Dict[str, Any]] = []
        community: List[Dict[str, Any]] = []
        for rec in self.external_by_id(sid):
            owners = rec.get("owners") or []
            if not owners:
                continue
            evs = self._evidence_of(rec)
            level = evs[0].source_level if evs else "C"
            bucket = official if level == "A" else community
            for owner in owners:
                bucket.append({"spirit_id": owner.get("spirit_id"),
                               "name": owner.get("name"),
                               "source_level": level,
                               "source_url": evs[0].url if evs else ""})
        if official:
            coverage = "official_confirmed"
        elif community:
            coverage = "community_listed"
        else:
            coverage = "uncovered"
        return {"skill_id": sid, "coverage": coverage,
                "official_confirmed": official,
                "community_listed": community,
                "note": "C 级资料列出的拥有者不等于官方确认的完整学习关系"}

    def owners(self, skill_id: Any) -> List[Dict[str, Any]]:
        """可以学习该技能的精灵清单(公开资料详情页)。"""
        relation = self.learning_relation(skill_id)
        return relation["official_confirmed"] + relation["community_listed"]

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

    def coverage(self) -> Dict[str, Any]:
        total = len(self._by_id)
        with_power = sum(1 for recs in self._by_id.values()
                         for r in recs if r.get("power") is not None)
        return {"skills_with_external_records": total,
                "records_with_power": with_power,
                "verified_overrides": len(self._overrides)}


__all__ = ["SkillDatabase", "CLIENT_CONFLICT_SKILL_IDS", "ELEMENT_ID_BY_NAME",
           "OVERRIDES_PATH"]
