"""异常状态知识库(V3.0 第一阶段)。

状态清单来自客户端 spiritSkill_conf/PropertyDes(13 项, 客户端静态数据);
触发条件 / 持续回合 / 结束条件 / 是否可叠加 / 免疫规则, 在没有官方证据前一律 UNKNOWN。
公开资料只提供"某个技能说明里提到过该状态"这一级别的证据, 不做机制推断。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from knowledge.pet_database import load_records
from knowledge.rule_evidence import FieldValue, make_evidence

EXTERNAL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "data", "external")

#: 客户端 spiritSkill_conf/PropertyDes 的 13 项异常状态。
CLIENT_STATUS_NAMES = ("睡眠", "麻醉", "烧伤", "冰冻", "中毒", "剧毒", "混乱",
                        "恐惧", "寄生", "诅咒", "迷惑", "恶梦", "束缚")

#: 客户端没有说明、必须靠外部证据才能确定的机制字段。
MECHANIC_FIELDS = ("trigger", "duration", "target", "end_condition",
                   "stackable", "immunity_rule")


class StatusDatabase:
    """异常状态知识库。"""

    def __init__(self, external_dir: str = EXTERNAL_DIR):
        self.external_dir = external_dir
        self.records: List[Dict[str, Any]] = load_records(
            os.path.join(external_dir, "official_status_effects.jsonl"))
        self._by_name: Dict[str, List[Dict[str, Any]]] = {}
        for rec in self.records:
            name = str(rec.get("name", "")).strip()
            if name:
                self._by_name.setdefault(name, []).append(rec)

    def names(self) -> List[str]:
        merged = list(CLIENT_STATUS_NAMES)
        for name in sorted(self._by_name):
            if name not in merged:
                merged.append(name)
        return merged

    def evidence_for(self, name: str) -> List[Dict[str, Any]]:
        return list(self._by_name.get(str(name).strip(), []))

    def status(self, name: str) -> Dict[str, Any]:
        """返回一条状态知识记录; 机制字段没有证据时显式 UNKNOWN。"""
        evidence = self.evidence_for(name)
        out: Dict[str, Any] = {"name": name,
                                "in_client_table": name in CLIENT_STATUS_NAMES,
                                "evidence_count": len(evidence),
                                "sources": [], "fields": {}}
        for rec in evidence:
            ev = make_evidence(rec.get("source"))
            if ev is not None:
                out["sources"].append(ev.to_dict())
        for field in MECHANIC_FIELDS:
            out["fields"][field] = FieldValue.unknown(
                "公开资料只提到该状态出现, 未给出机制描述").to_dict()
        out["fields"]["mentioned_by"] = [rec.get("skill_id") for rec in evidence
                                         if rec.get("skill_id")]
        return out

    def coverage(self) -> Dict[str, Any]:
        return {"client_status_count": len(CLIENT_STATUS_NAMES),
                "external_status_names": len(self._by_name),
                "evidence_records": len(self.records)}


__all__ = ["StatusDatabase", "CLIENT_STATUS_NAMES", "MECHANIC_FIELDS"]
