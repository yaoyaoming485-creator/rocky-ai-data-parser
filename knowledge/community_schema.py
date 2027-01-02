"""社区知识的事实模型与来源等级(V3.3)。

来源等级(任务书定义):
    A        明确来自官方公告或官方发布账号的资料
    B        有明确作者、测试过程和结果的版主团测试资料
    C        普通玩家攻略、讨论和经验总结
    UNKNOWN  不能判断作者身份或资料性质的内容

重要: 论坛是腾讯游戏官方论坛, 但**里面每个用户发帖都不自动具备官方权威性**;
不得仅凭帖子位于官方论坛就升为 A 级。
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

LEVEL_A = "A"
LEVEL_B = "B"
LEVEL_C = "C"
LEVEL_UNKNOWN = "UNKNOWN"
LEVELS = (LEVEL_A, LEVEL_B, LEVEL_C, LEVEL_UNKNOWN)

STATUS_VERIFIED = "verified"
STATUS_PENDING = "pending"
STATUS_CONFLICT = "conflict"
STATUSES = (STATUS_VERIFIED, STATUS_PENDING, STATUS_CONFLICT)

#: 需要保留来源与证据的字段(任务书要求的最小字段集)。
REQUIRED_FACT_FIELDS = (
    "source_url", "thread_id", "post_id", "page", "floor", "author",
    "posted_at", "edited_at", "collected_at", "source_level",
    "entity_type", "entity_id", "fact_type", "fact_value", "evidence",
    "confidence", "verification_status", "raw_sha256",
)

#: 数值字段必须有明确的上下文关键词, 否则一律 UNKNOWN。
NUMERIC_CONTEXT = {
    "power": ("\u5a01\u529b", "\u4f24\u5bb3"),
    "pp": ("PP", "pp", "\u8010\u4e45"),
    "speed": ("\u5148\u624b", "\u901f\u5ea6"),
    "duration": ("\u56de\u5408", "\u6301\u7eed", "\u8f6e"),
}


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@dataclass
class CommunityFact:
    """一条社区知识事实(带完整出处)。"""

    entity_type: str = ""
    entity_id: str = "UNKNOWN"
    entity_name: str = ""
    fact_type: str = ""
    fact_value: Any = None
    evidence: str = ""
    context: str = ""
    confidence: float = 0.0
    verification_status: str = STATUS_PENDING
    source_level: str = LEVEL_UNKNOWN
    source_url: str = ""
    thread_id: str = ""
    thread_title: str = ""
    post_id: str = ""
    page: int = 1
    floor: int = 0
    author: str = ""
    author_uid: str = ""
    posted_at: str = ""
    edited_at: str = ""
    collected_at: str = ""
    raw_sha256: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["fact_key"] = self.key()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CommunityFact":
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in (data or {}).items() if k in known})

    def key(self) -> str:
        """去重键: 同一条事实的多次出现视为同一事实。"""
        return "|".join([self.entity_type, str(self.entity_id), self.fact_type,
                        str(self.fact_value), str(self.thread_id),
                        str(self.post_id)])


def classify_source_level(thread_title: str, author: str, is_moderator: bool,
                           moderator_names: Optional[List[str]] = None) -> str:
    """按作者身份与资料性质判定来源等级。

    * 官方公告/官方发布账号 -> A
    * 版主团测试资料 -> B
    * 普通玩家 -> C
    * 作者身份不明 -> UNKNOWN
    """
    mods = set(moderator_names or [])
    title = str(thread_title or "")
    name = str(author or "")
    official_words = ("\u516c\u544a", "\u901f\u9012", "\u7206\u6599", "\u5b98\u5ba3", "\u66f4\u65b0",
                       "\u66f4\u65b0\u901f\u9012", "\u5b98\u65b9")
    moderator = bool(is_moderator) or (name in mods if name else False)
    if not name:
        return LEVEL_UNKNOWN
    if moderator and any(word in title for word in official_words):
        return LEVEL_A
    if moderator:
        return LEVEL_B
    if any(word in title for word in official_words):
        # 普通玩家发的"公告"不能当成官方公告
        return LEVEL_C
    return LEVEL_C


__all__ = ["LEVEL_A", "LEVEL_B", "LEVEL_C", "LEVEL_UNKNOWN", "LEVELS",
           "STATUS_VERIFIED", "STATUS_PENDING", "STATUS_CONFLICT", "STATUSES",
           "REQUIRED_FACT_FIELDS", "NUMERIC_CONTEXT", "CommunityFact",
           "classify_source_level", "now_iso"]
