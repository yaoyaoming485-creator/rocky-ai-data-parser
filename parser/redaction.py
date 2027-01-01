"""脱敏工具。

脱敏策略(全部可在输出中追溯):
    1. 键名命中敏感词表 -> 该键的值整体替换为 REDACTED, 并记录原长度。
    2. 键名未命中, 但字符串值本身像个人标识(邮箱 / 手机号 / 长数字串 / 长十六进制串)
       -> 只替换值中的命中片段, 其余原样保留。
    3. 游戏内部 ID 不会被误伤: 数字串阈值取 >=9 位, 明曦道具/精灵 ID 多为 7-8 位。
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, Iterable, List

REDACTED = "[REDACTED]"

SENSITIVE_TOKENS = {
    "uin", "uid", "openid", "open_id", "openqq", "qq", "token", "access_token",
    "refresh_token", "secret", "pskey", "skey", "angel_key", "angel_uin",
    "password", "passwd", "pwd", "cookie", "session", "phone", "mobile", "tel",
    "email", "mail", "idcard", "id_card", "identity", "realname", "real_name",
    "nickname", "account", "platfrom", "platform",
}

# 说明: 曾把 "sign"/"signature" 列入敏感词, 但实测 GuideList.Item.sign 的取值
# 只有 1 个字符(引导标记, 非签名), 脱敏会白白损坏 38 行可用数据, 因此移出词表。
# 若后续数据出现真正的签名字段, 应按具体字段名精确加入, 而不是靠宽泛词匹配。

_CAMEL_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_NON_ALNUM_RE = re.compile(r"[^A-Za-z0-9]+")

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_CN_MOBILE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_LONG_DIGITS_RE = re.compile(r"(?<!\d)\d{9,}(?!\d)")
_LONG_HEX_RE = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{24,}(?![0-9A-Fa-f])")


def split_key(key: str) -> List[str]:
    """把驼峰/下划线键名拆成小写词元, 便于做敏感词匹配。"""
    parts: List[str] = []
    for chunk in _NON_ALNUM_RE.split(key):
        if not chunk:
            continue
        for piece in _CAMEL_RE.split(chunk):
            piece = piece.strip()
            if piece:
                parts.append(piece.lower())
    return parts


@lru_cache(maxsize=4096)
def is_sensitive_key(key: str) -> bool:
    """判断键名是否命中敏感词表。

    带 LRU 缓存: 实测一次解析要判定 41 万次, 而实际键名只有几十种,
    缓存命中后正则拆分只发生几十次(V2.1.1 性能修复)。

    三层匹配:
        1. 词元命中: split_key 拆出的任一词元在敏感词表里
           (例如 token / uin / password)
        2. 整词命中: 拆词后用下划线拼回再匹配, 以覆盖多词敏感词
           (例如 angel_key / open_id / id_card / real_name ——
            这些词若只靠词元匹配会漏掉, 因为 angel/open/card/real/name 都不在表里)
        3. 复数形: 词元去掉结尾 s 后再匹配
    """
    parts = split_key(key)
    for part in parts:
        if part in SENSITIVE_TOKENS:
            return True
        if part.endswith("s") and part[:-1] in SENSITIVE_TOKENS:
            return True
    whole = "_".join(parts)
    if whole in SENSITIVE_TOKENS:
        return True
    if whole.endswith("s") and whole[:-1] in SENSITIVE_TOKENS:
        return True
    return False


def redact_text(text: str) -> str:
    """对自由文本中的个人标识片段做局部替换。"""
    if not isinstance(text, str) or not text:
        return text
    text = _EMAIL_RE.sub(REDACTED, text)
    text = _CN_MOBILE_RE.sub(REDACTED, text)
    text = _LONG_DIGITS_RE.sub(REDACTED, text)
    text = _LONG_HEX_RE.sub(REDACTED, text)
    return text


def redact_value(key: str, value: Any) -> Any:
    """按键名敏感度决定整体替换还是逐值脱敏。"""
    if is_sensitive_key(key):
        if isinstance(value, str):
            return {"redacted": True, "original_length": len(value), "value": REDACTED}
        if isinstance(value, (list, tuple)):
            return {"redacted": True, "original_length": len(value), "value": [REDACTED] * len(value)}
        if isinstance(value, dict):
            return {"redacted": True, "original_length": len(value), "value": REDACTED}
        return {"redacted": True, "original_length": 0, "value": REDACTED}
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return redact_mapping(value)
    if isinstance(value, list):
        return [redact_value(key, item) for item in value]
    return value


def redact_mapping(data: Dict[str, Any]) -> Dict[str, Any]:
    """递归脱敏一个字典。"""
    out: Dict[str, Any] = {}
    for key, value in data.items():
        out[key] = redact_value(key, value)
    return out


def redact_leaf(key: str, value: Any) -> Any:
    """XML 叶子值脱敏: 键名命中敏感词则整体替换, 否则只清洗文本中的个人标识。

    与 redact_value 的区别: 不递归处理嵌套结构, 因为 XML 转换时已经
    由 element_to_value 逐层递归, 逐值处理可避免二次脱敏。

    纯数字字符串不做数字段清洗: 实测明曦 XML 里 1337 个家具 id 全是 9 位纯数字
    (120000001...), 属于游戏内部 ID; 若按 >=9 位数字串清洗会把它们整片遮掉,
    属于过度脱敏。账号标识由键名规则(rejectVipUins / uin / token 等)覆盖。
    """
    if is_sensitive_key(key):
        length = len(value) if isinstance(value, str) else 0
        return {"redacted": True, "original_length": length, "value": REDACTED}
    if isinstance(value, str):
        if value.strip().isdigit():
            return value
        return redact_text(value)
    return value


def redact_transform():
    """返回可传给 xmlvalue 的 transform 钩子。"""
    return redact_leaf


def redact_rows(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """脱敏一组行字典(键名为属性名)。"""
    return [redact_mapping(row) for row in rows]


__all__ = [
    "REDACTED", "SENSITIVE_TOKENS", "split_key", "is_sensitive_key",
    "redact_text", "redact_value", "redact_mapping", "redact_rows",
    "redact_leaf", "redact_transform",
]
