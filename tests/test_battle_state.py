"""Battle State 模型测试。"""

import unittest

from models.battle_state import UNKNOWN, BattleState, Field, SpiritState, WeatherState


class FieldTest(unittest.TestCase):

    def test_unknown_field(self):
        f = Field.unknown("缺少来源")
        self.assertFalse(f.is_known)
        self.assertEqual(f.value, UNKNOWN)
        self.assertEqual(f.note, "缺少来源")

    def test_observed_field(self):
        f = Field.observed("火花", "spirit_conf.SpiritDes[id=3262]")
        self.assertTrue(f.is_known)
        self.assertEqual(f.value, "火花")

    def test_to_dict_shape(self):
        d = Field.observed(1, "src").to_dict()
        self.assertEqual(sorted(d), ["note", "provenance", "value"])


class BattleStateTest(unittest.TestCase):

    def test_empty_state_is_all_unknown(self):
        state = BattleState()
        self.assertEqual(state.known_ratio(), 0.0)
        data = state.to_dict()
        self.assertEqual(data["battle_id"]["value"], UNKNOWN)
        self.assertEqual(data["weather"]["description"]["value"], UNKNOWN)

    def test_known_ratio_grows_with_observations(self):
        state = BattleState()
        state.battle_id = Field.observed("b1", "observation:test")
        state.weather = WeatherState(
            rule_id=Field.observed("1", "CombatConfig.Weather[id=1]"),
            description=Field.observed("暴晒天气", "CombatConfig.Weather[id=1]"))
        self.assertGreater(state.known_ratio(), 0.0)

    def test_spirit_dict_keeps_raw_stat_names(self):
        spirit = SpiritState()
        spirit.raw_stats = {"mg": Field.observed("65", "spirit_conf.SpiritDes[id=1]")}
        data = spirit.to_dict()
        self.assertIn("mg", data["raw_stats"])
        self.assertEqual(data["raw_stats"]["mg"]["value"], "65")


if __name__ == "__main__":
    unittest.main()
