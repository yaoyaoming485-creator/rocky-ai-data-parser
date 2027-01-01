"""技能可用性判定与推荐过滤(V2.1.2)测试。"""

import unittest

from battle.catalog import MingXiCatalog
from battle.recommender import (
    AVAILABILITY_UNUSABLE, AVAILABILITY_UNKNOWN, AVAILABILITY_USABLE,
    build_recommendation, judge_availability, rank_options, recommend,
)
from battle.recognizer import BattleRecognizer

RECORDS = {
    "spirit_conf.SpiritDes": [
        {"id": "3262", "name": "火花", "mg": "65", "mk": "65", "mspeed": "2",
         "fy": "49", "wg": "49", "sd": "45", "sm": "45"},
    ],
    "spirit_conf.PropertyDes": [{"id": "2", "name": "火"}],
    "spiritSkill_conf.SpiritSkillDes": [
        {"id": "10001", "name": "睡眠", "description": "d", "property": "1",
         "power": "40", "ppMax": "20", "speed": "12", "attackType": "1",
         "damageType": "2"},
        {"id": "10005", "name": "烈焰", "description": "d", "property": "3",
         "power": "90", "ppMax": "30", "speed": "8", "attackType": "1",
         "damageType": "1"},
        {"id": "10009", "name": "虚弱", "description": "d", "property": "3",
         "power": "10", "ppMax": "10", "speed": "5", "attackType": "1",
         "damageType": "1"},
    ],
    "spiritSkill_conf.PropertyDes": [{"id": "1", "name": "睡眠"}],
    "spiritEquipment_conf.EquipmentDes": [],
    "spiritEquipment_conf.PropertyDes": [],
    "ItemConfig.Item": [],
}

COMBAT = {"rules": [{"id": "100", "tooltip": "无：当前无天气环境"}]}


def build_state(observations):
    observation = {
        "battle_id": "b", "phase": "combat", "round": 1, "weather_id": "100",
        "source": "unit-test",
        "self": {"spirits": [{"id": "3262", "hp": 10, "max_hp": 10,
                              "skills": observations}]},
        "enemy": {"spirits": []},
    }
    catalog = MingXiCatalog(RECORDS, COMBAT)
    return catalog, BattleRecognizer(catalog).build(observation)


class AvailabilityJudgeTest(unittest.TestCase):

    def test_pp_zero_is_unusable(self):
        catalog, state = build_state([{"id": "10001", "current_pp": 0}])
        skill = state.side("self").spirits[0].skills[0]
        verdict, reasons, pp_status = judge_availability(skill)
        self.assertEqual(verdict, AVAILABILITY_UNUSABLE)
        self.assertTrue(any("PP" in r for r in reasons))
        self.assertIn("current_pp=0", pp_status)

    def test_pp_positive_is_usable(self):
        catalog, state = build_state([{"id": "10001", "current_pp": 3}])
        skill = state.side("self").spirits[0].skills[0]
        verdict, _, _ = judge_availability(skill)
        self.assertEqual(verdict, AVAILABILITY_USABLE)

    def test_explicitly_unusable_is_excluded(self):
        catalog, state = build_state([{"id": "10001", "current_pp": 5,
                                       "usable": False}])
        skill = state.side("self").spirits[0].skills[0]
        verdict, reasons, _ = judge_availability(skill)
        self.assertEqual(verdict, AVAILABILITY_UNUSABLE)
        self.assertTrue(any("不可用" in r for r in reasons))

    def test_unknown_pp_is_unknown_not_false(self):
        catalog, state = build_state([{"id": "10001"}])
        skill = state.side("self").spirits[0].skills[0]
        verdict, reasons, pp_status = judge_availability(skill)
        self.assertEqual(verdict, AVAILABILITY_UNKNOWN)
        self.assertEqual(pp_status, "unknown")
        self.assertTrue(any("PP 未知" in r for r in reasons))

    def test_usable_true_but_pp_unknown_stays_unknown(self):
        catalog, state = build_state([{"id": "10001", "usable": True}])
        skill = state.side("self").spirits[0].skills[0]
        verdict, reasons, _ = judge_availability(skill)
        self.assertEqual(verdict, AVAILABILITY_UNKNOWN)
        self.assertTrue(any("不能假定" in r for r in reasons))


class RecommendationFilteringTest(unittest.TestCase):

    def test_pp_zero_skill_excluded_from_confirmed(self):
        catalog, state = build_state([
            {"id": "10005", "current_pp": 5},
            {"id": "10001", "current_pp": 0},
        ])
        result = build_recommendation(state, catalog)
        confirmed_ids = [o["skill_id"] for o in result["confirmed"]]
        self.assertIn("10005", confirmed_ids)
        self.assertNotIn("10001", confirmed_ids)
        excluded = {o["skill_id"]: o for o in result["excluded"]}
        self.assertIn("10001", excluded)
        self.assertTrue(excluded["10001"]["exclusion_reasons"])

    def test_explicitly_unusable_excluded_with_reason(self):
        catalog, state = build_state([
            {"id": "10005", "current_pp": 5},
            {"id": "10001", "current_pp": 4, "usable": False},
        ])
        result = build_recommendation(state, catalog)
        excluded = {o["skill_id"]: o for o in result["excluded"]}
        self.assertIn("10001", excluded)
        self.assertTrue(any("不可用" in r for r in excluded["10001"]["exclusion_reasons"]))

    def test_unknown_availability_not_treated_as_usable(self):
        catalog, state = build_state([{"id": "10001"}])
        result = build_recommendation(state, catalog)
        self.assertEqual(result["counts"]["confirmed"], 0)
        self.assertEqual(result["counts"]["unknown"], 1)
        self.assertIsNone(result["top"])

    def test_all_unusable_returns_no_top(self):
        catalog, state = build_state([
            {"id": "10001", "current_pp": 0},
            {"id": "10005", "current_pp": 0},
        ])
        result = build_recommendation(state, catalog)
        self.assertIsNone(result["top"])
        self.assertEqual(result["counts"]["confirmed"], 0)
        self.assertIn("不可用", result["message"])

    def test_only_unknown_reports_pending_candidates(self):
        catalog, state = build_state([{"id": "10001"}])
        result = build_recommendation(state, catalog)
        self.assertIn("暂无可确认可用的技能", result["message"])
        self.assertEqual(len(result["pending_candidates"]), 1)

    def test_exclusion_reasons_traceable(self):
        catalog, state = build_state([{"id": "10001", "current_pp": 0}])
        options = recommend(state, catalog)
        option = options[0]
        self.assertTrue(option.exclusion_reasons)
        self.assertEqual(option.availability, AVAILABILITY_UNUSABLE)

    def test_groups_are_disjoint(self):
        catalog, state = build_state([
            {"id": "10005", "current_pp": 5},
            {"id": "10001"},
            {"id": "10009", "current_pp": 0},
        ])
        options = recommend(state, catalog)
        groups = rank_options(options)
        total = sum(len(v) for v in groups.values())
        self.assertEqual(total, len(options))

    def test_option_reports_required_fields(self):
        catalog, state = build_state([{"id": "10005", "current_pp": 5}])
        option = recommend(state, catalog)[0].to_dict()
        for key in ("name", "score", "availability", "pp_status", "reasons",
                    "exclusion_reasons", "evidence", "confidence"):
            self.assertIn(key, option)


if __name__ == "__main__":
    unittest.main()
