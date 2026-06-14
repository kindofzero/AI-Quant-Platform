from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from runtime.mt5_preflight import mt5_preflight


def _cleanup_plan(report: dict[str, object]) -> dict[str, object]:
    target_root = str(report.get("target_root", "") or "").lower()
    processes = list(report.get("processes", []) or [])
    target = [
        process
        for process in processes
        if str(Path(str(process.get("ExecutablePath", "") or "")).parent).lower() == target_root
    ]
    keep = None
    plain = [process for process in target if "/config:" not in str(process.get("CommandLine", "") or "").lower()]
    if plain:
        keep = plain[0]
    elif target:
        keep = target[0]
    terminate = [
        process
        for process in target
        if keep is not None and int(process.get("ProcessId", -1) or -1) != int(keep.get("ProcessId", -1) or -1)
    ]
    return {
        "schema_version": "mt5_process_cleanup_plan_v1",
        "preflight_verdict": report.get("verdict"),
        "target_root": report.get("target_root"),
        "keep_process": keep,
        "candidate_terminate_processes": terminate,
        "note": "Dry-run only. Close candidate processes manually or rerun with an explicit process-management workflow.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a dry-run MT5 duplicate process cleanup plan.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--terminal-path", default="")
    parser.add_argument("--config", default="config.json")
    args = parser.parse_args()
    report = mt5_preflight(project_root=args.root, terminal_path=args.terminal_path, config_path=args.config, strict_for_job=True)
    plan = _cleanup_plan(report)
    print(json.dumps(plan, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
