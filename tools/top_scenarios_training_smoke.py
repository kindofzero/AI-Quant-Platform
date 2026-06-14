from __future__ import annotations

import argparse
import ast
import copy
import json
import math
import sys
import time
import traceback
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import load_config  # noqa: E402
from layer_presets import apply_stack_scenario, stack_scenario_map  # noqa: E402
from stack_aliases import canonical_stack_family  # noqa: E402


SMOKE_ROOT = ROOT / ".runtime" / "training_smoke"
LEADERBOARD_PATH = ROOT / "research" / "leaderboards" / "experiment_leaderboard.csv"
DELETED_MODEL_IDS = {"M0042", "M0045", "M0046"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _float_value(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or str(value).strip().lower() in {"", "nan", "none", "null", "-"}:
            return default
        number = float(value)
        return number if math.isfinite(number) else default
    except (TypeError, ValueError):
        return default


def _extra_dict(value: Any) -> dict[str, Any]:
    text = str(value or "").strip()
    if not text:
        return {}
    try:
        parsed = ast.literal_eval(text)
    except Exception:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _scenario_from_row(row: dict[str, Any], scenario_keys: set[str]) -> str:
    for key in ("selected_stack_scenario", "scenario", "stack_scenario"):
        value = str(row.get(key, "") or "").strip()
        if value in scenario_keys:
            return value
    extra = _extra_dict(row.get("extra", ""))
    run_settings = extra.get("run_settings", {}) if isinstance(extra.get("run_settings"), dict) else {}
    for value in (
        run_settings.get("selected_preset"),
        extra.get("selected_preset"),
        row.get("stack_variant"),
    ):
        text = str(value or "").strip()
        if text in scenario_keys:
            return text
    family = canonical_stack_family(row.get("stack_family", "") or "")
    variant = str(row.get("stack_variant", "") or "").strip()
    fallback_by_family = {
        "next_gen": "hybrid_quant_smc_lab",
        "mamba2_ssd_lab": "mamba2_ssd_hybrid_systems",
        "mamba3_lab": "mamba3_quality_production",
        "xlstm_chronos_lab": "renaissance_lab",
        "mamba_style": "renaissance_mamba_style",
    }
    for value in (variant, fallback_by_family.get(family, "")):
        if value in scenario_keys:
            return value
    return ""


def select_top_candidates(limit: int) -> list[dict[str, Any]]:
    if not LEADERBOARD_PATH.exists():
        raise FileNotFoundError(f"Leaderboard not found: {LEADERBOARD_PATH}")
    frame = pd.read_csv(LEADERBOARD_PATH)
    scenario_keys = set(stack_scenario_map().keys())
    candidates: list[dict[str, Any]] = []
    for _, series in frame.iterrows():
        row = {key: (value.item() if hasattr(value, "item") else value) for key, value in series.to_dict().items()}
        model_id = str(row.get("model_id", "") or "").strip().upper()
        if model_id in DELETED_MODEL_IDS:
            continue
        status = str(row.get("status", "") or "").strip().lower()
        if status not in {"finished", "trained", "trained_with_warnings"}:
            continue
        symbol = str(row.get("symbol", "") or "").strip().upper()
        timeframe = str(row.get("timeframe", "") or "").strip().upper()
        family = canonical_stack_family(row.get("stack_family", "") or "")
        scenario = _scenario_from_row(row, scenario_keys)
        if not (symbol and timeframe and family and scenario):
            continue
        validation_score = _float_value(row.get("validation_score"))
        score = _float_value(row.get("score"))
        net_pnl = _float_value(row.get("net_pnl"))
        win_rate = _float_value(row.get("win_rate"))
        profit_factor = _float_value(row.get("profit_factor"))
        trades = _float_value(row.get("trades"))
        ranking_score = (
            max(validation_score, score)
            + min(max(net_pnl, 0.0), 5000.0) / 100.0
            + min(max(profit_factor, 0.0), 5.0) * 2.0
            + min(max(win_rate, 0.0), 1.0) * 10.0
            + min(max(trades, 0.0), 250.0) / 50.0
        )
        candidates.append(
            {
                "model_id": model_id,
                "symbol": symbol,
                "timeframe": timeframe,
                "stack_family": family,
                "stack_variant": str(row.get("stack_variant", "") or "").strip(),
                "scenario": scenario,
                "source_run_type": str(row.get("run_type", "") or ""),
                "source_run_id": str(row.get("run_id", "") or ""),
                "source_score": score,
                "validation_score": validation_score,
                "net_pnl": net_pnl,
                "win_rate": win_rate,
                "profit_factor": profit_factor,
                "trades": trades,
                "ranking_score": ranking_score,
            }
        )
    candidates.sort(key=lambda item: float(item.get("ranking_score", 0.0) or 0.0), reverse=True)
    selected: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for candidate in candidates:
        key = (
            str(candidate["symbol"]),
            str(candidate["timeframe"]),
            str(candidate["stack_family"]),
            str(candidate["scenario"]),
        )
        if key in seen:
            continue
        seen.add(key)
        candidate["smoke_rank"] = len(selected) + 1
        selected.append(candidate)
        if len(selected) >= limit:
            break
    return selected


def _safe_config_payload(config: Any) -> dict[str, Any]:
    payload = asdict(config)
    payload["mt5_password"] = ""
    return payload


def _configure_smoke_run(base_config: Any, candidate: dict[str, Any], args: argparse.Namespace) -> Any:
    config = copy.deepcopy(base_config)
    apply_stack_scenario(config, str(candidate["scenario"]))
    config.symbols = [str(candidate["symbol"])]
    config.timeframe = str(candidate["timeframe"]).upper()
    config.training_start_date = str(args.start_date)
    config.training_end_date = str(args.end_date)
    config.backtest_start_date = str(args.start_date)
    config.backtest_end_date = str(args.end_date)
    config.history_bars = int(args.bars)
    config.training_quality_preset = "fast"
    config.training_quality_mode = ""
    config.training_smoke_test_mode = True
    config.training_smoke_block_promotion = True
    config.training_smoke_sequence_epochs = int(args.epochs)
    config.training_smoke_sequence_length = int(args.sequence_length)
    config.training_smoke_sequence_hidden_size = int(args.hidden_size)
    config.training_smoke_sequence_train_max_samples = int(args.max_samples)
    config.training_smoke_sequence_min_samples = int(args.min_samples)
    config.training_smoke_foundation_max_windows = int(args.foundation_windows)
    config.training_smoke_wsl_mamba2_training_epochs = int(args.epochs)
    config.training_smoke_wsl_mamba2_max_windows = int(args.mamba2_windows)
    config.training_smoke_wsl_mamba2_max_rows = int(args.max_samples)
    config.clean_retrain_enabled = True
    config.clean_retrain_force_new_version = True
    config.clean_retrain_ignore_existing_artifacts = True
    config.clean_retrain_rebuild_feature_contract = True
    config.clean_retrain_block_activation_until_gates = True
    config.auto_resume_training_after_crash = False
    config.sequence_device = "cpu" if args.device == "cpu" else "auto"
    config.training_device = str(args.device)
    config.sequence_use_amp = False if args.device == "cpu" else bool(getattr(config, "sequence_use_amp", True))
    config.sequence_export_onnx = False
    config.next_gen_foundation_mode = "disabled"
    config.next_gen_use_foundation_features = False
    config.experimental_foundation_runtime = "disabled" if canonical_stack_family(config.stack_family) != "mamba2_ssd_lab" else config.experimental_foundation_runtime
    config.training_offline_after_data_download = True
    config.training_force_local_model_files = True
    return config


def _collect_summary_paths(summary: dict[str, Any]) -> list[str]:
    keys = {
        "source_manifest_path",
        "training_manifest_path",
        "report_path",
        "status_file",
        "model_version_status_file",
        "artifact_path",
    }
    paths: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if str(key) in keys and child:
                    paths.append(str(child))
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(summary)
    deduped: list[str] = []
    seen: set[str] = set()
    for item in paths:
        try:
            resolved = str(Path(item).resolve())
        except Exception:
            resolved = item
        if resolved not in seen:
            seen.add(resolved)
            deduped.append(resolved)
    return deduped


def _recent_workspace_paths(started_at: float) -> list[str]:
    roots = [
        ROOT / "datasets" / "manifests" / "stack_training_source",
        ROOT / "datasets" / "manifests" / "training_dataset",
        ROOT / "datasets" / "processed",
        ROOT / "research" / "reports",
        ROOT / "models" / "catalog",
        ROOT / "models" / "versions",
        ROOT / "outputs" / "mamba2_wsl" / "training",
        ROOT / ".runtime" / "training_recovery",
    ]
    paths: list[str] = []
    cutoff = started_at - 2.0
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            try:
                if path.is_file() and path.stat().st_mtime >= cutoff:
                    paths.append(str(path.resolve()))
            except OSError:
                continue
    return sorted(set(paths))


def _cleanup_paths(paths: list[str]) -> list[dict[str, Any]]:
    allowed_roots = [
        ROOT / "datasets" / "manifests",
        ROOT / "datasets" / "processed",
        ROOT / "research" / "reports",
        ROOT / "models" / "versions",
        ROOT / "outputs" / "mamba2_wsl" / "training",
        ROOT / ".runtime" / "training_recovery",
    ]
    rows: list[dict[str, Any]] = []
    for raw_path in sorted(set(paths), key=len, reverse=True):
        path = Path(raw_path)
        try:
            resolved = path.resolve()
        except OSError as exc:
            rows.append({"path": raw_path, "status": "error", "error": str(exc)})
            continue
        if not any(str(resolved).lower().startswith(str(root.resolve()).lower()) for root in allowed_roots):
            rows.append({"path": str(resolved), "status": "skipped_not_allowed"})
            continue
        try:
            if resolved.exists() and resolved.is_file():
                resolved.unlink()
                rows.append({"path": str(resolved), "status": "deleted"})
            else:
                rows.append({"path": str(resolved), "status": "missing"})
        except OSError as exc:
            rows.append({"path": str(resolved), "status": "error", "error": str(exc)})
    return rows


def run_smoke(args: argparse.Namespace) -> dict[str, Any]:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = SMOKE_ROOT / f"top10_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)
    selected = select_top_candidates(int(args.limit))
    report: dict[str, Any] = {
        "schema_version": "top_scenarios_training_smoke_v1",
        "run_id": run_id,
        "started_at": _utc_now(),
        "settings": {
            "limit": int(args.limit),
            "start_date": str(args.start_date),
            "end_date": str(args.end_date),
            "bars": int(args.bars),
            "epochs": int(args.epochs),
            "sequence_length": int(args.sequence_length),
            "hidden_size": int(args.hidden_size),
            "max_samples": int(args.max_samples),
            "min_samples": int(args.min_samples),
            "foundation_windows": int(args.foundation_windows),
            "device": str(args.device),
            "cleanup_created": bool(args.cleanup_created),
        },
        "selected_candidates": selected,
        "results": [],
    }
    selection_path = run_dir / "selected_candidates.json"
    selection_path.write_text(json.dumps(selected, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.select_only:
        report["status"] = "selected_only"
        report["finished_at"] = _utc_now()
        report_path = run_dir / "summary.json"
        report["report_path"] = str(report_path.resolve())
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        return report

    from main import TradingApplication  # noqa: WPS433

    base_config = load_config(ROOT / "config.json")
    all_created_paths: list[str] = []
    for candidate in selected:
        step_started = time.time()
        step_dir = run_dir / f"{int(candidate['smoke_rank']):02d}_{candidate['symbol']}_{candidate['scenario']}"
        step_dir.mkdir(parents=True, exist_ok=True)
        events_path = step_dir / "events.jsonl"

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
            (step_dir / "config_snapshot.json").write_text(
                json.dumps(_safe_config_payload(config), indent=2, ensure_ascii=False, default=str),
                encoding="utf-8",
            )
            app = TradingApplication(config)
            summary = app.train_model_stack(
                symbol=str(candidate["symbol"]),
                timeframe=str(candidate["timeframe"]),
                bars=int(args.bars),
                start_date=str(args.start_date),
                end_date=str(args.end_date),
                progress_callback=progress_callback,
                stop_event=Event(),
                resume=False,
            )
            result["status"] = "ok" if str(summary.get("status", "") or "").lower() in {"trained", "trained_with_warnings"} else "warning"
            result["summary"] = summary
            result["summary_paths"] = _collect_summary_paths(summary)
        except Exception as exc:
            result["status"] = "error"
            result["error"] = str(exc)
            result["traceback"] = traceback.format_exc()
        finally:
            result["finished_at"] = _utc_now()
            result["duration_seconds"] = round(time.time() - step_started, 3)
            result["created_paths_since_step_start"] = _recent_workspace_paths(step_started)
            all_created_paths.extend(result.get("summary_paths", []))
            all_created_paths.extend(result.get("created_paths_since_step_start", []))
            (step_dir / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            report["results"].append(result)
            (run_dir / "summary.partial.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    report["created_paths"] = sorted(set(all_created_paths))
    if args.cleanup_created:
        report["cleanup"] = _cleanup_paths(report["created_paths"])
    errors = sum(1 for item in report["results"] if item.get("status") == "error")
    warnings = sum(1 for item in report["results"] if item.get("status") == "warning")
    report["status"] = "failed" if errors else ("review" if warnings else "passed")
    report["error_count"] = errors
    report["warning_count"] = warnings
    report["finished_at"] = _utc_now()
    report_path = run_dir / "summary.json"
    report["report_path"] = str(report_path.resolve())
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a tiny no-promotion training smoke over the top leaderboard scenarios.")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--start-date", default="2026-05-04")
    parser.add_argument("--end-date", default="2026-05-06")
    parser.add_argument("--bars", type=int, default=500)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--sequence-length", type=int, default=32)
    parser.add_argument("--hidden-size", type=int, default=16)
    parser.add_argument("--max-samples", type=int, default=1200)
    parser.add_argument("--min-samples", type=int, default=24)
    parser.add_argument("--foundation-windows", type=int, default=16)
    parser.add_argument("--mamba2-windows", type=int, default=256)
    parser.add_argument("--device", choices=["auto", "cpu"], default="auto")
    parser.add_argument("--select-only", action="store_true")
    parser.add_argument("--cleanup-created", action="store_true")
    args = parser.parse_args()
    payload = run_smoke(args)
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return 0 if payload.get("status") in {"passed", "selected_only"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
