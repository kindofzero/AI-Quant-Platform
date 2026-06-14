from __future__ import annotations

import numpy as np
import pandas as pd

from features.gann._shared import bars_since_recent_high, bars_since_recent_low, ensure_atr, normalize_by_atr


COWAN_FEATURE_COLUMNS: tuple[str, ...] = (
    "cowan_pentagonal_phase_sin",
    "cowan_pentagonal_phase_cos",
    "cowan_pentagonal_turn_proximity",
    "cowan_phi_price_distance_atr",
    "cowan_phi_time_price_balance",
    "cowan_harmonic_3_distance",
    "cowan_harmonic_5_distance",
    "cowan_musical_resonance",
    "cowan_platonic_ratio_fit",
    "cowan_5d_projection_residual",
    "cowan_5d_projection_momentum",
    "cowan_regime_alignment",
)


def _numeric(frame: pd.DataFrame, column: str, default: float = np.nan) -> pd.Series:
    if column in frame.columns:
        return pd.to_numeric(frame[column], errors="coerce").astype(float)
    return pd.Series(default, index=frame.index, dtype=float)


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.replace(0.0, np.nan)


def _cycle_autocorr(series: pd.Series, period: int) -> pd.Series:
    window = max(period * 4, 96)
    min_periods = max(period + 12, window // 2)
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    return clean.rolling(window, min_periods=min_periods).corr(clean.shift(period)).clip(-1.0, 1.0)


def _nearest_distance(value: pd.Series, levels: np.ndarray) -> pd.Series:
    matrix = np.abs(value.to_numpy(dtype=float).reshape(-1, 1) - levels.reshape(1, -1))
    finite = np.isfinite(matrix)
    nearest = np.min(np.where(finite, matrix, np.inf), axis=1)
    nearest = np.where(np.isfinite(nearest), nearest, np.nan)
    return pd.Series(nearest, index=value.index, dtype=float)


def build_cowan_features(frame: pd.DataFrame, *, swing_window: int = 89) -> pd.DataFrame:
    """Cowan-inspired factors converted into causal, testable numeric proxies.

    These are not mystical entry rules. They measure price-time geometry, harmonic
    phase, and residual stress so the clean OOS process can decide whether the
    school contributes predictive edge.
    """
    if frame.empty:
        return pd.DataFrame(index=frame.index)

    close = _numeric(frame, "close")
    high = _numeric(frame, "high")
    low = _numeric(frame, "low")
    atr = ensure_atr(frame)
    returns = close.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)

    rolling_high = high.rolling(swing_window, min_periods=max(13, swing_window // 3)).max()
    rolling_low = low.rolling(swing_window, min_periods=max(13, swing_window // 3)).min()
    rolling_range = (rolling_high - rolling_low).replace(0.0, np.nan)
    price_progress = ((close - rolling_low) / rolling_range).clip(0.0, 1.0)

    high_age = bars_since_recent_high(high, swing_window)
    low_age = bars_since_recent_low(low, swing_window)
    swing_age = pd.concat([high_age, low_age], axis=1).min(axis=1)
    time_progress = (swing_age / float(max(swing_window, 1))).clip(0.0, 1.0)

    bar_number = pd.Series(np.arange(len(frame), dtype=float), index=frame.index)
    pentagonal_phase = (bar_number % 72.0) / 72.0
    pentagonal_angle = 2.0 * np.pi * pentagonal_phase
    pentagonal_vertices = np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0], dtype=float)
    pentagonal_turn_distance = _nearest_distance(pentagonal_phase, pentagonal_vertices)
    pentagonal_turn_proximity = (1.0 - pentagonal_turn_distance / 0.10).clip(0.0, 1.0)

    phi = (1.0 + 5.0 ** 0.5) / 2.0
    phi_levels = np.array([1.0 / phi**3, 1.0 / phi**2, 0.5, 1.0 / phi, 1.0 - 1.0 / phi**3], dtype=float)
    progress_values = price_progress.to_numpy(dtype=float)
    phi_matrix = np.abs(progress_values.reshape(-1, 1) - phi_levels.reshape(1, -1))
    nearest_phi_idx = np.nanargmin(np.where(np.isfinite(phi_matrix), phi_matrix, np.inf), axis=1)
    nearest_phi_progress = pd.Series(phi_levels[nearest_phi_idx], index=frame.index, dtype=float).where(
        np.isfinite(progress_values),
        0.5,
    )
    phi_level_price = rolling_low + rolling_range * nearest_phi_progress
    phi_price_distance_atr = normalize_by_atr(close - phi_level_price, atr).replace([np.inf, -np.inf], np.nan)
    phi_time_price_balance = (1.0 - (price_progress - ((time_progress * phi) % 1.0)).abs()).clip(0.0, 1.0)

    harmonic_3_levels = np.array([1.0 / 3.0, 2.0 / 3.0], dtype=float)
    harmonic_5_levels = np.array([0.2, 0.4, 0.6, 0.8], dtype=float)
    harmonic_3_distance = _nearest_distance(price_progress, harmonic_3_levels).clip(0.0, 1.0)
    harmonic_5_distance = _nearest_distance(price_progress, harmonic_5_levels).clip(0.0, 1.0)
    musical_resonance = pd.concat(
        [
            _cycle_autocorr(returns, 12).abs(),
            _cycle_autocorr(returns, 24).abs(),
            _cycle_autocorr(returns, 36).abs(),
            _cycle_autocorr(returns, 48).abs(),
        ],
        axis=1,
    ).mean(axis=1, skipna=True).clip(0.0, 1.0)

    platonic_levels = np.array(
        [
            1.0 / phi**2,
            1.0 / 3.0,
            0.5,
            1.0 / phi,
            1.0 / np.sqrt(2.0),
            np.sqrt(3.0) / 2.0,
        ],
        dtype=float,
    )
    platonic_ratio_fit = (1.0 - _nearest_distance(price_progress, platonic_levels) / 0.125).clip(0.0, 1.0)

    volatility_rank = returns.abs().rolling(64, min_periods=16).rank(pct=True).fillna(0.5)
    range_pressure = _safe_ratio(high - low, atr).clip(0.0, 8.0).fillna(1.0) / 8.0
    cycle_pressure = (musical_resonance.fillna(0.0) + pentagonal_turn_proximity.fillna(0.0)) / 2.0
    feature_matrix = pd.concat(
        [
            price_progress.fillna(0.5),
            time_progress.fillna(0.5),
            volatility_rank.clip(0.0, 1.0),
            range_pressure.clip(0.0, 1.0),
            cycle_pressure.clip(0.0, 1.0),
        ],
        axis=1,
    )
    centroid = feature_matrix.rolling(89, min_periods=21).mean()
    projection_residual = ((feature_matrix - centroid) ** 2).sum(axis=1).pow(0.5).clip(0.0, 3.0)
    projection_momentum = projection_residual.diff(5).clip(-3.0, 3.0)
    trend_strength = _numeric(frame, "trend_strength", 0.0).clip(-5.0, 5.0)
    regime_alignment = (np.sign(trend_strength.fillna(0.0)) * (price_progress - 0.5) * 2.0).clip(-1.0, 1.0)

    features = pd.DataFrame(
        {
            "cowan_pentagonal_phase_sin": np.sin(pentagonal_angle),
            "cowan_pentagonal_phase_cos": np.cos(pentagonal_angle),
            "cowan_pentagonal_turn_proximity": pentagonal_turn_proximity,
            "cowan_phi_price_distance_atr": phi_price_distance_atr.clip(-20.0, 20.0),
            "cowan_phi_time_price_balance": phi_time_price_balance,
            "cowan_harmonic_3_distance": harmonic_3_distance,
            "cowan_harmonic_5_distance": harmonic_5_distance,
            "cowan_musical_resonance": musical_resonance,
            "cowan_platonic_ratio_fit": platonic_ratio_fit,
            "cowan_5d_projection_residual": projection_residual,
            "cowan_5d_projection_momentum": projection_momentum,
            "cowan_regime_alignment": regime_alignment,
        },
        index=frame.index,
    )
    return features.replace([np.inf, -np.inf], np.nan)
