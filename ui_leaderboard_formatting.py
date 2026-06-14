from __future__ import annotations

import math
from typing import Any

import pandas as pd

from performance_score import calculate_backtest_score
from stack_aliases import canonical_stack_family


def leaderboard_is_missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    if isinstance(value, str) and value.strip().lower() in {"", "-", "nan", "none", "null"}:
        return True
    return False


def leaderboard_text(*values: object, default: str = "") -> str:
    for value in values:
        if leaderboard_is_missing(value):
            continue
        return str(value).strip()
    return default


def leaderboard_float(*values: object, default: float = 0.0) -> float:
    for value in values:
        if leaderboard_is_missing(value):
            continue
        try:
            parsed = float(str(value).strip().replace("%", ""))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(parsed):
            continue
        return parsed
    return default


def leaderboard_drawdown_fraction(value: object) -> float:
    drawdown = leaderboard_float(value)
    if drawdown > 1.5:
        return drawdown / 100.0
    return max(0.0, drawdown)


def leaderboard_drawdown_amount(row: dict[str, object], *, stats: dict[str, object] | None = None) -> float:
    stats = stats or {}
    amount = leaderboard_float(
        row.get("max_drawdown_amount"),
        stats.get("max_drawdown_amount"),
        stats.get("max_balance_drawdown"),
        stats.get("max_drawdown_value"),
    )
    if amount > 0.0:
        return amount
    deposit = leaderboard_float(row.get("initial_deposit"), stats.get("initial_deposit"))
    drawdown_source = row.get("max_drawdown")
    if leaderboard_is_missing(drawdown_source):
        drawdown_source = stats.get("max_drawdown")
    drawdown = leaderboard_drawdown_fraction(drawdown_source)
    return deposit * drawdown if deposit > 0.0 and drawdown > 0.0 else 0.0


def leaderboard_zero_filter_reason(row: dict[str, object]) -> str:
    trades = leaderboard_float(row.get("trades"))
    run_type = leaderboard_text(row.get("run_type"), default="").lower()
    if "backtest" in run_type:
        if not leaderboard_is_missing(row.get("win_rate")) and leaderboard_float(row.get("win_rate")) <= 0.0:
            return "0% win rate"
        if trades <= 0.0:
            return "0 trades"
    return ""


def build_leaderboard_tree_record(
    row_payload: dict[str, object],
    *,
    model_display_id: str,
    variant_display_name: str,
    blend_text: str,
) -> dict[str, object]:
    deposit = leaderboard_float(row_payload.get("initial_deposit"))
    risk_fraction = leaderboard_float(row_payload.get("risk_per_trade"))
    drawdown_fraction = leaderboard_drawdown_fraction(row_payload.get("max_drawdown"))
    drawdown_amount = leaderboard_drawdown_amount(row_payload)
    score = leaderboard_float(row_payload.get("score"), default=-1.0)
    if score < 0.0:
        score = calculate_backtest_score(row_payload, initial_deposit=deposit)

    values = (
        str(row_payload.get("created_at", "-") or "-"),
        str(row_payload.get("run_type", "-") or "-"),
        model_display_id,
        str(row_payload.get("symbol", "-") or "-"),
        str(row_payload.get("timeframe", "-") or "-"),
        canonical_stack_family(row_payload.get("stack_family", "-") or "-"),
        variant_display_name,
        str(row_payload.get("status", "-") or "-"),
        f"{deposit:.2f}",
        f"{risk_fraction * 100:.2f}%",
        blend_text,
        f"{score:.2f}",
        str(row_payload.get("evidence_grade", "-") or "-"),
        str(row_payload.get("validation_status", "-") or "-"),
        f"{leaderboard_float(row_payload.get('validation_score')):.2f}",
        f"{leaderboard_float(row_payload.get('net_pnl')):.2f}",
        f"{leaderboard_float(row_payload.get('win_rate')):.2%}",
        f"{leaderboard_float(row_payload.get('trades')):.0f}",
        f"{leaderboard_float(row_payload.get('profit_trades')):.0f}",
        f"{leaderboard_float(row_payload.get('loss_trades')):.0f}",
        f"{leaderboard_float(row_payload.get('profit_factor')):.2f}",
        f"{drawdown_amount:.2f}",
        f"{drawdown_fraction:.2%}",
        f"{leaderboard_float(row_payload.get('ending_equity')):.2f}",
    )
    return {
        "key": f"{row_payload.get('created_at', '')}|{row_payload.get('symbol', '')}|{row_payload.get('run_type', '')}",
        "values": values,
        "payload": row_payload,
    }


def format_compact_number(value: float) -> str:
    sign = "-" if value < 0 else ""
    absolute = abs(float(value or 0.0))
    if absolute >= 1_000_000:
        return f"{sign}{absolute / 1_000_000:.2f}M"
    if absolute >= 10_000:
        return f"{sign}{absolute / 1_000:.1f}k"
    return f"{value:.2f}"


def format_leaderboard_best(title: str, rows: object) -> str:
    if not isinstance(rows, list) or not rows:
        return f"{title}: -"
    row = rows[0] or {}
    if not isinstance(row, dict):
        return f"{title}: -"
    net_pnl = leaderboard_float(row.get("net_pnl"))
    win_rate = leaderboard_float(row.get("win_rate"))
    if win_rate > 1.0:
        win_rate /= 100.0
    symbol = str(row.get("symbol", "-") or "-")
    timeframe = str(row.get("timeframe", "-") or "-")
    family = canonical_stack_family(row.get("stack_family", "-") or "-")
    return f"{symbol} {timeframe} | {family} | PnL {format_compact_number(net_pnl)} | Win {win_rate:.1%}"
