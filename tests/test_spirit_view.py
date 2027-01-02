"""V2.1.4 精灵重复 ID 安全访问与目录映射一致性测试。

覆盖任务书要求的 18 项 + 真实数据回归:
  唯一/重复精灵查询、重复单值抛异常、spirits[id] 与 .get(id) 抛异常、
  歧义 ID 仍存在、keys() 覆盖全部不同 ID、len() 计入歧义 ID、
  values()/items() 不静默处理歧义、static_spirit 三态、
  冲突字段 UNKNOWN 与 note 记录冲突取值、观测 HP/等级不被静态歧义覆盖、
  skill() 缺失返回 None、get_skill() 缺失抛 KeyError。
"""

import unittest
from pathlib import Path

from battle.catalog import AmbiguousRecordError, MingXiCatalog
from battle.recognizer import BattleRecognizer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_RAW = PROJECT_ROOT / "data" / "raw" / "AngelConfig.xml"

RECORDS = {
    "spirit_conf.SpiritDes": [
        {"id": "1", "name": "唯一精灵", "description": "d1", "mg": "10", "mk": "11",
         "mspeed": "2", "fy": "20", "wg": "21", "sd": "22", "sm": "23"},
        {"id": "2", "name": "等价精灵", "description": "d2", "mg": "30", "mk": "31",
         "mspeed": "3", "fy": "40", "wg": "41", "sd": "42", "sm": "43"},
        {"id": "2", "name": "等价精灵", "description": "d2", "mg": "30", "mk": "31",
         "mspeed": "3", "fy": "40", "wg": "41", "sd": "42", "sm": "43"},
        {"id": "3", "name": "冲突精灵A", "description": "描述甲", "mg": "50", "mk": "51",
         "mspeed": "5", "fy": "60", "wg": "61", "sd": "62", "sm": "63"},
        {"id": "3", "name": "冲突精灵B", "description": "描述乙", "mg": "70", "mk": "51",
         "mspeed": "5", "fy": "60", "wg": "61", "sd": "62", "sm": "63"},
    ],
    "spirit_conf.PropertyDes": [{"id": "2", "name": "火"}],
    "spiritSkill_conf.SpiritSkillDes": [
        {"id": "10", "name": "唯一技能", "description": "s", "property": "1",
         "power": "10", "ppMax": "5", "speed": "3", "attackType": "1", "damageType": "2"},
        {"id": "30", "name": "威力冲突", "description": "s", "property": "1",
         "power": "25", "ppMax": "10", "speed": "8", "attackType": "1", "damageType": "2"},
        {"id": "30", "name": "威力冲突", "description": "s", "property": "1",
         "power": "60", "ppMax": "10", "speed": "8", "attackType": "1", "damageType": "2"},
    ],
    "spiritSkill_conf.PropertyDes": [{"id": "1", "name": "睡眠"}],
    "spiritEquipment_conf.EquipmentDes": [
        {"id": "1", "name": "大葱", "level": "1", "type": "0"},
    ],
    "spiritEquipment_conf.PropertyDes": [{"id": "1", "name": "物攻"}],
    "ItemConfig.Item": [
        {"ID": "16842754", "Name": "小瓶HP药剂", "Price": "10"},
    ],
}


def build_state(catalog, spirits):
    observation = {
        "battle_id": "b", "phase": "combat", "round": 1, "source": "unit-test",
        "self": {"spirits": spirits},
        "enemy": {"spirits": []},
    }
    return BattleRecognizer(catalog).build(observation)


class SpiritViewTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS)

    def test_01_unique_spirit_lookup(self):
        records = self.catalog.get_spirits_by_id("1")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "唯一精灵")
        self.assertEqual(self.catalog.get_spirit("1")["name"], "唯一精灵")

    def test_02_duplicate_spirit_returns_all_records(self):
        records = self.catalog.get_spirits_by_id("3")
        self.assertEqual(len(records), 2)
        self.assertEqual([r["name"] for r in records], ["冲突精灵A", "冲突精灵B"])

    def test_03_duplicate_spirit_single_lookup_raises(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.get_spirit("3")

    def test_04_view_getitem_raises_for_duplicate(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.spirits["3"]

    def test_05_view_get_raises_for_duplicate(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.spirits.get("3")

    def test_06_ambiguous_id_still_present_in_view(self):
        self.assertIn("3", self.catalog.spirits)
        self.assertIn("1", self.catalog.spirits)
        self.assertNotIn("999", self.catalog.spirits)

    def test_07_keys_covers_all_distinct_ids(self):
        keys = list(self.catalog.spirits.keys())
        self.assertEqual(sorted(keys), ["1", "2", "3"])
        self.assertIn("3", keys)

    def test_08_len_includes_ambiguous_ids(self):
        self.assertEqual(len(self.catalog.spirits), 3)
        self.assertEqual(len(self.catalog.skills), 2)

    def test_09_values_and_items_do_not_silently_pick(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.spirits.values()
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.spirits.items()
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.skills.items()

    def test_09b_unambiguous_accessors_are_explicit(self):
        # id=2 虽然两条记录内容相同, 但记录数仍大于 1, 同样算重复 ID
        items = self.catalog.spirits.unambiguous_items()
        self.assertEqual(sorted(k for k, _ in items), ["1"])
        self.assertEqual(sorted(self.catalog.spirits.ambiguous_ids()), ["2", "3"])

    def test_09c_view_is_read_only(self):
        with self.assertRaises(TypeError):
            self.catalog.spirits["1"] = {"id": "1"}

    def test_10_view_is_mapping(self):
        from collections.abc import Mapping
        self.assertIsInstance(self.catalog.spirits, Mapping)
        self.assertIsInstance(self.catalog.skills, Mapping)
        self.assertIsInstance(self.catalog.equipment, Mapping)
        self.assertIsInstance(self.catalog.items, Mapping)

    def test_11_spirit_first_is_explicit(self):
        self.assertEqual(self.catalog.spirit_first("3")["name"], "冲突精灵A")

    def test_12_spirit_ambiguity_kept(self):
        info = self.catalog.spirit_ambiguity("3")
        self.assertIsNotNone(info)
        self.assertFalse(info["identical"])
        self.assertIn("mg", info["differing_fields"])
        self.assertIn("description", info["differing_fields"])


class StaticSpiritTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS)

    def test_13_unique_spirit_static_filled(self):
        state = build_state(self.catalog, [{"id": "1"}])
        spirit = state.side("self").spirits[0]
        self.assertEqual(spirit.name.value, "唯一精灵")
        self.assertEqual(spirit.raw_stats["mg"].value, "10")
        self.assertTrue(spirit.raw_stats["mspeed"].is_known)

    def test_14_identical_duplicates_treated_as_equivalent(self):
        state = build_state(self.catalog, [{"id": "2"}])
        spirit = state.side("self").spirits[0]
        self.assertEqual(spirit.name.value, "等价精灵")
        self.assertEqual(spirit.raw_stats["mg"].value, "30")
        self.assertIn("等价记录", spirit.spirit_id.note)
        self.assertIn("完全相同", spirit.spirit_id.note)
        self.assertIn("get_spirits_by_id", spirit.spirit_id.note)

    def test_15_conflicting_field_marked_unknown(self):
        state = build_state(self.catalog, [{"id": "3"}])
        spirit = state.side("self").spirits[0]
        self.assertFalse(spirit.name.is_known)
        self.assertFalse(spirit.raw_stats["mg"].is_known)
        self.assertIn("name", spirit.name.note)
        self.assertIn("mg", spirit.raw_stats["mg"].note)

    def test_16_consistent_fields_still_filled(self):
        state = build_state(self.catalog, [{"id": "3"}])
        spirit = state.side("self").spirits[0]
        self.assertTrue(spirit.raw_stats["mk"].is_known)
        self.assertEqual(spirit.raw_stats["mk"].value, "51")
        self.assertTrue(spirit.raw_stats["mspeed"].is_known)

    def test_17_conflict_values_written_into_note(self):
        state = build_state(self.catalog, [{"id": "3"}])
        spirit = state.side("self").spirits[0]
        self.assertIn("50", spirit.raw_stats["mg"].note)
        self.assertIn("70", spirit.raw_stats["mg"].note)
        self.assertIn("冲突精灵A", spirit.name.note)
        self.assertIn("冲突精灵B", spirit.name.note)
        self.assertIn("mg", spirit.spirit_id.note)
        self.assertIn("get_spirits_by_id", spirit.spirit_id.note)

    def test_18_observation_not_overridden_by_static_ambiguity(self):
        state = build_state(self.catalog, [{
            "id": "3", "level": 42, "hp": 77, "max_hp": 99, "pp": 5, "max_pp": 10,
            "status": "中毒", "buffs": ["力量强化"],
            "skills": [{"id": "30", "current_pp": 2}],
        }])
        spirit = state.side("self").spirits[0]
        self.assertEqual(spirit.spirit_id.value, "3")
        self.assertTrue(spirit.spirit_id.provenance.startswith("observation:"))
        self.assertEqual(spirit.level.value, 42)
        self.assertEqual(spirit.hp.value, 77)
        self.assertEqual(spirit.max_hp.value, 99)
        self.assertEqual(spirit.pp.value, 5)
        self.assertEqual(spirit.status.value, "中毒")
        self.assertEqual(spirit.buffs.value, ["力量强化"])
        skill = spirit.skills[0]
        self.assertEqual(skill.skill_id.value, "30")
        self.assertEqual(skill.current_pp.value, 2)
        # 静态冲突仍然保留在静态字段上
        self.assertFalse(skill.power.is_known)

    def test_19_ambiguity_note_survives_observation_override(self):
        state = build_state(self.catalog, [{"id": "3", "level": 42}])
        spirit = state.side("self").spirits[0]
        self.assertIsNotNone(spirit.spirit_id.note)
        self.assertIn("内容不同的记录", spirit.spirit_id.note)


class SkillApiCompatibilityTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS)

    def test_20_skill_missing_returns_none(self):
        self.assertIsNone(self.catalog.skill("999"))

    def test_21_get_skill_missing_raises_keyerror(self):
        with self.assertRaises(KeyError):
            self.catalog.get_skill("999")

    def test_22_both_raise_on_duplicate(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.skill("30")
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.get_skill("30")

    def test_23_unique_skill_behaves_same(self):
        self.assertEqual(self.catalog.skill("10")["name"], "唯一技能")
        self.assertEqual(self.catalog.get_skill("10")["name"], "唯一技能")


@unittest.skipUnless(REAL_RAW.is_file(), "需要 data/raw/AngelConfig.xml")
class RealDataRegressionTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from parser.angel_parser import parse_angel_config
        cls.catalog = MingXiCatalog(parse_angel_config(REAL_RAW)["typed_records"])

    def test_24_spirit_total_records(self):
        total = sum(len(v) for v in self.catalog.spirits_by_id.values())
        self.assertEqual(total, 6435)

    def test_25_spirit_distinct_ids(self):
        self.assertEqual(len(self.catalog.spirits_by_id), 6433)

    def test_26_spirit_duplicate_groups(self):
        self.assertEqual(len(self.catalog.spirit_duplicates), 2)
        self.assertEqual(sorted(self.catalog.spirit_duplicates), ["11627", "1712"])

    def test_27_skill_total_records(self):
        total = sum(len(v) for v in self.catalog.skills_by_id.values())
        self.assertEqual(total, 4077)

    def test_28_skill_duplicate_groups(self):
        self.assertEqual(len(self.catalog.skill_duplicates), 6)

    def test_29_real_duplicate_spirit_raises_on_view(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.spirits["1712"]
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.spirits.get("11627")

    def test_30_real_duplicate_spirit_is_equivalent(self):
        state = build_state(self.catalog, [{"id": "1712"}])
        spirit = state.side("self").spirits[0]
        self.assertIn("等价记录", spirit.spirit_id.note)
        self.assertTrue(spirit.name.is_known)

    def test_31_real_equipment_and_items_have_no_duplicates(self):
        self.assertEqual(len(self.catalog.equipment_duplicates), 0)
        self.assertEqual(len(self.catalog.item_duplicates), 0)


if __name__ == "__main__":
    unittest.main()
