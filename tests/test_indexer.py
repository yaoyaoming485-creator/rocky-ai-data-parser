"""本地索引与契约校验测试。"""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from battle.schema import BATTLE_STATE_SCHEMA, validate
from indexer import LocalIndex, flatten


class FlattenTest(unittest.TestCase):

    def test_flatten_nested(self):
        out = dict(flatten({"a": 1, "b": {"c": 2}}))
        self.assertEqual(out, {"a": 1, "b.c": 2})

    def test_flatten_list_uses_index(self):
        out = dict(flatten({"c": ["x", "y"]}))
        self.assertEqual(out, {"c[0]": "x", "c[1]": "y"})

    def test_flatten_keeps_original_names(self):
        out = dict(flatten({"Name": "n", "ID": "1"}))
        self.assertIn("Name", out)
        self.assertIn("ID", out)


class LocalIndexTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.tables = self.base / "tables"
        self.tables.mkdir()
        (self.tables / "ItemConfig.Item.jsonl").write_text(
            json.dumps({"element": "Item", "values": {"ID": "1", "Name": "小瓶"}},
                       ensure_ascii=False) + "\n" +
            json.dumps({"element": "Item", "values": {"ID": "2", "Name": "大瓶"}},
                       ensure_ascii=False) + "\n", encoding="utf-8")
        self.index = LocalIndex(self.base / "index.sqlite")

    def tearDown(self):
        self.index.close()
        self._tmp.cleanup()

    def test_build_and_count(self):
        counts = self.index.build(self.tables, {"data_version": "4.6.7"})
        self.assertEqual(counts["ItemConfig.Item"], 2)
        self.assertEqual(self.index.row_count("ItemConfig.Item"), 2)

    def test_find_by_field(self):
        self.index.build(self.tables)
        found = self.index.find_by_field("ItemConfig.Item", "ID", "2")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["values"]["Name"], "大瓶")

    def test_paths_of_keeps_original_names(self):
        self.index.build(self.tables)
        paths = self.index.paths_of("ItemConfig.Item")
        self.assertIn("ID", paths)
        self.assertIn("Name", paths)

    def test_table_names(self):
        self.index.build(self.tables)
        self.assertEqual(self.index.table_names(), ["ItemConfig.Item"])


class SchemaTest(unittest.TestCase):

    def test_valid_state_passes(self):
        state = {
            "battle_id": {"value": "b1", "provenance": "observation:x", "note": None},
            "phase": {"value": "combat", "provenance": "observation:x", "note": None},
            "round_index": {"value": 3, "provenance": "observation:x", "note": None},
            "weather": {
                "rule_id": {"value": "1", "provenance": "CombatConfig", "note": None},
                "description": {"value": "暴晒天气", "provenance": "CombatConfig", "note": None},
                "effect_on_this_skill": {"value": "UNKNOWN", "provenance": None, "note": "缺映射"},
            },
            "sides": {"self": {"side": "self", "spirits": [], "active_index": {
                "value": "UNKNOWN", "provenance": None, "note": None}}},
            "turn_order": {"value": [], "provenance": "observation:x", "note": None},
            "source_snapshot": None,
            "notes": [],
        }
        self.assertEqual(validate(state, BATTLE_STATE_SCHEMA), [])

    def test_missing_required_key_detected(self):
        self.assertTrue(validate({}, BATTLE_STATE_SCHEMA))

    def test_wrong_type_detected(self):
        state = {"battle_id": "not-a-field"}
        errors = validate(state, BATTLE_STATE_SCHEMA)
        self.assertTrue(any("battle_id" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
