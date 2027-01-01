"""本地检索索引: 把标准化后的 JSONL 建成 SQLite, 便于按 ID/字段快速查询。

只读解析产物 -> data/index/rocky_index.sqlite
表结构:
    rows(table_name, row_index, doc, PRIMARY KEY(table_name, row_index))
    fields(table_name, row_index, path, value)     <- 展开的叶子值, 便于 WHERE 查询
    meta(key, value)

设计要点:
    * 保留**原始字段名**作为 path 的一段, 不做重命名;
    * doc 存原始 JSON 记录, 保证可还原;
    * 只依赖标准库 sqlite3。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple


def flatten(value: Any, prefix: str = "") -> Iterator[Tuple[str, Any]]:
    """把嵌套结构展开成 (路径, 叶子值)。同名重复节点用 [下标] 区分。"""
    if isinstance(value, dict):
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            yield from flatten(item, path)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            path = f"{prefix}[{index}]"
            yield from flatten(item, path)
    else:
        yield prefix, value


class LocalIndex:
    """明曦数据的本地检索索引。"""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._create_schema()

    def _create_schema(self) -> None:
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS rows (
            table_name TEXT NOT NULL,
            row_index  INTEGER NOT NULL,
            doc        TEXT NOT NULL,
            PRIMARY KEY (table_name, row_index)
        );
        CREATE TABLE IF NOT EXISTS fields (
            table_name TEXT NOT NULL,
            row_index  INTEGER NOT NULL,
            path       TEXT NOT NULL,
            value      TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_fields_path ON fields(table_name, path);
        CREATE INDEX IF NOT EXISTS idx_fields_value ON fields(table_name, value);
        CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
        """)
        self.conn.commit()

    def build(self, tables_dir: Path, meta: Dict[str, Any] = None) -> Dict[str, int]:
        """从 data/parsed/tables/*.jsonl 建库。"""
        tables_dir = Path(tables_dir)
        self.conn.execute("DELETE FROM rows")
        self.conn.execute("DELETE FROM fields")
        counts: Dict[str, int] = {}
        for path in sorted(tables_dir.glob("*.jsonl")):
            table_name = path.stem
            index = 0
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                values = record.get("values", record) if isinstance(record, dict) else record
                self.conn.execute(
                    "INSERT OR REPLACE INTO rows(table_name, row_index, doc) VALUES (?,?,?)",
                    (table_name, index, json.dumps(record, ensure_ascii=False)))
                for leaf_path, value in flatten(values):
                    self.conn.execute(
                        "INSERT INTO fields(table_name, row_index, path, value) VALUES (?,?,?,?)",
                        (table_name, index, leaf_path,
                         None if value is None else str(value)))
                index += 1
            counts[table_name] = index
        for key, value in (meta or {}).items():
            self.conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?,?)",
                              (key, str(value)))
        self.conn.commit()
        return counts

    # ---------- 查询 ----------
    def table_names(self) -> List[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT table_name FROM rows ORDER BY table_name").fetchall()
        return [r[0] for r in rows]

    def row_count(self, table_name: str) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM rows WHERE table_name = ?", (table_name,)).fetchone()[0]

    def find_by_field(self, table_name: str, path: str, value: str,
                      limit: int = 20) -> List[Dict[str, Any]]:
        """按字段精确取值查行。"""
        rows = self.conn.execute(
            "SELECT DISTINCT r.row_index, r.doc FROM rows r "
            "JOIN fields f ON f.table_name = r.table_name AND f.row_index = r.row_index "
            "WHERE f.table_name = ? AND f.path = ? AND f.value = ? LIMIT ?",
            (table_name, path, value, limit)).fetchall()
        return [json.loads(doc) for _, doc in rows]

    def field_values(self, table_name: str, path: str, limit: int = 50) -> List[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT value FROM fields WHERE table_name = ? AND path = ? LIMIT ?",
            (table_name, path, limit)).fetchall()
        return [r[0] for r in rows]

    def paths_of(self, table_name: str) -> List[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT path FROM fields WHERE table_name = ? ORDER BY path",
            (table_name,)).fetchall()
        return [r[0] for r in rows]

    def close(self) -> None:
        self.conn.close()


def build_from_parsed(parsed_dir: Path = None, db_path: Path = None,
                   meta: Dict[str, Any] = None) -> Dict[str, int]:
    """命令行入口: 从 data/parsed 建库。"""
    root = Path(__file__).resolve().parent
    parsed_dir = Path(parsed_dir) if parsed_dir else root / "data" / "parsed"
    db_path = Path(db_path) if db_path else root / "data" / "index" / "rocky_index.sqlite"
    index = LocalIndex(db_path)
    try:
        counts = index.build(parsed_dir / "tables", meta or {})
        index.conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?,?)",
                           ("built_at", __import__("datetime").datetime.now().isoformat()))
        index.conn.commit()
        return counts
    finally:
        index.close()


if __name__ == "__main__":
    import json as _json
    print(_json.dumps(build_from_parsed(), ensure_ascii=False, indent=1))


__all__ = ["LocalIndex", "flatten", "build_from_parsed"]
