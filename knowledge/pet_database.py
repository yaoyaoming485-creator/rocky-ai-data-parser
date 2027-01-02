"""精灵知识库(V3.0 第一阶段)。

重点解决 V2.1.4 遗留问题: 客户端精灵记录没有任何字段指向 21 项属性表,
导致 spirit_id -> element_id 一直无法建立。

本模块的做法:
    * 用公开资料(洛克小册子 C 级)提供的"精灵编号 + 系别"建立映射;
    * 用 4399 宠物大全(C 级)的"名称 + 系别路径段"做交叉验证;
    * 用客户端自身的 21 项属性表(属性 id 与系别序号一一对应)做编号体系校验;
    * 任何无法唯一确认的映射保持 UNKNOWN, 不按名字/颜色猜属性。

另外: 客户端 SpiritDes 的 7 个未标注数值字段(mg/mk/mspeed/fy/wg/sd/sm)
可以通过公开资料的种族值逐个对齐来确认语义, 见 RAW_STAT_SEMANTICS。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

from knowledge.rule_evidence import Evidence, FieldValue, make_evidence

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTERNAL_DIR = os.path.join(ROOT, "data", "external")

#: 客户端 spirit_conf.PropertyDes 的 21 项属性(id -> 名称)。
#: 与洛克小册子的系别序号 sx=1..21 一一对应(已实测核对)。
ELEMENT_TABLE: Tuple[Tuple[str, str], ...] = (
    ("1", "普通"), ("2", "火"), ("3", "水"), ("4", "电"), ("5", "草"),
    ("6", "冰"), ("7", "武"), ("8", "毒"), ("9", "土"), ("10", "翼"),
    ("11", "萌"), ("12", "虫"), ("13", "石"), ("14", "幽灵"), ("15", "龙"),
    ("16", "恶魔"), ("17", "机械"), ("18", "光"), ("19", "神火"), ("20", "神草"),
    ("21", "神水"),
)

ELEMENT_ID_BY_NAME: Dict[str, str] = {name: eid for eid, name in ELEMENT_TABLE}
ELEMENT_NAME_BY_ID: Dict[str, str] = {eid: name for eid, name in ELEMENT_TABLE}

#: 4399 宠物大全 URL 路径里的系别拼音 -> 属性 id。
P4399_SEGMENT_TO_ELEMENT: Dict[str, str] = {
    "putongxi": "1", "huoxi": "2", "shuixi": "3", "dianxi": "4", "caoxi": "5",
    "bingxi": "6", "wuxi": "7", "duxi": "8", "tuxi": "9", "yixi": "10",
    "mengxi": "11", "chongxi": "12", "shixi": "13", "youxi": "14", "longxi": "15",
    "emoxi": "16", "jixiexi": "17", "guangxi": "18", "shenhuo": "19",
    "shencao": "20", "shenshui": "21",
}

#: 客户端 SpiritDes 的 7 个未标注数值字段 -> 公开资料的种族值字段。
#: mspeed 不在任何公开种族值表里, 保持 UNKNOWN。
RAW_STAT_SEMANTICS: Dict[str, str] = {
    "sm": "hp", "wg": "physical_attack", "fy": "physical_defense",
    "sd": "speed", "mg": "magic_attack", "mk": "magic_defense",
}

RAW_STAT_UNRESOLVED = ("mspeed",)

#: 公开资料种族值的字段名(与客户端原始字段的语义映射)。
STAT_LABELS = {"hp": "精力", "physical_attack": "物攻", "physical_defense": "物防",
               "speed": "速度", "magic_attack": "魔攻", "magic_defense": "魔防"}


def load_records(path: str) -> List[Dict[str, Any]]:
    """读 JSONL。"""
    rows: List[Dict[str, Any]] = []
    if not os.path.isfile(path):
        return rows
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


class PetDatabase:
    """精灵知识库: 公开资料 + 客户端静态数据。"""

    def __init__(self, external_dir: str = EXTERNAL_DIR):
        self.external_dir = external_dir
        self.records: List[Dict[str, Any]] = load_records(
            os.path.join(external_dir, "official_pets.jsonl"))
        self._by_id: Dict[str, List[Dict[str, Any]]] = {}
        self._by_name: Dict[str, List[Dict[str, Any]]] = {}
        for rec in self.records:
            if rec.get("entity_id"):
                self._by_id.setdefault(str(rec["entity_id"]), []).append(rec)
            if rec.get("name"):
                self._by_name.setdefault(str(rec["name"]).strip(), []).append(rec)

    # ---------- 查询 ----------
    def external_by_id(self, spirit_id: Any) -> List[Dict[str, Any]]:
        return list(self._by_id.get(str(spirit_id), []))

    def external_by_name(self, name: str) -> List[Dict[str, Any]]:
        return list(self._by_name.get(str(name).strip(), []))

    def _evidence_of(self, rec: Dict[str, Any]) -> List[Evidence]:
        """一条外部记录的**全部**来源证据(source + sources)。"""
        out: List[Evidence] = []
        primary = make_evidence(rec.get("source"))
        if primary is not None:
            out.append(primary)
        for extra in rec.get("sources", []) or []:
            ev = make_evidence(extra)
            if ev is not None:
                out.append(ev)
        return out

    def element_of(self, spirit_id: Any) -> FieldValue:
        """精灵编号 -> 属性 id 列表(带证据)。

        单属性精灵返回 [id]; 双属性精灵返回 [id1, id2] 并标注 dual=True;
        不同来源给出的系别集合不一致 -> 冲突, 值置 UNKNOWN 并保留全部候选。
        """
        sid = str(spirit_id)
        records = [r for r in self.external_by_id(sid) if r.get("element_ids")]
        if not records:
            return FieldValue.unknown("公开资料中没有精灵 {} 的系别记录".format(sid))
        sets: List[Tuple[str, ...]] = []
        evidence: List[Evidence] = []
        for rec in records:
            ids = tuple(sorted(str(i) for i in rec.get("element_ids", [])))
            if not ids:
                continue
            if ids not in sets:
                sets.append(ids)
            evidence.extend(self._evidence_of(rec))
        if not sets:
            return FieldValue.unknown("精灵 {} 的系别无法唯一确认".format(sid))
        if len(sets) > 1:
            return FieldValue(value=None, is_known=False, confidence=0.0, conflict=True,
                              reason="不同来源给出的系别集合不一致: {}".format(sets),
                              candidates=[list(s) for s in sets], evidence=evidence)
        ids = list(sets[0])
        fv = FieldValue(value=ids, is_known=True, confidence=0.7, conflict=False,
                        candidates=ids, evidence=evidence)
        fv.reason = "双属性" if len(ids) > 1 else "单属性"
        return fv

    def primary_element(self, spirit_id: Any) -> str:
        """主属性 id; 双属性或未知时返回 UNKNOWN(不猜主次)。"""
        fv = self.element_of(spirit_id)
        if not fv.is_known or not isinstance(fv.value, list) or len(fv.value) != 1:
            return "UNKNOWN"
        return str(fv.value[0])

    def element_name(self, spirit_id: Any) -> str:
        fv = self.element_of(spirit_id)
        if not fv.is_known or not isinstance(fv.value, list):
            return "UNKNOWN"
        return "/".join(ELEMENT_NAME_BY_ID.get(str(v), "UNKNOWN") for v in fv.value)

    def cross_check_by_name(self, spirit_name: str) -> FieldValue:
        """按名称交叉验证系别(4399 宠物大全)。"""
        segs: List[str] = []
        evidence: List[Evidence] = []
        for rec in self.external_by_name(spirit_name):
            seg = rec.get("element_segment")
            eid = P4399_SEGMENT_TO_ELEMENT.get(str(seg))
            if not eid:
                continue
            if eid not in segs:
                segs.append(eid)
            ev = make_evidence(rec.get("source"))
            if ev is not None:
                evidence.append(ev)
        if not segs:
            return FieldValue.unknown("公开资料中没有名称为 {} 的系别记录".format(spirit_name))
        if len(segs) > 1:
            return FieldValue(value=None, is_known=False, confidence=0.0, conflict=True,
                              reason="同名记录给出多个系别: {}".format(segs),
                              candidates=sorted(segs), evidence=evidence)
        return FieldValue(value=list(segs), is_known=True, confidence=0.55,
                          conflict=False, candidates=list(segs), evidence=evidence)

    def stats_fields(self, spirit_id: Any) -> Dict[str, FieldValue]:
        """种族值字段(带证据)。

        同一实体有多条外部记录时: 同值 -> 合并证据来源; 异值 -> 标记 conflict;
        没有证据 -> 显式 UNKNOWN。
        """
        out: Dict[str, FieldValue] = {}
        for rec in self.external_by_id(spirit_id):
            stats = rec.get("stats") or {}
            evs = self._evidence_of(rec)
            for key, value in stats.items():
                if value is None:
                    continue
                fv = out.get(key)
                if fv is None:
                    out[key] = FieldValue(value=value, is_known=True, confidence=0.7,
                                          conflict=False, candidates=[value],
                                          evidence=list(evs))
                    continue
                if value not in fv.candidates:
                    fv.candidates.append(value)
                    fv.value = None
                    fv.is_known = False
                    fv.conflict = True
                    fv.reason = "不同来源给出不同种族值: {}".format(fv.candidates)
                fv.evidence.extend(evs)
        for key in STAT_LABELS:
            out.setdefault(key, FieldValue.unknown("公开资料没有给出该种族值"))
        return out

    def stats_of(self, spirit_id: Any) -> Dict[str, Any]:
        """公开资料给出的种族值(只含无冲突的字段)。"""
        fields = self.stats_fields(spirit_id)
        return {k: fv.value for k, fv in fields.items() if fv.is_known}

    def element_coverage(self) -> Dict[str, Any]:
        """统计公开资料对精灵编号的属性覆盖情况。"""
        known = unknown = conflict = 0
        for sid in self._by_id:
            fv = self.element_of(sid)
            if fv.conflict:
                conflict += 1
            elif fv.is_known:
                known += 1
            else:
                unknown += 1
        return {"spirits_with_external_records": len(self._by_id),
                "element_known": known, "element_unknown": unknown,
                "element_conflict": conflict}

    def stat_semantics_report(self, client_rows: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        """用公开种族值校验客户端 7 个未标注字段的语义映射。

        client_rows: spirit_id -> 客户端 SpiritDes 记录(扁平的)。
        对每个字段统计"按假设语义对齐后数值完全相等"的精灵数量。
        """
        matched = {k: 0 for k in RAW_STAT_SEMANTICS}
        total = 0
        for sid, row in client_rows.items():
            fields = self.stats_fields(sid)
            stats = {k: fv.value for k, fv in fields.items() if fv.is_known}
            if not stats:
                continue
            total += 1
            for field, stat_name in RAW_STAT_SEMANTICS.items():
                client_value = row.get(field)
                external_value = stats.get(stat_name)
                if client_value is None or external_value is None:
                    continue
                if str(client_value) == str(external_value):
                    matched[field] += 1
        return {"spirits_compared": total,
                "matched_per_field": matched,
                "unresolved_fields": list(RAW_STAT_UNRESOLVED),
                "semantics": dict(RAW_STAT_SEMANTICS)}


__all__ = ["PetDatabase", "ELEMENT_TABLE", "ELEMENT_ID_BY_NAME", "ELEMENT_NAME_BY_ID",
           "P4399_SEGMENT_TO_ELEMENT", "RAW_STAT_SEMANTICS", "RAW_STAT_UNRESOLVED",
           "load_records"]
