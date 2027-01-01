"""重复技能 ID 歧义处理(V2.1.3)测试。

覆盖审查要求的 8 项:
  唯一技能查询 / 重复技能返回全部 / 单值查询抛异常 / 不自动选中 /
  recognizer 标记 UNKNOWN / 观测 PP 保留 / 等价记录安全识别 / 记录总数不变
"""

import unittest
from pathlib import Path

from battle.catalog import AmbiguousRecordError, MingXiCatalog
from battle.recognizer import BattleRecognizer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_RAW = PROJECT_ROOT / "data" / "raw" / "AngelConfig.xml"

RECORDS = {
    "spirit_conf.SpiritDes": [{"id": "9", "name": "演示精灵", "mg": "10"}],
    "spirit_conf.PropertyDes": [{"id": "2", "name": "火"}],
    "spiritSkill_conf.SpiritSkillDes": [
        {"id": "1", "name": "唯一技能", "description": "d1", "property": "1",
         "power": "10", "ppMax": "5", "speed": "3", "attackType": "1", "damageType": "2"},
        {"id": "2", "name": "等价技能", "description": "d2", "property": "1",
         "power": "20", "ppMax": "6", "speed": "4", "attackType": "1", "damageType": "2"},
        {"id": "2", "name": "等价技能", "description": "d2", "property": "1",
         "power": "20", "ppMax": "6", "speed": "4", "attackType": "1", "damageType": "2"},
        {"id": "3", "name": "威力冲突", "description": "d3", "property": "1",
         "power": "25", "ppMax": "10", "speed": "8", "attackType": "1", "damageType": "2"},
        {"id": "3", "name": "威力冲突", "description": "d3", "property": "1",
         "power": "60", "ppMax": "10", "speed": "8", "attackType": "1", "damageType": "2"},
        {"id": "4", "name": "描述冲突", "description": "描述甲", "property": "1",
         "power": "30", "ppMax": "10", "speed": "8", "attackType": "1", "damageType": "2"},
        {"id": "4", "name": "描述冲突", "description": "描述乙", "property": "1",
         "power": "30", "ppMax": "10", "speed": "8", "attackType": "1", "damageType": "2"},
    ],
    "spiritSkill_conf.PropertyDes": [{"id": "1", "name": "睡眠"}],
    "spiritEquipment_conf.EquipmentDes": [],
    "spiritEquipment_conf.PropertyDes": [],
    "ItemConfig.Item": [],
}


def build_state(catalog, skills):
    observation = {
        "battle_id": "b", "phase": "combat", "round": 1, "source": "unit-test",
        "self": {"spirits": [{"id": "9", "hp": 10, "max_hp": 10, "skills": skills}]},
        "enemy": {"spirits": []},
    }
    return BattleRecognizer(catalog).build(observation)


class SkillDuplicateQueryTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS)

    def test_unique_skill_lookup(self):
        self.assertEqual(len(self.catalog.get_skills_by_id("1")), 1)
        self.assertEqual(self.catalog.get_skill("1")["name"], "唯一技能")
        self.assertEqual(self.catalog.skill("1")["name"], "唯一技能")

    def test_duplicate_skill_returns_all_records(self):
        records = self.catalog.get_skills_by_id("3")
        self.assertEqual(len(records), 2)
        self.assertEqual([r["power"] for r in records], ["25", "60"])

    def test_duplicate_skill_single_lookup_raises(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.get_skill("3")
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.skill("3")

    def test_legacy_view_does_not_silently_pick(self):
        """catalog.skills[id] 与 .get() 都必须抛歧义异常。"""
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.skills["3"]
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.skills.get("3")
        self.assertIn("3", self.catalog.skills)   # 存在但歧义

    def test_legacy_view_keeps_unique_ids(self):
        self.assertEqual(self.catalog.skills["1"]["name"], "唯一技能")
        self.assertEqual(self.catalog.skills.get("1")["name"], "唯一技能")

    def test_skill_ambiguity_lookup(self):
        info = self.catalog.skill_ambiguity("3")
        self.assertIsNotNone(info)
        self.assertFalse(info["identical"])
        self.assertIn("power", info["differing_fields"])
        self.assertIsNone(self.catalog.skill_ambiguity("1"))

    def test_missing_skill(self):
        self.assertEqual(self.catalog.get_skills_by_id("999"), [])
        self.assertIsNone(self.catalog.skill("999"))
        with self.assertRaises(KeyError):
            self.catalog.get_skill("999")


class SkillDuplicateRecognizerTest(unittest.TestCase):

    def setUp(self):
        self.catalog = MingXiCatalog(RECORDS)

    def test_conflicting_field_marked_unknown(self):
        state = build_state(self.catalog, [{"id": "3", "current_pp": 4}])
        skill = state.side("self").spirits[0].skills[0]
        self.assertFalse(skill.power.is_known)
        self.assertEqual(skill.power.value, "UNKNOWN")
        self.assertIn("power", skill.power.note)
        self.assertIn("25", skill.power.note)
        self.assertIn("60", skill.power.note)

    def test_consistent_fields_still_observed(self):
        state = build_state(self.catalog, [{"id": "3", "current_pp": 4}])
        skill = state.side("self").spirits[0].skills[0]
        self.assertTrue(skill.name.is_known)
        self.assertEqual(skill.name.value, "威力冲突")
        self.assertTrue(skill.pp_max.is_known)
        self.assertEqual(skill.pp_max.value, "10")
        self.assertTrue(skill.speed.is_known)
        self.assertEqual(skill.speed.value, "8")

    def test_description_conflict_marked_unknown(self):
        state = build_state(self.catalog, [{"id": "4", "current_pp": 2}])
        skill = state.side("self").spirits[0].skills[0]
        self.assertFalse(skill.description.is_known)
        # note 里应写明冲突的取值本身, 而不是技能名
        self.assertIn("描述甲", skill.description.note)
        self.assertIn("描述乙", skill.description.note)
        self.assertTrue(skill.power.is_known)

    def test_observed_pp_is_preserved(self):
        state = build_state(self.catalog, [{"id": "3", "current_pp": 7}])
        skill = state.side("self").spirits[0].skills[0]
        self.assertTrue(skill.current_pp.is_known)
        self.assertEqual(skill.current_pp.value, 7)
        self.assertIn("observation:", skill.current_pp.provenance)

    def test_observed_skill_id_preserved(self):
        state = build_state(self.catalog, [{"id": "3", "current_pp": 7}])
        skill = state.side("self").spirits[0].skills[0]
        self.assertEqual(skill.skill_id.value, "3")
        self.assertIn("内容不同的记录", skill.skill_id.note)

    def test_identical_duplicates_treated_as_equivalent(self):
        state = build_state(self.catalog, [{"id": "2", "current_pp": 3}])
        skill = state.side("self").spirits[0].skills[0]
        self.assertTrue(skill.name.is_known)
        self.assertEqual(skill.name.value, "等价技能")
        self.assertTrue(skill.power.is_known)
        self.assertEqual(skill.power.value, "20")
        self.assertIn("等价记录", skill.skill_id.note)
        self.assertIn("2 条", skill.skill_id.note)

    def test_equivalent_records_keep_provenance(self):
        state = build_state(self.catalog, [{"id": "2", "current_pp": 3}])
        skill = state.side("self").spirits[0].skills[0]
        self.assertIn("spiritSkill_conf.SpiritSkillDes", skill.name.provenance)
        self.assertIn("get_skills_by_id", skill.skill_id.note)

    def test_unique_skill_unaffected(self):
        state = build_state(self.catalog, [{"id": "1", "current_pp": 2}])
        skill = state.side("self").spirits[0].skills[0]
        self.assertTrue(skill.power.is_known)
        self.assertEqual(skill.power.value, "10")
        self.assertIsNone(skill.skill_id.note)


@unittest.skipUnless(REAL_RAW.is_file(), "需要 data/raw/AngelConfig.xml")
class RealSkillDataTest(unittest.TestCase):
    """真实数据基线。"""

    @classmethod
    def setUpClass(cls):
        from parser.angel_parser import parse_angel_config
        cls.records = parse_angel_config(REAL_RAW)["typed_records"]
        cls.catalog = MingXiCatalog(cls.records)

    def test_total_skill_records_unchanged(self):
        total = sum(len(v) for v in self.catalog.skills_by_id.values())
        self.assertEqual(total, 4077)

    def test_distinct_skill_ids(self):
        self.assertEqual(len(self.catalog.skills_by_id), 4071)

    def test_duplicate_skill_ids(self):
        self.assertEqual(len(self.catalog.skill_duplicates), 6)

    def test_all_duplicate_records_accessible(self):
        for skill_id in ("188", "1317", "1335", "1356", "1358", "1579"):
            self.assertEqual(len(self.catalog.get_skills_by_id(skill_id)), 2)

    def test_real_conflicting_power_is_unknown(self):
        """真实数据: 188 的 power 为 25 与 60, 冲突字段必须标 UNKNOWN。"""
        state = BattleRecognizer(self.catalog).build({
            "source": "unit-test",
            "self": {"spirits": [{"id": "3262", "skills": [{"id": "188", "current_pp": 3}]}]},
            "enemy": {"spirits": []},
        })
        skill = state.side("self").spirits[0].skills[0]
        self.assertFalse(skill.power.is_known)
        self.assertIn("25", skill.power.note)
        self.assertIn("60", skill.power.note)
        self.assertTrue(skill.name.is_known)

    def test_real_identical_duplicate_is_equivalent(self):
        """真实数据: 1356 两条完全相同, 视为等价记录。"""
        state = BattleRecognizer(self.catalog).build({
            "source": "unit-test",
            "self": {"spirits": [{"id": "3262", "skills": [{"id": "1356", "current_pp": 3}]}]},
            "enemy": {"spirits": []},
        })
        skill = state.side("self").spirits[0].skills[0]
        self.assertIn("等价记录", skill.skill_id.note)
        self.assertTrue(skill.name.is_known)

    def test_real_skill_single_lookup_raises(self):
        with self.assertRaises(AmbiguousRecordError):
            self.catalog.get_skill("188")


if __name__ == "__main__":
    unittest.main()
