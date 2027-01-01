"""技能推荐: 只用**可观测字段**排序, 并给出理由、证据与置信度。

严格约束:
    * 不引入源文件之外的数值假设(没有伤害公式就不换算伤害);
    * 天气规则原文照录, 但**不做**系别匹配(本地数据没有精灵/技能 -> 系别的映射);
    * 每一���理由都带来源(表名.行元素[id=..]);
    * 置信度显式给封顶原因。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from battle.catalog import MingXiCatalog
from models.battle_state import BattleState, UNKNOWN


@dataclass
class SkillOption:
    """一条候选技能及其理由。"""

    skill_id: Any
    name: Any
    score: float
    reasons: List[str] = field(default_factory=list)
    caveats: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    confidence: float = 0.0
    confidence_basis: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "score": round(self.score, 4),
            "reasons": self.reasons,
            "caveats": self.caveats,
            "evidence": self.evidence,
            "confidence": round(self.confidence, 3),
            "confidence_basis": self.confidence_basis,
        }


def _to_number(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def recommend(state: BattleState, catalog: MingXiCatalog,
              side: str = "self") -> List[SkillOption]:
    """给出候选技能排序。只依据可观测字段。"""
    side_state = state.side(side)
    if side_state is None:
        return []
    options: List[SkillOption] = []
    for spirit in side_state.spirits:
        for skill in spirit.skills:
            options.append(_score_skill(skill, state, catalog))
    options.sort(key=lambda o: o.score, reverse=True)
    return options


def _score_skill(skill, state: BattleState, catalog: MingXiCatalog) -> SkillOption:
    reasons: List[str] = []
    caveats: List[str] = []
    evidence: List[str] = []
    basis: List[str] = []
    score = 0.0

    power = _to_number(skill.power.value) if skill.power.is_known else None
    speed = _to_number(skill.speed.value) if skill.speed.is_known else None
    pp_max = _to_number(skill.pp_max.value) if skill.pp_max.is_known else None
    current_pp = _to_number(skill.current_pp.value) if skill.current_pp.is_known else None

    if power is not None:
        score += power
        reasons.append(f"威力字段 power = {power}")
        evidence.append(skill.power.provenance or "")
        basis.append("power 可观测")
    else:
        caveats.append("power 未知, 未能参与排序")
        basis.append("power 不可观测")

    if speed is not None:
        score += speed * 0.1
        reasons.append(f"先手字段 speed = {speed}(权重 0.1, 权重系数为本项目设定)")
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
        reasons.append(f"PP 余量 {current_pp}/{pp_max}(比例 {ratio:.2f}, 权重 2.0)")
        basis.append("PP 余量可观测")
    else:
        caveats.append("PP 余量未知, 未纳入排序")
        basis.append("PP 余量不可观测")

    # 天气: 原文照录, 但不做系别匹配
    weather = state.weather
    if weather.rule_id.is_known:
        reasons.append(f"当前环境规则 id={weather.rule_id.value}: "
                       f"{weather.description.value}")
        evidence.append(weather.description.provenance or "")
        caveats.append("缺精灵/技能系别映射, 无法判断该规则对本次技能的具体影响")

    # 置信度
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
    if not skill.usable.is_known:
        caveats.append("技能是否可用未知")

    return SkillOption(
        skill_id=skill.skill_id.value,
        name=skill.name.value,
        score=score,
        reasons=reasons,
        caveats=caveats,
        evidence=[e for e in evidence if e],
        confidence=confidence,
        confidence_basis=basis,
    )


__all__ = ["SkillOption", "recommend"]
