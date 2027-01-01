"""精灵(spirit_conf / SpiritDes)数据模型。

字段名照抄明曦 config/AngelConfig.xml 中 SpiritConfig/SpiritDes 的属性。
共观察到 39 个属性, 全部在此列出; 未列出的属性进入 extra。
不对任何字段做语义解释。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from xmlvalue import child_values, element_attributes


SPIRIT_FIELDS = (
    "id", "name", "description", "group", "state", "habitat", "height", "weight",
    "color", "iconSrc", "previewSrc", "getForm", "src", "mg", "mk", "mspeed",
    "fy", "wg", "sd", "sm", "evolution", "EvolutionFormID", "EvolutiontoIDs",
    "firstID", "propoLevel", "requireLevel", "condition", "reward", "sceneId",
    "catchrate", "ecatchrate", "atchrate", "features", "interest", "isInBook",
    "expType", "Mtype", "endTime", "startTime", "skinnum",
)


@dataclass
class Spirit:
    """一条精灵描述记录(属性型)。"""

    id: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    group: Optional[str] = None
    state: Optional[str] = None
    habitat: Optional[str] = None
    height: Optional[str] = None
    weight: Optional[str] = None
    color: Optional[str] = None
    iconSrc: Optional[str] = None
    previewSrc: Optional[str] = None
    getForm: Optional[str] = None
    src: Optional[str] = None
    mg: Optional[str] = None
    mk: Optional[str] = None
    mspeed: Optional[str] = None
    fy: Optional[str] = None
    wg: Optional[str] = None
    sd: Optional[str] = None
    sm: Optional[str] = None
    evolution: Optional[str] = None
    EvolutionFormID: Optional[str] = None
    EvolutiontoIDs: Optional[str] = None
    firstID: Optional[str] = None
    propoLevel: Optional[str] = None
    requireLevel: Optional[str] = None
    condition: Optional[str] = None
    reward: Optional[str] = None
    sceneId: Optional[str] = None
    catchrate: Optional[str] = None
    ecatchrate: Optional[str] = None
    atchrate: Optional[str] = None
    features: Optional[str] = None
    interest: Optional[str] = None
    isInBook: Optional[str] = None
    expType: Optional[str] = None
    Mtype: Optional[str] = None
    endTime: Optional[str] = None
    startTime: Optional[str] = None
    skinnum: Optional[str] = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_element(cls, elem, transform=None) -> "Spirit":
        attrs = element_attributes(elem, transform)
        known = {k: attrs.pop(k) for k in SPIRIT_FIELDS if k in attrs}
        extra = dict(attrs)
        extra.update(child_values(elem, transform))
        return cls(**known, extra=extra)

    def to_dict(self) -> dict:
        data = {k: getattr(self, k) for k in SPIRIT_FIELDS}
        data.update(self.extra)
        return data


@dataclass
class NamedId:
    """PropertyDes 这类二字段结构(id / name)的通用载体。"""

    id: Optional[str] = None
    name: Optional[str] = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_element(cls, elem, transform=None) -> "NamedId":
        attrs = element_attributes(elem, transform)
        known = {k: attrs.pop(k) for k in ("id", "name") if k in attrs}
        extra = dict(attrs)
        extra.update(child_values(elem, transform))
        return cls(**known, extra=extra)

    def to_dict(self) -> dict:
        data = {"id": self.id, "name": self.name}
        data.update(self.extra)
        return data


@dataclass
class SpiritSkin:
    """spiritSkinDes 记录。"""

    id: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    getForm: Optional[str] = None
    quality: Optional[str] = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_element(cls, elem, transform=None) -> "SpiritSkin":
        attrs = element_attributes(elem, transform)
        known = {k: attrs.pop(k) for k in ("id", "name", "description", "getForm", "quality") if k in attrs}
        extra = dict(attrs)
        extra.update(child_values(elem, transform))
        return cls(**known, extra=extra)

    def to_dict(self) -> dict:
        data = {k: getattr(self, k) for k in ("id", "name", "description", "getForm", "quality")}
        data.update(self.extra)
        return data


__all__ = ["Spirit", "SPIRIT_FIELDS", "NamedId", "SpiritSkin"]
