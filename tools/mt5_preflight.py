from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from runtime.mt5_preflight import mt5_preflight


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a passive MT5 process/IPC preflight audit.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--terminal-path", default="")
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--advisory", action="store_true", help="Do not escalate duplicate target processes to blocked.")
    parser.add_argument("--ipc-probe", action="store_true", help="Run a real MetaTrader5.initialize IPC readiness probe.")
    parser.add_argument("--ipc-probe-timeout-seconds", type=float, default=90.0)
    args = parser.parse_args()
    report = mt5_preflight(
        project_root=args.root,
        terminal_path=args.terminal_path,
        config_path=args.config,
        strict_for_job=not bool(args.advisory),
        ipc_probe=bool(args.ipc_probe),
        ipc_probe_timeout_seconds=float(args.ipc_probe_timeout_seconds),
    )
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    return 0 if report["verdict"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
