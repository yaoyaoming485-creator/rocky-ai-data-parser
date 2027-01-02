"""战斗状态识别: 观测数据 + 静态目录 -> 统一 Battle State。

观测数据来源与格式
------------------
本地静态文件里**没有**对局实时状态(HP/PP/buff/行动顺序), 这些只能来自
对局进行中的观测源。本模块定义一个与来源无关的观测结构, 由上层适配器填充:

    {
      "battle_id": "任意标识",
      "phase": "阶段字符串",
      "round": 3,
      "weather_id": "1",                    # 对应 CombatConfig 的 Weather id
      "source": "观测来源描述(会写进 provenance)",
      "self":  {"spirits": [{"id": "3262", "hp": 100, "max_hp": 120,
                             "pp": 5, "max_pp": 20, "level": 30,
                             "skills": [{"id": "10001", "current_pp": 3}],
                             "equipment": [{"id": "1"}]}]},
      "enemy": {"spirits": [...]},
      "turn_order": ["3262", "3300"]
    }

原则: 观测到的字段记 provenance="observation:<source>";
静态查到的字段记 provenance="表名.行元素[id=..]";
两者都没有的字段一律 UNKNOWN。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from battle.catalog import RAW_STAT_FIELDS, MingXiCatalog
from models.battle_state import (
    BattleState, EquipmentState, Field, SideState, SkillState, SpiritState, WeatherState,
)


class BattleRecognizer:
    """把观测与静态目录组装成 Battle State。"""

    def __init__(self, catalog: MingXiCatalog):
        self.catalog = catalog

    # ---------- 静态档案 ----------
    def static_spirit(self, spirit_id: Any) -> SpiritState:
        """只填静态可得字段的精灵档案。

        V2.1.4(三态处理, 不再静默取第一条):
          * 唯一记录        -> 照常填写;
          * 完全相同的重复  -> 视为**等价记录**, 取共同内容, note 写明条数 / 一致性 /
            数据来源 / 取全部记录的方法;
          * 内容不同的重复  -> **逐字段比较**(不只比名称): 一致字段照填,
            冲突字段标 UNKNOWN 并在 note 记录冲突字段与冲突取值,
            同时保留重复 ID 的全部来源信息与取全部记录的入口。
        """
        records = self.catalog.get_spirits_by_id(spirit_id)
        provenance = f"spirit_conf.SpiritDes[id={spirit_id}]"
        state = SpiritState()
        if not records:
            state.spirit_id = Field.unknown("静态目录中无此精灵")
            return state

        if len(records) == 1:
            self._fill_spirit(state, records[0], provenance)
            return state

        identical = all(r == records[0] for r in records[1:])
        if identical:
            self._fill_spirit(state, records[0], provenance)
            state.spirit_id.note = (
                f"该 ID 在源数据中有 {len(records)} 条记录, 记录内容完全相同(等价记录), "
                f"静态字段取自共同内容; 数据来源: {provenance}; "
                f"取全部记录: catalog.get_spirits_by_id({spirit_id!r})")
            return state

        ambiguity = f"该精灵 ID 在源数据中有 {len(records)} 条内容不同的记录"
        conflicts: List[str] = []
        state.spirit_id = Field.observed(records[0].get("id"), provenance,
                                       f"{ambiguity}; 冲突字段已标记 UNKNOWN")

        value, conflict = self._resolve_field(records, "name")
        if conflict is None:
            state.name = Field.observed(value, provenance)
        else:
            state.name = Field.unknown(
                f"{ambiguity}, 字段 name 取值冲突: {conflict}")
            conflicts.append("name")

        state.raw_stats = {}
        for stat in RAW_STAT_FIELDS:
            value, conflict = self._resolve_field(records, stat)
            if conflict is None:
                state.raw_stats[stat] = Field.observed(value, provenance)
            else:
                state.raw_stats[stat] = Field.unknown(
                    f"{ambiguity}, 字段 {stat} 取值冲突: {conflict}")
                conflicts.append(stat)

        # description 不进入模型, 但冲突必须记录
        _, description_conflict = self._resolve_field(records, "description")
        if description_conflict is not None:
            conflicts.append("description")

        state.element = Field.unknown(
            "系别表存在(spirit_conf.PropertyDes, 21 项), 但精灵记录里没有指向它的字段")
        state.spirit_id.note = (
            f"{ambiguity}; 冲突字段: {chr(44).join(conflicts) if conflicts else chr(45)}; "
            f"数据来源: {provenance}; "
            f"取全部记录: catalog.get_spirits_by_id({spirit_id!r})")
        return state

    @staticmethod
    def _resolve_field(records: List[Dict[str, Any]], attr: str):
        """逐字段判定: 返回 (取值, 冲突描述); 冲突时取值置 None。"""
        values = [record.get(attr) for record in records]
        if all(value == values[0] for value in values):
            return values[0], None
        return None, " | ".join(str(value)[:60] for value in values)

    @staticmethod
    def _fill_spirit(state: SpiritState, record: Dict[str, Any],
                    provenance: str) -> None:
        """用单条精灵记录填充静态字段。"""
        state.spirit_id = Field.observed(record.get("id"), provenance)
        state.name = Field.observed(record.get("name"), provenance)
        state.raw_stats = {
            name: Field.observed(record.get(name), provenance)
            for name in RAW_STAT_FIELDS
        }
        state.element = Field.unknown(
            "系别表存在(spirit_conf.PropertyDes, 21 项), 但精灵记录里没有指向它的字段")

    def static_skill(self, skill_id: Any) -> SkillState:
        """只填静态可得字段的技能。

        V2.1.3(重复技能歧义): 不再静默取第一条。
          * 唯一记录        -> 照常填写;
          * 完全相同的重复  -> 视为**等价记录**, 取共同内容, note 写明等价来源与条数;
          * 内容不同的重复  -> 逐字段判定: 一致字段照填, **冲突字段标记 UNKNOWN** 并写明冲突取值;
          * 观测到的技能 ID 与当前 PP 由观测提供, 不受静态歧义影响。
        """
        records = self.catalog.get_skills_by_id(skill_id)
        provenance = f"spiritSkill_conf.SpiritSkillDes[id={skill_id}]"
        state = SkillState()
        if not records:
            state.skill_id = Field.unknown("静态目录中无此技能")
            return state

        if len(records) == 1:
            self._fill_skill(state, records[0], provenance)
            return state

        identical = all(r == records[0] for r in records[1:])
        if identical:
            self._fill_skill(state, records[0], provenance)
            state.skill_id.note = (
                f"该 ID 在源数据中有 {len(records)} 条完全相同的记录(等价记录), "
                f"静态字段取自共同内容; 全部记录见 "
                f"catalog.get_skills_by_id({skill_id!r})")
            return state

        ambiguity = f"该技能 ID 在源数据中有 {len(records)} 条内容不同的记录"
        state.skill_id = Field.observed(records[0].get("id"), provenance,
                                       f"{ambiguity}; 冲突字段已标记 UNKNOWN")
        for attr, target in (("name", "name"), ("description", "description"),
                             ("power", "power"), ("ppMax", "pp_max"),
                             ("speed", "speed"), ("attackType", "attack_type"),
                             ("damageType", "damage_type")):
            values = [r.get(attr) for r in records]
            if all(v == values[0] for v in values):
                setattr(state, target, Field.observed(values[0], provenance))
            else:
                detail = " | ".join(str(v)[:60] for v in values)
                setattr(state, target, Field.unknown(
                    f"{ambiguity}, 字段 {attr} 取值冲突: {detail}"))
        props = [r.get("property") for r in records]
        if all(p == props[0] for p in props):
            status_name = self.catalog.status_name(props[0])
            if status_name:
                state.status_effect = Field.observed(
                    status_name, f"spiritSkill_conf.PropertyDes[id={props[0]}]")
            else:
                state.status_effect = Field.unknown("技能 property 无对应状态名")
        else:
            detail = " | ".join(str(p) for p in props)
            state.status_effect = Field.unknown(
                f"{ambiguity}, 字段 property 取值冲突: {detail}")
        return state

    def _fill_skill(self, state: SkillState, record: Dict[str, Any],
                    provenance: str) -> None:
        """用单条技能记录填充静态字段。"""
        state.skill_id = Field.observed(record.get("id"), provenance)
        state.name = Field.observed(record.get("name"), provenance)
        state.description = Field.observed(record.get("description"), provenance)
        state.power = Field.observed(record.get("power"), provenance)
        state.pp_max = Field.observed(record.get("ppMax"), provenance,
                                      "源字段名 ppMax, 具体语义未标注")
        state.speed = Field.observed(record.get("speed"), provenance)
        state.attack_type = Field.observed(record.get("attackType"), provenance,
                                           "数值编码, 无对照表")
        state.damage_type = Field.observed(record.get("damageType"), provenance,
                                           "数值编码, 无对照表")
        status_id = record.get("property")
        status_name = self.catalog.status_name(status_id)
        if status_name:
            state.status_effect = Field.observed(
                status_name, f"spiritSkill_conf.PropertyDes[id={status_id}]")

    def static_equipment(self, equipment_id: Any) -> EquipmentState:
        record = self.catalog.equipment.get(str(equipment_id))
        provenance = (f"spiritEquipment_conf.EquipmentDes[id={equipment_id}]"
                      if record else None)
        state = EquipmentState()
        if record:
            state.equipment_id = Field.observed(record.get("id"), provenance)
            state.name = Field.observed(record.get("name"), provenance)
            state.level = Field.observed(record.get("level"), provenance)
            state.type = Field.observed(record.get("type"), provenance)
            state.stat_bonuses = Field.unknown(
                "装备目录只有名称/等级/价格, 没有属性加成数值")
        else:
            state.equipment_id = Field.unknown("静态目录中无此装备")
        return state

    # ---------- 组装 ----------
    def build(self, observation: Dict[str, Any]) -> BattleState:
        """由观测数据组装 BattleState。"""
        source = str(observation.get("source", "未标注来源"))
        state = BattleState()
        state.source_snapshot = observation.get("snapshot")

        if observation.get("battle_id") is not None:
            state.battle_id = Field.observed(observation["battle_id"],
                                             f"observation:{source}")
        if observation.get("phase") is not None:
            state.phase = Field.observed(observation["phase"], f"observation:{source}")
        if observation.get("round") is not None:
            state.round_index = Field.observed(observation["round"],
                                               f"observation:{source}")
        if observation.get("turn_order") is not None:
            state.turn_order = Field.observed(observation["turn_order"],
                                               f"observation:{source}")

        weather_id = observation.get("weather_id")
        if weather_id is not None:
            rule = self.catalog.weather_rule(weather_id)
            if rule:
                state.weather = WeatherState(
                    rule_id=Field.observed(rule.get("id"),
                                           f"CombatConfig.Weather[id={weather_id}]"),
                    description=Field.observed(rule.get("tooltip"),
                                               f"CombatConfig.Weather[id={weather_id}]"),
                    effect_on_this_skill=Field.unknown(
                        "缺精灵/技能的系别映射, 天气规则无法落到具体技能"),
                )
            else:
                state.weather = WeatherState(
                    rule_id=Field.observed(weather_id, f"observation:{source}"),
                    description=Field.unknown("CombatConfig 中无此 id"),
                    effect_on_this_skill=Field.unknown("规则描述未知"),
                )

        for side_name in ("self", "enemy"):
            side_obs = observation.get(side_name) or {}
            side = SideState(side=side_name)
            for spirit_obs in side_obs.get("spirits", []):
                side.spirits.append(self._build_spirit(spirit_obs, source))
            if side_obs.get("active_index") is not None:
                side.active_index = Field.observed(side_obs["active_index"],
                                                   f"observation:{source}")
            state.sides[side_name] = side
        return state

    def _build_spirit(self, spirit_obs: Dict[str, Any], source: str) -> SpiritState:
        """把观测与静态目录组装成精灵状态。

        V2.1.4: **观测优先** —— 静态目录只负责补全静态字段, 任何情况下都不得覆盖
        观测源提供的精灵 ID / 等级 / HP / PP / 状态 / buff / 技能 ID / 当前技能 PP;
        静态歧义(重复记录冲突)只体现在静态字段的 UNKNOWN 与 note 上。
        """
        spirit = self.static_spirit(spirit_obs.get("id"))
        static_note = spirit.spirit_id.note
        if spirit_obs.get("id") is not None:
            # 观测到的 ID 优先, 但保留静态歧义说明
            spirit.spirit_id = Field.observed(spirit_obs["id"],
                                             f"observation:{source}", static_note)
        for key, field_name in (("hp", "hp"), ("max_hp", "max_hp"),
                                ("pp", "pp"), ("max_pp", "max_pp"),
                                ("level", "level"), ("status", "status"),
                                ("buffs", "buffs")):
            if spirit_obs.get(key) is not None:
                setattr(spirit, field_name,
                        Field.observed(spirit_obs[key], f"observation:{source}"))
        for skill_obs in spirit_obs.get("skills", []):
            skill = self.static_skill(skill_obs.get("id"))
            skill_note = skill.skill_id.note
            if skill_obs.get("id") is not None:
                skill.skill_id = Field.observed(skill_obs["id"],
                                                 f"observation:{source}", skill_note)
            if skill_obs.get("current_pp") is not None:
                skill.current_pp = Field.observed(skill_obs["current_pp"],
                                                  f"observation:{source}")
            else:
                skill.current_pp = Field.unknown("观测未提供")
            if skill_obs.get("usable") is not None:
                skill.usable = Field.observed(skill_obs["usable"],
                                              f"observation:{source}")
            else:
                skill.usable = Field.unknown("观测未提供")
            spirit.skills.append(skill)
        for equipment_obs in spirit_obs.get("equipment", []):
            spirit.equipment.append(self.static_equipment(equipment_obs.get("id")))
        return spirit


__all__ = ["BattleRecognizer"]
