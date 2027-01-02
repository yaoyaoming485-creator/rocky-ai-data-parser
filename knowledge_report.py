"""V3.0 知识库覆盖率与一致性报告。

用法: python knowledge_report.py [--client-snapshot <目录>]

输出来源清单、数据覆盖率、跨源一致性与仍未解决的问题, 供阶段交付使用。
"""
from __future__ import annotations

import argparse
import json
import os
from typing import Any, Dict, List

from knowledge.equipment_database import EquipmentDatabase
from knowledge.pet_database import (ELEMENT_NAME_BY_ID, RAW_STAT_SEMANTICS,
                                   RAW_STAT_UNRESOLVED, PetDatabase, load_records)
from knowledge.skill_database import CLIENT_CONFLICT_SKILL_IDS, SkillDatabase
from knowledge.status_database import StatusDatabase
from knowledge.type_chart import TypeChart
from knowledge.weather_database import WeatherDatabase

ROOT = os.path.dirname(os.path.abspath(__file__))
EXTERNAL = os.path.join(ROOT, "data", "external")
TABLES = os.path.join(ROOT, "data", "parsed", "tables")


def _client_spirit_rows() -> Dict[str, Dict[str, Any]]:
    rows: Dict[str, Dict[str, Any]] = {}
    path = os.path.join(TABLES, "spirit_conf.SpiritDes.jsonl")
    for rec in load_records(path):
        rows.setdefault(str(rec.get("id")), rec)
    return rows


def _client_skill_rows() -> Dict[str, List[Dict[str, Any]]]:
    rows: Dict[str, List[Dict[str, Any]]] = {}
    path = os.path.join(TABLES, "spiritSkill_conf.SpiritSkillDes.jsonl")
    for rec in load_records(path):
        rows.setdefault(str(rec.get("id")), []).append(rec)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="V3.0 知识库覆盖率报告")
    ap.add_argument("--out", default="", help="把报告另存为 JSON")
    args = ap.parse_args(argv)

    pets = PetDatabase()
    client_spirits = _client_spirit_rows()
    client_skills = _client_skill_rows()
    skills = SkillDatabase(client_lookup=lambda sid: client_skills.get(sid, []))
    chart = TypeChart()
    status = StatusDatabase()
    weather = WeatherDatabase()
    equip = EquipmentDatabase()
    registry = load_records(os.path.join(EXTERNAL, "source_registry.jsonl"))

    report: Dict[str, Any] = {}

    print("=" * 66)
    print("ROCKY AI V3.0 第一阶段 知识库覆盖率报告")
    print("=" * 66)

    print("")
    print("[1] 来源登记")
    by_level: Dict[str, int] = {}
    for rec in registry:
        by_level[rec.get("source_level", "?")] = by_level.get(rec.get("source_level", "?"), 0) + 1
    print("   采集页面数:", len(registry), "| 按等级:", by_level)
    report["sources"] = {"pages": len(registry), "by_level": by_level}

    print("")
    print("[2] 精灵知识库")
    known = sum(1 for sid in client_spirits if pets.element_of(sid).is_known)
    dual = sum(1 for sid in client_spirits
               if isinstance(pets.element_of(sid).value, list)
               and len(pets.element_of(sid).value) == 2)
    unknown = len(client_spirits) - known
    print("   客户端精灵:", len(client_spirits))
    print("   公开资料覆盖编号:", len(pets._by_id))
    print("   系别可确认:", known, "| 其中双属性:", dual, "| 仍 UNKNOWN:", unknown)
    print("   覆盖率: %.1f%%" % (100.0 * known / max(len(client_spirits), 1)))
    exact = primary_only = conflict = 0
    conflicts: List[Dict[str, Any]] = []
    for sid, row in client_spirits.items():
        fv = pets.element_of(sid)
        if not fv.is_known:
            continue
        x = pets.cross_check_by_name(str(row.get("name", "")).strip())
        if not x.is_known:
            continue
        mine = set(fv.value or [])
        theirs = set(x.value or [])
        if mine == theirs:
            exact += 1
        elif theirs and theirs.issubset(mine):
            primary_only += 1
        else:
            conflict += 1
            conflicts.append({"spirit_id": sid, "name": row.get("name"),
                              "source_a": sorted(mine), "source_b": sorted(theirs)})
    print("   名称交叉验证: 完全一致", exact, "| 对方只给主属性", primary_only,
          "| 真冲突", conflict)
    stats = pets.stat_semantics_report(client_spirits)
    print("   原始字段语义验证(可比对精灵 %d 只):" % stats["spirits_compared"])
    for field, stat_name in RAW_STAT_SEMANTICS.items():
        hit = stats["matched_per_field"].get(field, 0)
        print("      %-8s -> %-18s 匹配 %d/%d" % (field, stat_name, hit,
                                               stats["spirits_compared"]))
    print("   仍未定语义:", ", ".join(RAW_STAT_UNRESOLVED))
    report["pets"] = {"client_spirits": len(client_spirits),
                      "external_ids": len(pets._by_id),
                      "element_known": known, "element_dual": dual,
                      "element_unknown": unknown,
                      "coverage_pct": round(100.0 * known / max(len(client_spirits), 1), 2),
                      "stat_semantics": stats,
                      "name_cross_check": {"exact": exact, "primary_only": primary_only,
                                          "conflict": conflict,
                                          "conflicts": conflicts[:20]}}

    print("")
    print("[3] 技能知识库")
    ext_skills = len(skills.external_by_id("1")) and len(skills._by_id) or len(skills._by_id)
    print("   公开资料覆盖技能编号:", ext_skills, "/ 客户端", len(client_skills))
    print("   覆盖率: %.1f%%" % (100.0 * len(skills._by_id) / max(len(client_skills), 1)))
    print("   客户端重复 ID 技能的对照:")
    conflicts: List[Dict[str, Any]] = []
    for sid in CLIENT_CONFLICT_SKILL_IDS:
        cr = skills.conflict_report(sid)
        conflicts.append(cr)
        cv = cr["client_values"].get("power")
        ev = cr["external_values"].get("power")
        print("      id=%-6s 客户端取值=%s | 公开资料=%s | 冲突字段=%s"
              % (sid, cv, ev, ",".join(cr["conflicts"]) or "-"))
    report["skills"] = {"external_ids": len(skills._by_id),
                        "client_ids": len(client_skills),
                        "coverage_pct": round(100.0 * len(skills._by_id)
                                              / max(len(client_skills), 1), 2),
                        "conflict_skills": conflicts}

    print("")
    print("[4] 属性克制")
    cr = chart.consistency_report()
    print("   旧版(表头可确证)系别数:", len(chart.verified))
    print("   新版(图片单元格)系别数:", len(chart.observed))
    print("   两版可比对:", cr["elements_compared"],
          "| 克制集合一致:", cr["counter_sets_identical"],
          "| 抵抗集合一致:", cr["resist_sets_identical"])
    print("   倍率: UNKNOWN(官方未给出, 不编造)")
    report["type_chart"] = cr

    print("")
    print("[5] 状态 / 天气 / 装备")
    print("   异常状态: 客户端", status.coverage()["client_status_count"],
          "种 | 外部证据", status.coverage()["evidence_records"], "条")
    print("   天气环境: 客户端规则", weather.coverage()["client_rule_count"],
          "条 | 外部证据", weather.coverage()["evidence_records"], "条")
    print("   装备道具: 客户端", equip.coverage()["equipment_records"], "装备 /",
          equip.coverage()["item_records"], "道具 | 外部证据",
          equip.coverage()["external_evidence_records"], "条")
    report["status"] = status.coverage()
    report["weather"] = weather.coverage()
    report["equipment"] = equip.coverage()

    print("")
    print("[6] 仍未解决")
    for item in ["系别映射只覆盖部分精灵(其余保持 UNKNOWN, 不按名字猜)",
                 "客户端 6 组重复技能中, 公开资料只覆盖其中一部分字段",
                 "属性相克旧版表只列 18 个系别, 新版多出的神系方向缺少可确证表头",
                 "异常状态的触发条件/持续回合/免疫规则无公开证据, 全部 UNKNOWN",
                 "装备属性加成与被动效果未找到公开说明, 全部 UNKNOWN",
                 "伤害公式仍无官方依据, 本阶段不建立"]:
        print("   -", item)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
        print("报告已写入:", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
