"""V3.3 社区知识库离线单元测试。

硬约束:
    * 全部使用**内嵌离线 HTML / JSON fixture**, 不访问论坛与 B 站;
    * 不改动 V3.2 及更早版本的行为。

覆盖任务书的 21 项验收点:
     1  分类页主题发现            12  技能历史保留(不删旧值)
     2  分类页多页翻页            13  多来源冲突保留
     3  楼层/作者/绝对时间        14  UNKNOWN / pending 保留
     4  编辑时间解析              15  天梯生效日期处理
     5  HTML 实体解码            16  B 站视频元数据登记
     6  GB18030 解码             17  不同 UP 主隔离
     7  重复事实去重              18  无字幕不生成回合
     8  帖子编辑后更新检测        19  无时间证据不生成回合样本
     9  技能事实抽取              20  不混入手游资料
    10  数值字段上下文校验        21  请求失败必须记录错误
    11  A/B/C/UNKNOWN 来源分级
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import unittest

from knowledge.community_extractor import (CommunityExtractor, NameIndex, topic_of)
from knowledge.community_query import CommunityKnowledge
from knowledge.community_registry import CommunityRegistry, load_jsonl, write_jsonl
from knowledge.community_schema import (LEVEL_A, LEVEL_B, LEVEL_C, LEVEL_UNKNOWN,
                                         REQUIRED_FACT_FIELDS, STATUS_CONFLICT,
                                         STATUS_PENDING, STATUS_VERIFIED,
                                         CommunityFact, classify_source_level)
from sources import forum_parser as fp
from sources import forum_sites
from sources.community_video import (BilibiliClient, VideoMeta, build_battle_samples,
                                      format_timestamp)
from sources.discuz_reader import (DiscuzFetchError, DiscuzReader, decode_html,
                                    detect_encoding, unescape)
from sources.forum_collector import ForumCollector

#: ---------------- 离线 fixture ----------------

CATEGORY_HTML = """<!DOCTYPE html>
<html><head><meta http-equiv="Content-Type" content="text/html; charset=utf-8" /></head>
<body>
<div class="forum_info">
  <p>版主:
    <a href="home.php?mod=space&amp;uid=9001">版主甲</a>
    <a href="home.php?mod=space&amp;uid=9002">版主乙</a>
  </p>
</div>
<table class="forum_tablelist">
<tbody id="stickthread_166550">
<tr>
  <td class="icn"><a href="forum.php?mod=viewthread&amp;tid=166550">Ann</a></td>
  <th class="common"><a href="forum.php?mod=viewthread&amp;tid=166550" class="xst">[公告]【版主团】12月31日宠物技能调整公告</a></th>
  <td class="num"><a href="forum.php?mod=viewthread&amp;tid=166550" class="xi2">15</a><em>320</em></td>
  <td class="by"><cite><a href="home.php?mod=space&amp;uid=9001">版主甲</a></cite><em><span>2026-12-31 19:00:00</span></em></td>
  <td class="by"><cite><a href="home.php?mod=space&amp;uid=9003">路人乙</a></cite><em><span>2026-12-31 22:00:00</span></em></td>
</tr>
</tbody>
<tbody id="normalthread_152843">
<tr>
  <td class="icn"><a href="forum.php?mod=viewthread&amp;tid=152843">Normal</a></td>
  <th class="common"><a href="forum.php?mod=viewthread&amp;tid=152843" class="xst">【宠物测试】宠物技能&amp;血脉效果解析</a></th>
  <td class="num"><a href="forum.php?mod=viewthread&amp;tid=152843" class="xi2">284</a><em>3200</em></td>
  <td class="by"><cite><a href="home.php?mod=space&amp;uid=9001">版主甲</a></cite><em><span>2026-12-30 10:00:00</span></em></td>
  <td class="by"><cite><a href="home.php?mod=space&amp;uid=9003">路人乙</a></cite><em><span>2026-12-31 22:00:00</span></em></td>
</tr>
</tbody>
</table>
<div class="pgs cl">
<a href="forum.php?mod=forumdisplay&amp;fid=40&amp;filter=typeid&amp;typeid=8">1</a>
<a href="forum.php?mod=forumdisplay&amp;fid=40&amp;filter=typeid&amp;typeid=8&amp;page=2">2</a>
<a href="forum.php?mod=forumdisplay&amp;fid=40&amp;filter=typeid&amp;typeid=8&amp;page=3">3</a>
</div>
</body></html>
"""

CATEGORY_HTML_PAGE2 = """<!DOCTYPE html>
<html><head><meta charset="utf-8" /></head><body>
<table>
<tbody id="normalthread_166541">
<tr>
  <td class="icn"><a href="forum.php?mod=viewthread&amp;tid=166541">Ann</a></td>
  <th class="common"><a href="forum.php?mod=viewthread&amp;tid=166541" class="xst">[公告]【版主团】洛克王国1月1日更新速递</a></th>
  <td class="num"><a href="forum.php?mod=viewthread&amp;tid=166541" class="xi2">35</a><em>900</em></td>
  <td class="by"><cite><a href="home.php?mod=space&amp;uid=9002">版主乙</a></cite><em><span>2026-12-30 16:00:00</span></em></td>
</tr>
</tbody>
</table>
<div class="pgs cl">
<a href="forum.php?mod=forumdisplay&amp;fid=40&amp;filter=typeid&amp;typeid=8&amp;page=3">3</a>
</div>
</body></html>
"""

THREAD_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8" /></head><body>
<h1 class="ts"><a href="forum.php?mod=forumdisplay&amp;fid=40">[公告]</a>
<span id="thread_subject">[公告]【版主团】12月31日宠物技能调整公告</span></h1>
<div id="post_10001">
<table><tr>
<td class="pls">
  <div class="pbm cl"><a href="home.php?mod=space&amp;uid=9001">版主甲</a>
  <em id="authorposton10001">发表于 <span title="2026-12-31 19:11:36">2026-12-31 19:11:36</span></em>
  <font color="#008000">版主</font>
  </div>
</td>
<td class="t_f" id="postmessage_10001">
<div>碎镜冰龙王</div>
<div>血脉：霜契</div>
<div>冰霜映魄  冰系变化 PP6 先手值15</div>
<div>净化自身，回复自身50%最大精力，免疫异常并召唤冰雹天气6回合。</div>
<div>对敌方精灵造成120点伤害</div>
<div>获得护盾320点护盾值</div>
<div>本帖最后由 版主甲 于 2026-12-31 20:00:00 编辑</div>
</td>
</tr></table>
<div class="pattl"><em id="postnum10001">1楼</em></div>
</div>
<div id="post_10002">
<table><tr>
<td class="pls">
  <div class="pbm cl"><a href="home.php?mod=space&amp;uid=7007">普通玩家</a>
  <em id="authorposton10002">发表于 <span title="2026-12-31 20:05:00">2026-12-31 20:05:00</span></em>
  </div>
</td>
<td class="t_f" id="postmessage_10002">
<div>光刺炮</div>
<div>造成45点伤害</div>
</td>
</tr></table>
<div class="pattl"><em id="postnum10002">2楼</em></div>
</div>
<div class="pgs cl">
<a href="forum.php?mod=viewthread&amp;tid=166550&amp;page=2">2</a>
</div>
</body></html>
"""

THREAD_HTML_PAGE2 = """<!DOCTYPE html>
<html><head><meta charset="utf-8" /></head><body>
<div id="post_10003">
<table><tr>
<td class="pls">
  <div class="pbm cl"><a href="home.php?mod=space&amp;uid=7008">普通玩家乙</a>
  <em id="authorposton10003">发表于 <span title="2026-12-31 21:00:00">2026-12-31 21:00:00</span></em>
  </div>
</td>
<td class="t_f" id="postmessage_10003">
<div>魔力旋风</div>
<div>对敌方精灵造成45点伤害</div>
</td>
</tr></table>
</div>
<div class="pgs cl">
<a href="forum.php?mod=viewthread&amp;tid=166550&amp;page=2">2</a>
</div>
</body></html>
"""

MOBILE_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8" /></head><body>
<div id="post_20001">
<table><tr>
<td class="pls">
  <div class="pbm cl"><a href="home.php?mod=space&amp;uid=9001">版主甲</a>
  <em id="authorposton20001">发表于 <span title="2026-12-31 19:00:00">2026-12-31 19:00:00</span></em>
  </div>
</td>
<td class="t_f" id="postmessage_20001">
<div>洛克王国：世界 新版本爆料</div>
<div>光刺炮</div>
<div>造成45点伤害</div>
</td>
</tr></table>
</div>
</body></html>
"""

RULE_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8" /></head><body>
<h1 class="ts"><span id="thread_subject">游戏回合末后的特殊胜利结算</span></h1>
<div id="post_30001">
<table><tr>
<td class="pls">
  <div class="pbm cl"><a href="home.php?mod=space&amp;uid=7010">adcs88845</a>
  <em id="authorposton30001">发表于 <span title="2026-12-20 00:03:17">2026-12-20 00:03:17</span></em>
  </div>
</td>
<td class="t_f" id="postmessage_30001">
<div>在正常情况下游戏回合会以击杀对方所有宠物为胜，游戏回合在180回合内会进行强制结算，结算会优先根据双方宠物存活数量依次进行判定，高者为赢</div>
</td>
</tr></table>
</div>
</body></html>
"""

LADDER_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8" /></head><body>
<h1 class="ts"><span id="thread_subject">[公告]【版主团】洛克王国1月1日更新速递</span></h1>
<div id="post_40001">
<table><tr>
<td class="pls">
  <div class="pbm cl"><a href="home.php?mod=space&amp;uid=9002">版主乙</a>
  <em id="authorposton40001">发表于 <span title="2026-12-30 16:34:00">2026-12-30 16:34:00</span></em>
  </div>
</td>
<td class="t_f" id="postmessage_40001">
<div>● 本周五参赛系别：普通系，石系，机械系。</div>
<div>禁赛宠物：革凡普王；赛诺拉斯；姝绒。</div>
<div>天梯限制开始时间：2026-01-01</div>
</td>
</tr></table>
</div>
</body></html>
"""


class FakeReader:
    """按 URL 返回 fixture 的假抓取器(不触网)。"""

    def __init__(self, pages):
        self.pages = pages
        self.calls = []
        self.errors = []

    def get(self, url, referer=""):
        self.calls.append(url)
        if url not in self.pages:
            self.errors.append({"url": url, "error": "fixture missing"})
            raise DiscuzFetchError("抓取失败 {}: fixture missing".format(url))
        html = self.pages[url]
        return _result(url, html)


def _result(url, html, sha="A" * 64, fetched="2027-01-01T00:00:00+08:00"):
    from sources.discuz_reader import ReadResult
    return ReadResult(url=url, final_url=url, status=200, html=html,
                      encoding="utf-8", raw_sha256=sha, fetched_at=fetched)


class FakeBilibiliClient(BilibiliClient):
    """返回预置 JSON 的假 B 站客户端(不触网)。"""

    def __init__(self, responses=None, fail=()):
        BilibiliClient.__init__(self, offline=True)
        self.responses = responses or {}
        self.fail = set(fail)
        self.calls = []

    def get_json(self, url, params=None):
        params = params or {}
        self.calls.append((url, params))
        bvid = str(params.get("bvid") or "")
        if bvid in self.fail:
            message = "HTTP 412: 访问过于频繁"
            self.errors.append({"url": url, "error": message, "at": "2027-01-01T00:00:00+08:00"})
            raise RuntimeError("Bilibili 请求失败: " + message)
        if bvid not in self.responses:
            message = "no fixture for " + bvid
            self.errors.append({"url": url, "error": message, "at": "2027-01-01T00:00:00+08:00"})
            raise RuntimeError("Bilibili 请求失败: " + message)
        return self.responses[bvid]


def _fact(**kwargs):
    base = dict(entity_type="skill", entity_id="188", entity_name="光刺炮",
                fact_type="skill_effect", fact_value="造成45点伤害",
                evidence="造成45点伤害", source_level=LEVEL_B,
                source_url="https://17roco.gamebbs.qq.com/forum.php?mod=viewthread&tid=1",
                thread_id="1", post_id="1", page=1, floor=1, author="版主甲",
                posted_at="2026-12-31 19:11:36", collected_at="2027-01-01T00:00:00+08:00",
                raw_sha256="B" * 64)
    base.update(kwargs)
    return CommunityFact(**base)


class CommunityTestBase(unittest.TestCase):
    """公共 fixture: 造一个可控的技能/精灵名称索引。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="rocky_community_tables_")
        tables = os.path.join(cls.tmp, "tables")
        os.makedirs(tables, exist_ok=True)
        skills = [{"id": 188, "name": "光刺炮"}, {"id": 189, "name": "冰霜映魄"},
                  {"id": 272, "name": "魔力旋风"}]
        spirits = [{"id": 3379, "name": "魔法比特"}, {"id": 3380, "name": "碎镜冰龙王"}]
        with open(os.path.join(tables, "spiritSkill_conf.SpiritSkillDes.jsonl"),
                  "w", encoding="utf-8") as fh:
            for row in skills:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        with open(os.path.join(tables, "spirit_conf.SpiritDes.jsonl"),
                  "w", encoding="utf-8") as fh:
            for row in spirits:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        cls.index = NameIndex(tables_dir=tables)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.workdir = tempfile.mkdtemp(prefix="rocky_community_data_")
        self.extractor = CommunityExtractor(self.index, ["中毒", "烧伤"], ["冰雹"])

    def tearDown(self):
        shutil.rmtree(self.workdir, ignore_errors=True)

    def _post(self, body, **kwargs):
        row = {"post_id": "10001", "tid": "166550", "page": 1, "floor": 1,
               "author": "版主甲", "author_uid": "9001",
               "posted_at": "2026-12-31 19:11:36", "edited_at": "",
               "collected_at": "2027-01-01T00:00:00+08:00", "raw_sha256": "C" * 64,
               "source_url": "https://17roco.gamebbs.qq.com/forum.php?mod=viewthread&tid=166550",
               "body": body}
        row.update(kwargs)
        return row


#: ---------------- 1~9: 论坛解析与采集 ----------------

class TestForumParsing(CommunityTestBase):

    def test_01_分类页主题发现(self):
        rows = fp.parse_thread_rows(CATEGORY_HTML, forum_sites.FORUM_BASE)
        self.assertEqual(len(rows), 2)
        by_tid = {row.tid: row for row in rows}
        self.assertIn("166550", by_tid)
        self.assertIn("152843", by_tid)
        self.assertTrue(by_tid["166550"].is_sticky)
        self.assertFalse(by_tid["152843"].is_sticky)
        self.assertIn("宠物技能&血脉效果解析", by_tid["152843"].title)
        self.assertEqual(by_tid["152843"].author, "版主甲")
        self.assertEqual(by_tid["152843"].reply_count, 284)
        self.assertEqual(by_tid["152843"].view_count, 3200)
        self.assertTrue(by_tid["152843"].url.startswith("https://17roco.gamebbs.qq.com/"))

    def test_02_分类页多页翻页(self):
        pages = fp.parse_category_pagination(CATEGORY_HTML)
        self.assertEqual(pages, [2, 3])
        pages2 = fp.parse_category_pagination(CATEGORY_HTML_PAGE2)
        self.assertEqual(pages2, [3])

    def test_02b_采集器跟随实际分页(self):
        reader = FakeReader({
            forum_sites.category_url(1): CATEGORY_HTML,
            forum_sites.category_url(2): CATEGORY_HTML_PAGE2,
        })
        collector = ForumCollector(reader=reader, community_dir=self.workdir,
                                   cache_dir=os.path.join(self.workdir, "cache"))
        result = collector.discover_threads()
        self.assertEqual(result["pages"], [1, 2])
        tids = {row["tid"] for row in result["threads"]}
        self.assertEqual(tids, {"166550", "152843", "166541"})
        self.assertIn(forum_sites.category_url(2), reader.calls)

    def test_03_楼层作者与绝对时间(self):
        posts = fp.parse_posts(THREAD_HTML, "166550", 1)
        self.assertEqual(len(posts), 2)
        first = posts[0]
        self.assertEqual(first.post_id, "10001")
        self.assertEqual(first.floor, 1)
        self.assertEqual(first.floor_source, "page_marker")
        self.assertEqual(first.author, "版主甲")
        self.assertEqual(first.author_uid, "9001")
        self.assertEqual(first.posted_at, "2026-12-31 19:11:36")
        self.assertTrue(first.is_moderator)
        self.assertEqual(posts[1].author, "普通玩家")
        self.assertFalse(posts[1].is_moderator)

    def test_04_编辑时间解析(self):
        posts = fp.parse_posts(THREAD_HTML, "166550", 1)
        self.assertEqual(posts[0].edited_at, "2026-12-31 20:00:00")
        self.assertEqual(posts[1].edited_at, "")

    def test_04b_时间格式归一化(self):
        self.assertEqual(fp.normalize_time("发表于 2023-8-11 10:49:13"),
                         "2023-08-11 10:49:13")
        self.assertEqual(fp.normalize_time("2026-12-20 00:03:17"), "2026-12-20 00:03:17")
        self.assertEqual(fp.normalize_time("2026-12-20 00:03"), "2026-12-20 00:03:00")
        self.assertEqual(fp.normalize_time("没有时间"), "")

    def test_05_HTML实体解码(self):
        self.assertEqual(unescape("&amp;&nbsp;A&lt;B&gt;"), "& A<B>")
        posts = fp.parse_posts(THREAD_HTML, "166550", 1)
        self.assertIn("冰雹天气6回合", posts[0].body)
        self.assertNotIn("&amp;", posts[0].body)
        rows = fp.parse_thread_rows(CATEGORY_HTML, forum_sites.FORUM_BASE)
        self.assertNotIn("&amp;", rows[1].title)

    def test_06_GB18030解码(self):
        raw = ('<html><head><meta charset="gb18030"></head><body>'
               "洛克王国宠物技能&血脉效果</body></html>").encode("gb18030")
        text, enc = decode_html(raw, "")
        self.assertEqual(enc, "gb18030")
        self.assertIn("洛克王国宠物技能", text)
        self.assertEqual(detect_encoding(b'<meta charset="gb2312">'), "gb18030")
        self.assertEqual(detect_encoding(b'<meta charset="utf-8">'), "utf-8")

    def test_08_版主名单与标题解析(self):
        self.assertEqual(fp.parse_moderator_names(CATEGORY_HTML), ["版主甲", "版主乙"])
        title = fp.parse_thread_title(THREAD_HTML)
        self.assertIn("12月31日宠物技能调整公告", title)

    def test_10_主题全分页楼层与顺序编号(self):
        reader = FakeReader({
            forum_sites.thread_url("166550", 1): THREAD_HTML,
            forum_sites.thread_url("166550", 2): THREAD_HTML_PAGE2,
        })
        collector = ForumCollector(reader=reader, community_dir=self.workdir,
                                   cache_dir=os.path.join(self.workdir, "cache"))
        result = collector.collect_thread("166550", "12月31日宠物技能调整公告")
        self.assertEqual(result["pages"], [1, 2])
        self.assertEqual(result["posts"], 3)
        self.assertEqual(result["found"], True)
        self.assertEqual(result["title_matches"], True)
        rows = result["post_rows"]
        self.assertEqual([row["post_id"] for row in rows], ["10001", "10002", "10003"])
        self.assertEqual(rows[0]["raw_sha256"], "A" * 64)
        self.assertTrue(rows[0]["source_url"].startswith("https://17roco.gamebbs.qq.com/"))

    def test_11_标题不符如实记录(self):
        reader = FakeReader({forum_sites.thread_url("166455", 1): RULE_HTML})
        collector = ForumCollector(reader=reader, community_dir=self.workdir,
                                   cache_dir=os.path.join(self.workdir, "cache"))
        result = collector.collect_thread("166455", "特殊胜利结算攻略")
        self.assertEqual(result["title_matches"], False)
        self.assertIn("特殊胜利结算", result["actual_title"])

    def test_12_抓取失败必须记录错误(self):
        reader = FakeReader({})
        collector = ForumCollector(reader=reader, community_dir=self.workdir,
                                   cache_dir=os.path.join(self.workdir, "cache"))
        result = collector.collect_thread("999999", "")
        self.assertEqual(result["posts"], 0)
        self.assertTrue(result["errors"])
        self.assertTrue(collector.errors)


class TestDiscuzReader(CommunityTestBase):

    def test_13_同主机请求间隔不小于两秒(self):
        self.assertGreaterEqual(forum_sites.MIN_INTERVAL_SECONDS, 2.0)
        reader = DiscuzReader(snapshot_dir=os.path.join(self.workdir, "cache"),
                              min_interval=0.4)
        start = time.time()
        reader._throttle("17roco.gamebbs.qq.com")
        reader._throttle("17roco.gamebbs.qq.com")
        elapsed = time.time() - start
        self.assertGreaterEqual(elapsed, 0.4)

    def test_14_离线无快照必须报错(self):
        reader = DiscuzReader(snapshot_dir=os.path.join(self.workdir, "cache"),
                              offline=True)
        with self.assertRaises(DiscuzFetchError):
            reader.get("https://17roco.gamebbs.qq.com/forum.php?mod=viewthread&tid=1")
        self.assertTrue(reader.errors)

    def test_15_快照可离线重放并记录sha(self):
        cache = os.path.join(self.workdir, "cache")
        url = "https://17roco.gamebbs.qq.com/forum.php?mod=viewthread&tid=1"
        os.makedirs(cache, exist_ok=True)
        import hashlib
        raw = THREAD_HTML.encode("utf-8")
        import hashlib as _h
        with open(os.path.join(cache, _h.sha256(url.encode("utf-8")).hexdigest()[:24] + ".html"),
                  "wb") as fh:
            fh.write(raw)
        reader = DiscuzReader(snapshot_dir=cache, offline=True)
        result = reader.get(url)
        self.assertTrue(result.from_cache)
        self.assertEqual(result.raw_sha256, _h.sha256(raw).hexdigest().upper())
        self.assertIn("post_10001", result.html)


#: ---------------- 10~14: 事实抽取与来源分级 ----------------

class TestExtraction(CommunityTestBase):

    def test_16_技能事实抽取(self):
        posts = fp.parse_posts(THREAD_HTML, "166550", 1)
        post = posts[0].to_dict()
        thread = {"title": "[公告]【版主团】12月31日宠物技能调整公告"}
        facts = self.extractor.extract_post_facts(post, thread, LEVEL_A)
        names = [f.entity_name for f in facts if f.fact_type == "skill_name"]
        self.assertIn("冰霜映魄", names)
        effect = [f for f in facts if f.fact_type == "skill_effect"
                  and f.entity_name == "冰霜映魄"]
        self.assertTrue(effect)
        self.assertIn("净化自身", effect[0].fact_value)
        skill = [f for f in facts if f.fact_type == "skill_name"
                 and f.entity_name == "冰霜映魄"][0]
        self.assertEqual(skill.entity_id, "189")

    def test_17_数值必须有上下文关键词(self):
        posts = fp.parse_posts(THREAD_HTML, "166550", 1)
        post = posts[0].to_dict()
        thread = {"title": "[公告]【版主团】12月31日宠物技能调整公告"}
        facts = self.extractor.extract_post_facts(post, thread, LEVEL_A)
        by_type = {}
        for fact in facts:
            by_type.setdefault(fact.fact_type, []).append(fact)
        self.assertIn("pp", by_type)
        self.assertEqual(by_type["pp"][0].fact_value, "6")
        self.assertIn("speed", by_type)
        self.assertEqual(by_type["speed"][0].fact_value, "15")
        self.assertIn("power", by_type)
        self.assertEqual(by_type["power"][0].fact_value, "120")
        self.assertIn("duration", by_type)
        self.assertEqual(by_type["duration"][0].fact_value, "6")

    def test_18_无上下文的数字记为模糊值(self):
        body = "光刺炮\n对敌方精灵造成45点伤害\n获得护盾320点护盾值"
        facts = self.extractor.extract_post_facts(self._post(body),
                                                  {"title": "测试帖"}, LEVEL_C)
        ambiguous = [f for f in facts if f.fact_type == "numeric_ambiguous"]
        self.assertTrue(ambiguous)
        self.assertEqual(ambiguous[0].fact_value, "UNKNOWN")
        self.assertEqual(ambiguous[0].confidence, 0.0)
        # 320 属于护盾, 不能被当成威力
        for fact in facts:
            if fact.fact_type == "power":
                self.assertNotEqual(fact.fact_value, "320")

    def test_19_数字不会被默认当成先手值(self):
        body = "3级\n7点\n9秒"
        facts = self.extractor.extract_post_facts(self._post(body),
                                                  {"title": "测试帖"}, LEVEL_C)
        typed = [f for f in facts if f.fact_type in ("pp", "speed", "power", "duration")]
        self.assertEqual(typed, [])

    def test_20_精灵上下文继承(self):
        posts = fp.parse_posts(THREAD_HTML, "166550", 1)
        post = posts[0].to_dict()
        facts = self.extractor.extract_post_facts(post, {"title": "宠物技能解析"}, LEVEL_B)
        blood = [f for f in facts if f.fact_type == "pet_bloodline"]
        self.assertTrue(blood)
        self.assertEqual(blood[0].entity_name, "碎镜冰龙王")
        self.assertEqual(blood[0].entity_id, "3380")

    def test_21_手游资料不得混入(self):
        posts = fp.parse_posts(MOBILE_HTML, "166550", 1)
        post = posts[0].to_dict()
        facts = self.extractor.extract_post_facts(post, {"title": "洛克王国：世界爆料"}, LEVEL_A)
        self.assertEqual(facts, [])

    def test_22_规则按线程主题限定(self):
        posts = fp.parse_posts(THREAD_HTML, "166550", 1)
        post = posts[0].to_dict()
        skill_thread = self.extractor.extract_post_facts(post, {"title": "宠物技能&血脉解析"}, LEVEL_B)
        rule_thread = self.extractor.extract_post_facts(post, {"title": "战斗规则汇总"}, LEVEL_B)
        skill_rules = [f for f in skill_thread if f.entity_type == "battle_rule"]
        rule_rules = [f for f in rule_thread if f.entity_type == "battle_rule"]
        self.assertEqual(skill_rules, [])
        self.assertTrue(rule_rules)

    def test_23_天梯按线程主题限定(self):
        posts = fp.parse_posts(LADDER_HTML, "166541", 1)
        post = posts[0].to_dict()
        facts = self.extractor.extract_post_facts(post, {"title": "洛克王国1月1日更新速递"}, LEVEL_A)
        ladder = [f for f in facts if f.entity_type == "ladder_rotation"]
        self.assertTrue(ladder)
        self.assertEqual(ladder[0].fact_type, "ladder_elements")
        self.assertIn("参赛系别", ladder[0].fact_value)
        self.assertEqual(ladder[0].source_level, LEVEL_A)
        # 天梯主题帖里"弱"关键词(天梯限制/开始时间)也要抽出来
        self.assertIn("ladder_limits", [f.fact_type for f in ladder])
        # 换到非天梯主题帖: 弱关键词不再抽取, 只有强关键词(参赛系别/禁赛宠物)保留
        other = self.extractor.extract_post_facts(post, {"title": "宠物技能&血脉解析"}, LEVEL_B)
        other_ladder = [f for f in other if f.entity_type == "ladder_rotation"]
        self.assertTrue(other_ladder)
        self.assertNotIn("ladder_limits", [f.fact_type for f in other_ladder])

    def test_24_来源分级(self):
        self.assertEqual(
            classify_source_level("[公告]【版主团】12月31日宠物技能调整公告",
                                  "版主甲", False, ["版主甲", "版主乙"]), LEVEL_A)
        self.assertEqual(
            classify_source_level("【宠物测试】宠物技能&血脉效果解析",
                                  "版主甲", False, ["版主甲", "版主乙"]), LEVEL_B)
        self.assertEqual(
            classify_source_level("普通玩家的天梯心得", "路人甲", False, ["版主甲"]), LEVEL_C)
        self.assertEqual(
            classify_source_level("[公告]一个普通玩家转的公告", "路人甲", False, ["版主甲"]),
            LEVEL_C)
        self.assertEqual(
            classify_source_level("[公告]版主团的公告", "", False, ["版主甲"]), LEVEL_UNKNOWN)

    def test_25_位于官方论坛不自动升级为A级(self):
        level = classify_source_level("[公告]论坛里的公告贴", "路人甲", False, [])
        self.assertNotEqual(level, LEVEL_A)

    def test_26_每条事实都带齐出处字段(self):
        posts = fp.parse_posts(THREAD_HTML, "166550", 1)
        post = posts[0].to_dict()
        post["source_url"] = "https://17roco.gamebbs.qq.com/forum.php?mod=viewthread&tid=166550"
        post["collected_at"] = "2027-01-01T00:00:00+08:00"
        post["raw_sha256"] = "C" * 64
        facts = self.extractor.extract_post_facts(post, {"title": "宠物技能解析"}, LEVEL_B)
        self.assertTrue(facts)
        for fact in facts:
            row = fact.to_dict()
            for field in REQUIRED_FACT_FIELDS:
                self.assertIn(field, row)
                self.assertIsNotNone(row[field])
            for field in ("source_url", "thread_id", "post_id", "author", "posted_at",
                          "collected_at", "source_level", "raw_sha256", "evidence",
                          "fact_type", "fact_value", "entity_type"):
                self.assertNotEqual(row[field], "", field)


#: ---------------- 7/8/12/13/14: 登记处与版本历史 ----------------

class TestRegistry(CommunityTestBase):

    def test_27_重复事实去重(self):
        registry = CommunityRegistry(self.workdir)
        self.assertTrue(registry.add_fact(_fact()))
        self.assertFalse(registry.add_fact(_fact()))
        result = registry.add_facts([_fact(), _fact()])
        self.assertEqual(result["added"], 0)
        self.assertEqual(result["total"], 1)

    def test_27b_不同帖子同一事实不合并(self):
        registry = CommunityRegistry(self.workdir)
        registry.add_fact(_fact())
        registry.add_fact(_fact(post_id="10002"))
        self.assertEqual(len(registry.facts), 2)

    def test_28_帖子编辑后能检测到(self):
        registry = CommunityRegistry(self.workdir)
        post = {"tid": "166550", "post_id": "10001", "body": "旧内容",
                "raw_sha256": "D" * 64}
        first = registry.upsert_posts([post])
        self.assertEqual(first["added"], 1)
        self.assertEqual(first["updated"], 0)
        post2 = {"tid": "166550", "post_id": "10001", "body": "新内容",
                 "raw_sha256": "E" * 64}
        second = registry.upsert_posts([post2])
        self.assertEqual(second["updated"], 1)
        self.assertTrue(second["changed"])
        self.assertEqual(second["changed"][0]["old_sha256"], "D" * 64)
        self.assertEqual(second["changed"][0]["new_sha256"], "E" * 64)
        self.assertEqual(len(load_jsonl(os.path.join(self.workdir, "forum_posts.jsonl"))), 1)

    def test_29_技能历史保留旧值(self):
        registry = CommunityRegistry(self.workdir)
        registry.add_fact(_fact(fact_value="造成45点伤害", posted_at="2026-12-13 10:00:00"))
        registry.add_fact(_fact(fact_value="造成60点伤害", posted_at="2026-12-31 19:11:36"))
        entries = registry.build_patch_history()
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["old_value"], "造成45点伤害")
        self.assertEqual(entry["new_value"], "造成60点伤害")
        self.assertEqual(entry["effective_at"], "UNKNOWN")
        self.assertEqual(entry["published_at"], "2026-12-31 19:11:36")
        self.assertIn("old_source_url", entry)
        # 旧事实本身仍然保留
        self.assertEqual(len(registry.facts), 2)

    def test_29b_同一天内的差异算冲突不算版本(self):
        registry = CommunityRegistry(self.workdir)
        registry.add_fact(_fact(fact_value="造成45点伤害", posted_at="2026-12-31 10:00:00"))
        registry.add_fact(_fact(fact_value="造成60点伤害", posted_at="2026-12-31 19:11:36"))
        self.assertEqual(registry.build_patch_history(), [])

    def test_30_多来源冲突同时保留(self):
        registry = CommunityRegistry(self.workdir)
        registry.add_fact(_fact(fact_value="造成45点伤害", post_id="1",
                                source_level=LEVEL_B, posted_at="2026-12-31 10:00:00"))
        registry.add_fact(_fact(fact_value="造成60点伤害", post_id="2",
                                source_level=LEVEL_C, posted_at="2026-12-31 19:11:36"))
        conflicts = registry.detect_conflicts()
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(len(conflicts[0]["values"]), 2)
        self.assertEqual(len(registry.facts), 2)
        for fact in registry.facts:
            self.assertEqual(fact.verification_status, STATUS_CONFLICT)

    def test_31_pending与未知事实保留(self):
        registry = CommunityRegistry(self.workdir)
        registry.add_fact(_fact(verification_status=STATUS_PENDING,
                                source_level=LEVEL_C))
        registry.add_fact(_fact(fact_type="numeric_ambiguous", fact_value="UNKNOWN",
                                verification_status=STATUS_PENDING, source_level=""))
        rows = [f.to_dict() for f in registry.facts]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["verification_status"], STATUS_PENDING)
        self.assertEqual(rows[1]["verification_status"], STATUS_PENDING)
        self.assertEqual(rows[1]["source_level"], LEVEL_UNKNOWN)

    def test_32_按类型分文件写盘(self):
        registry = CommunityRegistry(self.workdir)
        registry.add_fact(_fact(entity_type="skill"))
        registry.add_fact(_fact(entity_type="spirit", entity_id="3380",
                                entity_name="碎镜冰龙王"))
        registry.add_fact(_fact(entity_type="battle_rule", fact_type="battle_rule:weather"))
        registry.add_fact(_fact(entity_type="ladder_rotation", fact_type="ladder_elements"))
        paths = registry.save()
        self.assertEqual(len(paths), 4)
        for name in ("skill_facts.jsonl", "spirit_facts.jsonl",
                     "battle_rules.jsonl", "ladder_rotation.jsonl"):
            path = os.path.join(self.workdir, name)
            self.assertTrue(os.path.isfile(path), name)
        self.assertEqual(len(load_jsonl(os.path.join(self.workdir, "skill_facts.jsonl"))), 1)
        self.assertEqual(len(load_jsonl(os.path.join(self.workdir, "battle_rules.jsonl"))), 1)


#: ---------------- 知识查询接口 ----------------

class TestCommunityQuery(CommunityTestBase):

    def _seed(self):
        registry = CommunityRegistry(self.workdir)
        registry.add_fact(_fact(fact_type="skill_effect", fact_value="造成45点伤害",
                                verification_status=STATUS_VERIFIED, source_level=LEVEL_A,
                                posted_at="2026-12-13 10:00:00"))
        registry.add_fact(_fact(fact_type="skill_effect", fact_value="造成60点伤害",
                                verification_status=STATUS_VERIFIED, source_level=LEVEL_A,
                                posted_at="2026-12-31 19:11:36"))
        registry.add_fact(_fact(entity_type="spirit", entity_id="3380",
                                entity_name="碎镜冰龙王", fact_type="pet_bloodline",
                                fact_value="血脉：霜契", verification_status=STATUS_PENDING,
                                source_level=LEVEL_B))
        registry.add_fact(_fact(entity_type="ladder_rotation",
                                fact_type="ladder_elements",
                                fact_value="本周五参赛系别：普通系，石系，机械系。",
                                verification_status=STATUS_VERIFIED, source_level=LEVEL_A,
                                posted_at="2026-12-30 16:34:00"))
        registry.save()
        entries = registry.build_patch_history()
        registry.save_patch_history(entries)
        write_jsonl(os.path.join(self.workdir, "battle_samples.jsonl"), [
            {"battle_id": "s1", "tactical_tags": ["天梯"], "self_active_spirit": "碎镜冰龙王"}])
        write_jsonl(os.path.join(self.workdir, "video_registry.jsonl"), [
            {"bvid": "BV1", "uploader": "路边一条小维", "uploader_uid": "393236657"}])
        return CommunityKnowledge(self.workdir)

    def test_33_最新已验证效果(self):
        query = self._seed()
        latest = query.latest_skill_effect("光刺炮")
        self.assertIsNotNone(latest)
        self.assertEqual(latest["fact_value"], "造成60点伤害")
        self.assertEqual(latest["verification_status"], STATUS_VERIFIED)

    def test_34_只给已验证事实(self):
        registry = CommunityRegistry(self.workdir)
        registry.add_fact(_fact(fact_type="skill_effect", fact_value="待确认的说法",
                                verification_status=STATUS_PENDING, source_level=LEVEL_C))
        registry.save()
        query = CommunityKnowledge(self.workdir)
        self.assertIsNone(query.latest_skill_effect("光刺炮"))
        loose = query.latest_skill_effect("光刺炮", verified_only=False)
        self.assertIsNotNone(loose)
        self.assertEqual(loose["verification_status"], STATUS_PENDING)

    def test_35_技能历史查询(self):
        query = self._seed()
        history = query.skill_history("光刺炮")
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["old_value"], "造成45点伤害")
        self.assertEqual(history[0]["new_value"], "造成60点伤害")

    def test_36_精灵机制查询(self):
        query = self._seed()
        mechanics = query.spirit_mechanics("碎镜冰龙王")
        self.assertEqual(len(mechanics), 1)
        self.assertEqual(mechanics[0]["fact_type"], "pet_bloodline")

    def test_37_天梯查询(self):
        query = self._seed()
        rows = query.ladder_rotation()
        self.assertEqual(len(rows), 1)
        near = query.ladder_rotation("2026-12-30")
        self.assertEqual(len(near), 1)

    def test_38_相似案例查询(self):
        query = self._seed()
        self.assertEqual(len(query.similar_battle_samples(tags=["天梯"])), 1)
        self.assertEqual(len(query.similar_battle_samples(tags=["不存在"])), 0)
        self.assertEqual(len(query.similar_battle_samples(spirit="碎镜冰龙王")), 1)

    def test_39_事实来源与置信度可查(self):
        query = self._seed()
        latest = query.latest_skill_effect("光刺炮")
        source = query.fact_sources(latest)
        for field in ("source_url", "thread_id", "post_id", "author", "posted_at",
                      "collected_at", "source_level", "raw_sha256", "confidence",
                      "verification_status"):
            self.assertIn(field, source)
        self.assertEqual(source["source_level"], LEVEL_A)

    def test_40_冲突与待确认可查(self):
        query = self._seed()
        self.assertEqual(len(query.pending()), 1)
        self.assertEqual(query.conflicts(), [])
        stats = query.stats()
        self.assertEqual(stats["facts"], 4)
        self.assertEqual(stats["patches"], 1)
        self.assertEqual(stats["samples"], 1)
        self.assertEqual(stats["videos"], 1)


#: ---------------- 16~19: B 站视频 ----------------

class TestVideo(CommunityTestBase):

    def test_41_视频元数据登记(self):
        payload = {"code": 0, "data": {
            "aid": 12345, "title": "洛克王国天梯实战", "duration": 321,
            "pubdate": 1767225600,
            "owner": {"name": "路边一条小维", "mid": 393236657}}}
        client = FakeBilibiliClient({"BV1fm2FzAE5y": payload})
        meta = client.fetch_video("BV1fm2FzAE5y")
        self.assertEqual(meta.collection_status, "collected")
        self.assertEqual(meta.uploader, "路边一条小维")
        self.assertEqual(meta.uploader_uid, "393236657")
        self.assertEqual(meta.duration, 321)
        self.assertEqual(meta.identity_status, "verified")
        self.assertEqual(meta.identity_key, "uid:393236657")

    def test_42_接口失败如实标记不可用(self):
        client = FakeBilibiliClient({}, fail={"BV1fm2FzAE5y"})
        meta = client.fetch_video("BV1fm2FzAE5y")
        self.assertEqual(meta.collection_status, "unavailable")
        self.assertTrue(meta.note)
        self.assertTrue(client.errors)

    def test_43_不同UP主不按名字合并(self):
        first = VideoMeta(bvid="BV1", uploader="小维", uploader_uid="393236657")
        second = VideoMeta(bvid="BV2", uploader="小维", uploader_uid="375705190")
        self.assertNotEqual(first.identity_key, second.identity_key)
        unknown = VideoMeta(bvid="BV3", uploader="小维", uploader_uid="UNKNOWN")
        self.assertEqual(unknown.identity_key, "bvid:BV3")

    def test_44_无字幕不生成回合(self):
        video = VideoMeta(bvid="BV1", uploader="路人", uploader_uid="1")
        self.assertEqual(build_battle_samples(video, []), [])
        self.assertEqual(build_battle_samples(video, None), [])

    def test_45_无时间证据不生成回合样本(self):
        video = VideoMeta(bvid="BV1", uploader="路人", uploader_uid="1")
        lines = [{"from": None, "to": None, "content": "对方使用了光刺炮"}]
        self.assertEqual(build_battle_samples(video, lines), [])
        good = [{"from": 12.5, "to": 15.0, "content": "对方使用了光刺炮"}]
        samples = build_battle_samples(video, good)
        self.assertEqual(len(samples), 1)
        self.assertEqual(samples[0]["timestamp_start"], "00:00:12")
        self.assertEqual(samples[0]["timestamp_end"], "00:00:15")
        for field in ("self_active_spirit", "enemy_active_spirit", "skill_used",
                      "round_index", "hp_change", "pp_change", "battle_result"):
            self.assertEqual(samples[0][field], "UNKNOWN")
        self.assertEqual(samples[0]["verification_status"], "pending")

    def test_46_时间戳格式化(self):
        self.assertEqual(format_timestamp(0), "00:00:00")
        self.assertEqual(format_timestamp(3661), "01:01:01")
        self.assertEqual(format_timestamp("bad"), "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
