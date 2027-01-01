"""明曦客户端日志解析。

日志位置: %LOCALAPPDATA%\\Temp\\MingXi\\<版本>\\Mx-MicroClient.log
生命周期: 客户端启动时创建, **进程退出即删除**(只保留空目录), 因此采集必须
          持续 tail 或用独占句柄读取。

行格式(取自 2027-01-01 的一次真实运行):
    2027-01-01 17:01:23 [Info] default: Start logging...
    2027-01-01 17:06:34 [Warning] default: Unexcept Interrupt(Recv): "recv 9527...."

边界说明:
    消息里出现的十六进制串是客户端**私有二进制协议帧**。本模块只做结构化提取
    (原样保留十六进制串与字节长度), **不解析协议语义** —— 私有协议解析明确
    超出本项目边界, 也不构成 ROCKY AI 的合法数据接口。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) "
    r"\[(?P<level>[^\]]+)\] "
    r"(?P<channel>[^:]+): (?P<message>.*)$"
)

FRAME_RE = re.compile(r"\"recv (?P<hex>[0-9A-Fa-f]*)\"")

LOG_DIR_TEMPLATE = Path("Temp") / "MingXi"


def discover_log_paths(appdata: Optional[Path] = None) -> List[Path]:
    """列出 %LOCALAPPDATA%\\Temp\\MingXi\\<版本>\\Mx-MicroClient.log 的候选路径。"""
    import os
    base = Path(appdata) if appdata else Path(os.environ.get("LOCALAPPDATA", ""))
    root = base / LOG_DIR_TEMPLATE
    if not root.is_dir():
        return []
    return sorted(root.glob("*/Mx-MicroClient.log"))


def parse_line(line: str) -> Optional[Dict[str, Any]]:
    """解析单行日志; 不是日志行则返回 None。"""
    text = line.rstrip("\r\n")
    if not text.strip():
        return None
    match = LINE_RE.match(text)
    if not match:
        return {"raw": text, "parsed": False, "level": None, "channel": None,
                "message": text, "frames": []}
    message = match.group("message")
    frames = []
    for frame in FRAME_RE.finditer(message):
        hex_text = frame.group("hex")
        frames.append({
            "hex": hex_text,
            "byte_length": len(hex_text) // 2,
            "note": "私有二进制协议帧, 仅原样保留, 不解析语义",
        })
    return {
        "raw": text,
        "parsed": True,
        "timestamp": match.group("ts"),
        "level": match.group("level").strip(),
        "channel": match.group("channel").strip(),
        "message": message,
        "frames": frames,
    }


def parse_log(path: Path) -> Dict[str, Any]:
    """解析日志文件, 返回结构化报告。"""
    path = Path(path)
    if not path.is_file():
        return {
            "path": str(path),
            "present": False,
            "reason": "日志文件不存在(客户端已退出时会被删除)",
            "lines": [], "line_count": 0, "levels": {}, "channels": {},
            "frame_count": 0,
        }
    raw = path.read_text(encoding="utf-8", errors="replace")
    entries = []
    levels: Dict[str, int] = {}
    channels: Dict[str, int] = {}
    frames = 0
    for line in raw.splitlines():
        entry = parse_line(line)
        if entry is None:
            continue
        entries.append(entry)
        if entry.get("level"):
            levels[entry["level"]] = levels.get(entry["level"], 0) + 1
        if entry.get("channel"):
            channels[entry["channel"]] = channels.get(entry["channel"], 0) + 1
        frames += len(entry.get("frames", []))
    return {
        "path": str(path),
        "present": True,
        "size_bytes": path.stat().st_size,
        "line_count": len(entries),
        "levels": levels,
        "channels": channels,
        "frame_count": frames,
        "lines": entries,
        "note": "退出即删: 需要采集请常驻 tail 或以独占句柄读取",
    }


__all__ = ["LINE_RE", "FRAME_RE", "discover_log_paths", "parse_line", "parse_log"]
