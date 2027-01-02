"""从论坛楼层正文抽取结构化事实(V3.3)。

原则:
    * 只从正文里能定位到的东西抽取;
    * **数字不能因为出现就被当成 PP/威力/先手值** —— 必须有对应的上下文关键词,
      否则记成 numeric_ambiguous, 值 UNKNOWN, 并保留原文片段;
    * 每条事实都带证据片段与完整出处(URL/楼层/作者/时间/来源等级);
    * 认不出来的内容保留原文摘要并标 pending, 不猜;
    * 战斗规则 / 天梯类事实按**线程主题**限定范围, 不把宠物解析帖里的导航词
      当成战斗规则(避免把说不清来源的内容当确定信息)。
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from knowledge.community_schema import (LEVEL_A, LEVEL_UNKNOWN, NUMERIC_CONTEXT,
                                          STATUS_PENDING, STATUS_VERIFIED, CommunityFact)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLES_DIR = os.path.join(ROOT, "data", "parsed", "tables")

RULE_KEYWORDS = {
    "weather": ("天气", "环境", "暴雨", "阴雨"),
    "element_rule": ("系别", "克制", "抵抗", "免疫"),
    "buff_rule": ("强化", "弱化", "提升", "降低"),
    "status_rule": ("异常状态", "中毒", "睡眠", "烧伤", "冰冻", "麻痹", "寄生"),
    "switch_rule": ("换宠", "替战", "上场", "退场"),
    "round_rule": ("回合", "先手", "速度", "顺序", "决胜"),
    "result_rule": ("胜利", "失败", "判定", "结算"),
}

LADDER_KEYWORDS = {
    "ladder_elements": ("参赛系别", "赛事系别"),
    "ladder_banned": ("禁赛宠物", "禁赛宠"),
    "ladder_pets": ("天梯宠物", "天梯宠"),
    "ladder_limits": ("参赛限制", "天梯限制"),
    "ladder_period": ("生效日期", "开始时间", "结束时间"),
}

PET_KEYWORDS = {
    "pet_bloodline": ("血脉",),
    "pet_passive": ("被动", "被动能力"),
    "pet_immunity": ("免疫",),
    "pet_skill": ("相关技能", "可学习", "学习"),
}

#: 手游(《洛克王国：世界》)的资料不得混入经典页游数据。
MOBILE_MARKERS = ("洛克王国：世界", "洛克世界，", "洛克王国:世界")

#: 强关键词: 无论线程主题, 命中即算对应类别的事实。
RULE_STRONG = ("异常状态", "暴雨", "阴雨", "晴天", "换宠", "替战",
               "上场", "退场", "决胜", "强制结算", "判定", "结算")
LADDER_STRONG = ("参赛系别", "赛事系别", "禁赛宠物", "禁赛宠", "天梯宠物", "天梯宠",
                 "参赛限制")

#: 线程主题判定关键词。
TOPIC_LADDER = ("天梯", "更新速递", "禁赛")
TOPIC_RULE = ("规则", "结算", "判定", "机制", "助手", "天气", "战斗")
TOPIC_SKILL = ("宠物测试", "技能", "血脉", "解析", "宠物")

#: 关键词在前、数值在后(论坛技能行形如 "PP6 先手值15")。
NUM_AFTER_RE = re.compile(
    r"(威力|PP|pp|耐久|先手值|先手|速度)\s*[:：]?\s*(\d+(?:\.\d+)?)")
#: 数值在前、单位在后(形如 "造成120点伤害")。
NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(回合|次|点|秒|层|类|级)")
#: 只在无法定类时记录为 numeric_ambiguous 的单位(可能被误读成 PP/威力/先手值)。
AMBIGUOUS_UNITS = ("回合", "次", "点", "秒")
#: 关键词 -> 数值类别。
NUM_AFTER_TYPE = {
    "威力": "power",
    "PP": "pp",
    "pp": "pp",
    "耐久": "pp",
    "先手值": "speed",
    "先手": "speed",
    "速度": "speed",
}
QUOTE_RE = re.compile(r"[\u201c\u2018]([^\u201d\u2019\"]{2,200})[\u201d\u2019\"]")

_SPLIT_TOKEN_RE = re.compile(
    r"[\s，、。；,;:()\[\]「」【】=＝:：]+")


def _norm(text: str) -> str:
    """名称归一化(去掉空白与常见装饰)。"""
    out = []
    for ch in str(text or ""):
        if ch.isalnum() or "\u4e00" <= ch <= "\u9fff":
            out.append(ch)
    return "".join(out).lower()


def topic_of(title: str) -> Set[str]:
    """按线程标题判定主题(决定规则/天梯类事实是否抽取)。"""
    text = str(title or "")
    topics: Set[str] = set()
    if any(word in text for word in TOPIC_LADDER):
        topics.add("ladder")
    if any(word in text for word in TOPIC_RULE):
        topics.add("rule")
    if any(word in text for word in TOPIC_SKILL):
        topics.add("skill")
    return topics


def _substantive(line: str) -> bool:
    """是否是一条有信息量的正文行(排除导航标签之类的短词)。"""
    text = str(line or "").strip()
    if len(text) >= 8:
        return True
    return any(ch.isdigit() for ch in text)


class NameIndex:
    """精灵 / 技能名称索引(取自客户端静态数据与公开资料)。"""

    def __init__(self, tables_dir: str = "", skills_db=None, pets_db=None):
        tables = tables_dir or TABLES_DIR
        self.skill_ids: Dict[str, str] = {}
        self.spirit_ids: Dict[str, str] = {}
        self._load(tables, "spiritSkill_conf.SpiritSkillDes.jsonl", self.skill_ids, "name")
        self._load(tables, "spirit_conf.SpiritDes.jsonl", self.spirit_ids, "name")
        if skills_db is not None:
            for rec in getattr(skills_db, "records", []):
                name = str(rec.get("name") or "").strip()
                if name and name not in self.skill_ids:
                    self.skill_ids[name] = str(rec.get("entity_id") or "UNKNOWN")
        if pets_db is not None:
            for sid, recs in getattr(pets_db, "_by_id", {}).items():
                for rec in recs:
                    name = str(rec.get("name") or "").strip()
                    if name and name not in self.spirit_ids:
                        self.spirit_ids[name] = str(sid)

    @staticmethod
    def _load(tables_dir: str, filename: str, target: Dict[str, str], field: str) -> None:
        path = os.path.join(tables_dir, filename)
        if not os.path.isfile(path):
            return
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                name = str(row.get(field) or "").strip()
                if name and name not in target:
                    target[name] = str(row.get("id") or "UNKNOWN")

    def lookup(self, name: str) -> Optional[str]:
        key = _norm(name)
        if not key:
            return None
        for known, ident in self.skill_ids.items():
            if _norm(known) == key:
                return ident
        for known, ident in self.spirit_ids.items():
            if _norm(known) == key:
                return ident
        return None

    def is_skill_name(self, text: str) -> bool:
        key = _norm(text)
        if not key or len(key) > 20:
            return False
        return any(_norm(name) == key for name in self.skill_ids)

    def is_spirit_name(self, text: str) -> bool:
        key = _norm(text)
        if not key or len(key) > 20:
            return False
        return any(_norm(name) == key for name in self.spirit_ids)


def _clip(text: str, limit: int = 300) -> str:
    out = str(text or "").strip()
    return out[:limit]


class CommunityExtractor:
    """从楼层正文抽取事实。"""

    def __init__(self, name_index: Optional[NameIndex] = None,
                 status_names: Sequence[str] = (), weather_names: Sequence[str] = ()):
        self.index = name_index or NameIndex()
        self.status_names = list(status_names)
        self.weather_names = list(weather_names)

    # ---------- 工具 ----------
    def _fact(self, **kwargs: Any) -> CommunityFact:
        fact = CommunityFact(**kwargs)
        if fact.source_level == "":
            fact.source_level = LEVEL_UNKNOWN
        if fact.verification_status == "":
            # A 级(官方公告)来源的事实直接标为已验证; 其余一律待人工确认。
            fact.verification_status = (STATUS_VERIFIED if fact.source_level == LEVEL_A
                                         else STATUS_PENDING)
        return fact

    # ---------- 数值 ----------
    def _numeric_facts(self, block: str, base: Dict[str, Any]) -> List[CommunityFact]:
        """抽取数值事实。

        两条路径:
            A. 关键词在前("PP6" / "先手值15") —— 类别由关键词直接确定;
            B. 数值在前("120点伤害") —— 类别由**最近的上下文关键词**确定;
        定不出类别的, 记 numeric_ambiguous, 值 UNKNOWN, 保留原文片段。
        """
        out: List[CommunityFact] = []
        taken: List[Tuple[int, int]] = []
        for m in NUM_AFTER_RE.finditer(block):
            keyword = m.group(1)
            value = m.group(2)
            fact_type = NUM_AFTER_TYPE.get(keyword, "")
            evidence = _clip(block[max(0, m.start() - 12):m.end() + 12])
            extra = {"keyword": keyword, "form": "keyword_then_value"}
            if not fact_type:
                fact_type = "numeric_ambiguous"
                extra = {"keyword": keyword, "form": "keyword_then_value"}
                value_out = "UNKNOWN"
            else:
                value_out = value
            out.append(self._fact(fact_type=fact_type, fact_value=value_out,
                                    evidence=evidence, confidence=0.6,
                                    extra=extra, **base))
            taken.append((m.start(2), m.end(2)))

        for m in NUMBER_RE.finditer(block):
            if any(start <= m.start(1) < end for start, end in taken):
                continue
            number = m.group(1)
            unit = m.group(2)
            num_start = m.start(1)
            num_end = m.end(1)
            win_start = max(0, num_start - 12)
            win_end = min(len(block), num_end + 12)
            window = block[win_start:win_end]
            # 归类只看**紧邻**的上下文(前后 6 字): 窗口太大会把
            # "获得护盾320点护盾值" 里的 320 误判成前面 "造成120点伤害" 的威力。
            near_start = max(0, num_start - 6)
            near_end = min(len(block), num_end + 6)
            near = block[near_start:near_end]
            fact_type = ""
            best_dist = 9999
            for candidate, words in NUMERIC_CONTEXT.items():
                for word in words:
                    idx = near.find(word)
                    while idx != -1:
                        abs_idx = near_start + idx
                        if abs_idx + len(word) <= num_start:
                            dist = num_start - (abs_idx + len(word))
                        elif abs_idx >= num_end:
                            dist = abs_idx - num_end
                        else:
                            dist = 0
                        if dist < best_dist:
                            best_dist = dist
                            fact_type = candidate
                        idx = window.find(word, idx + 1)
            evidence = _clip(window)
            if fact_type:
                out.append(self._fact(fact_type=fact_type, fact_value=number,
                                        evidence=evidence, confidence=0.55,
                                        extra={"unit": unit, "form": "value_then_unit"},
                                        **base))
            elif unit in AMBIGUOUS_UNITS:
                out.append(self._fact(fact_type="numeric_ambiguous",
                                        fact_value="UNKNOWN", evidence=evidence,
                                        confidence=0.0,
                                        extra={"unit": unit, "form": "value_then_unit"},
                                        **base))
        return out

    # ---------- 主入口 ----------
    def extract_post_facts(self, post: Dict[str, Any], thread: Dict[str, Any],
                            source_level: str = LEVEL_UNKNOWN) -> List[CommunityFact]:
        """从一个楼层抽取事实。"""
        body = str(post.get("body") or "")
        title = str(thread.get("title") or "")
        if any(marker in body or marker in title for marker in MOBILE_MARKERS):
            # 手游资料与经典页游不同游, 不得混入
            return []
        if not body.strip():
            return []
        base: Dict[str, Any] = {
            "source_url": post.get("source_url", ""),
            "thread_id": str(post.get("tid", "")),
            "thread_title": str(thread.get("title", "")),
            "post_id": str(post.get("post_id", "")),
            "page": int(post.get("page", 1)),
            "floor": int(post.get("floor", 0)),
            "author": post.get("author", ""),
            "author_uid": post.get("author_uid", ""),
            "posted_at": post.get("posted_at", ""),
            "edited_at": post.get("edited_at", ""),
            "collected_at": post.get("collected_at", ""),
            "raw_sha256": post.get("raw_sha256", ""),
            "source_level": source_level,
        }
        lines = [ln.strip() for ln in body.split(chr(10))]
        lines = [ln for ln in lines if ln]
        topics = topic_of(title)
        facts: List[CommunityFact] = []

        # 1) 技能块: 行首是已知技能名即开一个块
        for name, header, detail in self._skill_blocks(lines):
            ident = self.index.lookup(name) or "UNKNOWN"
            block_text = chr(10).join(([header] if header else []) + detail)
            fb = dict(base)
            fb["entity_type"] = "skill"
            fb["entity_id"] = ident
            fb["entity_name"] = name
            facts.append(self._fact(fact_type="skill_name", fact_value=name,
                                    evidence=_clip(name), confidence=0.8, **fb))
            quotes = QUOTE_RE.findall(block_text)
            detail_text = chr(10).join(detail)
            effect = " ".join(quotes) if quotes else _clip(detail_text or block_text, 400)
            facts.append(self._fact(fact_type="skill_effect", fact_value=effect,
                                    evidence=_clip(block_text, 400),
                                    confidence=0.6, **fb))
            facts.extend(self._numeric_facts(block_text, fb))

        # 2) 精灵 / 血脉 / 被动 / 免疫(沿用上文最近出现的精灵名)
        current_spirit = ""
        for line in lines:
            if self.index.is_spirit_name(line.strip()):
                current_spirit = line.strip()
            for fact_type, words in PET_KEYWORDS.items():
                if not any(word in line for word in words):
                    continue
                spirit_name = self._first_spirit_in_line(line) or current_spirit
                fb = dict(base)
                fb["entity_type"] = "spirit"
                fb["entity_id"] = self.index.lookup(spirit_name) if spirit_name else "UNKNOWN"
                fb["entity_name"] = spirit_name or "UNKNOWN"
                facts.append(self._fact(fact_type=fact_type, fact_value=_clip(line, 300),
                                        evidence=_clip(line, 300),
                                        confidence=0.5, **fb))

        # 3) 战斗规则(限定线程主题, 或命中强关键词)
        rule_topic = ("rule" in topics) or ("ladder" in topics)
        for line in lines:
            for fact_type, words in RULE_KEYWORDS.items():
                if not any(word in line for word in words):
                    continue
                if not rule_topic and not any(word in line for word in RULE_STRONG):
                    continue
                if not _substantive(line):
                    continue
                fb = dict(base)
                fb["entity_type"] = "battle_rule"
                fb["entity_id"] = "UNKNOWN"
                fb["entity_name"] = "UNKNOWN"
                facts.append(self._fact(fact_type="battle_rule:" + fact_type,
                                        fact_value=_clip(line, 300),
                                        evidence=_clip(line, 300),
                                        confidence=0.45, **fb))

        # 4) 天梯环境(限定线程主题, 或命中强关键词)
        ladder_topic = "ladder" in topics
        for line in lines:
            for fact_type, words in LADDER_KEYWORDS.items():
                if not any(word in line for word in words):
                    continue
                if not ladder_topic and not any(word in line for word in LADDER_STRONG):
                    continue
                if not _substantive(line):
                    continue
                fb = dict(base)
                fb["entity_type"] = "ladder_rotation"
                fb["entity_id"] = "UNKNOWN"
                fb["entity_name"] = "UNKNOWN"
                facts.append(self._fact(fact_type=fact_type, fact_value=_clip(line, 300),
                                        evidence=_clip(line, 300),
                                        confidence=0.5, **fb))

        # 5) 天气 / 异常状态名称
        for line in lines:
            for name in self.weather_names:
                if name and name in line:
                    fb = dict(base)
                    fb["entity_type"] = "weather_effect"
                    fb["entity_id"] = "UNKNOWN"
                    fb["entity_name"] = name
                    facts.append(self._fact(fact_type="weather_mention", fact_value=name,
                                            evidence=_clip(line, 200), confidence=0.5, **fb))
            for name in self.status_names:
                if name and name in line:
                    fb = dict(base)
                    fb["entity_type"] = "status_effect"
                    fb["entity_id"] = "UNKNOWN"
                    fb["entity_name"] = name
                    facts.append(self._fact(fact_type="status_mention", fact_value=name,
                                            evidence=_clip(line, 200), confidence=0.5, **fb))
        return facts

    # ---------- 辅助 ----------
    def _skill_blocks(self, lines: Sequence[str]) -> List[Tuple[str, str, List[str]]]:
        """把正文切成 (技能名, 技能行, 说明行)。

        论坛里的技能行形如 "冰霜映魄  冰系变化 PP6 先手值15",
        所以只要**行首第一个词**是已知技能名就算技能块开头, 该行本身也属于块内容。
        遇到新的精灵名或 "（1）" 这类小节标记就结束当前块。
        """
        out: List[Tuple[str, str, List[str]]] = []
        current: Optional[Tuple[str, str, List[str]]] = None
        for line in lines:
            stripped = line.strip().strip("。，、,;:")
            parts = stripped.split()
            token = parts[0] if parts else ""
            if token and self.index.is_skill_name(token):
                if current is not None:
                    out.append(current)
                current = (token, stripped, [])
                continue
            if current is not None:
                if self.index.is_spirit_name(stripped) or stripped.startswith("（") \
                        or stripped.startswith("("):
                    out.append(current)
                    current = None
                    continue
                current[2].append(line)
        if current is not None:
            out.append(current)
        return out

    def _first_spirit_in_line(self, line: str) -> str:
        """在一行里找第一个精灵名。"""
        for token in _SPLIT_TOKEN_RE.split(line):
            token = token.strip()
            if token and self.index.is_spirit_name(token):
                return token
        return ""


__all__ = ["NameIndex", "CommunityExtractor", "RULE_KEYWORDS", "LADDER_KEYWORDS",
           "PET_KEYWORDS", "RULE_STRONG", "LADDER_STRONG", "topic_of"]
