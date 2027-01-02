"""Windows UI Automation 只读探测(V3.2)。

做法:
    * 用 ctypes 调 user32 枚举顶层窗口(标题 / 类名 / 进程 / 是否可见);
    * 用 Windows 自带的 UIAutomationClient(PowerShell 桥)导出控件树;
    * 只读公开暴露的自动化属性(Name / AutomationId / ControlType / Value / Text);
    * 不读进程内存, 不注入, 不 Hook。

若目标窗口不存在, **如实报告不可用**, 不返回任何伪造结果。
"""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ctypes import wintypes

#: 明曦窗口可能出现的标题/类名关键词。
WINDOW_KEYWORDS = ("明曦", "洛克", "MingXi", "MxMicro", "微端", "Roco Kingdom",
                   "Roco kingdom")

#: 战局相关语义分组(用于在控件树里找可能的数据出口)。
SIGNAL_KEYWORDS = {
    "battle": ("战斗", "对战", "回合", "battle", "combat"),
    "spirit": ("精灵", "宠物", "spirit", "pet"),
    "skill": ("技能", "skill"),
    "hp": ("hp", "生命", "精力", "血量", "health"),
    "pp": ("pp", "耐久"),
    "weather": ("天气", "环境", "weather"),
    "status": ("中毒", "睡眠", "烧伤", "冰冻", "麻醉", "寄生", "混乱", "异常状态"),
    "level": ("等级", "lv", "level"),
    "buff": ("强化", "提升", "buff"),
}

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DUMP_SCRIPT = os.path.join(SCRIPT_DIR, "uia_dump.ps1")
SELFTEST_SCRIPT = os.path.join(SCRIPT_DIR, "uia_selftest.ps1")


def find_windows(keywords=WINDOW_KEYWORDS) -> list:
    """枚举顶层窗口(只读)。"""
    if os.name != "nt":
        return []
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    out = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def _text(hwnd):
        buf = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buf, 512)
        return buf.value

    def _class(hwnd):
        buf = ctypes.create_unicode_buffer(512)
        user32.GetClassNameW(hwnd, buf, 512)
        return buf.value

    def _pid(hwnd):
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)

    def callback(hwnd, lparam):
        try:
            title = _text(hwnd)
            cls = _class(hwnd)
            visible = bool(user32.IsWindowVisible(hwnd))
            pid = _pid(hwnd)
        except Exception:
            return True
        if not title and not cls:
            return True
        haystack = (title + " " + cls).lower()
        matched = [k for k in keywords if k.lower() in haystack]
        out.append({"handle": int(hwnd), "title": title, "class_name": cls,
                    "process_id": pid, "visible": visible,
                    "matched_keywords": matched})
        return True

    user32.EnumWindows(WNDENUMPROC(callback), 0)
    return out


def run_dump(handle: int = 0, title_filter: str = "", max_elements: int = 400,
             out_file: str = "") -> dict:
    """调用 PowerShell 桥导出控件树。"""
    if not os.path.isfile(DUMP_SCRIPT):
        return {"ok": False, "error": "缺少 UIA 导出脚本: {}".format(DUMP_SCRIPT),
                "elements": [], "windows": []}
    target = out_file
    if not target:
        import tempfile
        target = os.path.join(tempfile.mkdtemp(prefix="uia-dump-"), "dump.json")
    cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
           "-File", DUMP_SCRIPT, "-Handle", str(handle), "-MaxElements",
           str(max_elements), "-OutFile", target]
    if title_filter:
        cmd += ["-TitleFilter", title_filter]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=180)
    except Exception as exc:
        return {"ok": False, "error": "调用 PowerShell 失败: {}".format(exc),
                "elements": [], "windows": []}
    if not os.path.isfile(target):
        return {"ok": False,
                "error": "PowerShell 没有产出结果文件 (stdout={})".format(
                    proc.stdout.decode("utf-8", "replace")[:400]),
                "elements": [], "windows": []}
    with open(target, encoding="utf-8-sig") as fh:
        try:
            data = json.load(fh)
        except ValueError as exc:
            return {"ok": False, "error": "结果不是合法 JSON: {}".format(exc),
                    "elements": [], "windows": []}
    data["_stderr"] = proc.stderr.decode("utf-8", "replace")[:400]
    return data


def classify_elements(elements) -> dict:
    """在控件树里找可能承载战局信息的控件。"""
    buckets = {k: [] for k in SIGNAL_KEYWORDS}
    for el in elements or []:
        blob = " ".join(str(el.get(k, "") or "")
                        for k in ("name", "automation_id", "value", "text",
                                  "class_name")).lower()
        if not blob.strip():
            continue
        for key, words in SIGNAL_KEYWORDS.items():
            if any(w.lower() in blob for w in words):
                buckets[key].append(el)
    return {k: v for k, v in buckets.items()}


def probe(keywords=WINDOW_KEYWORDS, max_elements: int = 400) -> dict:
    """探测明曦窗口的公开 UI Automation 数据。"""
    result = {
        "engine": "Windows UI Automation (UIAutomationClient)",
        "available": False,
        "reason": "",
        "keywords": list(keywords),
        "windows_found": [],
        "elements": [],
        "element_count": 0,
        "signals": {},
    }
    if os.name != "nt":
        result["reason"] = "非 Windows 环境, 无法使用 UI Automation"
        return result
    windows = find_windows(keywords)
    result["windows_found"] = [w for w in windows if w["matched_keywords"]]
    if not result["windows_found"]:
        result["reason"] = ("未找到匹配 {} 的窗口(明曦客户端未运行, 或本机未安装)".format(list(keywords)))
        return result
    target = result["windows_found"][0]
    dumped = run_dump(handle=target["handle"], max_elements=max_elements)
    if not dumped.get("ok"):
        result["reason"] = "UI Automation 导出失败: {}".format(dumped.get("error"))
        return result
    result["available"] = True
    result["elements"] = dumped.get("elements", [])
    result["element_count"] = dumped.get("element_count", len(result["elements"]))
    result["signals"] = classify_elements(result["elements"])
    result["target_window"] = target
    return result


def self_test() -> dict:
    """自检: 造一个带战局字样的窗口, 验证 UIA 读取管道确实可用。"""
    out = {"ok": False, "error": "", "elements": [], "signals": {}}
    if os.name != "nt":
        out["error"] = "非 Windows 环境"
        return out
    if not os.path.isfile(SELFTEST_SCRIPT):
        out["error"] = "缺少自检脚本"
        return out
    import tempfile
    target = os.path.join(tempfile.mkdtemp(prefix="uia-selftest-"), "selftest.json")
    cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
           "-File", SELFTEST_SCRIPT, "-OutFile", target]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=180)
    except Exception as exc:
        out["error"] = "自检脚本执行失败: {}".format(exc)
        return out
    if not os.path.isfile(target):
        out["error"] = "自检没有产出结果 (stdout={})".format(
            proc.stdout.decode("utf-8", "replace")[:300])
        return out
    with open(target, encoding="utf-8-sig") as fh:
        try:
            data = json.load(fh)
        except ValueError as exc:
            out["error"] = "自检结果不是合法 JSON: {}".format(exc)
            return out
    out["elements"] = data.get("elements", [])
    out["signals"] = classify_elements(out["elements"])
    out["ok"] = bool(out["elements"])
    out["element_count"] = data.get("element_count", len(out["elements"]))
    if not out["ok"]:
        out["error"] = data.get("error", "自检没有读到任何控件")
    return out


__all__ = ["WINDOW_KEYWORDS", "SIGNAL_KEYWORDS", "find_windows", "run_dump",
           "classify_elements", "probe", "self_test"]
