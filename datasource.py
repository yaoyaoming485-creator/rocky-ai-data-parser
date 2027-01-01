"""明曦微端本地数据源: 只读发现 + 快照 + 漂移检测。

为什么需要这一层
----------------
明曦客户端的本地数据是**运行期易变**的:
    * MxMicroClient.config 会被客户端改写(实测 isMediaMuted / isVipImitationEnabled
      由 false 变 true, 文件从 1800 字节变为 1798 字节);
    * %TEMP%\\MingXi\\<版本>\\Mx-MicroClient.log 在**进程退出时被删除**;
    * AngelConfig.xml 带 Hidden 属性, 普通目录遍历看不到。

因此 ROCKY AI 不能直接读源目录, 应当:
    1. 只读发现文件清单(路径/大小/修改时间/SHA256/属性);
    2. 把数据复制到自己的快照目录并校验哈希;
    3. 在快照上解析;
    4. 记录与上一次的**漂移**, 让上层知道数据是否变化过。

本模块**从不写入源目录**。
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from integrity import sha256_file

# 需要纳入快照的数据文件(相对明曦数据目录)
DATA_FILES = {
    "MxMicroClient.config": "MxMicroClient.config",
    "config/AngelConfig.xml": "AngelConfig.xml",
    "config/CombatConfig.xml": "CombatConfig.xml",
    "config/LadderMatchConfig.xml": "LadderMatchConfig.xml",
}

CACHE_DIR = "cache"


@dataclass
class FileFact:
    """一个源文件的只读事实记录。"""

    relative_path: str
    absolute_path: str
    size: int
    mtime: str
    sha256: str
    attributes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DriftReport:
    """当前源与上一次快照之间的差异。"""

    previous_snapshot: Optional[str]
    changed: List[str] = field(default_factory=list)
    added: List[str] = field(default_factory=list)
    removed: List[str] = field(default_factory=list)
    unchanged: List[str] = field(default_factory=list)
    transient_logs_present: List[str] = field(default_factory=list)

    @property
    def has_drift(self) -> bool:
        return bool(self.changed or self.added or self.removed)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["has_drift"] = self.has_drift
        return data


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().isoformat()


def _attributes(path: Path) -> List[str]:
    try:
        attrs = path.stat().st_file_attributes
    except AttributeError:
        return []
    mapping = {
        0x1: "READONLY", 0x2: "HIDDEN", 0x4: "SYSTEM", 0x10: "DIRECTORY",
        0x20: "ARCHIVE", 0x80: "NORMAL", 0x400: "REPARSE_POINT",
        0x800: "COMPRESSED", 0x2000: "NOT_CONTENT_INDEXED",
    }
    return [name for bit, name in mapping.items() if attrs & bit]


def default_source_root() -> Path:
    appdata = os.environ.get("APPDATA", "")
    return Path(appdata) / "Tencent" / "MingXi" / "MxMicroClient"


def default_log_root() -> Path:
    local = os.environ.get("LOCALAPPDATA", "")
    return Path(local) / "Temp" / "MingXi"


class MingXiDataSource:
    """明曦本地数据的只读访问器。"""

    def __init__(self, source_root: Optional[Path] = None,
                 snapshot_root: Optional[Path] = None,
                 log_root: Optional[Path] = None):
        self.source_root = Path(source_root) if source_root else default_source_root()
        self.snapshot_root = Path(snapshot_root) if snapshot_root else (
            Path(__file__).resolve().parent / "data" / "snapshots")
        self.log_root = Path(log_root) if log_root else default_log_root()

    # ---------- 只读发现 ----------
    def exists(self) -> bool:
        return self.source_root.is_dir()

    def discover(self) -> List[FileFact]:
        """列出数据文件事实(只读)。"""
        facts: List[FileFact] = []
        for relative in DATA_FILES:
            path = self.source_root / relative
            if not path.is_file():
                continue
            stat = path.stat()
            facts.append(FileFact(
                relative_path=relative,
                absolute_path=str(path),
                size=stat.st_size,
                mtime=_iso(stat.st_mtime),
                sha256=sha256_file(path),
                attributes=_attributes(path),
            ))
        return facts

    def cache_files(self) -> List[FileFact]:
        """列出图标缓存文件(按游戏 ID 命名的 PNG)。"""
        facts: List[FileFact] = []
        cache = self.source_root / CACHE_DIR
        if not cache.is_dir():
            return facts
        for path in sorted(cache.rglob("*")):
            if not path.is_file():
                continue
            stat = path.stat()
            facts.append(FileFact(
                relative_path=str(path.relative_to(self.source_root)).replace("\\", "/"),
                absolute_path=str(path),
                size=stat.st_size,
                mtime=_iso(stat.st_mtime),
                sha256=sha256_file(path),
                attributes=_attributes(path),
            ))
        return facts

    def log_candidates(self) -> List[Path]:
        """日志候选路径(退出即删, 可能为空)。"""
        if not self.log_root.is_dir():
            return []
        return sorted(self.log_root.glob("*/Mx-MicroClient.log"))

    # ---------- 快照 ----------
    def snapshot(self, include_cache: bool = True) -> Dict[str, Any]:
        """复制数据到带时间戳的快照目录并校验哈希。"""
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = self.snapshot_root / stamp
        target.mkdir(parents=True, exist_ok=True)

        entries: List[Dict[str, Any]] = []
        for relative, flat_name in DATA_FILES.items():
            src = self.source_root / relative
            if not src.is_file():
                entries.append({"relative_path": relative, "copied": False,
                                "reason": "源文件缺失"})
                continue
            dst = target / flat_name
            shutil.copy2(src, dst)
            src_hash = sha256_file(src)
            dst_hash = sha256_file(dst)
            entries.append({
                "relative_path": relative,
                "copied_name": flat_name,
                "copied": True,
                "source_sha256": src_hash,
                "copy_sha256": dst_hash,
                "sha256_match": src_hash == dst_hash,
                "size": src.stat().st_size,
                "mtime": _iso(src.stat().st_mtime),
                "attributes": _attributes(src),
            })

        cache_entries: List[Dict[str, Any]] = []
        if include_cache:
            cache_src = self.source_root / CACHE_DIR
            cache_dst = target / CACHE_DIR
            if cache_src.is_dir():
                shutil.copytree(cache_src, cache_dst, dirs_exist_ok=True)
                for path in sorted(cache_dst.rglob("*")):
                    if path.is_file():
                        cache_entries.append({
                            "relative_path": str(path.relative_to(target)).replace("\\", "/"),
                            "size": path.stat().st_size,
                            "sha256": sha256_file(path),
                        })

        logs = []
        for log_path in self.log_candidates():
            dest = target / "log" / log_path.parent.name / log_path.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(log_path, dest)
                logs.append({"source": str(log_path), "copied": str(dest),
                             "size": dest.stat().st_size})
            except OSError as exc:
                logs.append({"source": str(log_path), "copied": None, "error": str(exc)})

        manifest = {
            "created_at": datetime.now().astimezone().isoformat(),
            "source_root": str(self.source_root),
            "snapshot_dir": str(target),
            "files": entries,
            "cache": cache_entries,
            "logs": logs,
        }
        (target / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return manifest

    def snapshots(self) -> List[Path]:
        if not self.snapshot_root.is_dir():
            return []
        return sorted(p for p in self.snapshot_root.iterdir() if p.is_dir())

    def latest_snapshot(self) -> Optional[Path]:
        items = self.snapshots()
        return items[-1] if items else None

    # ---------- 漂移检测 ----------
    def drift(self) -> DriftReport:
        """比较当前源与最近一次快照清单。"""
        report = DriftReport(previous_snapshot=None)
        latest = self.latest_snapshot()
        if latest is None:
            report.added = [f.relative_path for f in self.discover()]
            report.transient_logs_present = [str(p) for p in self.log_candidates()]
            return report
        report.previous_snapshot = str(latest)
        manifest_path = latest / "manifest.json"
        if not manifest_path.is_file():
            return report
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        previous = {entry["relative_path"]: entry for entry in manifest.get("files", [])}
        current = {fact.relative_path: fact for fact in self.discover()}

        for name, fact in current.items():
            old = previous.get(name)
            if old is None:
                report.added.append(name)
            elif old.get("source_sha256") != fact.sha256:
                report.changed.append(name)
            else:
                report.unchanged.append(name)
        for name in previous:
            if name not in current:
                report.removed.append(name)
        report.transient_logs_present = [str(p) for p in self.log_candidates()]
        return report


__all__ = [
    "DATA_FILES", "CACHE_DIR", "FileFact", "DriftReport",
    "MingXiDataSource", "default_source_root", "default_log_root",
]
