"""明曦相关路径定位。

全部路径都来自环境变量或已知约定, 不做任何写操作。
"""
from __future__ import annotations

import os
from typing import Dict, List

#: 明曦数据目录(相对 %APPDATA%)。
APPDATA_SUBDIR = os.path.join("Tencent", "MingXi", "MxMicroClient")
#: 明曦临时目录(相对 %LOCALAPPDATA%\\Temp), 客户端退出后会删除内容。
TEMP_SUBDIR = os.path.join("MingXi",)
#: 主配置文件。
CONFIG_NAME = "MxMicroClient.config"


def appdata_dir() -> str:
    """%APPDATA%\\Tencent\\MingXi\\MxMicroClient"""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, APPDATA_SUBDIR)


def temp_dir() -> str:
    """%LOCALAPPDATA%\\Temp\\MingXi"""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Temp", TEMP_SUBDIR)


def config_path() -> str:
    return os.path.join(appdata_dir(), CONFIG_NAME)


def watch_targets() -> List[str]:
    """需要监测文件变化的目录(两个)。"""
    return [appdata_dir(), temp_dir()]


def describe() -> Dict[str, object]:
    """路径概览(便于报告里写清楚探测范围)。"""
    return {
        "appdata_dir": appdata_dir(),
        "appdata_dir_exists": os.path.isdir(appdata_dir()),
        "temp_dir": temp_dir(),
        "temp_dir_exists": os.path.isdir(temp_dir()),
        "config_path": config_path(),
        "config_exists": os.path.isfile(config_path()),
    }


__all__ = ["APPDATA_SUBDIR", "TEMP_SUBDIR", "CONFIG_NAME", "appdata_dir", "temp_dir",
           "config_path", "watch_targets", "describe"]
