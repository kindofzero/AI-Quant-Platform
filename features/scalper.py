from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


SCALPER_FEATURE_COLUMNS: tuple[str, ...] = (
    "scalper_tick_speed",
    "scalper_delta",
    "scalper_delta_acceleration",
    "scalper_liquidity_grab_bull",
    "scalper_liquidity_grab_bear",
    "scalper_displacement_atr",
    "scalper_volatility_compression",
    "scalper_compression_breakout",
    "scalper_fvg_retest_bull",
    "scalper_fvg_retest_bear",
    "scalper_london_open",
    "scalper_ny_open",
    "scalper_asia_range_position",
    "scalper_spread_pressure",
)


SCALPER_DECISION_COLUMNS: tuple[str, ...] = (
    "scalper_buy_probability",
    "scalper_sell_probability",
    "scalper_confidence",
    "scalper_direction",
    "scalper_spread_ok",
    "scalper_session_ok",
    "scalper_rule_constraints_ok",
    "scalper_position_size_multiplier",
    "adaptive_scalper_regime_score",
    "adaptive_scalper_setup_score",
    "adaptive_scalper_execution_score",
    "adaptive_scalper_risk_score",
    "adaptive_scalper_ensemble_vote",
    "adaptive_scalper_score",
)


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.replace(0.0, np.nan)


def _numeric(frame: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column in frame.columns:
        return pd.to_numeric(frame[column], errors="coerce").astype(float)
    return pd.Series(default, index=frame.index, dtype=float)


def build_scalper_features(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame
    close = _numeric(frame, "close")
    open_ = _numeric(frame, "open")
    high = _numeric(frame, "high")
    low = _numeric(frame, "low")
    volume = _numeric(frame, "volume", 1.0).replace(0.0, np.nan)
    atr = _numeric(frame, "atr", 0.0).replace(0.0, np.nan)
    spread = _numeric(frame, "spread", 0.0).abs()

    price_delta = close.diff().fillna(0.0)
    tick_rule = np.sign(price_delta).replace(0.0, np.nan).ffill().fillna(0.0)
    signed_volume = tick_rule * volume
    fast_delta = _safe_ratio(signed_volume.rolling(8, min_periods=3).sum(), volume.rolling(8, min_periods=3).sum()).fillna(0.0)

    prior_high = high.rolling(12, min_periods=4).max().shift(1)
    prior_low = low.rolling(12, min_periods=4).min().shift(1)
    liquidity_grab_bull = ((low < prior_low) & (close > prior_low)).astype(float)
    liquidity_grab_bear = ((high > prior_high) & (close < prior_high)).astype(float)

    body_atr = _safe_ratio((close - open_).abs(), atr).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    atr_fast = atr.rolling(8, min_periods=4).mean()
    atr_slow = atr.rolling(48, min_periods=12).mean()
    compression_ratio = _safe_ratio(atr_fast, atr_slow).replace([np.inf, -np.inf], np.nan)
    compression_score = (1.0 - compression_ratio).clip(0.0, 1.0).fillna(0.0)
    compression_breakout = ((compression_score.shift(1).rolling(12, min_periods=3).max() > 0.25) & (body_atr > 0.75)).astype(float)

    bullish_fvg = (low > high.shift(2)).astype(float)
    bearish_fvg = (high < low.shift(2)).astype(float)
    fvg_bull_recent = bullish_fvg.shift(1).rolling(8, min_periods=1).max().fillna(0.0)
    fvg_bear_recent = bearish_fvg.shift(1).rolling(8, min_periods=1).max().fillna(0.0)
    fvg_retest_bull = ((fvg_bull_recent > 0.0) & (low <= high.shift(2).rolling(8, min_periods=1).max())).astype(float)
    fvg_retest_bear = ((fvg_bear_recent > 0.0) & (high >= low.shift(2).rolling(8, min_periods=1).min())).astype(float)

    index = pd.DatetimeIndex(frame.index)
    if index.tz is not None:
        index = index.tz_convert(None)
    hours = pd.Series(index.hour, index=frame.index, dtype=float)
    minutes = pd.Series(index.minute, index=frame.index, dtype=float)
    minute_of_day = hours * 60.0 + minutes
    london_open = ((minute_of_day >= 7 * 60) & (minute_of_day <= 10 * 60)).astype(float)
    ny_open = ((minute_of_day >= 13 * 60) & (minute_of_day <= 16 * 60)).astype(float)

    asia_mask = (hours >= 0) & (hours < 7)
    asia_high = high.where(asia_mask).rolling(96, min_periods=12).max().ffill()
    asia_low = low.where(asia_mask).rolling(96, min_periods=12).min().ffill()
    asia_position = _safe_ratio(close - asia_low, asia_high - asia_low).clip(0.0, 1.0).fillna(0.5)

    features = pd.DataFrame(
        {
            "scalper_tick_speed": _safe_ratio(price_delta.abs(), atr).replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(0.0, 8.0),
            "scalper_delta": fast_delta.clip(-1.0, 1.0),
            "scalper_delta_acceleration": fast_delta.diff().fillna(0.0).clip(-2.0, 2.0),
            "scalper_liquidity_grab_bull": liquidity_grab_bull,
            "scalper_liquidity_grab_bear": liquidity_grab_bear,
            "scalper_displacement_atr": body_atr.clip(0.0, 8.0),
            "scalper_volatility_compression": compression_score,
            "scalper_compression_breakout": compression_breakout,
            "scalper_fvg_retest_bull": fvg_retest_bull,
            "scalper_fvg_retest_bear": fvg_retest_bear,
            "scalper_london_open": london_open,
            "scalper_ny_open": ny_open,
            "scalper_asia_range_position": asia_position,
            "scalper_spread_pressure": _safe_ratio(spread, spread.rolling(64, min_periods=12).median()).fillna(1.0).clip(0.0, 10.0),
        },
        index=frame.index,
    )
    return pd.concat([frame, features], axis=1)


def _config_float(config: Any, name: str, default: float) -> float:
    try:
        return float(getattr(config, name, default) or default)
    except (TypeError, ValueError):
        return float(default)


def _config_bool(config: Any, name: str, default: bool) -> bool:
    return bool(getattr(config, name, default))


def _probability_edge(frame: pd.DataFrame, column: str) -> pd.Series:
    return (_numeric(frame, column, 0.5) - 0.5).abs().mul(2.0).clip(0.0, 1.0)


def apply_scalper_confidence(frame: pd.DataFrame, config: Any) -> pd.DataFrame:
    if frame.empty:
        return frame
    if not set(SCALPER_FEATURE_COLUMNS).issubset(frame.columns):
        frame = build_scalper_features(frame)

    threshold = float(np.clip(_config_float(config, "scalper_confidence_threshold", 0.78), 0.0, 1.0))
    max_spread = max(_config_float(config, "scalper_max_spread_points", 35.0), 0.0)
    min_displacement = max(_config_float(config, "scalper_min_displacement_atr", 0.65), 0.0)
    min_compression = max(_config_float(config, "scalper_min_volatility_compression", 0.18), 0.0)

    spread = _numeric(frame, "spread", 0.0).abs()
    spread_pressure = _numeric(frame, "scalper_spread_pressure", 1.0)
    spread_ok = (spread <= max_spread) | (spread_pressure <= 2.4) | (spread <= 0.0)
    session_ok = (_numeric(frame, "scalper_london_open", 0.0) > 0.0) | (_numeric(frame, "scalper_ny_open", 0.0) > 0.0)
    if str(getattr(config, "scalper_session_filter", "london_ny") or "london_ny").strip().lower() == "any":
        session_ok = pd.Series(True, index=frame.index)

    regime = frame.get("market_regime", pd.Series("neutral", index=frame.index)).astype(str)
    regime_ok = regime.isin(["trend", "volatility_expansion", "accumulation", "neutral"])
    confidence_context = _numeric(frame, "unsupervised_regime_confidence", 0.0).clip(0.0, 1.0)
    regime_score = np.where(regime_ok, 0.75 + 0.25 * confidence_context, 0.35)

    displacement = _numeric(frame, "scalper_displacement_atr", 0.0)
    compression = _numeric(frame, "scalper_volatility_compression", 0.0)
    breakout = _numeric(frame, "scalper_compression_breakout", 0.0)
    delta = _numeric(frame, "scalper_delta", 0.0)
    delta_accel = _numeric(frame, "scalper_delta_acceleration", 0.0)
    tick_speed = _numeric(frame, "scalper_tick_speed", 0.0)

    displacement_up = ((frame["close"] > frame["open"]) & (displacement >= min_displacement)).astype(float)
    displacement_down = ((frame["close"] < frame["open"]) & (displacement >= min_displacement)).astype(float)
    compression_ready = ((compression >= min_compression) | (breakout > 0.0)).astype(float)
    flow_buy = ((delta > 0.05) | (delta_accel > 0.05)).astype(float)
    flow_sell = ((delta < -0.05) | (delta_accel < -0.05)).astype(float)

    buy_probability = (
        0.18 * pd.Series(regime_score, index=frame.index)
        + 0.17 * _numeric(frame, "scalper_liquidity_grab_bull", 0.0)
        + 0.17 * displacement_up
        + 0.14 * _numeric(frame, "scalper_fvg_retest_bull", 0.0)
        + 0.12 * compression_ready
        + 0.10 * flow_buy
        + 0.07 * tick_speed.clip(0.0, 1.0)
        + 0.05 * session_ok.astype(float)
    ).clip(0.0, 1.0)
    sell_probability = (
        0.18 * pd.Series(regime_score, index=frame.index)
        + 0.17 * _numeric(frame, "scalper_liquidity_grab_bear", 0.0)
        + 0.17 * displacement_down
        + 0.14 * _numeric(frame, "scalper_fvg_retest_bear", 0.0)
        + 0.12 * compression_ready
        + 0.10 * flow_sell
        + 0.07 * tick_speed.clip(0.0, 1.0)
        + 0.05 * session_ok.astype(float)
    ).clip(0.0, 1.0)

    direction = np.select([buy_probability > sell_probability, sell_probability > buy_probability], [1, -1], default=0)
    confidence = pd.concat([buy_probability, sell_probability], axis=1).max(axis=1).fillna(0.0).clip(0.0, 1.0)
    adaptive_enabled = _config_bool(config, "adaptive_scalper_enabled", False)
    adaptive_threshold = float(np.clip(_config_float(config, "adaptive_scalper_min_score", 0.72), 0.0, 1.0))
    setup_score = confidence
    execution_score = (
        0.36 * spread_ok.astype(float)
        + 0.24 * session_ok.astype(float)
        + 0.20 * (1.0 - spread_pressure.clip(0.0, 3.0).div(3.0))
        + 0.20 * tick_speed.clip(0.0, 1.0)
    ).clip(0.0, 1.0)
    risk_score = (
        0.35 * pd.Series(regime_score, index=frame.index)
        + 0.25 * _numeric(frame, "strict_risk_gate", 1.0).clip(0.0, 1.0)
        + 0.20 * _numeric(frame, "rl_risk_fraction", 1.0).clip(0.0, 1.0)
        + 0.20 * _numeric(frame, "portfolio_risk_multiplier", 1.0).clip(0.0, 1.0)
    ).clip(0.0, 1.0)
    ensemble_vote = pd.concat(
        [
            _probability_edge(frame, "catboost_probability"),
            _probability_edge(frame, "tree_probability"),
            _probability_edge(frame, "sequence_aligned_probability"),
            _probability_edge(frame, "ml_probability"),
        ],
        axis=1,
    ).mean(axis=1).fillna(0.0).clip(0.0, 1.0)
    adaptive_score = (
        0.24 * pd.Series(regime_score, index=frame.index)
        + 0.26 * setup_score
        + 0.18 * execution_score
        + 0.18 * risk_score
        + 0.14 * ensemble_vote
    ).clip(0.0, 1.0)
    effective_confidence = np.maximum(confidence, adaptive_score) if adaptive_enabled else confidence
    effective_threshold = adaptive_threshold if adaptive_enabled else threshold
    rule_ok = (effective_confidence >= effective_threshold) & spread_ok.astype(bool) & session_ok.astype(bool)

    frame["scalper_buy_probability"] = buy_probability
    frame["scalper_sell_probability"] = sell_probability
    frame["scalper_confidence"] = confidence
    frame["scalper_direction"] = pd.Series(direction, index=frame.index).astype(int)
    frame["scalper_spread_ok"] = spread_ok.astype(bool)
    frame["scalper_session_ok"] = session_ok.astype(bool)
    frame["scalper_rule_constraints_ok"] = rule_ok.astype(bool)
    frame["adaptive_scalper_regime_score"] = pd.Series(regime_score, index=frame.index).astype(float).clip(0.0, 1.0)
    frame["adaptive_scalper_setup_score"] = setup_score.astype(float).clip(0.0, 1.0)
    frame["adaptive_scalper_execution_score"] = execution_score.astype(float).clip(0.0, 1.0)
    frame["adaptive_scalper_risk_score"] = risk_score.astype(float).clip(0.0, 1.0)
    frame["adaptive_scalper_ensemble_vote"] = ensemble_vote.astype(float).clip(0.0, 1.0)
    frame["adaptive_scalper_score"] = adaptive_score.astype(float).clip(0.0, 1.0)
    frame["scalper_position_size_multiplier"] = (
        ((pd.Series(effective_confidence, index=frame.index) - effective_threshold).clip(0.0, 1.0) / max(1.0 - effective_threshold, 0.01))
        .mul(np.where(regime_ok, 1.0, 0.5))
        .clip(0.0, 1.0)
    )

    base_signal_source = frame["final_signal"] if "final_signal" in frame.columns else pd.Series(0, index=frame.index)
    base_signal = pd.to_numeric(base_signal_source, errors="coerce").fillna(0).astype(int)
    allow_override = _config_bool(config, "scalper_allow_signal_override", False)
    scalper_signal = pd.Series(direction, index=frame.index).where(rule_ok, 0).astype(int)
    if allow_override:
        frame["final_signal"] = scalper_signal
    else:
        frame["final_signal"] = np.where(
            (base_signal == scalper_signal) & rule_ok,
            base_signal,
            0,
        ).astype(int)
    return frame
