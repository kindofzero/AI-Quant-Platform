"""Tiny no-promotion training smoke for the `frontier_2026_apex` flagship scenario.

The shared ``tools/top_scenarios_training_smoke.py`` only smoke-tests scenarios that already
appear on the experiment leaderboard, and it force-disables the foundation blend for speed
(``_configure_smoke_run`` sets ``next_gen_foundation_mode = "disabled"``). The 2026 flagship is
brand new (not on the leaderboard yet) and its headline edge is exactly the
TimesFM + Chronos-2 + Moirai foundation blend, so this thin driver:

* reuses the proven smoke configuration / summary helpers (no logic duplication),
* targets ``frontier_2026_apex`` directly, and
* re-enables the foundation blend with a small ``training_smoke_foundation_max_windows`` cap so
  the foundation path is actually exercised while staying fast.

It never promotes or touches the active/live model (clean_retrain + block-promotion are kept on
by the reused smoke configuration).

Usage:
    py -3 tools/frontier_2026_apex_smoke.py --symbol BTCUSD --timeframe M15 \
        --bars 5000 --start-date 2026-04-01 --end-date 2026-05-06 --epochs 1 --device auto
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import load_config  # noqa: E402
from layer_presets import stack_scenario_map  # noqa: E402

# Reuse the shared smoke harness helpers so this driver stays in lock-step with the
# canonical smoke configuration (clean_retrain, no-promotion, smoke caps, path collection).
from tools.top_scenarios_training_smoke import (  # noqa: E402
    _collect_summary_paths,
    _configure_smoke_run,
    _safe_config_payload,
)


SCENARIO_KEY = "frontier_2026_apex"
SMOKE_ROOT = ROOT / ".runtime" / "training_smoke"
DEFAULT_FOUNDATION_MODE = "timesfm_chronos2_moirai"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _intended_foundation_mode() -> str:
    scenario = stack_scenario_map().get(SCENARIO_KEY)
    if scenario is None:
        return DEFAULT_FOUNDATION_MODE
    return str(scenario.settings.get("next_gen_foundation_mode", DEFAULT_FOUNDATION_MODE) or DEFAULT_FOUNDATION_MODE)


def run_smoke(args: argparse.Namespace) -> dict[str, Any]:
    if SCENARIO_KEY not in stack_scenario_map():
        raise SystemExit(f"Scenario '{SCENARIO_KEY}' is not registered in layer_presets.py")

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = SMOKE_ROOT / f"frontier_apex_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)

    candidate: dict[str, Any] = {
        "symbol": str(args.symbol).upper(),
        "timeframe": str(args.timeframe).upper(),
        "scenario": SCENARIO_KEY,
        "stack_family": "mamba2_ssd_lab",
        "smoke_rank": 1,
    }

    foundation_mode = _intended_foundation_mode()
    report: dict[str, Any] = {
        "schema_version": "frontier_2026_apex_smoke_v1",
        "run_id": run_id,
        "started_at": _utc_now(),
        "settings": {
            "symbol": candidate["symbol"],
            "timeframe": candidate["timeframe"],
            "scenario": SCENARIO_KEY,
            "start_date": str(args.start_date),
            "end_date": str(args.end_date),
            "bars": int(args.bars),
            "epochs": int(args.epochs),
            "device": str(args.device),
            "foundation_mode": foundation_mode,
            "foundation_windows": int(args.foundation_windows),
        },
        "results": [],
    }

    from main import TradingApplication  # noqa: WPS433 — heavy import, defer until needed

    base_config = load_config(ROOT / "config.json")
    step_started = time.time()
    events_path = run_dir / "events.jsonl"

    def progress_callback(payload: Any) -> None:
        with events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"time": _utc_now(), "payload": payload}, ensure_ascii=False, default=str) + "\n")

    result: dict[str, Any] = {
        "candidate": candidate,
        "started_at": _utc_now(),
        "events_path": str(events_path.resolve()),
    }
    try:
        config = _configure_smoke_run(base_config, candidate, args)
        # The shared smoke configuration deliberately disables the foundation blend for speed.
        # Re-enable it here (the whole point of the flagship) but keep it tiny via the smoke cap.
        config.next_gen_foundation_mode = foundation_mode
        config.next_gen_use_foundation_features = True
        config.training_smoke_foundation_max_windows = int(args.foundation_windows)
        result["foundation_mode_applied"] = foundation_mode
        result["foundation_sources"] = list(config.resolved_next_gen_foundation_sources())

        (run_dir / "config_snapshot.json").write_text(
            json.dumps(_safe_config_payload(config), indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
        app = TradingApplication(config)
        summary = app.train_model_stack(
            symbol=candidate["symbol"],
            timeframe=candidate["timeframe"],
            bars=int(args.bars),
            start_date=str(args.start_date),
            end_date=str(args.end_date),
            progress_callback=progress_callback,
            stop_event=Event(),
            resume=False,
        )
        status_text = str(summary.get("status", "") or "").lower()
        result["status"] = "ok" if status_text in {"trained", "trained_with_warnings"} else "warning"
        result["summary"] = summary
        result["summary_paths"] = _collect_summary_paths(summary)
    except Exception as exc:  # noqa: BLE001 — record any failure for the report
        result["status"] = "error"
        result["error"] = str(exc)
        result["traceback"] = traceback.format_exc()
    finally:
        result["finished_at"] = _utc_now()
        result["duration_seconds"] = round(time.time() - step_started, 3)
        (run_dir / "result.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
        )
        report["results"].append(result)

    report["status"] = (
        "failed" if result.get("status") == "error" else ("review" if result.get("status") == "warning" else "passed")
    )
    report["error_count"] = 1 if result.get("status") == "error" else 0
    report["warning_count"] = 1 if result.get("status") == "warning" else 0
    report["finished_at"] = _utc_now()
    report_path = run_dir / "summary.json"
    report["report_path"] = str(report_path.resolve())
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tiny no-promotion training smoke for the frontier_2026_apex flagship (foundation blend on)."
    )
    parser.add_argument("--symbol", default="BTCUSD")
    parser.add_argument("--timeframe", default="M15")
    parser.add_argument("--start-date", default="2026-04-01")
    parser.add_argument("--end-date", default="2026-05-06")
    parser.add_argument("--bars", type=int, default=5000)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--sequence-length", type=int, default=32)
    parser.add_argument("--hidden-size", type=int, default=16)
    parser.add_argument("--max-samples", type=int, default=1200)
    parser.add_argument("--min-samples", type=int, default=24)
    parser.add_argument("--foundation-windows", type=int, default=8)
    parser.add_argument("--mamba2-windows", type=int, default=256)
    parser.add_argument("--device", choices=["auto", "cpu"], default="auto")
    args = parser.parse_args()

    payload = run_smoke(args)
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return 0 if payload.get("status") in {"passed", "review"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
