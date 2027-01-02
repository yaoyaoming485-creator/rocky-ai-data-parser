"""公开资料采集器(V3.0 第一阶段)。

用法:
    python -m sources.collector            # 联网采集
    python -m sources.collector --offline   # 用已有快照离线重放(测试用)

产出:
    data/external/source_registry.jsonl       页面级来源登记
    data/external/official_pets.jsonl         精灵(名称/编号/系别/种族值)
    data/external/official_skills.jsonl       技能(编号/系别/类型/威力/PP/速度/效果)
    data/external/official_type_relations.jsonl 属性相克关系
    data/external/official_status_effects.jsonl 异常状态证据
    data/external/official_weather_effects.jsonl 天气/环境效果证据
    data/external/official_battle_rules.jsonl  战斗规则证据
    data/external/source_snapshots/            原始快照(不进版本库, 见 .gitignore)

硬约束: 只读公开页面; 只存结构化字段 + 来源链接 + 必要证据; 不做整站镜像。
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sources import source_parser as P
from sources.official_sites import (LEVEL_A, LEVEL_C, get_site, site_by_url)
from sources.page_discovery import extract_pagination, extract_title
from sources.public_page_reader import fetch, save_snapshot, strip_tags
from sources.source_registry import SourceRecord, SourceRegistry, write_jsonl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "external")
SNAP_DIR = os.path.join(OUT_DIR, "source_snapshots")

#: 客户端属性表(spirit_conf.PropertyDes)的 21 项, 与 dvg 的 sx=1..21 一一对应。
ELEMENT_IDS = list(range(1, 22))

#: 需要拉详情页的技能(客户端存在同 ID 多条记录且内容冲突的)。
CONFLICT_SKILL_IDS = ("188", "1317", "1335", "1356", "1358", "1579")

#: 官方更新速递采集条数(最近若干周)。
BRIEF_COUNT = 12


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Collector:
    """采集器: 负责抓取、登记、解析与落盘。"""

    def __init__(self, offline: bool = False, snapshot_dir: str = SNAP_DIR):
        self.offline = offline
        self.snapshot_dir = snapshot_dir
        self.registry = SourceRegistry()
        self._snapshot_map: Dict[str, str] = {}
        self._cache: Dict[str, Any] = {}

    # ---------- 基础抓取 ----------
    def grab(self, url: str, method: str = "http_text") -> Tuple[Optional[bytes], str, str]:
        """返回 (原始字节, 页面标题, 采集时间); 失败时返回 (None, "", now)。"""
        if url in self._cache:
            body, title, at = self._cache[url]
            return body, title, at
        if self.offline:
            rel = self._snapshot_map.get(url)
            if not rel:
                return None, "", _now()
            path = os.path.join(os.path.dirname(self.snapshot_dir.rstrip(os.sep)),
                                rel.replace("/", os.sep))
            with open(path, "rb") as fh:
                body = fh.read()
            text = body.decode("utf-8", "replace")
            title = extract_title(text)
            at = _now()
            self._cache[url] = (body, title, at)
            return body, title, at
        try:
            res = fetch(url)
        except Exception as exc:
            print(f"  ! 抓取失败 {url}: {exc}")
            return None, "", _now()
        title = extract_title(res.text())
        rel = save_snapshot(res, self.snapshot_dir)
        self._snapshot_map[url] = rel
        self._cache[url] = (res.body, title, res.fetched_at)
        return res.body, title, res.fetched_at

    def register(self, url: str, title: str, collected_at: str, body: Optional[bytes],
                 method: str = "http_text", records: int = 0, note: str = "") -> None:
        """把一次采集登记进来源注册表。"""
        import hashlib
        site = site_by_url(url)
        digest = hashlib.sha256(body).hexdigest().upper() if body else "UNKNOWN"
        self.registry.add(SourceRecord(
            source_id=url,
            site_id=site.site_id,
            url=url,
            title=title,
            source_level=site.source_level,
            collected_at=collected_at,
            method=method,
            raw_sha256=digest,
            bytes=len(body) if body else 0,
            charset="utf-8",
            game_version="UNKNOWN",
            snapshot=self._snapshot_map.get(url),
            note=note,
            records_extracted=records,
        ))

    def provenance(self, url: str, title: str, collected_at: str,
                   excerpt: str = "", confidence: float = 0.5) -> Dict[str, Any]:
        site = site_by_url(url)
        return {
            "url": url,
            "title": title,
            "source_level": site.source_level,
            "collected_at": collected_at,
            "method": "http_text",
            "game_version": "UNKNOWN",
            "evidence": excerpt[:400],
            "confidence": confidence,
        }


    # ---------- 洛克小册子: 精灵 ----------
    def collect_spirits(self) -> List[Dict[str, Any]]:
        site = get_site("dvg_spirits")
        out: List[Dict[str, Any]] = []
        for sx in ELEMENT_IDS:
            base = site.query(f"sx={sx}")
            body, title, at = self.grab(base)
            if not body:
                continue
            html = body.decode("utf-8", "replace")
            pages = extract_pagination(html, base, r"spirits\.php\?sx=\d+[^\x22]*p=\d+")
            pages = [base] + [p for p in pages if p != base]
            records: List[Dict[str, Any]] = []
            for page_url in pages:
                pbody, ptitle, pat = self.grab(page_url)
                if not pbody:
                    continue
                recs = P.parse_dvg_spirit_cards(pbody.decode("utf-8", "replace"))
                records.extend(recs)
                self.register(page_url, ptitle or title, pat, pbody, records=len(recs))
            for rec in records:
                rec["source"] = self.provenance(base, title, at,
                                                excerpt=f"{rec.get('name')} 系别={rec.get('element_names')}",
                                                confidence=0.7)
                rec["collection_method"] = "http_text"
                rec["status"] = "ok"
                out.append(rec)
            print(f"  dvg spirits sx={sx}: {len(records)} 条")
        return out


    # ---------- 洛克小册子: 技能 ----------
    def collect_skills(self) -> List[Dict[str, Any]]:
        site = get_site("dvg_skills")
        out: List[Dict[str, Any]] = []
        for sx in ELEMENT_IDS:
            base = site.query(f"sx={sx}")
            body, title, at = self.grab(base)
            if not body:
                continue
            html = body.decode("utf-8", "replace")
            pages = extract_pagination(html, base, r"skills\.php\?sx=\d+[^\x22]*p=\d+")
            pages = [base] + [p for p in pages if p != base]
            records: List[Dict[str, Any]] = []
            for page_url in pages:
                pbody, ptitle, pat = self.grab(page_url)
                if not pbody:
                    continue
                recs = P.parse_dvg_skill_cards(pbody.decode("utf-8", "replace"))
                records.extend(recs)
                self.register(page_url, ptitle or title, pat, pbody, records=len(recs))
            for rec in records:
                rec["source"] = self.provenance(base, title, at,
                                                excerpt=f"{rec.get('name')} 威力={rec.get('power_raw')} PP={rec.get('pp_raw')}",
                                                confidence=0.7)
                rec["collection_method"] = "http_text"
                rec["status"] = "ok"
                out.append(rec)
            print(f"  dvg skills sx={sx}: {len(records)} 条")
        return out


    def collect_skill_details(self, skill_ids: List[str]) -> List[Dict[str, Any]]:
        site = get_site("dvg_skill_detail")
        out = []
        for sid in skill_ids:
            url = site.query(f"id={sid}")
            body, title, at = self.grab(url)
            if not body:
                continue
            rec = P.parse_dvg_skill_detail(body.decode("utf-8", "replace"))
            rec["source"] = self.provenance(url, title, at,
                                            excerpt=f"威力={rec.get('power_raw')} PP={rec.get('pp_raw')} 速度={rec.get('speed_raw')}",
                                            confidence=0.75)
            rec["collection_method"] = "http_text"
            rec["status"] = "ok"
            self.register(url, title, at, body, records=len(rec.get("owners", [])) + 1)
            out.append(rec)
            print(f"  dvg skill detail {sid}: power={rec.get('power_raw')}")
        return out


    # ---------- 4399 ----------
    def collect_type_relations(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        old_site = get_site("p4399_typechart")
        old_url = "https://news.4399.com/luoke/xk/old/"
        body, title, at = self.grab(old_url)
        if body:
            html = body.decode("gb18030", "replace")
            for rec in P.parse_4399_old_type_chart(html):
                rec["source"] = self.provenance(old_url, title, at,
                                                excerpt=f"{rec['element']} 克制={rec['counters']} 抵抗={rec['resists']}",
                                                confidence=0.6)
                rec["chart_version"] = "old"
                rec["collection_method"] = "http_text"
                rec["status"] = "ok"
                out.append(rec)
            self.register(old_url, title, at, body, records=len(out),
                          note="旧版属性相克表, 页面自带表头, 方向可确证")
        new_url = old_site.base_url
        body2, title2, at2 = self.grab(new_url)
        if body2:
            html2 = body2.decode("gb18030", "replace")
            observed = P.parse_4399_new_type_chart(html2)
            for rec in observed:
                rec["source"] = self.provenance(new_url, title2, at2,
                                                excerpt=f"{rec['element']} row1_resist={rec['row1_resist']} row1_counter={rec['row1_counter']}",
                                                confidence=0.5)
                rec["chart_version"] = "new"
                rec["collection_method"] = "http_text"
                rec["status"] = "observed"
                out.append(rec)
            self.register(new_url, title2, at2, body2, records=len(observed),
                          note="新版属性相克表(图片单元格), 无文字图例")
        return out


    def collect_4399_pets(self) -> List[Dict[str, Any]]:
        site = get_site("p4399_pets")
        url = site.base_url
        body, title, at = self.grab(url)
        if not body:
            return []
        recs = P.parse_4399_pet_index(body.decode("gb18030", "replace"))
        for rec in recs:
            rec["source"] = self.provenance(url, title, at,
                                            excerpt=f"{rec['name']} -> {rec['element_segment']}",
                                            confidence=0.55)
            rec["collection_method"] = "http_text"
            rec["status"] = "ok"
        self.register(url, title, at, body, records=len(recs))
        print(f"  4399 宠物索引: {len(recs)} 条")
        return recs


    # ---------- 官方更新速递 ----------
    def collect_official_briefs(self, count: int = BRIEF_COUNT) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
        index_site = get_site("official_news_index")
        index_url = index_site.url("list_1.shtml")
        body, title, at = self.grab(index_url)
        briefs: List[Dict[str, Any]] = []
        rules: List[Dict[str, Any]] = []
        statuses: List[Dict[str, Any]] = []
        weathers: List[Dict[str, Any]] = []
        if not body:
            return briefs, rules, statuses, weathers
        html = body.decode("gb18030", "replace")
        import re
        item_urls = []
        for m in re.finditer(r'href="([^"]*m8584/\d+/\d+\.shtml)"', html):
            u = m.group(1)
            if u.startswith("/"):
                u = "https://roco.qq.com" + u
            if u not in item_urls:
                item_urls.append(u)
        self.register(index_url, title, at, body, records=len(item_urls))
        for url in item_urls[:count]:
            b, t, a = self.grab(url)
            if not b:
                continue
            rec = P.parse_official_update_brief(b.decode("gb18030", "replace"))
            prov = self.provenance(url, t, a, confidence=0.9)
            prov["method"] = "http_text"
            rec["source"] = prov
            rec["collection_method"] = "http_text"
            rec["status"] = "ok"
            briefs.append(rec)
            self.register(url, t, a, b, records=1)
            for name in rec.get("participating_elements", []):
                rules.append({"entity_type": "battle_rule",
                              "rule_kind": "ladder_element_rotation",
                              "element_name": name,
                              "detail": "官方更新速递中的参赛系别",
                              "source": prov, "confidence": 0.9, "status": "ok"})
            for pet in rec.get("banned_spirits", []):
                rules.append({"entity_type": "battle_rule",
                              "rule_kind": "ladder_banned_spirit",
                              "spirit_name": pet,
                              "detail": "官方更新速递中的禁赛宠物名单",
                              "source": prov, "confidence": 0.9, "status": "ok"})
            for w in rec.get("weather_mentions", []):
                weathers.append({"entity_type": "weather_effect",
                                 "name": w,
                                 "detail": "官方更新速递中出现的天气/环境关键词",
                                 "source": prov, "confidence": 0.6, "status": "evidence_only"})
            for s in rec.get("status_mentions", []):
                statuses.append({"entity_type": "status_effect",
                                 "name": s,
                                 "detail": "官方更新速递中出现的异常状态关键词",
                                 "source": prov, "confidence": 0.6, "status": "evidence_only"})
            print("  官方速递", url.rsplit("/", 1)[-1], "系别", rec.get("participating_elements"), "禁赛", len(rec.get("banned_spirits", [])), "只")
        return briefs, rules, statuses, weathers



    # ---------- 状态 / 天气 证据挖掘 ----------
    def mine_effect_evidence(self, skills: List[Dict[str, Any]], briefs: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """从公开技能的技能说明与官方速递里挖出异常状态 / 天气效果证据。

        只记录"出现过这个词 + 出自哪个技能/哪篇公告 + 原文片段",
        不推断触发条件、持续回合与倍率(那些仍为 UNKNOWN)。
        """
        statuses: List[Dict[str, Any]] = []
        weathers: List[Dict[str, Any]] = []
        status_words = ("睡眠", "麻醉", "烧伤", "冰冻", "中毒", "剧毒", "混乱",
                        "恐惧", "寄生", "诅咒", "迷惑", "恶梦", "束缚")
        weather_words = ("暴晒", "阴雨", "小雨", "大雨", "雨天", "霜冰", "雪天",
                         "高温", "干燥", "晴朗", "雷暴", "伏天", "梦境环境",
                         "沃土环境", "天气")
        for rec in skills:
            desc = str(rec.get("description") or "")
            if not desc:
                continue
            src = rec.get("source") or {}
            for word in status_words:
                if word in desc:
                    statuses.append({"entity_type": "status_effect",
                                     "name": word,
                                     "evidence_kind": "skill_description",
                                     "skill_id": rec.get("entity_id"),
                                     "skill_name": rec.get("name"),
                                     "detail": desc[:300],
                                     "source": src, "confidence": 0.5,
                                     "status": "evidence_only"})
            for word in weather_words:
                if word in desc:
                    weathers.append({"entity_type": "weather_effect",
                                     "name": word,
                                     "evidence_kind": "skill_description",
                                     "skill_id": rec.get("entity_id"),
                                     "skill_name": rec.get("name"),
                                     "detail": desc[:300],
                                     "source": src, "confidence": 0.5,
                                     "status": "evidence_only"})
        for rec in briefs:
            src = rec.get("source") or {}
            for word in rec.get("status_mentions", []):
                statuses.append({"entity_type": "status_effect", "name": word,
                                 "evidence_kind": "official_brief",
                                 "detail": "官方更新速递正文出现该异常状态关键词",
                                 "source": src, "confidence": 0.6,
                                 "status": "evidence_only"})
            for word in rec.get("weather_mentions", []):
                weathers.append({"entity_type": "weather_effect", "name": word,
                                 "evidence_kind": "official_brief",
                                 "detail": "官方更新速递正文出现该天气关键词",
                                 "source": src, "confidence": 0.6,
                                 "status": "evidence_only"})
        return statuses, weathers


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="洛克王国公开资料采集器")
    ap.add_argument("--offline", action="store_true", help="用已有快照离线重放")
    ap.add_argument("--briefs", type=int, default=BRIEF_COUNT, help="采集官方更新速递条数")
    args = ap.parse_args(argv)

    c = Collector(offline=args.offline)
    print("== 洛克小册子: 精灵 ==")
    pets = c.collect_spirits()
    print("== 洛克小册子: 技能 ==")
    skills = c.collect_skills()
    print("== 洛克小册子: 冲突技能详情 ==")
    details = c.collect_skill_details(list(CONFLICT_SKILL_IDS))
    print("== 4399: 属性相克 ==")
    relations = c.collect_type_relations()
    print("== 4399: 宠物索引 ==")
    pets_4399 = c.collect_4399_pets()
    print("== 官方更新速递 ==")
    briefs, rules, statuses, weathers = c.collect_official_briefs(args.briefs)
    mined_status, mined_weather = c.mine_effect_evidence(skills + details, briefs)
    statuses += mined_status
    weathers += mined_weather

    os.makedirs(OUT_DIR, exist_ok=True)
    write_jsonl(os.path.join(OUT_DIR, "official_pets.jsonl"),
                pets + pets_4399)
    write_jsonl(os.path.join(OUT_DIR, "official_skills.jsonl"), skills + details)
    write_jsonl(os.path.join(OUT_DIR, "official_type_relations.jsonl"), relations)
    write_jsonl(os.path.join(OUT_DIR, "official_battle_rules.jsonl"), rules)
    write_jsonl(os.path.join(OUT_DIR, "official_status_effects.jsonl"), statuses)
    write_jsonl(os.path.join(OUT_DIR, "official_weather_effects.jsonl"), weathers)
    c.registry.write_jsonl(os.path.join(OUT_DIR, "source_registry.jsonl"))
    print()
    print("精灵记录:", len(pets) + len(pets_4399),
          "| 技能记录:", len(skills) + len(details),
          "| 相克记录:", len(relations),
          "| 规则:", len(rules),
          "| 状态:", len(statuses),
          "| 天气:", len(weathers))
    print("来源登记:", len(c.registry.records), c.registry.counts_by_level())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
