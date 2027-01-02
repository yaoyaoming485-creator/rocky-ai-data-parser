"""明曦配置项调查(只读)。

事实边界: 配置开关**存在**不等于存在可读的数据接口;
本模块只负责把配置原样读出来并做脱敏, 结论由报告层给出。
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

#: 任务书点名的五个配置项。
TARGET_KEYS = ("isCombatRecordEnabled", "combatRecordFlags", "isWatcherEnabled",
               "watcherModeFlags", "isReplayOnly")

#: 与"战斗记录/观战/回放"语义相关的邻近键(便于判断开关组合)。
RELATED_KEYS = ("isCombatMode", "combatModeData", "isReplayOnly", "isWatcherEnabled",
                "isAutoRecovery", "isDelayDetectEnabled", "isPreparednessEnabled",
                "isResistEnabled", "isSpiritModified", "isTalentBlocked",
                "isImprovementEnabled", "isMachineLearning", "isQuickTooltip",
                "isRaterEnabled", "isDetectEnabled", "isFreezeBlocked",
                "isClickProtected", "isDeduplication", "conciseState")

#: 命中就脱敏的键名片段(账号、令牌、口令等)。
SENSITIVE_HINTS = ("token", "password", "passwd", "pwd", "secret", "cookie",
                    "session", "openid", "uinst", "uin", "access", "credential",
                    "private", "auth")


def _looks_sensitive(key: str) -> bool:
    low = str(key).lower()
    return any(hint in low for hint in SENSITIVE_HINTS)


def redact(value: Any, key: str = "") -> Any:
    """按键名脱敏: 命中敏感片段的值一律替换成占位符。"""
    if key and _looks_sensitive(key):
        return "<REDACTED>"
    if isinstance(value, dict):
        return {k: redact(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, key) for v in value]
    return value


def decode_flags(value: Any) -> Dict[str, Any]:
    """把位掩码解成"置位了哪些位"。

    **不猜测每个位的语义**(源码不在公开资料里), 只给出数值与置位列表。
    """
    try:
        number = int(value)
    except (TypeError, ValueError):
        return {"value": value, "is_int": False, "bits_set": [], "bit_count": None,
                "note": "不是整数, 按原值记录"}
    bits = [i for i in range(64) if number >> i & 1]
    return {"value": number, "is_int": True, "hex": hex(number), "bits_set": bits,
            "bit_count": len(bits),
            "note": "位含义未在公开资料中给出, 不做语义猜测"}


def _load_config(path: str) -> Dict[str, Any]:
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8-sig", "replace").strip()
    try:
        data = json.loads(text)
    except ValueError:
        # 不是 JSON 时退回正则扫描键值(仍然是只读)。
        data = {}
        for m in re.finditer(r'"([^"]+)"\s*:\s*("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false|null)',
                             text):
            raw_value = m.group(2)
            try:
                data[m.group(1)] = json.loads(raw_value)
            except ValueError:
                data[m.group(1)] = raw_value.strip('"')
        data["_parse_mode"] = "regex_fallback"
    return data


def probe_config(path: Optional[str] = None) -> Dict[str, Any]:
    """读取并分析配置文件。"""
    target = path or os.path.join(os.environ.get("APPDATA", ""), "Tencent", "MingXi",
                                  "MxMicroClient", "MxMicroClient.config")
    out: Dict[str, Any] = {"path": target, "exists": os.path.isfile(target),
                          "read_only": True, "targets": {}, "related": {},
                          "all_keys": [], "version": None, "extra": {}}
    if not out["exists"]:
        out["error"] = "配置文件不存在(客户端可能未安装或从未运行)"
        return out
    try:
        data = _load_config(target)
    except OSError as exc:
        out["error"] = "读取失败: {}".format(exc)
        return out
    config = data.get("config") if isinstance(data.get("config"), dict) else data
    out["version"] = data.get("version")
    out["all_keys"] = sorted(config.keys())
    for key in TARGET_KEYS:
        if key not in config:
            out["targets"][key] = {"present": False}
            continue
        value = config[key]
        item: Dict[str, Any] = {"present": True, "value": redact(value, key)}
        if isinstance(value, int) and not isinstance(value, bool):
            item["flags"] = decode_flags(value)
        out["targets"][key] = item
    for key in RELATED_KEYS:
        if key in config and key not in TARGET_KEYS:
            out["related"][key] = redact(config[key], key)
    rules = data.get("rules")
    if isinstance(rules, dict):
        out["extra"]["rules"] = {k: (len(v) if isinstance(v, list) else redact(v, k))
                                for k, v in rules.items()}
    if "rejectVipUins" in data:
        value = data.get("rejectVipUins")
        out["extra"]["rejectVipUins_count"] = len(value) if isinstance(value, list) else None
    return out


__all__ = ["TARGET_KEYS", "RELATED_KEYS", "SENSITIVE_HINTS", "probe_config",
           "decode_flags", "redact"]
