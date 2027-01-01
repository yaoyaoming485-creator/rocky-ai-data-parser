"""识别 / 推荐 / 简报测试(使用合成静态目录)。"""

import unittest

from battle.analyst import GLOBAL_CAVEATS, tactical_brief
from battle.catalog import MingXiCatalog
from battle.recommender import recommend
from battle.recognizer import BattleRecognizer

RECORDS = {
    "spirit_conf.SpiritDes": [
        {"id": "3262", "name": "火花", "description": "火系精灵", "group": "29",
         "mg": "65", "mk": "65", "mspeed": "2", "fy": "49", "wg": "49",
         "sd": "45", "sm": "45"},
    ],
    "spirit_conf.PropertyDes": [
        {"id": "2", "name": "火"}, {"id": "3", "name": "水"},
    ],
    "spiritSkill_conf.SpiritSkillDes": [
        {"id": "10001", "name": "睡眠", "description": "睡眠：至多4回合内无法行动",
         "property": "1", "power": "40", "ppMax": "20", "speed": "12",
         "attackType": "1", "damageType": "2"},
        {"id": "10005", "name": "烈焰冲击", "description": "火系威力技能",
         "property": "3", "power": "90", "ppMax": "30", "speed": "8",
         "attackType": "1", "damageType": "1"},
    ],
    "spiritSkill_conf.PropertyDes": [
        {"id": "1", "name": "睡眠"}, {"id": "3", "name": "中毒"},
    ],
    # 通用行形态({"element", "values"})也必须能被索引 —— V2.1.1 修复前会丢成 1 条
    "spiritEquipment_conf.EquipmentDes": [
        {"element": "EquipmentDes", "values": {"id": "1", "name": "大葱", "level": "1", "type": "0"}},
        {"element": "EquipmentDes", "values": {"id": "2", "name": "木杖", "level": "1", "type": "0"}},
    ],
    "spiritEquipment_conf.PropertyDes": [
        {"element": "PropertyDes", "values": {"id": "1", "name": "物攻"}},
        {"element": "PropertyDes", "values": {"id": "2", "name": "物防"}},
    ],
    "ItemConfig.Item": [
        {"element": "Item", "values": {"ID": "16842754", "Name": "小瓶HP药剂", "Price": "10"}},
        {"element": "Item", "values": {"ID": "16842755", "Name": "大瓶HP药剂", "Price": "100"}},
    ],
}

COMBAT = {"rules": [
    {"id": "1", "tooltip": "暴晒天气：火系与神火系技能威力伤害上升，水系与神水系技能威力伤害下降"},
    {"id": "100", "tooltip": "无：当前无天气环境"},
]}

OBSERVATION = {
    "battle_id": "b-001",
    "phase": "combat",
    "round": 3,
    "weather_id": "1",
    "source": "unit-test",
    "self": {"spirits": [{
        "id": "3262", "hp": 100, "max_hp": 120, "pp": 25, "max_pp": 30, "level": 30,
        "skills": [{"id": "10001", "current_pp": 3}, {"id": "10005", "current_pp": 2}],
        "equipment": [{"id": "1"}],
    }]},
    "enemy": {"spirits": []},
    "turn_order": ["3262"],
}


class CatalogTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS, COMBAT)

    def test_element_and_status_lookups(self):
        self.assertEqual(self.catalog.element_name("2"), "火")
        self.assertEqual(self.catalog.status_name("1"), "睡眠")
        self.assertEqual(self.catalog.equipment_property_name("1"), "物攻")

    def test_weather_lookup(self):
        rule = self.catalog.weather_rule("1")
        self.assertTrue(rule["tooltip"].startswith("暴晒天气"))
        self.assertIsNone(self.catalog.weather_rule("999"))

    def test_stats(self):
        stats = self.catalog.stats()
        self.assertEqual(stats["spirits"], 1)
        self.assertEqual(stats["skills"], 2)
        self.assertEqual(stats["weather_rules"], 2)

    def test_generic_rows_are_indexed(self):
        """通用行形态必须正确索引(装备 2 条 / 装备属性 2 条 / 道具 2 条)。"""
        self.assertEqual(len(self.catalog.equipment), 2)
        self.assertEqual(len(self.catalog.equipment_properties), 2)
        self.assertEqual(len(self.catalog.items), 2)
        self.assertEqual(self.catalog.items["16842754"]["Name"], "小瓶HP药剂")
        self.assertEqual(self.catalog.equipment["1"]["name"], "大葱")


class RecognizerTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS, COMBAT)
        self.recognizer = BattleRecognizer(self.catalog)
        self.state = self.recognizer.build(OBSERVATION)

    def test_static_and_observed_fields_are_distinguished(self):
        spirit = self.state.side("self").spirits[0]
        self.assertEqual(spirit.name.value, "火花")
        self.assertTrue(spirit.name.provenance.startswith("spirit_conf.SpiritDes"))
        self.assertEqual(spirit.hp.value, 100)
        self.assertTrue(spirit.hp.provenance.startswith("observation:"))

    def test_element_is_unknown_with_reason(self):
        spirit = self.state.side("self").spirits[0]
        self.assertFalse(spirit.element.is_known)
        self.assertIn("系别", spirit.element.note)

    def test_raw_stats_keep_source_names(self):
        spirit = self.state.side("self").spirits[0]
        self.assertEqual(spirit.raw_stats["mg"].value, "65")
        self.assertIn("mg", spirit.raw_stats)
        self.assertIn("mspeed", spirit.raw_stats)

    def test_skill_status_effect_resolved_from_source_table(self):
        skill = self.state.side("self").spirits[0].skills[0]
        self.assertEqual(skill.status_effect.value, "睡眠")
        self.assertTrue(skill.status_effect.provenance.startswith("spiritSkill_conf.PropertyDes"))

    def test_weather_rule_loaded_verbatim(self):
        self.assertTrue(self.state.weather.description.value.startswith("暴晒天气"))
        self.assertFalse(self.state.weather.effect_on_this_skill.is_known)


class RecommenderTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS, COMBAT)
        self.state = BattleRecognizer(self.catalog).build(OBSERVATION)
        self.options = recommend(self.state, self.catalog)

    def test_options_ordered_by_score(self):
        self.assertEqual(len(self.options), 2)
        self.assertGreaterEqual(self.options[0].score, self.options[1].score)

    def test_reasons_carry_evidence(self):
        top = self.options[0]
        self.assertTrue(any("power" in r for r in top.reasons))
        self.assertTrue(any("spiritSkill_conf.SpiritSkillDes" in e for e in top.evidence))

    def test_weather_verbatim_in_reasons(self):
        joined = " ".join(self.options[0].reasons)
        self.assertIn("暴晒天气", joined)

    def test_caveats_state_element_gap(self):
        caveats = " ".join(self.options[0].caveats)
        self.assertIn("系别", caveats)
        self.assertIn("伤害公式", " ".join(self.options[0].confidence_basis))

    def test_confidence_capped(self):
        for option in self.options:
            self.assertLessEqual(option.confidence, 0.60)
            self.assertGreater(option.confidence, 0.0)

    def test_no_damage_claim_in_reasons(self):
        for option in self.options:
            for reason in option.reasons:
                self.assertNotIn("实际伤害", reason)


class AnalystTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS, COMBAT)
        self.state = BattleRecognizer(self.catalog).build(OBSERVATION)
        self.options = recommend(self.state, self.catalog)
        self.brief = tactical_brief(self.state, self.catalog, self.options)

    def test_brief_has_all_sections(self):
        for key in ("state_summary", "unknowns", "global_caveats", "options",
                    "catalog_stats", "top_option", "confidence"):
            self.assertIn(key, self.brief)

    def test_unknowns_are_listed(self):
        self.assertGreater(self.brief["unknown_count"], 0)
        labels = {u["field"] for u in self.brief["unknowns"]}
        self.assertTrue(any("element" in label for label in labels))

    def test_global_caveats_present(self):
        self.assertEqual(self.brief["global_caveats"], GLOBAL_CAVEATS)


if __name__ == "__main__":
    unittest.main()
