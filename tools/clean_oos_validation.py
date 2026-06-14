from __future__ import annotations

import argparse
import json
import sys
import uuid
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from foundation_validation import build_model_validation_passport
from model_artifact_health import validate_status_file
from runtime.job_client import LocalJobClient
from training.experiment_leaderboard import ExperimentLeaderboard


@dataclass(slots=True)
class CleanOOSModelSpec:
    model_id: str
    symbol: str
    timeframe: str
    stack_family: str
    train_end_date: str = ""
    current_validation_status: str = ""
    current_validation_score: float = 0.0
    active_model_id: str = ""
    active_model_match: bool = False
    active_status_path: str = ""


@dataclass(slots=True)
class CleanOOSWindow:
    start_date: str
    end_date: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_date(value: Any) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    if len(text) == 7 and text[4] == "-":
        text = f"{text}-01"
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return datetime.fromisoformat(text[:10]).date()
        except ValueError:
            return None


def _month_start(value: date) -> date:
    return date(value.year, value.month, 1)


def _add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + int(months)
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    return date(year, month, 1)


def _month_windows_after(
    *,
    train_end: date,
    months: int,
    current_date: date,
    start_month: date | None = None,
) -> list[CleanOOSWindow]:
    first_current_month = _month_start(current_date)
    latest_complete_start = _add_months(first_current_month, -1)
    clean_start = _add_months(_month_start(train_end), 1)
    if start_month is not None:
        clean_start = max(clean_start, _month_start(start_month))

    starts: list[date] = []
    cursor = clean_start
    while cursor <= latest_complete_start:
        starts.append(cursor)
        cursor = _add_months(cursor, 1)
    selected = starts[-max(1, int(months or 1)) :]
    return [
        CleanOOSWindow(start_date=item.isoformat(), end_date=_add_months(item, 1).isoformat())
        for item in selected
    ]


def _float_value(value: Any, default: float = 0.0) -> float:
    try:
        if value in {None, ""}:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _load_leaderboard(root: Path) -> pd.DataFrame:
    path = root / "research" / "leaderboards" / "experiment_leaderboard.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def _catalog_status_path(root: Path, spec: CleanOOSModelSpec) -> Path:
    family = str(spec.stack_family or "").strip()
    symbol_token = spec.symbol.replace("/", "_").replace(".", "_")
    return root / "models" / "catalog" / family / f"{symbol_token}_{spec.timeframe}_stack_status.json"


def _with_active_model_status(root: Path, spec: CleanOOSModelSpec) -> CleanOOSModelSpec:
    if not str(spec.stack_family or "").strip():
        return spec
    status_path = _catalog_status_path(root, spec)
    spec.active_status_path = str(status_path.resolve())
    if not status_path.exists():
        spec.active_model_id = ""
        spec.active_model_match = False
        return spec
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        spec.active_model_id = ""
        spec.active_model_match = False
        return spec
    spec.active_model_id = str(status.get("model_display_id", "") or "")
    spec.active_model_match = spec.active_model_id == spec.model_id
    return spec


def _spec_from_text(text: str, frame: pd.DataFrame) -> CleanOOSModelSpec:
    parts = [part.strip() for part in str(text or "").split(":")]
    if len(parts) < 3:
        raise ValueError("Model spec must be MODEL_ID:SYMBOL:TIMEFRAME[:STACK_FAMILY].")
    model_id, symbol, timeframe = parts[:3]
    family = parts[3] if len(parts) >= 4 else ""
    subset = frame.loc[
        (frame.get("model_id", pd.Series(dtype=str)).astype(str) == model_id)
        & (frame.get("symbol", pd.Series(dtype=str)).astype(str).str.upper() == symbol.upper())
        & (frame.get("timeframe", pd.Series(dtype=str)).astype(str).str.upper() == timeframe.upper())
    ].copy()
    if family:
        family_subset = subset.loc[subset.get("stack_family", pd.Series(dtype=str)).astype(str) == family]
        if not family_subset.empty:
            subset = family_subset
    elif not subset.empty and "stack_family" in subset.columns:
        family = str(subset["stack_family"].dropna().astype(str).iloc[0] or "")
    return _complete_spec(
        CleanOOSModelSpec(model_id=model_id, symbol=symbol, timeframe=timeframe.upper(), stack_family=family),
        subset,
    )


def _complete_spec(spec: CleanOOSModelSpec, subset: pd.DataFrame) -> CleanOOSModelSpec:
    if subset.empty:
        return spec
    train_dates = [
        parsed
        for parsed in (_parse_date(value) for value in subset.get("train_end_date", pd.Series(dtype=str)).tolist())
        if parsed is not None
    ]
    if train_dates:
        spec.train_end_date = max(train_dates).isoformat()
    if "validation_status" in subset.columns:
        ranked_status = (
            subset.sort_values(by="validation_score", ascending=False, kind="stable")
            if "validation_score" in subset.columns
            else subset
        )
        spec.current_validation_status = str(ranked_status["validation_status"].iloc[0] or "")
    if "validation_score" in subset.columns:
        spec.current_validation_score = float(pd.to_numeric(subset["validation_score"], errors="coerce").fillna(0.0).max())
    return spec


def _select_default_specs(frame: pd.DataFrame, limit: int) -> list[CleanOOSModelSpec]:
    if frame.empty:
        return []
    candidates = frame.loc[
        frame.get("run_type", pd.Series(dtype=str)).astype(str).isin(["python_backtest", "mt5_backtest"])
    ].copy()
    if candidates.empty:
        return []
    for column in ("validation_score", "score", "parity_score"):
        if column in candidates.columns:
            candidates[column] = pd.to_numeric(candidates[column], errors="coerce").fillna(0.0)
    status_rank = {
        "paper_live": 5.0,
        "validated": 4.0,
        "candidate": 3.0,
        "research": 2.0,
        "review": 1.0,
        "weak": 1.0,
        "rejected": 0.0,
    }
    candidates["promotion_rank"] = candidates.get("validation_status", pd.Series("", index=candidates.index)).astype(str).str.lower().map(status_rank).fillna(0.0)
    candidates["selection_score"] = (
        candidates["promotion_rank"] * 1000.0
        + candidates.get("validation_score", 0.0)
        + candidates.get("parity_score", 0.0) * 0.10
        + candidates.get("score", 0.0) * 0.01
    )
    keys = ["model_id", "symbol", "timeframe", "stack_family"]
    grouped = candidates.sort_values("selection_score", ascending=False).groupby(keys, dropna=False, sort=False)
    specs: list[CleanOOSModelSpec] = []
    for key, group in grouped:
        model_id, symbol, timeframe, family = (str(item or "") for item in key)
        if not model_id or model_id == "-":
            continue
        specs.append(
            _complete_spec(
                CleanOOSModelSpec(
                    model_id=model_id,
                    symbol=symbol,
                    timeframe=timeframe.upper(),
                    stack_family=family,
                ),
                group,
            )
        )
        if len(specs) >= max(1, int(limit or 1)):
            break
    return specs


def _build_job_payload(
    *,
    plan_id: str,
    spec: CleanOOSModelSpec,
    window: CleanOOSWindow,
    args: argparse.Namespace,
    ev_mode: str,
    school_risk_mode: str,
) -> dict[str, Any]:
    ev_mode = str(ev_mode or "config").strip().lower()
    school_risk_mode = str(school_risk_mode or "config").strip().lower()
    school_risk_ablation = bool(getattr(args, "school_risk_ablation", False))
    return {
        "clean_oos_plan_id": plan_id,
        "validation_purpose": "clean_paired_oos",
        "ablation": f"regime_ev_{ev_mode}__school_risk_{school_risk_mode}",
        "regime_ev_filter": ev_mode,
        "regime_ev_filter_enabled": True if ev_mode == "on" else False if ev_mode == "off" else None,
        "expected_model_id": spec.model_id,
        "symbol": spec.symbol,
        "timeframe": spec.timeframe,
        "stack_family": spec.stack_family,
        "train_end_date": spec.train_end_date,
        "start_date": window.start_date,
        "end_date": window.end_date,
        "bars": args.bars,
        "initial_deposit": args.initial_deposit,
        "lot_mode": args.lot_mode,
        "fixed_lot": args.fixed_lot,
        "entry_confidence_threshold": args.entry_confidence_threshold,
        "backtest_engine": args.backtest_engine,
        "backtest_execution_mode": args.backtest_execution_mode,
        "backtest_execution_timeframe": args.backtest_execution_timeframe,
        "config": args.config,
        "timeout_seconds": args.timeout_seconds,
        "enable_school_factors": bool(args.enable_school_factors or school_risk_ablation or school_risk_mode == "on"),
        "school_risk_multiplier": school_risk_mode,
        "school_ev_model_path": args.school_ev_model_path,
        "school_ev_residual_quantile": args.school_ev_residual_quantile,
        "school_ev_cost_stress_atr": args.school_ev_cost_stress_atr,
    }


def build_plan(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    ExperimentLeaderboard(root).rebuild()
    frame = _load_leaderboard(root)
    raw_specs = [item.strip() for item in str(args.models or "").split(",") if item.strip()]
    specs = [_spec_from_text(item, frame) for item in raw_specs] if raw_specs else _select_default_specs(frame, args.top_models)
    specs = [_with_active_model_status(root, spec) for spec in specs]
    if not specs:
        raise ValueError("No model specs found. Pass --models MODEL:SYMBOL:TIMEFRAME[:FAMILY].")

    plan_id = f"clean_oos_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:8]}"
    start_month = _parse_date(args.start_month) if args.start_month else None
    current_date = _parse_date(args.current_date) or date.today()
    jobs: list[dict[str, Any]] = []
    passports: list[dict[str, Any]] = []
    skipped_models: list[dict[str, Any]] = []
    client = LocalJobClient.from_root(root)
    ev_modes = ["on", "off"] if bool(args.ev_ablation) else [str(args.regime_ev_filter or "config")]
    school_risk_modes = ["on", "off"] if bool(args.school_risk_ablation) else [str(args.school_risk_multiplier or "config")]
    engine_kinds = {
        "both": ("backtest", "mt5_backtest"),
        "python": ("backtest",),
        "mt5": ("mt5_backtest",),
    }[str(args.engines or "both")]

    for spec in specs:
        if not bool(args.allow_inactive_models) and not spec.active_model_match:
            skipped_models.append(
                {
                    "model": asdict(spec),
                    "reason": "active_model_mismatch",
                    "expected_model_id": spec.model_id,
                    "active_model_id": spec.active_model_id,
                    "active_status_path": spec.active_status_path,
                }
            )
            continue
        artifact_health: dict[str, Any] = {}
        active_status_path = Path(spec.active_status_path) if spec.active_status_path else Path()
        if active_status_path.exists():
            try:
                artifact_health = validate_status_file(active_status_path)
            except Exception as exc:
                artifact_health = {
                    "status": "failed",
                    "readiness_class": "blocked",
                    "errors": [f"artifact_health_exception:{exc.__class__.__name__}:{exc}"],
                    "warnings": [],
                }
        if (
            not bool(args.allow_blocked_artifacts)
            and artifact_health
            and str(artifact_health.get("status", "") or "").lower() != "passed"
        ):
            skipped_models.append(
                {
                    "model": asdict(spec),
                    "reason": "artifact_health_blocked",
                    "artifact_health": artifact_health,
                    "active_status_path": spec.active_status_path,
                }
            )
            continue
        if not spec.train_end_date:
            spec.train_end_date = args.fallback_train_end
        train_end = _parse_date(spec.train_end_date)
        if train_end is None:
            raise ValueError(f"Cannot resolve train_end_date for {spec.model_id} {spec.symbol} {spec.timeframe}.")
        windows = _month_windows_after(
            train_end=train_end,
            months=args.months,
            current_date=current_date,
            start_month=start_month,
        )
        if args.refresh_passports:
            passports.append(
                build_model_validation_passport(
                    project_root=root,
                    model_id=spec.model_id,
                    symbol=spec.symbol,
                    timeframe=spec.timeframe,
                    stack_family=spec.stack_family,
                )
            )
        for window in windows:
            for ev_mode in ev_modes:
                for school_risk_mode in school_risk_modes:
                    for kind in engine_kinds:
                        payload = _build_job_payload(
                            plan_id=plan_id,
                            spec=spec,
                            window=window,
                            args=args,
                            ev_mode=ev_mode,
                            school_risk_mode=school_risk_mode,
                        )
                        job_record: dict[str, Any] = {
                            "kind": kind,
                            "ablation": payload["ablation"],
                            "model": asdict(spec),
                            "window": asdict(window),
                            "payload": payload,
                            "status": "planned",
                        }
                        if args.enqueue:
                            result = client.enqueue(kind, payload)
                            job_record["status"] = "queued"
                            job_record["job_id"] = result.get("job_id")
                            job_record["request_path"] = result.get("request_path")
                        jobs.append(job_record)

    payload = {
        "plan_id": plan_id,
        "created_at": _utc_now(),
        "root": str(root),
        "enqueue": bool(args.enqueue),
        "models": [asdict(spec) for spec in specs],
        "skipped_models": skipped_models,
        "jobs": jobs,
        "passports": passports,
        "promotion_rule": {
            "goal": "Promote only models that survive clean paired Python+MT5 OOS windows.",
            "minimum_clean_paired_oos_periods_for_paper_live": 3,
            "requires_train_end_before_test_start": True,
            "requires_python_mt5_parity": True,
        },
    }
    output_dir = root / "research" / "validation"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{plan_id}.json"
    payload["plan_path"] = str(output_path.resolve())
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan or queue clean paired OOS Python+MT5 validation jobs.")
    parser.add_argument("--root", default=str(ROOT), help="Project root.")
    parser.add_argument("--models", default="", help="Comma-separated MODEL:SYMBOL:TIMEFRAME[:STACK_FAMILY] specs.")
    parser.add_argument("--top-models", type=int, default=3, help="Default number of leaderboard models to select when --models is omitted.")
    parser.add_argument("--months", type=int, default=3, help="Clean complete OOS months per model.")
    parser.add_argument("--start-month", default="", help="Optional first OOS month YYYY-MM-DD or YYYY-MM.")
    parser.add_argument("--current-date", default="", help="Override current date for month selection.")
    parser.add_argument("--fallback-train-end", default="2026-01-01", help="Fallback train end when leaderboard lacks it.")
    parser.add_argument("--bars", type=int, default=6000)
    parser.add_argument("--initial-deposit", type=float, default=2000.0)
    parser.add_argument("--lot-mode", choices=["auto", "fixed"], default="auto")
    parser.add_argument("--fixed-lot", type=float, default=0.1)
    parser.add_argument("--entry-confidence-threshold", type=float, default=None, help="Explicit paired OOS entry confidence threshold.")
    parser.add_argument("--backtest-engine", choices=["custom_event", "vectorbt", "backtrader"], default="backtrader")
    parser.add_argument("--backtest-execution-mode", choices=["m1_replay", "primary_tf", "tick_replay"], default="m1_replay")
    parser.add_argument("--backtest-execution-timeframe", default="M1")
    parser.add_argument("--config", default="")
    parser.add_argument("--timeout-seconds", type=float, default=0.0)
    parser.add_argument("--engines", choices=["both", "python", "mt5"], default="both", help="Which validation engines to queue.")
    parser.add_argument("--regime-ev-filter", choices=["config", "on", "off"], default="config", help="EV filter mode for planned jobs.")
    parser.add_argument("--ev-ablation", action="store_true", help="Queue both regime EV ON and OFF variants for every clean OOS window.")
    parser.add_argument("--enable-school-factors", action="store_true", help="Enable Gann/Cowan school factor pack in queued Python/MT5 jobs.")
    parser.add_argument("--school-risk-multiplier", choices=["config", "on", "off"], default="config", help="Override school-factor risk multiplier overlay in queued jobs.")
    parser.add_argument("--school-risk-ablation", action="store_true", help="Queue both school-risk ON and OFF variants for every clean OOS window.")
    parser.add_argument("--school-ev-model-path", default="", help="Path to calibrated school-factor EV joblib model.")
    parser.add_argument("--school-ev-residual-quantile", type=float, default=None, help="Residual quantile for school EV lower-bound policy.")
    parser.add_argument("--school-ev-cost-stress-atr", type=float, default=None, help="Additional ATR cost stress for school EV lower-bound policy.")
    parser.add_argument("--enqueue", action="store_true", help="Queue local jobs. Omit to only write the plan.")
    parser.add_argument("--allow-inactive-models", action="store_true", help="Allow jobs for models that are not currently active in the catalog.")
    parser.add_argument("--allow-blocked-artifacts", action="store_true", help="Allow research jobs for models whose artifact health is blocked.")
    parser.add_argument("--refresh-passports", action="store_true", help="Rebuild current model passports before queuing.")
    args = parser.parse_args()

    plan = build_plan(args)
    print(json.dumps({
        "plan_id": plan["plan_id"],
        "plan_path": plan["plan_path"],
        "enqueue": plan["enqueue"],
        "models": plan["models"],
        "skipped_models": plan["skipped_models"],
        "job_count": len(plan["jobs"]),
        "queued_jobs": [job.get("job_id") for job in plan["jobs"] if job.get("job_id")],
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
