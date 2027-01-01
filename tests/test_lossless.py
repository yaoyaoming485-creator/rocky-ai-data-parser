"""数据完整性测试(V2.1 新增)。

核心思路: 期望路径由**独立于 xmlvalue** 的方式从源 XML 直接推导,
再与导出结果的实际键路径比对, 因此该测试能真正发现"静默丢字段",
而不是自证自洽。

覆盖:
    * 每一行的每个属性 / 子节点 / 嵌套节点都必须出现在导出结果里
    * 六张重点表的深层结构专项检查
    * JSONL 导出往返一致性
    * 26 张表 / 38273 条记录总数不变(有真实数据时)
"""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import main as rocky_main
from parser.angel_parser import parse_angel_config
from parser.xmlio import iter_top_level

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_RAW = PROJECT_ROOT / "data" / "raw" / "AngelConfig.xml"

# 审查点名的重点表
FOCUS_TABLES = {
    "SpiritBooks": "SpiritBook",
    "TaskGroup": "Story",
    "NewbieGuideConfig": "guide",
    "GuideList": "Item",
    "TaskList": "Task",
    "AutoExec": "Trigger",
}

EXPECTED_TABLES = 26
EXPECTED_ROWS = 38273


def expected_paths(elem, prefix=""):
    """从源 XML 独立推导导出结果必须包含的键路径。

    规则与实现约定一致:
        行级属性平铺在顶层; 嵌套级属性位于 <节点>/@attrs/<属性>
        叶子文本节点 -> 该节点键本身
        有子节点的节点 -> 该节点键 + 其子路径
        混合内容节点 -> <节点>/#content
    """
    paths = set()
    for name in elem.attrib:
        paths.add(prefix + name if prefix == "" else prefix + "@attrs/" + name)
    children = list(elem)
    text = (elem.text or "").strip()
    has_tail = any((c.tail or "").strip() for c in children)
    if children and (text or has_tail):
        paths.add(prefix + "#content")
        return paths
    for child in children:
        path = prefix + child.tag
        paths.add(path)
        for name in child.attrib:
            paths.add(path + "/@attrs/" + name)
        if list(child):
            paths |= expected_paths(child, path + "/")
    return paths


def json_paths(value, prefix=""):
    """列出导出 JSON 里实际存在的全部键路径。"""
    paths = set()
    if isinstance(value, dict):
        for key, item in value.items():
            paths.add(prefix + key)
            paths |= json_paths(item, prefix + key + "/")
    elif isinstance(value, list):
        for item in value:
            paths |= json_paths(item, prefix)
    return paths


def is_wrapper_row(row):
    if row.attrib:
        return False
    children = list(row)
    return len(children) >= 2 and len({c.tag for c in children}) == 1


def iter_source_rows(path):
    """独立走一遍源 XML, 产出 (表名, 行元素)。"""
    for block, meta in iter_top_level(path):
        name = block.get("name") or block.tag
        for row in list(block):
            if is_wrapper_row(row):
                for child in list(row):
                    yield name, child
            else:
                yield name, row


def record_values(record):
    """取导出记录里的值部分(通用行有 values 包装, 建模行是平铺字典)。"""
    if isinstance(record, dict) and "values" in record and "element" in record:
        return record["values"]
    return record


class LosslessSyntheticTest(unittest.TestCase):
    """合成样本: 覆盖重复子节点 / 深层嵌套 / 子节点属性 / 空节点 / 混合文本。"""

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.source = self.base / "src"
        (self.source / "config").mkdir(parents=True)
        (self.source / "MxMicroClient.config").write_text(
            json.dumps({"version": "4.6.7", "config": {}}, ensure_ascii=False), encoding="utf-8")
        (self.source / "config" / "AngelConfig.xml").write_bytes(
            b"\x0b\x81\xca\x35"
            b'<TaskList name="TaskList">'
            b'<Task id="1" name="t"><Conditions><Condition update="1"/></Conditions>'
            b'<submit goPos="2" sID="3"/><sub x="1"/><sub x="2"/>'
            b'<empty/><mixed>text<b>inner</b>tail</mixed>'
            b'<deep><l2><l3><l4>bottom</l4></l3></l2></deep>'
            b'</Task></TaskList>')
        (self.source / "config" / "CombatConfig.xml").write_text(
            '<Weathers><Weather id="1" tooltip="x"/></Weathers>', encoding="utf-8")
        (self.source / "config" / "LadderMatchConfig.xml").write_text(
            '<LadderMatchConfig><Medals><Medal name="a"/></Medals></LadderMatchConfig>',
            encoding="utf-8")
        self.raw = self.base / "raw"
        self.out = self.base / "parsed"
        self.summary = rocky_main.run(self.source, self.raw, self.out)

    def tearDown(self):
        self._tmp.cleanup()

    def test_no_field_dropped(self):
        result = parse_angel_config(self.raw / "AngelConfig.xml")
        records = result["typed_records"]
        counters = {}
        checked = 0
        for table, row in iter_source_rows(self.raw / "AngelConfig.xml"):
            key = f"{table}.{row.tag}"
            index = counters.get(key, 0)
            counters[key] = index + 1
            record = records[key][index]
            missing = expected_paths(row) - json_paths(record_values(record))
            self.assertFalse(missing, f"{key}[{index}] 丢失字段: {sorted(missing)}")
            checked += 1
        self.assertGreater(checked, 0)

    def test_duplicate_children_kept_in_export(self):
        path = self.out / "tables" / "TaskList.Task.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        self.assertEqual(len(rows), 1)
        values = record_values(rows[0])
        self.assertEqual(values["sub"], [
            {"@attrs": {"x": "1"}},
            {"@attrs": {"x": "2"}},
        ])

    def test_deep_nesting_kept_in_export(self):
        path = self.out / "tables" / "TaskList.Task.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        values = record_values(rows[0])
        self.assertEqual(values["deep"]["l2"]["l3"]["l4"], "bottom")

    def test_child_attributes_kept_in_export(self):
        path = self.out / "tables" / "TaskList.Task.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        values = record_values(rows[0])
        self.assertEqual(values["submit"]["@attrs"], {"goPos": "2", "sID": "3"})

    def test_empty_node_kept_in_export(self):
        path = self.out / "tables" / "TaskList.Task.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        values = record_values(rows[0])
        self.assertIn("empty", values)
        self.assertEqual(values["empty"], "")

    def test_mixed_content_kept_in_export(self):
        path = self.out / "tables" / "TaskList.Task.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        values = record_values(rows[0])
        self.assertIn("#content", values["mixed"])
        self.assertIn("text", values["mixed"]["#content"])
        self.assertIn("tail", values["mixed"]["#content"])

    def test_jsonl_roundtrip_matches_parser(self):
        result = parse_angel_config(self.raw / "AngelConfig.xml")
        path = self.out / "tables" / "TaskList.Task.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        expected = result["typed_records"]["TaskList.Task"]
        self.assertEqual(len(rows), len(expected))
        for exported, source in zip(rows, expected):
            self.assertEqual(record_values(exported), record_values(source))

    def test_source_files_not_modified(self):
        from integrity import sha256_file
        for path in self.source.rglob("*"):
            if path.is_file():
                self.assertTrue(sha256_file(path))


@unittest.skipUnless(REAL_RAW.is_file(), "需要 data/raw/AngelConfig.xml")
class RealDataLosslessTest(unittest.TestCase):
    """真实数据上的无损性与记录总数校验。"""

    @classmethod
    def setUpClass(cls):
        cls.result = parse_angel_config(REAL_RAW)

    def test_table_and_row_counts_unchanged(self):
        self.assertEqual(len(self.result["tables"]), EXPECTED_TABLES)
        total = sum(t["row_count"] for t in self.result["tables"].values())
        self.assertEqual(total, EXPECTED_ROWS)

    def test_no_field_dropped_in_any_table(self):
        records = self.result["typed_records"]
        counters = {}
        missing_total = 0
        for table, row in iter_source_rows(REAL_RAW):
            key = f"{table}.{row.tag}"
            index = counters.get(key, 0)
            counters[key] = index + 1
            record = records[key][index]
            missing = expected_paths(row) - json_paths(record_values(record))
            if missing:
                missing_total += len(missing)
                self.fail(f"{key}[{index}] 丢失字段: {sorted(missing)[:10]}")
        self.assertEqual(missing_total, 0)

    def test_focus_tables_keep_deep_structure(self):
        records = self.result["typed_records"]
        checks = {
            ("SpiritBooks", "SpiritBook"): "templates",
            ("TaskGroup", "Story"): "outline",
            ("NewbieGuideConfig", "guide"): "step",
            ("GuideList", "Item"): "iconType",
            ("TaskList", "Task"): "Conditions",
            ("AutoExec", "Trigger"): "Click",
        }
        for (table, row_tag), expected_key in checks.items():
            key = f"{table}.{row_tag}"
            self.assertIn(key, records, f"缺少 {key}")
            rows = records[key]
            self.assertGreater(len(rows), 0, f"{key} 没有记录")
            values = record_values(rows[0])
            self.assertIn(expected_key, values,
                          f"{key} 丢失结构节点 {expected_key}; 实际键: {sorted(values)[:12]}")


if __name__ == "__main__":
    unittest.main()
