"""ROCKY AI 数据模型。

设计原则:
    1. 字段名一律沿用明曦源文件中的原始名称, 不做语义改写或翻译。
    2. 未在模型中显式声明的属性一律进入 extra 字典, 保证不丢数据。
    3. 模型只做结构承载与类型标注, 不做任何游戏规则推断。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Attribute:
    """XML 属性/字段的通用描述。"""

    name: str
    kind: str = "attribute"          # attribute | element | text
    value_type: str = "unknown"      # string | int | float | bool | json | unknown
    observed_in_rows: int = 0
    sample_values: list = field(default_factory=list)


@dataclass
class RowSchema:
    """某一类行元素的结构描述(由实际数据统计得出)。"""

    element: str
    count: int = 0
    attributes: list = field(default_factory=list)      # 行元素自身的属性名
    children: list = field(default_factory=list)        # 子元素名
    child_attributes: dict = field(default_factory=dict)  # 子元素名 -> 其属性名列表
    has_text: bool = False


@dataclass
class Table:
    """一张以 name 属性标识的数据表。"""

    name: str
    root_tag: str
    row_schemas: dict = field(default_factory=dict)   # element -> RowSchema
    samples: list = field(default_factory=list)        # 每张表最多 5 条脱敏样本

    @property
    def row_count(self) -> int:
        return sum(s.count for s in self.row_schemas.values())


@dataclass
class GenericRow:
    """未做专门建模的行的通用载体(原始键名 + 脱敏值)。"""

    element: str
    values: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"element": self.element, "values": self.values}


__all__ = ["Attribute", "RowSchema", "Table", "GenericRow"]
