"""重复 ID 处理(V2.1.2)测试。"""

import json
import unittest
from pathlib import Path

from battle.catalog import AmbiguousRecordError, MingXiCatalog, build_index, diff_fields

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_RAW = PROJECT_ROOT / "data" / "raw" / "AngelConfig.xml"

SYNTHETIC = {
    "spirit_conf.SpiritDes": [
        {"id": "1", "name": "唯一精灵", "mg": "10"},
        {"id": "2", "name": "完全重复A", "mg": "20"},
        {"id": "2", "name": "完全重复A", "mg": "20"},
        {"id": "3", "name": "内容不同A", "mg": "30"},
        {"id": "3", "name": "内容不同B", "mg": "31"},
    ],
}


class DuplicateIndexTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(SYNTHETIC)

    def test_unique_id_lookup(self):
        records = self.catalog.get_spirits_by_id("1")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "唯一精灵")

    def test_duplicate_id_returns_all_records(self):
        records = self.catalog.get_spirits_by_id("2")
        self.assertEqual(len(records), 2)
        self.assertEqual([r["name"] for r in records], ["完全重复A", "完全重复A"])

    def test_records_preserved_in_source_order(self):
        records = self.catalog.get_spirits_by_id("3")
        self.assertEqual([r["name"] for r in records], ["内容不同A", "内容不同B"])

    def test_total_records_not_reduced(self):
        total = sum(len(v) for v in self.catalog.spirits_by_id.values())
        self.assertEqual(total, len(SYNTHETIC["spirit_conf.SpiritDes"]))

    def test_distinct_id_count(self):
        self.assertEqual(len(self.catalog.spirits_by_id), 3)

    def test_identical_duplicates_detected(self):
        info = self.catalog.spirit_ambiguity("2")
        self.assertTrue(info["identical"])
        self.assertEqual(info["differing_fields"], [])

    def test_differing_duplicates_not_merged(self):
        info = self.catalog.spirit_ambiguity("3")
        self.assertFalse(info["identical"])
        self.assertIn("name", info["differing_fields"])
        self.assertIn("mg", info["differing_fields"])
        self.assertEqual(len(info["records"]), 2)

    def test_legacy_single_interface_raises_on_ambiguity(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.get_spirit("2")

    def test_legacy_single_interface_works_for_unique(self):
        self.assertEqual(self.catalog.get_spirit("1")["name"], "唯一精灵")

    def test_explicit_first_view(self):
        self.assertEqual(self.catalog.spirit_first("3")["name"], "内容不同A")

    def test_missing_id_returns_empty(self):
        self.assertEqual(self.catalog.get_spirits_by_id("999"), [])
        with self.assertRaises(KeyError):
            self.catalog.get_spirit("999")

    def test_duplicate_report_shape(self):
        report = self.catalog.duplicate_report()
        self.assertEqual(report["spirits"]["duplicate_id_count"], 2)
        self.assertEqual(report["spirits"]["identical_pair_count"], 1)
        self.assertEqual(report["spirits"]["differing_pair_count"], 1)
        ids = [d["id"] for d in report["spirits"]["duplicates"]]
        self.assertEqual(ids, ["2", "3"])

    def test_duplicate_warning_is_logged(self):
        """建索引时必须在日志里说明重复数量与 ID。"""
        import logging
        with self.assertLogs("rocky.catalog", level="WARNING") as captured:
            MingXiCatalog(SYNTHETIC)
        joined = "\n".join(captured.output)
        self.assertIn("重复 ID", joined)
        self.assertIn("2", joined)
        self.assertIn("3", joined)

    def test_build_index_helper(self):
        by_id, dups = build_index([{"id": "x"}, {"id": "x"}], "id")
        self.assertEqual(len(by_id["x"]), 2)
        self.assertTrue(dups["x"]["identical"])

    def test_diff_fields(self):
        self.assertEqual(diff_fields({"a": 1, "b": 2}, {"a": 1, "b": 3}), ["b"])


@unittest.skipUnless(REAL_RAW.is_file(), "需要 data/raw/AngelConfig.xml")
class RealDuplicateDataTest(unittest.TestCase):
    """真实数据上的重复 ID 事实(V2.1.2 验收基线)。"""

    @classmethod
    def setUpClass(cls):
        from parser.angel_parser import parse_angel_config
        cls.result = parse_angel_config(REAL_RAW)
        cls.catalog = MingXiCatalog(cls.result["typed_records"])

    def test_total_records_kept(self):
        self.assertEqual(len(self.result["typed_records"]["spirit_conf.SpiritDes"]), 6435)

    def test_distinct_id_count(self):
        self.assertEqual(len(self.catalog.spirits_by_id), 6433)

    def test_known_duplicate_ids(self):
        self.assertEqual(sorted(self.catalog.duplicate_ids), ["11627", "1712"])

    def test_all_records_accessible(self):
        self.assertEqual(len(self.catalog.get_spirits_by_id("1712")), 2)
        self.assertEqual(len(self.catalog.get_spirits_by_id("11627")), 2)

    def test_single_record_ids(self):
        self.assertEqual(len(self.catalog.get_spirits_by_id("1")), 1)

    def test_ambiguity_raised_on_real_duplicates(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.get_spirit("1712")

    def test_diagnostic_report_matches_reality(self):
        report = self.catalog.duplicate_report()
        self.assertEqual(report["spirits"]["total_records"], 6435)
        self.assertEqual(report["spirits"]["distinct_ids"], 6433)
        self.assertEqual(report["spirits"]["duplicate_id_count"], 2)
        self.assertEqual(report["spirits"]["extra_record_count"], 2)

    def test_skill_duplicates_also_detected(self):
        report = self.catalog.duplicate_report()
        self.assertGreaterEqual(report["skills"]["duplicate_id_count"], 1)


if __name__ == "__main__":
    unittest.main()
