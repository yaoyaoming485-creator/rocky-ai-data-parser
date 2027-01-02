"""明曦只读探测器的命令行入口。

用法:
    python -m tools.mingxi_probe
    python -m tools.mingxi_probe --watch 20 --out data/probe/mingxi_probe_report.json
    python -m tools.mingxi_probe --no-uia --no-selftest
"""
from __future__ import annotations

import argparse
import json
import sys

from tools.mingxi_probe.report import build_report, save_report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="明曦只读数据通道探测器")
    ap.add_argument("--out", default="data/probe/mingxi_probe_report.json",
                    help="JSON 报告输出路径")
    ap.add_argument("--watch", type=float, default=0.0,
                    help="文件变化监测时长(秒), 0 表示只拍快照")
    ap.add_argument("--no-uia", action="store_true", help="跳过 UI Automation 探测")
    ap.add_argument("--no-selftest", action="store_true", help="跳过 UIA 管道自检")
    ap.add_argument("--quiet", action="store_true", help="不打印结论")
    args = ap.parse_args(argv)
    report = build_report(watch_seconds=args.watch, run_uia=not args.no_uia,
                          run_selftest=not args.no_selftest)
    path = save_report(report, args.out)
    if not args.quiet:
        concl = report.get("conclusions", {})
        print("=" * 64)
        print("明曦只读数据通道探测报告(" + report["report_version"] + ")")
        print("=" * 64)
        for key in ("q1_uia", "q2_battle_files", "q3_local_channel", "q4_fields",
                    "q5_integration"):
            item = concl.get(key, {})
            print()
            print("Q:", item.get("question", key))
            if "answer" in item:
                print("   答案:", item.get("answer"))
            if item.get("detail"):
                print("   说明:", item.get("detail"))
            for field in item.get("unknown_fields", []):
                print("    仍然 UNKNOWN:", field)
            for field in item.get("confirmed_fields", []):
                print("    已确认:", field)
            for step in item.get("steps", []):
                print("   ", step)
        print()
        print("JSON 报告:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
