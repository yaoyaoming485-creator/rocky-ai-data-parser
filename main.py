"""ROCKY Data Parser 主入口。

流水线:
    1. 只读复制明曦原始数据文件 -> data/raw (复制后校验 SHA256);
    2. 在副本上解析 XML / JSON;
    3. 产出数据字典、XML 表结构报告、战斗规则、配置清单、标准化 JSONL、完整性报告。

安全边界:
    * 不写入明曦原始目录;
    * 不读取游戏进程内存, 不注入/Hook, 不解析私有二进制协议;
    * 不修改客户端运行配置(只读取并脱敏输出)。

用法:
    python main.py                     # 默认源目录 + 默认输出目录
    python main.py --source <明曦目录> --out <输出目录>
    python main.py --no-jsonl          # 跳过逐表 JSONL 导出
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integrity import (  # noqa: E402
    SOURCE_FILES,
    build_integrity_report,
    copy_sources,
    render_integrity_markdown,
    sha256_file,
)
from parser.angel_parser import build_data_dictionary, parse_angel_config  # noqa: E402
from parser.combat_parser import parse_combat_config  # noqa: E402
from parser.config_parser import parse_client_config  # noqa: E402
from parser.ladder_parser import parse_ladder_config  # noqa: E402

DEFAULT_SOURCE = Path(os.environ.get("APPDATA", "")) / "Tencent" / "MingXi" / "MxMicroClient"
DEFAULT_RAW = ROOT / "data" / "raw"
DEFAULT_OUT = ROOT / "data" / "parsed"


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def export_jsonl(out_dir: Path, records: dict) -> int:
    """把标准化后的记录按 表.行元素 导出为 JSONL。"""
    tables_dir = out_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    for key, rows in records.items():
        if not rows:
            continue
        safe = key.replace("/", "_").replace("\\", "_")
        path = tables_dir / f"{safe}.jsonl"
        with open(path, "w", encoding="utf-8") as handle:
            for row in rows:
                payload = row.to_dict() if hasattr(row, "to_dict") else row
                handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
                written += 1
    return written


def render_structure_markdown(angel: dict) -> str:
    """生成 XML 表结构报告(Markdown)。"""
    lines = []
    lines.append("# AngelConfig.xml 表结构报告")
    lines.append("")
    lines.append(f"- 源文件: {angel['source_file']}")
    lines.append(f"- 顶层元素数: {angel['root']['top_level_element_count']}")
    lines.append(f"- 顶层元素(根节点)列表: {', '.join(angel['root']['top_level_elements'])}")
    lines.append("")
    lines.append("说明: 源文件由多个带 name 属性的顶层元素拼接而成, 没有单一根节点; "
                 "下表中的 name 即顶层元素的 name 属性值。")
    lines.append("")
    lines.append("| 表 name | 根标签 | 记录总数 | 行元素(记录数) |")
    lines.append("|---|---|---:|---|")
    for name, table in angel["tables"].items():
        rows = ", ".join(f"{r['element']}({r['count']})" for r in table["row_schemas"])
        lines.append(f"| {name} | {table['root_tag']} | {table['row_count']} | {rows} |")
    lines.append("")
    lines.append("## 各表字段结构")
    for name, table in angel["tables"].items():
        lines.append("")
        lines.append(f"### {name}")
        for row in table["row_schemas"]:
            attrs = ", ".join(row["attributes"]) or "-"
            children = ", ".join(row["children"]) or "-"
            lines.append(f"- 行元素 「{row['element']}」 - 记录数 {row['count']}")
            lines.append(f"  - 属性: {attrs}")
            lines.append(f"  - 子元素: {children}")
            if row["child_attributes"]:
                for child, cattrs in row["child_attributes"].items():
                    lines.append(f"    - 「{child}」 的属性: {', '.join(cattrs) or '-'}")
        if table["samples"]:
            lines.append("- 脱敏样本(最多 5 条):")
            for sample in table["samples"]:
                lines.append(f"  - 「{sample['element']}」: "
                             f"{json.dumps(sample['values'], ensure_ascii=False)[:300]}")
    return "\n".join(lines) + "\n"


def run(source: Path, raw: Path, out: Path, do_copy: bool = True,
        do_jsonl: bool = True) -> dict:
    """执行完整流水线, 返回摘要。"""
    source = Path(source)
    raw = Path(raw)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    if do_copy:
        records = copy_sources(source, raw)
    else:
        records = []
        for relative, target in SOURCE_FILES.items():
            path = raw / target
            records.append({
                "relative_path": relative,
                "target_name": target,
                "present": path.is_file(),
                "status": "skipped_copy",
                "copy_path": str(path),
                "copy_sha256": sha256_file(path) if path.is_file() else None,
            })

    angel = parse_angel_config(raw / "AngelConfig.xml")
    combat = parse_combat_config(raw / "CombatConfig.xml")
    client = parse_client_config(raw / "MxMicroClient.config")
    ladder = parse_ladder_config(raw / "LadderMatchConfig.xml")
    dictionary = build_data_dictionary(angel)

    write_json(out / "data_dictionary.json", dictionary)
    structure = {k: v for k, v in angel.items() if k != "typed_records"}
    structure["typed_record_counts"] = {
        k: len(v) for k, v in angel["typed_records"].items()
    }
    structure["typed_records_note"] = "全量记录见 tables/*.jsonl, 本文件只保留结构与样本"
    write_json(out / "angel_config_structure.json", structure)
    write_json(out / "combat_rules.json", combat)
    write_json(out / "client_config.json", client)
    write_json(out / "ladder_match_config.json", ladder)
    (out / "xml_table_structure.md").write_text(render_structure_markdown(angel), encoding="utf-8")

    rows_written = export_jsonl(out, angel["typed_records"]) if do_jsonl else 0

    reader = angel.get("source_read_meta", {})
    extra = {
        "tables": len(angel["tables"]),
        "table_rows_total": sum(t["row_count"] for t in angel["tables"].values()),
        "combat_rules": combat["rule_count"],
        "client_config_keys": client["key_count"],
        "jsonl_rows": rows_written,
        "xml_reader_mode": reader.get("mode"),
        "xml_segment_count": reader.get("segment_count"),
        "xml_max_segment_bytes": reader.get("max_segment_bytes"),
        "xml_binary_separator_count": reader.get("binary_separator_count"),
    }
    report = build_integrity_report(records, raw, extra)
    write_json(out / "integrity_report.json", report)
    (out / "integrity_report.md").write_text(render_integrity_markdown(report), encoding="utf-8")

    summary = {
        "source": str(source),
        "raw_dir": str(raw),
        "out_dir": str(out),
        "data_version": report.get("data_version"),
        "files_ok": report["files_ok"],
        "files_total": report["file_count"],
        "all_hashes_match": report["all_hashes_match"],
        "tables": extra["tables"],
        "table_rows_total": extra["table_rows_total"],
        "combat_rules": extra["combat_rules"],
        "client_config_keys": extra["client_config_keys"],
        "jsonl_rows": rows_written,
    }
    write_json(out / "parse_summary.json", summary)
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ROCKY AI 明曦微端数据解析器")
    ap.add_argument("--source", default=str(DEFAULT_SOURCE), help="明曦 MxMicroClient 数据目录")
    ap.add_argument("--raw", default=str(DEFAULT_RAW), help="ROCKY 原始副本目录")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="解析结果输出目录")
    ap.add_argument("--no-copy", action="store_true", help="跳过复制, 直接解析已有副本")
    ap.add_argument("--no-jsonl", action="store_true", help="跳过逐表 JSONL 导出")
    args = ap.parse_args(argv)

    if not Path(args.source).is_dir():
        print(f"[ROCKY] 源目录不存在: {args.source}", file=sys.stderr)
        return 2

    summary = run(Path(args.source), Path(args.raw), Path(args.out),
                  do_copy=not args.no_copy, do_jsonl=not args.no_jsonl)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
