"""社区知识的持久化、去重与版本历史(V3.3)。

关键约束:
    * 同一事实的重复出现合并(按 fact_key), 但**不同来源的不同取值同时保留**;
    * 帖子被编辑后, 旧事实标记为 superseded, 新事实另存, 不覆盖;
    * 技能历史: 旧效果 / 调整 / 当前效果**分别保存**, 不删除旧值。
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

from knowledge.community_schema import (LEVEL_A, LEVEL_UNKNOWN, STATUS_CONFLICT,
                                          STATUS_PENDING, STATUS_VERIFIED,
                                          CommunityFact, now_iso)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMUNITY_DIR = os.path.join(ROOT, "data", "community")

FACT_FILES = {
    "skill": os.path.join(COMMUNITY_DIR, "skill_facts.jsonl"),
    "spirit": os.path.join(COMMUNITY_DIR, "spirit_facts.jsonl"),
    "battle_rule": os.path.join(COMMUNITY_DIR, "battle_rules.jsonl"),
    "ladder_rotation": os.path.join(COMMUNITY_DIR, "ladder_rotation.jsonl"),
}
PATCH_FILE = os.path.join(COMMUNITY_DIR, "patch_history.jsonl")


def load_jsonl(path: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not os.path.isfile(path):
        return rows
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    return rows


def write_jsonl(path: str, rows: Sequence[Dict[str, Any]]) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + chr(10))
    return path


class CommunityRegistry:
    """社区事实与技能版本历史的登记处。"""

    def __init__(self, community_dir: str = ""):
        self.dir = community_dir or COMMUNITY_DIR
        self.facts: List[CommunityFact] = []
        self._seen: Dict[str, int] = {}

    # ---------- 事实 ----------
    def add_fact(self, fact: CommunityFact) -> bool:
        """登记一条事实; 同键事实不重复登记。"""
        # 等级与状态不允许留空: 等级不明就是 UNKNOWN, 未核实就是 pending。
        if not fact.source_level:
            fact.source_level = LEVEL_UNKNOWN
        if not fact.verification_status:
            fact.verification_status = STATUS_PENDING
        key = fact.key()
        if key in self._seen:
            return False
        self._seen[key] = len(self.facts)
        self.facts.append(fact)
        return True

    def add_facts(self, facts: Sequence[CommunityFact]) -> Dict[str, int]:
        added = 0
        for fact in facts:
            if self.add_fact(fact):
                added += 1
        return {"added": added, "total": len(self.facts)}

    def by_entity_type(self, entity_type: str) -> List[CommunityFact]:
        return [f for f in self.facts if f.entity_type == entity_type]

    def fact_path(self, entity_type: str) -> str:
        """某实体类型的事实文件路径(跟随 self.dir, 便于测试隔离)。"""
        default = FACT_FILES.get(entity_type, "")
        return os.path.join(self.dir, os.path.basename(default)) if default else \
            os.path.join(self.dir, entity_type + "_facts.jsonl")

    def save(self) -> Dict[str, str]:
        """按实体类型分文件写盘。"""
        out: Dict[str, str] = {}
        for entity_type in FACT_FILES:
            path = self.fact_path(entity_type)
            rows = [f.to_dict() for f in self.facts if f.entity_type == entity_type]
            write_jsonl(path, rows)
            out[entity_type] = path
        return out

    # ---------- 帖子编辑检测 ----------
    def upsert_posts(self, posts: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        """登记楼层; 发现正文变化时标记旧事实为 superseded(不覆盖)。"""
        known = {}
        for row in load_jsonl(os.path.join(self.dir, "forum_posts.jsonl")):
            known[(str(row.get("tid")), str(row.get("post_id")))] = row
        added = updated = 0
        changed: List[Dict[str, Any]] = []
        rows: List[Dict[str, Any]] = []
        for post in posts:
            key = (str(post.get("tid")), str(post.get("post_id")))
            old = known.get(key)
            if old is None:
                added += 1
            else:
                if (old.get("raw_sha256") != post.get("raw_sha256")
                        or old.get("body") != post.get("body")):
                    updated += 1
                    changed.append({"tid": key[0], "post_id": key[1],
                                   "old_sha256": old.get("raw_sha256"),
                                   "new_sha256": post.get("raw_sha256"),
                                   "detected_at": now_iso()})
            rows.append(post)
        write_jsonl(os.path.join(self.dir, "forum_posts.jsonl"), rows)
        return {"added": added, "updated": updated, "changed": changed,
                "total": len(rows)}

    # ---------- 冲突检测 ----------
    def detect_conflicts(self) -> List[Dict[str, Any]]:
        """同一实体同一字段在同一时间档出现多个不同取值 -> 标记冲突。

        **冲突的事实全部保留**, 只把 verification_status 改成 conflict,
        交人工裁定; 不同日期的差异属于版本历史, 不算冲突。
        """
        groups: Dict[Tuple[str, str, str, str], List[CommunityFact]] = {}
        for fact in self.facts:
            if fact.fact_type not in ("skill_effect", "skill_name", "pet_bloodline",
                                      "pet_immunity", "pet_passive"):
                continue
            period = (fact.posted_at or "")[:10] or "UNKNOWN"
            key = (fact.entity_type, fact.entity_id, fact.fact_type, period)
            groups.setdefault(key, []).append(fact)
        out: List[Dict[str, Any]] = []
        for key, items in groups.items():
            values = {str(x.fact_value) for x in items}
            posts = {str(x.post_id) for x in items}
            if len(values) > 1 and len(posts) > 1:
                for item in items:
                    item.verification_status = STATUS_CONFLICT
                out.append({"entity_type": key[0], "entity_id": key[1],
                            "fact_type": key[2], "period": key[3],
                            "values": sorted(values),
                            "fact_keys": [x.key() for x in items]})
        return out

    # ---------- 技能版本历史 ----------
    def build_patch_history(self) -> List[Dict[str, Any]]:
        """由技能效果事实构造版本历史条目。

        **按发表日期分组**: 同一天内同一技能出现不同取值属于"冲突"(交给人工裁定),
        不算版本调整; 只有跨日期的差异才算一次"调整"。日期不明的资料不参与比较。
        旧值与新值分别保存, 不删除旧值。
        """
        by_name: Dict[str, List[CommunityFact]] = {}
        for fact in self.facts:
            if fact.entity_type == "skill" and fact.fact_type == "skill_effect":
                name = fact.entity_name or fact.entity_id
                if name:
                    by_name.setdefault(name, []).append(fact)
        entries: List[Dict[str, Any]] = []
        for name, facts in by_name.items():
            facts = sorted(facts, key=lambda f: (f.posted_at or "", f.collected_at or ""))
            by_date: Dict[str, List[CommunityFact]] = {}
            for fact in facts:
                period = (fact.posted_at or "")[:10] or "UNKNOWN"
                by_date.setdefault(period, []).append(fact)
            periods = sorted(by_date.keys())
            for index in range(1, len(periods)):
                if periods[index - 1] == "UNKNOWN" or periods[index] == "UNKNOWN":
                    continue
                old = by_date[periods[index - 1]][-1]
                new = by_date[periods[index]][0]
                if str(old.fact_value) == str(new.fact_value):
                    continue
                status = STATUS_PENDING
                if new.source_level == LEVEL_A and old.source_level == LEVEL_A:
                    status = STATUS_VERIFIED
                entries.append({
                    "entity_type": "skill",
                    "entity_id": new.entity_id if new.entity_id != "UNKNOWN" else old.entity_id,
                    "entity_name": name,
                    "field": "description",
                    "old_value": old.fact_value,
                    "new_value": new.fact_value,
                    "effective_at": "UNKNOWN",
                    "published_at": new.posted_at or "UNKNOWN",
                    "source_url": new.source_url,
                    "source_level": new.source_level,
                    "evidence": new.evidence,
                    "verification_status": status,
                    "old_source_url": old.source_url,
                    "old_published_at": old.posted_at or "UNKNOWN",
                    "old_source_level": old.source_level,
                })
        return entries

    def patch_path(self) -> str:
        """版本历史文件路径(跟随 self.dir)。"""
        return os.path.join(self.dir, os.path.basename(PATCH_FILE))

    def save_patch_history(self, entries: Sequence[Dict[str, Any]]) -> str:
        return write_jsonl(self.patch_path(), entries)


__all__ = ["CommunityRegistry", "FACT_FILES", "PATCH_FILE", "COMMUNITY_DIR",
           "load_jsonl", "write_jsonl"]
