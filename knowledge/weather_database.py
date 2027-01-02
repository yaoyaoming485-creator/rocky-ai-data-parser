"""天气 / 环境效果知识库(V3.0 第一阶段)。

客户端 CombatConfig.xml 里已经有 26 条官方环境规则(带 tooltip 原文), 属于客户端静态数据;
公开资料只提供佐证(某个技能说明里提到过该天气)。
规则的精确生效对象与倍率在官方没有给出前保持 UNKNOWN。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from knowledge.pet_database import load_records
from knowledge.rule_evidence import FieldValue, make_evidence

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTERNAL_DIR = os.path.join(ROOT, "data", "external")
COMBAT_RULES = os.path.join(ROOT, "data", "parsed", "combat_rules.json")


class WeatherDatabase:
    """天气/环境效果知识库。"""

    def __init__(self, external_dir: str = EXTERNAL_DIR,
                 combat_rules_path: str = COMBAT_RULES):
        self.external_dir = external_dir
        self.records: List[Dict[str, Any]] = load_records(
            os.path.join(external_dir, "official_weather_effects.jsonl"))
        self._by_name: Dict[str, List[Dict[str, Any]]] = {}
        for rec in self.records:
            name = str(rec.get("name", "")).strip()
            if name:
                self._by_name.setdefault(name, []).append(rec)
        self.client_rules: List[Dict[str, Any]] = []
        if os.path.isfile(combat_rules_path):
            with open(combat_rules_path, encoding="utf-8") as fh:
                self.client_rules = json.load(fh).get("rules", [])

    def rule(self, rule_id: Any) -> Optional[Dict[str, Any]]:
        for rule in self.client_rules:
            if str(rule.get("id")) == str(rule_id):
                return rule
        return None

    def evidence_for(self, name: str) -> List[Dict[str, Any]]:
        return list(self._by_name.get(str(name).strip(), []))

    def names(self) -> List[str]:
        out = []
        for rec in self.client_rules:
            tooltip = str(rec.get("tooltip", ""))
            head = tooltip.split("：", 1)[0].strip() if "：" in tooltip else tooltip
            if head and head not in out:
                out.append(head)
        for name in sorted(self._by_name):
            if name not in out:
                out.append(name)
        return out

    def weather(self, name: str) -> Dict[str, Any]:
        """一条天气知识记录; 机制字段无证据时显式 UNKNOWN。"""
        evidence = self.evidence_for(name)
        matched = [r for r in self.client_rules
                    if str(r.get("tooltip", "")).startswith(name)]
        out: Dict[str, Any] = {"name": name,
                                "client_rule_ids": [r.get("id") for r in matched],
                                "client_tooltips": [r.get("tooltip") for r in matched],
                                "evidence_count": len(evidence),
                                "sources": [],
                                "fields": {
                                    "affected_skills": FieldValue.unknown(
                                        "官方未给出受影响技能清单").to_dict(),
                                    "multiplier": FieldValue.unknown(
                                        "官方未给出倍率, 不编造").to_dict(),
                                    "duration": FieldValue.unknown(
                                        "官方未给出持续回合").to_dict(),
                                }}
        for rec in evidence:
            ev = make_evidence(rec.get("source"))
            if ev is not None:
                out["sources"].append(ev.to_dict())
        return out

    def coverage(self) -> Dict[str, Any]:
        return {"client_rule_count": len(self.client_rules),
                "external_weather_names": len(self._by_name),
                "evidence_records": len(self.records)}


__all__ = ["WeatherDatabase"]
