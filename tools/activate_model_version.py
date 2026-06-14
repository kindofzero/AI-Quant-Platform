from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import load_config
from main import TradingApplication


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def run(args: argparse.Namespace) -> dict[str, Any]:
    status_path = Path(args.status_file).resolve()
    before_version = _read_json(status_path, {})
    config = load_config(args.config or ROOT / "config.json")
    app = TradingApplication(config)
    activation = app.activate_model_stack_version(status_path)
    active_status_path = Path(str(activation.get("status_file", "") or ""))
    after_active = _read_json(active_status_path, {})
    payload = {
        "schema_version": "activate_model_version_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "status_file": str(status_path),
        "model_display_id": before_version.get("model_display_id", ""),
        "model_version_id": before_version.get("model_version_id", ""),
        "symbol": before_version.get("symbol", ""),
        "timeframe": before_version.get("timeframe", ""),
        "stack_family": before_version.get("stack_family", ""),
        "activation": activation,
        "active_status_file": str(active_status_path),
        "active_activated_from_version": after_active.get("activated_from_version", ""),
        "active_artifact_fingerprints": after_active.get("artifact_fingerprints", {}),
    }
    if args.output:
        output = Path(args.output).resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        payload["output_path"] = str(output)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Activate a saved model version through the platform version manager.")
    parser.add_argument("status_file")
    parser.add_argument("--config", default="")
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    payload = run(args)
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
