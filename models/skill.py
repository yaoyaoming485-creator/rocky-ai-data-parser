"""技能(spiritSkill_conf / SpiritSkillDes)与天赋(talentDes)数据模型。

字段名照抄明曦 config/AngelConfig.xml, 不做语义推断。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from xmlvalue import child_values, element_attributes


SKILL_FIELDS = (
    "id", "name", "description", "description2", "property", "src", "catchRate",
    "attackType", "damageType", "power", "ppMax", "speed", "superFormID", "superFormSrc",
)


@dataclass
class Skill:
    """一条技能描述记录。"""

    id: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    description2: Optional[str] = None
    property: Optional[str] = None
    src: Optional[str] = None
    catchRate: Optional[str] = None
    attackType: Optional[str] = None
    damageType: Optional[str] = None
    power: Optional[str] = None
    ppMax: Optional[str] = None
    speed: Optional[str] = None
    superFormID: Optional[str] = None
    superFormSrc: Optional[str] = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_element(cls, elem, transform=None) -> "Skill":
        attrs = element_attributes(elem, transform)
        known = {k: attrs.pop(k) for k in SKILL_FIELDS if k in attrs}
        extra = dict(attrs)
        extra.update(child_values(elem, transform))
        return cls(**known, extra=extra)

    def to_dict(self) -> dict:
        data = {k: getattr(self, k) for k in SKILL_FIELDS}
        data.update(self.extra)
        return data


@dataclass
class Talent:
    """talentDes 记录。"""

    id: Optional[str] = None
    name: Optional[str] = None
    des: Optional[str] = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_element(cls, elem, transform=None) -> "Talent":
        attrs = element_attributes(elem, transform)
        known = {k: attrs.pop(k) for k in ("id", "name", "des") if k in attrs}
        extra = dict(attrs)
        extra.update(child_values(elem, transform))
        return cls(**known, extra=extra)

    def to_dict(self) -> dict:
        data = {"id": self.id, "name": self.name, "des": self.des}
        data.update(self.extra)
        return data


__all__ = ["Skill", "SKILL_FIELDS", "Talent"]
