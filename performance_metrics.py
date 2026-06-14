from __future__ import annotations

from dataclasses import dataclass
from math import expm1, log1p, sqrt
from typing import Iterable

import numpy as np
import pandas as pd


SECONDS_PER_YEAR = 365.25 * 24 * 60 * 60
MIN_SHARPE_OBSERVATIONS = 3


@dataclass(slots=True)
class SharpeResult:
    sharpe_ratio: float | None
    status: str
    label: str
    annualization_factor: float
    total_return: float
    periods: int
    reason: str = ""


@dataclass(slots=True)
class RiskRatioResult:
    sortino_ratio: float | None
    sortino_status: str
    calmar_ratio: float | None
    calmar_status: str
    annualized_return: float | None
    max_drawdown: float
    periods: int
    annualization_factor: float
    reason: str = ""


@dataclass(slots=True)
class BacktestQualityResult:
    status: str
    severity: str
    min_trades: int
    reason: str
    recommendation: str


def annualization_factor_for_timeframe(
    timeframe: str = "M15",
    index: Iterable[object] | pd.Index | None = None,
) -> float:
    """Return periods-per-year for a market-data timeframe.

    If a datetime index is available, the median observed interval is preferred.
    That keeps M1 replay, M15 backtests and irregular exported equity curves honest.
    Without timestamps, the function falls back to a continuous CFD/FX-style year.
    """
    if index is not None:
        try:
            dt_index = pd.to_datetime(pd.Index(index), errors="coerce").dropna()
            if len(dt_index) >= 2:
                deltas = pd.Series(dt_index).sort_values().diff().dropna().dt.total_seconds()
                deltas = deltas[deltas > 0]
                if not deltas.empty:
                    median_seconds = float(deltas.median())
                    if median_seconds > 0:
                        return max(1.0, SECONDS_PER_YEAR / median_seconds)
        except Exception:
            pass

    normalized = str(timeframe or "M15").strip().upper()
    if normalized in {"TICK", "TICKS"}:
        normalized = "M1"
    units = {
        "M": 60,
        "H": 60 * 60,
        "D": 24 * 60 * 60,
        "W": 7 * 24 * 60 * 60,
    }
    if normalized in {"MN", "MN1", "MO", "MONTH", "MONTHLY"}:
        return 12.0
    unit = normalized[0] if normalized else "M"
    try:
        amount = int(normalized[1:] or "1")
    except ValueError:
        amount = 15
        unit = "M"
    seconds = float(max(1, amount) * units.get(unit, 15 * 60))
    return max(1.0, SECONDS_PER_YEAR / seconds)


def _ratio_status(value: float | None, *, good: float, medium: float) -> str:
    if value is None or not np.isfinite(value):
        return "danger"
    if value >= good:
        return "good"
    if value >= medium:
        return "medium"
    return "danger"


def evaluate_backtest_quality(
    stats: dict[str, object],
    *,
    min_trades: int = 20,
    max_drawdown_danger: float = 0.25,
    min_profit_factor: float = 1.05,
    drawdown_ratio: float | None = None,
) -> BacktestQualityResult:
    """Classify whether a backtest has enough evidence to trust."""

    def number(key: str, default: float = 0.0) -> float:
        try:
            value = stats.get(key, default)
            if value is None or value == "":
                return default
            result = float(value)
            return result if np.isfinite(result) else default
        except (TypeError, ValueError):
            return default

    trades = int(round(number("trades", 0.0)))
    net_pnl = number("net_pnl", 0.0)
    profit_factor = number("profit_factor", 0.0)
    expectancy = number("expectancy", number("expected_payoff", 0.0))
    if drawdown_ratio is None:
        drawdown_ratio = number("max_drawdown", 0.0)
        if drawdown_ratio > 1.0:
            drawdown_ratio = drawdown_ratio / 100.0

    min_trades = max(int(min_trades), 1)
    if trades <= 0:
        return BacktestQualityResult(
            status="zero_trades",
            severity="danger",
            min_trades=min_trades,
            reason="No trades were opened, so PnL/win-rate evidence is not usable.",
            recommendation="Run a blocker audit: AI Exit OFF, strict risk OFF, then lower confidence by one small step.",
        )
    if trades < min_trades:
        return BacktestQualityResult(
            status="weak_evidence",
            severity="warning",
            min_trades=min_trades,
            reason=f"Only {trades} trades; minimum for a useful claim is {min_trades}.",
            recommendation="Extend the period or run the same setup on another symbol before trusting the result.",
        )
    if drawdown_ratio >= max_drawdown_danger:
        return BacktestQualityResult(
            status="danger_drawdown",
            severity="danger",
            min_trades=min_trades,
            reason=f"Max drawdown {drawdown_ratio:.2%} is above the danger threshold {max_drawdown_danger:.2%}.",
            recommendation="Lower risk, enable stricter exits, or discard this setup for live trading.",
        )
    if net_pnl <= 0.0 and profit_factor < 1.0:
        return BacktestQualityResult(
            status="unprofitable",
            severity="danger",
            min_trades=min_trades,
            reason="Net PnL is not positive and profit factor is below 1.0.",
            recommendation="Do not promote; compare against baseline and inspect regime/feature mismatch.",
        )
    if expectancy < 0.0:
        return BacktestQualityResult(
            status="negative_expectancy",
            severity="danger",
            min_trades=min_trades,
            reason="Average expected payoff per trade is negative.",
            recommendation="Do not promote; tune filters only through A/B backtests, not by increasing risk.",
        )
    if 0.0 < profit_factor < min_profit_factor:
        return BacktestQualityResult(
            status="low_profit_factor",
            severity="warning",
            min_trades=min_trades,
            reason=f"Profit factor {profit_factor:.2f} is below the useful threshold {min_profit_factor:.2f}.",
            recommendation="Treat as research-only until PF improves without increasing drawdown.",
        )
    return BacktestQualityResult(
        status="healthy",
        severity="good",
        min_trades=min_trades,
        reason="Trade count, drawdown, profit factor and expectancy passed the basic evidence gate.",
        recommendation="Eligible for deeper validation: MT5 parity, forward replay and out-of-sample test.",
    )


def _coerce_returns(returns: Iterable[float] | pd.Series, returns_are_percent: bool | None) -> pd.Series:
    series = pd.Series(list(returns) if not isinstance(returns, pd.Series) else returns, dtype="float64")
    series = series.replace([np.inf, -np.inf], np.nan).dropna()
    if series.empty:
        return series
    if returns_are_percent is True or (returns_are_percent is None and float(series.abs().max()) > 1.5):
        series = series / 100.0
    return series


def calculate_annualized_sharpe(
    equity_curve: pd.DataFrame | pd.Series | Iterable[float] | None = None,
    returns: Iterable[float] | pd.Series | None = None,
    *,
    timeframe: str = "M15",
    annual_risk_free_rate: float = 0.0,
    returns_are_percent: bool | None = None,
    min_periods: int = MIN_SHARPE_OBSERVATIONS,
) -> SharpeResult:
    """Calculate annualized Sharpe Ratio from equity curve or periodic returns.

    Returns may be decimal values, for example 0.01, or percentages, for example 1.0.
    If ``returns_are_percent`` is None, large values are treated as percentages.
    """
    index: pd.Index | None = None
    total_return = 0.0

    if returns is not None:
        return_series = _coerce_returns(returns, returns_are_percent)
        if not return_series.empty:
            total_return = float((1.0 + return_series).prod() - 1.0)
    else:
        if equity_curve is None:
            return_series = pd.Series(dtype="float64")
        elif isinstance(equity_curve, pd.DataFrame):
            values = equity_curve["equity"] if "equity" in equity_curve.columns else equity_curve.iloc[:, 0]
            index = equity_curve.index
            equity = pd.Series(values, dtype="float64").replace([np.inf, -np.inf], np.nan).dropna()
            return_series = equity.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).dropna()
            if len(equity) >= 2 and float(equity.iloc[0]) != 0.0:
                total_return = float(equity.iloc[-1] / equity.iloc[0] - 1.0)
        elif isinstance(equity_curve, pd.Series):
            index = equity_curve.index
            equity = pd.Series(equity_curve, dtype="float64").replace([np.inf, -np.inf], np.nan).dropna()
            return_series = equity.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).dropna()
            if len(equity) >= 2 and float(equity.iloc[0]) != 0.0:
                total_return = float(equity.iloc[-1] / equity.iloc[0] - 1.0)
        else:
            equity = pd.Series(list(equity_curve), dtype="float64").replace([np.inf, -np.inf], np.nan).dropna()
            return_series = equity.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).dropna()
            if len(equity) >= 2 and float(equity.iloc[0]) != 0.0:
                total_return = float(equity.iloc[-1] / equity.iloc[0] - 1.0)

    factor = annualization_factor_for_timeframe(timeframe, index=index)
    periods = int(len(return_series))
    if periods < max(2, int(min_periods)):
        return SharpeResult(
            sharpe_ratio=None,
            status="danger",
            label="danger",
            annualization_factor=factor,
            total_return=total_return,
            periods=periods,
            reason="not_enough_data",
        )

    volatility = float(return_series.std(ddof=1))
    if not np.isfinite(volatility) or volatility <= 1e-12:
        return SharpeResult(
            sharpe_ratio=None,
            status="danger",
            label="danger",
            annualization_factor=factor,
            total_return=total_return,
            periods=periods,
            reason="zero_volatility",
        )

    per_period_rf = float(annual_risk_free_rate or 0.0) / factor
    excess_returns = return_series - per_period_rf
    sharpe = float(excess_returns.mean() / volatility * sqrt(factor))
    if sharpe >= 1.0:
        status = "good"
    elif sharpe >= 0.5:
        status = "medium"
    else:
        status = "danger"
    return SharpeResult(
        sharpe_ratio=sharpe,
        status=status,
        label=status,
        annualization_factor=factor,
        total_return=total_return,
        periods=periods,
    )


def calculate_risk_ratios(
    equity_curve: pd.DataFrame | pd.Series | Iterable[float] | None = None,
    returns: Iterable[float] | pd.Series | None = None,
    *,
    timeframe: str = "M15",
    annual_risk_free_rate: float = 0.0,
    returns_are_percent: bool | None = None,
    min_periods: int = MIN_SHARPE_OBSERVATIONS,
) -> RiskRatioResult:
    """Calculate Sortino and Calmar ratios from an equity curve or returns.

    Sortino uses only downside volatility. Calmar compares annualized return
    with max drawdown, so it is a useful sanity check when Sharpe is inflated.
    """
    index: pd.Index | None = None
    equity: pd.Series | None = None
    if returns is not None:
        return_series = _coerce_returns(returns, returns_are_percent)
    elif equity_curve is None:
        return_series = pd.Series(dtype="float64")
    else:
        if isinstance(equity_curve, pd.DataFrame):
            values = equity_curve["equity"] if "equity" in equity_curve.columns else equity_curve.iloc[:, 0]
            index = equity_curve.index
            equity = pd.Series(values, dtype="float64").replace([np.inf, -np.inf], np.nan).dropna()
        elif isinstance(equity_curve, pd.Series):
            index = equity_curve.index
            equity = pd.Series(equity_curve, dtype="float64").replace([np.inf, -np.inf], np.nan).dropna()
        else:
            equity = pd.Series(list(equity_curve), dtype="float64").replace([np.inf, -np.inf], np.nan).dropna()
        return_series = equity.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).dropna()

    factor = annualization_factor_for_timeframe(timeframe, index=index)
    periods = int(len(return_series))
    if periods < max(2, int(min_periods)):
        return RiskRatioResult(None, "danger", None, "danger", None, 0.0, periods, factor, "not_enough_data")

    per_period_rf = float(annual_risk_free_rate or 0.0) / factor
    excess_returns = return_series - per_period_rf
    downside = excess_returns[excess_returns < 0.0]
    downside_volatility = float(downside.std(ddof=1)) if len(downside) >= 2 else 0.0
    sortino: float | None
    if not np.isfinite(downside_volatility) or downside_volatility <= 1e-12:
        sortino = None
        reason = "zero_downside_volatility"
    else:
        sortino = float(excess_returns.mean() / downside_volatility * sqrt(factor))
        reason = ""

    if equity is not None and len(equity) >= 2:
        clean_equity = equity[equity > 0]
        if len(clean_equity) >= 2:
            total_return = float(clean_equity.iloc[-1] / clean_equity.iloc[0] - 1.0)
            peak = clean_equity.cummax().replace(0.0, np.nan)
            max_drawdown = float(((peak - clean_equity) / peak).replace([np.inf, -np.inf], np.nan).fillna(0.0).max())
        else:
            total_return = float((1.0 + return_series).prod() - 1.0)
            max_drawdown = 0.0
    else:
        equity_from_returns = (1.0 + return_series).cumprod()
        total_return = float(equity_from_returns.iloc[-1] - 1.0) if not equity_from_returns.empty else 0.0
        peak = equity_from_returns.cummax().replace(0.0, np.nan)
        max_drawdown = float(((peak - equity_from_returns) / peak).replace([np.inf, -np.inf], np.nan).fillna(0.0).max()) if not equity_from_returns.empty else 0.0

    annualized_return: float | None = None
    calmar: float | None = None
    if total_return > -1.0:
        annualized_exponent = log1p(total_return) * (factor / max(periods, 1))
        if annualized_exponent > 50:
            annualized_return = None
            reason = reason or "annualized_return_unstable_short_sample"
        else:
            annualized_return = float(expm1(annualized_exponent))
        if max_drawdown > 1e-12:
            calmar = float(annualized_return / max_drawdown) if annualized_return is not None else None
        else:
            reason = reason or "zero_drawdown"

    return RiskRatioResult(
        sortino_ratio=sortino,
        sortino_status=_ratio_status(sortino, good=1.0, medium=0.5),
        calmar_ratio=calmar,
        calmar_status=_ratio_status(calmar, good=2.0, medium=1.0),
        annualized_return=annualized_return,
        max_drawdown=max_drawdown,
        periods=periods,
        annualization_factor=factor,
        reason=reason,
    )
