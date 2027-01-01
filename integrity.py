"""数据完整性: 只读复制 + 哈希 + 版本/时间记录。

规则:
    * 源文件只以二进制只读方式打开, 绝不写入明曦原始目录;
    * 复制到 ROCKY 自己的 data/raw 目录后再解析;
    * 记录源文件与副本的 SHA256, 并校验两者一致;
    * 记录大小/修改时间/文件属性(Hidden 等)与数据版本号。
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from parser.xmlio import describe_container

# 源文件相对路径 -> 复制到 data/raw 后的文件名
SOURCE_FILES: Dict[str, str] = {
    "MxMicroClient.config": "MxMicroClient.config",
    "config/AngelConfig.xml": "AngelConfig.xml",
    "config/CombatConfig.xml": "CombatConfig.xml",
    "config/LadderMatchConfig.xml": "LadderMatchConfig.xml",
}

CHUNK = 1024 * 1024


def sha256_file(path: Path) -> str:
    """只读计算文件 SHA256。"""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().isoformat()


def copy_sources(source_root: Path, raw_dir: Path) -> List[Dict[str, Any]]:
    """把源文件复制到 raw_dir, 返回每个文件的复制记录(不修改源文件)。"""
    source_root = Path(source_root)
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)

    records: List[Dict[str, Any]] = []
    for relative, target_name in SOURCE_FILES.items():
        src = source_root / relative
        record: Dict[str, Any] = {
            "relative_path": relative.replace("\\", "/"),
            "source_path": str(src),
            "target_name": target_name,
            "present": src.is_file(),
        }
        if not src.is_file():
            record["status"] = "missing"
            records.append(record)
            continue

        stat = src.stat()
        src_hash = sha256_file(src)

        dst = raw_dir / target_name
        shutil.copy2(src, dst)
        dst_hash = sha256_file(dst)

        record.update({
            "source_size": stat.st_size,
            "source_mtime": _iso(stat.st_mtime),
            "source_mtime_utc": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
            "source_attributes": _dos_attributes(src),
            "source_sha256": src_hash,
            "copy_path": str(dst),
            "copy_size": dst.stat().st_size,
            "copy_sha256": dst_hash,
            "sha256_match": src_hash == dst_hash,
            "size_match": stat.st_size == dst.stat().st_size,
            "status": "copied" if src_hash == dst_hash else "hash_mismatch",
        })
        if src.suffix.lower() == ".xml":
            record["container_format"] = describe_container(src)
        records.append(record)
    return records


def _dos_attributes(path: Path) -> List[str]:
    """列出 Windows 文件属性位(只读)。"""
    try:
        attrs = path.stat().st_file_attributes
    except AttributeError:
        return []
    names = []
    mapping = {
        0x1: "READONLY", 0x2: "HIDDEN", 0x4: "SYSTEM", 0x10: "DIRECTORY",
        0x20: "ARCHIVE", 0x40: "DEVICE", 0x80: "NORMAL", 0x100: "TEMPORARY",
        0x200: "SPARSE", 0x400: "REPARSE_POINT", 0x800: "COMPRESSED",
        0x1000: "OFFLINE", 0x2000: "NOT_CONTENT_INDEXED", 0x4000: "ENCRYPTED",
    }
    for bit, name in mapping.items():
        if attrs & bit:
            names.append(name)
    return names


def read_data_version(raw_dir: Path) -> Optional[str]:
    """从复制过来的 MxMicroClient.config 里取版本号(不写回源目录)。"""
    cfg = Path(raw_dir) / "MxMicroClient.config"
    if not cfg.is_file():
        return None
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    version = data.get("version")
    return str(version) if version is not None else None


def build_integrity_report(records: List[Dict[str, Any]], raw_dir: Path,
                           extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """汇总完整性报告。"""
    raw_dir = Path(raw_dir)
    present = [r for r in records if r.get("present")]
    ok = [r for r in present if r.get("sha256_match") and r.get("size_match")]
    missing = [r for r in records if not r.get("present")]
    expected = len(SOURCE_FILES)
    return {
        "generated_at": datetime.now().astimezone().isoformat(),
        "raw_dir": str(raw_dir),
        "data_version": read_data_version(raw_dir),
        "file_count": len(present),
        "files_expected": expected,
        "files_ok": len(ok),
        "files_with_mismatch": len(present) - len(ok),
        "files_missing": len(missing),
        "missing_files": [r["relative_path"] for r in missing],
        "all_hashes_match": len(ok) == expected and expected > 0,
        "files": records,
        "read_only_policy": [
            "源文件仅以 rb 模式打开, 未以任何方式写入明曦原始目录。",
            "所有解析均在 data/raw 的副本上进行。",
            "未读取游戏进程内存, 未注入/Hook, 未解析私有二进制协议。",
        ],
        "extra": extra or {},
    }


def render_integrity_markdown(report: Dict[str, Any]) -> str:
    """把完整性报告渲染成 Markdown。"""
    lines = []
    lines.append("# ROCKY AI 数据完整性检查报告")
    lines.append("")
    lines.append(f"- 生成时间: {report['generated_at']}")
    lines.append(f"- 原始数据目录: 明曦客户端数据目录(只读)")
    lines.append(f"- ROCKY 副本目录: {report['raw_dir']}")
    lines.append(f"- 数据版本: {report.get('data_version')}")
    lines.append(f"- 文件总数: {report['file_count']}  校验通过: {report['files_ok']}  "
                 f"不一致: {report['files_with_mismatch']}")
    lines.append(f"- 全部哈希一致: {report['all_hashes_match']}")
    lines.append("")
    lines.append("## 文件明细")
    lines.append("")
    lines.append("| 源文件 | 字节 | 修改时间 | 属性 | 源 SHA256 | 副本 SHA256 | 一致 |")
    lines.append("|---|---:|---|---|---|---|---|")
    for record in report["files"]:
        if not record.get("present"):
            lines.append(f"| {record['relative_path']} | - | - | - | - | - | 缺失 |")
            continue
        lines.append(
            f"| {record['relative_path']} | {record['source_size']} | {record['source_mtime']} "
            f"| {','.join(record['source_attributes']) or '-'} "
            f"| {record['source_sha256']} | {record['copy_sha256']} "
            f"| {'是' if record['sha256_match'] else '否'} |"
        )
    lines.append("")
    lines.append("## 只读策略声明")
    lines.append("")
    for note in report["read_only_policy"]:
        lines.append(f"- {note}")
    if report.get("extra"):
        lines.append("")
        lines.append("## 解析统计")
        lines.append("")
        for key, value in report["extra"].items():
            lines.append(f"- {key}: {value}")
    return "\n".join(lines) + "\n"


__all__ = [
    "SOURCE_FILES", "sha256_file", "copy_sources", "read_data_version",
    "build_integrity_report", "render_integrity_markdown",
]
