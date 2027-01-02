"""属性克制知识库(V3.0 第一阶段)。

来源与语义:
    * 4399 旧版属性相克表: 页面自带表头"属性 / 攻击效果克制 / 攻击效果抵抗",
      方向可确证 -> 作为主关系来源;
    * 4399 新版属性相克表: 每个系别一个 2 行 3 列表格(图片单元格),
      页面没有文字图例 -> 只按单元格如实记录, 方向标记为待验证;
    * 官方没有提供倍率 -> 本模块**不编造倍率**, 只记录克制/抵抗关系。

版本差异: 旧版与新版不一致时两边都保留, 由 consistency_report() 列出,
不判定谁是错误(任务书: 不同版本的数据差异不能直接判定为错误)。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from knowledge.pet_database import load_records

EXTERNAL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "data", "external")

#: 新版表图片文件名 -> 系别名。
SLUG_TO_ELEMENT = {
    "putong": "普通", "huo": "火", "shui": "水", "dian": "电", "cao": "草",
    "bing": "冰", "wu": "武", "du": "毒", "tu": "土", "yi": "翼",
    "meng": "萌", "chong": "虫", "shi": "石", "youling": "幽灵", "long": "龙",
    "emo": "恶魔", "jixie": "机械", "guang": "光", "shenhuo": "神火",
    "shencao": "神草", "shenshui": "神水",
}

MEIYOU = "meiyou"

#: 客户端属性表的 21 个系别(名称)。方向结论只覆盖其中旧版表有的 18 个。
ELEMENT_NAMES_21 = ("普通", "火", "水", "电", "草", "冰", "武", "毒", "土", "翼",
                   "萌", "虫", "石", "幽灵", "龙", "恶魔", "机械", "光",
                   "神火", "神草", "神水")


def _strip_suffix(name: str) -> str:
    """把"草系"这类写法统一成"草"。"""
    return name[:-1] if name.endswith("系") and len(name) > 1 else name


class TypeChart:
    """属性克制关系表。"""

    def __init__(self, external_dir: str = EXTERNAL_DIR):
        self.records: List[Dict[str, Any]] = load_records(
            os.path.join(external_dir, "official_type_relations.jsonl"))
        self.verified: Dict[str, Dict[str, Any]] = {}
        self.observed: Dict[str, Dict[str, Any]] = {}
        for rec in self.records:
            if rec.get("chart_version") == "old":
                self.verified[rec["element"]] = rec
            elif rec.get("chart_version") == "new":
                slug = rec["element"]
                self.observed[SLUG_TO_ELEMENT.get(slug, slug)] = rec

    # ---------- 关系查询 ----------
    def relation(self, attack_element: str, defense_element: str) -> str:
        """返回 "counter" / "resist" / "normal" / "UNKNOWN"。

        V3.0.1 边界规则:
            * 攻击属性不在旧版有效覆盖里 -> UNKNOWN;
            * 防御属性不在旧版有效覆盖里 -> UNKNOWN(神火/神草/神水 正是这种情况,
              旧版表只有 18 个系别, 不能当成"普通伤害");
            * 两个属性都在已覆盖集合里, 且没出现在克制/抵抗列表中 -> 才允许 normal。
        新版图片表没有文字图例, 仍然不参与方向判断。
        """
        if not attack_element or not defense_element:
            return "UNKNOWN"
        atk = _strip_suffix(attack_element)
        dfn = _strip_suffix(defense_element)
        row = self.verified.get(atk)
        if row is None:
            return "UNKNOWN"
        if dfn not in self.verified:
            return "UNKNOWN"
        counters = [_strip_suffix(x) for x in row.get("counters", [])]
        resists = [_strip_suffix(x) for x in row.get("resists", [])]
        if dfn in counters:
            return "counter"
        if dfn in resists:
            return "resist"
        return "normal"

    def covered_elements(self) -> List[str]:
        """旧版表实际覆盖的系别(可给方向结论的集合)。"""
        return sorted(self.verified.keys())

    def uncovered_elements(self) -> List[str]:
        """21 个系别里, 旧版表没有覆盖、方向结论必须 UNKNOWN 的那些。"""
        covered = set(self.verified.keys())
        return [name for name in ELEMENT_NAMES_21 if name not in covered]

    def counters_of(self, element: str) -> List[str]:
        row = self.verified.get(_strip_suffix(element))
        return [_strip_suffix(x) for x in row.get("counters", [])] if row else []

    def resists_of(self, element: str) -> List[str]:
        row = self.verified.get(_strip_suffix(element))
        return [_strip_suffix(x) for x in row.get("resists", [])] if row else []

    def observed_cells(self, element: str) -> Dict[str, Any]:
        """新版表的原始单元格(图片 slug), 不做方向结论。"""
        row = self.observed.get(_strip_suffix(element))
        if row is None:
            return {}
        return {
            "row1_resist": [SLUG_TO_ELEMENT.get(s, s) for s in row.get("row1_resist", [])],
            "row1_counter": [SLUG_TO_ELEMENT.get(s, s) for s in row.get("row1_counter", [])],
            "row2_resist": [SLUG_TO_ELEMENT.get(s, s) for s in row.get("row2_resist", [])],
            "row2_counter": [SLUG_TO_ELEMENT.get(s, s) for s in row.get("row2_counter", [])],
            "semantics": row.get("semantics"),
        }

    def consistency_report(self) -> Dict[str, Any]:
        """比较旧版(表头可确证)与新版(第 1 行=攻击方视角)的关系。"""
        same_counter = same_resist = differ = 0
        differences: List[Dict[str, Any]] = []
        for element, row in self.verified.items():
            obs = self.observed.get(element)
            if obs is None:
                continue
            old_counter = {_strip_suffix(x) for x in row.get("counters", [])}
            old_resist = {_strip_suffix(x) for x in row.get("resists", [])}
            new_counter = {SLUG_TO_ELEMENT.get(s, s) for s in obs.get("row1_counter", [])}
            new_resist = {SLUG_TO_ELEMENT.get(s, s) for s in obs.get("row1_resist", [])}
            new_counter.discard(MEIYOU)
            new_resist.discard(MEIYOU)
            if old_counter == new_counter:
                same_counter += 1
            else:
                differ += 1
            if old_resist == new_resist:
                same_resist += 1
            differences.append({"element": element,
                                "old_counters": sorted(old_counter),
                                "new_counters": sorted(new_counter),
                                "old_resists": sorted(old_resist),
                                "new_resists": sorted(new_resist)})
        return {"elements_compared": len(differences),
                "counter_sets_identical": same_counter,
                "resist_sets_identical": same_resist,
                "counter_sets_differ": differ,
                "differences": differences}


__all__ = ["TypeChart", "SLUG_TO_ELEMENT", "MEIYOU", "ELEMENT_NAMES_21"]
