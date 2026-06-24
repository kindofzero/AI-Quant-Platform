from __future__ import annotations

import numpy as np
import pandas as pd

RM_STRUCTURE_COLUMNS: tuple[str, ...] = (
    "vol_regime",
    "vol_regime_shift",
    "vol_expansion",
    "vol_compression",
    "atr_pct",
    "range_position_96",
    "range_compression_96",
    "trend_slope_48",
    "trend_strength_rm",
    "momentum_quality",
    "mean_reversion_pressure",
    "breakout_probability",
    "vwap_distance",
)


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.replace(0.0, np.nan)


def _numeric(frame: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column in frame.columns:
        return pd.to_numeric(frame[column], errors="coerce").astype(float)
    return pd.Series(default, index=frame.index, dtype=float)


def build_rm_structure_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Lightweight regime/market-structure features for production-fast training.

    This module intentionally uses only vectorized pandas operations. It replaces
    expensive deep/foundation layers with cheap, stable market-state features that
    CatBoost, GRU and TCN can consume quickly.
    """
    result = frame.copy()
    if result.empty:
        for column in RM_STRUCTURE_COLUMNS:
            result[column] = 0.0
        return result

    close = _numeric(result, "close")
    open_ = _numeric(result, "open")
    high = _numeric(result, "high")
    low = _numeric(result, "low")
    volume = _numeric(result, "volume", 1.0).replace(0.0, np.nan)
    atr = _numeric(result, "atr", 0.0)
    if not atr.replace(0.0, np.nan).notna().any():
        prev_close = close.shift(1)
        tr = pd.concat([(high - low).abs(), (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
        atr = tr.rolling(14, min_periods=5).mean()

    atr_safe = atr.replace(0.0, np.nan)
    returns = close.pct_change().replace([np.inf, -np.inf], np.nan)
    vol_fast = returns.rolling(16, min_periods=6).std()
    vol_slow = returns.rolling(96, min_periods=24).std()
    vol_ratio = _safe_ratio(vol_fast, vol_slow).replace([np.inf, -np.inf], np.nan).fillna(1.0)

    result["atr_pct"] = _safe_ratio(atr, close.abs()).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    result["vol_regime"] = np.select([vol_ratio > 1.25, vol_ratio < 0.75], [1.0, -1.0], default=0.0)
    result["vol_regime_shift"] = pd.Series(result["vol_regime"], index=result.index).diff().abs().fillna(0.0).clip(0.0, 2.0)
    result["vol_expansion"] = (vol_ratio - 1.0).clip(lower=0.0, upper=3.0).fillna(0.0)
    result["vol_compression"] = (1.0 - vol_ratio).clip(lower=0.0, upper=1.0).fillna(0.0)

    rolling_high = high.rolling(96, min_periods=24).max().shift(1)
    rolling_low = low.rolling(96, min_periods=24).min().shift(1)
    rolling_range = (rolling_high - rolling_low).replace(0.0, np.nan)
    result["range_position_96"] = _safe_ratio(close - rolling_low, rolling_range).clip(0.0, 1.0).fillna(0.5)
    result["range_compression_96"] = _safe_ratio(atr, rolling_range).replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(0.0, 3.0)

    ema_fast = close.ewm(span=12, adjust=False).mean()
    ema_slow = close.ewm(span=48, adjust=False).mean()
    trend_slope = ema_slow.diff(6)
    result["trend_slope_48"] = _safe_ratio(trend_slope, atr_safe).replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-8.0, 8.0)
    result["trend_strength_rm"] = _safe_ratio(ema_fast - ema_slow, atr_safe).replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-8.0, 8.0)

    directional_efficiency = _safe_ratio((close - close.shift(24)).abs(), close.diff().abs().rolling(24, min_periods=8).sum())
    signed_momentum = _safe_ratio(close - close.shift(12), atr_safe).replace([np.inf, -np.inf], np.nan)
    result["momentum_quality"] = (np.tanh(signed_momentum / 3.0) * directional_efficiency.fillna(0.0)).clip(-1.0, 1.0).fillna(0.0)

    zscore_64 = _safe_ratio(close - close.rolling(64, min_periods=16).mean(), close.rolling(64, min_periods=16).std())
    result["mean_reversion_pressure"] = (-zscore_64 / 3.0).replace([np.inf, -np.inf], np.nan).clip(-1.0, 1.0).fillna(0.0)

    body_atr = _safe_ratio((close - open_).abs(), atr_safe).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    near_high = (result["range_position_96"] > 0.85).astype(float)
    near_low = (result["range_position_96"] < 0.15).astype(float)
    result["breakout_probability"] = ((near_high + near_low) * 0.35 + result["vol_compression"].shift(1).fillna(0.0) * 0.35 + body_atr.clip(0.0, 2.0) * 0.15).clip(0.0, 1.0)

    typical_price = (high + low + close) / 3.0
    vwap = (typical_price * volume).rolling(48, min_periods=12).sum() / volume.rolling(48, min_periods=12).sum().replace(0.0, np.nan)
    result["vwap_distance"] = _safe_ratio(close - vwap, atr_safe).replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-8.0, 8.0)

    for column in RM_STRUCTURE_COLUMNS:
        result[column] = pd.to_numeric(result.get(column, 0.0), errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return result
