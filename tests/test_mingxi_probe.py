"""V3.2 明曦只读探测器的单元测试与模拟数据测试。

全部离线运行: 用临时目录与合成的控件树, 不访问网络, 不碰明曦目录。
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import unittest

from tools.mingxi_probe import config_probe, file_monitor, paths, report, uia_probe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE_DIR = os.path.join(ROOT, "tools", "mingxi_probe")


class PathsTest(unittest.TestCase):
    """路径定位。"""

    def test_appdata_and_temp_paths_follow_env(self):
        old_app = os.environ.get("APPDATA")
        old_local = os.environ.get("LOCALAPPDATA")
        try:
            os.environ["APPDATA"] = r"C:\fake\appdata"
            os.environ["LOCALAPPDATA"] = r"C:\fake\local"
            self.assertTrue(paths.appdata_dir().endswith(
                os.path.join("Tencent", "MingXi", "MxMicroClient")))
            self.assertTrue(paths.temp_dir().endswith(os.path.join("Temp", "MingXi")))
            self.assertTrue(paths.config_path().endswith("MxMicroClient.config"))
            self.assertEqual(len(paths.watch_targets()), 2)
        finally:
            if old_app is None:
                os.environ.pop("APPDATA", None)
            else:
                os.environ["APPDATA"] = old_app
            if old_local is None:
                os.environ.pop("LOCALAPPDATA", None)
            else:
                os.environ["LOCALAPPDATA"] = old_local

    def test_describe_reports_existence(self):
        info = paths.describe()
        for key in ("appdata_dir", "temp_dir", "config_path", "appdata_dir_exists",
                    "temp_dir_exists", "config_exists"):
            self.assertIn(key, info)


class ConfigProbeTest(unittest.TestCase):
    """配置项调查(只读)。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="v32-cfg-")
        self.path = os.path.join(self.tmp, "MxMicroClient.config")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, data):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)

    def test_target_keys_are_read(self):
        self._write({"config": {"isCombatRecordEnabled": False,
                            "combatRecordFlags": 10617352,
                            "isWatcherEnabled": True,
                            "watcherModeFlags": 3,
                            "isReplayOnly": False,
                            "version": "4.6.7"}, "version": "4.6.7"})
        out = config_probe.probe_config(self.path)
        self.assertTrue(out["exists"])
        self.assertTrue(out["read_only"])
        self.assertEqual(out["targets"]["isCombatRecordEnabled"]["value"], False)
        self.assertEqual(out["targets"]["isWatcherEnabled"]["value"], True)
        self.assertEqual(out["targets"]["isReplayOnly"]["value"], False)
        self.assertEqual(out["targets"]["combatRecordFlags"]["value"], 10617352)
        self.assertEqual(out["version"], "4.6.7")

    def test_all_five_targets_accounted_for(self):
        self._write({"config": {}})
        out = config_probe.probe_config(self.path)
        for key in config_probe.TARGET_KEYS:
            self.assertIn(key, out["targets"])
            self.assertFalse(out["targets"][key]["present"])

    def test_flags_are_decoded_without_semantic_guessing(self):
        out = config_probe.decode_flags(10617352)
        self.assertEqual(out["value"], 10617352)
        self.assertTrue(out["is_int"])
        self.assertIn(3, out["bits_set"])
        self.assertIn(21, out["bits_set"])
        self.assertIn("语义猜测", out["note"])

    def test_non_int_flags_are_kept_as_is(self):
        out = config_probe.decode_flags("not-a-number")
        self.assertFalse(out["is_int"])
        self.assertEqual(out["value"], "not-a-number")

    def test_sensitive_values_are_redacted(self):
        self._write({"config": {"accessToken": "SECRET-TOKEN",
                            "userPassword": "PWD", "isWatcherEnabled": True}})
        out = config_probe.probe_config(self.path)
        self.assertEqual(out["targets"]["isWatcherEnabled"]["value"], True)
        raw = json.dumps(out, ensure_ascii=False)
        self.assertNotIn("SECRET-TOKEN", raw)
        self.assertNotIn("PWD", raw)

    def test_missing_config_is_reported(self):
        out = config_probe.probe_config(os.path.join(self.tmp, "nope.config"))
        self.assertFalse(out["exists"])
        self.assertIn("error", out)


class FileMonitorTest(unittest.TestCase):
    """文件变化监测。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="v32-files-")
        self.dir_a = os.path.join(self.tmp, "a")
        self.dir_b = os.path.join(self.tmp, "b")
        os.makedirs(self.dir_a)
        os.makedirs(self.dir_b)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, path, content="x", mtime=None):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        if mtime is not None:
            os.utime(path, (mtime, mtime))

    def test_categorize_by_name(self):
        self.assertEqual(file_monitor.categorize("a.xml"), "xml_config")
        self.assertEqual(file_monitor.categorize("a.config"), "config")
        self.assertEqual(file_monitor.categorize("a.png"), "image")
        self.assertEqual(file_monitor.categorize("a.log"), "log")
        self.assertEqual(file_monitor.categorize("weird"), "other")

    def test_static_config_is_not_battle_record(self):
        self.assertFalse(file_monitor.is_battle_related("CombatConfig.xml"))
        self.assertFalse(file_monitor.is_battle_related("AngelConfig.xml"))
        self.assertFalse(file_monitor.is_battle_related("MxMicroClient.config"))

    def test_battle_record_names_are_flagged(self):
        self.assertTrue(file_monitor.is_battle_related("battle_record_2027.json"))
        self.assertTrue(file_monitor.is_battle_related("replay_001.bin"))
        self.assertFalse(file_monitor.is_battle_related("AngelConfig.xml"))

    def test_sniff_category_detects_extensionless_png(self):
        path = os.path.join(self.dir_a, "3262-")
        with open(path, "wb") as fh:
            fh.write(bytes([0x89]) + b"PNG\r\n\x1a\n" + b"\x00" * 16)
        self.assertEqual(file_monitor.sniff_category(path), "image")
        self.assertEqual(file_monitor.categorize("3262-"), "other")

    def test_snapshot_uses_sniffed_category(self):
        path = os.path.join(self.dir_a, "3262-")
        with open(path, "wb") as fh:
            fh.write(bytes([0x89]) + b"PNG\r\n\x1a\n" + b"\x00" * 16)
        snap = file_monitor.snapshot([self.dir_a])
        entry = list(snap.values())[0]
        self.assertEqual(entry.category, "image")

    def test_snapshot_lists_files(self):
        self._write(os.path.join(self.dir_a, "one.txt"))
        snap = file_monitor.snapshot([self.dir_a, self.dir_b])
        self.assertEqual(len(snap), 1)

    def test_diff_distinguishes_added_modified_removed(self):
        keep = os.path.join(self.dir_a, "keep.txt")
        gone = os.path.join(self.dir_a, "gone.txt")
        changed = os.path.join(self.dir_a, "changed.txt")
        self._write(keep)
        self._write(gone)
        self._write(changed, "v1", mtime=1000)
        before = file_monitor.snapshot([self.dir_a])
        time.sleep(0.02)
        self._write(changed, "v2-longer", mtime=2000)
        os.remove(gone)
        self._write(os.path.join(self.dir_a, "new.txt"))
        after = file_monitor.snapshot([self.dir_a])
        diff = file_monitor.diff(before, after)
        self.assertEqual([os.path.basename(x["path"]) for x in diff["added"]], ["new.txt"])
        self.assertEqual([os.path.basename(x["path"]) for x in diff["removed"]], ["gone.txt"])
        self.assertEqual([os.path.basename(x["path"]) for x in diff["modified"]], ["changed.txt"])
        self.assertEqual(diff["modified"][0]["size_delta"], len("v2-longer") - len("v1"))

    def test_summarize_counts(self):
        before = file_monitor.snapshot([self.dir_a])
        self._write(os.path.join(self.dir_a, "battle_record_1.json"))
        after = file_monitor.snapshot([self.dir_a])
        summary = file_monitor.summarize(file_monitor.diff(before, after))
        self.assertEqual(summary["added"], 1)
        self.assertEqual(len(summary["battle_related_changes"]), 1)

    def test_watch_reports_events(self):
        result = file_monitor.watch([self.dir_a], duration=1.2, interval=0.3)
        self.assertIn("events", result)
        self.assertIn("summary", result)
        self.assertGreaterEqual(result["rounds"], 1)


class UiaClassifyTest(unittest.TestCase):
    """UIA 控件分类(合成控件树)。"""

    def test_battle_signals_are_grouped(self):
        elements = [
            {"name": "精灵名称", "automation_id": "spiritName", "control_type": "Text",
             "value": "喵喵", "text": "", "class_name": ""},
            {"name": "HP", "automation_id": "hp", "control_type": "Text",
             "value": "90/120", "text": "", "class_name": ""},
            {"name": "PP", "automation_id": "pp", "control_type": "Text",
             "value": "3/10", "text": "", "class_name": ""},
            {"name": "天气", "automation_id": "weather", "control_type": "Text",
             "value": "暴晒天气", "text": "", "class_name": ""},
            {"name": "等级", "automation_id": "level", "control_type": "Text",
             "value": "30", "text": "", "class_name": ""},
        ]
        signals = uia_probe.classify_elements(elements)
        self.assertTrue(signals["spirit"])
        self.assertTrue(signals["hp"])
        self.assertTrue(signals["pp"])
        self.assertTrue(signals["weather"])
        self.assertTrue(signals["level"])

    def test_empty_tree_has_no_signals(self):
        signals = uia_probe.classify_elements([])
        self.assertEqual({k: len(v) for k, v in signals.items()},
                         {k: 0 for k in uia_probe.SIGNAL_KEYWORDS})

    def test_find_windows_returns_list(self):
        self.assertIsInstance(uia_probe.find_windows(), list)


class SafetyTest(unittest.TestCase):
    """安全边界自检: 探测器源码里不得出现侵入式 API。"""

    FORBIDDEN = ("ReadProcessMemory", "WriteProcessMemory", "VirtualAllocEx",
                 "SetWindowsHookEx", "CreateRemoteThread", "ImageGrab",
                 "pyautogui", "GetAsyncKeyState", "keybd_event")

    def _sources(self):
        for name in sorted(os.listdir(PROBE_DIR)):
            if name.endswith(".py") or name.endswith(".ps1"):
                path = os.path.join(PROBE_DIR, name)
                with open(path, encoding="utf-8-sig") as fh:
                    yield name, fh.read()

    def test_no_forbidden_api_in_probe_sources(self):
        for name, text in self._sources():
            for token in self.FORBIDDEN:
                self.assertNotIn(token, text, "{} 含有 {}".format(name, token))

    def test_no_ocr_engine_dependency(self):
        for name, text in self._sources():
            low = text.lower()
            self.assertNotIn("import pytesseract", low, name)
            self.assertNotIn("import easyocr", low, name)


class ReportConclusionTest(unittest.TestCase):
    """结论必须由数据推出, 不能凭空断言。"""

    def _report(self, uia_available=False, reason="没有窗口", battle_files=None):
        return {"uia": {"available": uia_available, "reason": reason,
                        "signals": {}},
                "uia_selftest": {"ok": True},
                "file_inventory": {"total_files": 3, "battle_related_files": battle_files or []},
                "file_watch": {"summary": {"battle_related_changes": []}},
                "config": {"targets": {"isCombatRecordEnabled": {"value": False},
                                       "combatRecordFlags": {"value": 10617352},
                                       "isWatcherEnabled": {"value": True},
                                       "watcherModeFlags": {"value": 3},
                                       "isReplayOnly": {"value": False}}}}

    def test_no_window_means_no_realtime_channel(self):
        concl = report.conclusions(self._report())
        self.assertFalse(concl["q1_uia"]["answer"])
        self.assertFalse(concl["q3_local_channel"]["answer"])
        self.assertEqual(concl["q1_uia"]["detail"], "没有窗口")

    def test_battle_file_flips_answer(self):
        files = [{"path": r"C:\x\battle_record_1.json", "battle_related": True}]
        concl = report.conclusions(self._report(battle_files=files))
        self.assertTrue(concl["q2_battle_files"]["answer"])
        self.assertTrue(concl["q3_local_channel"]["answer"])

    def test_config_switch_is_not_called_an_interface(self):
        concl = report.conclusions(self._report())
        joined = " ".join(concl["q4_fields"]["unknown_fields"])
        self.assertIn("不是数据接口", joined)


if __name__ == "__main__":
    unittest.main()
