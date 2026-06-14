from __future__ import annotations

import numpy as np
import pandas as pd

from quantum.contracts import PatternSignal


def _numeric(frame: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column in frame.columns:
        return pd.to_numeric(frame[column], errors="coerce").astype(float)
    return pd.Series(default, index=frame.index, dtype=float)


def add_hawkes_proxy_features(frame: pd.DataFrame, *, window: int = 96) -> pd.DataFrame:
    if frame.empty:
        return frame
    result = frame.copy()
    close = _numeric(result, "close")
    high = _numeric(result, "high")
    low = _numeric(result, "low")
    returns = close.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    true_range = (high - low).abs()
    shock_scale = returns.abs().rolling(window, min_periods=max(12, window // 4)).median().replace(0.0, np.nan)
    shocks = (returns.abs() / shock_scale).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    event_indicator = (shocks > 2.0).astype(float)
    decay = event_indicator.ewm(alpha=2.0 / (window + 1.0), adjust=False).mean()
    range_pressure = (true_range / true_range.rolling(window, min_periods=max(12, window // 4)).median().replace(0.0, np.nan)).replace(
        [np.inf, -np.inf],
        np.nan,
    ).fillna(1.0)
    intensity = (0.65 * decay + 0.35 * np.tanh(range_pressure / 2.0)).clip(0.0, 1.0)
    signed_direction = np.sign(returns.rolling(max(4, window // 8), min_periods=2).sum()).fillna(0.0)
    result["hawkes_event_intensity"] = intensity.astype(float)
    result["hawkes_next_event_probability"] = (1.0 - np.exp(-2.0 * intensity)).clip(0.0, 1.0).astype(float)
    result["hawkes_direction"] = (signed_direction * result["hawkes_next_event_probability"]).astype(float)
    return result


def add_market_graph_proxy_features(frame: pd.DataFrame, *, window: int = 96) -> pd.DataFrame:
    if frame.empty:
        return frame
    result = frame.copy()
    close = _numeric(result, "close")
    returns = close.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    rolling_beta = returns.rolling(window, min_periods=max(12, window // 4)).corr(returns.shift(1)).fillna(0.0)
    centrality = rolling_beta.abs().rolling(window, min_periods=max(12, window // 4)).mean().fillna(0.0).clip(0.0, 1.0)
    result["market_graph_centrality"] = centrality.astype(float)
    result["market_graph_signal"] = (np.sign(rolling_beta) * centrality).astype(float)
    result["market_graph_correlation_pressure"] = centrality.rolling(window, min_periods=max(12, window // 4)).max().fillna(0.0).clip(0.0, 1.0).astype(float)
    return result


def add_chart_pattern_proxy_features(frame: pd.DataFrame, *, window: int = 64) -> pd.DataFrame:
    if frame.empty:
        return frame
    result = frame.copy()
    close = _numeric(result, "close")
    high = _numeric(result, "high")
    low = _numeric(result, "low")
    rolling_high = high.rolling(window, min_periods=max(16, window // 3)).max()
    rolling_low = low.rolling(window, min_periods=max(16, window // 3)).min()
    span = (rolling_high - rolling_low).replace(0.0, np.nan)
    pos = ((close - rolling_low) / span).replace([np.inf, -np.inf], np.nan).fillna(0.5).clip(0.0, 1.0)
    compression = (span / close.replace(0.0, np.nan)).replace([np.inf, -np.inf], np.nan)
    compression_score = (1.0 - compression / compression.rolling(window, min_periods=max(16, window // 3)).median().replace(0.0, np.nan)).fillna(0.0)
    result["chart_pattern_range_position"] = pos.astype(float)
    result["chart_pattern_compression_score"] = compression_score.clip(-1.0, 1.0).astype(float)
    result["chart_pattern_breakout_bias"] = np.where(pos > 0.82, 1.0, np.where(pos < 0.18, -1.0, 0.0)).astype(float)
    return result


def latest_pattern_signals(frame: pd.DataFrame) -> list[PatternSignal]:
    if frame.empty:
        return []
    row = frame.iloc[-1]
    signals: list[PatternSignal] = []
    if "hawkes_event_intensity" in frame.columns:
        signals.append(
            PatternSignal(
                name="hawkes",
                direction=float(row.get("hawkes_direction", 0.0) or 0.0),
                confidence=float(row.get("hawkes_next_event_probability", 0.0) or 0.0),
                intensity=float(row.get("hawkes_event_intensity", 0.0) or 0.0),
                next_event_probability=float(row.get("hawkes_next_event_probability", 0.0) or 0.0),
            )
        )
    if "market_graph_signal" in frame.columns:
        signals.append(
            PatternSignal(
                name="market_graph",
                direction=float(row.get("market_graph_signal", 0.0) or 0.0),
                confidence=float(row.get("market_graph_centrality", 0.0) or 0.0),
                intensity=float(row.get("market_graph_correlation_pressure", 0.0) or 0.0),
            )
        )
    if "chart_pattern_breakout_bias" in frame.columns:
        confidence = abs(float(row.get("chart_pattern_breakout_bias", 0.0) or 0.0)) * max(
            float(row.get("chart_pattern_compression_score", 0.0) or 0.0),
            0.0,
        )
        signals.append(
            PatternSignal(
                name="chart_pattern_proxy",
                direction=float(row.get("chart_pattern_breakout_bias", 0.0) or 0.0),
                confidence=confidence,
                intensity=max(float(row.get("chart_pattern_compression_score", 0.0) or 0.0), 0.0),
            )
        )
    return signals
