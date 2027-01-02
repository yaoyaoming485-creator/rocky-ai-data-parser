"""手动录入(V3.1): 没有 OCR 时也能完整走通流程。

手动录入的字段一律标记为 confirmed(用户确认), 置信度 1.0。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from observation.battle_parser import ParsedObservation, ParsedSkill, ParsedSpirit
from observation.field_confidence import ObservedField


def _src(observation_id: str) -> Dict[str, Any]:
    return {"type": "manual", "observation_id": observation_id}


def manual_spirit(side: str, observation_id: str = "manual", name: Any = None,
                   level: Any = None, hp: Any = None, max_hp: Any = None,
                   pp: Any = None, max_pp: Any = None, status: Any = None,
                   buffs: Any = None, skills: Optional[Sequence[Any]] = None,
                   raw_texts: Optional[Sequence[str]] = None) -> ParsedSpirit:
    """构造一只精灵的手动录入结果。skills 可以是字符串列表或 (名称, PP, 最大PP) 三元组。"""
    spirit = ParsedSpirit(side=side)
    spirit.raw_texts = list(raw_texts or [])
    for attr, value in (("name", name), ("level", level), ("hp", hp), ("max_hp", max_hp),
                        ("pp", pp), ("max_pp", max_pp), ("status", status),
                        ("buffs", buffs)):
        if value is None:
            continue
        setattr(spirit, attr, ObservedField.confirmed(value, source=_src(observation_id)))
    for item in skills or []:
        if isinstance(item, (tuple, list)):
            sname = item[0]
            spp = item[1] if len(item) > 1 else None
            smax = item[2] if len(item) > 2 else None
        else:
            sname, spp, smax = item, None, None
        skill = ParsedSkill(raw_text=str(sname), observed=True)
        skill.name = ObservedField.confirmed(sname, source=_src(observation_id))
        if spp is not None:
            skill.current_pp = ObservedField.confirmed(spp, source=_src(observation_id))
        if smax is not None:
            skill.max_pp = ObservedField.confirmed(smax, source=_src(observation_id))
        spirit.skills.append(skill)
    return spirit


def manual_observation(observation_id: str = "manual",
                       self_spirit: Optional[ParsedSpirit] = None,
                       enemy_spirit: Optional[ParsedSpirit] = None,
                       weather: Any = None, scene: Any = None,
                       events: Optional[Sequence[Dict[str, Any]]] = None) -> ParsedObservation:
    """构造一次纯手动录入的观测。"""
    obs = ParsedObservation(observation_id=observation_id, created_at="")
    obs.self_spirit = self_spirit
    obs.enemy_spirit = enemy_spirit
    if weather is not None:
        obs.weather = ObservedField.confirmed(weather, source=_src(observation_id))
    if scene is not None:
        obs.scene = ObservedField.confirmed(scene, source=_src(observation_id))
    obs.events = list(events or [])
    return obs


__all__ = ["manual_spirit", "manual_observation"]
