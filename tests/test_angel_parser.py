"""AngelConfig 解析器测试。"""

import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from parser.angel_parser import MAX_SAMPLES_PER_TABLE, build_data_dictionary, parse_angel_config

FIXTURE = """<data name="achieve_conf">
  <title id="1" tips="成功捕获宠物数量达到$total$" type="1">
    <level id="1" label="捕宠达人" total="1000"/>
  </title>
  <title id="2" tips="消耗10个以上的咕噜球捕获到宠物数量达到$total$" type="1">
    <level id="1" label="烧钱的宠物" total="10"/>
  </title>
</data>
<ItemConfig name="ItemConfig">
  <Items>
    <Item><ID>16842754</ID><Name>小瓶HP药剂</Name><Price>10</Price><Desc><![CDATA[让宠物恢复30HP。]]></Desc><Unique>0</Unique><ExpireTime>0</ExpireTime></Item>
    <Item><ID>16842755</ID><Name>大瓶HP药剂</Name><Price>100</Price><Desc><![CDATA[让宠物恢复60HP。]]></Desc><Unique>0</Unique><ExpireTime>0</ExpireTime></Item>
  </Items>
</ItemConfig>
<SpiritConfig name="spirit_conf">
  <PropertyDes id="1" name="属性"/>
  <SpiritDes id="3262" name="火花" description="测试精灵" group="1" catchrate="0.5" iconSrc="a.png" unexpectedAttr="保留我"/>
</SpiritConfig>
<Plugins name="plugins_conf">
  <Plugin name="Combat" label="战斗" version="1.0" domain="17roco"/>
  <Plugin name="LadderMatch" label="排位" version="1.0" domain="17roco" uin="123456789"/>
</Plugins>
"""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class AngelParserTest(unittest.TestCase):
    """常规(良构) XML 输入。"""

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.path = Path(self._tmp.name) / "AngelConfig.xml"
        self.path.write_text(FIXTURE, encoding="utf-8")
        self.before_hash = sha256(self.path)
        self.result = parse_angel_config(self.path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_discovers_all_named_tables(self):
        tables = self.result["tables"]
        self.assertEqual(
            sorted(tables),
            sorted(["achieve_conf", "ItemConfig", "spirit_conf", "plugins_conf"]),
        )

    def test_root_has_no_single_element(self):
        self.assertEqual(self.result["root"]["top_level_element_count"], 4)
        self.assertIn("note", self.result["root"])

    def test_row_counts_per_element(self):
        achieve = self.result["tables"]["achieve_conf"]
        schema = {r["element"]: r["count"] for r in achieve["row_schemas"]}
        self.assertEqual(schema["title"], 2)

        items = self.result["tables"]["ItemConfig"]
        schema = {r["element"]: r["count"] for r in items["row_schemas"]}
        # Items 是包装元素(其子元素才是记录), 不计入行统计
        self.assertEqual(schema["Item"], 2)
        self.assertNotIn("Items", schema)
        self.assertEqual(items["wrapper_elements"], ["Items"])

    def test_typed_models_built(self):
        records = self.result["typed_records"]
        self.assertEqual(len(records["ItemConfig.Item"]), 2)
        first = records["ItemConfig.Item"][0]
        self.assertEqual(first["ID"], "16842754")
        self.assertEqual(first["Name"], "小瓶HP药剂")
        self.assertEqual(first["Price"], "10")

        spirits = records["spirit_conf.SpiritDes"]
        self.assertEqual(len(spirits), 1)
        self.assertEqual(spirits[0]["id"], "3262")
        self.assertEqual(spirits[0]["name"], "火花")

    def test_unknown_attributes_kept_in_extra(self):
        spirit = self.result["typed_records"]["spirit_conf.SpiritDes"][0]
        self.assertEqual(spirit["unexpectedAttr"], "保留我")

    def test_original_field_names_preserved(self):
        dictionary = build_data_dictionary(self.result)
        fields = {f["field"] for f in dictionary["ItemConfig"]["fields"]}
        self.assertTrue({"ID", "Name", "Price", "Desc", "Unique", "ExpireTime"} <= fields)

    def test_samples_capped_at_five(self):
        for table in self.result["tables"].values():
            self.assertLessEqual(len(table["samples"]), MAX_SAMPLES_PER_TABLE)

    def test_sensitive_attribute_is_masked(self):
        plugins = self.result["tables"]["plugins_conf"]
        masked = False
        for sample in plugins["samples"]:
            value = sample["values"].get("uin")
            if value is not None:
                self.assertNotEqual(value, "123456789")
                masked = True
        self.assertTrue(masked, "uin 属性应当被脱敏")

    def test_source_file_not_modified(self):
        self.assertEqual(self.before_hash, sha256(self.path))

    def test_data_dictionary_built(self):
        dictionary = build_data_dictionary(self.result)
        self.assertIn("spirit_conf", dictionary)
        self.assertEqual(dictionary["ItemConfig"]["row_count"], 2)  # 两条 Item 记录
        names = {f["field"] for f in dictionary["spirit_conf"]["fields"]}
        self.assertIn("catchrate", names)
        self.assertIn("iconSrc", names)


class BinaryContainerTest(unittest.TestCase):
    """真实容器形态: 0x0B + 二进制头 + 顶层元素(AngelConfig.xml 实测格式)。"""

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.path = Path(self._tmp.name) / "AngelConfig.xml"

    def tearDown(self):
        self._tmp.cleanup()

    def test_binary_separators_detected_and_stripped(self):
        raw = (b"\x0b\x81\xca\x35" +
               b'<data name="t1"><title id="1"/></data>' +
               b"\x0b\x80\xe0\xcd\xcb" +
               b'<data name="t2"><title id="2"/><title id="3"/></data>')
        self.path.write_bytes(raw)
        result = parse_angel_config(self.path)
        meta = result["source_read_meta"]
        self.assertEqual(meta["binary_separator_count"], 2)
        self.assertEqual(meta["first_binary_separator_hex"], "0b81ca35")
        self.assertEqual(meta["container"], "concatenated_top_level_elements")
        self.assertEqual(sorted(result["tables"]), ["t1", "t2"])
        self.assertEqual(result["tables"]["t2"]["row_count"], 2)

    def test_invalid_control_chars_removed(self):
        # 控制字符不在 0x0B 分隔头里, 会走"非法控制字符清理"分支
        self.path.write_bytes(b'<data name="x"><t v="1"\x01/></data>')
        result = parse_angel_config(self.path)
        self.assertIn("x", result["tables"])
        self.assertEqual(result["source_read_meta"]["invalid_control_chars_removed"], 1)

    def test_source_bytes_not_modified(self):
        raw = b"\x0b\x81\xca\x35" + b'<data name="t1"><title id="1"/></data>'
        self.path.write_bytes(raw)
        before = sha256(self.path)
        parse_angel_config(self.path)
        self.assertEqual(before, sha256(self.path))


if __name__ == "__main__":
    unittest.main()
