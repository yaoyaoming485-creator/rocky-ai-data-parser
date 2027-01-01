"""Battle State 契约: JSON Schema + 轻量校验器。

为什么自带校验器: 本项目只用标准库, 没有 jsonschema 依赖。
校验器只做契约里声明的三件事: 必填键、类型、枚举/常量取值。
"""

from __future__ import annotations

from typing import Any, Dict, List

FIELD_SCHEMA = {
    "type": "object",
    "required": ["value", "provenance", "note"],
    "properties": {
        "value": {},
        "provenance": {"type": ["string", "null"]},
        "note": {"type": ["string", "null"]},
    },
}

BATTLE_STATE_SCHEMA: Dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "ROCKY BattleState",
    "type": "object",
    "required": ["battle_id", "phase", "round_index", "weather", "sides",
                 "turn_order", "source_snapshot", "notes"],
    "properties": {
        "battle_id": FIELD_SCHEMA,
        "phase": FIELD_SCHEMA,
        "round_index": FIELD_SCHEMA,
        "turn_order": FIELD_SCHEMA,
        "weather": {
            "type": "object",
            "required": ["rule_id", "description", "effect_on_this_skill"],
            "properties": {
                "rule_id": FIELD_SCHEMA,
                "description": FIELD_SCHEMA,
                "effect_on_this_skill": FIELD_SCHEMA,
            },
        },
        "sides": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "required": ["side", "spirits", "active_index"],
                "properties": {
                    "side": {"type": "string"},
                    "active_index": FIELD_SCHEMA,
                    "spirits": {"type": "array"},
                },
            },
        },
        "source_snapshot": {"type": ["string", "null"]},
        "notes": {"type": "array", "items": {"type": "string"}},
    },
}


def _type_ok(value: Any, expected) -> bool:
    names = expected if isinstance(expected, list) else [expected]
    for name in names:
        if name == "string" and isinstance(value, str):
            return True
        if name == "null" and value is None:
            return True
        if name == "object" and isinstance(value, dict):
            return True
        if name == "array" and isinstance(value, list):
            return True
        if name == "boolean" and isinstance(value, bool):
            return True
        if name == "integer" and isinstance(value, int) and not isinstance(value, bool):
            return True
        if name == "number" and isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
    return False


def validate(instance: Any, schema: Dict[str, Any] = None, path: str = "$") -> List[str]:
    """返回错误列表(空列表表示通过)。只校验 required / type。"""
    schema = schema if schema is not None else BATTLE_STATE_SCHEMA
    errors: List[str] = []
    if "type" in schema and not _type_ok(instance, schema["type"]):
        errors.append(f"{path}: 期望类型 {schema['type']}, 实际 {type(instance).__name__}")
        return errors
    if schema.get("type") == "object":
        for key in schema.get("required", []):
            if not isinstance(instance, dict) or key not in instance:
                errors.append(f"{path}.{key}: 缺少必填键")
        properties = schema.get("properties", {})
        for key, sub in properties.items():
            if isinstance(instance, dict) and key in instance and isinstance(sub, dict):
                errors.extend(validate(instance[key], sub, f"{path}.{key}"))
        additional = schema.get("additionalProperties")
        if isinstance(additional, dict) and isinstance(instance, dict):
            for key, value in instance.items():
                if key not in properties:
                    errors.extend(validate(value, additional, f"{path}.{key}"))
    return errors


__all__ = ["BATTLE_STATE_SCHEMA", "FIELD_SCHEMA", "validate"]
