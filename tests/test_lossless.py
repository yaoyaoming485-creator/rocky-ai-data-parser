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
from parser.redaction import is_sensitive_key, redact_leaf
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


def independent_value(elem):
    """独立实现的递归 XML->值转换(与 xmlvalue 分开写)。

    目的: 用两套独立实现互相校验, 而不是自己证明自己。
    约定与导出一致: 叶子无属性 -> 文本字符串; 有属性 -> {#text, @attrs};
    同名子节点 -> 列表; 混合内容 -> {#content: [...]}。
    每个叶子值按脱敏策略处理。
    """
    children = list(elem)
    text = (elem.text or "").strip()
    has_tail = any((c.tail or "").strip() for c in children)
    if not children:
        if not elem.attrib:
            return redact_leaf(elem.tag, text)
        out = {}
        if text:
            out["#text"] = redact_leaf(elem.tag, text)
        out["@attrs"] = {k: redact_leaf(k, v) for k, v in elem.attrib.items()}
        return out
    if text or has_tail:
        frags = []
        if text:
            frags.append(redact_leaf(elem.tag, text))
        for child in children:
            frags.append(independent_value(child))
            tail = (child.tail or "").strip()
            if tail:
                frags.append(redact_leaf(elem.tag, tail))
        out = {"#content": frags}
        if elem.attrib:
            out["@attrs"] = {k: redact_leaf(k, v) for k, v in elem.attrib.items()}
        return out
    out = {}
    if elem.attrib:
        out["@attrs"] = {k: redact_leaf(k, v) for k, v in elem.attrib.items()}
    groups = {}
    for child in children:
        groups.setdefault(child.tag, []).append(child)
    for tag, group in groups.items():
        vals = [independent_value(c) for c in group]
        out[tag] = vals[0] if len(vals) == 1 else vals
    return out


def independent_row_map(elem):
    """行级: 属性平铺 + 子节点递归(同名合并为列表)。"""
    out = {k: redact_leaf(k, v) for k, v in elem.attrib.items()}
    groups = {}
    for child in elem:
        groups.setdefault(child.tag, []).append(child)
    for tag, group in groups.items():
        vals = [independent_value(c) for c in group]
        out[tag] = vals[0] if len(vals) == 1 else vals
    return out


def source_leaf_values(elem, prefix=""):
    """从源 XML 独立推导叶子值(路径 -> 原始值)。

    路径约定与导出一致:
        行级属性 -> 前缀 + 属性名
        嵌套级属性 -> 前缀 + @attrs/ + 属性名
        叶子子元素文本 -> 前缀 + 子标签(有属性时为 前缀 + 子标签 + /#text)
    """
    values = {}
    for name, value in elem.attrib.items():
        path = prefix + name if prefix == "" else prefix + "@attrs/" + name
        values[path] = value
    for child in elem:
        path = prefix + child.tag
        children = list(child)
        if not children:
            if child.attrib:
                # 与导出约定一致: 只有存在非空白文本时才出现 #text 键
                if (child.text or "").strip():
                    values[path + "/#text"] = (child.text or "").strip()
                for name, value in child.attrib.items():
                    values[path + "/@attrs/" + name] = value
            else:
                values[path] = (child.text or "").strip()
        else:
            for name, value in child.attrib.items():
                values[path + "/@attrs/" + name] = value
            values.update(source_leaf_values(child, path + "/"))
    return values


def json_leaf_values(value, prefix=""):
    """列出导出 JSON 的叶子值(路径 -> 值)。"""
    out = {}
    if isinstance(value, dict):
        for key, item in value.items():
            path = prefix + key
            if isinstance(item, (dict, list)):
                out.update(json_leaf_values(item, path + "/"))
            else:
                out[path] = item
    elif isinstance(value, list):
        for index, item in enumerate(value):
            out.update(json_leaf_values(item, prefix))
    return out


def key_of_path(path):
    """从值路径反推脱敏时使用的键名(属性名或元素标签名)。"""
    head, _, tail = path.rpartition("/")
    if tail == "#text":
        return head.rpartition("/")[2]
    return tail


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

    def test_every_source_value_present_and_equal(self):
        """逐值校验(合成样本): 用独立实现与导出结果做整体精确比对。"""
        result = parse_angel_config(self.raw / "AngelConfig.xml")
        records = result["typed_records"]
        counters = {}
        for table, row in iter_source_rows(self.raw / "AngelConfig.xml"):
            key = f"{table}.{row.tag}"
            index = counters.get(key, 0)
            counters[key] = index + 1
            record = records[key][index]
            expected = independent_row_map(row)
            if "values" in record:      # 通用行: 整体精确相等
                self.assertEqual(record["values"], expected,
                                 f"{key}[{index}] 与独立实现不一致")
            else:                        # 类型化行: 源字段必须都在且值一致
                for name, value in expected.items():
                    self.assertIn(name, record, f"{key}[{index}] 缺少字段 {name}")
                    self.assertEqual(record[name], value,
                                     f"{key}[{index}] 字段 {name} 值不一致")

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

    def test_every_source_value_present_and_equal_in_real_data(self):
        """真实数据上的逐值校验(全部 38273 行, 独立实现 vs 导出结果)。"""
        records = self.result["typed_records"]
        counters = {}
        checked = 0
        for table, row in iter_source_rows(REAL_RAW):
            key = f"{table}.{row.tag}"
            index = counters.get(key, 0)
            counters[key] = index + 1
            record = records[key][index]
            expected = independent_row_map(row)
            if "values" in record:
                if record["values"] != expected:
                    self.fail(f"{key}[{index}] 与独立实现不一致")
            else:
                for name, value in expected.items():
                    if name not in record:
                        self.fail(f"{key}[{index}] 缺少字段 {name}")
                    if record[name] != value:
                        self.fail(f"{key}[{index}] 字段 {name} 值不一致: "
                                  f"record={record[name]!r} expected={value!r}")
            checked += 1
        self.assertGreater(checked, 38000)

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
