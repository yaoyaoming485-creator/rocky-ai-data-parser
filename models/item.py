"""道具(ItemConfig)数据模型。

字段名与取值均照抄明曦 config/AngelConfig.xml 中的 ItemConfig/Items/Item。
本文件不对字段含义做任何推断。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from xmlvalue import child_values, element_attributes


ITEM_FIELDS = ("ID", "Name", "Price", "Desc", "Unique", "ExpireTime")


@dataclass
class Item:
    """一条道具记录。

    声明字段: ID / Name / Price / Desc / Unique / ExpireTime
    其余属性进入 extra, 避免数据丢失。
    """

    ID: Optional[str] = None
    Name: Optional[str] = None
    Price: Optional[str] = None
    Desc: Optional[str] = None
    Unique: Optional[str] = None
    ExpireTime: Optional[str] = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_element(cls, elem, transform=None) -> "Item":
        # 源文件中 Item 的字段是子元素(<ID>/<Name>/...), 属性形式作为兼容回退;
        # 子节点走递归转换, 嵌套结构不会被拍平成空字符串。
        # transform 传入时逐值脱敏(与通用行走同一套规则)。
        merged = element_attributes(elem, transform)
        merged.update(child_values(elem, transform))
        known = {k: merged.pop(k) for k in ITEM_FIELDS if k in merged}
        return cls(**known, extra=merged)

    def to_dict(self) -> dict:
        data = {k: getattr(self, k) for k in ITEM_FIELDS}
        data.update(self.extra)
        return data


__all__ = ["Item", "ITEM_FIELDS"]
