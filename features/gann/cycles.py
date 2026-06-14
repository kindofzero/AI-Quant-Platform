from __future__ import annotations

import numpy as np
import pandas as pd


CYCLE_FEATURE_COLUMNS: list[str] = [
    "gann_lov_hurst",
    "gann_lov_cycle_mode",
    "gann_lov_bartels_20",
    "gann_lov_bartels_40",
    "gann_lov_bartels_72",
    "gann_lov_bartels_144",
    "gann_lov_bartels_best",
    "gann_lov_dominant_cycle",
    "gann_lov_phase_sync",
    "gann_lov_vibration_energy",
    "gann_lov_cycle_consensus",
    "gann_lov_damping_pressure",
]


def _prefixed(name: str, prefix: str) -> str:
    if prefix == "gann_":
        return name
    return f"{prefix}{name.removeprefix('gann_')}"


def _numeric(frame: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column in frame.columns:
        return pd.to_numeric(frame[column], errors="coerce").astype(float)
    return pd.Series(default, index=frame.index, dtype=float)


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.replace(0.0, np.nan)


def _rolling_hurst(series: pd.Series, window: int = 96) -> pd.Series:
    min_periods = max(32, window // 2)
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    lag = max(8, min(16, window // 6))
    one_step_scale = clean.diff().rolling(window, min_periods=min_periods).std()
    lagged_scale = clean.diff(lag).rolling(window, min_periods=min_periods).std()
    hurst = np.log(_safe_ratio(lagged_scale, one_step_scale).replace(0.0, np.nan)) / np.log(float(lag))
    return hurst.clip(0.0, 1.5)


def _bartels_stability(series: pd.Series, period: int) -> pd.Series:
    window = max(period * 4, 96)
    min_periods = max(period * 2, window // 2)
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    cycle_corr = clean.rolling(window, min_periods=min_periods).corr(clean.shift(period)).abs()
    energy = clean.abs().rolling(period, min_periods=max(4, period // 3)).mean()
    energy_stability = 1.0 / (
        1.0
        + _safe_ratio(
            energy.rolling(window, min_periods=min_periods).std(),
            energy.rolling(window, min_periods=min_periods).mean().abs(),
        )
    )
    return (cycle_corr.fillna(0.0) * 0.65 + energy_stability.fillna(0.0) * 0.35).clip(0.0, 1.0)


def _cycle_autocorr(series: pd.Series, period: int) -> pd.Series:
    window = max(period * 4, 96)
    min_periods = max(period + 16, window // 2)
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    return clean.rolling(window, min_periods=min_periods).corr(clean.shift(period)).clip(-1.0, 1.0)


def build_cycle_features(frame: pd.DataFrame, *, prefix: str = "gann_") -> pd.DataFrame:
    close = _numeric(frame, "close", np.nan).replace([np.inf, -np.inf], np.nan)
    returns = close.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    atr = _numeric(frame, "atr", np.nan).replace(0.0, np.nan)
    high = _numeric(frame, "high", np.nan)
    low = _numeric(frame, "low", np.nan)

    # LOV-inspired features are deliberately lightweight: no SSA/EMD/Wavelet forecast lines in live.
    hurst = _rolling_hurst(close, 96)
    cycle_mode = (hurst < 0.55).astype(float).where(hurst.notna())

    periods = [20, 40, 72, 144]
    bartels = {period: _bartels_stability(returns, period) for period in periods}
    cycle_corr = {period: _cycle_autocorr(returns, period) for period in periods}
    bartels_frame = pd.DataFrame(bartels, index=frame.index)
    corr_frame = pd.DataFrame(cycle_corr, index=frame.index)

    bartels_best = bartels_frame.max(axis=1, skipna=True)
    has_bartels = bartels_frame.notna().any(axis=1)
    dominant_raw = pd.Series(np.nan, index=frame.index, dtype=float)
    dominant_raw.loc[has_bartels] = bartels_frame.loc[has_bartels].idxmax(axis=1).astype(float)
    dominant_period = dominant_raw / 144.0
    phase_sync = corr_frame.abs().mean(axis=1, skipna=True).clip(0.0, 1.0)

    atr_pressure = _safe_ratio((high - low).abs(), atr).rolling(9, min_periods=3).mean()
    vibration_energy = _safe_ratio(returns.abs().rolling(9, min_periods=3).sum(), returns.abs().rolling(36, min_periods=12).sum())
    vibration_energy = (vibration_energy * atr_pressure.fillna(1.0)).clip(0.0, 5.0)

    hurst_balance = (1.0 - (hurst - 0.5).abs() * 2.0).clip(0.0, 1.0)
    vibration_norm = (vibration_energy / 2.0).clip(0.0, 1.0)
    cycle_consensus = (
        bartels_best.fillna(0.0) * 0.30
        + phase_sync.fillna(0.0) * 0.25
        + cycle_mode.fillna(0.0) * 0.20
        + hurst_balance.fillna(0.0) * 0.15
        + vibration_norm.fillna(0.0) * 0.10
    ).clip(0.0, 1.0)
    damping_pressure = (vibration_energy.fillna(0.0) * (1.0 - bartels_best.fillna(0.0))).clip(0.0, 5.0)

    data = {
        _prefixed("gann_lov_hurst", prefix): hurst,
        _prefixed("gann_lov_cycle_mode", prefix): cycle_mode,
        _prefixed("gann_lov_bartels_20", prefix): bartels[20],
        _prefixed("gann_lov_bartels_40", prefix): bartels[40],
        _prefixed("gann_lov_bartels_72", prefix): bartels[72],
        _prefixed("gann_lov_bartels_144", prefix): bartels[144],
        _prefixed("gann_lov_bartels_best", prefix): bartels_best,
        _prefixed("gann_lov_dominant_cycle", prefix): dominant_period,
        _prefixed("gann_lov_phase_sync", prefix): phase_sync,
        _prefixed("gann_lov_vibration_energy", prefix): vibration_energy,
        _prefixed("gann_lov_cycle_consensus", prefix): cycle_consensus,
        _prefixed("gann_lov_damping_pressure", prefix): damping_pressure,
    }
    features = pd.DataFrame(data, index=frame.index)
    return features.replace([np.inf, -np.inf], np.nan)
