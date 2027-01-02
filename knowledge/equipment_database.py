"""装备与道具知识库(V3.0 第一阶段)。

客户端已有:
    * spiritEquipment_conf.EquipmentDes  136 条(名称 / 等级 / 价格, 没有属性加成数值)
    * ItemConfig.Item 7628 条
外部公开资料目前**没有**找到可用的装备效果说明页面, 因此:
    * 装备属性加成、被动效果、适用范围一律 UNKNOWN;
    * 只提供"客户端记录 + 外部证据索引"的骨架, 后续有证据再补。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from knowledge.pet_database import load_records
from knowledge.rule_evidence import FieldValue

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTERNAL_DIR = os.path.join(ROOT, "data", "external")
TABLES_DIR = os.path.join(ROOT, "data", "parsed", "tables")

#: 没有证据时必须显式标出的字段。
UNKNOWN_FIELDS = ("stat_bonus", "passive_effect", "equip_scope", "use_condition",
                  "hp_restore", "pp_restore", "cure_status", "battle_limit")


class EquipmentDatabase:
    """装备与道具知识库。"""

    def __init__(self, external_dir: str = EXTERNAL_DIR, tables_dir: str = TABLES_DIR):
        self.external_dir = external_dir
        self.equipment_rows: List[Dict[str, Any]] = load_records(
            os.path.join(tables_dir, "spiritEquipment_conf.EquipmentDes.jsonl"))
        self.item_rows: List[Dict[str, Any]] = load_records(
            os.path.join(tables_dir, "ItemConfig.Item.jsonl"))
        self.evidence: List[Dict[str, Any]] = []
        for rec in load_records(os.path.join(external_dir, "official_status_effects.jsonl")):
            if rec.get("entity_type") == "equipment_effect":
                self.evidence.append(rec)

    def equipment_by_name(self, name: str) -> List[Dict[str, Any]]:
        target = str(name).strip()
        return [r for r in self.equipment_rows if str(r.get("name", "")).strip() == target]

    def item_by_name(self, name: str) -> List[Dict[str, Any]]:
        target = str(name).strip()
        return [r for r in self.item_rows if str(r.get("Name", r.get("name", ""))).strip() == target]

    def equipment(self, name: str) -> Dict[str, Any]:
        """一条装备知识记录; 没有证据的字段一律 UNKNOWN。"""
        rows = self.equipment_by_name(name)
        out: Dict[str, Any] = {"name": name,
                                "client_records": rows,
                                "client_record_count": len(rows),
                                "evidence_count": 0,
                                "fields": {}}
        for field in UNKNOWN_FIELDS:
            out["fields"][field] = FieldValue.unknown(
                "未找到公开的装备效果说明, 保持 UNKNOWN").to_dict()
        return out

    def coverage(self) -> Dict[str, Any]:
        return {"equipment_records": len(self.equipment_rows),
                "item_records": len(self.item_rows),
                "external_evidence_records": len(self.evidence)}


__all__ = ["EquipmentDatabase", "UNKNOWN_FIELDS"]
