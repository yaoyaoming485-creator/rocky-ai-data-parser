"""把各项探测结果汇总成一份 JSON 报告。

报告里的每条结论都由实测数据推出, 不用推测填空。
"""
from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Optional

from tools.mingxi_probe import config_probe, file_monitor, paths, uia_probe

REPORT_VERSION = "V3.2"


def inventory(paths_to_watch) -> Dict[str, Any]:
    """当前文件清单(按类别统计)。"""
    snap = file_monitor.snapshot(paths_to_watch)
    by_category: Dict[str, int] = {}
    battle_like: List[Dict[str, Any]] = []
    for entry in snap.values():
        by_category[entry.category] = by_category.get(entry.category, 0) + 1
        if entry.battle_related:
            battle_like.append(entry.to_dict())
    return {"total_files": len(snap),
            "by_category": by_category,
            "battle_related_files": battle_like,
            "files": [e.to_dict() for e in snap.values()]}


def _uia_conclusion(uia: Dict[str, Any]) -> Dict[str, Any]:
    """由 UIA 结果推出结论。"""
    if not uia.get("available"):
        return {"exposes_realtime_battle_ui": False,
                "reason": uia.get("reason", "UIA 探测未执行"),
                "fields_confirmed": [], "fields_unknown": [
                    "我方精灵名称", "我方等级", "我方当前HP", "我方最大HP", "我方PP",
                    "我方技能与PP", "我方异常状态", "我方强化等级",
                    "敌方精灵名称", "敌方等级", "敌方HP", "敌方技能", "敌方状态",
                    "当前天气与场地", "战斗回合", "伤害数值", "命中/Miss", "暴击"]}
    signals = uia.get("signals", {})
    found = {k: len(v) for k, v in signals.items() if v}
    return {"exposes_realtime_battle_ui": bool(found),
            "reason": "UIA 读取到含战局关键词的控件" if found else
                      "UIA 可用, 但控件树里没有战局相关控件",
            "matched_signal_groups": found}


def build_report(watch_seconds: float = 0.0, run_uia: bool = True,
                 run_selftest: bool = True) -> Dict[str, Any]:
    """执行探测并生成报告。"""
    watch_paths = paths.watch_targets()
    report: Dict[str, Any] = {
        "report_version": REPORT_VERSION,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "safety": {"read_only": True, "process_memory_read": False,
                   "injection": False, "hooking": False,
                   "screenshot_or_ocr_used": False,
                   "mingxi_files_modified": False},
        "paths": paths.describe(),
        "watch_targets": watch_paths,
    }
    report["config"] = config_probe.probe_config()
    report["file_inventory"] = inventory(watch_paths)
    if watch_seconds > 0:
        report["file_watch"] = file_monitor.watch(watch_paths, duration=watch_seconds)
    else:
        report["file_watch"] = {"skipped": True,
                                 "reason": "未指定监测时长(--watch)"}
    if run_uia:
        report["uia"] = uia_probe.probe()
    else:
        report["uia"] = {"available": False, "reason": "按参数跳过 UIA 探测"}
    if run_selftest:
        report["uia_selftest"] = uia_probe.self_test()
    else:
        report["uia_selftest"] = {"skipped": True}
    report["conclusions"] = conclusions(report)
    return report


def conclusions(report: Dict[str, Any]) -> Dict[str, Any]:
    """回答任务书要求的五个问题(由数据推出)。"""
    uia = report.get("uia", {})
    uia_view = _uia_conclusion(uia)
    selftest = report.get("uia_selftest", {})
    inventory_data = report.get("file_inventory", {})
    watch = report.get("file_watch", {})
    battle_files = inventory_data.get("battle_related_files", [])
    watch_battle = (watch.get("summary", {}) or {}).get("battle_related_changes", [])
    config = report.get("config", {})
    targets = config.get("targets", {})

    uia_usable = bool(selftest.get("ok"))
    mingxi_window = bool(uia.get("available"))

    q1 = {
        "question": "明曦是否暴露可读取的实时战斗 UI 数据?",
        "answer": mingxi_window,
        "detail": ("本机找到明曦窗口并读到战局相关控件" if mingxi_window else
                   (uia.get("reason") or "UIA 探测未找到明曦窗口")),
        "uia_pipeline_verified": uia_usable,
        "uia_pipeline_note": ("已用自建窗口实测 UIA 读取管道可用" if uia_usable else
                              "UIA 读取管道自检未通过"),
    }
    q2 = {
        "question": "是否存在战斗记录或回放文件?",
        "answer": bool(battle_files) or bool(watch_battle),
        "detail": ("文件名疑似战斗记录/回放: {}".format(
                    ", ".join(os.path.basename(f["path"]) for f in battle_files)[:200])
                   if battle_files else
                   "已扫描的两个目录里没有文件名疑似战斗记录/回放的文件"),
        "inventory_total_files": inventory_data.get("total_files"),
        "watch_battle_related_changes": len(watch_battle),
    }
    q3 = {
        "question": "是否存在可正常读取的本地数据出口?",
        "answer": False,
        "detail": "",
    }
    if mingxi_window:
        q3["answer"] = True
        q3["detail"] = "UI Automation 控件树可读, 且含战局字段"
    elif battle_files or watch_battle:
        q3["answer"] = True
        q3["detail"] = "存在疑似战斗记录/回放文件(需进一步确认内容)"
    elif uia_usable:
        q3["answer"] = False
        q3["detail"] = ("UIA 读取管道已实测可用, 但本机没有明曦窗口, "
                        "两个监测目录里也没有战局数据文件")
    else:
        q3["detail"] = ("未发现可直接读取的实时战局数据出口: UIA 无明曦窗口, "
                        "两个监测目录里也没有战局数据文件(仅配置与 PNG 素材)")
    q4 = {
        "question": "哪些字段已经确认, 哪些仍然 UNKNOWN?",
        "confirmed_fields": [],
        "unknown_fields": [
            "我方: 精灵名称 / 等级 / 当前HP / 最大HP / 当前PP / 技能与PP / 异常状态 / 强化等级",
            "敌方: 精灵名称 / 等级 / 当前HP / 最大HP / 已观察技能 / 异常状态 / 强化等级",
            "环境: 当前天气 / 场地效果",
            "战斗: 回合数 / 伤害数值 / 命中或Miss / 暴击 / 宠物更换",
            "配置侧已确认(但不是数据接口): " + ", ".join(
                "{}={}".format(k, targets.get(k, {}).get("value"))
                for k in sorted(targets))],
    }
    if mingxi_window:
        q4["confirmed_fields"] = sorted(uia.get("signals", {}).keys())
    q5 = {
        "question": "下一步如何接入 ROCKY AI BattleState?",
        "steps": [
            "1. 在装有明曦客户端的机器上运行 tools/run_mingxi_probe.ps1, 得到 mingxi_probe_report.json;"
            "2. 若 UIA 探测到控件, 为每个控件建立 name/AutomationId -> BattleState 字段的映射表;"
            "3. 复用 knowledge/pet_database 与 skill_database 做名称候选匹配(候选要人工确认, 不自动认定);"
            "4. 用 observation/field_confidence 的 ObservedField 承载 status/confidence/confirmed_by_user;"
            "5. 观测只提供运行时字段(HP/PP/状态/强化/回合), 静态字段继续取自明曦静态数据与公开资料;"
            "6. 若 UIA 不可用, 退回到 V3.1 的截图识别 + 人工确认路径(本阶段不把截图当作数据入口)。"],
    }
    return {"q1_uia": q1, "q2_battle_files": q2, "q3_local_channel": q3,
            "q4_fields": q4, "q5_integration": q5}


def save_report(report: Dict[str, Any], path: str) -> str:
    """写 JSON 报告。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    return path


__all__ = ["REPORT_VERSION", "build_report", "conclusions", "save_report", "inventory"]
