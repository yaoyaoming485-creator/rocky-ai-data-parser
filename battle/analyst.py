"""战术简报: 状态摘要 + 未知项 + 建议 + 置信度 + 注意事项。"""

from __future__ import annotations

from typing import Any, Dict, List

from battle.catalog import MingXiCatalog
from battle.recommender import (
    SkillOption, build_recommendation, rank_options, recommend,
)
from models.battle_state import BattleState, UNKNOWN

GLOBAL_CAVEATS = [
    "本地数据不含对局实时状态; HP/PP/buff/行动顺序只能由观测源提供",
    "本地数据不含伤害公式, 建议只反映可观测字段的相对大小, 不代表实际伤害",
    "系别表存在但精灵/技能记录没有指向它的字段, 天气规则无法落到具体技能",
    "SpiritDes 的 mg/mk/mspeed/fy/wg/sd/sm 中, sm/wg/fy/sd/mg/mk 的语义已由公开资料确证"
    "(sm=精力 wg=物攻 fy=物防 sd=速度 mg=魔攻 mk=魔防), mspeed 仍未定; "
    "本模块仍按原名透传, 语义映射见 knowledge/pet_database.py",
    "技能归属(精灵 -> 技能列表)不在本地数据中, 技能来自观测源",
]


def collect_unknowns(state: BattleState) -> List[Dict[str, Any]]:
    """列出 BattleState 中仍为 UNKNOWN 的字段及原因。"""
    unknowns: List[Dict[str, Any]] = []

    def check(label: str, field_obj) -> None:
        if not field_obj.is_known:
            unknowns.append({
                "field": label,
                "value": field_obj.value if field_obj.value != UNKNOWN else UNKNOWN,
                "reason": field_obj.note or "来源未提供该数据",
            })

    check("battle_id", state.battle_id)
    check("phase", state.phase)
    check("round_index", state.round_index)
    check("turn_order", state.turn_order)
    check("weather.rule_id", state.weather.rule_id)
    for side_name, side in state.sides.items():
        check(f"{side_name}.active_index", side.active_index)
        for index, spirit in enumerate(side.spirits):
            prefix = f"{side_name}.spirits[{index}]"
            for name in ("spirit_id", "name", "level", "hp", "max_hp", "pp", "max_pp",
                         "element", "status", "buffs"):
                check(f"{prefix}.{name}", getattr(spirit, name))
            for s_index, skill in enumerate(spirit.skills):
                sprefix = f"{prefix}.skills[{s_index}]"
                for name in ("skill_id", "name", "power", "pp_max", "speed",
                             "attack_type", "damage_type", "status_effect",
                             "current_pp", "usable"):
                    check(f"{sprefix}.{name}", getattr(skill, name))
    return unknowns


def tactical_brief(state: BattleState, catalog: MingXiCatalog,
                   options: List[SkillOption] = None) -> Dict[str, Any]:
    """生成战术简报。

    options 可以是已算好的候选列表; 传 None 时自行计算。
    V2.1.2: 简报按**可用性**分组输出, 并且只有在存在"可确认可用"的技能时才给出首选。
    """
    unknowns = collect_unknowns(state)
    if options is None:
        options = recommend(state, catalog)
    groups = rank_options(list(options))
    confirmed = groups["confirmed"]

    message = ""
    if not confirmed:
        if groups["unknown"]:
            message = "暂无可确认可用的技能; 以下为可用性待确认的候选"
        elif groups["excluded"]:
            message = "暂无可确认可用的技能; 所有候选均被判定为不可用"
        else:
            message = "暂无可确认可用的技能"

    brief: Dict[str, Any] = {
        "state_summary": {
            "battle_id": state.battle_id.to_dict(),
            "phase": state.phase.to_dict(),
            "round_index": state.round_index.to_dict(),
            "weather": state.weather.to_dict(),
            "turn_order": state.turn_order.to_dict(),
            "sides": {name: {
                "spirit_count": len(side.spirits),
                "active_index": side.active_index.to_dict(),
                "spirits": [s.to_dict() for s in side.spirits],
            } for name, side in state.sides.items()},
            "known_ratio": round(state.known_ratio(), 4),
            "source_snapshot": state.source_snapshot,
        },
        "unknowns": unknowns,
        "unknown_count": len(unknowns),
        "global_caveats": list(GLOBAL_CAVEATS),
        "options": [o.to_dict() for o in options],
        "availability": {
            "confirmed": [o.to_dict() for o in confirmed],
            "unknown": [o.to_dict() for o in groups["unknown"]],
            "excluded": [o.to_dict() for o in groups["excluded"]],
            "counts": {
                "confirmed": len(confirmed),
                "unknown": len(groups["unknown"]),
                "excluded": len(groups["excluded"]),
                "total": len(options),
            },
        },
        "catalog_stats": catalog.stats(),
    }
    if confirmed:
        brief["top_option"] = confirmed[0].to_dict()
        brief["confidence"] = confirmed[0].confidence
        brief["message"] = message
    else:
        brief["top_option"] = None
        brief["confidence"] = 0.0
        brief["message"] = message
        brief["pending_candidates"] = [o.to_dict() for o in groups["unknown"]]
    return brief


__all__ = ["tactical_brief", "collect_unknowns", "GLOBAL_CAVEATS"]
