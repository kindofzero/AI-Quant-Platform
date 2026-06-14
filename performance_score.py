from __future__ import annotations

import math
from typing import Any


def _float_value(value: Any, default: float = 0.0) -> float:
    try:
        if value in {None, ""}:
            return default
        number = float(str(value).strip().replace("%", ""))
        if math.isnan(number):
            return default
        if math.isinf(number):
            return 10.0 if number > 0 else default
        return number
    except (TypeError, ValueError):
        return default


def _clip01(value: float) -> float:
    return max(0.0, min(float(value), 1.0))


def calculate_backtest_score(stats: dict[str, Any], *, initial_deposit: float | None = None) -> float:
    """Return a conservative 0..100 effectiveness score for one backtest.

    The score rewards profitable, repeatable tests with enough trades and low
    drawdown. It intentionally penalizes tiny trade counts and non-positive PnL
    so one lucky trade cannot outrank a broader, healthier run.
    """

    deposit = _float_value(initial_deposit, 0.0)
    if deposit <= 0:
        deposit = _float_value(stats.get("initial_deposit"), 0.0)
    if deposit <= 0:
        ending_equity = _float_value(stats.get("ending_equity"), 0.0)
        net_pnl = _float_value(stats.get("net_pnl"), 0.0)
        deposit = ending_equity - net_pnl if ending_equity > net_pnl else 0.0

    trades = _float_value(stats.get("trades"), 0.0)
    net_pnl = _float_value(stats.get("net_pnl"), 0.0)
    win_rate = _float_value(stats.get("win_rate"), 0.0)
    profit_factor = _float_value(stats.get("profit_factor"), 0.0)
    max_drawdown = _float_value(stats.get("max_drawdown"), 0.0)
    expectancy_pct = _float_value(stats.get("expectancy_pct"), 0.0)
    if win_rate > 1.0:
        win_rate /= 100.0
    if max_drawdown > 1.0:
        max_drawdown /= 100.0
    if expectancy_pct > 1.0:
        expectancy_pct /= 100.0
    if expectancy_pct <= 0.0 and deposit > 0.0 and trades > 0.0:
        expectancy_pct = (net_pnl / trades) / deposit

    return_pct = (net_pnl / deposit) if deposit > 0.0 else 0.0
    profit_score = _clip01(return_pct / 1.0)
    profit_factor_score = _clip01((profit_factor - 1.0) / 2.0)
    win_rate_score = _clip01((win_rate - 0.45) / 0.30)
    drawdown_score = _clip01(1.0 - (max_drawdown / 0.25))
    trade_score = _clip01(trades / 100.0)
    expectancy_score = _clip01(expectancy_pct / 0.005)

    score = (
        profit_score * 25.0
        + profit_factor_score * 20.0
        + win_rate_score * 15.0
        + drawdown_score * 15.0
        + trade_score * 10.0
        + expectancy_score * 10.0
        + 5.0
    )

    if trades < 20.0:
        score *= _clip01(trades / 20.0)
    if net_pnl <= 0.0:
        score = min(score, 30.0)
    quality_status = str(stats.get("quality_status", "") or "").strip().lower()
    if quality_status == "reject":
        score = min(score, 30.0)
    elif quality_status in {"review", "warning"}:
        score = min(score, 75.0)

    return round(max(0.0, min(score, 100.0)), 2)
