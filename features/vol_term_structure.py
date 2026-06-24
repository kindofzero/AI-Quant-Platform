from __future__ import annotations

import numpy as np
import pandas as pd

VOL_TERM_COLUMNS = [
    "rv_ratio_5_20",
    "rv_ratio_5_50",
    "rv_ratio_20_50",
    "rv_ratio_10_60",
    "vol_surface_slope",
    "vol_surface_convexity",
    "vol_regime_short",
    "vol_regime_long",
    "vol_term_structure_slope",
    "vol_mean_reversion_signal",
    "vol_of_vol",
    "vol_skew",
]


def build_vol_term_structure_features(
    frame: pd.DataFrame,
    short_window: int = 5,
    mid_window: int = 20,
    long_window: int = 50,
    extra_long_window: int = 60,
) -> pd.DataFrame:
    result = frame.copy()
    if result.empty or len(result) < long_window:
        for col in VOL_TERM_COLUMNS:
            result[col] = 0.0
        return result

    close = pd.to_numeric(result.get("close"), errors="coerce")
    log_returns = np.log(close / close.shift(1))

    rv_short = log_returns.rolling(short_window, min_periods=max(2, short_window // 2)).std() * np.sqrt(252)
    rv_mid = log_returns.rolling(mid_window, min_periods=max(5, mid_window // 2)).std() * np.sqrt(252)
    rv_long = log_returns.rolling(long_window, min_periods=max(10, long_window // 2)).std() * np.sqrt(252)
    rv_extra_long = log_returns.rolling(extra_long_window, min_periods=max(10, extra_long_window // 2)).std() * np.sqrt(252)

    result["rv_ratio_5_20"] = (rv_short / rv_mid.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(1.0)
    result["rv_ratio_5_50"] = (rv_short / rv_long.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(1.0)
    result["rv_ratio_20_50"] = (rv_mid / rv_long.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(1.0)
    result["rv_ratio_10_60"] = (rv_mid / rv_extra_long.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(1.0)

    result["vol_surface_slope"] = (rv_short - rv_long).fillna(0.0)

    rv_mid_squared = rv_mid ** 2
    vol_of_vol_raw = rv_mid_squared.rolling(mid_window, min_periods=5).std()
    result["vol_of_vol"] = (vol_of_vol_raw / rv_mid.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(0.0)

    vol_mean = rv_mid.rolling(long_window, min_periods=10).mean()
    vol_std = rv_mid.rolling(long_window, min_periods=10).std()
    vol_z = ((rv_mid - vol_mean) / vol_std.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    result["vol_regime_short"] = np.where(vol_z > 1.0, 1.0, np.where(vol_z < -1.0, -1.0, 0.0))

    rv_long_mean = rv_long.rolling(long_window * 2, min_periods=20).mean()
    rv_long_std = rv_long.rolling(long_window * 2, min_periods=20).std()
    vol_z_long = ((rv_long - rv_long_mean) / rv_long_std.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    result["vol_regime_long"] = np.where(vol_z_long > 1.0, 1.0, np.where(vol_z_long < -1.0, -1.0, 0.0))

    result["vol_term_structure_slope"] = (rv_short - rv_extra_long).fillna(0.0)

    vol_mean_reversion = (rv_mid - vol_mean) / vol_mean.replace(0, np.nan)
    result["vol_mean_reversion_signal"] = (-vol_mean_reversion).replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-2.0, 2.0)

    vol_diff = rv_short - rv_long
    vol_diff_std = vol_diff.rolling(long_window, min_periods=10).std()
    result["vol_skew"] = (vol_diff / vol_diff_std.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-3.0, 3.0)

    vol_range = (rv_short - rv_long).abs()
    vol_range_mean = vol_range.rolling(long_window, min_periods=10).mean()
    result["vol_surface_convexity"] = (vol_range / vol_range_mean.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(0.0, 3.0)

    return result
