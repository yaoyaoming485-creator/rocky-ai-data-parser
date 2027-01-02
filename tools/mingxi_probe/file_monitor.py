"""明曦本地文件变化监测(只读)。

只做三件事:
    1. 给目录拍快照(路径 / 大小 / 修改时间 / 类别);
    2. 比较两份快照, 区分**新增 / 修改 / 删除**;
    3. 在给定时间窗内持续监测, 产出事件时间线。

不解析任何未知私有协议, 不写入被监测目录。
"""
from __future__ import annotations

import hashlib
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

#: 文件类别(只按扩展名/名字判断, 不读内容)。
CATEGORY_RULES = (
    (".config", "config"),
    (".xml", "xml_config"),
    (".json", "json"),
    (".log", "log"),
    (".txt", "text"),
    (".png", "image"),
    (".jpg", "image"),
    (".jpeg", "image"),
    (".gif", "image"),
    (".webp", "image"),
    (".swf", "flash"),
    (".mp4", "video"),
    (".dat", "binary"),
    (".bin", "binary"),
    (".db", "database"),
    (".sqlite", "database"),
)

#: 名字里出现这些词的文件, 归为"疑似战斗记录/回放"。
BATTLE_RECORD_HINTS = ("battle_record", "battlerecord", "battle-replay", "replay",
                        "record", "watch", "fightlog", "battle_log")

#: 已知的**静态**配置文件(不是战斗记录, 不能被名字关键词误判)。
STATIC_CONFIG_NAMES = ("combatconfig.xml", "angelconfig.xml", "laddermatchconfig.xml",
                        "mxmicroclient.config")


@dataclass
class FileEntry:
    """一个文件的快照条目。"""

    path: str
    size: int
    mtime: float
    category: str = "other"
    battle_related: bool = False

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["mtime_iso"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.mtime))
        return d


def categorize(name: str) -> str:
    """按名字/扩展名给文件分类(不看内容)。"""
    low = name.lower()
    for ext, cat in CATEGORY_RULES:
        if low.endswith(ext):
            return cat
    return "other"


def sniff_category(path: str) -> str:
    """文件名没有扩展名时(如缓存里的素材), 看文件头识别类型。

    只读前几个字节, 不解析内容。
    """
    try:
        with open(path, "rb") as fh:
            head = fh.read(12)
    except OSError:
        return "other"
    png = bytes([0x89]) + b"PNG\r\n\x1a\n"
    if head.startswith(png):
        return "image"
    if head.startswith(bytes([0xFF, 0xD8, 0xFF])):
        return "image"
    if head.startswith(b"GIF8"):
        return "image"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "image"
    if head.startswith(b"FWS"):
        return "flash"
    if head[:1] == b"<":
        return "xml_config"
    if head[:1] == b"{":
        return "json"
    return "other"


def is_battle_related(name: str) -> bool:
    """名字是否疑似与战斗记录/回放相关。

    已知静态配置(如 CombatConfig.xml)不算战斗记录。
    """
    low = name.lower()
    if low in STATIC_CONFIG_NAMES:
        return False
    return any(hint in low for hint in BATTLE_RECORD_HINTS)


def _iter_files(paths: Sequence[str]) -> Iterable[str]:
    for base in paths:
        if not os.path.isdir(base):
            continue
        for rootd, dirs, files in os.walk(base):
            for name in files:
                yield os.path.join(rootd, name)


def snapshot(paths: Sequence[str]) -> Dict[str, FileEntry]:
    """给一批目录拍快照。"""
    out: Dict[str, FileEntry] = {}
    for path in _iter_files(paths):
        try:
            st = os.stat(path)
        except OSError:
            continue
        name = os.path.basename(path)
        category = categorize(name)
        if category == "other":
            category = sniff_category(path)
        out[path] = FileEntry(path=path, size=st.st_size, mtime=st.st_mtime,
                             category=category,
                             battle_related=is_battle_related(name))
    return out


def diff(before: Dict[str, FileEntry], after: Dict[str, FileEntry]) -> Dict[str, List[Dict[str, Any]]]:
    """比较两份快照, 区分新增 / 修改 / 删除。"""
    before_paths = set(before)
    after_paths = set(after)
    added = []
    modified = []
    removed = []
    for path in sorted(after_paths - before_paths):
        added.append(after[path].to_dict())
    for path in sorted(before_paths - after_paths):
        removed.append(before[path].to_dict())
    for path in sorted(before_paths & after_paths):
        b = before[path]
        a = after[path]
        if b.size != a.size or abs(b.mtime - a.mtime) > 0.001:
            item = a.to_dict()
            item["previous_size"] = b.size
            item["previous_mtime"] = b.mtime
            item["size_delta"] = a.size - b.size
            modified.append(item)
    return {"added": added, "modified": modified, "removed": removed}


def summarize(difference: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """把差异汇总成计数与"疑似战斗记录"清单。"""
    battle = []
    for kind in ("added", "modified", "removed"):
        for item in difference.get(kind, []):
            if item.get("battle_related"):
                battle.append(dict(item, change=kind))
    return {"added": len(difference.get("added", [])),
            "modified": len(difference.get("modified", [])),
            "removed": len(difference.get("removed", [])),
            "battle_related_changes": battle}


def watch(paths: Sequence[str], duration: float = 15.0,
          interval: float = 1.0) -> Dict[str, Any]:
    """在时间窗内持续监测, 返回事件时间线。

    只读: 每轮只 stat 文件, 不打开也不修改。
    """
    started = time.time()
    base = snapshot(paths)
    events: List[Dict[str, Any]] = []
    rounds = 0
    while True:
        time.sleep(min(interval, max(duration, 0.1)))
        rounds += 1
        now = snapshot(paths)
        difference = diff(base, now)
        for kind in ("added", "modified", "removed"):
            for item in difference.get(kind, []):
                events.append({"at": time.strftime("%H:%M:%S"), "change": kind,
                               "path": item.get("path"), "size": item.get("size"),
                               "category": item.get("category"),
                               "battle_related": item.get("battle_related", False)})
        if difference["added"] or difference["modified"] or difference["removed"]:
            base = now
        if time.time() - started >= duration:
            break
    final = snapshot(paths)
    return {"duration_seconds": round(time.time() - started, 1), "rounds": rounds,
            "events": events, "summary": summarize(diff(base, final)),
            "final_file_count": len(final)}


__all__ = ["FileEntry", "categorize", "sniff_category", "is_battle_related", "snapshot", "diff",
           "summarize", "watch", "CATEGORY_RULES", "BATTLE_RECORD_HINTS"]
