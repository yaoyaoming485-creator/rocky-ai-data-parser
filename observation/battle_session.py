"""战斗会话管理(V3.1)。

一场战斗 = 一个 BattleSession:
    创建 -> 上传截图 -> 识别 -> 人工确认 -> 保存状态 -> 下一张截图 -> 更新 -> 记录事件 -> 结束 -> 导出

规则:
    * 每场战斗有独立 session_id, 上一场的信息**不会**混入新战斗;
    * 用户确认值优先级最高, 不被后续观测覆盖;
    * 新旧观测冲突时保留历史并标记冲突, 不自动补全变化原因。
"""
from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from models.battle_state import (BattleState, EquipmentState, Field, SideState,
                                 SkillState, SpiritState, WeatherState)
from observation.battle_parser import ParsedObservation, ParsedSpirit
from observation.field_confidence import (STATUS_CONFIRMED, STATUS_OBSERVED,
                                         ObservedField)


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@dataclass
class BattleEvent:
    """一条战斗事件。"""

    kind: str
    side: str = ""
    description: str = ""
    observation_id: str = ""
    at: str = ""
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _new_event(kind: str, side: str, description: str, observation_id: str,
               details: Optional[Dict[str, Any]] = None) -> BattleEvent:
    return BattleEvent(kind=kind, side=side, description=description,
                       observation_id=observation_id, at=_now(),
                       details=dict(details or {}))


def _same(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is b
    return str(a).strip() == str(b).strip()


class BattleSession:
    """一场对战的会话。"""

    def __init__(self, session_id: str = "", created_at: str = ""):
        self.session_id = session_id or "session_" + uuid.uuid4().hex[:12]
        self.created_at = created_at or _now()
        self.updated_at = self.created_at
        self.observations: List[ParsedObservation] = []
        #: 字段路径 -> 用户确认/修改后的值
        self.overrides: Dict[str, ObservedField] = {}
        self.events: List[BattleEvent] = []
        self.notes: List[str] = []

    # ---------- 观测 ----------
    def add_observation(self, obs: ParsedObservation) -> List[BattleEvent]:
        """加入一次观测, 返回本次产生的战斗事件。"""
        previous = self.observations[-1] if self.observations else None
        new_events = detect_changes(previous, obs)
        self.observations.append(obs)
        self.events.extend(new_events)
        self.updated_at = _now()
        return new_events

    def latest(self) -> Optional[ParsedObservation]:
        return self.observations[-1] if self.observations else None

    # ---------- 人工确认 ----------
    def confirm(self, path: str, value: Any) -> ObservedField:
        """确认或修改一个字段(路径形如 self.name / enemy.hp / weather)。"""
        current = self.overrides.get(path)
        if current is None:
            current = ObservedField.unknown()
        current.confirm(value)
        current.source = {"type": "user", "observation_id":
                          self.latest().observation_id if self.latest() else ""}
        self.overrides[path] = current
        self.updated_at = _now()
        return current

    def clear_field(self, path: str) -> ObservedField:
        """把字段标记为未知。"""
        current = self.overrides.get(path) or ObservedField.unknown()
        current.clear()
        self.overrides[path] = current
        self.updated_at = _now()
        return current

    def override_for(self, path: str) -> Optional[ObservedField]:
        return self.overrides.get(path)

    # ---------- 状态 ----------
    def _field(self, path: str, observed: Optional[ObservedField]) -> ObservedField:
        """取最终值: 用户确认优先, 其次观测。"""
        override = self.overrides.get(path)
        if override is not None and override.status == STATUS_CONFIRMED:
            return override
        if override is not None and override.status == "unknown" and override.value is None:
            return override
        if observed is None:
            return override or ObservedField.unknown()
        if override is not None:
            merged = ObservedField.from_dict(observed.to_dict())
            merged.merge(override)
            return merged
        return observed

    def build_state(self, pets_db=None, skills_db=None, catalog=None) -> BattleState:
        """根据观测与用户确认生成标准 BattleState。"""
        state = BattleState()
        state.battle_id = Field.from_observation(
            self.session_id, status="confirmed", confidence=1.0,
            confirmed_by_user=True,
            provenance="session:" + self.session_id,
            source={"type": "session", "observation_id": self.session_id})
        state.phase = Field.from_observation(
            None, status="unknown", note="界面未显示阶段")
        latest = self.latest()
        if latest is not None:
            state.source_snapshot = latest.observation_id
            weather_field = self._field("weather", latest.weather)
            state.weather = _weather_state(weather_field, catalog)
            for side_name, parsed in (("self", latest.self_spirit),
                                       ("enemy", latest.enemy_spirit)):
                if parsed is None:
                    continue
                side = SideState(side=side_name)
                side.spirits.append(_spirit_state(side_name, parsed, self._field,
                                                   pets_db, skills_db, catalog))
                state.sides[side_name] = side
        if self.notes:
            state.notes = list(self.notes)
        return state

    # ---------- 导出 ----------
    def export(self, pets_db=None, skills_db=None, catalog=None) -> Dict[str, Any]:
        """导出完整战斗记录。"""
        state = self.build_state(pets_db, skills_db, catalog)
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "observations": [o.to_dict() for o in self.observations],
            "overrides": {k: v.to_dict() for k, v in self.overrides.items()},
            "events": [e.to_dict() for e in self.events],
            "notes": list(self.notes),
            "battle_state": state.to_dict(),
            "battle_state_observation": state.to_observation_dict(),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "observations": [o.to_dict() for o in self.observations],
            "overrides": {k: v.to_dict() for k, v in self.overrides.items()},
            "events": [e.to_dict() for e in self.events],
            "notes": list(self.notes),
        }


def detect_changes(previous: Optional[ParsedObservation],
                   current: Optional[ParsedObservation]) -> List[BattleEvent]:
    """比较两次观测, 产出战斗事件。"""
    events: List[BattleEvent] = []
    if previous is None or current is None:
        return events
    oid = current.observation_id
    for side in ("self", "enemy"):
        old = previous.side(side)
        new = current.side(side)
        if old is None or new is None:
            continue
        if old.name.is_known() and new.name.is_known():
            if not _same(old.name.value, new.name.value):
                events.append(_new_event("spirit_changed", side,
                                         "出战精灵更换: {} -> {}".format(
                                             old.name.value, new.name.value), oid,
                                         {"before": old.name.value,
                                          "after": new.name.value}))
        if old.hp.is_known() and new.hp.is_known():
            if not _same(old.hp.value, new.hp.value):
                events.append(_new_event("hp_changed", side,
                                         "HP 变化: {} -> {}".format(
                                             old.hp.value, new.hp.value), oid,
                                         {"before": old.hp.value,
                                          "after": new.hp.value}))
        if old.pp.is_known() and new.pp.is_known():
            if not _same(old.pp.value, new.pp.value):
                events.append(_new_event("pp_changed", side,
                                         "PP 变化: {} -> {}".format(
                                             old.pp.value, new.pp.value), oid,
                                         {"before": old.pp.value,
                                          "after": new.pp.value}))
        if old.status.is_known() and new.status.is_known():
            if not _same(old.status.value, new.status.value):
                events.append(_new_event("status_changed", side,
                                         "异常状态变化: {} -> {}".format(
                                             old.status.value, new.status.value), oid,
                                         {"before": old.status.value,
                                          "after": new.status.value}))
        old_skills = {s.name.value for s in old.skills if s.name.is_known()}
        new_skills = {s.name.value for s in new.skills if s.name.is_known()}
        for name in sorted(new_skills - old_skills):
            events.append(_new_event("skill_observed", side,
                                     "观察到技能: {}".format(name), oid,
                                     {"skill_name": name}))
    return events


def _resolve_spirit_id(name_field: ObservedField, pets_db) -> str:
    """用名称反查客户端精灵 ID(只有唯一命中才返回)。"""
    if pets_db is None or not name_field.is_known():
        return ""
    name = str(name_field.value)
    records = pets_db.external_by_name(name)
    ids = {str(r.get("entity_id")) for r in records if r.get("entity_id")}
    if len(ids) == 1:
        return ids.pop()
    return ""


def _element_field(element, spirit_id: str) -> ObservedField:
    """把知识库里的系别结论转成观测字段(带证据)。"""
    from knowledge.pet_database import ELEMENT_NAME_BY_ID
    values = element.value if isinstance(element.value, list) else []
    primary = values[0] if values else None
    label = ELEMENT_NAME_BY_ID.get(str(primary), "UNKNOWN") if primary else "UNKNOWN"
    candidates = [{"name": ELEMENT_NAME_BY_ID.get(str(v), str(v)), "score": 1.0}
                  for v in values]
    return ObservedField.observed(primary, element.confidence,
                              source={"type": "knowledge:pet",
                                      "observation_id": spirit_id},
                              candidates=candidates,
                              note="属性 " + label + "(来自公开资料, 非客户端字段)")


def _spirit_state(side_name: str, parsed: ParsedSpirit, field_getter,
                   pets_db=None, skills_db=None, catalog=None) -> SpiritState:
    """把一只精灵的解析结果转成 SpiritState。"""
    spirit = SpiritState()
    name = field_getter(side_name + ".name", parsed.name)
    level = field_getter(side_name + ".level", parsed.level)
    hp = field_getter(side_name + ".hp", parsed.hp)
    max_hp = field_getter(side_name + ".max_hp", parsed.max_hp)
    pp = field_getter(side_name + ".pp", parsed.pp)
    max_pp = field_getter(side_name + ".max_pp", parsed.max_pp)
    status = field_getter(side_name + ".status", parsed.status)
    buffs = field_getter(side_name + ".buffs", parsed.buffs)
    spirit.name = name.to_battle_field()
    spirit.level = level.to_battle_field()
    spirit.hp = hp.to_battle_field()
    spirit.max_hp = max_hp.to_battle_field()
    spirit.pp = pp.to_battle_field()
    spirit.max_pp = max_pp.to_battle_field()
    spirit.status = status.to_battle_field()
    spirit.buffs = buffs.to_battle_field()
    spirit_id = _resolve_spirit_id(name, pets_db)
    if spirit_id:
        spirit.spirit_id = Field.observed(spirit_id, "observation:" + (name.source.get(
            "observation_id") or ""))
        if pets_db is not None:
            element = pets_db.element_of(spirit_id)
            if element.is_known:
                spirit.element = _element_field(element, spirit_id).to_battle_field()
    if catalog is not None and spirit_id:
        try:
            rows = catalog.get_spirits_by_id(spirit_id)
        except Exception:
            rows = []
        if rows:
            row = rows[0]
            spirit.raw_stats = {
                key: Field.observed(row.get(key),
                                    "spirit_conf.SpiritDes[id={}]".format(spirit_id))
                for key in ("mg", "mk", "mspeed", "fy", "wg", "sd", "sm")
                if row.get(key) is not None}
    for index, parsed_skill in enumerate(parsed.skills):
        skill = SkillState()
        sname = field_getter("{}.skills.{}.name".format(side_name, index),
                             parsed_skill.name)
        skill.name = sname.to_battle_field()
        skill.current_pp = field_getter("{}.skills.{}.current_pp".format(side_name, index),
                                       parsed_skill.current_pp).to_battle_field()
        skill.max_pp = field_getter("{}.skills.{}.max_pp".format(side_name, index),
                                    parsed_skill.max_pp).to_battle_field()
        if skills_db is not None and sname.is_known():
            for rec in skills_db.external_by_name(str(sname.value)) if hasattr(
                    skills_db, "external_by_name") else []:
                skill.skill_id = Field.observed(rec.get("entity_id"),
                                                "observation:" + (sname.source.get(
                                                    "observation_id") or ""))
                if rec.get("power") is not None:
                    skill.power = Field.observed(rec.get("power"),
                                                 "external:skill[{}]".format(
                                                     rec.get("entity_id")))
                if rec.get("pp") is not None:
                    skill.pp_max = Field.observed(rec.get("pp"),
                                                  "external:skill[{}]".format(
                                                      rec.get("entity_id")))
                if rec.get("speed") is not None:
                    skill.speed = Field.observed(rec.get("speed"),
                                                  "external:skill[{}]".format(
                                                      rec.get("entity_id")))
                break
        spirit.skills.append(skill)
    return spirit


def _weather_state(weather_field: ObservedField, catalog=None) -> WeatherState:
    """天气: 名称能对上客户端规则就带上规则 id 与原文。"""
    state = WeatherState()
    state.rule_id = Field.unknown("未识别到天气")
    state.description = weather_field.to_battle_field()
    state.effect_on_this_skill = Field.unknown("需要系别映射才能落到具体技能")
    if catalog is None or not weather_field.is_known():
        return state
    name = str(weather_field.value)
    for rule in getattr(catalog, "weather_rules", lambda: [])():
        if name and name in str(rule.get("tooltip", "")):
            state.rule_id = Field.observed(rule.get("id"),
                                          "CombatConfig.Weather[id={}]".format(
                                              rule.get("id")))
            state.description = Field.observed(rule.get("tooltip"),
                                              "CombatConfig.Weather[id={}]".format(
                                                  rule.get("id")))
            break
    return state


class BattleSessionStore:
    """战斗会话的本地存档。"""

    def __init__(self, root: str = ""):
        self.root = root or os.path.join("data", "observations", "sessions")

    def _path(self, session_id: str) -> str:
        return os.path.join(self.root, session_id + ".json")

    def create(self) -> BattleSession:
        session = BattleSession()
        self.save(session)
        return session

    def save(self, session: BattleSession) -> str:
        os.makedirs(self.root, exist_ok=True)
        path = self._path(session.session_id)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(session.to_dict(), fh, ensure_ascii=False, indent=2)
        return path

    def load(self, session_id: str) -> BattleSession:
        path = self._path(session_id)
        if not os.path.isfile(path):
            raise FileNotFoundError("找不到战斗会话: {}".format(session_id))
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        session = BattleSession(session_id=data.get("session_id", ""),
                               created_at=data.get("created_at", ""))
        session.updated_at = data.get("updated_at", "")
        session.overrides = {k: ObservedField.from_dict(v)
                             for k, v in (data.get("overrides") or {}).items()}
        session.events = [BattleEvent(**e) for e in (data.get("events") or [])]
        session.notes = list(data.get("notes") or [])
        session.observations = [_observation_from_dict(o)
                                 for o in (data.get("observations") or [])]
        return session

    def list_sessions(self) -> List[str]:
        if not os.path.isdir(self.root):
            return []
        return sorted(name[:-5] for name in os.listdir(self.root) if name.endswith(".json"))

    def delete(self, session_id: str) -> bool:
        path = self._path(session_id)
        if not os.path.isfile(path):
            return False
        os.remove(path)
        return True


def _observation_from_dict(data: Dict[str, Any]) -> ParsedObservation:
    """从存档还原一次观测。"""
    obs = ParsedObservation(observation_id=data.get("observation_id", ""),
                            created_at=data.get("created_at", ""))
    obs.weather = ObservedField.from_dict(data.get("weather") or {})
    obs.scene = ObservedField.from_dict(data.get("scene") or {})
    obs.events = list(data.get("events") or [])
    obs.raw_texts = list(data.get("raw_texts") or [])
    obs.notes = list(data.get("notes") or [])
    for key in ("self_spirit", "enemy_spirit"):
        raw = data.get(key)
        if not raw:
            continue
        spirit = ParsedSpirit(side=raw.get("side", "self"))
        for f in ("name", "level", "hp", "max_hp", "pp", "max_pp", "status", "buffs"):
            setattr(spirit, f, ObservedField.from_dict(raw.get(f) or {}))
        spirit.raw_texts = list(raw.get("raw_texts") or [])
        for s in raw.get("skills") or []:
            from observation.battle_parser import ParsedSkill
            skill = ParsedSkill(raw_text=s.get("raw_text", ""),
                                observed=bool(s.get("observed")))
            skill.name = ObservedField.from_dict(s.get("name") or {})
            skill.current_pp = ObservedField.from_dict(s.get("current_pp") or {})
            skill.max_pp = ObservedField.from_dict(s.get("max_pp") or {})
            spirit.skills.append(skill)
        setattr(obs, key, spirit)
    return obs


__all__ = ["BattleSession", "BattleSessionStore", "BattleEvent", "detect_changes"]
