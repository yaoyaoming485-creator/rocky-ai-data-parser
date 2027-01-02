"""社区知识查询接口(V3.3)。

独立于现有 battle/recommender.py, **不修改原有确定性计算**;
推荐引擎暂时只使用已验证(verified)的事实。

能力:
    1. 按技能名查最新已验证效果
    2. 查技能历史版本
    3. 按精灵名查血脉与技能机制
    4. 查指定日期的天梯系别与禁赛名单
    5. 查相似阵容的实战案例
    6. 查每条事实的来源与置信度
    7. 输出冲突事实与待确认事实
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Sequence

from knowledge.community_registry import COMMUNITY_DIR, FACT_FILES, PATCH_FILE, load_jsonl
from knowledge.community_schema import (STATUS_CONFLICT, STATUS_PENDING,
                                          STATUS_VERIFIED)


class CommunityKnowledge:
    """社区知识查询。"""

    def __init__(self, community_dir: str = ""):
        self.dir = community_dir or COMMUNITY_DIR
        self._facts: List[Dict[str, Any]] = []
        for path in FACT_FILES.values():
            local = os.path.join(self.dir, os.path.basename(path))
            self._facts.extend(load_jsonl(local))
        self._patches = load_jsonl(os.path.join(self.dir, os.path.basename(PATCH_FILE)))
        self._samples = load_jsonl(os.path.join(self.dir, "battle_samples.jsonl"))
        self._videos = load_jsonl(os.path.join(self.dir, "video_registry.jsonl"))

    # ---------- 1. 技能最新效果 ----------
    def latest_skill_effect(self, name: str, verified_only: bool = True) -> Optional[Dict[str, Any]]:
        """按技能名取最新一条效果事实(默认只给已验证的)。"""
        rows = [f for f in self._facts
                if f.get("entity_type") == "skill" and f.get("fact_type") == "skill_effect"
                and (f.get("entity_name") == name or f.get("entity_id") == name)]
        if verified_only:
            # 严格只给已验证事实; 没有已验证事实时返回 None, 不拿待确认内容充数。
            rows = [f for f in rows if f.get("verification_status") == STATUS_VERIFIED]
        if not rows:
            return None
        rows.sort(key=lambda f: (f.get("posted_at") or "", f.get("collected_at") or ""))
        return rows[-1]

    # ---------- 2. 技能历史版本 ----------
    def skill_history(self, name: str) -> List[Dict[str, Any]]:
        """返回该技能的版本历史条目(旧值/新值/来源分别保存)。"""
        return [p for p in self._patches
                if p.get("entity_name") == name or p.get("entity_id") == name]

    # ---------- 3. 精灵机制 ----------
    def spirit_mechanics(self, name: str) -> List[Dict[str, Any]]:
        """按精灵名查血脉 / 被动 / 免疫 / 相关技能等事实。"""
        return [f for f in self._facts
                if f.get("entity_type") == "spirit"
                and (f.get("entity_name") == name or f.get("entity_id") == name)]

    # ---------- 4. 天梯环境 ----------
    def ladder_rotation(self, date: str = "") -> List[Dict[str, Any]]:
        """查天梯系别 / 禁赛名单 / 限制; 给日期时只返回该日期附近的记录。"""
        rows = [f for f in self._facts if f.get("entity_type") == "ladder_rotation"]
        if not date:
            return rows
        near = [f for f in rows
                 if (date in (f.get("fact_value") or "")
                     or date in (f.get("evidence") or "")
                     or date in (f.get("posted_at") or ""))]
        return near or rows

    # ---------- 5. 相似阵容实战案例 ----------
    def similar_battle_samples(self, tags: Sequence[str] = (),
                             spirit: str = "") -> List[Dict[str, Any]]:
        """按标签或精灵名查实战样本。"""
        wanted = set(tags or [])
        out = []
        for sample in self._samples:
            if spirit and spirit not in json.dumps(sample, ensure_ascii=False):
                continue
            if wanted:
                got = set(sample.get("tactical_tags") or [])
                if not (wanted & got):
                    continue
            out.append(sample)
        return out

    # ---------- 6. 事实的来源与置信度 ----------
    def fact_sources(self, fact: Dict[str, Any]) -> Dict[str, Any]:
        """把一条事实的出处整理出来。"""
        if not fact:
            return {}
        return {
            "source_url": fact.get("source_url"),
            "thread_id": fact.get("thread_id"),
            "post_id": fact.get("post_id"),
            "page": fact.get("page"),
            "floor": fact.get("floor"),
            "author": fact.get("author"),
            "posted_at": fact.get("posted_at"),
            "edited_at": fact.get("edited_at"),
            "collected_at": fact.get("collected_at"),
            "source_level": fact.get("source_level"),
            "raw_sha256": fact.get("raw_sha256"),
            "confidence": fact.get("confidence"),
            "verification_status": fact.get("verification_status"),
        }

    # ---------- 7. 冲突与待确认 ----------
    def conflicts(self) -> List[Dict[str, Any]]:
        """同一实体同一字段存在多个不同取值的冲突事实。"""
        groups: Dict[str, Dict[str, set]] = {}
        for fact in self._facts:
            if fact.get("verification_status") == STATUS_CONFLICT:
                key = "{}|{}|{}".format(fact.get("entity_type"), fact.get("entity_id"),
                        fact.get("fact_type"))
                groups.setdefault(key, {}).setdefault("values", set()).add(str(fact.get("fact_value")))
                groups[key]["fact"] = fact
        out = []
        for key, info in groups.items():
            if len(info.get("values", set())) > 1:
                out.append({"key": key, "values": sorted(info["values"]),
                            "fact": info["fact"]})
        return out

    def pending(self) -> List[Dict[str, Any]]:
        """待人工确认的事实。"""
        return [f for f in self._facts if f.get("verification_status") == STATUS_PENDING]

    # ---------- 其它 ----------
    def facts(self) -> List[Dict[str, Any]]:
        return list(self._facts)

    def videos(self) -> List[Dict[str, Any]]:
        return list(self._videos)

    def stats(self) -> Dict[str, Any]:
        by_type: Dict[str, int] = {}
        for fact in self._facts:
            key = str(fact.get("entity_type"))
            by_type[key] = by_type.get(key, 0) + 1
        return {"facts": len(self._facts), "by_entity_type": by_type,
                "patches": len(self._patches), "samples": len(self._samples),
                "videos": len(self._videos),
                "pending": len(self.pending()),
                "conflicts": len(self.conflicts())}


__all__ = ["CommunityKnowledge"]
