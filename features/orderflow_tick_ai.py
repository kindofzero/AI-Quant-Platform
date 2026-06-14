from __future__ import annotations

import numpy as np
import pandas as pd


ORDER_FLOW_FEATURE_COLUMNS: tuple[str, ...] = (
    "of_spread_points_proxy",
    "of_spread_zscore",
    "of_price_delta",
    "of_signed_volume",
    "of_cumulative_delta",
    "of_delta_pressure",
    "of_buy_imbalance",
    "of_sell_imbalance",
    "of_imbalance",
    "of_microprice_proxy",
    "of_microprice_distance",
    "of_tick_rule",
    "of_tick_intensity",
    "of_liquidity_sweep_score",
)


def _series(frame: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column in frame:
        return pd.to_numeric(frame[column], errors="coerce").astype(float)
    return pd.Series(default, index=frame.index, dtype=float)


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator / denominator.replace(0.0, np.nan)


def _zscore(series: pd.Series, window: int) -> pd.Series:
    rolling_mean = series.rolling(window, min_periods=max(4, window // 4)).mean()
    rolling_std = series.rolling(window, min_periods=max(4, window // 4)).std()
    return _safe_ratio(series - rolling_mean, rolling_std).replace([np.inf, -np.inf], np.nan)


def build_orderflow_bar_proxy_features(frame: pd.DataFrame, window: int = 32) -> pd.DataFrame:
    """Build order-flow proxies from OHLCV bars when full tick/book history is unavailable."""
    if frame.empty:
        return frame

    result = frame.copy()
    close = _series(result, "close")
    open_ = _series(result, "open")
    high = _series(result, "high")
    low = _series(result, "low")
    volume = _series(result, "volume").abs().fillna(0.0)
    spread = _series(result, "spread").abs().fillna(0.0)

    price_delta = close.diff().fillna(close - open_)
    tick_rule = np.sign(price_delta).replace(0.0, np.nan).ffill().fillna(0.0)
    signed_volume = tick_rule * volume
    rolling_volume = volume.rolling(window, min_periods=max(4, window // 4)).sum()
    cumulative_delta = signed_volume.rolling(window, min_periods=max(4, window // 4)).sum()
    buy_volume = volume.where(tick_rule > 0.0, 0.0).rolling(window, min_periods=max(4, window // 4)).sum()
    sell_volume = volume.where(tick_rule < 0.0, 0.0).rolling(window, min_periods=max(4, window // 4)).sum()
    candle_range = (high - low).abs().replace(0.0, np.nan)
    microprice_proxy = (high + low + close * 2.0) / 4.0
    wick_pressure = ((close - open_) / candle_range).replace([np.inf, -np.inf], np.nan).clip(-1.0, 1.0)

    result["of_spread_points_proxy"] = spread
    result["of_spread_zscore"] = _zscore(spread, window).fillna(0.0).clip(-5.0, 5.0)
    result["of_price_delta"] = _safe_ratio(price_delta, close).fillna(0.0).clip(-0.05, 0.05)
    result["of_signed_volume"] = _safe_ratio(signed_volume, rolling_volume).fillna(0.0).clip(-3.0, 3.0)
    result["of_cumulative_delta"] = _safe_ratio(cumulative_delta, rolling_volume).fillna(0.0).clip(-3.0, 3.0)
    result["of_delta_pressure"] = _safe_ratio(cumulative_delta.diff(), rolling_volume).fillna(0.0).clip(-3.0, 3.0)
    result["of_buy_imbalance"] = _safe_ratio(buy_volume, rolling_volume).fillna(0.0).clip(0.0, 1.0)
    result["of_sell_imbalance"] = _safe_ratio(sell_volume, rolling_volume).fillna(0.0).clip(0.0, 1.0)
    result["of_imbalance"] = _safe_ratio(buy_volume - sell_volume, buy_volume + sell_volume).fillna(0.0).clip(-1.0, 1.0)
    result["of_microprice_proxy"] = _safe_ratio(microprice_proxy - close.rolling(window, min_periods=4).mean(), close).fillna(0.0)
    result["of_microprice_distance"] = _safe_ratio(close - microprice_proxy, candle_range).fillna(0.0).clip(-2.0, 2.0)
    result["of_tick_rule"] = tick_rule.astype(float)
    result["of_tick_intensity"] = _safe_ratio(volume, volume.rolling(window, min_periods=4).mean()).fillna(1.0).clip(0.0, 8.0)
    result["of_liquidity_sweep_score"] = (
        wick_pressure.abs()
        * result["of_tick_intensity"].clip(0.0, 4.0)
        * (1.0 + result["of_spread_zscore"].clip(lower=0.0))
    ).fillna(0.0).clip(0.0, 12.0)
    return result


def build_tick_microstructure_features(ticks: pd.DataFrame, window: int = 128) -> pd.DataFrame:
    """Build real tick-level order-flow features from MT5 ticks."""
    if ticks.empty:
        return ticks

    result = ticks.copy()
    if "time" in result:
        result["time"] = pd.to_datetime(result["time"], unit="s", utc=True, errors="coerce")
        result = result.set_index("time", drop=False).sort_index()
    bid = _series(result, "bid")
    ask = _series(result, "ask")
    last = _series(result, "last")
    mid = ((bid + ask) / 2.0).where((bid > 0.0) & (ask > 0.0), last.replace(0.0, np.nan)).ffill()
    spread = (ask - bid).where((ask > 0.0) & (bid > 0.0), np.nan).abs()
    volume = _series(result, "volume_real").where(_series(result, "volume_real") > 0.0, _series(result, "volume")).abs().fillna(1.0)

    price_delta = mid.diff().fillna(0.0)
    tick_rule = np.sign(price_delta).replace(0.0, np.nan).ffill().fillna(0.0)
    signed_volume = tick_rule * volume
    rolling_volume = volume.rolling(window, min_periods=max(8, window // 8)).sum()
    buy_volume = volume.where(tick_rule > 0.0, 0.0).rolling(window, min_periods=max(8, window // 8)).sum()
    sell_volume = volume.where(tick_rule < 0.0, 0.0).rolling(window, min_periods=max(8, window // 8)).sum()

    result["of_mid_price"] = mid
    result["of_spread"] = spread
    result["of_price_delta"] = _safe_ratio(price_delta, mid).fillna(0.0).clip(-0.02, 0.02)
    result["of_tick_rule"] = tick_rule.astype(float)
    result["of_signed_volume"] = _safe_ratio(signed_volume, rolling_volume).fillna(0.0).clip(-3.0, 3.0)
    result["of_cumulative_delta"] = _safe_ratio(signed_volume.rolling(window, min_periods=8).sum(), rolling_volume).fillna(0.0).clip(-3.0, 3.0)
    result["of_delta_pressure"] = result["of_cumulative_delta"].diff().fillna(0.0).clip(-3.0, 3.0)
    result["of_buy_imbalance"] = _safe_ratio(buy_volume, rolling_volume).fillna(0.0).clip(0.0, 1.0)
    result["of_sell_imbalance"] = _safe_ratio(sell_volume, rolling_volume).fillna(0.0).clip(0.0, 1.0)
    result["of_imbalance"] = _safe_ratio(buy_volume - sell_volume, buy_volume + sell_volume).fillna(0.0).clip(-1.0, 1.0)
    result["of_tick_intensity"] = _safe_ratio(volume, volume.rolling(window, min_periods=8).mean()).fillna(1.0).clip(0.0, 8.0)
    return result


def build_market_book_features(book: pd.DataFrame) -> dict[str, float]:
    """Summarize MT5 market book rows into imbalance/depth metrics."""
    if book.empty:
        return {
            "book_bid_depth": 0.0,
            "book_ask_depth": 0.0,
            "book_imbalance": 0.0,
            "book_weighted_mid": 0.0,
        }

    frame = book.copy()
    prices = pd.to_numeric(frame.get("price", 0.0), errors="coerce").fillna(0.0)
    volumes = pd.to_numeric(frame.get("volume_dbl", frame.get("volume", 0.0)), errors="coerce").fillna(0.0).abs()
    types = pd.to_numeric(frame.get("type", 0), errors="coerce").fillna(0).astype(int)
    bid_mask = types == 2
    ask_mask = types == 1
    bid_depth = float(volumes.where(bid_mask, 0.0).sum())
    ask_depth = float(volumes.where(ask_mask, 0.0).sum())
    total_depth = bid_depth + ask_depth
    weighted_mid = float((prices * volumes).sum() / total_depth) if total_depth > 0 else 0.0
    imbalance = (bid_depth - ask_depth) / total_depth if total_depth > 0 else 0.0
    return {
        "book_bid_depth": bid_depth,
        "book_ask_depth": ask_depth,
        "book_imbalance": float(np.clip(imbalance, -1.0, 1.0)),
        "book_weighted_mid": weighted_mid,
    }
