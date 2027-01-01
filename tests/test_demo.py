"""独立演示环境(battle_demo.py)测试。

要求: 不需要明曦客户端 / 登录 / 网络; 不修改原始数据文件。
"""

import json
import unittest
from pathlib import Path

import battle_demo
from battle.catalog import MingXiCatalog

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class DemoTest(unittest.TestCase):

    def test_synthetic_observation_is_labelled(self):
        self.assertEqual(battle_demo.SYNTHETIC_OBSERVATION["source"], "SYNTHETIC_DEMO")
        self.assertIn("SYNTHETIC", battle_demo.SYNTHETIC_TAG)

    def test_observation_has_both_sides_skills_pp_status_weather(self):
        obs = battle_demo.SYNTHETIC_OBSERVATION
        self.assertIn("self", obs)
        self.assertIn("enemy", obs)
        self.assertIsNotNone(obs.get("weather_id"))
        for side in ("self", "enemy"):
            for spirit in obs[side]["spirits"]:
                self.assertIn("skills", spirit)
                self.assertIn("status", spirit)
                for skill in spirit["skills"]:
                    self.assertIn("id", skill)

    def test_catalog_loads_without_client_or_network(self):
        catalog, source = battle_demo.load_catalog()
        self.assertIsInstance(catalog, MingXiCatalog)
        self.assertTrue(source)
        self.assertGreater(catalog.stats()["spirits"], 0)

    def test_demo_builds_brief_with_required_sections(self):
        catalog, _ = battle_demo.load_catalog()
        from battle.analyst import tactical_brief
        from battle.recommender import recommend_groups
        from battle.recognizer import BattleRecognizer
        state = BattleRecognizer(catalog).build(battle_demo.SYNTHETIC_OBSERVATION)
        grouped = recommend_groups(state, catalog)
        brief = tactical_brief(state, catalog, grouped["options"])
        for key in ("state_summary", "unknowns", "availability", "options",
                    "global_caveats", "top_option", "message"):
            self.assertIn(key, brief)
        self.assertEqual(len(brief["state_summary"]["sides"]), 2)

    def test_demo_does_not_modify_source_files(self):
        from integrity import sha256_file
        raw = PROJECT_ROOT / "data" / "raw"
        if not raw.is_dir():
            self.skipTest("没有 data/raw")
        before = {p: sha256_file(p) for p in raw.iterdir() if p.is_file()}
        battle_demo.load_catalog()
        after = {p: sha256_file(p) for p in raw.iterdir() if p.is_file()}
        self.assertEqual(before, after)

    def test_fallback_catalog_available(self):
        catalog = MingXiCatalog(battle_demo.FALLBACK_RECORDS, battle_demo.FALLBACK_COMBAT)
        self.assertGreater(catalog.stats()["spirits"], 0)
        self.assertGreater(catalog.stats()["skills"], 0)

    def test_demo_json_is_serialisable(self):
        catalog, _ = battle_demo.load_catalog()
        from battle.analyst import tactical_brief
        from battle.recommender import recommend_groups
        from battle.recognizer import BattleRecognizer
        state = BattleRecognizer(catalog).build(battle_demo.SYNTHETIC_OBSERVATION)
        grouped = recommend_groups(state, catalog)
        brief = tactical_brief(state, catalog, grouped["options"])
        brief["observation_source"] = battle_demo.SYNTHETIC_TAG
        json.dumps(brief, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
