from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from foundation_validation import build_model_validation_passport
from training.experiment_leaderboard import ExperimentLeaderboard


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a frozen Foundation validation passport for one model.")
    parser.add_argument("--root", default=str(ROOT), help="Project root")
    parser.add_argument("--model-id", required=True, help="Display model id, for example MODEL_ID")
    parser.add_argument("--symbol", required=True, help="Trading symbol, for example BTCUSD")
    parser.add_argument("--timeframe", required=True, help="Timeframe, for example M15")
    parser.add_argument("--family", default="", help="Optional stack family, for example mamba2_ssd_lab")
    parser.add_argument("--rebuild-leaderboard", action="store_true", help="Rebuild leaderboard before validation")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    os.chdir(root)
    if args.rebuild_leaderboard:
        ExperimentLeaderboard(root).rebuild()

    payload = build_model_validation_passport(
        project_root=root,
        model_id=args.model_id,
        symbol=args.symbol,
        timeframe=args.timeframe,
        stack_family=args.family,
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

