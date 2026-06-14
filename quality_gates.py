from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from feature_contract import validate_feature_contract
from model_artifact_health import validate_model_artifact_health
from monitoring.drift_detection import drift_report


PASSING_STATUSES = {"trained"}
REVIEW_STATUSES = {"trained_with_warnings"}
BLOCKED_STATUSES = {"", "failed", "error", "fallback", "trained_with_fallback", "quality_failed"}


def _clean(value: object) -> str:
    text = str(value if value is not None else "").strip()
    return "" if text.lower() in {"none", "null", "-"} else text


def _as_float(payload: dict[str, Any], *keys: str, default: float = 0.0) -> float:
    for key in keys:
        value = payload.get(key)
        if value in {None, ""}:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return default


def _as_win_rate(value: float) -> float:
    return value / 100.0 if value > 1.0 else value


def _verdict(errors: list[str], warnings: list[str]) -> dict[str, Any]:
    if errors:
        return {"status": "blocked", "deployable": False, "review_required": True}
    if warnings:
        return {"status": "review", "deployable": False, "review_required": True}
    return {"status": "passed", "deployable": True, "review_required": False}


def model_readiness_gate(
    status: dict[str, Any],
    *,
    status_file: str | Path | None = None,
    runtime_feature_contract: dict[str, Any] | None = None,
    strict_order: bool = True,
    require_clean_status: bool = True,
) -> dict[str, Any]:
    """Validate whether a stored model version is safe to promote to backtest/live.

    The gate is intentionally observational: it does not mutate config, activate a
    model, or fill missing artifacts. Callers can attach the returned JSON to
    reports and decide whether to block a workflow.
    """
    payload = dict(status or {})
    errors: list[str] = []
    warnings: list[str] = []
    checks: list[dict[str, Any]] = []

    summary_status = _clean(payload.get("summary_status", payload.get("status", ""))).lower()
    if require_clean_status:
        if summary_status in BLOCKED_STATUSES:
            errors.append(f"non_deployable_status:{summary_status or 'missing'}")
        elif summary_status in REVIEW_STATUSES:
            warnings.append(f"review_status:{summary_status}")
        elif summary_status not in PASSING_STATUSES:
            warnings.append(f"unknown_status:{summary_status or 'missing'}")

    artifact_health = validate_model_artifact_health(payload, status_file=status_file, strict_deep_metadata=True)
    checks.append({"name": "artifact_health", **artifact_health})
    if artifact_health.get("status") != "passed":
        errors.extend(str(error) for error in list(artifact_health.get("errors", []) or []))
    warnings.extend(str(warning) for warning in list(artifact_health.get("warnings", []) or []))

    stored_contract = dict(payload.get("feature_contract", {}) or {})
    if runtime_feature_contract is not None:
        contract_check = validate_feature_contract(stored_contract, runtime_feature_contract, strict_order=strict_order)
        checks.append({"name": "runtime_feature_contract", **contract_check})
        if contract_check.get("status") != "passed":
            errors.extend(str(error) for error in list(contract_check.get("errors", []) or []))
        warnings.extend(str(warning) for warning in list(contract_check.get("warnings", []) or []))
    elif not stored_contract:
        warnings.append("missing_stored_feature_contract")

    verdict = _verdict(errors, warnings)
    return {
        "schema_version": "model_readiness_gate_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "verdict": verdict["status"],
        "deployable": verdict["deployable"],
        "review_required": verdict["review_required"],
        "model_number": _clean(payload.get("model_number", payload.get("model_display_id", ""))),
        "symbol": _clean(payload.get("symbol", "")),
        "timeframe": _clean(payload.get("timeframe", "")),
        "stack_family": _clean(payload.get("stack_family", "")),
        "scenario": _clean(payload.get("selected_stack_scenario", "")),
        "summary_status": summary_status,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
    }


def parity_gate(
    python_payload: dict[str, Any],
    mt5_payload: dict[str, Any],
    *,
    max_row_delta: int = 5,
    max_probability_delta: float = 0.03,
    max_confidence_delta: float = 0.05,
    max_trade_delta: float = 3.0,
    max_win_rate_delta: float = 0.10,
    max_net_pnl_delta_pct: float = 0.25,
) -> dict[str, Any]:
    """Compare Python and MT5 backtest summaries for frozen-model parity."""
    python_summary = dict(python_payload.get("signal_summary", {}) or {})
    mt5_summary = dict(mt5_payload.get("signal_summary", {}) or {})
    python_stats = dict(python_payload.get("stats", {}) or {})
    mt5_stats = dict(mt5_payload.get("tester_stats", {}) or mt5_payload.get("stats", {}) or {})

    row_delta = int(python_summary.get("row_count", 0) or 0) - int(mt5_summary.get("row_count", 0) or 0)
    probability_delta = float(python_summary.get("mean_ml_probability", 0.0) or 0.0) - float(
        mt5_summary.get("mean_ml_probability", 0.0) or 0.0
    )
    confidence_delta = float(python_summary.get("mean_model_confidence", 0.0) or 0.0) - float(
        mt5_summary.get("mean_model_confidence", 0.0) or 0.0
    )
    trade_delta = _as_float(python_stats, "trades", "total_trades") - _as_float(mt5_stats, "trades", "total_trades")
    win_rate_delta = _as_win_rate(_as_float(python_stats, "win_rate")) - _as_win_rate(_as_float(mt5_stats, "win_rate"))
    python_pnl = _as_float(python_stats, "net_pnl", "profit", "total_profit")
    mt5_pnl = _as_float(mt5_stats, "net_pnl", "profit", "total_profit")
    pnl_scale = max(abs(python_pnl), abs(mt5_pnl), 1.0)
    net_pnl_delta_pct = abs(python_pnl - mt5_pnl) / pnl_scale

    errors: list[str] = []
    warnings: list[str] = []
    if abs(row_delta) > max_row_delta:
        errors.append(f"row_count_delta:{row_delta}")
    if abs(probability_delta) > max_probability_delta:
        errors.append(f"mean_ml_probability_delta:{probability_delta:.6f}")
    if abs(confidence_delta) > max_confidence_delta:
        warnings.append(f"mean_model_confidence_delta:{confidence_delta:.6f}")
    if abs(trade_delta) > max_trade_delta:
        warnings.append(f"trade_count_delta:{trade_delta:.2f}")
    if abs(win_rate_delta) > max_win_rate_delta:
        warnings.append(f"win_rate_delta:{win_rate_delta:.6f}")
    if net_pnl_delta_pct > max_net_pnl_delta_pct:
        warnings.append(f"net_pnl_delta_pct:{net_pnl_delta_pct:.6f}")

    verdict = _verdict(errors, warnings)
    return {
        "schema_version": "python_mt5_parity_gate_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "verdict": verdict["status"],
        "deployable": verdict["deployable"],
        "review_required": verdict["review_required"],
        "errors": errors,
        "warnings": warnings,
        "thresholds": {
            "max_row_delta": max_row_delta,
            "max_probability_delta": max_probability_delta,
            "max_confidence_delta": max_confidence_delta,
            "max_trade_delta": max_trade_delta,
            "max_win_rate_delta": max_win_rate_delta,
            "max_net_pnl_delta_pct": max_net_pnl_delta_pct,
        },
        "deltas": {
            "row_count": row_delta,
            "mean_ml_probability": probability_delta,
            "mean_model_confidence": confidence_delta,
            "trades": trade_delta,
            "win_rate": win_rate_delta,
            "net_pnl": python_pnl - mt5_pnl,
            "net_pnl_delta_pct": net_pnl_delta_pct,
        },
    }


def score_distribution_gate(
    frame: pd.DataFrame,
    *,
    expected_dynamic_columns: list[str] | None = None,
    advisory_tokens: tuple[str, ...] = ("score", "probability", "confidence", "ev", "multiplier"),
    min_rows: int = 20,
    min_std: float = 1e-9,
) -> dict[str, Any]:
    """Validate score-like columns so constant overlays do not masquerade as evidence."""
    expected = {str(column) for column in list(expected_dynamic_columns or []) if str(column).strip()}
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []
    lower_tokens = tuple(str(token).lower() for token in advisory_tokens)
    for column in frame.columns:
        name = str(column)
        lower = name.lower()
        if name not in expected and not any(token in lower for token in lower_tokens):
            continue
        values = pd.to_numeric(frame[column], errors="coerce").dropna().astype(float)
        if values.empty:
            if name in expected:
                errors.append(f"expected_dynamic_score_all_null:{name}")
            continue
        row = {
            "column": name,
            "count": int(len(values)),
            "mean": float(values.mean()),
            "std": float(values.std(ddof=0)),
            "min": float(values.min()),
            "p25": float(values.quantile(0.25)),
            "p50": float(values.quantile(0.50)),
            "p75": float(values.quantile(0.75)),
            "max": float(values.max()),
            "unique_rounded_6": int(values.round(6).nunique()),
            "expected_dynamic": name in expected,
        }
        rows.append(row)
        if len(values) < max(1, int(min_rows)):
            continue
        is_constant = row["std"] <= float(min_std) or row["unique_rounded_6"] <= 1
        if is_constant and name in expected:
            errors.append(f"expected_dynamic_score_constant:{name}")
        elif is_constant:
            warnings.append(f"advisory_score_constant:{name}")
    for column in sorted(expected):
        if column not in frame.columns:
            errors.append(f"expected_dynamic_score_missing:{column}")
    verdict = _verdict(errors, warnings)
    return {
        "schema_version": "score_distribution_gate_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "verdict": verdict["status"],
        "deployable": verdict["deployable"],
        "review_required": verdict["review_required"],
        "errors": errors,
        "warnings": warnings,
        "thresholds": {
            "min_rows": int(min_rows),
            "min_std": float(min_std),
        },
        "rows": rows,
    }


def write_quality_gate_report(path: str | Path, report: dict[str, Any]) -> str:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(target.resolve())


def _primary_snapshot_parquet(manifest_path: str | Path) -> str:
    payload = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    records = list(payload.get("snapshot_records", []) or [])
    primary = next((record for record in records if str(record.get("role", "")).lower() == "primary"), None)
    if primary and primary.get("parquet_path"):
        return str(primary["parquet_path"])
    if records and records[0].get("parquet_path"):
        return str(records[0]["parquet_path"])
    artifacts = dict(payload.get("artifacts", {}) or {})
    for key in ("processed_parquet", "parquet_path", "primary_parquet_path"):
        if artifacts.get(key):
            return str(artifacts[key])
    raise ValueError(f"manifest_has_no_primary_parquet:{manifest_path}")


def source_snapshot_drift_gate(
    *,
    training_source_manifest_path: str | Path,
    backtest_manifest_path: str | Path,
    feature_columns: list[str] | None = None,
    max_rows: int = 5000,
) -> dict[str, Any]:
    """Compare train-source and backtest source snapshots when parquet data is available."""
    errors: list[str] = []
    warnings: list[str] = []
    try:
        train_parquet = _primary_snapshot_parquet(training_source_manifest_path)
        backtest_parquet = _primary_snapshot_parquet(backtest_manifest_path)
        train_frame = pd.read_parquet(train_parquet)
        backtest_frame = pd.read_parquet(backtest_parquet)
    except Exception as exc:
        return {
            "schema_version": "source_snapshot_drift_gate_v1",
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "verdict": "skipped",
            "deployable": False,
            "review_required": True,
            "errors": [],
            "warnings": [f"source_snapshot_drift_skipped:{exc.__class__.__name__}:{exc}"],
        }

    if max_rows > 0:
        train_frame = train_frame.tail(max_rows)
        backtest_frame = backtest_frame.tail(max_rows)

    requested_columns = [str(column) for column in list(feature_columns or []) if str(column).strip()]
    if requested_columns:
        columns = [column for column in requested_columns if column in train_frame.columns and column in backtest_frame.columns]
        missing = [column for column in requested_columns if column not in train_frame.columns or column not in backtest_frame.columns]
        if missing:
            warnings.append(f"drift_feature_columns_missing_in_snapshots:{len(missing)}")
    else:
        numeric_columns = set(train_frame.select_dtypes(include="number").columns) & set(
            backtest_frame.select_dtypes(include="number").columns
        )
        columns = sorted(column for column in numeric_columns if str(column).lower() not in {"time", "timestamp"})

    if not columns:
        return {
            "schema_version": "source_snapshot_drift_gate_v1",
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "verdict": "skipped",
            "deployable": False,
            "review_required": True,
            "errors": [],
            "warnings": warnings + ["source_snapshot_drift_no_common_numeric_columns"],
        }

    report = drift_report(train_frame, backtest_frame, feature_columns=columns[:300])
    if report.get("status") == "failed":
        errors.append(f"source_snapshot_drift_failed:{report.get('failed_count', 0)}")
    elif report.get("status") == "warning":
        warnings.append(f"source_snapshot_drift_warning:{report.get('warning_count', 0)}")
    verdict = _verdict(errors, warnings)
    return {
        "schema_version": "source_snapshot_drift_gate_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "verdict": verdict["status"],
        "deployable": verdict["deployable"],
        "review_required": verdict["review_required"],
        "errors": errors,
        "warnings": warnings,
        "training_source_manifest_path": str(Path(training_source_manifest_path).resolve()),
        "backtest_manifest_path": str(Path(backtest_manifest_path).resolve()),
        "compared_columns": len(columns[:300]),
        "drift_report": report,
    }
