"""V2.1 验证脚本: 分段读取 vs 整体读取 —— 等价性与内存实测。

用法:
    python bench_xmlio.py <xml路径> <mode>     # 测单个模式(建议单独进程运行)
    python bench_xmlio.py <xml路径> --compare  # 两种模式结果逐字段比对
"""

import ctypes
import json
import sys
import time
import tracemalloc
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from parser.angel_parser import parse_angel_config


class _ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def peak_working_set_mb():
    """进程峰值工作集(MB)。Windows 下用 psapi, 取不到则返回 None。"""
    try:
        counters = _ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(_ProcessMemoryCounters)
        psapi = ctypes.WinDLL("psapi")
        kernel32 = ctypes.WinDLL("kernel32")
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(_ProcessMemoryCounters), wintypes.DWORD]
        ok = psapi.GetProcessMemoryInfo(
            kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
        return round(counters.PeakWorkingSetSize / 1024 / 1024, 1) if ok else None
    except Exception:
        return None


def run(path, mode):
    tracemalloc.start()
    start = time.perf_counter()
    result = parse_angel_config(path, mode=mode)
    elapsed = time.perf_counter() - start
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    meta = result.get("source_read_meta", {})
    return {
        "mode": mode,
        "tables": len(result["tables"]),
        "rows": sum(t["row_count"] for t in result["tables"].values()),
        "seconds": round(elapsed, 3),
        "python_heap_peak_mb": round(peak / 1024 / 1024, 2),
        "process_peak_working_set_mb": peak_working_set_mb(),
        "segment_count": meta.get("segment_count"),
        "max_segment_bytes": meta.get("max_segment_bytes"),
        "source_bytes": meta.get("source_bytes"),
    }


def comparable(result):
    return {
        "root": result["root"],
        "table_order": result["table_order"],
        "tables": result["tables"],
        "typed_records": result["typed_records"],
    }


def main():
    path = Path(sys.argv[1])
    if sys.argv[2] == "--compare":
        a = parse_angel_config(path, mode="whole")
        b = parse_angel_config(path, mode="segmented")
        ja = json.dumps(comparable(a), ensure_ascii=False, sort_keys=True)
        jb = json.dumps(comparable(b), ensure_ascii=False, sort_keys=True)
        print("identical_structure =", ja == jb)
        print("whole_json_chars =", len(ja), " segmented_json_chars =", len(jb))
        if ja != jb:
            for key in comparable(a):
                sa = json.dumps(comparable(a)[key], ensure_ascii=False, sort_keys=True)
                sb = json.dumps(comparable(b)[key], ensure_ascii=False, sort_keys=True)
                if sa != sb:
                    print("  DIFF in section:", key)
        return 0 if ja == jb else 1
    print(json.dumps(run(path, sys.argv[2]), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
