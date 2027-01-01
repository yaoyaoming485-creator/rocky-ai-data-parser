"""明曦静态目录: 从已解析数据建立可查询索引。

只读、纯内存; 数据来自 AngelConfig.xml / CombatConfig.xml 的解析结果。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from parser.angel_parser import parse_angel_config
from parser.combat_parser import parse_combat_config

# SpiritDes 中原名保留、但语义未标注的数值字段
RAW_STAT_FIELDS = ("mg", "mk", "mspeed", "fy", "wg", "sd", "sm")


def flatten_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """归一化记录形态。

    解析结果里有两种形态:
        * 类型化模型: 平铺字典 ({"id": "1", "name": "..."})
        * 通用行:     {"element": "EquipmentDes", "values": {...}}
    索引时必须先归一化, 否则通用行取不到字段(曾经导致装备/道具只索引到 1 条)。
    """
    if isinstance(record, dict) and "values" in record and "element" in record:
        inner = record["values"]
        return inner if isinstance(inner, dict) else {}
    return record if isinstance(record, dict) else {}


class MingXiCatalog:
    """静态目录(精灵/技能/装备/天气规则)。"""

    def __init__(self, records: Dict[str, List[Dict[str, Any]]],
                 combat: Optional[Dict[str, Any]] = None):
        self.records = records
        self.combat = combat or {}

        def rows(key):
            return [flatten_record(r) for r in records.get(key, [])]

        self.spirits = {str(r.get("id")): r for r in rows("spirit_conf.SpiritDes")}
        self.skins = rows("spirit_conf.spiritSkinDes")
        self.elements = {str(r.get("id")): r.get("name")
                         for r in rows("spirit_conf.PropertyDes")}
        self.spirit_groups = {str(r.get("id")): r.get("name")
                              for r in rows("spirit_conf.groupTypeDes")}
        self.skills = {str(r.get("id")): r
                       for r in rows("spiritSkill_conf.SpiritSkillDes")}
        self.skill_status = {str(r.get("id")): r.get("name")
                              for r in rows("spiritSkill_conf.PropertyDes")}
        self.talents = rows("spiritSkill_conf.talentDes")
        self.equipment = {str(r.get("id")): r
                          for r in rows("spiritEquipment_conf.EquipmentDes")}
        self.equipment_properties = {str(r.get("id")): r.get("name")
                                     for r in rows("spiritEquipment_conf.PropertyDes")}
        self.items = {str(r.get("ID")): r for r in rows("ItemConfig.Item")}

    @classmethod
    def from_snapshot(cls, snapshot_dir: Path) -> "MingXiCatalog":
        snapshot_dir = Path(snapshot_dir)
        angel = parse_angel_config(snapshot_dir / "AngelConfig.xml")
        combat_path = snapshot_dir / "CombatConfig.xml"
        combat = parse_combat_config(combat_path) if combat_path.is_file() else {}
        return cls(angel["typed_records"], combat)

    # ---------- 查询 ----------
    def spirit(self, spirit_id: Any) -> Optional[Dict[str, Any]]:
        return self.spirits.get(str(spirit_id))

    def skill(self, skill_id: Any) -> Optional[Dict[str, Any]]:
        return self.skills.get(str(skill_id))

    def element_name(self, element_id: Any) -> Optional[str]:
        return self.elements.get(str(element_id))

    def status_name(self, status_id: Any) -> Optional[str]:
        return self.skill_status.get(str(status_id))

    def equipment_property_name(self, prop_id: Any) -> Optional[str]:
        return self.equipment_properties.get(str(prop_id))

    def weather_rules(self) -> List[Dict[str, Any]]:
        return list(self.combat.get("rules", []))

    def weather_rule(self, rule_id: Any) -> Optional[Dict[str, Any]]:
        for rule in self.weather_rules():
            if str(rule.get("id")) == str(rule_id):
                return rule
        return None

    def stats(self) -> Dict[str, Any]:
        return {
            "spirits": len(self.spirits),
            "skills": len(self.skills),
            "equipment": len(self.equipment),
            "items": len(self.items),
            "elements": len(self.elements),
            "skill_status_effects": len(self.skill_status),
            "equipment_properties": len(self.equipment_properties),
            "weather_rules": len(self.weather_rules()),
        }


__all__ = ["MingXiCatalog", "RAW_STAT_FIELDS", "flatten_record"]
