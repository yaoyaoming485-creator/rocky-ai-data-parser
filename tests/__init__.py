"""ROCKY AI 测试包。

把项目根目录加入 sys.path, 使测试可以在任意工作目录下运行:
    python -m unittest discover -s tests -t .
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
