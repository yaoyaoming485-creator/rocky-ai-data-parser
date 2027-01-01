"""MxMicroClient.config 解析器(只读)。

输出:
    * 全部配置键名(展开为点号路径)与数据类型
    * 脱敏后的完整配置文档
    * rules 段的结构说明
    * 数据版本号

原文件不会被修改; 敏感字段(账号标识/令牌/个人信息)在输出中被替换。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from parser.redaction import is_sensitive_key, redact_mapping

VALUE_TYPE_NAMES = {
    bool: "boolean",
    int: "integer",
    float: "float",
    str: "string",
    list: "array",
    dict: "object",
    type(None): "null",
}


def type_name(value: Any) -> str:
    """JSON 值 -> 类型名(bool 必须排在 int 之前)。"""
    if isinstance(value, bool):
        return "boolean"
    return VALUE_TYPE_NAMES.get(type(value), "unknown")


def flatten(data: Any, prefix: str = "") -> List[Dict[str, Any]]:
    """把嵌套 JSON 展开为点号路径的键清单(含类型)。"""
    entries: List[Dict[str, Any]] = []
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else key
            entries.append({
                "path": path,
                "key": key,
                "type": type_name(value),
                "sensitive_key": is_sensitive_key(key),
                "container": isinstance(value, (dict, list)),
            })
            if isinstance(value, dict):
                entries.extend(flatten(value, path))
            elif isinstance(value, list) and value and isinstance(value[0], (dict, list)):
                entries.extend(flatten(value[0], path + "[0]"))
    elif isinstance(data, list):
        for index, item in enumerate(data):
            path = f"{prefix}[{index}]"
            entries.append({"path": path, "key": f"[{index}]", "type": type_name(item),
                            "sensitive_key": False, "container": isinstance(item, (dict, list))})
            if isinstance(item, (dict, list)):
                entries.extend(flatten(item, path))
    return entries


def parse_client_config(path: Path) -> Dict[str, Any]:
    """解析 MxMicroClient.config。"""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)

    entries = flatten(data)
    redacted = redact_mapping(data) if isinstance(data, dict) else data

    rules = data.get("rules") if isinstance(data, dict) else None
    rules_info = None
    if isinstance(rules, dict):
        rules_info = {
            "keys": sorted(rules.keys()),
            "types": {k: type_name(v) for k, v in rules.items()},
            "lengths": {
                k: (len(v) if isinstance(v, (list, dict, str)) else None)
                for k, v in rules.items()
            },
        }

    return {
        "source_file": path.name,
        "version": data.get("version") if isinstance(data, dict) else None,
        "top_level_keys": sorted(data.keys()) if isinstance(data, dict) else [],
        "key_count": len(entries),
        "sensitive_key_count": sum(1 for e in entries if e["sensitive_key"]),
        "entries": entries,
        "redacted_document": redacted,
        "rules_section": rules_info,
        "notes": [
            "键名与数据类型照抄源文件, 未做语义改写。",
            "账号标识/令牌类字段已脱敏, 原始值不出现在任何输出文件中。",
        ],
    }


__all__ = ["parse_client_config", "flatten", "type_name"]
