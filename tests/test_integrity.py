"""完整性模块与端到端流水线测试。"""

import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import main as rocky_main
from integrity import SOURCE_FILES, build_integrity_report, copy_sources, sha256_file


def write_source(root: Path) -> None:
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "MxMicroClient.config").write_text(
        json.dumps({"version": "4.6.7", "config": {}}, ensure_ascii=False), encoding="utf-8")
    (root / "config" / "AngelConfig.xml").write_text(
        '<data name="achieve_conf"><title id="1"/></data>', encoding="utf-8")
    (root / "config" / "CombatConfig.xml").write_text(
        '<Weathers><Weather id="1" tooltip="梦境环境：反转行动顺序"/></Weathers>', encoding="utf-8")
    (root / "config" / "LadderMatchConfig.xml").write_text(
        '<LadderMatchConfig><Medals><Medal name="甲"/></Medals></LadderMatchConfig>', encoding="utf-8")


class IntegrityTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.source = self.base / "src"
        self.raw = self.base / "raw"
        self.source.mkdir()
        write_source(self.source)

    def tearDown(self):
        self._tmp.cleanup()

    def test_all_source_files_declared(self):
        self.assertEqual(
            sorted(SOURCE_FILES),
            sorted(["MxMicroClient.config", "config/AngelConfig.xml",
                    "config/CombatConfig.xml", "config/LadderMatchConfig.xml"]),
        )

    def test_copy_verifies_hash(self):
        records = copy_sources(self.source, self.raw)
        self.assertEqual(len(records), 4)
        for record in records:
            self.assertTrue(record["present"])
            self.assertTrue(record["sha256_match"])
            self.assertTrue(record["size_match"])
            self.assertEqual(record["status"], "copied")

    def test_copy_does_not_modify_source(self):
        before = {p: sha256_file(p) for p in self.source.rglob("*") if p.is_file()}
        copy_sources(self.source, self.raw)
        after = {p: sha256_file(p) for p in self.source.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_report_reads_data_version(self):
        records = copy_sources(self.source, self.raw)
        report = build_integrity_report(records, self.raw)
        self.assertEqual(report["data_version"], "4.6.7")
        self.assertTrue(report["all_hashes_match"])
        self.assertEqual(report["files_ok"], 4)

    def test_missing_file_is_reported_not_fatal(self):
        (self.source / "config" / "CombatConfig.xml").unlink()
        records = copy_sources(self.source, self.raw)
        report = build_integrity_report(records, self.raw)
        self.assertEqual(report["file_count"], 3)
        self.assertFalse(report["all_hashes_match"])


class PipelineTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.source = self.base / "src"
        self.source.mkdir()
        write_source(self.source)

    def tearDown(self):
        self._tmp.cleanup()

    def test_end_to_end_outputs(self):
        raw = self.base / "raw"
        out = self.base / "parsed"
        summary = rocky_main.run(self.source, raw, out)

        for name in ("data_dictionary.json", "angel_config_structure.json",
                     "combat_rules.json", "client_config.json",
                     "ladder_match_config.json", "xml_table_structure.md",
                     "integrity_report.json", "integrity_report.md",
                     "parse_summary.json"):
            self.assertTrue((out / name).is_file(), f"缺少输出 {name}")

        self.assertEqual(summary["data_version"], "4.6.7")
        self.assertTrue(summary["all_hashes_match"])
        self.assertEqual(summary["combat_rules"], 1)
        self.assertGreater(summary["tables"], 0)

        report = json.loads((out / "integrity_report.json").read_text(encoding="utf-8"))
        self.assertTrue(report["all_hashes_match"])

    def test_source_untouched_after_pipeline(self):
        before = {p: sha256_file(p) for p in self.source.rglob("*") if p.is_file()}
        rocky_main.run(self.source, self.base / "raw", self.base / "parsed")
        after = {p: sha256_file(p) for p in self.source.rglob("*") if p.is_file()}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
