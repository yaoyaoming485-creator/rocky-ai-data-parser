"""明曦微端本地数据结构分析器。

从本地数据源生成:
    data/parsed/mingxi_data_dictionary.json   机器可读数据字典
    docs/明曦数据结构分析.md                    人读分析报告

所有结论都来自对本地文件的实测; 拿不到的字段一律标 UNKNOWN, 不做推测。
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))

from datasource import MingXiDataSource
from parser.angel_parser import parse_angel_config
from parser.combat_parser import parse_combat_config
from parser.config_parser import parse_client_config
from parser.ladder_parser import parse_ladder_config
from parser.log_parser import parse_log

ROOT = Path(__file__).resolve().parent
UNKNOWN = "UNKNOWN"


def png_size(path: Path) -> Any:
    """读取 PNG 宽高(只读文件头, 不引入图像库)。"""
    try:
        data = path.read_bytes()[:24]
        if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
            return UNKNOWN
        width = int.from_bytes(data[16:20], "big")
        height = int.from_bytes(data[20:24], "big")
        return f"{width}x{height}"
    except OSError:
        return UNKNOWN


def build_dictionary(source_root: Path = None) -> Dict[str, Any]:
    ds = MingXiDataSource(source_root=source_root)
    facts = ds.discover()
    cache = ds.cache_files()

    manifest = ds.snapshot()
    snap = Path(manifest["snapshot_dir"])

    dictionary: Dict[str, Any] = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "source_root": str(ds.source_root),
        "snapshot_dir": str(snap),
        "data_version": None,
        "files": [f.to_dict() for f in facts],
        "cache": [],
        "config": {},
        "tables": {},
        "combat_rules": {},
        "ladder": {},
        "logs": [],
        "unknowns": [],
    }

    for fact in cache:
        entry = fact.to_dict()
        entry["dimensions"] = png_size(Path(fact.absolute_path))
        entry["id_hint"] = Path(fact.relative_path).stem
        entry["category"] = Path(fact.relative_path).parent.name
        dictionary["cache"].append(entry)

    config_path = snap / "MxMicroClient.config"
    if config_path.is_file():
        config = parse_client_config(config_path)
        dictionary["data_version"] = config.get("version")
        dictionary["config"] = {
            "key_count": config["key_count"],
            "sensitive_key_count": config["sensitive_key_count"],
            "top_level_keys": config["top_level_keys"],
            "entries": config["entries"],
            "rules_section": config["rules_section"],
            "rewrite_observed": "客户端运行期会回写该文件(实测 isMediaMuted / "
                                 "isVipImitationEnabled 由 false 变 true), 取数必须先复制",
        }

    angel_path = snap / "AngelConfig.xml"
    if angel_path.is_file():
        angel = parse_angel_config(angel_path)
        dictionary["tables"] = {
            "count": len(angel["tables"]),
            "row_total": sum(t["row_count"] for t in angel["tables"].values()),
            "container": angel.get("source_read_meta", {}),
            "items": {
                name: {
                    "root_tag": table["root_tag"],
                    "row_count": table["row_count"],
                    "wrapper_elements": table.get("wrapper_elements", []),
                    "row_elements": [
                        {"element": r["element"], "count": r["count"],
                         "attributes": r["attributes"], "children": r["children"]}
                        for r in table["row_schemas"]
                    ],
                }
                for name, table in angel["tables"].items()
            },
        }

    combat_path = snap / "CombatConfig.xml"
    if combat_path.is_file():
        combat = parse_combat_config(combat_path)
        dictionary["combat_rules"] = {
            "count": combat["rule_count"],
            "fields": combat["rule_fields"],
            "root": combat["root"],
            "rules": [{"id": r["id"], "tooltip": r["tooltip"]} for r in combat["rules"]],
            "note": "条件与效果仅存在于中文描述中, 源文件无独立字段",
        }

    ladder_path = snap / "LadderMatchConfig.xml"
    if ladder_path.is_file():
        ladder = parse_ladder_config(ladder_path)
        dictionary["ladder"] = {
            "collection_count": ladder["collection_count"],
            "collections": [
                {"collection": c["collection"], "row_count": c["row_count"],
                 "row_tags": c["row_tags"]}
                for c in ladder["collections"]
            ],
        }

    for log_path in ds.log_candidates():
        report = parse_log(log_path)
        dictionary["logs"].append({
            "path": report["path"],
            "present": report["present"],
            "line_count": report["line_count"],
            "levels": report.get("levels", {}),
            "frame_count": report.get("frame_count", 0),
            "note": "进程退出即删除, 采集需常驻 tail",
        })
    if not dictionary["logs"]:
        dictionary["logs"].append({
            "path": str(ds.log_root / "<version>" / "Mx-MicroClient.log"),
            "present": False,
            "line_count": 0,
            "note": "当前客户端未运行, 日志已被删除(退出即删)",
        })

    dictionary["unknowns"] = [
        {"item": "战斗实时状态(HP/PP/buff/行动顺序)",
         "reason": "本地静态数据文件里没有对局状态字段; 只能靠对局进行中的数据源",
         "status": UNKNOWN},
        {"item": "精灵/道具的完整战斗数值公式",
         "reason": "CombatConfig.xml 只给天气修正的文字规则, 没有伤害公式",
         "status": UNKNOWN},
        {"item": "SpiritSkill.db / BanPick.json / TeamConfig.json / SquadConfig.dat / "
                 "EquipmentPreferences.json",
         "reason": "二进制字符串里引用过, 但整盘未找到实体文件(可能按需生成)",
         "status": UNKNOWN},
        {"item": "日志中 recv 十六进制帧的协议语义",
         "reason": "属于客户端私有二进制协议; 本项目明确不解析私有协议",
         "status": UNKNOWN},
        {"item": "装备属性与精灵属性的具体换算关系",
         "reason": "源文件字段名未提供换算说明, 不做推测",
         "status": UNKNOWN},
    ]
    return dictionary


def render_markdown(d: Dict[str, Any]) -> str:
    lines = []
    lines.append("# 明曦微端 4.6.7 本地数据结构分析")
    lines.append("")
    lines.append(f"- 生成时间: {d['generated_at']}")
    lines.append(f"- 数据源: 「{d['source_root']}」")
    lines.append(f"- 本次快照: 「{d['snapshot_dir']}」")
    lines.append(f"- 数据版本: {d.get('data_version')}")
    lines.append("")
    lines.append("> 本报告全部结论来自对本地文件的实测; 拿不到的字段一律标 UNKNOWN。")
    lines.append("")
    lines.append("## 1. 文件清单")
    lines.append("")
    lines.append("| 文件 | 字节 | 修改时间 | 属性 | SHA256 |")
    lines.append("|---|---:|---|---|---|")
    for f in d["files"]:
        lines.append(f"| {f['relative_path']} | {f['size']} | {f['mtime']} "
                     f"| {','.join(f['attributes']) or '-'} | {f['sha256'][:16]}… |")
    lines.append("")
    lines.append("## 2. 生命周期与读取约束(实测)")
    lines.append("")
    lines.append("| 事实 | 影响 |")
    lines.append("|---|---|")
    lines.append("| MxMicroClient.config 会被客户端在运行期回写 | 必须先复制再解析, "
                 "源文件不可作为稳定接口 |")
    lines.append("| 日志 Mx-MicroClient.log 进程退出即删除(只留空目录) | 采集需常驻 tail "
                 "或独占句柄, 不能事后补采 |")
    lines.append("| AngelConfig.xml 带 Hidden 属性 | 目录遍历需包含隐藏项, 否则漏掉主数据表 |")
    lines.append("| AngelConfig.xml 非良构 XML, 为 26 段拼接 | 需分段解析, "
                 "ET.parse 会直接报错 |")
    lines.append("")
    lines.append("## 3. 配置字典 (MxMicroClient.config)")
    lines.append("")
    config = d.get("config", {})
    if config:
        lines.append(f"- 键总数: **{config['key_count']}**, "
                     f"其中敏感键 {config['sensitive_key_count']} 个")
        lines.append(f"- 顶层键: {', '.join(config['top_level_keys'])}")
        lines.append("")
        lines.append("| 键路径 | 类型 |")
        lines.append("|---|---|")
        for e in config["entries"]:
            lines.append(f"| {e['path']} | {e['type']} |")
    lines.append("")
    lines.append("## 4. XML 表字典 (AngelConfig.xml)")
    lines.append("")
    tables = d.get("tables", {})
    if tables:
        lines.append(f"- 表数量: **{tables['count']}**, 记录总数: **{tables['row_total']}**")
        container = tables.get("container", {})
        lines.append(f"- 容器: {container.get('container', '?')}, "
                     f"分段数 {container.get('segment_count', '?')}, "
                     f"最大段 {container.get('max_segment_bytes', '?')} 字节")
        lines.append("")
        lines.append("| 表 name | 根标签 | 记录数 | 行元素 |")
        lines.append("|---|---|---:|---|")
        for name, t in tables["items"].items():
            rows = ", ".join(f"{r['element']}({r['count']})" for r in t["row_elements"])
            lines.append(f"| {name} | {t['root_tag']} | {t['row_count']} | {rows} |")
    lines.append("")
    lines.append("## 5. 战斗环境规则 (CombatConfig.xml)")
    lines.append("")
    combat = d.get("combat_rules", {})
    if combat:
        lines.append(f"- 规则数: **{combat['count']}**, 字段: {combat['fields']}")
        lines.append(f"- 说明: {combat['note']}")
        lines.append("")
        lines.append("| id | 原始中文描述 |")
        lines.append("|---|---|")
        for r in combat["rules"]:
            lines.append(f"| {r['id']} | {r['tooltip']} |")
    lines.append("")
    lines.append("## 6. 排位赛配置 (LadderMatchConfig.xml)")
    lines.append("")
    ladder = d.get("ladder", {})
    if ladder:
        lines.append(f"- 集合数: **{ladder['collection_count']}**")
        lines.append("")
        lines.append("| 集合 | 条目数 | 条目标签 |")
        lines.append("|---|---:|---|")
        for c in ladder["collections"]:
            lines.append(f"| {c['collection']} | {c['row_count']} | "
                         f"{', '.join(c['row_tags'])} |")
    lines.append("")
    lines.append("## 7. 图标缓存")
    lines.append("")
    if d["cache"]:
        lines.append("| 文件 | 类别 | ID 线索 | 尺寸 | 字节 |")
        lines.append("|---|---|---|---|---:|")
        for c in d["cache"]:
            lines.append(f"| {c['relative_path']} | {c['category']} | {c['id_hint']} "
                         f"| {c['dimensions']} | {c['size']} |")
    else:
        lines.append("(本次快照未包含缓存目录)")
    lines.append("")
    lines.append("## 8. 日志")
    lines.append("")
    for log in d["logs"]:
        lines.append(f"- 「{log['path']}」: present={log.get('present')}, "
                     f"行数={log.get('line_count', 0)}, 协议帧={log.get('frame_count', 0)}"
                     f" — {log.get('note', '')}")
    lines.append("")
    lines.append("## 9. 明确不可得的数据 (UNKNOWN)")
    lines.append("")
    lines.append("| 数据项 | 原因 | 状态 |")
    lines.append("|---|---|---|")
    for u in d["unknowns"]:
        lines.append(f"| {u['item']} | {u['reason']} | {u['status']} |")
    lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    dictionary = build_dictionary()
    out_dir = ROOT / "data" / "parsed"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "mingxi_data_dictionary.json").write_text(
        json.dumps(dictionary, ensure_ascii=False, indent=2), encoding="utf-8")
    docs = ROOT / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "明曦数据结构分析.md").write_text(render_markdown(dictionary), encoding="utf-8")
    print(json.dumps({
        "files": len(dictionary["files"]),
        "cache": len(dictionary["cache"]),
        "tables": dictionary.get("tables", {}).get("count"),
        "rows": dictionary.get("tables", {}).get("row_total"),
        "config_keys": dictionary.get("config", {}).get("key_count"),
        "combat_rules": dictionary.get("combat_rules", {}).get("count"),
        "unknowns": len(dictionary["unknowns"]),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
