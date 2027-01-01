# ROCKY AI — Battle State 数据模型

代码位置: models/battle_state.py (模型) / battle/{catalog,recognizer,recommender,analyst}.py (逻辑)

---

## 1. 核心原则

1. **每个字段都带 provenance**: 取自哪个文件哪一行, 或者标记 UNKNOWN。
   没有来源的取值不允许出现在状态里。
2. **静态可得与运行时才有的严格分开**:
   静态(精灵档案/技能目录/装备目录/天气规则)来自明曦本地文件;
   运行时(HP/PP/buff/行动顺序)本地文件里根本没有, 只能由观测源提供。
3. **不做数值或语义推测**:
   SpiritDes 的 mg/mk/mspeed/fy/wg/sd/sm 七个数值字段, 源文件未说明它们对应哪条属性,
   因此按**原名**保留在 raw_stats 里, 不映射成"物攻/魔攻"。
4. **系别映射不猜**: 系别表有 21 项, 但精灵记录里没有指向它的字段,
   所以 SpiritState.element 默认 UNKNOWN, 并在 note 里写明原因。

---

## 2. 结构

    BattleState
      battle_id / phase / round_index / turn_order      <- 观测源
      weather: WeatherState(rule_id, description, effect_on_this_skill)
      sides: { "self": SideState, "enemy": SideState }
      source_snapshot / notes
    SideState
      spirits: [SpiritState], active_index
    SpiritState
      spirit_id / name / level / hp / max_hp / pp / max_pp / element / status / buffs
      raw_stats: { mg, mk, mspeed, fy, wg, sd, sm }   <- 原名保留
      skills: [SkillState], equipment: [EquipmentState]
    SkillState
      skill_id / name / description / power / pp_max / speed
      attack_type / damage_type / status_effect / current_pp / usable

Field 三态: observed(value, provenance) / unknown(note) —— UNKNOWN 一定是显式的。

---

## 3. 观测契约

battle/recognizer.py 接受一个与来源无关的观测字典:

    {
      "battle_id": ..., "phase": ..., "round": ..., "weather_id": "1",
      "source": "观测来源描述",
      "self":  {"spirits": [{"id": "3262", "hp": 100, "max_hp": 120,
                             "pp": 25, "max_pp": 30, "level": 30,
                             "skills": [{"id": "1198", "current_pp": 2}],
                             "equipment": [{"id": "1"}]}]},
      "enemy": {"spirits": [...]},
      "turn_order": [...]
    }

识别器把观测字段标成 provenance = "observation:<source>",
把静态查到的字段标成 "表名.行元素[id=..]", 其余保持 UNKNOWN。

---

## 4. 当前静态目录能支撑什么

实测(真实数据): 精灵 6433 / 技能 4071 / 装备 136 / 道具 7628 /
系别 21 / 技能异常状态 13 / 装备属性 10 / 天气规则 26。

因此 Battle State 可以**完整填满**: 精灵身份与静态档案、技能目录(名称/描述/power/ppMax/
speed/attackType/damageType/状态效果)、装备名称与等级、当前天气规则原文。
**填不满**: 等级与生命/精力/异常状态的当前值、buff、行动顺序、系别、装备加成数值、
精灵的技能归属 —— 这些必须靠观测源或缺失的映射表。

---

## 5. 未知项登记(UNKNOWN 清单)

| 未知项 | 原因 | 影响 |
|---|---|---|
| 精灵/技能 -> 系别 | 系别表存在, 但无字段引用 | 天气规则无法落到具体技能 |
| 伤害/命中公式 | 本地数据无公式 | 建议只能给相对大小, 置信度封顶 0.6 |
| mg/mk/... 的属性对应 | 源文件无对照表 | 只按原名保留 |
| 装备属性加成数值 | 装备目录只有名称/等级/价格 | 无法计算战力 |
| 精灵 -> 技能归属 | 26 张表里无映射表 | 技能列表必须由观测源给 |
