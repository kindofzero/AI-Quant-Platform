from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import argparse
import json
from datetime import datetime
from typing import Any

from utils.jsonio import _read_json
from config import load_config
from main import TradingApplication

# Additive: single-source-of-truth verification (does not modify core loading).
try:
    from tools import active_model_consistency as _amc
except Exception:  # pragma: no cover - keep activation working even if helper missing
    _amc = None


def run(args: argparse.Namespace) -> dict[str, Any]:
    status_path = Path(args.status_file).resolve()
    before_version = _read_json(status_path, {})
    config = load_config(args.config or ROOT / "config.json")
    app = TradingApplication(config)
    activation = app.activate_model_stack_version(status_path)
    active_status_path = Path(str(activation.get("status_file", "") or ""))
    after_active = _read_json(active_status_path, {})
    payload = {
        "schema_version": "activate_model_version_v2",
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

    # --- Post-activation single-source-of-truth health-check (fail-loud) ---
    sym = before_version.get("symbol") or after_active.get("symbol") or "XAUUSD"
    tf = before_version.get("timeframe") or after_active.get("timeframe") or "M15"
    fam = before_version.get("stack_family") or after_active.get("stack_family") or "current"
    consistency: dict[str, Any] = {"checked": False}
    if _amc is not None and not args.no_verify:
        try:
            if args.reconcile:
                consistency = _amc.reconcile(sym, tf, fam, app=app)
            else:
                consistency = _amc.inspect(sym, tf, fam, app=app)
            consistency["checked"] = True
        except Exception as exc:  # surface, do not crash silently
            consistency = {"checked": True, "error": repr(exc), "consistent": False}
    payload["consistency"] = consistency

    if args.output:
        output = Path(args.output).resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        payload["output_path"] = str(output)

    # Fail-loud: if verification ran and detected divergence, refuse to report success.
    if consistency.get("checked") and consistency.get("consistent") is False and not args.no_verify:
        sys.stderr.write(
            "ACTIVE-MODEL INCONSISTENCY after activation: write=%s read=%s guard=%s\n"
            "  write_path=%s\n  read_path=%s\n"
            "Re-run with --reconcile to copy write->read target, or fix the resolver.\n"
            % (consistency.get("write_display_id"), consistency.get("read_display_id"),
               consistency.get("guard_display_id"), consistency.get("write_status_path"),
               consistency.get("read_status_path")))
        payload["_exit_code"] = 2
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Activate a saved model version through the platform version manager.")
    parser.add_argument("status_file")
    parser.add_argument("--config", default="")
    parser.add_argument("--output", default="")
    parser.add_argument("--no-verify", action="store_true",
                        help="skip post-activation single-source-of-truth health-check")
    parser.add_argument("--reconcile", action="store_true",
                        help="if inconsistent, copy write->read target (reversible) and re-check")
    args = parser.parse_args()
    payload = run(args)
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return int(payload.get("_exit_code", 0))


if __name__ == "__main__":
    raise SystemExit(main())
