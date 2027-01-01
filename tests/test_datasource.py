"""数据源抽象(V2.1.1 新增)测试。"""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from datasource import MingXiDataSource
from integrity import sha256_file


def build_source(root: Path) -> None:
    (root / "config").mkdir(parents=True)
    (root / "cache" / "spirit").mkdir(parents=True)
    (root / "MxMicroClient.config").write_text(
        json.dumps({"version": "4.6.7", "config": {}}, ensure_ascii=False), encoding="utf-8")
    (root / "config" / "AngelConfig.xml").write_bytes(
        b"\x0b\x81\xca\x35" + b'<data name="t"><title id="1"/></data>')
    (root / "config" / "CombatConfig.xml").write_text(
        '<Weathers><Weather id="1" tooltip="x"/></Weathers>', encoding="utf-8")
    (root / "config" / "LadderMatchConfig.xml").write_text(
        '<LadderMatchConfig><Medals><Medal name="a"/></Medals></LadderMatchConfig>',
        encoding="utf-8")
    (root / "cache" / "spirit" / "3262-").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)


class DataSourceTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.source = self.base / "src"
        self.source.mkdir()
        build_source(self.source)
        self.logs = self.base / "logs"
        self.ds = MingXiDataSource(source_root=self.source,
                                   snapshot_root=self.base / "snapshots",
                                   log_root=self.logs)

    def tearDown(self):
        self._tmp.cleanup()

    def test_discover_lists_all_data_files(self):
        facts = self.ds.discover()
        self.assertEqual(len(facts), 4)
        names = sorted(f.relative_path for f in facts)
        self.assertEqual(names, [
            "MxMicroClient.config", "config/AngelConfig.xml",
            "config/CombatConfig.xml", "config/LadderMatchConfig.xml"])
        for fact in facts:
            self.assertEqual(len(fact.sha256), 64)
            self.assertGreater(fact.size, 0)

    def test_cache_files_indexed(self):
        cache = self.ds.cache_files()
        self.assertEqual(len(cache), 1)
        self.assertEqual(cache[0].relative_path, "cache/spirit/3262-")

    def test_snapshot_copies_and_verifies(self):
        manifest = self.ds.snapshot()
        self.assertTrue(Path(manifest["snapshot_dir"]).is_dir())
        for entry in manifest["files"]:
            self.assertTrue(entry["copied"])
            self.assertTrue(entry["sha256_match"])
        copied = Path(manifest["snapshot_dir"]) / "AngelConfig.xml"
        self.assertTrue(copied.is_file())
        self.assertEqual(sha256_file(copied),
                         sha256_file(self.source / "config" / "AngelConfig.xml"))
        self.assertTrue((Path(manifest["snapshot_dir"]) / "manifest.json").is_file())

    def test_snapshot_never_writes_to_source(self):
        before = {p: sha256_file(p) for p in self.source.rglob("*") if p.is_file()}
        self.ds.snapshot()
        after = {p: sha256_file(p) for p in self.source.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_drift_detects_change(self):
        self.ds.snapshot()
        report = self.ds.drift()
        self.assertFalse(report.has_drift)
        (self.source / "MxMicroClient.config").write_text(
            json.dumps({"version": "4.6.7", "config": {"isMediaMuted": True}}),
            encoding="utf-8")
        report = self.ds.drift()
        self.assertTrue(report.has_drift)
        self.assertIn("MxMicroClient.config", report.changed)
        self.assertEqual(report.unchanged, ["config/AngelConfig.xml",
                                            "config/CombatConfig.xml",
                                            "config/LadderMatchConfig.xml"])

    def test_drift_detects_removed_file(self):
        self.ds.snapshot()
        (self.source / "config" / "CombatConfig.xml").unlink()
        report = self.ds.drift()
        self.assertIn("config/CombatConfig.xml", report.removed)

    def test_drift_without_snapshot(self):
        report = self.ds.drift()
        self.assertIsNone(report.previous_snapshot)
        self.assertEqual(len(report.added), 4)

    def test_transient_log_lifecycle(self):
        """日志退出即删: 存在时可被快照, 不存在时也不报错。"""
        self.assertEqual(self.ds.log_candidates(), [])
        version_dir = self.logs / "4.6.7"
        version_dir.mkdir(parents=True)
        log_file = version_dir / "Mx-MicroClient.log"
        log_file.write_text("2027-01-01 17:01:23 [Info] default: Start logging...\n",
                            encoding="utf-8")
        self.assertEqual(len(self.ds.log_candidates()), 1)
        manifest = self.ds.snapshot()
        self.assertEqual(len(manifest["logs"]), 1)
        self.assertIsNotNone(manifest["logs"][0]["copied"])
        log_file.unlink()
        self.assertEqual(self.ds.log_candidates(), [])


if __name__ == "__main__":
    unittest.main()
