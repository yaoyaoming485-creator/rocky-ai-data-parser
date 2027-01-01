"""字段丢失量化: 复刻 V2.0 的取值行为, 统计每张表实际丢失的信息量。

用途: 为 V2.1 修复报告提供可复算的证据。
    * v20_values: 复刻 V2.0 的 _generic_rows(setdefault + 仅取直接子元素文本)
    * lost_units : V2.0 相对源 XML 丢失的信息单元数量
    * V2.1 由 tests/test_lossless.py 保证丢失为 0

用法: python field_loss_report.py <AngelConfig.xml>
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from parser.angel_parser import parse_angel_config
from parser.xmlio import iter_top_level

FOCUS = ["SpiritBooks", "TaskGroup", "NewbieGuideConfig", "GuideList", "TaskList", "AutoExec"]


def v20_values(elem):
    """复刻 V2.0 的 _generic_rows 行为。"""
    values = dict(elem.attrib)
    for child in elem:
        values.setdefault(child.tag, (child.text or "").strip())
    return values


def lost_units(elem):
    """V2.0 相对源 XML 丢失的信息单元数。"""
    lost = 0
    counts = {}
    for child in elem:
        counts[child.tag] = counts.get(child.tag, 0) + 1
        lost += len(child.attrib)          # 子元素属性丢失
        lost += len(list(child))           # 子元素的后代节点丢失
        if (child.tail or "").strip():
            lost += 1                      # 混合内容的 tail 文本丢失
    for tag, n in counts.items():
        if n > 1:
            lost += n - 1                  # 同名子节点: 只保留第一个
    return lost


def is_wrapper_row(row):
    if row.attrib:
        return False
    children = list(row)
    return len(children) >= 2 and len({c.tag for c in children}) == 1


def main():
    path = Path(sys.argv[1])
    tables = {}
    for block, meta in iter_top_level(path):
        table_name = block.get("name") or block.tag
        entry = tables.setdefault(table_name, {
            "rows": 0, "rows_with_loss": 0, "lost_units": 0,
            "duplicate_child_rows": 0, "nested_child_rows": 0,
            "child_attribute_rows": 0, "mixed_content_rows": 0,
        })
        rows = []
        for row in list(block):
            if is_wrapper_row(row):
                rows.extend(list(row))
            else:
                rows.append(row)
        for row in rows:
            entry["rows"] += 1
            lost = lost_units(row)
            entry["lost_units"] += lost
            if lost:
                entry["rows_with_loss"] += 1
            tags = {}
            for child in row:
                tags[child.tag] = tags.get(child.tag, 0) + 1
                if child.attrib:
                    entry["child_attribute_rows"] += 1
                if list(child):
                    entry["nested_child_rows"] += 1
                if (child.tail or "").strip():
                    entry["mixed_content_rows"] += 1
            if any(n > 1 for n in tags.values()):
                entry["duplicate_child_rows"] += 1

    total_rows = sum(e["rows"] for e in tables.values())
    total_lost = sum(e["lost_units"] for e in tables.values())
    print("=== V2.0 字段丢失量化 ===")
    print("tables =", len(tables), " rows =", total_rows,
          " lost_units_total =", total_lost)
    print()
    header = ("table", "rows", "rows_lost", "lost_units",
              "dup_rows", "nested_rows", "attr_rows", "mixed_rows")
    print("%-24s %7s %9s %10s %9s %11s %9s %10s" % header)
    for name, e in tables.items():
        if e["lost_units"] == 0:
            continue
        print("%-24s %7d %9d %10d %9d %11d %9d %10d" % (
            name, e["rows"], e["rows_with_loss"], e["lost_units"],
            e["duplicate_child_rows"], e["nested_child_rows"],
            e["child_attribute_rows"], e["mixed_content_rows"]))
    print()
    print("=== 重点表(审查点名) ===")
    for name in FOCUS:
        e = tables.get(name)
        if not e:
            print("%-24s NOT FOUND" % name)
            continue
        print("%-24s rows=%-6d rows_lost=%-6d lost_units=%d" % (
            name, e["rows"], e["rows_with_loss"], e["lost_units"]))
    json.dump(tables, open(str(path.parent / "field_loss_v20.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
