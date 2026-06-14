from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from runtime.job_client import LocalJobClient


def _fmt_bool(value: object) -> str:
    return "yes" if bool(value) else "no"


def main() -> None:
    parser = argparse.ArgumentParser(description="Show a lightweight AI Quant Platform system snapshot.")
    parser.add_argument("--root", default=str(Path.cwd()), help="Project root. Defaults to current working directory.")
    parser.add_argument("--bridge-host", default="127.0.0.1", help="Mamba-2 bridge host.")
    parser.add_argument("--bridge-port", type=int, default=8765, help="Mamba-2 bridge port.")
    parser.add_argument("--json", action="store_true", help="Print full JSON.")
    args = parser.parse_args()

    payload = LocalJobClient.from_root(args.root).system_snapshot(
        bridge_host=args.bridge_host,
        bridge_port=args.bridge_port,
    )
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
        return

    print(f"AI Quant Platform snapshot | {payload.get('time', '-')}")
    model = payload.get("active_model", {}) if isinstance(payload.get("active_model"), dict) else {}
    print(
        "Active model: "
        f"{model.get('symbol', '-')}/{model.get('timeframe', '-')} | "
        f"family={model.get('family', '-')} | scenario={model.get('scenario', '-')} | "
        f"status={model.get('status', '-') or '-'} | id={model.get('model_id', '-') or '-'}"
    )
    processes = payload.get("processes", {}) if isinstance(payload.get("processes"), dict) else {}
    for name in ("python", "wsl"):
        item = processes.get(name, {}) if isinstance(processes.get(name), dict) else {}
        print(f"{name.upper()} processes: {item.get('count', 0)} | memory={item.get('memory_mb', 0)} MB")
    bridge = payload.get("mamba2_bridge", {}) if isinstance(payload.get("mamba2_bridge"), dict) else {}
    launchers = bridge.get("launchers", {}) if isinstance(bridge.get("launchers"), dict) else {}
    print(
        "Mamba-2 bridge: "
        f"port_open={_fmt_bool(bridge.get('port_open'))} | ready={_fmt_bool(bridge.get('ready'))} | "
        f"{bridge.get('host', '127.0.0.1')}:{bridge.get('port', '-')} | "
        f"launchers={launchers.get('count', 0)}"
    )
    wsl = payload.get("wsl", {}) if isinstance(payload.get("wsl"), dict) else {}
    running = wsl.get("running", []) if isinstance(wsl.get("running"), list) else []
    print(f"WSL running distros: {', '.join(item.get('name', '-') for item in running if isinstance(item, dict)) or '-'}")
    gpu = payload.get("gpu", {}) if isinstance(payload.get("gpu"), dict) else {}
    if gpu.get("available"):
        for gpu_item in gpu.get("gpus", []):
            if not isinstance(gpu_item, dict):
                continue
            print(
                "GPU: "
                f"{gpu_item.get('name', '-')} | util={gpu_item.get('utilization_pct', '-')}% | "
                f"mem={gpu_item.get('memory_used_mb', '-')}/{gpu_item.get('memory_total_mb', '-')} MB "
                f"({gpu_item.get('memory_used_pct', '-')}%) | temp={gpu_item.get('temperature_c', '-')}C"
            )
    else:
        print(f"GPU: unavailable | {gpu.get('error', '-')}")
    latest_job = payload.get("latest_job", {}) if isinstance(payload.get("latest_job"), dict) else {}
    if latest_job:
        event = latest_job.get("last_event", {}) if isinstance(latest_job.get("last_event"), dict) else {}
        print(f"Latest job: {latest_job.get('job_id', '-')} | event={event.get('event', event.get('status', '-'))}")


if __name__ == "__main__":
    main()
