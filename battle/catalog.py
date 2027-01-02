"""明曦静态目录: 从已解析数据建立可查询索引。

V2.1.2 变更(重复 ID 不再被覆盖)
--------------------------------
真实数据里 spirit_conf/SpiritDes 有 6435 条记录但只有 6433 个不同 ID:
ID 1712 与 11627 各出现 2 次。原实现用 {id: record} 字典, 重复 ID 的记录会被
静默覆盖。现在:

    * 索引结构改为 id -> records[], **全部原始记录按源顺序保留**;
    * get_spirits_by_id(id) 返回该 ID 的全部记录;
    * get_spirit(id) 重复 ID 抛 AmbiguousRecordError(不存在抛 KeyError);
    * catalog.spirits 是**受控只读视图**(Mapping): 重复 ID 读取即抛歧义异常,
      keys()/__iter__ 覆盖全部不同 ID, 不存在任何静默取第一条的路径(V2.1.4);
    * spirit_first(id) 是显式的"取第一条"视图, 调用方需自行承担歧义;
    * spirit_ambiguity(id) 保留重复诊断能力;
    * duplicate_report() 输出重复诊断(数量 / ID / 是否完全相同 / 差异字段);
    * 建索引时用 logging 记录重复数量与 ID。

同一套索引也应用到技能 / 装备 / 道具表, 便于横向排查。
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from parser.angel_parser import parse_angel_config
from parser.combat_parser import parse_combat_config

LOGGER = logging.getLogger("rocky.catalog")

# SpiritDes 中原名保留的数值字段(V3.0.1 已用公开资料确证其中 6 个的语义,
# 见 knowledge/pet_database.py 的 RAW_STAT_SEMANTICS; mspeed 仍未定)
RAW_STAT_FIELDS = ("mg", "mk", "mspeed", "fy", "wg", "sd", "sm")


class AmbiguousRecordError(LookupError):
    """同一 ID 对应多条源记录时, 单值接口必须明确报歧义。"""

    def __init__(self, entity: str, record_id: str, count: int,
                 method: str = "get_spirits_by_id", detail: Optional[str] = None):
        self.entity = entity
        self.record_id = record_id
        self.count = count
        self.method = method
        self.detail = detail
        message = (f"{entity} id={record_id} 在源数据中有 {count} 条记录, "
                   f"单值接口不能静默选择; 请用 {method}() 取全部记录")
        if detail:
            message += f" ({detail})"
        super().__init__(message)


class SingleRecordView(Mapping):
    """只读单值视图: 存在重复记录的 ID, 任何取值路径都抛歧义异常, 不做静默选择。

    V2.1.4: 由 dict 子类改为 collections.abc.Mapping, 消除接口语义不一致
    (此前 id in view 为 True 而 id in view.keys() 为 False, 且 keys()/values()/items()
    只遍历底层字典, 会漏掉歧义 ID)。统一语义:

        * __iter__ / __len__ / keys(): 覆盖**全部不同 ID**(含歧义 ID), 不丢;
        * __contains__: 只判断 ID 是否存在, 不触发单值读取;
        * __getitem__ / get(): 歧义 ID 抛 AmbiguousRecordError, 不静默取第一条;
          不存在的 ID 按 Mapping 约定: __getitem__ 抛 KeyError, get() 返回默认值;
        * values() / items(): 存在歧义 ID 时整体抛 AmbiguousRecordError,
          既不静默丢弃, 也不偷偷返回第一条;
        * 视图只读, 调用方无法修改内部数据。

    需要全部原始记录时, 请使用 get_spirits_by_id() / get_skills_by_id()。
    """

    def __init__(self, by_id: Dict[str, List[Dict[str, Any]]],
                 ambiguous_ids, entity: str, method: str):
        self._by_id = by_id
        self._ambiguous = {str(x) for x in ambiguous_ids}
        self._entity = entity
        self._method = method

    # ---- Mapping 接口 ----
    def __getitem__(self, key):
        name = str(key)
        group = self._by_id.get(name)
        if group is None:
            raise KeyError(key)
        if name in self._ambiguous:
            raise AmbiguousRecordError(self._entity, name, len(group), self._method)
        return group[0]

    def __iter__(self):
        return iter(self._by_id)

    def __len__(self):
        return len(self._by_id)

    def __contains__(self, key) -> bool:
        # 歧义 ID 依然"存在", 让调用方走到取值处触发异常, 而不是误判为不存在
        return str(key) in self._by_id

    def get(self, key, default=None):
        name = str(key)
        group = self._by_id.get(name)
        if group is None:
            return default
        if name in self._ambiguous:
            raise AmbiguousRecordError(self._entity, name, len(group), self._method)
        return group[0]

    # ---- 批量接口: 歧义时显式失败 ----
    def values(self):
        self._raise_if_ambiguous("values()")
        return [group[0] for group in self._by_id.values()]

    def items(self):
        self._raise_if_ambiguous("items()")
        return [(key, group[0]) for key, group in self._by_id.items()]

    def unambiguous_items(self):
        """只含无歧义 ID 的 (key, record); 显式接口, 歧义 ID 不在这里被丢弃而不告知。"""
        return [(k, g[0]) for k, g in self._by_id.items() if k not in self._ambiguous]

    def unambiguous_values(self):
        """只含无歧义 ID 的记录列表。"""
        return [g[0] for k, g in self._by_id.items() if k not in self._ambiguous]

    def ambiguous_ids(self):
        """存在重复记录的 ID 列表。"""
        return sorted(self._ambiguous, key=_int_key)

    def _raise_if_ambiguous(self, where):
        if self._ambiguous:
            ids = ", ".join(self.ambiguous_ids())
            raise AmbiguousRecordError(
                self._entity, ids, len(self._ambiguous), self._method,
                detail=f"{where} 需要逐条单值记录, 但存在 {len(self._ambiguous)} 个歧义 ID")


def flatten_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """归一化记录形态(类型化模型是平铺字典, 通用行是 {element, values})。"""
    if isinstance(record, dict) and "values" in record and "element" in record:
        inner = record["values"]
        return inner if isinstance(inner, dict) else {}
    return record if isinstance(record, dict) else {}


def diff_fields(left: Dict[str, Any], right: Dict[str, Any]) -> List[str]:
    """返回两条记录取值不同的字段名(已排序)。"""
    keys = set(left) | set(right)
    return sorted(k for k in keys if left.get(k) != right.get(k))


def build_index(rows: List[Dict[str, Any]], key: str
                ) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, Dict[str, Any]]]:
    """建立 id -> records[] 索引, 并给出重复诊断。"""
    by_id: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        by_id.setdefault(str(row.get(key)), []).append(row)

    duplicates: Dict[str, Dict[str, Any]] = {}
    for record_id, group in by_id.items():
        if len(group) < 2:
            continue
        first = group[0]
        identical = all(g == first for g in group[1:])
        differing: List[str] = []
        if not identical:
            for other in group[1:]:
                for field in diff_fields(first, other):
                    if field not in differing:
                        differing.append(field)
        duplicates[record_id] = {
            "id": record_id,
            "count": len(group),
            "identical": identical,
            "differing_fields": differing,
            "records": group,
        }
    return by_id, duplicates


class MingXiCatalog:
    """静态目录(精灵/技能/装备/天气规则)。"""

    def __init__(self, records: Dict[str, List[Dict[str, Any]]],
                 combat: Optional[Dict[str, Any]] = None,
                 logger: Optional[logging.Logger] = None):
        self.records = records
        self.combat = combat or {}
        self.logger = logger or LOGGER

        def rows(key):
            return [flatten_record(r) for r in records.get(key, [])]

        spirit_rows = rows("spirit_conf.SpiritDes")
        self.spirits_by_id, self.spirit_duplicates = build_index(spirit_rows, "id")
        # V2.1.4: 与技能统一使用受控视图, 消除 catalog.spirits[id] 的静默取第一条路径
        self.spirits = SingleRecordView(self.spirits_by_id, self.spirit_duplicates,
                                        "精灵", "get_spirits_by_id")

        skill_rows = rows("spiritSkill_conf.SpiritSkillDes")
        self.skills_by_id, self.skill_duplicates = build_index(skill_rows, "id")
        # V2.1.3: 受控单值视图 —— 重复 ID 一律抛歧义异常, 不再静默取第一条
        self.skills = SingleRecordView(self.skills_by_id, self.skill_duplicates,
                                       "技能", "get_skills_by_id")

        equipment_rows = rows("spiritEquipment_conf.EquipmentDes")
        self.equipment_by_id, self.equipment_duplicates = build_index(equipment_rows, "id")
        # 当前无重复记录, 仍用受控视图, 避免将来出现重复时静默覆盖
        self.equipment = SingleRecordView(self.equipment_by_id, self.equipment_duplicates,
                                          "装备", "get_equipment_by_id")

        item_rows = rows("ItemConfig.Item")
        self.items_by_id, self.item_duplicates = build_index(item_rows, "ID")
        self.items = SingleRecordView(self.items_by_id, self.item_duplicates,
                                     "道具", "get_items_by_id")

        self.skins = rows("spirit_conf.spiritSkinDes")
        self.elements = {str(r.get("id")): r.get("name")
                         for r in rows("spirit_conf.PropertyDes")}
        self.spirit_groups = {str(r.get("id")): r.get("name")
                              for r in rows("spirit_conf.groupTypeDes")}
        self.skill_status = {str(r.get("id")): r.get("name")
                              for r in rows("spiritSkill_conf.PropertyDes")}
        self.talents = rows("spiritSkill_conf.talentDes")
        self.equipment_properties = {str(r.get("id")): r.get("name")
                                     for r in rows("spiritEquipment_conf.PropertyDes")}

        self.duplicate_ids = sorted(self.spirit_duplicates, key=_int_key)
        self._log_duplicates()

    # ---------- 日志 ----------
    def _log_duplicates(self) -> None:
        if not self.spirit_duplicates:
            return
        ids = ", ".join(self.duplicate_ids)
        self.logger.warning(
            "精灵索引存在重复 ID: %d 个 ID 共多出 %d 条记录 (ids=%s); "
            "已保留全部原始记录, 单值接口 get_spirit() 对这些 ID 会抛歧义异常",
            len(self.spirit_duplicates),
            sum(g["count"] - 1 for g in self.spirit_duplicates.values()),
            ids)
        for other_name, dup_map in (("技能", self.skill_duplicates),
                                    ("装备", self.equipment_duplicates),
                                    ("道具", self.item_duplicates)):
            if dup_map:
                self.logger.warning(
                    "%s索引存在重复 ID: %d 个 (ids=%s)",
                    other_name, len(dup_map), ", ".join(sorted(dup_map, key=_int_key)))

    # ---------- 精灵 ----------
    def get_spirits_by_id(self, spirit_id: Any) -> List[Dict[str, Any]]:
        """返回该 ID 的**全部**精灵记录(源顺序)。不存在则空列表。"""
        return list(self.spirits_by_id.get(str(spirit_id), []))

    def get_spirit(self, spirit_id: Any) -> Dict[str, Any]:
        """单值接口(兼容)。

        语义(V2.1.4 明确): ID 不存在抛 KeyError; ID 重复抛 AmbiguousRecordError。
        """
        group = self.spirits_by_id.get(str(spirit_id))
        if not group:
            raise KeyError(f"精灵 id={spirit_id} 不存在")
        if len(group) > 1:
            raise AmbiguousRecordError("精灵", str(spirit_id), len(group))
        return group[0]

    def spirit_first(self, spirit_id: Any) -> Optional[Dict[str, Any]]:
        """显式取第一条(调用方需自行处理歧义)。"""
        group = self.spirits_by_id.get(str(spirit_id))
        return group[0] if group else None

    def spirit_ambiguity(self, spirit_id: Any) -> Optional[Dict[str, Any]]:
        """返回该 ID 的重复诊断信息(非重复则 None)。"""
        return self.spirit_duplicates.get(str(spirit_id))

    def duplicate_report(self) -> Dict[str, Any]:
        """重复 ID 诊断报告(不改变任何记录)。"""
        def entity_report(dup_map: Dict[str, Any]) -> Dict[str, Any]:
            return {
                "duplicate_id_count": len(dup_map),
                "extra_record_count": sum(g["count"] - 1 for g in dup_map.values()),
                "identical_pair_count": sum(1 for g in dup_map.values() if g["identical"]),
                "differing_pair_count": sum(1 for g in dup_map.values() if not g["identical"]),
                "duplicates": [
                    {
                        "id": g["id"],
                        "count": g["count"],
                        "identical": g["identical"],
                        "differing_fields": g["differing_fields"],
                        "names": [r.get("name") for r in g["records"]],
                        "record_count": len(g["records"]),
                    }
                    for g in sorted(dup_map.values(), key=lambda g: _int_key(g["id"]))
                ],
            }

        spirit = entity_report(self.spirit_duplicates)
        return {
            "spirits": {
                "total_records": len(self.spirits_by_id) + sum(
                    g["count"] - 1 for g in self.spirit_duplicates.values()),
                "distinct_ids": len(self.spirits_by_id),
                **spirit,
            },
            "skills": entity_report(self.skill_duplicates),
            "equipment": entity_report(self.equipment_duplicates),
            "items": entity_report(self.item_duplicates),
        }

    # ---------- 其它查询 ----------
    def skill(self, skill_id: Any) -> Optional[Dict[str, Any]]:
        """单值接口(兼容名)。

        语义(V2.1.4 明确, 与 get_skill 有意保持差异):
            * ID 不存在 -> 返回 None(兼容行为, 调用方需判空);
            * ID 重复   -> 抛 AmbiguousRecordError, **不再静默取第一条**。
        """
        group = self.skills_by_id.get(str(skill_id))
        if not group:
            return None
        if len(group) > 1:
            raise AmbiguousRecordError("技能", str(skill_id), len(group),
                                      "get_skills_by_id")
        return group[0]

    def get_skills_by_id(self, skill_id: Any) -> List[Dict[str, Any]]:
        """返回该 ID 的**全部**技能记录(源顺序)。不存在则空列表。"""
        return list(self.skills_by_id.get(str(skill_id), []))

    def get_skill(self, skill_id: Any) -> Dict[str, Any]:
        """单值接口。

        语义(V2.1.4 明确, 与 skill 有意保持差异):
            * ID 不存在 -> 抛 KeyError;
            * ID 重复   -> 抛 AmbiguousRecordError。
        """
        group = self.skills_by_id.get(str(skill_id))
        if not group:
            raise KeyError(f"技能 id={skill_id} 不存在")
        if len(group) > 1:
            raise AmbiguousRecordError("技能", str(skill_id), len(group),
                                      "get_skills_by_id")
        return group[0]

    def skill_ambiguity(self, skill_id: Any) -> Optional[Dict[str, Any]]:
        """返回该 ID 的重复诊断信息(非重复则 None)。"""
        return self.skill_duplicates.get(str(skill_id))

    def get_equipment_by_id(self, equipment_id: Any) -> List[Dict[str, Any]]:
        """返回该 ID 的全部装备记录(源顺序)。"""
        return list(self.equipment_by_id.get(str(equipment_id), []))

    def get_items_by_id(self, item_id: Any) -> List[Dict[str, Any]]:
        """返回该 ID 的全部道具记录(源顺序)。"""
        return list(self.items_by_id.get(str(item_id), []))

    def skills_by_id_list(self, skill_id: Any) -> List[Dict[str, Any]]:
        """兼容别名, 等价于 get_skills_by_id。"""
        return self.get_skills_by_id(skill_id)

    def element_name(self, element_id: Any) -> Optional[str]:
        return self.elements.get(str(element_id))

    def status_name(self, status_id: Any) -> Optional[str]:
        return self.skill_status.get(str(status_id))

    def equipment_property_name(self, prop_id: Any) -> Optional[str]:
        return self.equipment_properties.get(str(prop_id))

    def weather_rules(self) -> List[Dict[str, Any]]:
        return list(self.combat.get("rules", []))

    def weather_rule(self, rule_id: Any) -> Optional[Dict[str, Any]]:
        for rule in self.weather_rules():
            if str(rule.get("id")) == str(rule_id):
                return rule
        return None

    def stats(self) -> Dict[str, Any]:
        return {
            "spirits": sum(len(v) for v in self.spirits_by_id.values()),
            "distinct_spirit_ids": len(self.spirits_by_id),
            "duplicate_spirit_ids": len(self.spirit_duplicates),
            "skills": sum(len(v) for v in self.skills_by_id.values()),
            "equipment": sum(len(v) for v in self.equipment_by_id.values()),
            "items": sum(len(v) for v in self.items_by_id.values()),
            "elements": len(self.elements),
            "skill_status_effects": len(self.skill_status),
            "equipment_properties": len(self.equipment_properties),
            "weather_rules": len(self.weather_rules()),
        }

    @classmethod
    def from_snapshot(cls, snapshot_dir: Path,
                      logger: Optional[logging.Logger] = None) -> "MingXiCatalog":
        snapshot_dir = Path(snapshot_dir)
        angel = parse_angel_config(snapshot_dir / "AngelConfig.xml")
        combat_path = snapshot_dir / "CombatConfig.xml"
        combat = parse_combat_config(combat_path) if combat_path.is_file() else {}
        return cls(angel["typed_records"], combat, logger=logger)


def _int_key(value: str):
    try:
        return (0, int(value))
    except (TypeError, ValueError):
        return (1, str(value))


__all__ = [
    "MingXiCatalog", "RAW_STAT_FIELDS", "AmbiguousRecordError",
    "SingleRecordView", "flatten_record", "build_index", "diff_fields",
]
