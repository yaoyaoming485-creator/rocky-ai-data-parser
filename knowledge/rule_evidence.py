"""证据与字段值模型(V3.0 第一阶段)。

每个知识字段都必须能回答:
    * 取值是什么;
    * 是否已知(UNKNOWN 必须显式);
    * 来自哪个来源、什么等级、什么时候采的;
    * 置信度多少;
    * 是否存在冲突, 冲突时的全部候选值是什么。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

UNKNOWN = "UNKNOWN"

LEVEL_ORDER = {"A": 3, "B": 2, "C": 1}


@dataclass
class Evidence:
    """一条证据(一个来源 + 一次观测)。"""

    url: str
    title: str = ""
    source_level: str = "C"
    collected_at: str = ""
    method: str = "http_text"
    game_version: str = UNKNOWN
    excerpt: str = ""
    confidence: float = 0.0
    layer: str = "external"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> Optional["Evidence"]:
        if not data:
            return None
        payload = dict(data)
        if "excerpt" not in payload and "evidence" in payload:
            payload["excerpt"] = payload.pop("evidence")
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in payload.items() if k in known})

    @property
    def level_weight(self) -> int:
        return LEVEL_ORDER.get(self.source_level, 0)


@dataclass
class FieldValue:
    """一个带证据的字段值。"""

    value: Any = None
    is_known: bool = False
    confidence: float = 0.0
    conflict: bool = False
    reason: str = ""
    candidates: List[Any] = field(default_factory=list)
    evidence: List[Evidence] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "value": self.value,
            "is_known": self.is_known,
            "confidence": self.confidence,
            "conflict": self.conflict,
            "reason": self.reason,
            "candidates": self.candidates,
            "evidence": [e.to_dict() for e in self.evidence],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FieldValue":
        ev = [Evidence.from_dict(e) for e in data.get("evidence", [])]
        return cls(
            value=data.get("value"),
            is_known=bool(data.get("is_known", False)),
            confidence=float(data.get("confidence", 0.0)),
            conflict=bool(data.get("conflict", False)),
            reason=data.get("reason", ""),
            candidates=list(data.get("candidates", [])),
            evidence=[e for e in ev if e is not None],
        )

    @classmethod
    def unknown(cls, reason: str = "无证据") -> "FieldValue":
        """显式 UNKNOWN: 不是缺字段, 而是"已知地不知道"。"""
        return cls(value=None, is_known=False, confidence=0.0, conflict=False,
                   reason=reason, candidates=[], evidence=[])

    @property
    def source_levels(self) -> List[str]:
        return sorted({e.source_level for e in self.evidence}, reverse=True)


def make_evidence(source: Optional[Dict[str, Any]], layer: str = "external",
                   confidence: Optional[float] = None) -> Optional[Evidence]:
    """把采集记录里的 source 字典转成 Evidence。"""
    if not source:
        return None
    ev = Evidence.from_dict(source)
    if ev is None:
        return None
    ev.layer = layer
    if confidence is not None:
        ev.confidence = confidence
    return ev


__all__ = ["Evidence", "FieldValue", "make_evidence", "UNKNOWN", "LEVEL_ORDER"]
