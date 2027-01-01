"""LadderMatchConfig.xml 解析器(排位赛配置)。

源文件实测结构:
    <LadderMatchConfig>
      <Medals><Medal name="..."/></Medals>
      <MatchRewards>...</MatchRewards>
      <SeasonRewards>...</SeasonRewards>
      <SeasonRewardIds><Level><Reward id=".." num=".."/></Level></SeasonRewardIds>
      ...
    </LadderMatchConfig>

本解析器只做结构识别与原样提取, 不推断任何奖励规则含义。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from parser.redaction import redact_value
from parser.xmlio import iter_top_level


def parse_ladder_config(path: Path) -> Dict[str, Any]:
    """解析 LadderMatchConfig.xml。"""
    path = Path(path)
    read_meta: Dict[str, Any] = {}
    root = None
    for block, meta in iter_top_level(path):
        root = block
        read_meta = meta
        break
    if root is None:
        return {"source_file": path.name, "root": None, "collections": [],
                "collection_count": 0, "notes": ["源文件为空或无法解析"]}

    collections: List[Dict[str, Any]] = []
    for child in root:
        rows = list(child)
        entry: Dict[str, Any] = {
            "collection": child.tag,
            "row_count": len(rows),
            "row_tags": sorted({r.tag for r in rows}),
            "samples": [],
        }
        for row in rows[:5]:
            sample = {k: redact_value(k, v) for k, v in row.attrib.items()}
            for sub in row:
                sample.setdefault(sub.tag, [
                    {k: redact_value(k, v) for k, v in sub2.attrib.items()} for sub2 in sub
                ] or (sub.text or ""))
            entry["samples"].append({"element": row.tag, "values": sample})
        collections.append(entry)

    return {
        "source_file": path.name,
        "source_read_meta": read_meta,
        "root": {
            "tag": root.tag,
            "attributes": dict(root.attrib),
            "child_elements": [c.tag for c in root],
        },
        "collection_count": len(collections),
        "collections": collections,
        "notes": [
            "集合名、条目名与属性名均照抄源文件, 未改写。",
            "每类集合最多抽取 5 条脱敏样本。",
        ],
    }


__all__ = ["parse_ladder_config"]
