"""观测校验(V3.1)。

产出三类问题:
    error   数据自相矛盾或违反硬规则(必须处理)
    warning 需要人工确认(低置信度 / 只有候选)
    info    缺失但可接受的字段
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

from battle.schema import validate as validate_state_schema
from observation.battle_parser import ParsedObservation, ParsedSpirit
from observation.field_confidence import ObservedField

ERROR = "error"
WARNING = "warning"
INFO = "info"


@dataclass
class ValidationIssue:
    """一条校验结论。"""

    level: str
    field: str
    message: str
    side: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _check_spirit(spirit: Optional[ParsedSpirit], issues: List[ValidationIssue]) -> None:
    if spirit is None:
        return
    hp = spirit.hp
    max_hp = spirit.max_hp
    if hp.is_known() and max_hp.is_known():
        if float(hp.value) > float(max_hp.value):
            issues.append(ValidationIssue(ERROR, "hp",
                                           "当前 HP({}) 大于最大 HP({})".format(hp.value, max_hp.value),
                                           spirit.side))
        if float(max_hp.value) <= 0:
            issues.append(ValidationIssue(ERROR, "max_hp", "最大 HP 必须大于 0",
                                           spirit.side))
    if hp.is_known() and float(hp.value) < 0:
        issues.append(ValidationIssue(ERROR, "hp", "当前 HP 不能为负", spirit.side))
    name = spirit.name
    if not name.is_known():
        if name.candidates:
            issues.append(ValidationIssue(WARNING, "name",
                                           "精灵名称只有候选, 需要人工确认",
                                           spirit.side))
        else:
            issues.append(ValidationIssue(INFO, "name", "精灵名称未识别", spirit.side))
    elif name.needs_user_confirmation():
        issues.append(ValidationIssue(WARNING, "name",
                                       "精灵名称置信度较低({:.2f}), 需要人工确认".format(
                                           name.confidence), spirit.side))
    for label, fld in (("level", spirit.level), ("hp", spirit.hp), ("status", spirit.status),
                        ("buffs", spirit.buffs)):
        if fld.is_known() and fld.needs_user_confirmation():
            issues.append(ValidationIssue(WARNING, label,
                                           "{} 置信度较低({:.2f}), 需要人工确认".format(
                                           label, fld.confidence), spirit.side))
    for index, skill in enumerate(spirit.skills):
        if not skill.observed:
            continue
        if not skill.name.is_known():
            issues.append(ValidationIssue(WARNING, "skills[{}].name".format(index),
                                           "技能名称未在技能库中匹配, 需要人工确认",
                                           spirit.side))
        if skill.current_pp.is_known() and skill.max_pp.is_known():
            if float(skill.current_pp.value) > float(skill.max_pp.value):
                issues.append(ValidationIssue(ERROR,
                                               "skills[{}].current_pp".format(index),
                                               "当前 PP 大于最大 PP", spirit.side))


def validate_observation(obs: ParsedObservation) -> List[ValidationIssue]:
    """校验一次观测。"""
    issues: List[ValidationIssue] = []
    if obs is None:
        return [ValidationIssue(ERROR, "observation", "观测为空")]
    _check_spirit(obs.self_spirit, issues)
    _check_spirit(obs.enemy_spirit, issues)
    if obs.self_spirit is None and obs.enemy_spirit is None:
        issues.append(ValidationIssue(WARNING, "observation",
                                       "没有识别到任何一方信息"))
    for note in obs.notes:
        issues.append(ValidationIssue(INFO, "observation", note))
    return issues


def check_conflicts(previous: Optional[ParsedObservation],
                    current: Optional[ParsedObservation]) -> List[ValidationIssue]:
    """两次观测之间的冲突检查(不自动取舍)。"""
    issues: List[ValidationIssue] = []
    if previous is None or current is None:
        return issues
    for side in ("self", "enemy"):
        old = previous.side(side)
        new = current.side(side)
        if old is None or new is None:
            continue
        for label in ("name", "hp", "status"):
            a = getattr(old, label)
            b = getattr(new, label)
            if a.is_known() and b.is_known() and str(a.value) != str(b.value):
                issues.append(ValidationIssue(WARNING, label,
                                               "两次观测的 {} 不一致: {!r} vs {!r}".format(
                                                   label, a.value, b.value), side))
    return issues


def validate_battle_state(state_dict: Dict[str, Any]) -> List[ValidationIssue]:
    """按现有 BattleState 契约校验导出的状态。"""
    issues = []
    for err in validate_state_schema(state_dict):
        issues.append(ValidationIssue(ERROR, "schema", err))
    return issues


__all__ = ["ValidationIssue", "validate_observation", "check_conflicts",
           "validate_battle_state", "ERROR", "WARNING", "INFO"]
