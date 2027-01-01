"""ROCKY AI 独立演示环境。

不需要启动明曦客户端、不需要登录账号、不需要网络、不需要任何付费 API:
静态部分取自本地已解析的明曦数据(不可用时回退到内置的小型合成目录),
**战斗部分全部是合成数据**, 会在输出里明确标注。

用法:
    python battle_demo.py              # 打印演示
    python battle_demo.py --json       # 追加打印简报 JSON
    python battle_demo.py --save       # 同时写入 data/parsed/battle_demo_brief.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from battle.analyst import tactical_brief
from battle.catalog import MingXiCatalog
from battle.recommender import recommend_groups
from battle.recognizer import BattleRecognizer

ROOT = Path(__file__).resolve().parent

SYNTHETIC_TAG = "SYNTHETIC_DEMO"

# 合成战斗数据(演示专用; 数值不代表真实游戏状态)
SYNTHETIC_OBSERVATION: Dict[str, Any] = {
    "battle_id": "DEMO-BATTLE-0001",
    "phase": "combat",
    "round": 5,
    "weather_id": "1",
    "source": SYNTHETIC_TAG,
    "self": {
        "spirits": [{
            "id": "3262",
            "level": 30,
            "hp": 100, "max_hp": 120,
            "pp": 12, "max_pp": 30,
            "status": "睡眠",
            "buffs": ["力量强化"],
            "skills": [
                {"id": "1198", "current_pp": 2},      # PP 充足 -> 可确认可用
                {"id": "3151", "current_pp": 0},      # PP 为 0 -> 排除
                {"id": "10001", "current_pp": 3},     # PP 充足 -> 可确认可用
                {"id": "10005"},                     # PP 未知 -> 可用性未知
                {"id": "3152", "current_pp": 5, "usable": False},  # 明确不可用 -> 排除
            ],
            "equipment": [{"id": "1"}],
        }],
    },
    "enemy": {
        "spirits": [{
            "id": "1",
            "level": 28,
            "hp": 60, "max_hp": 95,
            "pp": 18, "max_pp": 25,
            "status": "中毒",
            "skills": [
                {"id": "3152", "current_pp": 4},
                {"id": "1198", "current_pp": 1},
            ],
            "equipment": [{"id": "2"}],
        }],
    },
    "turn_order": ["3262", "1"],
}

# 本地静态数据不可用时的回退目录(同样标注为合成)
FALLBACK_RECORDS: Dict[str, List[Dict[str, Any]]] = {
    "spirit_conf.SpiritDes": [
        {"id": "3262", "name": "演示精灵A", "mg": "65", "mk": "65", "mspeed": "2",
         "fy": "49", "wg": "49", "sd": "45", "sm": "45"},
        {"id": "1", "name": "演示精灵B", "mg": "70", "mk": "70", "mspeed": "3",
         "fy": "55", "wg": "55", "sd": "50", "sm": "50"},
    ],
    "spirit_conf.PropertyDes": [{"id": "2", "name": "火"}, {"id": "3", "name": "水"}],
    "spiritSkill_conf.SpiritSkillDes": [
        {"id": "1198", "name": "演示重炮", "description": "威力技能(演示)",
         "property": "13", "power": "255", "ppMax": "10", "speed": "8",
         "attackType": "1", "damageType": "1"},
        {"id": "3151", "name": "演示物理毁灭", "description": "物理技能(演示)",
         "property": "18", "power": "255", "ppMax": "20", "speed": "10",
         "attackType": "2", "damageType": "1"},
        {"id": "3152", "name": "演示魔法毁灭", "description": "魔法技能(演示)",
         "property": "18", "power": "255", "ppMax": "20", "speed": "10",
         "attackType": "2", "damageType": "2"},
        {"id": "10001", "name": "演示睡眠", "description": "控制技能(演示)",
         "property": "1", "power": "40", "ppMax": "20", "speed": "12",
         "attackType": "1", "damageType": "2"},
        {"id": "10005", "name": "演示中毒", "description": "异常状态技能(演示)",
         "property": "3", "power": "10", "ppMax": "10", "speed": "5",
         "attackType": "1", "damageType": "1"},
    ],
    "spiritSkill_conf.PropertyDes": [
        {"id": "1", "name": "睡眠"}, {"id": "3", "name": "中毒"},
        {"id": "13", "name": "束缚"}, {"id": "18", "name": "光"},
    ],
    "spiritEquipment_conf.EquipmentDes": [
        {"id": "1", "name": "演示大葱", "level": "1", "type": "0"},
        {"id": "2", "name": "演示木杖", "level": "1", "type": "0"},
    ],
    "spiritEquipment_conf.PropertyDes": [{"id": "1", "name": "物攻"}],
    "ItemConfig.Item": [],
}

FALLBACK_COMBAT = {"rules": [
    {"id": "1", "tooltip": "暴晒天气：火系与神火系技能威力伤害上升，水系与神水系技能威力伤害下降，电系技能命中下降"},
    {"id": "100", "tooltip": "无：当前无天气环境"},
]}


def load_catalog() -> tuple:
    """优先用本地真实静态数据; 不可用时回退到内置合成目录。"""
    candidates: List[Path] = []
    snapshots = ROOT / "data" / "snapshots"
    if snapshots.is_dir():
        candidates += [p for p in sorted(snapshots.iterdir()) if p.is_dir()]
    raw_dir = ROOT / "data" / "raw"
    if raw_dir.is_dir():
        candidates.append(raw_dir)
    for candidate in candidates:
        if (candidate / "AngelConfig.xml").is_file():
            try:
                catalog = MingXiCatalog.from_snapshot(candidate)
                return catalog, f"本地明曦静态数据({candidate.name})"
            except Exception:  # noqa: BLE001 - 演示脚本不应因数据问题中断
                continue
    return MingXiCatalog(FALLBACK_RECORDS, FALLBACK_COMBAT), "内置合成静态目录(本地数据不可用)"


def _fmt_field(field_obj) -> str:
    """格式化字段: 兼容 Field 对象与简报里的 dict 形态。"""
    if isinstance(field_obj, dict):
        if field_obj.get("provenance"):
            return f"{field_obj.get('value')}  [{field_obj.get('provenance')}]"
        note = field_obj.get("note")
        return f"UNKNOWN ({note})" if note else "UNKNOWN"
    if field_obj.is_known:
        return f"{field_obj.value}  [{field_obj.provenance}]"
    note = f" ({field_obj.note})" if field_obj.note else ""
    return f"UNKNOWN{note}"


def print_demo(catalog, catalog_source: str, brief: Dict[str, Any]) -> None:
    line = "-" * 78
    print(line)
    print("ROCKY AI 战斗分析演示  |  静态来源:", catalog_source)
    print("战斗数据:", SYNTHETIC_TAG, "(全部为合成演示数据, 不是真实游戏对局)")
    print(line)

    summary = brief["state_summary"]
    print("\n【1】当前战场状态")
    print("  对局:", _fmt_field(summary["battle_id"]))
    print("  阶段:", _fmt_field(summary["phase"]), " 回合:", _fmt_field(summary["round_index"]))
    print("  天气规则:", _fmt_field(summary["weather"]["rule_id"]),
          "->", summary["weather"]["description"]["value"])
    print("  已知字段比例: %.3f" % summary["known_ratio"])
    print("  行动顺序:", _fmt_field(summary["turn_order"]))

    print("\n【2】双方精灵")
    for side_name, side in summary["sides"].items():
        label = "我方" if side_name == "self" else "敌方"
        print("  %s (%s) 精灵数=%d 出手序号=%s" % (
            label, side_name, side["spirit_count"], _fmt_field(side["active_index"])))
        for spirit in side["spirits"]:
            print("    id=%s 名称=%s 等级=%s HP=%s/%s PP=%s/%s 状态=%s buff=%s" % (
                spirit["spirit_id"]["value"], spirit["name"]["value"],
                spirit["level"]["value"], spirit["hp"]["value"], spirit["max_hp"]["value"],
                spirit["pp"]["value"], spirit["max_pp"]["value"],
                spirit["status"]["value"], spirit["buffs"]["value"]))
            print("      系别=%s   (本地数据无精灵->系别映射, 保持 UNKNOWN)" % spirit["element"]["value"])
            for skill in spirit["skills"]:
                print("      技能 %s %-14s power=%-6s ppMax=%-4s 当前PP=%-5s 状态效果=%s" % (
                    skill["skill_id"]["value"], skill["name"]["value"],
                    skill["power"]["value"], skill["pp_max"]["value"],
                    skill["current_pp"]["value"], skill["status_effect"]["value"]))

    print("\n【3】已知与未知信息")
    print("  未知字段数:", brief["unknown_count"])
    for item in brief["unknowns"][:8]:
        print("    - %s = %s   原因: %s" % (item["field"], item["value"], item["reason"]))
    if brief["unknown_count"] > 8:
        print("    ... 其余 %d 项见简报 JSON" % (brief["unknown_count"] - 8))

    availability = brief["availability"]
    print("\n【4】技能可用性分组 (计数 %s)" % availability["counts"])
    print("  可确认可用 %d 个 / 可用性未知 %d 个 / 明确不可用 %d 个" % (
        availability["counts"]["confirmed"], availability["counts"]["unknown"],
        availability["counts"]["excluded"]))

    print("\n【5】可确认可用的技能")
    for option in availability["confirmed"]:
        print("  + %s %-14s score=%.2f 置信度=%.2f  PP状态=%s" % (
            option["skill_id"], option["name"], option["score"],
            option["confidence"], option["pp_status"]))
        for reason in option["reasons"]:
            print("      理由: %s" % reason)
        for caveat in option["caveats"][:3]:
            print("      注意: %s" % caveat)

    print("\n【6】被排除的技能及原因")
    if not availability["excluded"]:
        print("  (无)")
    for option in availability["excluded"]:
        print("  - %s %-14s 原因: %s" % (
            option["skill_id"], option["name"],
            "; ".join(option["exclusion_reasons"]) or "(未记录)"))

    print("\n【7】可用性未知的候选(待确认, 不当作可用)")
    if not availability["unknown"]:
        print("  (无)")
    for option in availability["unknown"]:
        note = "; ".join(option["exclusion_reasons"]) or "; ".join(option["reasons"][:1])
        print("  ? %s %-14s 原因: %s" % (
            option["skill_id"], option["name"], note or "(未知)"))

    print("\n【8】推荐结果")
    if brief.get("top_option"):
        top = brief["top_option"]
        print("  推荐技能: %s %s   分数=%.2f  置信度=%.2f" % (
            top["skill_id"], top["name"], top["score"], top["confidence"]))
        alternatives = availability["confirmed"][1:3]
        for alt in alternatives:
            print("  备选方案: %s %s (score=%.2f, 置信度=%.2f)" % (
                alt["skill_id"], alt["name"], alt["score"], alt["confidence"]))
    else:
        print("  ", brief.get("message", "暂无可确认可用的技能"))
        for option in availability["unknown"][:3]:
            print("  待确认候选: %s %s" % (option["skill_id"], option["name"]))

    print("\n【9】战术分析(全局注意事项)")
    for caveat in brief["global_caveats"]:
        print("  * %s" % caveat)

    print("\n【10】UNKNOWN 如何影响决策")
    print("  - 系别 UNKNOWN  -> 天气规则无法落到具体技能, 只能原文引用")
    print("  - 伤害公式不在本地数据 -> 置信度封顶 %.2f, 不换算实际伤害" % 0.60)
    print("  - PP / 可用性 UNKNOWN -> 技能归入'待确认', 不会被当作可用")
    print(line)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ROCKY AI 独立演示环境(合成战斗数据)")
    ap.add_argument("--json", action="store_true", help="额外打印简报 JSON")
    ap.add_argument("--save", action="store_true", help="写入 data/parsed/battle_demo_brief.json")
    args = ap.parse_args(argv)

    catalog, catalog_source = load_catalog()
    recognizer = BattleRecognizer(catalog)
    state = recognizer.build(SYNTHETIC_OBSERVATION)
    grouped = recommend_groups(state, catalog)
    brief = tactical_brief(state, catalog, grouped["options"])
    brief["observation_source"] = SYNTHETIC_TAG
    brief["static_catalog_source"] = catalog_source
    brief["recommendation_counts"] = {
        "confirmed": len(grouped["confirmed"]),
        "unknown": len(grouped["unknown"]),
        "excluded": len(grouped["excluded"]),
        "total": len(grouped["options"]),
    }
    brief["recommendation_message"] = ("暂无可确认可用的技能" if not grouped["top"] else "")

    print_demo(catalog, catalog_source, brief)

    if args.json:
        print(json.dumps(brief, ensure_ascii=False, indent=2))
    if args.save:
        out = ROOT / "data" / "parsed" / "battle_demo_brief.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n已写入:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
