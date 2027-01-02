"""统一 Battle State 数据模型。

设计原则(与项目安全边界一致):
    1. 每个字段都带来源(provenance): 取自哪个文件/表的哪一行, 或标记 UNKNOWN;
    2. 静态可得的(精灵档案、技能目录、装备目录、天气规则)与运行时才有的
       (HP/PP/buff/行动顺序)严格分开, 后者缺失时一律 UNKNOWN;
    3. **不做任何数值或语义推测**: 源文件没给出的换算关系不猜, 例如
       SpiritDes 的 mg/mk/mspeed/fy/wg/sd/sm 七个数值字段, 源文件未说明它们
       对应哪条属性(见 spiritEquipment_conf/PropertyDes 的 10 条属性),
       因此只按原名保留, 标注"语义 UNKNOWN";
    4. 系别映射同样不猜: 系别表存在(21 项), 但精灵记录里没有指向它的字段,
       所以 SpiritState.element 默认 UNKNOWN。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

UNKNOWN = "UNKNOWN"


@dataclass
class Field:
    """带来源标记的字段值。

    V3.1 扩展(向后兼容): 新增 status / confidence / confirmed_by_user / source /
    candidates 五个属性, 全部带默认值, **不改变 to_dict() 的既有形状**(旧契约与旧测试不动),
    观测语义通过 to_observation_dict() 单独输出。
    """

    value: Any = UNKNOWN
    provenance: Optional[str] = None      # 例: "spirit_conf.SpiritDes[id=3262]"
    note: Optional[str] = None
    status: str = "unknown"              # observed/confirmed/inferred/unknown/conflict
    confidence: float = 0.0
    confirmed_by_user: bool = False
    source: Optional[Dict[str, Any]] = None
    candidates: List[Any] = field(default_factory=list)

    @classmethod
    def unknown(cls, note: Optional[str] = None) -> "Field":
        return cls(value=UNKNOWN, provenance=None, note=note)

    @classmethod
    def observed(cls, value: Any, provenance: str, note: Optional[str] = None) -> "Field":
        return cls(value=value, provenance=provenance, note=note)

    @classmethod
    def from_observation(cls, value: Any, status: str = "observed",
                         confidence: float = 0.0, confirmed_by_user: bool = False,
                         provenance: Optional[str] = None, note: Optional[str] = None,
                         source: Optional[Dict[str, Any]] = None,
                         candidates: Optional[List[Any]] = None) -> "Field":
        """由观测字段构造(状态/置信度/是否用户确认)。"""
        return cls(value=value, provenance=provenance, note=note, status=status,
                   confidence=confidence, confirmed_by_user=confirmed_by_user,
                   source=source, candidates=list(candidates or []))

    @property
    def is_known(self) -> bool:
        return self.provenance is not None

    @property
    def is_confirmed(self) -> bool:
        return self.status == "confirmed" or self.confirmed_by_user

    def to_dict(self) -> Dict[str, Any]:
        return {"value": self.value, "provenance": self.provenance, "note": self.note}

    def to_observation_dict(self) -> Dict[str, Any]:
        """观测语义完整形状(供面板与 JSON 导出)。"""
        return {
            "value": self.value,
            "status": self.status,
            "confidence": self.confidence,
            "confirmed_by_user": self.confirmed_by_user,
            "source": self.source or {},
            "provenance": self.provenance,
            "note": self.note,
            "candidates": list(self.candidates),
        }


@dataclass
class SkillState:
    """一个技能在当前战局中的状态。"""

    skill_id: Field = field(default_factory=Field.unknown)
    name: Field = field(default_factory=Field.unknown)
    description: Field = field(default_factory=Field.unknown)
    power: Field = field(default_factory=Field.unknown)        # 威力数值
    pp_max: Field = field(default_factory=Field.unknown)      # 源字段名 ppMax, 语义未标注
    speed: Field = field(default_factory=Field.unknown)
    attack_type: Field = field(default_factory=Field.unknown)  # 源字段名 attackType
    damage_type: Field = field(default_factory=Field.unknown)  # 源字段名 damageType
    status_effect: Field = field(default_factory=Field.unknown)  # property -> 状态名
    current_pp: Field = field(default_factory=Field.unknown)
    usable: Field = field(default_factory=Field.unknown)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_id": self.skill_id.to_dict(),
            "name": self.name.to_dict(),
            "description": self.description.to_dict(),
            "power": self.power.to_dict(),
            "pp_max": self.pp_max.to_dict(),
            "speed": self.speed.to_dict(),
            "attack_type": self.attack_type.to_dict(),
            "damage_type": self.damage_type.to_dict(),
            "status_effect": self.status_effect.to_dict(),
            "current_pp": self.current_pp.to_dict(),
            "usable": self.usable.to_dict(),
        }

    def to_observation_dict(self) -> Dict[str, Any]:
        return {name: getattr(self, name).to_observation_dict() for name in (
            "skill_id", "name", "description", "power", "pp_max", "speed",
            "attack_type", "damage_type", "status_effect", "current_pp", "usable")}


@dataclass
class EquipmentState:
    """装备槽位(装备目录静态可得, 具体加成数值本地数据里没有)。"""

    equipment_id: Field = field(default_factory=Field.unknown)
    name: Field = field(default_factory=Field.unknown)
    level: Field = field(default_factory=Field.unknown)
    type: Field = field(default_factory=Field.unknown)
    stat_bonuses: Field = field(default_factory=Field.unknown)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "equipment_id": self.equipment_id.to_dict(),
            "name": self.name.to_dict(),
            "level": self.level.to_dict(),
            "type": self.type.to_dict(),
            "stat_bonuses": self.stat_bonuses.to_dict(),
        }

    def to_observation_dict(self) -> Dict[str, Any]:
        return {name: getattr(self, name).to_observation_dict() for name in (
            "equipment_id", "name", "level", "type", "stat_bonuses")}


@dataclass
class SpiritState:
    """一只出战精灵的状态。"""

    spirit_id: Field = field(default_factory=Field.unknown)
    name: Field = field(default_factory=Field.unknown)
    level: Field = field(default_factory=Field.unknown)
    hp: Field = field(default_factory=Field.unknown)
    max_hp: Field = field(default_factory=Field.unknown)
    pp: Field = field(default_factory=Field.unknown)
    max_pp: Field = field(default_factory=Field.unknown)
    element: Field = field(default_factory=Field.unknown)
    status: Field = field(default_factory=Field.unknown)
    raw_stats: Dict[str, Field] = field(default_factory=dict)   # mg/mk/mspeed/... 原名保留
    skills: List[SkillState] = field(default_factory=list)
    equipment: List[EquipmentState] = field(default_factory=list)
    buffs: Field = field(default_factory=Field.unknown)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "spirit_id": self.spirit_id.to_dict(),
            "name": self.name.to_dict(),
            "level": self.level.to_dict(),
            "hp": self.hp.to_dict(),
            "max_hp": self.max_hp.to_dict(),
            "pp": self.pp.to_dict(),
            "max_pp": self.max_pp.to_dict(),
            "element": self.element.to_dict(),
            "status": self.status.to_dict(),
            "raw_stats": {k: v.to_dict() for k, v in self.raw_stats.items()},
            "skills": [s.to_dict() for s in self.skills],
            "equipment": [e.to_dict() for e in self.equipment],
            "buffs": self.buffs.to_dict(),
        }

    def to_observation_dict(self) -> Dict[str, Any]:
        return {
            "spirit_id": self.spirit_id.to_observation_dict(),
            "name": self.name.to_observation_dict(),
            "level": self.level.to_observation_dict(),
            "hp": self.hp.to_observation_dict(),
            "max_hp": self.max_hp.to_observation_dict(),
            "pp": self.pp.to_observation_dict(),
            "max_pp": self.max_pp.to_observation_dict(),
            "element": self.element.to_observation_dict(),
            "status": self.status.to_observation_dict(),
            "raw_stats": {k: v.to_observation_dict() for k, v in self.raw_stats.items()},
            "skills": [s.to_observation_dict() for s in self.skills],
            "equipment": [e.to_observation_dict() for e in self.equipment],
            "buffs": self.buffs.to_observation_dict(),
        }


@dataclass
class WeatherState:
    """当前环境/天气规则。"""

    rule_id: Field = field(default_factory=Field.unknown)
    description: Field = field(default_factory=Field.unknown)
    effect_on_this_skill: Field = field(default_factory=Field.unknown)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id.to_dict(),
            "description": self.description.to_dict(),
            "effect_on_this_skill": self.effect_on_this_skill.to_dict(),
        }

    def to_observation_dict(self) -> Dict[str, Any]:
        return {name: getattr(self, name).to_observation_dict() for name in (
            "rule_id", "description", "effect_on_this_skill")}


@dataclass
class SideState:
    """一方阵容。"""

    side: str = "self"
    spirits: List[SpiritState] = field(default_factory=list)
    active_index: Field = field(default_factory=Field.unknown)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "side": self.side,
            "spirits": [s.to_dict() for s in self.spirits],
            "active_index": self.active_index.to_dict(),
        }

    def to_observation_dict(self) -> Dict[str, Any]:
        return {
            "side": self.side,
            "spirits": [s.to_observation_dict() for s in self.spirits],
            "active_index": self.active_index.to_observation_dict(),
        }


@dataclass
class BattleState:
    """一场对局的统一状态快照。"""

    battle_id: Field = field(default_factory=Field.unknown)
    phase: Field = field(default_factory=Field.unknown)
    round_index: Field = field(default_factory=Field.unknown)
    weather: WeatherState = field(default_factory=WeatherState)
    sides: Dict[str, SideState] = field(default_factory=dict)
    turn_order: Field = field(default_factory=Field.unknown)
    source_snapshot: Optional[str] = None
    notes: List[str] = field(default_factory=list)

    def side(self, name: str) -> Optional[SideState]:
        return self.sides.get(name)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "battle_id": self.battle_id.to_dict(),
            "phase": self.phase.to_dict(),
            "round_index": self.round_index.to_dict(),
            "weather": self.weather.to_dict(),
            "sides": {k: v.to_dict() for k, v in self.sides.items()},
            "turn_order": self.turn_order.to_dict(),
            "source_snapshot": self.source_snapshot,
            "notes": self.notes,
        }

    def to_observation_dict(self) -> Dict[str, Any]:
        """观测语义完整形状(旧 to_dict() 形状保持不变)。"""
        return {
            "battle_id": self.battle_id.to_observation_dict(),
            "phase": self.phase.to_observation_dict(),
            "round_index": self.round_index.to_observation_dict(),
            "weather": self.weather.to_observation_dict(),
            "sides": {k: v.to_observation_dict() for k, v in self.sides.items()},
            "turn_order": self.turn_order.to_observation_dict(),
            "source_snapshot": self.source_snapshot,
            "notes": self.notes,
        }

    def known_ratio(self) -> float:
        """已知字段占比(粗略指标: 用于置信度封顶)。"""
        total = 0
        known = 0

        def walk(field_obj: Field) -> None:
            nonlocal total, known
            total += 1
            if field_obj.is_known:
                known += 1

        walk(self.battle_id)
        walk(self.phase)
        walk(self.round_index)
        walk(self.turn_order)
        walk(self.weather.rule_id)
        walk(self.weather.description)
        for side in self.sides.values():
            walk(side.active_index)
            for spirit in side.spirits:
                for f in (spirit.spirit_id, spirit.name, spirit.level, spirit.hp,
                          spirit.max_hp, spirit.pp, spirit.max_pp, spirit.element,
                          spirit.status, spirit.buffs):
                    walk(f)
                for skill in spirit.skills:
                    for f in (skill.skill_id, skill.name, skill.power, skill.pp_max,
                              skill.speed, skill.attack_type, skill.damage_type,
                              skill.status_effect, skill.current_pp, skill.usable):
                        walk(f)
        return (known / total) if total else 0.0


__all__ = [
    "UNKNOWN", "Field", "SkillState", "EquipmentState", "SpiritState",
    "WeatherState", "SideState", "BattleState",
]
