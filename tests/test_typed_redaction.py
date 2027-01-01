"""类型化模型脱敏(V2.1.1 新增)。

V2.1 的缺口: 通用行走 row_values(elem, transform) 做脱敏, 而类型化行走
model.from_element(elem) 完全不传 transform —— 类型化记录里的账号标识/令牌
原样泄漏。本文件锁定该行为已修复。
"""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from parser.angel_parser import parse_angel_config
from parser.redaction import REDACTED, is_sensitive_key, redact_transform
from models.combat_rule import CombatRule
from models.item import Item
from models.skill import Skill, Talent
from models.spirit import NamedId, Spirit, SpiritSkin


def write_container(path: Path, xml_body: str) -> None:
    path.write_bytes(b"\x0b\x81\xca\x35" + xml_body.encode("utf-8"))


class TypedModelRedactionTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.path = Path(self._tmp.name) / "AngelConfig.xml"

    def tearDown(self):
        self._tmp.cleanup()

    def test_typed_attribute_is_redacted(self):
        write_container(self.path,
                        '<SpiritConfig name="spirit_conf">'
                        '<SpiritDes id="3262" name="火花" uin="123456789" pskey="SEKRET"/>'
                        '</SpiritConfig>')
        rec = parse_angel_config(self.path)["typed_records"]["spirit_conf.SpiritDes"][0]
        blob = json.dumps(rec, ensure_ascii=False)
        self.assertNotIn("123456789", blob)
        self.assertNotIn("SEKRET", blob)
        self.assertTrue(rec["uin"]["redacted"])
        self.assertEqual(rec["uin"]["value"], REDACTED)

    def test_typed_child_element_is_redacted(self):
        # 包装行判定要求 >=2 个同标签子元素(真实数据 ItemConfig 有 7628 个 Item)
        write_container(self.path,
                        '<ItemConfig name="ItemConfig"><Items>'
                        '<Item><ID>1</ID><Name>n</Name><token>TOK</token></Item>'
                        '<Item><ID>2</ID><Name>m</Name></Item>'
                        '</Items></ItemConfig>')
        rec = parse_angel_config(self.path)["typed_records"]["ItemConfig.Item"][0]
        blob = json.dumps(rec, ensure_ascii=False)
        self.assertNotIn("TOK", blob)
        self.assertEqual(rec["ID"], "1")
        self.assertEqual(rec["Name"], "n")
        self.assertTrue(rec["token"]["redacted"])

    def test_normal_values_untouched(self):
        write_container(self.path,
                        '<SpiritConfig name="spirit_conf">'
                        '<SpiritDes id="3262" name="火花" catchrate="250" iconSrc="001-.png"/>'
                        '</SpiritConfig>')
        rec = parse_angel_config(self.path)["typed_records"]["spirit_conf.SpiritDes"][0]
        self.assertEqual(rec["id"], "3262")
        self.assertEqual(rec["name"], "火花")
        self.assertEqual(rec["catchrate"], "250")
        self.assertEqual(rec["iconSrc"], "001-.png")

    def test_numeric_ids_not_over_masked(self):
        write_container(self.path,
                        '<FurnitureConstInfo name="FurnitureConstInfo">'
                        '<Furniture id="120000001" name="宠物仓库"/>'
                        '</FurnitureConstInfo>')
        # Furniture 不是类型化目标, 走通用行路径
        rec = parse_angel_config(self.path)["typed_records"]["FurnitureConstInfo.Furniture"][0]
        self.assertEqual(rec["values"]["id"], "120000001")

    def test_models_accept_transform(self):
        """所有类型化模型都应接受 transform 参数(V2.1.1 新契约)。"""
        import xml.etree.ElementTree as ET
        elem = ET.fromstring('<x id="1" uin="999"/>')
        for model in (Item, Skill, Talent, Spirit, SpiritSkin, NamedId, CombatRule):
            obj = model.from_element(elem, transform=redact_transform())
            blob = json.dumps(obj.to_dict(), ensure_ascii=False, default=str)
            self.assertNotIn("999", blob, f"{model.__name__} 未应用脱敏")

    def test_models_still_work_without_transform(self):
        import xml.etree.ElementTree as ET
        elem = ET.fromstring('<x id="1" uin="999"/>')
        for model in (Item, Skill, Talent, Spirit, SpiritSkin, NamedId, CombatRule):
            obj = model.from_element(elem)
            self.assertIsNotNone(obj)

    def test_sensitive_key_detection_covers_token_family(self):
        for key in ("uin", "pskey", "skey", "angel_key", "token", "rejectVipUins"):
            self.assertTrue(is_sensitive_key(key), key)

    def test_sensitive_key_detection_covers_multiword_keys(self):
        """V2.1.1 修复: 多词敏感词必须整词命中(拆词后会漏)。"""
        for key in ("angel_key", "angel_uin", "open_id", "id_card",
                    "real_name", "access_token", "refresh_token"):
            self.assertTrue(is_sensitive_key(key), key)

    def test_non_sensitive_keys_not_flagged(self):
        for key in ("id", "name", "iconSrc", "catchrate", "backgroundSceneCode",
                    "combatModeData", "isCombatMode"):
            self.assertFalse(is_sensitive_key(key), key)


if __name__ == "__main__":
    unittest.main()
