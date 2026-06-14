from __future__ import annotations

import numpy as np
import pandas as pd

from features.gann._shared import bars_since_recent_high, bars_since_recent_low, ensure_atr, normalize_by_atr


GEOMETRY_FEATURE_COLUMNS = [
    "gann_angle_support_distance",
    "gann_angle_resistance_distance",
    "gann_square_range_target_distance",
    "gann_turning_zone_score",
    "gann_confluence_score",
    "gann_geometry_phase",
]


def _series_or_nan(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series(np.nan, index=frame.index, dtype=float)
    return pd.to_numeric(frame[column], errors="coerce")


def build_geometry_features(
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
    phase = (swing_age / float(max(swing_window, 1))).clip(0.0, 1.0)

    atr_filled = atr.ffill().bfill()
    support_line = rolling_low + (low_age.fillna(0.0) * atr_filled)
    resistance_line = rolling_high - (high_age.fillna(0.0) * atr_filled)

    angle_support_distance = normalize_by_atr(close - support_line, atr)
    angle_resistance_distance = normalize_by_atr(resistance_line - close, atr)

    square_level = rolling_low + (rolling_range * (phase ** 2))
    square_range_target_distance = normalize_by_atr(square_level - close, atr)

    turn_points = np.array([0.25, 0.5, 0.75, 1.0], dtype=float)
    phase_array = phase.to_numpy(dtype=float)
    phase_matrix = np.abs(phase_array.reshape(-1, 1) - turn_points.reshape(1, -1))
    min_phase_distance = np.where(
        np.isnan(phase_array),
        np.nan,
        np.min(phase_matrix, axis=1),
    )
    time_turn_proximity = 1.0 - min_phase_distance / 0.25
    time_turn_proximity = np.clip(time_turn_proximity, 0.0, 1.0)

    support_proximity = 1.0 / (1.0 + angle_support_distance.abs().fillna(np.inf))
    resistance_proximity = 1.0 / (1.0 + angle_resistance_distance.abs().fillna(np.inf))
    price_turn_proximity = pd.concat([support_proximity, resistance_proximity], axis=1).max(axis=1).clip(0.0, 1.0)

    turning_zone_score = ((pd.Series(time_turn_proximity, index=frame.index) + price_turn_proximity) / 2.0).clip(0.0, 1.0)
    confluence_score = ((support_proximity + resistance_proximity + turning_zone_score) / 3.0).clip(0.0, 1.0)

    result = pd.DataFrame(index=frame.index)
    result[f"{prefix}angle_support_distance"] = angle_support_distance.replace([np.inf, -np.inf], np.nan)
    result[f"{prefix}angle_resistance_distance"] = angle_resistance_distance.replace([np.inf, -np.inf], np.nan)
    result[f"{prefix}square_range_target_distance"] = square_range_target_distance.replace([np.inf, -np.inf], np.nan)
    result[f"{prefix}turning_zone_score"] = turning_zone_score
    result[f"{prefix}confluence_score"] = confluence_score
    result[f"{prefix}geometry_phase"] = phase
    return result
