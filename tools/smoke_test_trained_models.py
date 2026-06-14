from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import load_config  # noqa: E402
from layer_presets import apply_stack_scenario  # noqa: E402
from main import TradingApplication  # noqa: E402


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _trained_models() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for path in ROOT.glob("models/versions/**/version_status.json"):
        try:
            status = _read_json(path)
        except Exception:
            continue
        if str(status.get("summary_status") or status.get("status") or "").lower() != "trained":
            continue
        rows.append(
            {
                "id": str(status.get("model_display_id") or ""),
                "family": str(status.get("stack_family") or ""),
                "symbol": str(status.get("symbol") or ""),
                "tf": str(status.get("timeframe") or "M15"),
                "scenario": str(status.get("selected_stack_scenario") or ""),
                "trained_at": str(status.get("trained_at") or ""),
                "path": str(path),
            }
        )
    rows.sort(key=lambda row: (row["symbol"], row["family"], row["id"], row["trained_at"], row["path"]))
    return rows


def _apply_status_config(config: Any, status: dict[str, Any]) -> None:
    scenario = str(status.get("selected_stack_scenario") or status.get("scenario") or "")
    if scenario:
        try:
            apply_stack_scenario(config, scenario)
        except Exception as exc:
            print(f"[warn] scenario apply failed for {scenario}: {exc}", flush=True)

    for key in (
        "stack_family",
        "selected_layer_preset",
        "sequence_backend",
        "experimental_foundation_runtime",
    ):
        value = status.get(key)
        if value not in (None, "") and hasattr(config, key):
            setattr(config, key, value)
    if scenario and hasattr(config, "selected_stack_scenario"):
        setattr(config, "selected_stack_scenario", scenario)

    for key, value in dict(status.get("layer_toggles") or {}).items():
        if hasattr(config.layer_toggles, key):
            setattr(config.layer_toggles, key, bool(value))

    for settings_key in (
        "mamba2_ssd_lab_settings",
        "xlstm_chronos_lab_settings",
        "mamba_style_settings",
        "next_gen_settings",
    ):
        settings = dict(status.get(settings_key) or {})
        mapping = {
            "router_mode": "next_gen_router_mode",
            "foundation_mode": "next_gen_foundation_mode",
            "foundation_sources": "next_gen_foundation_sources",
            "use_regime_router": "next_gen_use_regime_router",
            "use_strict_risk_layer": "next_gen_use_strict_risk_layer",
            "experimental_foundation_runtime": "experimental_foundation_runtime",
            "wsl_mamba2_bridge_enabled": "wsl_mamba2_bridge_enabled",
            "wsl_mamba2_bridge_auto_start": "wsl_mamba2_bridge_auto_start",
            "wsl_mamba2_train_sidecar": "wsl_mamba2_train_sidecar",
            "wsl_mamba2_blend_weight": "wsl_mamba2_blend_weight",
        }
        for source_key, target_key in mapping.items():
            if source_key in settings and hasattr(config, target_key):
                setattr(config, target_key, settings[source_key])

    safe_overrides = {
        "backtest_forward_mode": False,
        "backtest_mt5_parity_mode": False,
        "backtest_execution_mode": "m1_replay",
        "backtest_execution_timeframe": "M1",
        "backtest_initial_deposit": 500.0,
        "entry_confidence_threshold": 0.10,
    }
    for key, value in safe_overrides.items():
        if hasattr(config, key):
            setattr(config, key, value)


def _stats_from_payload(payload: Any) -> dict[str, Any]:
    if isinstance(payload, list) and payload:
        payload = payload[0]
    if not isinstance(payload, dict):
        return {"raw": str(payload)}
    stats = dict(payload.get("stats") or {})
    return {
        "trades": stats.get("trades"),
        "win_rate_pct": round(float(stats.get("win_rate") or 0.0) * 100.0, 2),
        "net_pnl": round(float(stats.get("net_pnl") or 0.0), 2),
        "profit_factor": None if stats.get("profit_factor") is None else round(float(stats.get("profit_factor")), 2),
        "max_drawdown_pct": round(float(stats.get("max_drawdown") or 0.0) * 100.0, 2),
        "ending_equity": round(float(stats.get("ending_equity") or 0.0), 2),
        "sharpe": None if stats.get("sharpe_ratio") is None else round(float(stats.get("sharpe_ratio")), 2),
        "quality_status": stats.get("quality_status"),
        "manifest_path": payload.get("manifest_path"),
        "decision_report_path": payload.get("decision_report_path"),
    }


def _progress_sink(event: Any) -> None:
    return None


def run_chunk(chunk: int, chunk_size: int, start_date: str, end_date: str) -> Path:
    all_rows = _trained_models()
    selected = all_rows[(chunk - 1) * chunk_size : chunk * chunk_size]
    out_path = ROOT / "research" / "reports" / f"trained_models_smoke_chunk_{chunk:02d}_20260601.json"
    payload: dict[str, Any] = {
        "chunk": chunk,
        "chunk_size": chunk_size,
        "start_date": start_date,
        "end_date": end_date,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "results": [],
    }
    _write_json(out_path, payload)

    config = load_config(ROOT / "config.json")
    app = TradingApplication(config)
    for row in selected:
        status_path = Path(row["path"])
        status = _read_json(status_path)
        result: dict[str, Any] = {
            **row,
            "status_file": str(status_path),
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        print(f"[{chunk}] {row['id']} {row['family']} {row['symbol']} {row['scenario']}", flush=True)
        try:
            _apply_status_config(config, status)
            app.activate_model_stack_version(status_path)
            if hasattr(app.risk_manager, "entry_confidence_threshold"):
                app.risk_manager.entry_confidence_threshold = 0.10
            if hasattr(app.risk_manager, "risk_per_trade"):
                app.risk_manager.risk_per_trade = 0.01
            raw = app.run_backtest(
                [row["symbol"]],
                row["tf"] or "M15",
                bars=300,
                start_date=start_date,
                end_date=end_date,
                initial_deposit=500.0,
                lot_mode="auto",
                fixed_lot=0.02,
                entry_confidence_threshold=0.10,
                progress_callback=_progress_sink,
            )
            result["ok"] = True
            result["stats"] = _stats_from_payload(raw)
        except Exception as exc:
            result["ok"] = False
            result["error"] = str(exc)
            result["trace"] = traceback.format_exc()
        result["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        payload["results"].append(result)
        payload["finished_at"] = result["finished_at"]
        _write_json(out_path, payload)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunk", type=int, required=True)
    parser.add_argument("--chunk-size", type=int, default=5)
    parser.add_argument("--start-date", default="2025-12-01")
    parser.add_argument("--end-date", default="2025-12-03")
    args = parser.parse_args()
    path = run_chunk(args.chunk, args.chunk_size, args.start_date, args.end_date)
    print(f"WROTE {path}")
    data = _read_json(path)
    failed = [row for row in data.get("results", []) if not row.get("ok")]
    return 2 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
