from __future__ import annotations

from collections import deque

import numpy as np
import pandas as pd


def ensure_atr(frame: pd.DataFrame, period: int = 14) -> pd.Series:
    if "atr" in frame.columns:
        atr = pd.to_numeric(frame["atr"], errors="coerce")
        if atr.notna().any():
            return atr.replace(0, np.nan)

    high = pd.to_numeric(frame.get("high"), errors="coerce")
    low = pd.to_numeric(frame.get("low"), errors="coerce")
    close = pd.to_numeric(frame.get("close"), errors="coerce")
    prev_close = close.shift(1)
    tr_components = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    )
    return tr_components.max(axis=1).rolling(period).mean().replace(0, np.nan)


def _rolling_extreme_age(values: np.ndarray, *, mode: str) -> float:
    array = np.asarray(values, dtype=float)
    if array.size == 0 or np.all(np.isnan(array)):
        return float("nan")
    index = int(np.nanargmax(array) if mode == "max" else np.nanargmin(array))
    return float(len(array) - 1 - index)


def _bars_since_recent_extreme(series: pd.Series, window: int, *, mode: str) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    result = np.full(clean.shape[0], np.nan, dtype=float)
    min_periods = max(5, window // 3)
    candidates: deque[int] = deque()

    for idx, value in enumerate(clean):
        stale_before = idx - window + 1
        while candidates and candidates[0] < stale_before:
            candidates.popleft()

        if np.isfinite(value):
            if mode == "max":
                while candidates and np.isfinite(clean[candidates[-1]]) and clean[candidates[-1]] <= value:
                    candidates.pop()
            else:
                while candidates and np.isfinite(clean[candidates[-1]]) and clean[candidates[-1]] >= value:
                    candidates.pop()
            candidates.append(idx)

        if idx + 1 >= min_periods and candidates:
            result[idx] = float(idx - candidates[0])

    return pd.Series(result, index=series.index)


def bars_since_recent_high(series: pd.Series, window: int) -> pd.Series:
    return _bars_since_recent_extreme(series, window, mode="max")


def bars_since_recent_low(series: pd.Series, window: int) -> pd.Series:
    return _bars_since_recent_extreme(series, window, mode="min")


def normalize_by_atr(series: pd.Series, atr: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce") / pd.to_numeric(atr, errors="coerce").replace(0, np.nan)
