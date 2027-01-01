"""技能推荐: 只用**可观测字段**排序, 并给出理由、证据与置信度。

V2.1.2 变更(可用性过滤)
------------------------
之前可能把 PP 为 0 或明确不可用的技能排到首选。现在统一由 judge_availability() 判定:

    1. 观测明确标记不可用        -> unusable(排除)
    2. 当前 PP 明确为 0          -> unusable(排除)
    3. 当前 PP > 0               -> usable(可进入候选排序)
    4. 当前 PP 未知              -> unknown(不假定 PP 充足)
    5. 可用性未观测              -> unknown(不当作明确可用)

被排除的技能会记录排除原因; 未知不会被折算成 False;
不会推断任何源文件没写的限制机制(例如 PP 消耗公式)。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from battle.catalog import MingXiCatalog
from models.battle_state import BattleState, UNKNOWN

LOGGER = logging.getLogger("rocky.recommender")

AVAILABILITY_USABLE = "usable"
AVAILABILITY_UNKNOWN = "unknown"
AVAILABILITY_UNUSABLE = "unusable"


@dataclass
class SkillOption:
    """一条候选技能及其理由、可用性与置信度。"""

    skill_id: Any
    name: Any
    score: float
    availability: str = AVAILABILITY_UNKNOWN
    pp_status: str = "unknown"
    reasons: List[str] = field(default_factory=list)
    exclusion_reasons: List[str] = field(default_factory=list)
    caveats: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    confidence: float = 0.0
    confidence_basis: List[str] = field(default_factory=list)

    @property
    def is_confirmed_usable(self) -> bool:
        return self.availability == AVAILABILITY_USABLE

    @property
    def is_unknown(self) -> bool:
        return self.availability == AVAILABILITY_UNKNOWN

    @property
    def is_unusable(self) -> bool:
        return self.availability == AVAILABILITY_UNUSABLE

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "score": round(self.score, 4),
            "availability": self.availability,
            "pp_status": self.pp_status,
            "reasons": self.reasons,
            "exclusion_reasons": self.exclusion_reasons,
            "caveats": self.caveats,
            "evidence": self.evidence,
            "confidence": round(self.confidence, 3),
            "confidence_basis": self.confidence_basis,
        }


def _to_number(value: Any) -> Optional[float]:
    if value is None or value == UNKNOWN:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def judge_availability(skill) -> Tuple[str, List[str], str]:
    """统一可用性判定。

    返回 (判定, 说明/排除原因, PP 状态描述)。
    判定取值: usable / unknown / unusable。
    """
    current_pp = _to_number(skill.current_pp.value) if skill.current_pp.is_known else None
    usable_flag = skill.usable.value if skill.usable.is_known else None

    if current_pp is not None:
        pp_status = f"current_pp={current_pp:g}"
        if current_pp == 0:
            return AVAILABILITY_UNUSABLE, ["当前 PP 为 0, 技能不可用"], pp_status
    else:
        pp_status = "unknown"

    if usable_flag is False:
        return AVAILABILITY_UNUSABLE, ["观测明确标记该技能不可用"], pp_status

    if current_pp is not None and current_pp > 0:
        return AVAILABILITY_USABLE, [f"当前 PP 充足({current_pp:g})"], pp_status

    if usable_flag is True:
        return AVAILABILITY_UNKNOWN, ["观测标记可用但当前 PP 未知, 不能假定 PP 充足"], pp_status

    return AVAILABILITY_UNKNOWN, ["当前 PP 未知且可用性未观测"], pp_status


def recommend(state: BattleState, catalog: MingXiCatalog,
              side: str = "self") -> List[SkillOption]:
    """给出候选技能列表(含可用性判定), 按 score 降序。"""
    side_state = state.side(side)
    if side_state is None:
        return []
    options: List[SkillOption] = []
    for spirit in side_state.spirits:
        for skill in spirit.skills:
            options.append(_score_skill(skill, state, catalog))
    options.sort(key=lambda o: o.score, reverse=True)
    return options


def rank_options(options: List[SkillOption]) -> Dict[str, List[SkillOption]]:
    """按可用性分组: 可确认可用 / 可用性未知 / 明确不可用, 组内按分数降序。"""
    confirmed = sorted([o for o in options if o.is_confirmed_usable],
                        key=lambda o: o.score, reverse=True)
    unknown = sorted([o for o in options if o.is_unknown],
                     key=lambda o: o.score, reverse=True)
    excluded = sorted([o for o in options if o.is_unusable],
                       key=lambda o: o.score, reverse=True)
    return {"confirmed": confirmed, "unknown": unknown, "excluded": excluded}


def recommend_groups(state: BattleState, catalog: MingXiCatalog,
                      side: str = "self") -> Dict[str, Any]:
    """按可用性分组返回推荐对象(供简报与演示直接使用)。"""
    options = recommend(state, catalog, side)
    groups = rank_options(options)
    groups["options"] = options
    groups["top"] = groups["confirmed"][0] if groups["confirmed"] else None
    return groups


def build_recommendation(state: BattleState, catalog: MingXiCatalog,
                         side: str = "self") -> Dict[str, Any]:
    """结构化推荐结果: 三类分组 + 首选 + 说明。"""
    grouped = recommend_groups(state, catalog, side)
    groups = {"confirmed": grouped["confirmed"], "unknown": grouped["unknown"],
              "excluded": grouped["excluded"]}
    options = grouped["options"]
    top = grouped["top"]
    message = ""
    if top is None:
        if groups["unknown"]:
            message = "暂无可确认可用的技能; 以下为可用性待确认的候选"
        elif groups["excluded"]:
            message = "暂无可确认可用的技能; 所有候选均被判定为不可用"
        else:
            message = "暂无可确认可用的技能"
    return {
        "side": side,
        "confirmed": [o.to_dict() for o in groups["confirmed"]],
        "unknown": [o.to_dict() for o in groups["unknown"]],
        "excluded": [o.to_dict() for o in groups["excluded"]],
        "pending_candidates": [o.to_dict() for o in groups["unknown"]],
        "top": top.to_dict() if top else None,
        "message": message,
        "counts": {
            "confirmed": len(groups["confirmed"]),
            "unknown": len(groups["unknown"]),
            "excluded": len(groups["excluded"]),
            "total": len(options),
        },
    }


def _score_skill(skill, state: BattleState, catalog: MingXiCatalog) -> SkillOption:
    reasons: List[str] = []
    caveats: List[str] = []
    evidence: List[str] = []
    basis: List[str] = []
    exclusion: List[str] = []
    score = 0.0

    availability, availability_reasons, pp_status = judge_availability(skill)
    if availability == AVAILABILITY_UNUSABLE:
        exclusion.extend(availability_reasons)
    else:
        reasons.extend(availability_reasons)

    power = _to_number(skill.power.value) if skill.power.is_known else None
    speed = _to_number(skill.speed.value) if skill.speed.is_known else None
    pp_max = _to_number(skill.pp_max.value) if skill.pp_max.is_known else None
    current_pp = _to_number(skill.current_pp.value) if skill.current_pp.is_known else None

    if power is not None:
        score += power
        reasons.append(f"威力字段 power = {power:g}")
        evidence.append(skill.power.provenance or "")
        basis.append("power 可观测")
    else:
        caveats.append("power 未知, 未能参与排序")
        basis.append("power 不可观测")

    if speed is not None:
        score += speed * 0.1
        reasons.append(f"先手字段 speed = {speed:g}(权重 0.1, 权重系数为本项目设定)")
        evidence.append(skill.speed.provenance or "")
        basis.append("speed 可观测")

    if skill.status_effect.is_known:
        score += 5.0
        reasons.append(f"附带异常状态: {skill.status_effect.value}")
        evidence.append(skill.status_effect.provenance or "")
        basis.append("状态效果可观测")
    else:
        basis.append("状态效果不可观测")

    if pp_max is not None and current_pp is not None:
        ratio = current_pp / pp_max if pp_max else 0.0
        score += ratio * 2.0
        reasons.append(f"PP 余量 {current_pp:g}/{pp_max:g}(比例 {ratio:.2f}, 权重 2.0)")
        basis.append("PP 余量可观测")
    else:
        if availability != AVAILABILITY_UNUSABLE:
            caveats.append("PP 余量未知, 未纳入排序")
        basis.append("PP 余量不可观测")

    weather = state.weather
    if weather.rule_id.is_known:
        reasons.append(f"当前环境规则 id={weather.rule_id.value}: "
                       f"{weather.description.value}")
        evidence.append(weather.description.provenance or "")
        caveats.append("缺精灵/技能系别映射, 无法判断该规则对本次技能的具体影响")

    confidence = 0.20
    if power is not None:
        confidence += 0.20
    if skill.status_effect.is_known:
        confidence += 0.10
    if current_pp is not None:
        confidence += 0.10
    if skill.attack_type.is_known and skill.damage_type.is_known:
        confidence += 0.05
    confidence += 0.20 * state.known_ratio()
    confidence = min(confidence, 0.60)
    basis.append("上限 0.60: 伤害公式不在本地数据中, 无法换算实际伤害")

    caveats.append("未做系别匹配(本地数据缺精灵/技能 -> 系别映射)")
    if availability == AVAILABILITY_UNKNOWN:
        caveats.append("可用性未知: 不得当作确认可用")
        basis.append("可用性未确认")
    if not skill.usable.is_known:
        caveats.append("观测未提供 usable 标记")

    return SkillOption(
        skill_id=skill.skill_id.value,
        name=skill.name.value,
        score=score,
        availability=availability,
        pp_status=pp_status,
        reasons=reasons,
        exclusion_reasons=exclusion,
        caveats=caveats,
        evidence=[e for e in evidence if e],
        confidence=confidence,
        confidence_basis=basis,
    )


__all__ = [
    "AVAILABILITY_USABLE", "AVAILABILITY_UNKNOWN", "AVAILABILITY_UNUSABLE",
    "SkillOption", "judge_availability", "recommend", "rank_options",
    "recommend_groups", "build_recommendation",
]
