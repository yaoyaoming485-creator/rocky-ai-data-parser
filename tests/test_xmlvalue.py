"""递归 XML -> JSON 转换的单元测试(V2.1 新增)。

覆盖审查要求的六类场景:
    重复子节点 / 三层及以上嵌套 / 子节点属性保留 /
    空节点 / 混合文本与子节点 / 简单记录格式兼容性
"""

import unittest
import xml.etree.ElementTree as ET

from xmlvalue import (
    ATTRS_KEY, CONTENT_KEY, TEXT_KEY,
    child_values, element_to_value, row_values,
)


def xml(text: str) -> ET.Element:
    return ET.fromstring(text)


class ElementToValueTest(unittest.TestCase):

    def test_plain_text_stays_string(self):
        elem = xml("<ID>16842754</ID>")
        self.assertEqual(element_to_value(elem), "16842754")

    def test_empty_node(self):
        elem = xml("<Reward/>")
        self.assertEqual(element_to_value(elem), "")

    def test_element_with_attributes_only(self):
        elem = xml('<Reward id="1" num="2"/>')
        self.assertEqual(element_to_value(elem), {ATTRS_KEY: {"id": "1", "num": "2"}})

    def test_element_with_attributes_and_text(self):
        elem = xml('<a v="1">hello</a>')
        self.assertEqual(element_to_value(elem), {
            TEXT_KEY: "hello",
            ATTRS_KEY: {"v": "1"},
        })

    def test_duplicate_children_become_list(self):
        elem = xml("<r><c>1</c><c>2</c><c>3</c></r>")
        self.assertEqual(element_to_value(elem), {"c": ["1", "2", "3"]})

    def test_duplicate_children_with_attributes(self):
        elem = xml('<r><c id="1"/><c id="2"/></r>')
        value = element_to_value(elem)
        self.assertEqual(len(value["c"]), 2)
        self.assertEqual(value["c"][0][ATTRS_KEY], {"id": "1"})
        self.assertEqual(value["c"][1][ATTRS_KEY], {"id": "2"})

    def test_three_level_nesting_preserved(self):
        elem = xml("<a><b><c><d>deep</d></c></b></a>")
        self.assertEqual(element_to_value(elem), {"b": {"c": {"d": "deep"}}})

    def test_four_level_nesting_with_attributes(self):
        elem = xml('<a x="1"><b y="2"><c z="3"><d w="4">leaf</d></c></b></a>')
        value = element_to_value(elem)
        self.assertEqual(value[ATTRS_KEY], {"x": "1"})
        self.assertEqual(value["b"][ATTRS_KEY], {"y": "2"})
        self.assertEqual(value["b"]["c"][ATTRS_KEY], {"z": "3"})
        self.assertEqual(value["b"]["c"]["d"][TEXT_KEY], "leaf")
        self.assertEqual(value["b"]["c"]["d"][ATTRS_KEY], {"w": "4"})

    def test_child_attributes_preserved(self):
        elem = xml('<r><c id="7" note="n"/></r>')
        value = element_to_value(elem)
        self.assertEqual(value["c"][ATTRS_KEY], {"id": "7", "note": "n"})

    def test_mixed_text_and_children(self):
        elem = xml("<a>before<b/>after</a>")
        value = element_to_value(elem)
        self.assertIn(CONTENT_KEY, value)
        self.assertEqual(value[CONTENT_KEY], ["before", "", "after"])

    def test_mixed_text_keeps_order(self):
        elem = xml("<a>t1<b id='1'/>t2<c/>t3</a>")
        value = element_to_value(elem)
        content = value[CONTENT_KEY]
        self.assertEqual(content[0], "t1")
        self.assertEqual(content[2], "t2")
        self.assertEqual(content[-1], "t3")
        self.assertEqual(content[1][ATTRS_KEY], {"id": "1"})

    def test_whitespace_only_text_normalised(self):
        elem = xml("<a>\n   <b>x</b>\n</a>")
        value = element_to_value(elem)
        self.assertEqual(value, {"b": "x"})

    def test_cdata_preserved(self):
        elem = xml("<Desc><![CDATA[让宠物恢复30HP。]]></Desc>")
        self.assertEqual(element_to_value(elem), "让宠物恢复30HP。")

    def test_transform_applied_to_attributes_and_text(self):
        seen = []

        def transform(key, value):
            seen.append(key)
            return value

        elem = xml('<a v="1"><b>text</b></a>')
        element_to_value(elem, transform)
        self.assertIn("v", seen)
        self.assertIn("b", seen)


class RowValuesTest(unittest.TestCase):

    def test_attributes_flattened_on_top(self):
        elem = xml('<Item id="1"><Name>x</Name></Item>')
        self.assertEqual(row_values(elem), {"id": "1", "Name": "x"})

    def test_duplicate_children_kept_as_list(self):
        elem = xml("<r><c>1</c><c>2</c></r>")
        self.assertEqual(row_values(elem), {"c": ["1", "2"]})

    def test_attribute_and_child_name_collision_keeps_both(self):
        elem = xml('<r id="attr"><id>child</id></r>')
        value = row_values(elem)
        self.assertEqual(value["id"], ["attr", "child"])

    def test_child_values_excludes_attributes(self):
        elem = xml('<r id="1"><c>x</c></r>')
        self.assertEqual(child_values(elem), {"c": "x"})

    def test_simple_record_format_unchanged(self):
        """V2.0 的简单格式: 叶子子元素 -> 文本字符串。"""
        elem = xml("<Item><ID>1</ID><Name>n</Name></Item>")
        self.assertEqual(row_values(elem), {"ID": "1", "Name": "n"})


if __name__ == "__main__":
    unittest.main()
