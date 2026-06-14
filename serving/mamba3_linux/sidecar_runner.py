from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from serving.mamba3_linux.client import Mamba3BridgeClient


def _write_result(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args:
        print("Usage: python -m serving.mamba3_linux.sidecar_runner <request.json>", file=sys.stderr)
        return 2

    request_path = Path(args[0]).resolve()
    request = json.loads(request_path.read_text(encoding="utf-8"))
    result_path = Path(str(request.get("result_path") or request_path.with_suffix(".result.json"))).resolve()
    started_at = datetime.now()
    started_perf = time.perf_counter()

    client = Mamba3BridgeClient(
        host=str(request.get("host") or "127.0.0.1"),
        port=int(request.get("port") or 8766),
        distro=str(request.get("distro") or "Ubuntu-24.04"),
        venv_path=str(request.get("venv_path") or "~/.venvs/mamba3_bot"),
        workspace=Path(str(request.get("workspace") or Path.cwd())),
        timeout_seconds=float(request.get("bridge_timeout_seconds") or 3.0),
    )

    try:
        if bool(request.get("restart_bridge", False)):
            try:
                client.stop()
                time.sleep(1.5)
            except Exception:
                pass

        start_result = client.start(wait_seconds=float(request.get("start_wait_seconds") or 75.0))
        if not bool(start_result.get("ok", False)):
            payload = {
                "ok": False,
                "error": f"Could not start Linux Mamba-3 bridge: {start_result.get('error', '')}",
                "start_result": start_result,
            }
            _write_result(result_path, payload)
            print(json.dumps(payload, ensure_ascii=False), flush=True)
            return 3

        result = client.train_trading_model(
            csv_path=Path(str(request["csv_path"])),
            artifact_path=Path(str(request["artifact_path"])),
            feature_columns=list(request.get("feature_columns") or []),
            target_column=str(request.get("target_column") or "mamba3_target"),
            max_windows=int(request.get("max_windows") or 30000),
            sequence_length=int(request.get("sequence_length") or 96),
            epochs=int(request.get("epochs") or 4),
            batch_size=int(request.get("batch_size") or 4),
            learning_rate=float(request.get("learning_rate") or 0.00055),
            d_model=int(request.get("d_model") or 96),
            resume=bool(request.get("resume", False)),
            timeout_seconds=float(request.get("timeout_seconds") or 3600.0),
        )
        result.setdefault("ok", bool(result.get("ok", False)))
        result["runner"] = {
            "started_at": started_at.isoformat(timespec="seconds"),
            "finished_at": datetime.now().isoformat(timespec="seconds"),
            "duration_seconds": round(time.perf_counter() - started_perf, 3),
            "request_path": str(request_path),
        }
        _write_result(result_path, result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return 0 if bool(result.get("ok", False)) else 1
    except Exception as exc:
        payload = {
            "ok": False,
            "error": str(exc),
            "runner": {
                "started_at": started_at.isoformat(timespec="seconds"),
                "finished_at": datetime.now().isoformat(timespec="seconds"),
                "duration_seconds": round(time.perf_counter() - started_perf, 3),
                "request_path": str(request_path),
            },
        }
        _write_result(result_path, payload)
        print(json.dumps(payload, ensure_ascii=False), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
