"""MxMicroClient.config 解析器与脱敏测试。"""

import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from parser.config_parser import parse_client_config, type_name
from parser.redaction import is_sensitive_key, redact_text

FIXTURE = {
    "config": {
        "isCombatMode": True,
        "combatModeData": 1,
        "backgroundSceneCode": 10682369,
        "idealWorkingSize": 400,
        "isMediaMuted": False,
        "defaultQuality": 2,
    },
    "notice": "",
    "rejectVipUins": ["123456789"],
    "rules": {
        "description": "",
        "skinRules": [],
        "spiritRules": [],
    },
    "version": "4.6.7",
}


class ConfigParserTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.path = Path(self._tmp.name) / "MxMicroClient.config"
        self.path.write_text(json.dumps(FIXTURE, ensure_ascii=False), encoding="utf-8")
        self.before = self.path.read_bytes()
        self.result = parse_client_config(self.path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_version_extracted(self):
        self.assertEqual(self.result["version"], "4.6.7")

    def test_key_paths_and_types(self):
        paths = {e["path"]: e["type"] for e in self.result["entries"]}
        self.assertEqual(paths["config.isCombatMode"], "boolean")
        self.assertEqual(paths["config.combatModeData"], "integer")
        self.assertEqual(paths["config.backgroundSceneCode"], "integer")
        self.assertEqual(paths["config.idealWorkingSize"], "integer")
        self.assertEqual(paths["version"], "string")
        self.assertEqual(paths["rules.skinRules"], "array")

    def test_type_name_bool_before_int(self):
        self.assertEqual(type_name(True), "boolean")
        self.assertEqual(type_name(1), "integer")

    def test_account_identifier_masked(self):
        masked = self.result["redacted_document"]["rejectVipUins"]
        self.assertNotIn("123456789", json.dumps(masked, ensure_ascii=False))
        self.assertTrue(masked["redacted"])
        self.assertEqual(masked["original_length"], 1)
        self.assertEqual(masked["value"], ["[REDACTED]"])

    def test_sensitive_key_detection(self):
        self.assertTrue(is_sensitive_key("rejectVipUins"))
        self.assertTrue(is_sensitive_key("angel_uin"))
        self.assertTrue(is_sensitive_key("pskey"))
        self.assertFalse(is_sensitive_key("isCombatMode"))
        self.assertFalse(is_sensitive_key("backgroundSceneCode"))

    def test_free_text_personal_data_masked(self):
        self.assertNotIn("a@b.com", redact_text("联系 a@b.com 获取"))

    def test_game_ids_not_masked(self):
        self.assertEqual(redact_text("道具 16842754"), "道具 16842754")

    def test_rules_section_reported(self):
        self.assertEqual(self.result["rules_section"]["types"]["skinRules"], "array")
        self.assertEqual(self.result["rules_section"]["lengths"]["skinRules"], 0)

    def test_source_file_not_modified(self):
        self.assertEqual(self.before, self.path.read_bytes())
        self.assertEqual(hashlib.sha256(self.before).hexdigest(),
                         hashlib.sha256(self.path.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
