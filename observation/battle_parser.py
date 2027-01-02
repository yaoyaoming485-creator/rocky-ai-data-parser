"""把 OCR 文本解析成结构化的战斗观测(V3.1)。

原则:
    * 只报告**画面上真实出现过**的信息;
    * 名称模糊时给出候选列表与置信度, **不因为最接近就认定**;
    * 敌方技能只能来自画面上出现的技能名或 PP 文本, 不按精灵名推测;
    * 解析不出来就是 UNKNOWN, 绝不补一个看起来合理的值。
"""
from __future__ import annotations

import difflib
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from observation.field_confidence import (STATUS_OBSERVED, STATUS_UNKNOWN,
                                         ObservedField)
from observation.screenshot_reader import OcrBlock

#: 名称匹配阈值: 低于 EXACT 就不直接填值, 只给候选。
EXACT_SCORE = 0.98
GOOD_SCORE = 0.85
CANDIDATE_SCORE = 0.6
#: 技能条目要达到这个匹配度才算"画面上出现过"(避免把 HP 之类的数字误判成技能名)
SKILL_MIN_SCORE = 0.85

_HP_RE = re.compile(r"(?:HP|生命|精力)\s*[:：]?\s*(\d+)\s*/\s*(\d+)")
_HP_BARE_RE = re.compile(r"\b(\d{1,5})\s*/\s*(\d{1,5})\b")
_PP_RE = re.compile(r"(?:PP|耐久|次数)\s*[:：]?\s*(\d+)\s*/\s*(\d+)", re.I)
_LEVEL_RE = re.compile(r"(?:Lv\.?|LV\.?|等级)\s*[:：]?\s*(\d+)", re.I)
_BUFF_RE = re.compile(r"(攻击|防御|魔攻|魔防|速度|精力)\s*([+-−]\d+)")


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@dataclass
class NameCandidate:
    """一个名称候选。"""

    name: str
    entity_id: str
    score: float
    confidence: float
    source_level: str = "C"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", str(text or "")).strip()


def match_spirit_candidates(text: str, pets_db, limit: int = 5) -> List[NameCandidate]:
    """在精灵库里找名称候选(模糊匹配, 带分数)。"""
    query = _normalize(text)
    if not query:
        return []
    names = list(getattr(pets_db, "_by_name", {}).keys())
    out: List[NameCandidate] = []
    for name in names:
        score = difflib.SequenceMatcher(None, query, _normalize(name)).ratio()
        if score < CANDIDATE_SCORE:
            continue
        ids = pets_db.external_by_id(name)
        entity_id = str(ids[0].get("entity_id")) if ids else ""
        out.append(NameCandidate(name=name, entity_id=entity_id, score=round(score, 4),
                                 confidence=round(min(score, 0.95), 4)))
    out.sort(key=lambda c: (-c.score, c.name))
    return out[:limit]


def match_skill_candidates(text: str, skills_db, limit: int = 5) -> List[NameCandidate]:
    """在技能库里找名称候选。"""
    query = _normalize(text)
    if not query:
        return []
    out: List[NameCandidate] = []
    for rec in getattr(skills_db, "records", []):
        name = str(rec.get("name") or "")
        if not name:
            continue
        score = difflib.SequenceMatcher(None, query, _normalize(name)).ratio()
        if score < CANDIDATE_SCORE:
            continue
        out.append(NameCandidate(name=name, entity_id=str(rec.get("entity_id") or ""),
                                 score=round(score, 4),
                                 confidence=round(min(score, 0.95), 4)))
    out.sort(key=lambda c: (-c.score, c.name))
    return out[:limit]


def extract_hp(text: str) -> Tuple[Optional[int], Optional[int], float]:
    """从文本里抽 HP(当前/最大)。"""
    m = _HP_RE.search(text)
    if m:
        return int(m.group(1)), int(m.group(2)), 0.9
    m = _HP_BARE_RE.search(text)
    if m:
        return int(m.group(1)), int(m.group(2)), 0.7
    return None, None, 0.0


def extract_pp(text: str) -> Tuple[Optional[int], Optional[int], float]:
    """从文本里抽 PP(当前/最大)。"""
    m = _PP_RE.search(text)
    if m:
        return int(m.group(1)), int(m.group(2)), 0.9
    return None, None, 0.0


def extract_level(text: str) -> Tuple[Optional[int], float]:
    m = _LEVEL_RE.search(text)
    if m:
        return int(m.group(1)), 0.9
    return None, 0.0


def extract_buffs(text: str) -> Tuple[Optional[str], float]:
    m = _BUFF_RE.search(text)
    if not m:
        return None, 0.0
    return "{}{}".format(m.group(1), m.group(2)), 0.75


def extract_status(text: str, status_names: Sequence[str]) -> Tuple[Optional[str], float]:
    """异常状态: 只认客户端清单里的状态名。"""
    for name in status_names:
        if name and name in text:
            return name, 0.85
    return None, 0.0


@dataclass
class ParsedSkill:
    """一个技能条目(我方给出 PP, 敌方只记录已观察到的)。"""

    name: ObservedField = field(default_factory=ObservedField.unknown)
    current_pp: ObservedField = field(default_factory=ObservedField.unknown)
    max_pp: ObservedField = field(default_factory=ObservedField.unknown)
    raw_text: str = ""
    observed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name.to_dict(), "current_pp": self.current_pp.to_dict(),
                "max_pp": self.max_pp.to_dict(), "raw_text": self.raw_text,
                "observed": self.observed}


@dataclass
class ParsedSpirit:
    """一方出战精灵的识别结果。"""

    side: str = "self"
    name: ObservedField = field(default_factory=ObservedField.unknown)
    level: ObservedField = field(default_factory=ObservedField.unknown)
    hp: ObservedField = field(default_factory=ObservedField.unknown)
    max_hp: ObservedField = field(default_factory=ObservedField.unknown)
    pp: ObservedField = field(default_factory=ObservedField.unknown)
    max_pp: ObservedField = field(default_factory=ObservedField.unknown)
    status: ObservedField = field(default_factory=ObservedField.unknown)
    buffs: ObservedField = field(default_factory=ObservedField.unknown)
    skills: List[ParsedSkill] = field(default_factory=list)
    raw_texts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "side": self.side,
            "name": self.name.to_dict(),
            "level": self.level.to_dict(),
            "hp": self.hp.to_dict(),
            "max_hp": self.max_hp.to_dict(),
            "pp": self.pp.to_dict(),
            "max_pp": self.max_pp.to_dict(),
            "status": self.status.to_dict(),
            "buffs": self.buffs.to_dict(),
            "skills": [s.to_dict() for s in self.skills],
            "raw_texts": list(self.raw_texts),
        }


@dataclass
class ParsedObservation:
    """一次截图的完整识别结果。"""

    observation_id: str
    created_at: str = ""
    self_spirit: Optional[ParsedSpirit] = None
    enemy_spirit: Optional[ParsedSpirit] = None
    weather: ObservedField = field(default_factory=ObservedField.unknown)
    scene: ObservedField = field(default_factory=ObservedField.unknown)
    events: List[Dict[str, Any]] = field(default_factory=list)
    raw_texts: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def side(self, name: str) -> Optional[ParsedSpirit]:
        return self.self_spirit if name == "self" else self.enemy_spirit

    def to_dict(self) -> Dict[str, Any]:
        return {
            "observation_id": self.observation_id,
            "created_at": self.created_at,
            "self_spirit": self.self_spirit.to_dict() if self.self_spirit else None,
            "enemy_spirit": self.enemy_spirit.to_dict() if self.enemy_spirit else None,
            "weather": self.weather.to_dict(),
            "scene": self.scene.to_dict(),
            "events": list(self.events),
            "raw_texts": list(self.raw_texts),
            "notes": list(self.notes),
        }


def _source(observation_id: str, kind: str = "screenshot") -> Dict[str, Any]:
    return {"type": kind, "observation_id": observation_id}


def _name_field(text: str, candidates: List[NameCandidate], observation_id: str,
                raw: str) -> ObservedField:
    """名称字段: 完全匹配才填值, 否则只给候选, 等用户确认。"""
    cand_dicts = [c.to_dict() for c in candidates]
    if candidates and candidates[0].score >= EXACT_SCORE:
        top = candidates[0]
        return ObservedField.observed(top.name, top.confidence,
                                      source=_source(observation_id),
                                      raw_text=raw, candidates=cand_dicts)
    if candidates:
        return ObservedField.observed(None, candidates[0].score * 0.6,
                                      source=_source(observation_id),
                                      raw_text=raw, candidates=cand_dicts,
                                      note="名称模糊, 只给候选, 需人工确认")
    return ObservedField.observed(None, 0.0, source=_source(observation_id),
                                  raw_text=raw, note="未在精灵库中找到匹配")


def _text_variants(text: str) -> List[str]:
    """一个 OCR 文本块可能同时含名称与等级/PP, 这里拆出可匹配的候选片段。"""
    out: List[str] = []
    t = str(text or "").strip()
    if t:
        out.append(t)
    for token in re.split(r"[\s,.:;|/|\u3001\uff0c]+", t):
        token = token.strip()
        if token and token not in out:
            out.append(token)
    m = re.match(r"^(.*?)(?:\s*(?:Lv\.?|LV\.?|\u7b49\u7ea7|HP|PP).*)$", t, re.I)
    if m:
        head = m.group(1).strip()
        if head and head not in out:
            out.append(head)
    return out


def _best_candidates(text: str, matcher) -> List[NameCandidate]:
    """在多个片段里挑匹配度最高的一组候选。"""
    best: List[NameCandidate] = []
    for variant in _text_variants(text):
        cands = matcher(variant, )
        if cands and (not best or cands[0].score > best[0].score):
            best = cands
    return best


SIDE_SELF_HINTS = ("我方", "我的", "自己", "出战")
SIDE_ENEMY_HINTS = ("对方", "敌方", "敌人", "对手")


def _blocks_by_side(blocks, image_height):
    """分两侧, 返回 (分组, 说明)。

    规则:
        1. 有真实坐标 -> 按画面上下位置分(上半屏敌方, 下半屏我方);
        2. 没有坐标(粘贴文本) -> 先看文字里的方位提示;
        3. 仍无法判断 -> 全部按我方解析, 并写明"敌方未解析",
           绝不凭空生成敌方信息。
    """
    out = {"self": [], "enemy": []}
    note = ""
    positioned = any(b.y or b.height for b in blocks)
    if positioned and image_height > 0:
        for b in blocks:
            side = "enemy" if b.y + b.height / 2 < image_height / 2 else "self"
            out[side].append(b)
        return out, note
    for b in blocks:
        text = b.text or ""
        if any(h in text for h in SIDE_ENEMY_HINTS):
            out["enemy"].append(b)
        else:
            out["self"].append(b)
    if out["self"] and not out["enemy"]:
        note = ("OCR 文本没有坐标与方位提示, 已全部按我方面板解析; "
                "敌方面板需人工录入或使用带坐标的 OCR")
    return out, note


def _parse_spirit(side: str, blocks: Sequence[OcrBlock], observation_id: str,
                   pets_db, skills_db, status_names: Sequence[str]) -> ParsedSpirit:
    spirit = ParsedSpirit(side=side)
    texts = [b.text for b in blocks if b.text]
    spirit.raw_texts = list(texts)
    joined = " ".join(texts)
    # 名称: 在所有块的所有片段里挑匹配度最高的一组候选
    best_cands = []
    best_raw = ""
    for b in blocks:
        if not b.text:
            continue
        for variant in _text_variants(b.text):
            cands = match_spirit_candidates(variant, pets_db)
            if cands and (not best_cands or cands[0].score > best_cands[0].score):
                best_cands = cands
                best_raw = b.text
        if best_cands and best_cands[0].score >= EXACT_SCORE:
            break
    if best_cands:
        spirit.name = _name_field(best_raw, best_cands, observation_id, best_raw)
    # 等级 / HP / 状态 / 强化
    level, lconf = extract_level(joined)
    if level is not None:
        spirit.level = ObservedField.observed(level, lconf * b_conf(blocks),
                                             source=_source(observation_id))
    hp, max_hp, hconf = extract_hp(joined)
    if hp is not None:
        conf = hconf * b_conf(blocks)
        spirit.hp = ObservedField.observed(hp, conf, source=_source(observation_id))
        spirit.max_hp = ObservedField.observed(max_hp, conf, source=_source(observation_id))
    st, sconf = extract_status(joined, status_names)
    if st:
        spirit.status = ObservedField.observed(st, sconf * b_conf(blocks),
                                               source=_source(observation_id))
    buff, bconf = extract_buffs(joined)
    if buff:
        spirit.buffs = ObservedField.observed(buff, bconf, source=_source(observation_id))
    # 技能: 只有画面上出现技能名或 PP 才记录
    for b in blocks:
        if not b.text:
            continue
        pp, max_pp, pconf = extract_pp(b.text)
        cands = []
        for variant in _text_variants(b.text):
            got = match_skill_candidates(variant, skills_db)
            if got and (not cands or got[0].score > cands[0].score):
                cands = got
        if pp is None and (not cands or cands[0].score < SKILL_MIN_SCORE):
            continue
        skill = ParsedSkill(raw_text=b.text, observed=True)
        skill.name = _name_field(b.text, cands, observation_id, b.text) if cands else \
            ObservedField.observed(b.text, 0.5, source=_source(observation_id),
                                   raw_text=b.text, note="未在技能库中找到匹配")
        if pp is not None:
            skill.current_pp = ObservedField.observed(pp, pconf * b.confidence,
                                                      source=_source(observation_id))
            skill.max_pp = ObservedField.observed(max_pp, pconf * b.confidence,
                                                  source=_source(observation_id))
        spirit.skills.append(skill)
    if spirit.skills:
        cur = [s.current_pp.value for s in spirit.skills if s.current_pp.is_known()]
        mx = [s.max_pp.value for s in spirit.skills if s.max_pp.is_known()]
        if cur:
            spirit.pp = ObservedField.observed(sum(cur), 0.8,
                                                source=_source(observation_id),
                                                note="由各技能当前 PP 求和")
        if mx:
            spirit.max_pp = ObservedField.observed(sum(mx), 0.8,
                                                    source=_source(observation_id),
                                                    note="由各技能最大 PP 求和")
    return spirit


def b_conf(blocks: Sequence[OcrBlock]) -> float:
    """块级置信度(取平均, 没有置信度按 0.8 记)。"""
    if not blocks:
        return 0.0
    values = [b.confidence if b.confidence > 0 else 0.8 for b in blocks]
    return sum(values) / len(values)


def parse_observation(blocks: Sequence[OcrBlock], observation_id: str,
                      pets_db, skills_db, status_names: Sequence[str] = (),
                      weather_names: Sequence[str] = (), image_height: int = 0,
                      captured_at: str = "") -> ParsedObservation:
    """把 OCR 文本块解析成一次观测。"""
    obs = ParsedObservation(observation_id=observation_id, created_at=captured_at or _now())
    obs.raw_texts = [b.text for b in blocks if b.text]
    grouped, side_note = _blocks_by_side(blocks, image_height)
    for side in ("self", "enemy"):
        side_blocks = grouped.get(side) or []
        if not side_blocks:
            continue
        spirit = _parse_spirit(side, side_blocks, observation_id, pets_db, skills_db,
                               status_names)
        if side == "self":
            obs.self_spirit = spirit
        else:
            obs.enemy_spirit = spirit
    joined = " ".join(obs.raw_texts)
    for wname in weather_names:
        if wname and wname in joined:
            obs.weather = ObservedField.observed(wname, 0.8,
                                                 source=_source(observation_id, "battle_text"))
            break
    if side_note:
        obs.notes.append(side_note)
    if obs.self_spirit is None and obs.enemy_spirit is None:
        obs.notes.append("没有解析到任何一方信息, 请手动录入或补充 OCR 文本")
    return obs


__all__ = ["NameCandidate", "ParsedSkill", "ParsedSpirit", "ParsedObservation",
           "parse_observation", "match_spirit_candidates", "match_skill_candidates",
           "extract_hp", "extract_pp", "extract_level", "extract_buffs", "extract_status"]
