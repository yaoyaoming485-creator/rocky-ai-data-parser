"""知识库层(V3.0 第一阶段): 精灵 / 技能 / 属性克制 / 状态 / 天气 / 装备 / 证据 / 冲突。

原则:
    * 任何字段都有来源、等级、采集时间与置信度;
    * 没有证据的字段一律保持 UNKNOWN, 不猜;
    * 多来源冲突时保留全部候选, 不做静默覆盖。
"""

__all__ = ["rule_evidence", "conflict_resolver", "pet_database", "skill_database",
           "type_chart", "status_database", "weather_database", "equipment_database"]
