"""端到端演练: 真实明曦数据 -> 静态目录 -> Battle State -> 战术简报。

注意: 本机没有正在进行中的对局, 因此"观测数据"是**合成的演示输入**,
仅用于打通链路; 真实观测需由上层适配器提供(见 battle/recognizer.py 的说明)。
输出中会显式标注 observation_source = SYNTHETIC_DEMO。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from battle.analyst import tactical_brief
from battle.catalog import MingXiCatalog
from battle.recommender import recommend
from battle.recognizer import BattleRecognizer
from datasource import MingXiDataSource

SYNTHETIC_OBSERVATION = {
    "battle_id": "demo-battle-001",
    "phase": "combat",
    "round": 3,
    "weather_id": "1",
    "source": "SYNTHETIC_DEMO",
    "self": {"spirits": [{
        "id": "3262", "hp": 100, "max_hp": 120, "pp": 25, "max_pp": 30, "level": 30,
        # 真实目录中的技能 id: 1198 F088重炮(power 255/ppMax 10), 3151 物理毁灭(power 255/ppMax 20),
        # 10001 睡眠(power 未知, 状态类技能)
        "skills": [{"id": "1198", "current_pp": 2}, {"id": "3151", "current_pp": 8},
                   {"id": "10001", "current_pp": 3}],
        "equipment": [{"id": "1"}],
    }]},
    "enemy": {"spirits": []},
    "turn_order": ["3262"],
}


def main() -> int:
    ds = MingXiDataSource()
    manifest = ds.snapshot()
    snapshot = Path(manifest["snapshot_dir"])
    catalog = MingXiCatalog.from_snapshot(snapshot)
    state = BattleRecognizer(catalog).build(SYNTHETIC_OBSERVATION)
    options = recommend(state, catalog)
    brief = tactical_brief(state, catalog, options)
    brief["observation_source"] = "SYNTHETIC_DEMO(本机无进行中的对局, 仅打通链路)"
    brief["snapshot_dir"] = str(snapshot)

    out = Path(__file__).resolve().parent / "data" / "parsed" / "battle_demo_brief.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "catalog_stats": brief["catalog_stats"],
        "known_ratio": brief["state_summary"]["known_ratio"],
        "unknown_count": brief["unknown_count"],
        "options": [{"skill_id": o["skill_id"], "name": o["name"],
                     "score": o["score"], "confidence": o["confidence"]}
                    for o in brief["options"]],
        "top_reasons": brief["top_option"]["reasons"][:4],
        "top_caveats": brief["top_option"]["caveats"][:3],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
