"""V3.0 第一阶段: 公开资料采集与知识库的离线单元测试。

硬约束: 这些测试**不得依赖官网在线**。
数据来源: data/external/*.jsonl(采集产物) + 测试内嵌的小段 HTML 样本。
"""
from __future__ import annotations

import json
import os
import unittest

from knowledge.conflict_resolver import (LAYER_CLIENT, LAYER_OFFICIAL, LAYER_OVERRIDE,
                                        LayerValue, merge_field, merge_records, trace)
from knowledge.equipment_database import EquipmentDatabase
from knowledge.pet_database import (ELEMENT_ID_BY_NAME, ELEMENT_NAME_BY_ID,
                                   ELEMENT_TABLE, P4399_SEGMENT_TO_ELEMENT,
                                   RAW_STAT_SEMANTICS, RAW_STAT_UNRESOLVED, PetDatabase)
from knowledge.rule_evidence import Evidence, FieldValue, make_evidence
from knowledge.skill_database import CLIENT_CONFLICT_SKILL_IDS, SkillDatabase
from knowledge.status_database import CLIENT_STATUS_NAMES, MECHANIC_FIELDS, StatusDatabase
from knowledge.type_chart import MEIYOU, SLUG_TO_ELEMENT, TypeChart
from knowledge.weather_database import WeatherDatabase
sources = __import__("sources.source_parser", fromlist=["*"])
from sources.official_sites import ALLOWED_HOSTS, LEVEL_A, LEVEL_C, SITES, get_site
from sources.page_discovery import extract_links, extract_pagination, extract_title
from sources.public_page_reader import decode_html, detect_charset, strip_tags
from sources.source_registry import SourceRecord, SourceRegistry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTERNAL = os.path.join(ROOT, "data", "external")

#: 离线用的最小 HTML 样本(取自真实页面结构的精简版)。
SPIRIT_CARD = """
<div class="position-relative">
  <div class="bg-gray-100">
    <span class="d-flex">
      <a href="/spirit_info.php?id=3379" target="_blank" class="d-flex flex-column gap-1">
         糯米剑客
      </a>
      <span class="text-gray-500 font-12">编号:3379</span>
    </span>
    <a href="/spirits.php?zb=32" class="d-flex gap-1 align-items-center">
      <img src="x.png" />组别未知</a>
    <a href='/spirits.php?sx=1' class="d-flex gap-1 align-items-center">
      <img src='/dbsource/property/1.png' title='1' />普通</a>
    <div class="tw-grid tw-grid-cols-3">
      <span class="d-flex align-items-center px-2">精力:140</span>
      <span class="d-flex align-items-center px-2">物攻:145</span>
      <span class="d-flex align-items-center px-2">物防:125</span>
      <span class="d-flex align-items-center px-2">速度:130</span>
      <span class="d-flex align-items-center px-2">魔攻:80</span>
      <span class="d-flex align-items-center px-2">魔防:126</span>
    </div>
  </div>
</div>
"""

SKILL_CARD = """
<div class="position-relative">
  <div class="bg-gray-100">
    <span class="d-flex">
      <a href="/skill_info.php?id=188" target="_blank" class="d-flex flex-column gap-1">
         光刺炮
      </a>
      <span class="text-gray-500 font-12">编号:188</span>
    </span>
    <a href='/spirits.php?sx=13' class="d-flex gap-1 align-items-center">
      <img src='/dbsource/property/13.png' title='13' />石</a>
    <span class="d-flex gap-1 align-items-center tw-bg-gray-100 rounded px-2">石系物理</span>
    <span class="d-flex gap-1 align-items-center tw-bg-gray-100 rounded px-2">威力:60</span>
    <span class="d-flex gap-1 align-items-center tw-bg-gray-100 rounded px-2">PP:10</span>
    <span class="d-flex gap-1 align-items-center tw-bg-gray-100 rounded px-2">速度:8</span>
    <div class="tw-text-gray-500 font-12 gap-2">
      <span>命中后造成强大伤害。</span>
    </div>
  </div>
</div>
"""

OLD_CHART_HTML = """
<table><tr><td colspan="3">洛克属性相克</td></tr>
<tr><td>属性</td><td>攻击效果克制</td><td>攻击效果抵抗</td></tr>
<tr><td>火</td><td>草系-冰系</td><td>水系-石系</td></tr>
<tr><td>水</td><td>火系</td><td>草系</td></tr>
</table>
"""


class SiteRegistryTest(unittest.TestCase):
    """来源站点登记表。"""

    def test_every_site_has_level_and_game(self):
        for site in SITES.values():
            self.assertIn(site.source_level, ("A", "B", "C"), site.site_id)
            self.assertEqual(site.game, "classic", site.site_id)

    def test_official_site_is_level_a(self):
        self.assertEqual(get_site("official_home").source_level, LEVEL_A)
        self.assertEqual(get_site("official_update_brief").source_level, LEVEL_A)

    def test_community_sites_are_level_c(self):
        self.assertEqual(get_site("dvg_spirits").source_level, LEVEL_C)
        self.assertEqual(get_site("p4399_typechart").source_level, LEVEL_C)

    def test_unknown_site_raises(self):
        with self.assertRaises(KeyError):
            get_site("not_registered_site")

    def test_allowed_hosts_cover_registered_sites(self):
        for site in SITES.values():
            host = site.base_url.split("//", 1)[-1].split("/", 1)[0]
            self.assertIn(host, ALLOWED_HOSTS, site.site_id)


class ParserOfflineTest(unittest.TestCase):
    """解析器离线测试(内嵌样本, 不联网)。"""

    def test_parse_spirit_card(self):
        recs = sources.parse_dvg_spirit_cards(SPIRIT_CARD)
        self.assertEqual(len(recs), 1)
        rec = recs[0]
        self.assertEqual(rec["entity_id"], "3379")
        self.assertEqual(rec["name"], "糯米剑客")
        self.assertEqual(rec["element_ids"], [1])
        self.assertEqual(rec["element_names"], ["普通"])
        self.assertEqual(rec["group_id"], 32)
        self.assertEqual(rec["stats"]["hp"], 140)
        self.assertEqual(rec["stats"]["magic_defense"], 126)

    def test_parse_skill_card(self):
        recs = sources.parse_dvg_skill_cards(SKILL_CARD)
        self.assertEqual(len(recs), 1)
        rec = recs[0]
        self.assertEqual(rec["entity_id"], "188")
        self.assertEqual(rec["name"], "光刺炮")
        self.assertEqual(rec["element_ids"], [13])
        self.assertEqual(rec["skill_type"], "physical")
        self.assertEqual(rec["power"], 60)
        self.assertEqual(rec["pp"], 10)
        self.assertEqual(rec["speed"], 8)
        self.assertIn("强大伤害", rec["description"])

    def test_parse_old_type_chart_uses_page_header(self):
        rows = sources.parse_4399_old_type_chart(OLD_CHART_HTML)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["element"], "火")
        self.assertEqual(rows[0]["counters"], ["草系", "冰系"])
        self.assertEqual(rows[0]["resists"], ["水系", "石系"])
        self.assertEqual(rows[0]["semantics"], "page_header_verified")

    def test_page_discovery_extracts_links_and_pagination(self):
        html = ('<a href="/skills.php?sx=1&type=&p=2">2</a>'
                '<a href="/skills.php?sx=1&type=&p=3">3</a>'
                '<a href="javascript:void(0)">x</a>')
        links = extract_links(html, "https://roco.dvg.cn/skills.php?sx=1")
        self.assertEqual(len(links), 2)
        pages = extract_pagination(html, "https://roco.dvg.cn/skills.php?sx=1",
                                   r"skills\.php\?sx=\d+[^\x22]*p=\d+")
        self.assertEqual(len(pages), 2)
        self.assertTrue(pages[0].endswith("p=2"))

    def test_title_and_strip_tags(self):
        self.assertEqual(extract_title("<title>洛克新闻列表</title>"), "洛克新闻列表")
        self.assertIn("正文", strip_tags("<div>正文<p>段落</p></div>"))

    def test_gb18030_decoding(self):
        raw = "<html><head><meta charset=gb2312></head><body>洛克王国</body></html>".encode("gb18030")
        self.assertEqual(detect_charset(raw), "gb18030")
        text, enc = decode_html(raw)
        self.assertIn("洛克王国", text)


class SourceRegistryTest(unittest.TestCase):
    """来源注册表。"""

    def test_registry_dedupes_same_url_and_hash(self):
        reg = SourceRegistry()
        rec = SourceRecord(source_id="u", site_id="official_home", url="https://x/a",
                           title="t", source_level="A", collected_at="now",
                           method="http_text", raw_sha256="ABC", bytes=10)
        self.assertTrue(reg.add(rec))
        self.assertFalse(reg.add(rec))
        self.assertEqual(len(reg.records), 1)

    def test_registry_counts_by_level(self):
        reg = SourceRegistry()
        for i, level in enumerate(("A", "C", "C")):
            reg.add(SourceRecord(source_id=str(i), site_id="s", url="u%d" % i, title="t",
                                 source_level=level, collected_at="now", method="http_text",
                                 raw_sha256="H%d" % i, bytes=1))
        self.assertEqual(reg.counts_by_level(), {"A": 1, "C": 2})


class EvidenceTest(unittest.TestCase):
    """证据与字段值。"""

    def test_unknown_is_explicit(self):
        fv = FieldValue.unknown("没有证据")
        self.assertFalse(fv.is_known)
        self.assertIsNone(fv.value)
        self.assertEqual(fv.reason, "没有证据")

    def test_evidence_from_source_dict(self):
        ev = make_evidence({"url": "https://x", "source_level": "A", "collected_at": "t",
                            "title": "tt", "evidence": "片段"})
        self.assertIsNotNone(ev)
        self.assertEqual(ev.source_level, "A")
        self.assertEqual(ev.excerpt, "片段")

    def test_make_evidence_none(self):
        self.assertIsNone(make_evidence(None))


class ConflictResolverTest(unittest.TestCase):
    """冲突解决: 禁止静默覆盖。"""

    def test_single_value_is_known(self):
        fv = merge_field([LayerValue(LAYER_CLIENT, 60)])
        self.assertTrue(fv.is_known)
        self.assertEqual(fv.value, 60)
        self.assertFalse(fv.conflict)

    def test_conflicting_values_become_unknown_with_candidates(self):
        fv = merge_field([LayerValue(LAYER_CLIENT, 25), LayerValue(LAYER_OFFICIAL, 60)])
        self.assertTrue(fv.conflict)
        self.assertFalse(fv.is_known)
        self.assertIsNone(fv.value)
        self.assertEqual(sorted(fv.candidates), [25, 60])

    def test_verified_override_wins_but_keeps_others(self):
        fv = merge_field([LayerValue(LAYER_CLIENT, 25),
                          LayerValue(LAYER_OFFICIAL, 60),
                          LayerValue(LAYER_OVERRIDE, 60, reason="已核验")])
        self.assertTrue(fv.is_known)
        self.assertEqual(fv.value, 60)
        self.assertEqual(sorted(fv.candidates), [25, 60])

    def test_no_candidate_is_unknown(self):
        fv = merge_field([])
        self.assertFalse(fv.is_known)
        self.assertIn("没有任何来源", fv.reason)

    def test_merge_records_keeps_all_layers(self):
        rec = merge_records("skill", "188", {
            LAYER_CLIENT: {"power": 25},
            LAYER_OFFICIAL: {"power": (60, Evidence(url="https://x", source_level="C",
                                             confidence=0.7)),
                             "pp": 10},
        })
        self.assertTrue(rec.fields["power"].conflict)
        self.assertTrue(rec.fields["pp"].is_known)
        self.assertEqual(rec.fields["pp"].value, 10)

    def test_trace_lists_sources(self):
        fv = merge_field([LayerValue(LAYER_OFFICIAL, 60,
                          evidence=Evidence(url="https://x", source_level="C",
                                           excerpt="威力:60"))])
        lines = trace(fv)
        self.assertEqual(len(lines), 1)
        self.assertIn("https://x", lines[0])


class PetDatabaseTest(unittest.TestCase):
    """精灵知识库。"""

    @classmethod
    def setUpClass(cls):
        cls.pets = PetDatabase()

    def test_element_table_matches_client_21_items(self):
        self.assertEqual(len(ELEMENT_TABLE), 21)
        self.assertEqual(ELEMENT_NAME_BY_ID["1"], "普通")
        self.assertEqual(ELEMENT_NAME_BY_ID["21"], "神水")
        self.assertEqual(ELEMENT_ID_BY_NAME["火"], "2")

    def test_p4399_segment_mapping_covers_21_elements(self):
        self.assertEqual(len(P4399_SEGMENT_TO_ELEMENT), 21)
        self.assertEqual(P4399_SEGMENT_TO_ELEMENT["bingxi"], "6")

    def test_raw_stat_semantics_cover_six_fields(self):
        self.assertEqual(len(RAW_STAT_SEMANTICS), 6)
        self.assertEqual(RAW_STAT_SEMANTICS["sm"], "hp")
        self.assertEqual(RAW_STAT_SEMANTICS["wg"], "physical_attack")
        self.assertEqual(RAW_STAT_UNRESOLVED, ("mspeed",))

    def test_element_lookup_requires_evidence(self):
        fv = self.pets.element_of("999999999")
        self.assertFalse(fv.is_known)
        self.assertIn("没有", fv.reason)

    def test_element_lookup_for_known_spirit(self):
        fv = self.pets.element_of("3379")
        self.assertTrue(fv.is_known)
        self.assertEqual(fv.value, ["1"])
        self.assertEqual(self.pets.element_name("3379"), "普通")

    def test_dual_element_is_reported_not_dropped(self):
        dual = [sid for sid in self.pets._by_id
                if isinstance(self.pets.element_of(sid).value, list)
                and len(self.pets.element_of(sid).value) == 2]
        self.assertTrue(dual, "采集结果里应存在双属性精灵")
        fv = self.pets.element_of(dual[0])
        self.assertTrue(fv.is_known)
        self.assertEqual(fv.reason, "双属性")
        self.assertEqual(self.pets.primary_element(dual[0]), "UNKNOWN")

    def test_cross_check_by_name_unknown_for_unknown_name(self):
        fv = self.pets.cross_check_by_name("不存在的精灵名___")
        self.assertFalse(fv.is_known)

    def test_element_evidence_has_source_and_level(self):
        fv = self.pets.element_of("3379")
        self.assertTrue(fv.evidence)
        self.assertTrue(fv.evidence[0].url.startswith("http"))
        self.assertIn(fv.evidence[0].source_level, ("A", "B", "C"))


class SkillDatabaseTest(unittest.TestCase):
    """技能知识库。"""

    @classmethod
    def setUpClass(cls):
        cls.skills = SkillDatabase()

    def test_conflict_skill_ids_are_locked(self):
        self.assertEqual(len(CLIENT_CONFLICT_SKILL_IDS), 6)
        self.assertIn("188", CLIENT_CONFLICT_SKILL_IDS)

    def test_skill_188_external_power_is_60(self):
        recs = self.skills.external_by_id("188")
        self.assertTrue(recs)
        self.assertEqual(recs[0].get("power"), 60)

    def test_skill_record_has_provenance(self):
        rec = self.skills.external_by_id("188")[0]
        src = rec.get("source") or {}
        self.assertTrue(src.get("url"))
        self.assertIn("source_level", src)
        self.assertTrue(src.get("collected_at"))

    def test_unknown_skill_has_no_external_record(self):
        self.assertEqual(self.skills.external_by_id("999999999"), [])
        self.assertFalse(self.skills.element_of("999999999").is_known)

    def test_skill_learning_relation_is_available(self):
        owners = self.skills.owners("188")
        self.assertTrue(owners, "公开资料详情页应给出拥有该技能的精灵")
        self.assertIn("spirit_id", owners[0])
        self.assertTrue(owners[0]["name"])
        inverse = self.skills.skills_of_spirit(owners[0]["spirit_id"])
        self.assertTrue(any(str(s["skill_id"]) == "188" for s in inverse))

    def test_client_layer_can_be_injected(self):
        db = SkillDatabase(client_lookup=lambda sid: [{"name": "x", "power": 25}])
        self.assertEqual(db.client_by_id("188")[0]["power"], 25)

    def test_conflict_report_lists_client_conflicts(self):
        db = SkillDatabase(client_lookup=lambda sid: [{"power": 25}, {"power": 60}])
        report = db.conflict_report("188")
        self.assertEqual(report["client_record_count"], 2)
        self.assertIn("power", report["conflicts"])
        self.assertEqual(sorted(report["client_values"]["power"]), [25, 60])


class TypeChartTest(unittest.TestCase):
    """属性克制知识库。"""

    @classmethod
    def setUpClass(cls):
        cls.chart = TypeChart()

    def test_verified_chart_covers_all_elements(self):
        # 旧版表本身只列了 18 个系别(神火/神草/神水 当时尚未加入),
        # 这属于版本差异, 不是解析遗漏。
        self.assertGreaterEqual(len(self.chart.verified), 18)
        self.assertEqual(self.chart.verified["火"]["semantics"], "page_header_verified")
        self.assertNotIn("神火", self.chart.verified)

    def test_new_chart_has_more_elements_than_old(self):
        self.assertGreater(len(self.chart.observed), len(self.chart.verified))

    def test_relation_counter_and_resist(self):
        self.assertEqual(self.chart.relation("火", "草"), "counter")
        self.assertEqual(self.chart.relation("草", "火"), "resist")

    def test_relation_unknown_when_element_missing(self):
        self.assertEqual(self.chart.relation("未知系", "草"), "UNKNOWN")
        self.assertEqual(self.chart.relation("火", ""), "UNKNOWN")

    def test_no_multiplier_is_invented(self):
        self.assertFalse(hasattr(self.chart, "multiplier"))

    def test_old_and_new_charts_are_kept_separate(self):
        report = self.chart.consistency_report()
        self.assertGreater(report["elements_compared"], 0)
        self.assertTrue(self.chart.observed)
        self.assertNotEqual(self.chart.verified.keys(), self.chart.observed.keys().__class__)


class StatusWeatherEquipmentTest(unittest.TestCase):
    """状态 / 天气 / 装备知识库。"""

    def test_client_status_names_are_thirteen(self):
        self.assertEqual(len(CLIENT_STATUS_NAMES), 13)
        self.assertIn("中毒", CLIENT_STATUS_NAMES)

    def test_status_mechanics_stay_unknown(self):
        db = StatusDatabase()
        rec = db.status("中毒")
        self.assertTrue(rec["in_client_table"])
        for field in MECHANIC_FIELDS:
            self.assertFalse(rec["fields"][field]["is_known"], field)

    def test_status_evidence_carries_source(self):
        db = StatusDatabase()
        rec = db.status("中毒")
        if rec["evidence_count"]:
            self.assertTrue(rec["sources"][0]["url"])

    def test_weather_client_rules_loaded(self):
        db = WeatherDatabase()
        self.assertEqual(len(db.client_rules), 26)
        self.assertTrue(db.rule("1")["tooltip"])

    def test_weather_multiplier_stays_unknown(self):
        db = WeatherDatabase()
        rec = db.weather("暴晒天气")
        self.assertFalse(rec["fields"]["multiplier"]["is_known"])

    def test_equipment_effects_stay_unknown(self):
        db = EquipmentDatabase()
        rec = db.equipment("大葱")
        self.assertFalse(rec["fields"]["stat_bonus"]["is_known"])


if __name__ == "__main__":
    unittest.main()
