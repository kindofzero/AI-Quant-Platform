from __future__ import annotations

import numpy as np
import pandas as pd


def _true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["close"].shift(1)
    tr_components = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    )
    return tr_components.max(axis=1)


def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gains = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    losses = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gains / losses.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _zscore(series: pd.Series, window: int = 50) -> pd.Series:
    rolling_mean = series.rolling(window).mean()
    rolling_std = series.rolling(window).std()
    return (series - rolling_mean) / rolling_std.replace(0, np.nan)


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    frame = df.copy()
    frame["return_1"] = frame["close"].pct_change()
    frame["return_3"] = frame["close"].pct_change(3)
    frame["log_return"] = np.log(frame["close"]).diff()
    frame["ema_fast"] = frame["close"].ewm(span=20, adjust=False).mean()
    frame["ema_slow"] = frame["close"].ewm(span=50, adjust=False).mean()
    frame["ema_diff"] = frame["ema_fast"] - frame["ema_slow"]
    frame["atr"] = _true_range(frame).rolling(14).mean()
    frame["rsi"] = _rsi(frame["close"], 14)
    frame["zscore_50"] = _zscore(frame["close"], 50)
    frame["volatility_20"] = frame["return_1"].rolling(20).std() * np.sqrt(20)
    frame["rolling_high_20"] = frame["high"].rolling(20).max().shift(1)
    frame["rolling_low_20"] = frame["low"].rolling(20).min().shift(1)
    frame["range_position"] = (
        (frame["close"] - frame["rolling_low_20"])
        / (frame["rolling_high_20"] - frame["rolling_low_20"]).replace(0, np.nan)
    )
    frame["trend_strength"] = frame["ema_diff"] / frame["atr"].replace(0, np.nan)
    return frame


def momentum_signals(df: pd.DataFrame) -> pd.DataFrame:
    frame = df.copy()
    buy = (
        (frame["ema_fast"] > frame["ema_slow"])
        & (frame["close"] > frame["rolling_high_20"])
        & (frame["rsi"] > 55)
    )
    sell = (
        (frame["ema_fast"] < frame["ema_slow"])
        & (frame["close"] < frame["rolling_low_20"])
        & (frame["rsi"] < 45)
    )
    frame["momentum_signal"] = np.select([buy, sell], [1, -1], default=0)
    frame["momentum_score"] = np.tanh(frame["trend_strength"].fillna(0))
    return frame


def mean_reversion_signals(df: pd.DataFrame) -> pd.DataFrame:
    frame = df.copy()
    buy = (frame["zscore_50"] < -1.6) & (frame["rsi"] < 35)
    sell = (frame["zscore_50"] > 1.6) & (frame["rsi"] > 65)
    frame["mean_reversion_signal"] = np.select([buy, sell], [1, -1], default=0)
    frame["mean_reversion_score"] = (-frame["zscore_50"]).clip(-3, 3) / 3.0
    return frame
