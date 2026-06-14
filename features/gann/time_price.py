from __future__ import annotations

import numpy as np
import pandas as pd

from features.gann._shared import bars_since_recent_high, bars_since_recent_low, ensure_atr, normalize_by_atr


TIME_PRICE_FEATURE_COLUMNS = [
    "gann_time_price_balance_score",
    "gann_trend_speed_ratio",
    "gann_trend_speed_signed",
    "gann_swing_age_bars",
    "gann_distance_from_major_swing",
    "gann_bias_score",
    "gann_price_progress",
    "gann_time_progress",
]


def _series_or_nan(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series(np.nan, index=frame.index, dtype=float)
    return pd.to_numeric(frame[column], errors="coerce")


def build_time_price_features(
    frame: pd.DataFrame,
    *,
    prefix: str = "gann_",
    swing_window: int = 48,
) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(index=frame.index)

    close = _series_or_nan(frame, "close")
    high = _series_or_nan(frame, "high")
    low = _series_or_nan(frame, "low")
    atr = ensure_atr(frame)

    rolling_high = high.rolling(swing_window, min_periods=max(5, swing_window // 3)).max()
    rolling_low = low.rolling(swing_window, min_periods=max(5, swing_window // 3)).min()
    rolling_range = (rolling_high - rolling_low).replace(0, np.nan)

    high_age = bars_since_recent_high(high, swing_window)
    low_age = bars_since_recent_low(low, swing_window)
    swing_age = pd.concat([high_age, low_age], axis=1).min(axis=1)

    distance_to_high = normalize_by_atr(rolling_high - close, atr)
    distance_to_low = normalize_by_atr(close - rolling_low, atr)
    distance_from_major_swing = pd.concat([distance_to_high.abs(), distance_to_low.abs()], axis=1).min(axis=1)

    price_progress = ((close - rolling_low) / rolling_range).clip(0.0, 1.0)
    time_progress = (swing_age / float(max(swing_window, 1))).clip(0.0, 1.0)
    balance_score = (1.0 - (price_progress - time_progress).abs()).clip(0.0, 1.0)

    close_shift = close.shift(swing_window)
    trend_speed_ratio = normalize_by_atr((close - close_shift).abs(), atr) / float(max(swing_window, 1))
    trend_speed_signed = np.sign(close - close_shift) * trend_speed_ratio.fillna(0.0)

    bias_raw = (
        distance_to_low.fillna(0.0) - distance_to_high.fillna(0.0)
    ) / (
        distance_to_high.abs().fillna(0.0) + distance_to_low.abs().fillna(0.0) + 1e-9
    )

    result = pd.DataFrame(index=frame.index)
    result[f"{prefix}time_price_balance_score"] = balance_score
    result[f"{prefix}trend_speed_ratio"] = trend_speed_ratio.replace([np.inf, -np.inf], np.nan)
    result[f"{prefix}trend_speed_signed"] = trend_speed_signed.replace([np.inf, -np.inf], np.nan)
    result[f"{prefix}swing_age_bars"] = swing_age
    result[f"{prefix}distance_from_major_swing"] = distance_from_major_swing.replace([np.inf, -np.inf], np.nan)
    result[f"{prefix}bias_score"] = bias_raw.clip(-1.0, 1.0)
    result[f"{prefix}price_progress"] = price_progress
    result[f"{prefix}time_progress"] = time_progress
    return result
