"""战斗环境规则(CombatConfig.xml / Weathers/Weather)数据模型。

只承载源文件中真实存在的字段:
    id       规则编号
    tooltip  源文件中的中文描述(原文照录, 不改写、不补充)

本文件不生成任何源文件中没有的规则, 也不推断规则含义。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from xmlvalue import child_values, element_attributes


@dataclass
class CombatRule:
    """一条天气/环境规则。"""

    id: Optional[str] = None
    tooltip: Optional[str] = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_element(cls, elem, transform=None) -> "CombatRule":
        attrs = element_attributes(elem, transform)
        known = {k: attrs.pop(k) for k in ("id", "tooltip") if k in attrs}
        extra = dict(attrs)
        extra.update(child_values(elem, transform))
        return cls(**known, extra=extra)

    def to_dict(self) -> dict:
        data = {"id": self.id, "tooltip": self.tooltip}
        data.update(self.extra)
        return data


__all__ = ["CombatRule"]
