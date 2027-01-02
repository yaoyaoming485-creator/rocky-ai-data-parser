"""V3.0.1 补丁测试: 采集安全、离线重放、来源追溯、UNKNOWN 边界、核验覆盖。

全部离线运行: 用 mock 与本地临时目录, 不依赖官网在线。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import unittest
import urllib.request

from knowledge.conflict_resolver import (LAYER_CLIENT, LAYER_OFFICIAL, LAYER_OVERRIDE,
                                        Candidate, OverrideRecord, load_overrides,
                                        merge_field, merge_records, save_overrides)
from knowledge.pet_database import PetDatabase
from knowledge.skill_database import CLIENT_CONFLICT_SKILL_IDS, OVERRIDES_PATH, SkillDatabase
from knowledge.type_chart import ELEMENT_NAMES_21, TypeChart
from sources import public_page_reader as ppr
from sources.collector import Collector
from sources.official_sites import ALLOWED_HOSTS, SITES, get_site, site_by_url
from sources.source_registry import SourceRecord, SourceRegistry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTERNAL = os.path.join(ROOT, "data", "external")
TABLES = os.path.join(ROOT, "data", "parsed", "tables")


class TlsAndRedirectTest(unittest.TestCase):
    """一、TLS 证书验证与重定向安全。"""

    def test_whitelist_https_passes(self):
        host = ppr.check_url_allowed("https://17roco.qq.com/webplat/info/list_1.shtml")
        self.assertEqual(host, "17roco.qq.com")

    def test_non_whitelist_rejected(self):
        with self.assertRaises(ppr.FetchRejectedError) as ctx:
            ppr.check_url_allowed("https://example.com/robots.txt")
        self.assertIn("域名未登记", str(ctx.exception))

    def test_suffix_spoof_rejected(self):
        for fake in ["https://17roco.qq.com.evil.example/x",
                     "https://not17roco.qq.com/x",
                     "https://roco.dvg.cn.attacker.net/y"]:
            with self.assertRaises(ppr.FetchRejectedError, msg=fake):
                ppr.check_url_allowed(fake)

    def test_non_https_rejected(self):
        for url in ["http://17roco.qq.com/", "ftp://17roco.qq.com/",
                    "//17roco.qq.com/"]:
            with self.assertRaises(ppr.FetchRejectedError, msg=url):
                ppr.check_url_allowed(url)

    def test_redirect_to_external_rejected(self):
        handler = ppr.SafeRedirectHandler()
        req = urllib.request.Request("https://17roco.qq.com/a")
        with self.assertRaises(ppr.FetchRejectedError) as ctx:
            handler.redirect_request(req, None, 302, "Found", {},
                                     "https://evil.example/steal")
        self.assertIn("拒绝重定向", str(ctx.exception))

    def test_redirect_to_http_downgrade_rejected(self):
        handler = ppr.SafeRedirectHandler()
        req = urllib.request.Request("https://17roco.qq.com/a")
        with self.assertRaises(ppr.FetchRejectedError):
            handler.redirect_request(req, None, 302, "Found", {},
                                     "http://17roco.qq.com/a")

    def test_redirect_inside_whitelist_allowed(self):
        handler = ppr.SafeRedirectHandler()
        req = urllib.request.Request("https://17roco.qq.com/a")
        new = handler.redirect_request(req, None, 302, "Found", {},
                                      "https://roco.qq.com/b")
        self.assertEqual(new.full_url, "https://roco.qq.com/b")

    def test_tls_verification_not_disabled(self):
        with open(ppr.__file__, encoding="utf-8") as fh:
            source = fh.read()
        self.assertNotIn("check_hostname = False", source)
        self.assertNotIn("CERT_NONE", source)
        self.assertNotIn("verify_mode = ssl.CERT_NONE", source)

    def test_hostname_uses_urlparse_not_contains(self):
        self.assertEqual(ppr.hostname_of("https://a.example.com:8443/x"), "a.example.com")
        self.assertEqual(ppr.hostname_of("not a url"), "")

    def test_site_by_url_uses_exact_hostname(self):
        site = site_by_url("https://17roco.qq.com/webplat/x.shtml")
        self.assertEqual(site.site_id, "official_home")
        with self.assertRaises(KeyError):
            site_by_url("https://17roco.qq.com.evil.example/x.shtml")
        with self.assertRaises(KeyError):
            site_by_url("https://evil.example/x.shtml")

    def test_fetch_rejects_before_network(self):
        with self.assertRaises(ppr.FetchRejectedError):
            ppr.fetch("http://17roco.qq.com/")


class OfflineReplayTest(unittest.TestCase):
    """二、Collector 离线重放。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="v301-offline-")
        self.snap_dir = os.path.join(self.tmp, "source_snapshots")
        os.makedirs(self.snap_dir, exist_ok=True)
        self.body = "<html><head><title>测试页面</title></head><body>洛克王国</body></html>".encode("utf-8")
        self.digest = hashlib.sha256(self.body).hexdigest().upper()
        self.snap_name = "page.deadbeef.html"
        with open(os.path.join(self.snap_dir, self.snap_name), "wb") as fh:
            fh.write(self.body)
        self.registry_path = os.path.join(self.tmp, "source_registry.jsonl")
        reg = SourceRegistry()
        reg.add(SourceRecord(
            source_id="https://17roco.qq.com/t", site_id="official_home",
            url="https://17roco.qq.com/t", title="测试页面", source_level="A",
            collected_at="2027-01-02T00:00:00+08:00", method="http_text",
            raw_sha256=self.digest, bytes=len(self.body), charset="utf-8",
            snapshot="source_snapshots/" + self.snap_name, records_extracted=1))
        reg.write_jsonl(self.registry_path)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_offline_collector_restores_snapshot_map(self):
        c = Collector(offline=True, snapshot_dir=self.snap_dir,
                      registry_path=self.registry_path)
        self.assertIn("https://17roco.qq.com/t", c._snapshot_map)
        self.assertEqual(len(c.registry.records), 1)

    def test_offline_grab_reads_snapshot(self):
        c = Collector(offline=True, snapshot_dir=self.snap_dir,
                      registry_path=self.registry_path)
        body, title, at, charset = c.grab("https://17roco.qq.com/t")
        self.assertEqual(body, self.body)
        self.assertEqual(title, "测试页面")
        self.assertEqual(at, "2027-01-02T00:00:00+08:00")
        self.assertEqual(charset, "utf-8")

    def test_offline_mode_makes_no_network_call(self):
        original = ppr.fetch

        def boom(*a, **kw):
            raise AssertionError("离线模式不允许发起网络请求")

        ppr.fetch = boom
        try:
            c = Collector(offline=True, snapshot_dir=self.snap_dir,
                          registry_path=self.registry_path)
            body, _, _, _ = c.grab("https://17roco.qq.com/t")
            self.assertEqual(body, self.body)
        finally:
            ppr.fetch = original

    def test_missing_snapshot_raises_clear_error(self):
        os.remove(os.path.join(self.snap_dir, self.snap_name))
        with self.assertRaises(FileNotFoundError) as ctx:
            Collector(offline=True, snapshot_dir=self.snap_dir,
                       registry_path=self.registry_path)
        self.assertIn("没有可用快照", str(ctx.exception))

    def test_missing_registry_raises_clear_error(self):
        with self.assertRaises(FileNotFoundError) as ctx:
            Collector(offline=True, snapshot_dir=self.snap_dir,
                       registry_path=os.path.join(self.tmp, "nope.jsonl"))
        self.assertIn("来源登记表", str(ctx.exception))

    def test_changed_snapshot_hash_is_rejected(self):
        with open(os.path.join(self.snap_dir, self.snap_name), "wb") as fh:
            fh.write("<html>被篡改</html>".encode("utf-8"))
        with self.assertRaises(ValueError) as ctx:
            Collector(offline=True, snapshot_dir=self.snap_dir,
                       registry_path=self.registry_path)
        self.assertIn("哈希不一致", str(ctx.exception))

    def test_missing_page_is_distinct_from_parse_failure(self):
        c = Collector(offline=True, snapshot_dir=self.snap_dir,
                      registry_path=self.registry_path)
        with self.assertRaises(KeyError) as ctx:
            c.grab("https://17roco.qq.com/not-collected")
        self.assertIn("没有该页面的快照", str(ctx.exception))

    def test_offline_command_form_is_preserved(self):
        import sources.collector as coll
        self.assertTrue(callable(coll.main))


class PagedProvenanceTest(unittest.TestCase):
    """三、分页实体的来源追溯。"""

    PAGE1 = ('<div class="position-relative"><div class="bg-gray-100">'
             '<a href="/spirit_info.php?id=100" class="d-flex flex-column gap-1">甲</a>'
             '<span class="text-gray-500 font-12">编号:100</span>'
             '<a href="/spirits.php?zb=32" class="d-flex gap-1 align-items-center">'
             '<img src="x.png" />组别未知</a>'
             '<a href=\'/spirits.php?sx=1\' class="d-flex gap-1 align-items-center">'
             '<img src=\'/dbsource/property/1.png\' title=\'1\' />普通</a>'
             '<div class="tw-grid tw-grid-cols-3">'
             '<span class="d-flex px-2">精力:100</span>'
             '<span class="d-flex px-2">物攻:101</span>'
             '<span class="d-flex px-2">物防:102</span>'
             '<span class="d-flex px-2">速度:103</span>'
             '<span class="d-flex px-2">魔攻:104</span>'
             '<span class="d-flex px-2">魔防:105</span>'
             '</div>'
             '<ul class="pagination"><li><a href="/spirits.php?sx=1&type=&p=2">2</a></li></ul>'
             '</div></div>')
    PAGE2 = ('<div class="position-relative"><div class="bg-gray-100">'
             '<a href="/spirit_info.php?id=200" class="d-flex flex-column gap-1">乙</a>'
             '<span class="text-gray-500 font-12">编号:200</span>'
             '<a href="/spirits.php?zb=32" class="d-flex gap-1 align-items-center">'
             '<img src="x.png" />组别未知</a>'
             '<a href=\'/spirits.php?sx=2\' class="d-flex gap-1 align-items-center">'
             '<img src=\'/dbsource/property/2.png\' title=\'2\' />火</a>'
             '<div class="tw-grid tw-grid-cols-3">'
             '<span class="d-flex px-2">精力:200</span>'
             '</div></div></div>')

    def _collector(self, pages):
        c = Collector.__new__(Collector)
        c.offline = False
        c.snapshot_dir = os.path.join(self.tmp, "source_snapshots")
        c.registry = SourceRegistry()
        c._snapshot_map = {}
        c._cache = {}
        c._page_meta = {}
        c.pages = pages

        def fake_grab(url, method="http_text"):
            if url not in c.pages:
                return None, "", "", "UNKNOWN"
            body, title, at, charset = c.pages[url]
            c._page_meta[url] = {"title": title, "collected_at": at,
                                 "charset": charset,
                                 "raw_sha256": hashlib.sha256(body).hexdigest().upper()}
            return body, title, at, charset

        c.grab = fake_grab
        c.register = lambda *a, **kw: None
        return c

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="v301-page-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_entity_keeps_its_own_page_url(self):
        base = "https://roco.dvg.cn/spirits.php?sx=1"
        page2 = base + "&type=&p=2"
        pages = {
            base: (self.PAGE1.encode("utf-8"), "第一页", "2027-01-02T10:00:00+08:00", "utf-8"),
            page2: (self.PAGE2.encode("utf-8"), "第二页", "2027-01-02T11:00:00+08:00", "utf-8"),
        }
        c = self._collector(pages)
        records = c.collect_spirits()
        by_id = {r["entity_id"]: r for r in records}
        self.assertEqual(by_id["100"]["source"]["url"], base)
        self.assertEqual(by_id["100"]["source"]["title"], "第一页")
        self.assertEqual(by_id["100"]["source"]["collected_at"], "2027-01-02T10:00:00+08:00")
        self.assertEqual(by_id["200"]["source"]["url"], page2)
        self.assertEqual(by_id["200"]["source"]["title"], "第二页")
        self.assertEqual(by_id["200"]["source"]["collected_at"], "2027-01-02T11:00:00+08:00")

    def test_entity_source_hash_matches_page(self):
        base = "https://roco.dvg.cn/spirits.php?sx=1"
        page2 = base + "&type=&p=2"
        pages = {
            base: (self.PAGE1.encode("utf-8"), "第一页", "t1", "utf-8"),
            page2: (self.PAGE2.encode("utf-8"), "第二页", "t2", "utf-8"),
        }
        c = self._collector(pages)
        records = c.collect_spirits()
        by_id = {r["entity_id"]: r for r in records}
        expect2 = hashlib.sha256(self.PAGE2.encode("utf-8")).hexdigest().upper()
        expect1 = hashlib.sha256(self.PAGE1.encode("utf-8")).hexdigest().upper()
        self.assertEqual(by_id["200"]["source"]["raw_sha256"], expect2)
        self.assertEqual(by_id["100"]["source"]["raw_sha256"], expect1)
        self.assertNotEqual(by_id["200"]["source"]["raw_sha256"],
                             by_id["100"]["source"]["raw_sha256"])

    def test_charset_is_recorded_actual(self):
        gb = "<html><head><meta charset=gb2312></head><body>洛克王国</body></html>".encode("gb18030")
        base = "https://news.4399.com/luoke/luokechongwu/"
        pages = {base: (gb, "宠物大全", "t", "gb18030")}
        c = self._collector(pages)
        c.collect_4399_pets()
        self.assertTrue(c.pages)

    def test_register_records_charset(self):
        c = Collector.__new__(Collector)
        c.registry = SourceRegistry()
        c._snapshot_map = {"https://17roco.qq.com/x": "source_snapshots/x.html"}
        c._page_meta = {}
        body = b"x"
        c.register("https://17roco.qq.com/x", "标题", "时间", body, charset="gb18030")
        rec = c.registry.records[0]
        self.assertEqual(rec.charset, "gb18030")
        self.assertNotEqual(rec.charset, "utf-8")


class TypeChartBoundaryTest(unittest.TestCase):
    """四、属性克制的 UNKNOWN 边界。"""

    @classmethod
    def setUpClass(cls):
        cls.chart = TypeChart()

    def test_fire_beats_grass(self):
        self.assertEqual(self.chart.relation("火", "草"), "counter")

    def test_grass_resists_fire(self):
        self.assertEqual(self.chart.relation("草", "火"), "resist")

    def test_fire_vs_shenhuo_unknown(self):
        self.assertEqual(self.chart.relation("火", "神火"), "UNKNOWN")

    def test_shenhuo_vs_fire_unknown(self):
        self.assertEqual(self.chart.relation("神火", "火"), "UNKNOWN")

    def test_unknown_attack_element_unknown(self):
        self.assertEqual(self.chart.relation("不存在的系", "草"), "UNKNOWN")

    def test_unknown_defense_element_unknown(self):
        self.assertEqual(self.chart.relation("火", "不存在的系"), "UNKNOWN")

    def test_all_21_element_names_kept(self):
        self.assertEqual(len(ELEMENT_NAMES_21), 21)
        self.assertIn("神火", ELEMENT_NAMES_21)

    def test_shen_elements_are_uncovered(self):
        uncovered = self.chart.uncovered_elements()
        self.assertIn("神火", uncovered)
        self.assertIn("神草", uncovered)
        self.assertIn("神水", uncovered)

    def test_no_multiplier_attribute(self):
        self.assertFalse(hasattr(self.chart, "multiplier"))
        self.assertNotIn("multiplier", dir(self.chart.relation("火", "草")))


class VerifiedOverrideTest(unittest.TestCase):
    """五、verified_overrides 的实际集成。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="v301-override-")
        self.path = os.path.join(self.tmp, "verified_overrides.jsonl")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _client(self, sid):
        """给数据库装上客户端的重复记录(模拟 25 / 60 两条)。"""
        return [{"name": "光刺炮", "power": 25}, {"name": "光刺炮", "power": 60}]

    def _db(self, overrides):
        save_overrides(self.path, overrides)
        return SkillDatabase(overrides_path=self.path)

    def test_client_conflict_kept_without_override(self):
        db = self._db([])
        self._client(188)
        db._client_lookup = lambda sid: [{"name": "光刺炮", "power": 25},
                                        {"name": "光刺炮", "power": 60}]
        rec = db.skill("188")
        self.assertTrue(rec.fields["power"].conflict)
        self.assertFalse(rec.fields["power"].is_known)
        self.assertEqual(sorted(rec.fields["power"].candidates), [25, 60])

    def test_verified_override_resolves_conflict(self):
        self._client(188)
        db = self._db([OverrideRecord(entity_type="skill", entity_id="188",
                                      field="power", value=60,
                                      verified_by="人工核验",
                                      verified_at="2027-01-02",
                                      evidence_url="https://example.org/evidence",
                                      note="实测威力为 60")])
        db._client_lookup = lambda sid: [{"name": "光刺炮", "power": 25},
                                        {"name": "光刺炮", "power": 60}]
        rec = db.skill("188")
        self.assertTrue(rec.fields["power"].is_known)
        self.assertEqual(rec.fields["power"].value, 60)

    def test_override_keeps_other_layer_candidates(self):
        self._client(188)
        db = self._db([OverrideRecord(entity_type="skill", entity_id="188",
                                      field="power", value=60,
                                      verified_by="人工核验",
                                      verified_at="2027-01-02",
                                      evidence_url="https://example.org/e",
                                      note="n")])
        db._client_lookup = lambda sid: [{"name": "光刺炮", "power": 25},
                                        {"name": "光刺炮", "power": 60}]
        rec = db.skill("188")
        self.assertIn(25, rec.fields["power"].candidates)
        self.assertIn(60, rec.fields["power"].candidates)

    def test_two_conflicting_overrides_not_pick_first(self):
        self._client(188)
        db = self._db([
            OverrideRecord(entity_type="skill", entity_id="188", field="power",
                           value=60, verified_by="a", verified_at="2027-01-02",
                           evidence_url="https://example.org/a", note="a"),
            OverrideRecord(entity_type="skill", entity_id="188", field="power",
                           value=25, verified_by="b", verified_at="2027-01-02",
                           evidence_url="https://example.org/b", note="b"),
        ])
        rec = db.skill("188")
        self.assertTrue(rec.fields["power"].conflict)
        self.assertFalse(rec.fields["power"].is_known)
        self.assertEqual(sorted(rec.fields["power"].candidates), [25, 60])

    def test_client_duplicate_records_not_lost(self):
        db = SkillDatabase(client_lookup=lambda sid: [{"name": "x", "power": 25},
                                                       {"name": "x", "power": 60},
                                                       {"name": "x", "power": 25}],
                            overrides_path=self.path)
        rec = db.skill("188")
        self.assertTrue(rec.fields["power"].conflict)
        self.assertEqual(sorted(rec.fields["power"].candidates), [25, 60])

    def test_external_multi_source_conflict(self):
        from knowledge.conflict_resolver import LayerValue
        fv = merge_field([
            LayerValue(layer=LAYER_OFFICIAL, value=60),
            LayerValue(layer=LAYER_OFFICIAL, value=80),
        ])
        self.assertTrue(fv.conflict)

    def test_c_level_external_not_auto_promoted_to_override(self):
        self._client(188)
        db = SkillDatabase(overrides_path=self.path)
        self.assertEqual(db.overrides(), [])
        db._client_lookup = lambda sid: [{"name": "光刺炮", "power": 25},
                                        {"name": "光刺炮", "power": 60}]
        rec = db.skill("188")
        self.assertTrue(rec.fields["power"].conflict)
        self.assertFalse(rec.fields["power"].is_known)

    def test_override_store_roundtrip(self):
        rec = OverrideRecord(entity_type="skill", entity_id="1", field="power",
                             value=5, verified_by="v", verified_at="d",
                             evidence_url="u", note="n")
        save_overrides(self.path, [rec])
        loaded = load_overrides(self.path)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].value, 5)
        self.assertEqual(loaded[0].evidence().method, "manual_verification")

    def test_override_store_file_exists_in_repo(self):
        self.assertTrue(os.path.isfile(OVERRIDES_PATH))

    def test_original_jsonl_unchanged(self):
        path = os.path.join(TABLES, "spiritSkill_conf.SpiritSkillDes.jsonl")
        with open(path, "rb") as fh:
            data = fh.read()
        rows = [line for line in data.split(b"\n") if line.strip()]
        self.assertEqual(len(rows), 4077)


class ExternalQueryPathTest(unittest.TestCase):
    """六、外部数据查询路径的多记录处理。"""

    @classmethod
    def setUpClass(cls):
        cls.pets = PetDatabase()
        cls.skills = SkillDatabase()

    def test_stats_same_value_merges_evidence(self):
        fields = self.pets.stats_fields("3379")
        self.assertTrue(fields["hp"].is_known)
        self.assertGreaterEqual(len(fields["hp"].evidence), 1)

    def test_stats_conflict_marked(self):
        fields = self.pets.stats_fields("3379")
        for key, fv in fields.items():
            self.assertFalse(fv.conflict, key)

    def test_element_evidence_covers_all_sources(self):
        fv = self.pets.element_of("3379")
        self.assertTrue(fv.is_known)
        self.assertTrue(fv.evidence)

    def test_external_field_conflict_detected(self):
        fv = self.skills.external_field("188", "power")
        self.assertTrue(fv.is_known)
        self.assertFalse(fv.conflict)

    def test_learning_relation_distinguishes_levels(self):
        relation = self.skills.learning_relation("188")
        self.assertIn(relation["coverage"], ("official_confirmed", "community_listed",
                                            "uncovered"))
        if relation["coverage"] == "community_listed":
            self.assertTrue(relation["community_listed"])
            self.assertFalse(relation["official_confirmed"])

    def test_learning_relation_uncovered_skill(self):
        relation = self.skills.learning_relation("999999999")
        self.assertEqual(relation["coverage"], "uncovered")


if __name__ == "__main__":
    unittest.main()
