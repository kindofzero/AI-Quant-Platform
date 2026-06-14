from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import traceback
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import load_config  # noqa: E402
from layer_presets import apply_stack_scenario, get_stack_scenarios  # noqa: E402
from main import TradingApplication  # noqa: E402


SMOKE_ROOT = ROOT / ".runtime" / "training_smoke"
DEFAULT_MAMBA3_SCENARIOS = [
    "mamba3_frontier_research",
    "mamba3_gann_cowan_full_research",
    "mamba3_institutional_clean_retrain",
    "mamba3_quality_production",
    "mamba3_ssm_linux_lab",
    "mamba3_low_latency_control",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_config_payload(config: Any) -> dict[str, Any]:
    payload = asdict(config)
    payload["mt5_password"] = ""
    return payload


def _mamba3_scenarios(selected: list[str] | None = None) -> list[str]:
    available = {
        scenario.key
        for scenario in get_stack_scenarios()
        if scenario.stack_family == "mamba3_lab" or "mamba3" in scenario.key
    }
    wanted = selected or DEFAULT_MAMBA3_SCENARIOS
    missing = [item for item in wanted if item not in available]
    if missing:
        raise ValueError(f"Unknown Mamba3 scenario(s): {missing}")
    return [item for item in wanted if item in available]


def _configure_smoke_config(base_config: Any, scenario: str, args: argparse.Namespace) -> Any:
    config = copy.deepcopy(base_config)
    apply_stack_scenario(config, scenario)
    config.symbols = [str(args.symbol).strip().upper()]
    config.timeframe = str(args.timeframe).strip().upper()
    config.history_bars = int(args.bars)
    config.training_start_date = str(args.start_date)
    config.training_end_date = str(args.end_date)
    config.backtest_start_date = str(args.start_date)
    config.backtest_end_date = str(args.end_date)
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
    config.training_smoke_linux_mamba3_training_epochs = int(args.epochs)
    config.training_smoke_linux_mamba3_max_windows = int(args.mamba3_windows)
    config.training_smoke_linux_mamba3_max_rows = int(args.max_samples)
    config.clean_retrain_enabled = True
    config.clean_retrain_force_new_version = True
    config.clean_retrain_ignore_existing_artifacts = True
    config.clean_retrain_rebuild_feature_contract = True
    config.clean_retrain_block_activation_until_gates = True
    config.auto_resume_training_after_crash = False
    config.full_quality_respect_manifest_contract = False
    config.sequence_device = "cpu" if args.device == "cpu" else "auto"
    config.training_device = str(args.device)
    config.sequence_export_onnx = False
    config.sequence_use_amp = False if args.device == "cpu" else bool(getattr(config, "sequence_use_amp", True))
    config.experimental_foundation_runtime = "mamba3_ssm_linux"
    config.linux_mamba3_bridge_enabled = True
    config.linux_mamba3_bridge_auto_start = True
    config.linux_mamba3_train_sidecar = True
    config.linux_mamba3_training_epochs = int(args.epochs)
    config.linux_mamba3_training_batch_size = 1
    config.linux_mamba3_training_d_model = 64
    config.linux_mamba3_training_max_windows = int(args.mamba3_windows)
    config.linux_mamba3_sidecar_max_rows = int(args.max_samples)
    config.next_gen_foundation_mode = "disabled"
    config.next_gen_use_foundation_features = False
    config.training_offline_after_data_download = True
    config.training_force_local_model_files = True
    return config


def _collect_summary_paths(summary: dict[str, Any]) -> list[str]:
    path_keys = {"source_manifest_path", "training_manifest_path", "report_path", "status_file", "model_version_status_file", "artifact_path"}
    paths: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key in path_keys and child:
                    paths.append(str(child))
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(summary)
    deduped: list[str] = []
    seen: set[str] = set()
    for path in paths:
        try:
            resolved = str(Path(path).resolve())
        except Exception:
            resolved = path
        if resolved not in seen:
            seen.add(resolved)
            deduped.append(resolved)
    return deduped


def _recent_paths(started_at: float) -> list[str]:
    roots = [
        ROOT / "datasets" / "manifests" / "stack_training_source",
        ROOT / "datasets" / "manifests" / "training_dataset",
        ROOT / "datasets" / "processed",
        ROOT / "research" / "reports",
        ROOT / "models" / "versions",
        ROOT / "outputs" / "mamba3_linux" / "training",
        ROOT / ".runtime" / "mamba3_sidecar",
        ROOT / ".runtime" / "training_recovery",
    ]
    cutoff = started_at - 2.0
    paths: list[str] = []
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
        ROOT / "outputs" / "mamba3_linux" / "training",
        ROOT / ".runtime" / "mamba3_sidecar",
        ROOT / ".runtime" / "training_recovery",
    ]
    rows: list[dict[str, Any]] = []
    for raw_path in sorted(set(paths), key=len, reverse=True):
        resolved = Path(raw_path).resolve()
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


def _component_status(summary: dict[str, Any], component_name: str) -> str:
    for item in summary.get("components", []) if isinstance(summary.get("components"), list) else []:
        if isinstance(item, dict) and item.get("component") == component_name:
            return str(item.get("status", "") or "")
    return ""


def run(args: argparse.Namespace) -> dict[str, Any]:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = SMOKE_ROOT / f"mamba3_all_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)
    scenarios = _mamba3_scenarios(args.scenario)
    report: dict[str, Any] = {
        "schema_version": "mamba3_training_smoke_v1",
        "run_id": run_id,
        "started_at": _utc_now(),
        "settings": vars(args),
        "scenarios": scenarios,
        "results": [],
    }
    (run_dir / "selected_scenarios.json").write_text(json.dumps(scenarios, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.select_only:
        report["status"] = "selected_only"
        report["finished_at"] = _utc_now()
        report_path = run_dir / "summary.json"
        report["report_path"] = str(report_path.resolve())
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        return report

    base_config = load_config(ROOT / "config.json")
    created_paths: list[str] = []
    for index, scenario in enumerate(scenarios, start=1):
        step_started = time.time()
        step_dir = run_dir / f"{index:02d}_{scenario}"
        step_dir.mkdir(parents=True, exist_ok=True)
        events_path = step_dir / "events.jsonl"

        def progress_callback(payload: Any) -> None:
            with events_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"time": _utc_now(), "payload": payload}, ensure_ascii=False, default=str) + "\n")

        result: dict[str, Any] = {
            "scenario": scenario,
            "symbol": str(args.symbol).strip().upper(),
            "timeframe": str(args.timeframe).strip().upper(),
            "started_at": _utc_now(),
            "events_path": str(events_path.resolve()),
        }
        try:
            config = _configure_smoke_config(base_config, scenario, args)
            (step_dir / "config_snapshot.json").write_text(
                json.dumps(_safe_config_payload(config), indent=2, ensure_ascii=False, default=str),
                encoding="utf-8",
            )
            app = TradingApplication(config)
            summary = app.train_model_stack(
                symbol=str(args.symbol).strip().upper(),
                timeframe=str(args.timeframe).strip().upper(),
                bars=int(args.bars),
                start_date=str(args.start_date),
                end_date=str(args.end_date),
                progress_callback=progress_callback,
                stop_event=Event(),
                resume=False,
            )
            result["summary"] = summary
            mamba3_sidecar_status = _component_status(summary, "linux_mamba3_sidecar")
            result["mamba3_sidecar_status"] = mamba3_sidecar_status
            if str(mamba3_sidecar_status).lower() != "trained":
                result["status"] = "error"
                result["error"] = f"Linux Mamba-3 sidecar did not train successfully: {mamba3_sidecar_status or 'missing'}"
            else:
                result["status"] = "ok" if str(summary.get("status", "") or "").lower() in {"trained", "trained_with_warnings"} else "warning"
            result["summary_paths"] = _collect_summary_paths(summary)
        except Exception as exc:
            result["status"] = "error"
            result["error"] = str(exc)
            result["traceback"] = traceback.format_exc()
        finally:
            result["finished_at"] = _utc_now()
            result["duration_seconds"] = round(time.time() - step_started, 3)
            result["created_paths_since_step_start"] = _recent_paths(step_started)
            created_paths.extend(result.get("summary_paths", []))
            created_paths.extend(result.get("created_paths_since_step_start", []))
            (step_dir / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            report["results"].append(result)
            (run_dir / "summary.partial.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    report["created_paths"] = sorted(set(created_paths))
    if args.cleanup_created:
        report["cleanup"] = _cleanup_paths(report["created_paths"])
    error_count = sum(1 for item in report["results"] if item.get("status") == "error")
    warning_count = sum(1 for item in report["results"] if item.get("status") == "warning")
    report["status"] = "failed" if error_count else ("review" if warning_count else "passed")
    report["error_count"] = error_count
    report["warning_count"] = warning_count
    report["finished_at"] = _utc_now()
    report_path = run_dir / "summary.json"
    report["report_path"] = str(report_path.resolve())
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run minimal no-promotion training smoke for all Mamba3 scenarios.")
    parser.add_argument("--scenario", action="append", help="Specific Mamba3 scenario. Repeat to test a subset.")
    parser.add_argument("--symbol", default="XAUUSD")
    parser.add_argument("--timeframe", default="M15")
    parser.add_argument("--start-date", default="2026-05-04")
    parser.add_argument("--end-date", default="2026-05-06")
    parser.add_argument("--bars", type=int, default=500)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--sequence-length", type=int, default=32)
    parser.add_argument("--hidden-size", type=int, default=16)
    parser.add_argument("--max-samples", type=int, default=1200)
    parser.add_argument("--min-samples", type=int, default=24)
    parser.add_argument("--foundation-windows", type=int, default=16)
    parser.add_argument("--mamba3-windows", type=int, default=256)
    parser.add_argument("--device", choices=["auto", "cpu"], default="auto")
    parser.add_argument("--select-only", action="store_true")
    parser.add_argument("--cleanup-created", action="store_true")
    args = parser.parse_args()
    payload = run(args)
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return 0 if payload.get("status") in {"passed", "selected_only"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
