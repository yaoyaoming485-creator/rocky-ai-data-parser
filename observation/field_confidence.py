"""观测字段的置信度与状态模型(V3.1)。

状态区分:
    observed   视觉识别得到, 用户尚未确认
    confirmed  用户确认
    inferred   由其它信息推断
    unknown    未知
    conflict   多次观测相互矛盾

规则:
    * 推断值不能覆盖用户确认值;
    * 新截图与旧截图冲突时不直接覆盖, 保留观测历史并标记冲突;
    * 低置信度字段不会被自动当成已确认事实。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from models.battle_state import UNKNOWN, Field

STATUS_OBSERVED = "observed"
STATUS_CONFIRMED = "confirmed"
STATUS_INFERRED = "inferred"
STATUS_UNKNOWN = "unknown"
STATUS_CONFLICT = "conflict"

ALL_STATUSES = (STATUS_OBSERVED, STATUS_CONFIRMED, STATUS_INFERRED,
                 STATUS_UNKNOWN, STATUS_CONFLICT)

#: 低于这个置信度的字段必须提示用户确认。
LOW_CONFIDENCE = 0.6


@dataclass
class ObservedField:
    """一个带状态与置信度的观测字段。"""

    value: Any = None
    status: str = STATUS_UNKNOWN
    confidence: float = 0.0
    confirmed_by_user: bool = False
    source: Dict[str, Any] = field(default_factory=dict)
    candidates: List[Dict[str, Any]] = field(default_factory=list)
    note: str = ""
    raw_text: str = ""
    conflict: bool = False
    conflict_values: List[Any] = field(default_factory=list)
    history: List[Dict[str, Any]] = field(default_factory=list)

    # ---------- 构造 ----------
    @classmethod
    def unknown(cls, note: str = "", source: Optional[Dict[str, Any]] = None) -> "ObservedField":
        return cls(value=None, status=STATUS_UNKNOWN, confidence=0.0, note=note,
                   source=dict(source or {}))

    @classmethod
    def observed(cls, value: Any, confidence: float, source: Optional[Dict[str, Any]] = None,
                 raw_text: str = "", candidates: Optional[List[Dict[str, Any]]] = None,
                 note: str = "") -> "ObservedField":
        return cls(value=value, status=STATUS_OBSERVED, confidence=float(confidence),
                   source=dict(source or {}), raw_text=raw_text,
                   candidates=list(candidates or []), note=note)

    @classmethod
    def confirmed(cls, value: Any, source: Optional[Dict[str, Any]] = None,
                  note: str = "") -> "ObservedField":
        return cls(value=value, status=STATUS_CONFIRMED, confidence=1.0,
                   confirmed_by_user=True, source=dict(source or {}), note=note)

    @classmethod
    def inferred(cls, value: Any, confidence: float,
                 source: Optional[Dict[str, Any]] = None, note: str = "") -> "ObservedField":
        return cls(value=value, status=STATUS_INFERRED, confidence=float(confidence),
                   source=dict(source or {}), note=note)

    # ---------- 属性 ----------
    def is_known(self) -> bool:
        return self.status != STATUS_UNKNOWN and self.value is not None

    def needs_user_confirmation(self) -> bool:
        """是否需要用户确认(未确认且置信度不足)。"""
        if self.status == STATUS_CONFLICT:
            return True
        if self.status == STATUS_CONFIRMED:
            return False
        if not self.is_known():
            return True
        return self.confidence < LOW_CONFIDENCE

    # ---------- 用户操作 ----------
    def confirm(self, value: Any = None) -> "ObservedField":
        """用户确认(或修改)取值。确认值优先, 不会被后续观测覆盖。"""
        if value is None and self.value is not None:
            value = self.value
        self.history.append(self._snapshot("before_confirm"))
        self.value = value
        self.status = STATUS_CONFIRMED
        self.confirmed_by_user = True
        self.confidence = 1.0
        self.conflict = False
        self.conflict_values = []
        return self

    def clear(self, note: str = "用户清空") -> "ObservedField":
        """用户标记为未知。"""
        self.history.append(self._snapshot("before_clear"))
        self.value = None
        self.status = STATUS_UNKNOWN
        self.confidence = 0.0
        self.confirmed_by_user = False
        self.note = note
        return self

    # ---------- 合并 ----------
    def merge(self, other: "ObservedField") -> "ObservedField":
        """把一次新观测合并进本字段。

        * 用户确认值优先, 不被覆盖;
        * 同值 -> 取置信度更高的一方, 新观测若已确认则升级为 confirmed;
        * 异值 -> 标 conflict, 值置 UNKNOWN, 保留全部候选与历史。
        """
        if other is None:
            return self
        if not other.is_known():
            self.history.append(other._snapshot("observed_unknown"))
            return self
        if self.value is None and not self.is_known():
            self.history.append(self._snapshot("before_merge"))
            self.value = other.value
            self.status = other.status
            self.confidence = other.confidence
            self.confirmed_by_user = other.confirmed_by_user
            self.source = dict(other.source)
            self.candidates = list(other.candidates)
            self.raw_text = other.raw_text
            return self
        if self.confirmed_by_user:
            # 用户确认值优先: 只记录历史与冲突, 不改值
            self.history.append(other._snapshot("conflict_with_confirmed"))
            if not _same(self.value, other.value):
                self.conflict = True
                self.conflict_values = [self.value, other.value]
                self.note = "用户确认值与新观测不一致, 已保留用户确认值并记录冲突"
            return self
        if _same(self.value, other.value):
            self.history.append(other._snapshot("same_value"))
            if other.confirmed_by_user:
                self.status = STATUS_CONFIRMED
                self.confirmed_by_user = True
                self.confidence = 1.0
            elif other.confidence > self.confidence:
                self.confidence = other.confidence
                self.source = dict(other.source)
            return self
        # 异值 -> 冲突
        self.history.append(self._snapshot("before_conflict"))
        self.history.append(other._snapshot("conflicting"))
        self.status = STATUS_CONFLICT
        self.conflict = True
        self.conflict_values = [self.value, other.value]
        self.candidates = list(self.candidates) + list(other.candidates)
        self.value = None
        self.confidence = 0.0
        self.note = "多次观测取值冲突, 保留全部候选, 需要人工确认"
        return self

    # ---------- 序列化 ----------
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ObservedField":
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in (data or {}).items() if k in known})

    def to_battle_field(self) -> Field:
        """转成现有 BattleState 的 Field(保持旧契约形状)。"""
        provenance = None
        if self.source.get("observation_id"):
            provenance = "observation:{}".format(self.source.get("observation_id"))
        elif self.source.get("type"):
            provenance = "{}:{}".format(self.source.get("type"),
                                        self.source.get("observation_id", ""))
        note = self.note or None
        return Field(value=self.value if self.value is not None else UNKNOWN,
                     provenance=provenance, note=note, status=self.status,
                     confidence=self.confidence,
                     confirmed_by_user=self.confirmed_by_user,
                     source=dict(self.source), candidates=list(self.candidates))

    @classmethod
    def from_battle_field(cls, fld: Field) -> "ObservedField":
        return cls(value=fld.value if fld.value != UNKNOWN else None,
                   status=fld.status, confidence=fld.confidence,
                   confirmed_by_user=fld.confirmed_by_user,
                   source=dict(fld.source or {}), candidates=list(fld.candidates),
                   note=fld.note or "")

    def _snapshot(self, reason: str) -> Dict[str, Any]:
        return {"reason": reason, "value": self.value, "status": self.status,
                "confidence": self.confidence, "confirmed_by_user": self.confirmed_by_user,
                "source": dict(self.source), "raw_text": self.raw_text,
                "at": self.source.get("observed_at", "")}


def _same(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    return str(a).strip() == str(b).strip()


__all__ = ["ObservedField", "STATUS_OBSERVED", "STATUS_CONFIRMED", "STATUS_INFERRED",
           "STATUS_UNKNOWN", "STATUS_CONFLICT", "ALL_STATUSES", "LOW_CONFIDENCE"]
