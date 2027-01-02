"""ROCKY AI 战局面板启动脚本(V3.1)。

用法:
    python battle_dashboard.py                # 打开 http://127.0.0.1:8765/
    python battle_dashboard.py --port 9000
    python battle_dashboard.py --host 0.0.0.0   # 允许局域网访问(注意截图仍在本地)

面板只做"看图 -> 识别 -> 人工确认 -> 生成 BattleState", 不会自动操作游戏。
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ui.dashboard.server import available_backends, serve


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ROCKY AI 战局面板")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    backends = available_backends()
    if not backends.get("tesseract"):
        print("提示: 本机没有 tesseract, 面板不会自动识别截图文字。")
        print("      可选做法: 在面板里粘贴 OCR 文本, 或直接手动录入。")
    serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
