"""重复 ID 诊断工具。

用法:
    python duplicate_report.py                # 打印摘要
    python duplicate_report.py --save         # 写入 data/parsed/duplicate_id_report.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from battle.catalog import MingXiCatalog

ROOT = Path(__file__).resolve().parent


def load_catalog() -> tuple:
    snapshots = ROOT / "data" / "snapshots"
    candidates = [p for p in sorted(snapshots.iterdir()) if p.is_dir()] if snapshots.is_dir() else []
    raw = ROOT / "data" / "raw"
    if raw.is_dir():
        candidates.append(raw)
    for candidate in candidates:
        if (candidate / "AngelConfig.xml").is_file():
            try:
                return MingXiCatalog.from_snapshot(candidate), str(candidate)
            except Exception:  # noqa: BLE001
                continue
    return None, None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="明曦数据重复 ID 诊断")
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    catalog, source = load_catalog()
    if catalog is None:
        print("找不到本地 AngelConfig.xml, 无法诊断")
        return 2

    report = catalog.duplicate_report()
    report["source"] = source
    report["catalog_stats"] = catalog.stats()
    report["note"] = ("所有原始记录都保留在 id -> records[] 索引里; "
                       "get_spirit() 对重复 ID 抛 AmbiguousRecordError, "
                       "不做静默选择")

    spirits = report["spirits"]
    print("=== 精灵重复 ID 诊断 ===")
    print("源数据:        ", source)
    print("原始记录总数:   ", spirits["total_records"])
    print("不同 ID 数量:  ", spirits["distinct_ids"])
    print("重复 ID 数量:  ", spirits["duplicate_id_count"])
    print("多出的记录数:   ", spirits["extra_record_count"])
    print("完全相同的对:  ", spirits["identical_pair_count"])
    print("内容不同的对:  ", spirits["differing_pair_count"])
    print()
    for dup in spirits["duplicates"]:
        print("  id=%-8s 出现 %d 次  完全相同=%s  差异字段=%s  名称=%s" % (
            dup["id"], dup["count"], dup["identical"],
            dup["differing_fields"] or "-", dup["names"]))
    print()
    for entity in ("skills", "equipment", "items"):
        info = report[entity]
        print("=== %s ===" % entity)
        print("  重复 ID 数量=%d  完全相同=%d  内容不同=%d  多出记录=%d" % (
            info["duplicate_id_count"], info["identical_pair_count"],
            info["differing_pair_count"], info["extra_record_count"]))
        for dup in info["duplicates"]:
            extra = ""
            if not dup["identical"]:
                extra = "  冲突字段=" + (",".join(dup["differing_fields"]) or "-")
            print("    id=%-8s 出现 %d 次  完全相同=%s%s" % (
                dup["id"], dup["count"], dup["identical"], extra))
    print()
    print("所有原始记录仍可通过 catalog.get_spirits_by_id(id) / get_skills_by_id(id) 取得")
    print("单值接口 get_spirit() / get_skill() 对重复 ID 均抛 AmbiguousRecordError, 不做静默选择")

    if args.save:
        out = ROOT / "data" / "parsed" / "duplicate_id_report.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已写入:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
