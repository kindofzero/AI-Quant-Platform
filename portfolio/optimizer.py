from __future__ import annotations

import numpy as np
import pandas as pd


def _annualization_bars_per_year(index: pd.Index) -> float:
    if not isinstance(index, pd.DatetimeIndex) or len(index) < 3:
        return 252.0 * 24.0 * 4.0
    deltas = index.to_series().diff().dropna().dt.total_seconds()
    median_seconds = float(deltas.median()) if not deltas.empty else 900.0
    if median_seconds <= 0:
        median_seconds = 900.0
    return (365.0 * 24.0 * 60.0 * 60.0) / median_seconds


def apply_portfolio_optimization(frame: pd.DataFrame, config: object) -> pd.DataFrame:
    """Add a lightweight portfolio budget layer for single-symbol and multi-symbol backtests.

    The current GUI/backtester mostly evaluates one symbol at a time. This layer therefore
    uses volatility targeting as the safe default and exposes columns that can later be
    extended to true cross-symbol covariance allocation.
    """

    if frame.empty:
        return frame

    result = frame.copy()
    close = pd.to_numeric(result.get("close"), errors="coerce")
    returns = close.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    lookback = max(int(getattr(config, "portfolio_correlation_lookback", 96) or 96), 8)
    bars_per_year = max(_annualization_bars_per_year(result.index), 1.0)
    realized_vol = returns.rolling(lookback, min_periods=max(8, lookback // 4)).std().fillna(0.0) * np.sqrt(bars_per_year)
    raw_atr_ratio = result.get("atr_ratio_14")
    if isinstance(raw_atr_ratio, pd.Series):
        atr_ratio = pd.to_numeric(raw_atr_ratio, errors="coerce").reindex(result.index)
    else:
        atr_ratio = pd.Series(np.nan, index=result.index, dtype=float)
    if atr_ratio.isna().all() and {"atr", "close"}.issubset(result.columns):
        atr = pd.to_numeric(result.get("atr"), errors="coerce")
        atr_ratio = (atr / close.replace(0.0, np.nan)).replace([np.inf, -np.inf], np.nan)
    atr_ratio = atr_ratio.fillna(returns.abs().rolling(lookback, min_periods=4).mean()).fillna(0.0)

    target_vol = max(float(getattr(config, "portfolio_volatility_target", 0.12) or 0.12), 0.01)
    min_weight = max(float(getattr(config, "portfolio_min_symbol_weight", 0.02) or 0.02), 0.0)
    max_weight = max(float(getattr(config, "portfolio_max_symbol_weight", 0.35) or 0.35), min_weight)
    vol_safe = realized_vol.replace(0.0, np.nan).fillna(target_vol)
    target_weight = (target_vol / vol_safe).clip(lower=min_weight, upper=max_weight)

    volatility_pressure = (atr_ratio / atr_ratio.rolling(lookback, min_periods=8).median().replace(0.0, np.nan)).replace(
        [np.inf, -np.inf],
        np.nan,
    ).fillna(1.0)
    high_vol_cut = np.where(volatility_pressure > 1.35, 0.75, 1.0)
    calm_boost = np.where(volatility_pressure < 0.75, 1.08, 1.0)
    multiplier = (target_weight / max_weight * high_vol_cut * calm_boost).clip(0.15, 1.35)

    result["portfolio_realized_volatility"] = realized_vol.astype(float)
    result["portfolio_target_weight"] = target_weight.astype(float)
    result["portfolio_volatility_pressure"] = pd.Series(volatility_pressure, index=result.index).astype(float)
    result["portfolio_risk_multiplier"] = pd.Series(multiplier, index=result.index).astype(float)
    return result
