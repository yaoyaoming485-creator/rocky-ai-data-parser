"""来源注册表: 每条外部数据的出处、等级、采集时间与证据。

任务书要求每条采集数据必须能回答:
    * 来自哪个 URL;
    * 页面标题;
    * 采集日期与时间;
    * 页面/游戏版本(无法确认则 UNKNOWN);
    * 原始文字或证据摘要;
    * 解析后的标准化字段;
    * 来源等级 A/B/C;
    * 采集方式;
    * 字段级置信度;
    * 是否存在冲突。

本模块负责"页面级"的注册信息与写盘; 字段级信息由 knowledge/rule_evidence.py 负责。
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional

UNKNOWN = "UNKNOWN"


@dataclass
class SourceRecord:
    """一次页面采集的登记条目。"""

    source_id: str
    site_id: str
    url: str
    title: str
    source_level: str
    collected_at: str
    method: str
    raw_sha256: str
    bytes: int
    charset: str = "utf-8"
    game_version: str = UNKNOWN
    snapshot: Optional[str] = None
    note: str = ""
    records_extracted: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SourceRecord":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})


class SourceRegistry:
    """来源登记表(页面级)。"""

    def __init__(self) -> None:
        self._records: List[SourceRecord] = []
        self._seen: set = set()

    def add(self, record: SourceRecord) -> bool:
        """登记一条来源; 同一 url + 同一原始内容只留一条。"""
        key = (record.url, record.raw_sha256)
        if key in self._seen:
            return False
        self._seen.add(key)
        self._records.append(record)
        return True

    def extend(self, records: Iterable[SourceRecord]) -> int:
        return sum(1 for r in records if self.add(r))

    @property
    def records(self) -> List[SourceRecord]:
        return list(self._records)

    def by_level(self, level: str) -> List[SourceRecord]:
        return [r for r in self._records if r.source_level == level]

    def counts_by_level(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for r in self._records:
            out[r.source_level] = out.get(r.source_level, 0) + 1
        return out

    def to_dicts(self) -> List[Dict[str, Any]]:
        return [r.to_dict() for r in self._records]

    def write_jsonl(self, path: str) -> str:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            for r in self._records:
                fh.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
        return path

    @classmethod
    def load_jsonl(cls, path: str) -> "SourceRegistry":
        reg = cls()
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    reg.add(SourceRecord.from_dict(json.loads(line)))
        return reg


def write_jsonl(path: str, rows: Iterable[Dict[str, Any]]) -> str:
    """写标准 JSONL(一行一条记录)。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    count = 0
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return f"{path} ({count} rows)"


def read_jsonl(path: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not os.path.isfile(path):
        return rows
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


__all__ = ["SourceRecord", "SourceRegistry", "write_jsonl", "read_jsonl", "UNKNOWN"]
