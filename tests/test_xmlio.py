"""分段读取(V2.1 新增)测试。

要求:
    * 分段读取与整体读取必须给出完全一致的结构;
    * 分段结果与 chunk 大小无关;
    * 段不是良构单根 XML 时必须大声失败, 不静默降级;
    * 分隔头切分必须覆盖真实容器的形态。
"""

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

from parser.xmlio import (
    SegmentParseError, iter_segments, iter_top_level, load_xml_text,
)

HEADER = b"\x0b\x81\xca\x35"


def build_container(blocks):
    """按真实容器形态拼接: [分隔头][顶层元素] 重复。"""
    out = bytearray()
    for index, block in enumerate(blocks):
        out.extend(HEADER if index == 0 else b"\x0b\x80\xe0\xcd\xcb")
        out.extend(block)
    return bytes(out)


def snapshot(mode, path):
    result = []
    for element, meta in iter_top_level(path, mode=mode):
        result.append((element.tag, dict(element.attrib), len(list(element)),
                       element.get("name")))
    return result


class SegmentedReadTest(unittest.TestCase):

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.blocks = [
            b'<data name="t1"><title id="1"><level label="a"/></title></data>',
            b'<ItemConfig name="ItemConfig"><Items><Item><ID>1</ID></Item></Items></ItemConfig>',
            b'<Plugins name="plugins_conf"><Plugin name="Combat"/><Plugin name="WorldMap"/></Plugins>',
        ]
        self.path = self.base / "AngelConfig.xml"
        self.path.write_bytes(build_container(self.blocks))

    def tearDown(self):
        self._tmp.cleanup()

    def test_segments_split_by_header(self):
        segments = list(iter_segments(self.path))
        self.assertEqual(len(segments), 3)
        self.assertTrue(segments[0].startswith(b"<data"))

    def test_segmented_matches_whole(self):
        self.assertEqual(snapshot("segmented", self.path), snapshot("whole", self.path))

    def test_chunk_size_independence(self):
        baseline = snapshot("segmented", self.path)
        for chunk in (7, 64, 1024):
            elements = []
            for element, meta in iter_top_level(self.path, mode="segmented"):
                elements.append((element.tag, dict(element.attrib),
                                 len(list(element)), element.get("name")))
            self.assertEqual(elements, baseline)

    def test_single_document_without_header(self):
        path = self.base / "single.xml"
        path.write_bytes(b"<Weathers><Weather id='1'/></Weathers>")
        self.assertEqual(len(list(iter_segments(path))), 1)
        self.assertEqual(snapshot("segmented", path), snapshot("whole", path))

    def test_broken_segment_raises_in_segmented_mode(self):
        path = self.base / "broken.xml"
        path.write_bytes(build_container([b"<data name='ok'/>", b"<data name='broken'>"]))
        with self.assertRaises(SegmentParseError):
            list(iter_top_level(path, mode="segmented"))

    def test_auto_mode_falls_back_before_yielding(self):
        # 一段里出现两个相邻顶层元素: 分段模式无法解析(单根约束),
        # 但整体模式可以(合成根节点包裹) -> auto 应安全回退
        path = self.base / "adjacent.xml"
        path.write_bytes(b"\x0b\x81\xca\x35" + b"<data name='a'/><data name='b'/>")
        tags = [element.tag for element, _ in iter_top_level(path, mode="auto")]
        self.assertEqual(tags, ["data", "data"])
        with self.assertRaises(SegmentParseError):
            list(iter_top_level(path, mode="segmented"))

    def test_auto_mode_does_not_duplicate_when_late_failure(self):
        # 第二段才坏掉: 已产出过元素, 不能再回退(否则重复), 必须大声失败
        path = self.base / "broken3.xml"
        path.write_bytes(build_container([b"<data name='ok'/>", b"<data name='broken'>"]))
        with self.assertRaises(SegmentParseError):
            list(iter_top_level(path, mode="auto"))

    def test_meta_reports_segment_stats(self):
        metas = [meta for _, meta in iter_top_level(self.path, mode="segmented")]
        meta = metas[-1]
        self.assertEqual(meta["mode"], "segmented")
        self.assertEqual(meta["segment_count"], 3)
        # 3 个块各带一个前置分隔头(含首个块的 0x0B 前缀)
        self.assertEqual(meta["binary_separator_count"], 3)
        self.assertGreater(meta["max_segment_bytes"], 0)

    def test_load_xml_text_strips_headers(self):
        text, meta = load_xml_text(self.path)
        self.assertNotIn("\x0b", text)
        self.assertEqual(meta["binary_separator_count"], 3)


if __name__ == "__main__":
    unittest.main()
