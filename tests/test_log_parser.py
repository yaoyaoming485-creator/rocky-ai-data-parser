"""明曦客户端日志解析测试。

样本行取自 2027-01-01 17:01 的一次真实客户端运行(明曦微端 Pro 4.6.7)。
"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from parser.log_parser import discover_log_paths, parse_line, parse_log

REAL_SAMPLE = (
    "2027-01-01 17:01:23 [Info] default: Start logging...\n"
    "2027-01-01 17:06:34 [Warning] default: Unexcept Interrupt(Recv): "
    '"recv 95270000000B061A8FF3E23B4D5850420000008D000000000000000001000001'
    'DD0073008D0096008C008700A50A0A0B0A0900000CBE64000000000C02680265942711000000000A6'
    '401DD0103014701D6018F010D01DD181E1E1F181A0000FCFC00040004080A0A000DA50C000DA40C000DA1'
    '0600010000000000000000000001000000000000000000000064000100000000000000000000000000000'
    '00000000"\n'
)


class LogParserTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.path = Path(self._tmp.name) / "Mx-MicroClient.log"
        self.path.write_text(REAL_SAMPLE, encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_parse_info_line(self):
        entry = parse_line("2027-01-01 17:01:23 [Info] default: Start logging...")
        self.assertTrue(entry["parsed"])
        self.assertEqual(entry["timestamp"], "2027-01-01 17:01:23")
        self.assertEqual(entry["level"], "Info")
        self.assertEqual(entry["channel"], "default")
        self.assertEqual(entry["message"], "Start logging...")
        self.assertEqual(entry["frames"], [])

    def test_parse_warning_with_frame(self):
        entry = parse_line(REAL_SAMPLE.splitlines()[1])
        self.assertTrue(entry["parsed"])
        self.assertEqual(entry["level"], "Warning")
        self.assertEqual(len(entry["frames"]), 1)
        frame = entry["frames"][0]
        self.assertTrue(frame["hex"].startswith("95270000000B061A8"))
        self.assertEqual(frame["byte_length"], len(frame["hex"]) // 2)
        self.assertGreater(frame["byte_length"], 100)

    def test_frame_hex_kept_verbatim(self):
        raw_line = REAL_SAMPLE.splitlines()[1]
        entry = parse_line(raw_line)
        source_hex = entry["frames"][0]["hex"]
        # 原样保留: 与源行中的十六进制串逐字符一致(含大小写)
        self.assertIn('"recv ' + source_hex + '"', raw_line)
        self.assertTrue(all(c in "0123456789abcdefABCDEF" for c in source_hex))
        self.assertNotEqual(source_hex, source_hex.lower())  # 源日志为大写混写

    def test_non_log_line(self):
        entry = parse_line("just some text without structure")
        self.assertFalse(entry["parsed"])
        self.assertIsNone(entry["level"])

    def test_blank_line_ignored(self):
        self.assertIsNone(parse_line(""))
        self.assertIsNone(parse_line("   "))

    def test_parse_log_report(self):
        report = parse_log(self.path)
        self.assertTrue(report["present"])
        self.assertEqual(report["line_count"], 2)
        self.assertEqual(report["levels"], {"Info": 1, "Warning": 1})
        self.assertEqual(report["channels"], {"default": 2})
        self.assertEqual(report["frame_count"], 1)

    def test_missing_log_reported_not_fatal(self):
        report = parse_log(Path(self._tmp.name) / "nope.log")
        self.assertFalse(report["present"])
        self.assertEqual(report["line_count"], 0)
        self.assertIn("退出", report["reason"])

    def test_discover_paths_on_empty_dir(self):
        self.assertEqual(discover_log_paths(Path(self._tmp.name)), [])


if __name__ == "__main__":
    unittest.main()
