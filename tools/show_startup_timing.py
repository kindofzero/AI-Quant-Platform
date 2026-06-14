from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from runtime.startup_timing import latest_startup_timing


def _fmt_ms(value: Any) -> str:
    try:
        return f"{float(value):,.0f} ms"
    except Exception:
        return "-"


def main() -> int:
    parser = argparse.ArgumentParser(description="Show the latest AI Quant Platform GUI startup timing.")
    parser.add_argument("--root", default=str(PROJECT_ROOT), help="Project root. Defaults to this repository.")
    parser.add_argument("--json", action="store_true", help="Print raw JSON.")
    parser.add_argument("--events", action="store_true", help="Print every startup event instead of only slowest phases.")
    args = parser.parse_args()

    payload = latest_startup_timing(args.root)
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
        return 0

    status = payload.get("status", "unknown")
    print(f"Startup status: {status}")
    print(f"Run: {payload.get('run_id', '-')}")
    print(f"Started: {payload.get('started_at', '-')}")
    if payload.get("finished_at"):
        print(f"Finished: {payload.get('finished_at')}")
    print(f"Elapsed: {_fmt_ms(payload.get('elapsed_ms'))}")
    print(f"File: {payload.get('path', Path(args.root) / '.runtime' / 'startup' / 'latest_startup.json')}")

    rows = payload.get("events") if args.events else payload.get("slowest_phases")
    if not isinstance(rows, list) or not rows:
        print("No startup phases recorded yet. Start the GUI once, then run this command again.")
        return 0

    title = "All phases" if args.events else "Slowest phases"
    print(f"\n{title}:")
    for event in rows:
        if not isinstance(event, dict):
            continue
        phase = str(event.get("phase", "-"))
        delta = _fmt_ms(event.get("delta_ms"))
        elapsed = _fmt_ms(event.get("elapsed_ms"))
        detail = str(event.get("detail", "") or "")
        suffix = f" | {detail}" if detail else ""
        print(f"- {phase}: +{delta} | elapsed {elapsed}{suffix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
