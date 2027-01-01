"""ROCKY AI 数据解析器包。

安全边界(全局约束, 每个解析器都遵守):
    * 只读打开源文件, 绝不写入明曦原始目录;
    * 不访问游戏进程内存, 不注入/Hook, 不解析任何私有二进制协议;
    * 解析前先由 integrity 模块把源文件复制到 ROCKY 自己的 data/raw 目录。
"""

from __future__ import annotations

__all__ = ["angel_parser", "combat_parser", "config_parser", "redaction"]
