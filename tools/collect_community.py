"""社区知识库采集流水线(V3.3)。

用法:
    python tools/collect_community.py --watch-pages 5 --extra-threads 12

产出 data/community/*.jsonl; 原始页面快照落在 data/community/cache/(gitignored)。
"""

from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from knowledge.community_extractor import CommunityExtractor, NameIndex
from knowledge.community_registry import CommunityRegistry, write_jsonl
from knowledge.community_schema import classify_source_level
from knowledge.pet_database import PetDatabase
from knowledge.skill_database import SkillDatabase
from knowledge.status_database import CLIENT_STATUS_NAMES
from knowledge.weather_database import WeatherDatabase
from sources import forum_sites
from sources.community_video import BilibiliClient, build_battle_samples
from sources.discuz_reader import DiscuzReader
from sources.forum_collector import (COMMUNITY_DIR, ForumCollector, POSTS_FILE,
                                    THREADS_FILE)

#: 首批候选 B 站视频(bvid, uploader 名, uploader uid)。
#: 名字相近的不同 UP 主**不合并**, 以 uid 为准。
VIDEO_CANDIDATES = (
    ("BV1fm2FzAE5y", "路边一条小维", "393236657"),
    ("BV1Ye411X7Ms", "路边一条小维", "393236657"),
    ("BV1s5SMzzErX", "徐风Shine", "375705190"),
    ("BV1wv2rzWEbs", "徐风Shine", "375705190"),
    ("BV1C2421c7kw", "小年福", "1494688754"),
    ("BV1MeUzB5Ep7", "roco橙子", "1365716070"),
    ("BV16a2jzEES", "roco安琪", "406292543"),
)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="社区知识库采集")
    ap.add_argument("--watch-pages", type=int, default=5, help="分类页采集页数")
    ap.add_argument("--extra-threads", type=int, default=12, help="额外采集的近期主题数")
    ap.add_argument("--max-thread-pages", type=int, default=0, help="单个主题最大页数, 0 = 全部")
    ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--offline", action="store_true",
                    help="只用本地快照重放, 不再访问论坛(断点续采)")
    args = ap.parse_args(argv)

    reader = DiscuzReader(snapshot_dir=os.path.join(COMMUNITY_DIR, "cache", "forum"),
                          min_interval=forum_sites.MIN_INTERVAL_SECONDS,
                          offline=args.offline)
    collector = ForumCollector(reader=reader)

    print("[1/5] 扫描分类页, 自动发现主题 ...")
    discovery = collector.discover_threads(max_pages=args.watch_pages)
    threads = discovery["threads"]
    moderators = discovery["moderators"]
    print("      分类页 {} 页, 发现主题 {} 个, 版主 {} 位".format(
        len(discovery["pages"]), len(threads), len(moderators)))

    print("[2/5] 采集重点主题楼层 ...")
    targets = [dict(item) for item in forum_sites.TARGET_THREADS]
    extra = [t for t in threads if t["tid"] not in forum_sites.TARGET_TIDS]
    extra.sort(key=lambda t: (t.get("last_post_at") or "", t.get("posted_at") or ""), reverse=True)
    picked = extra[:args.extra_threads]
    thread_rows = []
    post_rows = []
    topic_report = []
    for item in targets:
        res = collector.collect_thread(item["tid"], item["expected"],
                                         max_pages=args.max_thread_pages)
        topic_report.append(res)
        post_rows.extend(res.get("post_rows", []))
        print("      tid={} 标题匹配={} 页数={} 楼层={} {}".format(
            item["tid"], res.get("title_matches"), len(res.get("pages", [])),
            res.get("posts"), (res.get("actual_title") or "")[:34]))
    for item in picked:
        res = collector.collect_thread(item["tid"], "", max_pages=1)
        topic_report.append(res)
        post_rows.extend(res.get("post_rows", []))

    by_tid = {str(t.get("tid")): t for t in threads}
    actual_titles = {str(r["tid"]): r.get("actual_title", "") for r in topic_report
                     if r.get("actual_title")}
    for res in topic_report:
        row = dict(by_tid.get(res["tid"], {}))
        row.setdefault("tid", res["tid"])
        row["actual_title"] = res.get("actual_title", "")
        row["expected_title"] = res.get("expected_title", "")
        row["title_matches"] = res.get("title_matches")
        row["pages_collected"] = len(res.get("pages", []))
        row["posts_collected"] = res.get("posts", 0)
        row["collection_errors"] = res.get("errors", [])
        thread_rows.append(row)
    write_jsonl(THREADS_FILE, thread_rows)
    write_jsonl(POSTS_FILE, post_rows)
    print("      主题记录 {} 条, 楼层记录 {} 条".format(len(thread_rows), len(post_rows)))

    print("[3/5] 抽取结构化事实 ...")
    pets = PetDatabase()
    skills = SkillDatabase()
    weather = WeatherDatabase()
    index = NameIndex(skills_db=skills, pets_db=pets)
    extractor = CommunityExtractor(index, CLIENT_STATUS_NAMES, weather.names())
    registry = CommunityRegistry()
    levels = {}
    for post in post_rows:
        tid = str(post.get("tid"))
        thread = by_tid.get(tid, {})
        # 分类页行里可能没有标题(重点主题不一定出现在筛选页),
        # 必须用采集到的真实标题, 否则官方公告会被降级成普通帖子。
        title = actual_titles.get(tid) or thread.get("title") or ""
        level = classify_source_level(title, post.get("author", ""),
                                      bool(post.get("is_moderator")), moderators)
        levels[level] = levels.get(level, 0) + 1
        registry.add_facts(extractor.extract_post_facts(post, thread, level))
    conflicts = registry.detect_conflicts()
    registry.save()
    print("      事实 {} 条, 来源等级分布 {}".format(len(registry.facts), levels))
    print("      冲突事实组 {} 组(全部保留, 交人工裁定)".format(len(conflicts)))

    print("[4/5] 构造技能版本历史 ...")
    patches = registry.build_patch_history()
    registry.save_patch_history(patches)
    print("      版本历史条目 {} 条".format(len(patches)))

    print("[5/5] 登记 B 站视频资料 ...")
    video_rows = []
    sample_rows = []
    if not args.no_video:
        cli = BilibiliClient(min_interval=2.0)
        for bvid, uploader, uid in VIDEO_CANDIDATES:
            meta = cli.fetch_video(bvid)
            if not meta.uploader:
                meta.uploader = uploader
                meta.uploader_uid = uid
                meta.collection_status = "metadata_fallback"
                meta.note = (meta.note or "") + "; \u8be6\u60c5\u63a5\u53e3\u672a\u53d6\u5230, \u4f7f\u7528\u516c\u5f00\u641c\u7d22\u63a5\u53e3\u7684\u5143\u6570\u636e"
            samples = []
            if meta.collection_status == "collected" and meta.cid:
                # 只有公开字幕能支撑回合记录; 没有字幕就一条都不生成。
                subtitle = cli.fetch_subtitles(bvid, meta.cid)
                meta.subtitle_available = bool(subtitle)
                samples = build_battle_samples(meta, subtitle)
                sample_rows.extend(samples)
            video_rows.append(meta.to_dict())
            print("      {} | {} | status={} | 字幕={} | 回合样本={}".format(
                bvid, meta.uploader, meta.collection_status,
                "有" if meta.subtitle_available else "无", len(samples)))
    write_jsonl(os.path.join(COMMUNITY_DIR, "video_registry.jsonl"), video_rows)
    write_jsonl(os.path.join(COMMUNITY_DIR, "battle_samples.jsonl"), sample_rows)

    summary = {
        "threads_discovered": len(threads),
        "category_pages": discovery["pages"],
        "moderators": moderators,
        "threads_collected": len(thread_rows),
        "posts_collected": len(post_rows),
        "facts": len(registry.facts),
        "source_levels": levels,
        "patches": len(patches),
        "conflicts": len(conflicts),
        "videos": len(video_rows),
        "battle_samples": len(sample_rows),
        "errors": collector.errors + cli.errors if not args.no_video else collector.errors,
        "topics": [{"tid": r["tid"], "expected": r.get("expected_title"),
                   "actual": r.get("actual_title"),
                   "title_matches": r.get("title_matches"),
                   "pages": len(r.get("pages", [])), "posts": r.get("posts"),
                   "errors": r.get("errors", [])} for r in topic_report],
    }
    with open(os.path.join(COMMUNITY_DIR, "collection_summary.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    print()
    print("采集完成:", json.dumps({k: v for k, v in summary.items() if k != "topics"},
                            ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
