from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


def _float_value(value: Any, default: float = 0.0) -> float:
    try:
        if value in {None, ""}:
            return default
        number = float(str(value).strip().replace("%", ""))
        if not math.isfinite(number):
            return default
        return number
    except (TypeError, ValueError):
        return default


def _fraction(value: Any, default: float = 0.0) -> float:
    number = _float_value(value, default)
    return number / 100.0 if abs(number) > 1.0 else number


def _clip(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(float(value), high))


def _date_value(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = datetime.fromisoformat(text[:10])
        except ValueError:
            return None
    return parsed.replace(tzinfo=None)


def _has_train_test_overlap(row: dict[str, Any]) -> bool:
    train_end = _date_value(row.get("train_end_date"))
    test_start = _date_value(row.get("test_start_date"))
    if train_end is None or test_start is None:
        return False
    return train_end >= test_start


def _cap_status(status: str, cap: str) -> str:
    order = {
        "rejected": 0,
        "research": 1,
        "candidate": 2,
        "validated": 3,
        "paper_live": 4,
    }
    reverse = {value: key for key, value in order.items()}
    return reverse[min(order.get(status, 1), order.get(cap, 1))]


def _parity_engine_stats(compare_payload: dict[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(compare_payload, dict):
        return {}, {}
    python_stats = compare_payload.get("python_stats")
    mt5_stats = compare_payload.get("mt5_stats")
    return (
        python_stats if isinstance(python_stats, dict) else {},
        mt5_stats if isinstance(mt5_stats, dict) else {},
    )


def _strong_engine_parity(compare_payload: dict[str, Any] | None) -> tuple[bool, list[str]]:
    python_stats, mt5_stats = _parity_engine_stats(compare_payload)
    if not python_stats or not mt5_stats:
        return False, ["missing_python_mt5_pair"]

    reasons: list[str] = []
    for label, stats in (("python", python_stats), ("mt5", mt5_stats)):
        trades = _float_value(stats.get("trades"))
        net_pnl = _float_value(stats.get("net_pnl"))
        profit_factor = _float_value(stats.get("profit_factor"))
        drawdown = _fraction(stats.get("max_drawdown"))
        if trades < 50:
            reasons.append(f"{label}_too_few_trades={trades:.0f}")
        if net_pnl <= 0:
            reasons.append(f"{label}_non_positive_pnl")
        if profit_factor < 1.5:
            reasons.append(f"{label}_weak_profit_factor={profit_factor:.2f}")
        if drawdown > 0.20:
            reasons.append(f"{label}_drawdown_above_20pct={drawdown:.2%}")

    py_trades = _float_value(python_stats.get("trades"))
    mt5_trades = _float_value(mt5_stats.get("trades"))
    trade_base = max(py_trades, mt5_trades, 1.0)
    if abs(py_trades - mt5_trades) / trade_base > 0.35:
        reasons.append("python_mt5_trade_count_delta_above_35pct")

    py_pf = _float_value(python_stats.get("profit_factor"))
    mt5_pf = _float_value(mt5_stats.get("profit_factor"))
    if min(py_pf, mt5_pf) > 0 and max(py_pf, mt5_pf) / min(py_pf, mt5_pf) > 6.0:
        reasons.append("python_mt5_profit_factor_ratio_above_6x")

    return not reasons, reasons


@dataclass(slots=True)
class FoundationValidationResult:
    validation_status: str
    validation_score: float
    validation_reason: str
    validation_next_step: str
    parity_score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def calculate_parity_score(compare_payload: dict[str, Any]) -> float:
    """Return 0..100 Python-vs-MT5 explainability/parity score.

    Exact PnL identity is not required because MT5 has broker execution,
    spread, ticks and lot rounding. The score rewards matching signal input,
    similar confidence/probability, and both engines agreeing on directionally
    profitable, sufficiently active behavior.
    """

    python_stats = compare_payload.get("python_stats")
    mt5_stats = compare_payload.get("mt5_stats")
    if not isinstance(python_stats, dict) or not isinstance(mt5_stats, dict):
        return 0.0

    py_summary = compare_payload.get("python_signal_summary") if isinstance(compare_payload.get("python_signal_summary"), dict) else {}
    mt5_summary = compare_payload.get("mt5_signal_summary") if isinstance(compare_payload.get("mt5_signal_summary"), dict) else {}
    deltas = compare_payload.get("deltas") if isinstance(compare_payload.get("deltas"), dict) else {}

    py_rows = max(_float_value(py_summary.get("row_count")), 1.0)
    mt5_rows = max(_float_value(mt5_summary.get("row_count")), 1.0)
    row_delta = abs(_float_value(deltas.get("row_count")))
    row_score = 100.0 * (1.0 - min(row_delta / max(py_rows, mt5_rows), 1.0))

    probability_delta = abs(_float_value(deltas.get("mean_ml_probability")))
    confidence_delta = abs(_float_value(deltas.get("mean_model_confidence")))
    probability_score = 100.0 * (1.0 - min(probability_delta / 0.05, 1.0))
    confidence_score = 100.0 * (1.0 - min(confidence_delta / 0.05, 1.0))

    py_trades = _float_value(python_stats.get("trades"))
    mt5_trades = _float_value(mt5_stats.get("trades"))
    trade_base = max(py_trades, mt5_trades, 1.0)
    trade_score = 100.0 * (1.0 - min(abs(py_trades - mt5_trades) / trade_base, 1.0))

    py_pnl = _float_value(python_stats.get("net_pnl"))
    mt5_pnl = _float_value(mt5_stats.get("net_pnl"))
    direction_score = 100.0 if py_pnl > 0 and mt5_pnl > 0 else 40.0 if py_pnl * mt5_pnl >= 0 else 0.0

    py_pf = _float_value(python_stats.get("profit_factor"))
    mt5_pf = _float_value(mt5_stats.get("profit_factor"))
    pf_score = 100.0 if py_pf >= 1.5 and mt5_pf >= 1.5 else 65.0 if py_pf >= 1.2 and mt5_pf >= 1.2 else 25.0

    py_dd = _fraction(python_stats.get("max_drawdown"))
    mt5_dd = _fraction(mt5_stats.get("max_drawdown"))
    dd_score = 100.0 * (1.0 - min(abs(py_dd - mt5_dd) / 0.25, 1.0))

    score = (
        row_score * 0.18
        + probability_score * 0.14
        + confidence_score * 0.14
        + trade_score * 0.16
        + direction_score * 0.18
        + pf_score * 0.10
        + dd_score * 0.10
    )
    return round(_clip(score), 2)


def validate_backtest_row(row: dict[str, Any], *, parity_payload: dict[str, Any] | None = None) -> FoundationValidationResult:
    run_type = str(row.get("run_type", "") or "").lower()
    if run_type not in {"python_backtest", "mt5_backtest", "gann_standalone_backtest"}:
        return FoundationValidationResult(
            validation_status="research",
            validation_score=0.0,
            validation_reason="not_a_backtest_row",
            validation_next_step="Run Python and MT5 backtests before model promotion.",
        )

    score = _float_value(row.get("score"))
    trades = _float_value(row.get("trades"))
    net_pnl = _float_value(row.get("net_pnl"))
    profit_factor = _float_value(row.get("profit_factor"))
    drawdown = _fraction(row.get("max_drawdown"))
    quality = str(row.get("quality_status", "") or "").lower()
    reproducibility = str(row.get("reproducibility_status", "") or "").lower()
    parity_score = calculate_parity_score(parity_payload) if parity_payload else _float_value(row.get("parity_score"))
    train_test_overlap = _has_train_test_overlap(row)
    parity_pair_is_strong, parity_reasons = _strong_engine_parity(parity_payload)

    reasons: list[str] = []
    status = "candidate"
    next_step = "Pair this run with the opposite engine and inspect parity."
    validation_score = score

    if trades < 20:
        reasons.append(f"too_few_trades={trades:.0f}")
        validation_score = min(validation_score, 45.0)
        status = "research"
        next_step = "Extend the period or relax filters until evidence has at least 20 trades."
    if net_pnl <= 0:
        reasons.append("non_positive_pnl")
        validation_score = min(validation_score, 30.0)
        status = "rejected"
        next_step = "Do not promote this model until out-of-sample profitability is restored."
    if profit_factor < 1.2:
        reasons.append(f"weak_profit_factor={profit_factor:.2f}")
        validation_score = min(validation_score, 60.0)
        if status != "rejected":
            status = "research"
    elif profit_factor < 1.5:
        reasons.append(f"promotion_profit_factor_below_1.50={profit_factor:.2f}")
        validation_score = min(validation_score, 80.0)
    if drawdown > 0.25:
        reasons.append(f"drawdown_above_25pct={drawdown:.2%}")
        validation_score = min(validation_score, 65.0)
        if status != "rejected":
            status = "candidate"
        next_step = "Reduce risk and retest MT5 before any live use."
    elif drawdown > 0.20:
        reasons.append(f"promotion_drawdown_above_20pct={drawdown:.2%}")
        validation_score = min(validation_score, 82.0)
    if quality in {"reject", "failed"}:
        reasons.append(f"quality={quality}")
        validation_score = min(validation_score, 30.0)
        status = "rejected"
    elif quality in {"review", "warning"}:
        reasons.append(f"quality={quality}")
        validation_score = min(validation_score, 75.0)
    if reproducibility and reproducibility not in {"complete", "ok"}:
        reasons.append(f"reproducibility={reproducibility}")
        validation_score = min(validation_score, 85.0)
        status = _cap_status(status, "candidate")
        next_step = "Rerun or repair manifests/config snapshots before promotion."
    if train_test_overlap:
        reasons.append("train_test_overlap_or_replay_evidence")
        validation_score = min(validation_score, 82.0)
        status = _cap_status(status, "candidate")
        next_step = "Run a clean forward/out-of-sample month where train_end is before test_start."
    if parity_score <= 0:
        reasons.append("missing_python_mt5_parity")
        validation_score = min(validation_score, 78.0)
        status = _cap_status(status, "candidate")
        next_step = "Run same-period Python and MT5 parity before promotion."
    elif parity_score < 75:
        reasons.append(f"weak_python_mt5_parity={parity_score:.2f}")
        validation_score = min(validation_score, 72.0)
        status = _cap_status(status, "candidate")
        next_step = "Inspect signal, trade, PnL and drawdown deltas before trusting this run."
    elif parity_score < 85:
        reasons.append(f"promotion_parity_below_85={parity_score:.2f}")
        validation_score = min(validation_score, 88.0)
    if parity_payload and not parity_pair_is_strong:
        reasons.extend(parity_reasons)
        validation_score = min(validation_score, 84.0)
        status = _cap_status(status, "candidate")

    can_validate = (
        status not in {"rejected", "research"}
        and score >= 80
        and trades >= 50
        and profit_factor >= 1.5
        and drawdown <= 0.20
        and parity_score >= 75
        and parity_pair_is_strong
        and not train_test_overlap
        and (not reproducibility or reproducibility in {"complete", "ok"})
    )
    if can_validate:
        status = "validated"
        next_step = "Run or review same-period Python/MT5 parity and add forward/out-of-sample month."
    if (
        parity_score >= 85
        and status == "validated"
        and score >= 85
        and trades >= 100
        and profit_factor >= 2.0
        and drawdown <= 0.15
        and parity_pair_is_strong
    ):
        status = "paper_live"
        validation_score = min(100.0, max(validation_score, (score + parity_score) / 2.0))
        next_step = "Eligible for paper/live demo observation with frozen config and tiny risk."

    reason = "; ".join(reasons) if reasons else "basic_foundation_evidence_passed"
    return FoundationValidationResult(
        validation_status=status,
        validation_score=round(_clip(validation_score), 2),
        validation_reason=reason,
        validation_next_step=next_step,
        parity_score=round(_clip(parity_score), 2),
    )


def build_model_validation_passport(
    *,
    project_root: str | Path,
    model_id: str,
    symbol: str,
    timeframe: str,
    stack_family: str = "",
) -> dict[str, Any]:
    root = Path(project_root)
    table_path = root / "research" / "leaderboards" / "experiment_leaderboard.csv"
    if not table_path.exists():
        raise FileNotFoundError(str(table_path))

    frame = pd.read_csv(table_path)
    model_rows = frame.loc[
        (frame.get("model_id", pd.Series(dtype=str)).astype(str) == str(model_id))
        & (frame.get("symbol", pd.Series(dtype=str)).astype(str).str.upper() == str(symbol).upper())
        & (frame.get("timeframe", pd.Series(dtype=str)).astype(str).str.upper() == str(timeframe).upper())
    ].copy()
    if stack_family:
        model_rows = model_rows.loc[model_rows.get("stack_family", pd.Series(dtype=str)).astype(str) == str(stack_family)]

    backtests = model_rows.loc[model_rows.get("run_type", pd.Series(dtype=str)).astype(str).isin(["python_backtest", "mt5_backtest"])].copy()
    if backtests.empty:
        status = "research"
        validation_score = 0.0
        reason = "no_python_or_mt5_backtests_found"
        next_step = "Run frozen Python custom_event/m1_replay and MT5 Strategy Tester on the same period."
    else:
        for column in ("score", "validation_score", "parity_score", "net_pnl", "profit_factor", "max_drawdown", "trades"):
            if column in backtests.columns:
                backtests[column] = pd.to_numeric(backtests[column], errors="coerce").fillna(0.0)
        python_rows = backtests.loc[backtests["run_type"].astype(str) == "python_backtest"]
        mt5_rows = backtests.loc[backtests["run_type"].astype(str) == "mt5_backtest"]
        best_python = float(python_rows["score"].max()) if not python_rows.empty and "score" in python_rows else 0.0
        best_mt5 = float(mt5_rows["score"].max()) if not mt5_rows.empty and "score" in mt5_rows else 0.0
        average_score = float(backtests["score"].mean()) if "score" in backtests else 0.0
        worst_dd = float(backtests["max_drawdown"].max()) if "max_drawdown" in backtests else 0.0
        if worst_dd > 1.0:
            worst_dd /= 100.0
        best_parity = float(backtests["parity_score"].max()) if "parity_score" in backtests else 0.0
        periods = set(
            f"{row.get('test_start_date', '')}..{row.get('test_end_date', '')}"
            for _, row in backtests.iterrows()
            if str(row.get("test_start_date", "") or "") and str(row.get("test_end_date", "") or "")
        )
        period_engine_counts: dict[str, set[str]] = {}
        clean_paired_periods: set[str] = set()
        overlap_periods: set[str] = set()
        for _, row in backtests.iterrows():
            row_payload = row.to_dict()
            period_key = f"{row_payload.get('test_start_date', '')}..{row_payload.get('test_end_date', '')}"
            if ".." == period_key or not period_key.strip("."):
                continue
            period_engine_counts.setdefault(period_key, set()).add(str(row_payload.get("run_type", "")))
            if _has_train_test_overlap(row_payload):
                overlap_periods.add(period_key)
        for period_key, engines in period_engine_counts.items():
            if {"python_backtest", "mt5_backtest"}.issubset(engines) and period_key not in overlap_periods:
                clean_paired_periods.add(period_key)

        if best_python <= 0 or best_mt5 <= 0:
            status = "candidate"
            reason = "missing_opposite_engine_confirmation"
            next_step = "Run both Python and MT5 on the same frozen model/period."
        elif not clean_paired_periods:
            status = "candidate"
            reason = "only_train_test_overlap_or_replay_evidence"
            next_step = "Run a clean forward/out-of-sample period with both Python and MT5 confirmation."
        elif best_parity < 75:
            status = "candidate"
            reason = f"weak_python_mt5_parity={best_parity:.2f}"
            next_step = "Improve Python/MT5 parity before model promotion."
        elif min(best_python, best_mt5) >= 80 and average_score >= 80 and len(clean_paired_periods) >= 1:
            status = "validated"
            reason = "python_and_mt5_evidence_available"
            next_step = "Add one more out-of-sample month and inspect parity details before live."
        else:
            status = "candidate"
            reason = "evidence_positive_but_not_strong_enough"
            next_step = "Improve parity, reduce drawdown, or add more out-of-sample evidence."

        if (
            status == "validated"
            and average_score >= 88
            and best_python >= 85
            and best_mt5 >= 85
            and best_parity >= 85
            and worst_dd <= 0.20
            and len(clean_paired_periods) >= 3
        ):
            status = "paper_live"
            reason = "strong_multi_period_clean_python_mt5_evidence"
            next_step = "Freeze config and observe on demo/live tiny risk before any production risk."
        validation_score = round(_clip((average_score + min(best_python, best_mt5)) / 2.0), 2)

    payload = {
        "model_id": model_id,
        "symbol": symbol,
        "timeframe": timeframe,
        "stack_family": stack_family,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "validation_status": status,
        "validation_score": validation_score,
        "validation_reason": reason,
        "validation_next_step": next_step,
        "backtest_count": int(len(backtests)) if "backtests" in locals() else 0,
        "clean_paired_oos_periods": int(len(clean_paired_periods)) if "clean_paired_periods" in locals() else 0,
        "observed_periods": int(len(periods)) if "periods" in locals() else 0,
        "best_parity_score": round(best_parity, 2) if "best_parity" in locals() else 0.0,
    }

    output_dir = root / "research" / "validation"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"foundation_passport_{model_id}_{symbol}_{timeframe}.json"
    payload["passport_path"] = str(output_path.resolve())
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    index_path = root / "models" / "model_number_index.json"
    try:
        index_payload = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {}
        records = index_payload.get("records") if isinstance(index_payload.get("records"), dict) else {}
        for record in records.values():
            if not isinstance(record, dict):
                continue
            if str(record.get("display_id", "") or "") != str(model_id):
                continue
            status_path = Path(str(record.get("status_file", "") or ""))
            if not status_path.exists():
                continue
            status_payload = json.loads(status_path.read_text(encoding="utf-8"))
            if not isinstance(status_payload, dict):
                continue
            status_payload["foundation_validation"] = {
                "status": payload["validation_status"],
                "score": payload["validation_score"],
                "reason": payload["validation_reason"],
                "next_step": payload["validation_next_step"],
                "passport_path": payload["passport_path"],
                "updated_at": payload["generated_at"],
            }
            status_path.write_text(json.dumps(status_payload, indent=2, ensure_ascii=False), encoding="utf-8")
            payload["version_status_path"] = str(status_path.resolve())
            output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            break
    except Exception as exc:
        payload["version_status_update_error"] = str(exc)
        output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload
