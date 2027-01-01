"""CombatConfig 解析器测试。"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from parser.combat_parser import parse_combat_config, split_clauses

FIXTURE = """<Weathers>
  <Weather id="1" tooltip="暴晒天气：火系与神火系技能威力伤害上升，水系与神水系技能威力伤害下降"></Weather>
  <Weather id="7" tooltip="梦境环境：反转行动顺序"></Weather>
  <Weather id="20" tooltip="星云天气：反转非神系系别的克制抵抗关系"></Weather>
</Weathers>
"""


class CombatParserTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.path = Path(self._tmp.name) / "CombatConfig.xml"
        self.path.write_text(FIXTURE, encoding="utf-8")
        self.result = parse_combat_config(self.path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_root_and_collection(self):
        self.assertEqual(self.result["root"]["tag"], "Weathers")
        self.assertEqual(self.result["collections"]["Weathers"]["row_count"], 3)

    def test_rule_count_and_ids(self):
        self.assertEqual(self.result["rule_count"], 3)
        self.assertEqual([r["id"] for r in self.result["rules"]], ["1", "7", "20"])

    def test_tooltip_kept_verbatim(self):
        first = self.result["rules"][0]
        self.assertEqual(first["tooltip"], "暴晒天气：火系与神火系技能威力伤害上升，水系与神水系技能威力伤害下降")

    def test_no_invented_conditions_or_effects(self):
        self.assertEqual(self.result["conditions"], [])
        self.assertEqual(self.result["effects"], [])
        self.assertTrue(any("未提供独立的条件/效果字段" in n for n in self.result["notes"]))

    def test_clauses_are_mechanical_split(self):
        text = "梦境环境：反转行动顺序"
        self.assertEqual(split_clauses(text), [text])
        multi = "第一段；第二段"
        self.assertEqual(split_clauses(multi), ["第一段", "第二段"])

    def test_rule_fields_reported(self):
        self.assertIn("id", self.result["rule_fields"])
        self.assertIn("tooltip", self.result["rule_fields"])


if __name__ == "__main__":
    unittest.main()
