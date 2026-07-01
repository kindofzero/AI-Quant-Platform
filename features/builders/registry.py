from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from features.cowan import COWAN_FEATURE_COLUMNS, build_cowan_features
from features.gann.cycles import CYCLE_FEATURE_COLUMNS, build_cycle_features
from features.scalper import SCALPER_FEATURE_COLUMNS, build_scalper_features
from features.rm_structure import RM_STRUCTURE_COLUMNS, build_rm_structure_features
from features.pairs_spread import PAIRS_SPREAD_COLUMNS, PairsSpreadAnalyzer
from strategies import _rsi, _true_range, _zscore


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return (numerator / denominator.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan)


def _numeric(frame: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column in frame.columns:
        return pd.to_numeric(frame[column], errors="coerce").astype(float)
    return pd.Series(default, index=frame.index, dtype=float)


def _numeric_any(frame: pd.DataFrame, columns: tuple[str, ...], default: float = 0.0) -> pd.Series:
    for column in columns:
        if column in frame.columns:
            return pd.to_numeric(frame[column], errors="coerce").astype(float)
    return pd.Series(default, index=frame.index, dtype=float)


def _rolling_entropy(series: pd.Series, window: int = 64) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    min_periods = max(16, window // 3)
    rolling_std = clean.rolling(window, min_periods=min_periods).std()
    rolling_abs = clean.abs().rolling(window, min_periods=min_periods).mean()
    dispersion = _safe_ratio(rolling_std, rolling_abs + 1e-12)
    return (1.0 - np.exp(-dispersion)).clip(0.0, 1.0)


def _rolling_hurst(series: pd.Series, window: int = 96) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    min_periods = max(32, window // 2)
    lag = max(8, min(16, window // 6))
    one_step_scale = clean.diff().rolling(window, min_periods=min_periods).std()
    lagged_scale = clean.diff(lag).rolling(window, min_periods=min_periods).std()
    hurst = np.log(_safe_ratio(lagged_scale, one_step_scale).replace(0.0, np.nan)) / np.log(float(lag))
    return hurst.clip(0.0, 1.5)


def _rolling_katz_fractal_dimension(series: pd.Series, window: int = 64) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    min_periods = max(16, window // 3)
    path_length = clean.diff().abs().rolling(window, min_periods=min_periods).sum()
    diameter = clean.rolling(window, min_periods=min_periods).max() - clean.rolling(window, min_periods=min_periods).min()
    ratio = _safe_ratio(diameter, path_length).replace(0.0, np.nan)
    dimension = np.log10(float(window)) / (np.log10(float(window)) + np.log10(ratio))
    return dimension.clip(1.0, 2.0)


def _cycle_strength(series: pd.Series, period: int, window: int = 128) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    min_periods = max(period + 8, window // 2)
    return clean.rolling(window, min_periods=min_periods).corr(clean.shift(period)).clip(-1.0, 1.0)


def _rolling_range_position(close: pd.Series, low: pd.Series, high: pd.Series, window: int) -> pd.Series:
    rolling_high = high.rolling(window).max().shift(1)
    rolling_low = low.rolling(window).min().shift(1)
    return _safe_ratio(close - rolling_low, rolling_high - rolling_low)


def _stochastic_k(df: pd.DataFrame, window: int) -> pd.Series:
    rolling_high = df["high"].rolling(window).max()
    rolling_low = df["low"].rolling(window).min()
    return 100.0 * _safe_ratio(df["close"] - rolling_low, rolling_high - rolling_low)


def _williams_r(df: pd.DataFrame, window: int) -> pd.Series:
    rolling_high = df["high"].rolling(window).max()
    rolling_low = df["low"].rolling(window).min()
    return -100.0 * _safe_ratio(rolling_high - df["close"], rolling_high - rolling_low)


def _roc(series: pd.Series, period: int) -> pd.Series:
    return series.pct_change(period)


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _tanh(series: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    return np.tanh(series)


def _macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[pd.Series, pd.Series, pd.Series]:
    macd_line = _ema(series, fast) - _ema(series, slow)
    signal_line = _ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def _bollinger(series: pd.Series, window: int = 20, num_std: float = 2.0) -> tuple[pd.Series, pd.Series, pd.Series]:
    mid = series.rolling(window).mean()
    std = series.rolling(window).std()
    upper = mid + num_std * std
    lower = mid - num_std * std
    return upper, mid, lower


def _adx(df: pd.DataFrame, window: int = 14) -> tuple[pd.Series, pd.Series, pd.Series]:
    up_move = df["high"].diff()
    down_move = -df["low"].diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    tr = _true_range(df)
    atr = tr.rolling(window).mean()
    plus_di = 100.0 * pd.Series(plus_dm, index=df.index).rolling(window).mean() / atr.replace(0, np.nan)
    minus_di = 100.0 * pd.Series(minus_dm, index=df.index).rolling(window).mean() / atr.replace(0, np.nan)
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.rolling(window).mean()
    return adx, plus_di, minus_di


def _cci(df: pd.DataFrame, window: int = 20) -> pd.Series:
    typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
    sma = typical_price.rolling(window).mean()
    mad = (typical_price - sma).abs().rolling(window).mean()
    return (typical_price - sma) / (0.015 * mad.replace(0, np.nan))


def _mfi(df: pd.DataFrame, window: int = 14) -> pd.Series:
    typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
    raw_money_flow = typical_price * df["volume"].astype(float)
    direction = typical_price.diff()
    positive = raw_money_flow.where(direction > 0, 0.0)
    negative = raw_money_flow.where(direction < 0, 0.0).abs()
    positive_sum = positive.rolling(window).sum()
    negative_sum = negative.rolling(window).sum()
    money_ratio = positive_sum / negative_sum.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + money_ratio))


def _obv(df: pd.DataFrame) -> pd.Series:
    direction = np.sign(df["close"].diff()).fillna(0.0)
    return (direction * df["volume"].astype(float)).fillna(0.0).cumsum()


def _session_hour_flags(index: pd.Index) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    ts = pd.DatetimeIndex(index)
    hours = pd.Series(ts.hour, index=index, dtype=float)
    asia = ((hours >= 0) & (hours < 8)).astype(float)
    europe = ((hours >= 7) & (hours < 16)).astype(float)
    us = ((hours >= 13) & (hours < 22)).astype(float)
    overlap = ((hours >= 13) & (hours < 16)).astype(float)
    return asia, europe, us, overlap


def _minutes_to_daily_event(index: pd.Index, event_minute: int) -> pd.Series:
    ts = pd.DatetimeIndex(index)
    current = pd.Series(ts.hour * 60 + ts.minute, index=index, dtype=float)
    forward = (float(event_minute) - current) % 1440.0
    signed = forward.where(forward <= 720.0, forward - 1440.0)
    return signed.astype(float)



def _rm_structure_stack(frame: pd.DataFrame) -> pd.DataFrame:
    return build_rm_structure_features(frame)


def _pairs_spread_stack(frame: pd.DataFrame) -> pd.DataFrame:
    close = pd.to_numeric(frame.get("close"), errors="coerce").astype(float)
    if close.empty:
        for column in PAIRS_SPREAD_COLUMNS:
            frame[column] = 0.0
        return frame
    reference = None
    for column in ("reference_close", "pair_close", "dxy_close", "us100_close", "btc_close", "xau_close"):
        if column in frame.columns:
            reference = pd.to_numeric(frame[column], errors="coerce").astype(float)
            break
    if reference is None or reference.dropna().empty:
        reference = close.rolling(96, min_periods=24).mean().bfill().ffill()
    features = PairsSpreadAnalyzer().compute_pair_features(close, reference)
    for column in PAIRS_SPREAD_COLUMNS:
        frame[column] = pd.to_numeric(features.get(column, 0.0), errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return frame

@dataclass(frozen=True, slots=True)
class FeatureBuilderSpec:
    key: str
    title: str
    description: str
    columns: tuple[str, ...]
    apply: Callable[[pd.DataFrame], pd.DataFrame]


def _identity(frame: pd.DataFrame) -> pd.DataFrame:
    return frame


def _return_stack(frame: pd.DataFrame) -> pd.DataFrame:
    frame["return_2"] = frame["close"].pct_change(2)
    frame["return_5"] = frame["close"].pct_change(5)
    frame["return_8"] = frame["close"].pct_change(8)
    frame["return_13"] = frame["close"].pct_change(13)
    frame["return_21"] = frame["close"].pct_change(21)
    frame["log_return_3"] = np.log(frame["close"]).diff(3)
    frame["log_return_5"] = np.log(frame["close"]).diff(5)
    return frame


def _ema_trend_stack(frame: pd.DataFrame) -> pd.DataFrame:
    frame["ema_5"] = frame["close"].ewm(span=5, adjust=False).mean()
    frame["ema_8"] = frame["close"].ewm(span=8, adjust=False).mean()
    frame["ema_13"] = frame["close"].ewm(span=13, adjust=False).mean()
    frame["ema_21"] = frame["close"].ewm(span=21, adjust=False).mean()
    frame["ema_34"] = frame["close"].ewm(span=34, adjust=False).mean()
    frame["ema_55"] = frame["close"].ewm(span=55, adjust=False).mean()
    frame["ema_spread_5_13"] = frame["ema_5"] - frame["ema_13"]
    frame["ema_spread_8_21"] = frame["ema_8"] - frame["ema_21"]
    frame["ema_spread_13_34"] = frame["ema_13"] - frame["ema_34"]
    frame["ema_spread_21_55"] = frame["ema_21"] - frame["ema_55"]
    frame["ema_ratio_5_21"] = _safe_ratio(frame["ema_5"], frame["ema_21"]) - 1.0
    frame["ema_ratio_13_55"] = _safe_ratio(frame["ema_13"], frame["ema_55"]) - 1.0
    frame["close_to_ema_21"] = _safe_ratio(frame["close"] - frame["ema_21"], frame["atr"])
    frame["close_to_ema_55"] = _safe_ratio(frame["close"] - frame["ema_55"], frame["atr"])
    return frame


def _sma_context(frame: pd.DataFrame) -> pd.DataFrame:
    frame["sma_10"] = frame["close"].rolling(10).mean()
    frame["sma_20"] = frame["close"].rolling(20).mean()
    frame["sma_50"] = frame["close"].rolling(50).mean()
    frame["sma_100"] = frame["close"].rolling(100).mean()
    frame["sma_ratio_10_50"] = _safe_ratio(frame["sma_10"], frame["sma_50"]) - 1.0
    frame["sma_ratio_20_100"] = _safe_ratio(frame["sma_20"], frame["sma_100"]) - 1.0
    frame["trend_strength_21"] = _safe_ratio(frame["close"] - frame["ema_21"], frame["atr"])
    frame["trend_strength_55"] = _safe_ratio(frame["close"] - frame["ema_55"], frame["atr"])
    return frame


def _volatility_atr_stack(frame: pd.DataFrame) -> pd.DataFrame:
    true_range = _true_range(frame)
    frame["atr_28"] = true_range.rolling(28).mean()
    frame["atr_ratio_14"] = _safe_ratio(frame["atr"], frame["close"])
    frame["atr_ratio_28"] = _safe_ratio(frame["atr_28"], frame["close"])
    frame["volatility_5"] = frame["return_1"].rolling(5).std() * np.sqrt(5)
    frame["volatility_10"] = frame["return_1"].rolling(10).std() * np.sqrt(10)
    frame["volatility_50"] = frame["return_1"].rolling(50).std() * np.sqrt(50)
    frame["true_range_norm"] = _safe_ratio(true_range, frame["close"])
    return frame


def _oscillator_stack(frame: pd.DataFrame) -> pd.DataFrame:
    frame["rsi_7"] = _rsi(frame["close"], 7)
    frame["rsi_21"] = _rsi(frame["close"], 21)
    frame["zscore_10"] = _zscore(frame["close"], 10)
    frame["zscore_20"] = _zscore(frame["close"], 20)
    frame["zscore_100"] = _zscore(frame["close"], 100)
    frame["roc_5"] = _roc(frame["close"], 5)
    frame["roc_10"] = _roc(frame["close"], 10)
    frame["roc_20"] = _roc(frame["close"], 20)
    frame["stoch_k_14"] = _stochastic_k(frame, 14)
    frame["stoch_d_3"] = frame["stoch_k_14"].rolling(3).mean()
    frame["williams_r_14"] = _williams_r(frame, 14)
    return frame


def _range_breakout_stack(frame: pd.DataFrame) -> pd.DataFrame:
    frame["range_position_10"] = _rolling_range_position(frame["close"], frame["low"], frame["high"], 10)
    frame["range_position_20"] = _rolling_range_position(frame["close"], frame["low"], frame["high"], 20)
    frame["range_position_50"] = _rolling_range_position(frame["close"], frame["low"], frame["high"], 50)
    frame["breakout_distance_high_20"] = _safe_ratio(frame["close"] - frame["rolling_high_20"], frame["atr"])
    frame["breakout_distance_low_20"] = _safe_ratio(frame["close"] - frame["rolling_low_20"], frame["atr"])
    return frame


def _candle_volume_stack(frame: pd.DataFrame) -> pd.DataFrame:
    candle_range = (frame["high"] - frame["low"]).replace(0, np.nan)
    body = frame["close"] - frame["open"]
    frame["body_ratio"] = body / candle_range
    frame["upper_wick_ratio"] = (frame["high"] - np.maximum(frame["open"], frame["close"])) / candle_range
    frame["lower_wick_ratio"] = (np.minimum(frame["open"], frame["close"]) - frame["low"]) / candle_range
    frame["volume_zscore_20"] = _zscore(frame["volume"].astype(float), 20)
    frame["volume_roc_5"] = _roc(frame["volume"].astype(float), 5)
    return frame


def _distribution_stack(frame: pd.DataFrame) -> pd.DataFrame:
    frame["rolling_skew_20"] = frame["return_1"].rolling(20).skew()
    frame["rolling_kurt_20"] = frame["return_1"].rolling(20).kurt()
    return frame


def _trend_indicators_stack(frame: pd.DataFrame) -> pd.DataFrame:
    macd_line, macd_signal, macd_hist = _macd(frame["close"])
    adx, plus_di, minus_di = _adx(frame, 14)
    frame["macd_line"] = macd_line
    frame["macd_signal"] = macd_signal
    frame["macd_hist"] = macd_hist
    frame["adx_14"] = adx
    frame["plus_di_14"] = plus_di
    frame["minus_di_14"] = minus_di
    frame["macd_to_atr"] = _safe_ratio(frame["macd_line"], frame["atr"])
    return frame


def _bands_channels_stack(frame: pd.DataFrame) -> pd.DataFrame:
    bb_upper, bb_mid, bb_lower = _bollinger(frame["close"], 20, 2.0)
    donchian_high = frame["high"].rolling(20).max()
    donchian_low = frame["low"].rolling(20).min()
    frame["bb_upper"] = bb_upper
    frame["bb_mid"] = bb_mid
    frame["bb_lower"] = bb_lower
    frame["bb_width"] = _safe_ratio(bb_upper - bb_lower, bb_mid)
    frame["bb_percent_b"] = _safe_ratio(frame["close"] - bb_lower, bb_upper - bb_lower)
    frame["donchian_width_20"] = _safe_ratio(donchian_high - donchian_low, frame["close"])
    frame["donchian_position_20"] = _safe_ratio(frame["close"] - donchian_low, donchian_high - donchian_low)
    return frame


def _money_flow_stack(frame: pd.DataFrame) -> pd.DataFrame:
    frame["mfi_14"] = _mfi(frame, 14)
    frame["obv"] = _obv(frame)
    frame["obv_roc_10"] = _roc(frame["obv"], 10)
    frame["cci_20"] = _cci(frame, 20)
    return frame


def _calendar_session_stack(frame: pd.DataFrame) -> pd.DataFrame:
    index = pd.DatetimeIndex(frame.index)
    day_of_week = pd.Series(index.dayofweek, index=frame.index, dtype=float)
    hour = pd.Series(index.hour, index=frame.index, dtype=float)
    minute = pd.Series(index.minute, index=frame.index, dtype=float)
    month = pd.Series(index.month, index=frame.index, dtype=float)
    week_of_year = pd.Series(index.isocalendar().week.astype(int), index=frame.index, dtype=float)
    # Trading session windows (UTC hours)
    session_asia = ((hour >= 0) & (hour < 9)).astype(float)
    session_europe = ((hour >= 7) & (hour < 16)).astype(float)
    session_us = ((hour >= 13) & (hour < 22)).astype(float)
    session_overlap = (session_europe * session_us).clip(0.0, 1.0)
    calendar_features = pd.DataFrame(
        {
            "day_of_week": day_of_week,
            "day_of_week_sin": np.sin(2 * np.pi * day_of_week / 7.0),
            "day_of_week_cos": np.cos(2 * np.pi * day_of_week / 7.0),
            "hour": hour,
            "hour_sin": np.sin(2 * np.pi * hour / 24.0),
            "hour_cos": np.cos(2 * np.pi * hour / 24.0),
            "minute_sin": np.sin(2 * np.pi * minute / 60.0),
            "minute_cos": np.cos(2 * np.pi * minute / 60.0),
            "month_sin": np.sin(2 * np.pi * (month - 1) / 12.0),
            "month_cos": np.cos(2 * np.pi * (month - 1) / 12.0),
            "week_of_year_sin": np.sin(2 * np.pi * week_of_year / 52.0),
            "week_of_year_cos": np.cos(2 * np.pi * week_of_year / 52.0),
            "session_asia": session_asia,
            "session_europe": session_europe,
            "session_us": session_us,
            "session_overlap": session_overlap,
        },
        index=frame.index,
    )
    return pd.concat([frame, calendar_features], axis=1)


def _microstructure_stack(frame: pd.DataFrame) -> pd.DataFrame:
    vwap_bar = (frame["high"] + frame["low"] + frame["close"]) / 3.0
    micro_features = pd.DataFrame(
        {
            "gap_open_close": _safe_ratio(frame["open"] - frame["close"].shift(1), frame["close"].shift(1)),
            "hl_spread_norm": _safe_ratio(frame["high"] - frame["low"], frame["close"]),
            "co_spread_norm": _safe_ratio((frame["close"] - frame["open"]).abs(), frame["close"]),
            "vwap_bar": vwap_bar,
            "close_to_vwap_bar": _safe_ratio(frame["close"] - vwap_bar, frame["atr"]),
        },
        index=frame.index,
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return pd.concat([frame, micro_features], axis=1)


def _advanced_microstructure_vol_stack(frame: pd.DataFrame) -> pd.DataFrame:
    """Advanced OHLC realized-volatility estimators and liquidity/toxicity
    microstructure features (Parkinson, Garman-Klass, Rogers-Satchell,
    Yang-Zhang, Kyle lambda, Amihud illiquidity, VPIN via bulk volume
    classification). All measures are causal (rolling, no look-ahead)."""
    open_ = pd.to_numeric(frame["open"], errors="coerce").astype(float)
    high = pd.to_numeric(frame["high"], errors="coerce").astype(float)
    low = pd.to_numeric(frame["low"], errors="coerce").astype(float)
    close = pd.to_numeric(frame["close"], errors="coerce").astype(float)
    volume = pd.to_numeric(frame["volume"], errors="coerce").astype(float)
    atr = pd.to_numeric(frame.get("atr"), errors="coerce").astype(float)
    prev_close = close.shift(1)

    log_hl = np.log(_safe_ratio(high, low))
    log_co = np.log(_safe_ratio(close, open_))
    log_ho = np.log(_safe_ratio(high, open_))
    log_lo = np.log(_safe_ratio(low, open_))
    log_hc = np.log(_safe_ratio(high, close))
    log_lc = np.log(_safe_ratio(low, close))
    log_oc_prev = np.log(_safe_ratio(open_, prev_close))
    log_ret = np.log(_safe_ratio(close, prev_close))

    # Parkinson realized volatility (high-low range based)
    park_term = (1.0 / (4.0 * np.log(2.0))) * (log_hl ** 2)
    rv_parkinson_14 = np.sqrt(park_term.rolling(14, min_periods=7).mean().clip(lower=0.0))
    rv_parkinson_50 = np.sqrt(park_term.rolling(50, min_periods=20).mean().clip(lower=0.0))

    # Garman-Klass realized volatility
    gk_term = 0.5 * (log_hl ** 2) - (2.0 * np.log(2.0) - 1.0) * (log_co ** 2)
    rv_garman_klass_14 = np.sqrt(gk_term.rolling(14, min_periods=7).mean().clip(lower=0.0))
    rv_garman_klass_50 = np.sqrt(gk_term.rolling(50, min_periods=20).mean().clip(lower=0.0))

    # Rogers-Satchell (drift-independent)
    rs_term = log_ho * log_hc + log_lo * log_lc
    rv_rogers_satchell_14 = np.sqrt(rs_term.rolling(14, min_periods=7).mean().clip(lower=0.0))

    # Yang-Zhang (overnight + open-close + Rogers-Satchell)
    n_yz = 30
    mp_yz = 12
    overnight_var = log_oc_prev.rolling(n_yz, min_periods=mp_yz).var()
    openclose_var = log_co.rolling(n_yz, min_periods=mp_yz).var()
    rs_var = rs_term.rolling(n_yz, min_periods=mp_yz).mean()
    k_yz = 0.34 / (1.34 + (n_yz + 1) / (n_yz - 1))
    yz_var = overnight_var + k_yz * openclose_var + (1.0 - k_yz) * rs_var
    rv_yang_zhang_30 = np.sqrt(yz_var.clip(lower=0.0))

    # GK volatility relative to ATR (volatility regime context)
    gk_atr_ratio = _safe_ratio(rv_garman_klass_14 * close, atr)

    # Kyle lambda: rolling price-impact slope cov(dP, signed_vol)/var(signed_vol)
    dprice = close.diff()
    signed_vol = np.sign(log_ret).fillna(0.0) * volume
    cov20 = dprice.rolling(20, min_periods=10).cov(signed_vol)
    var20 = signed_vol.rolling(20, min_periods=10).var()
    kyle_lambda_20 = _safe_ratio(cov20, var20)
    cov50 = dprice.rolling(50, min_periods=20).cov(signed_vol)
    var50 = signed_vol.rolling(50, min_periods=20).var()
    kyle_lambda_50 = _safe_ratio(cov50, var50)

    # Amihud illiquidity: |return| / dollar-volume (scaled), rolling mean
    dollar_vol = (volume * close).replace(0.0, np.nan)
    amihud_raw = _safe_ratio(log_ret.abs(), dollar_vol) * 1e6
    amihud_illiq_20 = amihud_raw.rolling(20, min_periods=10).mean()
    amihud_illiq_50 = amihud_raw.rolling(50, min_periods=20).mean()

    # VPIN via Bulk Volume Classification (logistic approx of normal CDF)
    ret_std = log_ret.rolling(50, min_periods=20).std().replace(0.0, np.nan)
    z = _safe_ratio(log_ret, ret_std)
    buy_frac = 1.0 / (1.0 + np.exp(-1.702 * z))
    buy_vol = volume * buy_frac
    sell_vol = volume * (1.0 - buy_frac)
    order_imbalance_bvc = _safe_ratio(buy_vol - sell_vol, volume.replace(0.0, np.nan))
    vpin_50 = _safe_ratio(
        (buy_vol - sell_vol).abs().rolling(50, min_periods=20).sum(),
        volume.rolling(50, min_periods=20).sum(),
    )

    features = pd.DataFrame(
        {
            "rv_parkinson_14": rv_parkinson_14,
            "rv_parkinson_50": rv_parkinson_50,
            "rv_garman_klass_14": rv_garman_klass_14,
            "rv_garman_klass_50": rv_garman_klass_50,
            "rv_rogers_satchell_14": rv_rogers_satchell_14,
            "rv_yang_zhang_30": rv_yang_zhang_30,
            "gk_atr_ratio": gk_atr_ratio,
            "kyle_lambda_20": kyle_lambda_20,
            "kyle_lambda_50": kyle_lambda_50,
            "amihud_illiq_20": amihud_illiq_20,
            "amihud_illiq_50": amihud_illiq_50,
            "order_imbalance_bvc": order_imbalance_bvc,
            "vpin_50": vpin_50,
        },
        index=frame.index,
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return pd.concat([frame, features], axis=1)


def _smart_money_concepts_stack(frame: pd.DataFrame) -> pd.DataFrame:
    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    open_ = frame["open"].astype(float)
    close = frame["close"].astype(float)
    atr = frame["atr"].replace(0.0, np.nan).astype(float)
    volume = frame["volume"].astype(float)
    rolling_high_20 = high.rolling(20).max().shift(1)
    rolling_low_20 = low.rolling(20).min().shift(1)
    rolling_high_50 = high.rolling(50).max().shift(1)
    rolling_low_50 = low.rolling(50).min().shift(1)
    body = close - open_
    body_atr = _safe_ratio(body.abs(), atr)
    displacement = body_atr.clip(0.0, 8.0)
    bullish_fvg = (low > high.shift(2)).astype(float)
    bearish_fvg = (high < low.shift(2)).astype(float)
    bull_sweep = ((low < rolling_low_20) & (close > rolling_low_20)).astype(float)
    bear_sweep = ((high > rolling_high_20) & (close < rolling_high_20)).astype(float)
    bos_up = (close > rolling_high_20).astype(float)
    bos_down = (close < rolling_low_20).astype(float)
    structure_direction = bos_up.replace(0.0, np.nan).fillna(-bos_down.replace(0.0, np.nan)).ffill().fillna(0.0)
    choch = ((structure_direction != structure_direction.shift(1)) & (structure_direction != 0.0)).astype(float)
    bullish_order_block = ((close.shift(1) < open_.shift(1)) & (displacement > 1.25) & (close > open_)).astype(float)
    bearish_order_block = ((close.shift(1) > open_.shift(1)) & (displacement > 1.25) & (close < open_)).astype(float)
    internal_liquidity = 1.0 - (_safe_ratio(close - low.rolling(10).min(), high.rolling(10).max() - low.rolling(10).min()) - 0.5).abs() * 2.0
    external_liquidity = np.minimum(
        _safe_ratio((rolling_high_50 - close).abs(), atr),
        _safe_ratio((close - rolling_low_50).abs(), atr),
    )
    inducement = ((bull_sweep + bear_sweep) > 0).astype(float) * (1.0 - body_atr.clip(0.0, 1.0))
    mitigation = ((bullish_order_block.shift(1).rolling(12).max().fillna(0.0) > 0) & (low <= open_.shift(1))).astype(float)
    mitigation += ((bearish_order_block.shift(1).rolling(12).max().fillna(0.0) > 0) & (high >= open_.shift(1))).astype(float)
    imbalance = _safe_ratio(body.abs(), (high - low).replace(0.0, np.nan)).clip(0.0, 1.0)
    smc_features = pd.DataFrame(
        {
            "smc_liquidity_sweep_bull": bull_sweep,
            "smc_liquidity_sweep_bear": bear_sweep,
            "smc_bos_up": bos_up,
            "smc_bos_down": bos_down,
            "smc_choch": choch,
            "smc_fvg_bull": bullish_fvg,
            "smc_fvg_bear": bearish_fvg,
            "smc_order_block_bull": bullish_order_block,
            "smc_order_block_bear": bearish_order_block,
            "smc_imbalance": imbalance,
            "smc_displacement": displacement,
            "smc_inducement": inducement.clip(0.0, 1.0),
            "smc_internal_liquidity": internal_liquidity.clip(0.0, 1.0),
            "smc_external_liquidity_atr": external_liquidity.clip(0.0, 20.0),
            "smc_mitigation": mitigation.clip(0.0, 1.0),
            "smc_volume_confirmation": _safe_ratio(volume, volume.rolling(20).mean()).fillna(1.0).clip(0.0, 8.0),
        },
        index=frame.index,
    )
    return pd.concat([frame, smc_features], axis=1)


def _smart_money_flow_cloud_stack(frame: pd.DataFrame) -> pd.DataFrame:
    """BOSWaves Smart Money Flow Cloud converted into non-visual ML features.

    The TradingView script is a chart indicator. Here we keep only causal, numeric
    components: trend baseline, volume-weighted flow, adaptive ATR cloud and
    regime/retest states. No future bars are used.
    """
    close = frame["close"].astype(float)
    open_ = frame["open"].astype(float)
    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    volume = _numeric(frame, "volume", 0.0).clip(lower=0.0)
    atr = _numeric(frame, "atr", 0.0).replace(0.0, np.nan)

    trend_length = 34
    basis_smooth = 3
    flow_window = 24
    flow_smooth = 5
    flow_power = 1.2
    min_mult = 0.9
    max_mult = 2.2

    basis_open_raw = _ema(open_, trend_length)
    basis_close_raw = _ema(close, trend_length)
    basis_open = _ema(basis_open_raw, basis_smooth)
    basis_close = _ema(basis_close_raw, basis_smooth)
    basis = basis_close

    clv = _safe_ratio((close - low) - (high - close), high - low).fillna(0.0).clip(-1.0, 1.0)
    raw_flow = clv * volume
    flow_num = raw_flow.rolling(flow_window, min_periods=max(6, flow_window // 3)).sum()
    flow_den = raw_flow.abs().rolling(flow_window, min_periods=max(6, flow_window // 3)).sum()
    flow = _safe_ratio(flow_num, flow_den).fillna(0.0).clip(-1.0, 1.0)
    flow_smoothed = _ema(flow, flow_smooth).clip(-1.0, 1.0)
    flow_strength = flow_smoothed.abs().pow(flow_power).clip(0.0, 1.0)
    adaptive_mult = min_mult + (max_mult - min_mult) * flow_strength

    upper = basis + atr * adaptive_mult
    lower = basis - atr * adaptive_mult
    long_switch = ((close > upper) & (close.shift(1) <= upper.shift(1))).astype(float)
    short_switch = ((close < lower) & (close.shift(1) >= lower.shift(1))).astype(float)
    regime = long_switch.replace(0.0, np.nan).fillna(-short_switch.replace(0.0, np.nan)).ffill()
    initial_regime = pd.Series(np.where(close >= basis, 1.0, -1.0), index=frame.index, dtype=float)
    regime = regime.fillna(initial_regime)

    up_span = (upper - basis).replace(0.0, np.nan)
    down_span = (basis - lower).replace(0.0, np.nan)
    signed_raw = pd.Series(np.where(regime >= 0.0, _safe_ratio(close - basis, up_span), -_safe_ratio(basis - close, down_span)), index=frame.index)
    trend_strength = _ema(pd.Series(_tanh(signed_raw * 1.5), index=frame.index), 3).clip(-1.0, 1.0)
    bull_retest = ((regime >= 0.0) & (low < basis_close)).astype(float)
    bear_retest = ((regime < 0.0) & (high > basis_close)).astype(float)

    features = pd.DataFrame(
        {
            "smf_cloud_basis_atr": _safe_ratio(close - basis, atr).clip(-20.0, 20.0),
            "smf_cloud_width_atr": _safe_ratio((basis_close - basis_open).abs(), atr).clip(0.0, 20.0),
            "smf_flow": flow,
            "smf_flow_smoothed": flow_smoothed,
            "smf_flow_strength": flow_strength,
            "smf_adaptive_mult": adaptive_mult,
            "smf_upper_distance_atr": _safe_ratio(upper - close, atr).clip(-20.0, 20.0),
            "smf_lower_distance_atr": _safe_ratio(close - lower, atr).clip(-20.0, 20.0),
            "smf_regime": regime.clip(-1.0, 1.0),
            "smf_trend_strength": trend_strength,
            "smf_switch_up": long_switch,
            "smf_switch_down": short_switch,
            "smf_retest_bull": bull_retest,
            "smf_retest_bear": bear_retest,
        },
        index=frame.index,
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return pd.concat([frame, features], axis=1)


def _kalman_filter_stack(frame: pd.DataFrame) -> pd.DataFrame:
    """Adaptive one-dimensional Kalman filter features for denoised market state."""
    close = frame["close"].astype(float).replace([np.inf, -np.inf], np.nan).ffill().bfill()
    atr = _numeric(frame, "atr", 0.0).replace(0.0, np.nan)
    if atr.isna().all():
        atr = _true_range(frame).rolling(14, min_periods=3).mean().replace(0.0, np.nan)
    atr = atr.ffill().bfill().fillna(close.abs() * 0.001 + 1e-9)
    measurement_noise = close.diff().abs().rolling(20, min_periods=5).mean().ffill().bfill()
    measurement_noise = measurement_noise.fillna(atr * 0.35).replace(0.0, np.nan)

    values = close.to_numpy(dtype=float)
    atr_values = atr.to_numpy(dtype=float)
    noise_values = measurement_noise.to_numpy(dtype=float)
    filtered = np.empty(len(values), dtype=float)
    gains = np.empty(len(values), dtype=float)
    covariance = max(float(atr_values[0] ** 2), 1e-12)
    state = float(values[0]) if len(values) else 0.0

    for i, value in enumerate(values):
        atr_i = max(float(atr_values[i]), 1e-9)
        noise_i = max(float(noise_values[i]), atr_i * 0.1, 1e-9)
        process_var = max((atr_i * 0.03) ** 2, 1e-12)
        measurement_var = max((noise_i * 0.75) ** 2, 1e-12)
        predicted_covariance = covariance + process_var
        gain = predicted_covariance / (predicted_covariance + measurement_var)
        state = state + gain * (float(value) - state)
        covariance = (1.0 - gain) * predicted_covariance
        filtered[i] = state
        gains[i] = gain

    kalman_price = pd.Series(filtered, index=frame.index)
    kalman_gain = pd.Series(gains, index=frame.index).clip(0.0, 1.0)
    slope = kalman_price.diff().fillna(0.0)
    residual = close - kalman_price
    residual_atr = _safe_ratio(residual, atr).clip(-20.0, 20.0)
    slope_atr = _safe_ratio(slope, atr).clip(-10.0, 10.0)
    noise_ratio = _safe_ratio(residual.abs().rolling(20, min_periods=5).mean(), atr).clip(0.0, 20.0)
    trend_state = pd.Series(
        np.select(
            [slope_atr > 0.05, slope_atr < -0.05],
            [1.0, -1.0],
            default=0.0,
        ),
        index=frame.index,
        dtype=float,
    )
    smoothness = (1.0 - noise_ratio / 5.0).clip(0.0, 1.0)

    features = pd.DataFrame(
        {
            "kalman_price_atr": _safe_ratio(kalman_price - close, atr).clip(-20.0, 20.0),
            "kalman_slope": slope,
            "kalman_slope_atr": slope_atr,
            "kalman_residual": residual,
            "kalman_residual_atr": residual_atr,
            "kalman_gain": kalman_gain,
            "kalman_noise_ratio": noise_ratio,
            "kalman_smoothness": smoothness,
            "kalman_trend_state": trend_state,
            "kalman_trend_confidence": (slope_atr.abs() * smoothness).clip(0.0, 5.0),
        },
        index=frame.index,
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return pd.concat([frame, features], axis=1)


def _frama_channel_stack(frame: pd.DataFrame) -> pd.DataFrame:
    """Fractal Adaptive Moving Average channel features from FRAMA logic.

    Based on the useful non-visual parts of the BigBeluga FRAMA Channel idea:
    fractal dimension -> adaptive alpha -> filtered price -> volatility channel.
    """
    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    close = frame["close"].astype(float)
    volume = _numeric(frame, "volume", 0.0).clip(lower=0.0)
    atr = _numeric(frame, "atr", 0.0).replace(0.0, np.nan)
    source = (high + low) / 2.0

    length = 26
    half = length // 2
    distance = 1.5

    n3 = _safe_ratio(high.rolling(length, min_periods=length).max() - low.rolling(length, min_periods=length).min(), pd.Series(length, index=frame.index))
    n1 = _safe_ratio(high.rolling(half, min_periods=half).max() - low.rolling(half, min_periods=half).min(), pd.Series(half, index=frame.index))
    n2_high = high.shift(half).rolling(half, min_periods=half).max()
    n2_low = low.shift(half).rolling(half, min_periods=half).min()
    n2 = _safe_ratio(n2_high - n2_low, pd.Series(half, index=frame.index))
    valid_dimension = (n1 > 0.0) & (n2 > 0.0) & (n3 > 0.0)
    dimension = pd.Series(np.nan, index=frame.index, dtype=float)
    dimension.loc[valid_dimension] = (np.log(n1.loc[valid_dimension] + n2.loc[valid_dimension]) - np.log(n3.loc[valid_dimension])) / np.log(2.0)
    dimension = dimension.clip(1.0, 2.0).ffill().fillna(1.5)
    alpha = np.exp(-4.6 * (dimension - 1.0))
    alpha = pd.Series(alpha, index=frame.index).clip(0.01, 1.0).fillna(0.5)

    values = source.replace([np.inf, -np.inf], np.nan).ffill().bfill().to_numpy(dtype=float)
    alpha_values = alpha.to_numpy(dtype=float)
    filtered_raw = np.empty(len(values), dtype=float)
    state = float(values[0]) if len(values) else 0.0
    for i, value in enumerate(values):
        a = float(alpha_values[i])
        state = value if i == 0 else a * value + (1.0 - a) * state
        filtered_raw[i] = state
    frama_raw = pd.Series(filtered_raw, index=frame.index)
    frama_input = frama_raw.where(pd.Series(np.arange(len(frame)), index=frame.index) >= length + 1, source)
    frama = frama_input.rolling(5, min_periods=1).mean()

    volatility = (high - low).rolling(200, min_periods=20).mean()
    fallback_volatility = _true_range(frame).rolling(26, min_periods=5).mean()
    volatility = volatility.fillna(fallback_volatility).replace(0.0, np.nan)
    upper = frama + volatility * distance
    lower = frama - volatility * distance
    hlc3 = (high + low + close) / 3.0
    breakout_up = ((hlc3 > upper) & (hlc3.shift(1) <= upper.shift(1))).astype(float)
    breakout_down = ((hlc3 < lower) & (hlc3.shift(1) >= lower.shift(1))).astype(float)
    regime = breakout_up.replace(0.0, np.nan).fillna(-breakout_down.replace(0.0, np.nan)).ffill()
    regime = regime.fillna(pd.Series(np.where(close >= frama, 1.0, -1.0), index=frame.index, dtype=float))
    avg_volume_10 = volume.rolling(10, min_periods=3).mean()
    volume_signal = _safe_ratio(avg_volume_10, volume.rolling(50, min_periods=10).mean()).fillna(1.0).clip(0.0, 10.0)
    frama_slope = frama.diff().fillna(0.0)
    channel_width = (upper - lower).replace(0.0, np.nan)

    features = pd.DataFrame(
        {
            "frama_price_atr": _safe_ratio(frama - close, atr).clip(-20.0, 20.0),
            "frama_slope_atr": _safe_ratio(frama_slope, atr).clip(-10.0, 10.0),
            "frama_alpha": alpha,
            "frama_dimension": dimension,
            "frama_channel_width_atr": _safe_ratio(upper - lower, atr).clip(0.0, 50.0),
            "frama_upper_distance_atr": _safe_ratio(upper - close, atr).clip(-20.0, 20.0),
            "frama_lower_distance_atr": _safe_ratio(close - lower, atr).clip(-20.0, 20.0),
            "frama_channel_position": _safe_ratio(close - lower, channel_width).clip(-2.0, 3.0),
            "frama_breakout_up": breakout_up,
            "frama_breakout_down": breakout_down,
            "frama_regime": regime.clip(-1.0, 1.0),
            "frama_volume_signal": volume_signal,
        },
        index=frame.index,
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return pd.concat([frame, features], axis=1)


def _swing_anchored_vwap_stack(frame: pd.DataFrame) -> pd.DataFrame:
    """Dynamic swing-anchored VWAP features.

    Extracted from the useful non-visual logic of Zeiierman's Dynamic Swing
    Anchored VWAP: detect rolling swing extremes, reset VWAP to the active swing
    anchor, and adapt the EWVWAP alpha to volatility.
    """
    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    close = frame["close"].astype(float)
    volume = _numeric(frame, "volume", 0.0).clip(lower=1.0)
    atr = _numeric(frame, "atr", 0.0).replace(0.0, np.nan)
    if atr.isna().all():
        atr = _true_range(frame).rolling(14, min_periods=3).mean().replace(0.0, np.nan)
    atr = atr.ffill().bfill().fillna((high - low).replace(0.0, np.nan).median()).fillna(1.0)
    hlc3 = (high + low + close) / 3.0

    swing_period = 50
    base_apt = 20.0
    vol_bias = 1.5
    positions = pd.Series(np.arange(len(frame), dtype=float), index=frame.index)
    swing_high_event = (high >= high.rolling(swing_period, min_periods=max(10, swing_period // 3)).max()).astype(float)
    swing_low_event = (low <= low.rolling(swing_period, min_periods=max(10, swing_period // 3)).min()).astype(float)
    last_high_pos = positions.where(swing_high_event > 0.0).ffill().fillna(0.0)
    last_low_pos = positions.where(swing_low_event > 0.0).ffill().fillna(0.0)
    direction = pd.Series(np.where(last_high_pos > last_low_pos, 1.0, -1.0), index=frame.index, dtype=float)
    flip = (direction != direction.shift(1)).astype(float).fillna(0.0)

    atr_50 = _true_range(frame).rolling(50, min_periods=10).mean().replace(0.0, np.nan)
    atr_avg = atr_50.ewm(alpha=1.0 / 50.0, adjust=False).mean()
    vol_ratio = _safe_ratio(atr_50, atr_avg).replace([np.inf, -np.inf], np.nan).fillna(1.0).clip(0.25, 4.0)
    apt = (base_apt / vol_ratio.pow(vol_bias)).clip(5.0, 300.0).round()
    alpha = (1.0 - np.exp(-np.log(2.0) / apt.clip(lower=1.0))).clip(0.001, 0.5)

    prices = hlc3.replace([np.inf, -np.inf], np.nan).ffill().bfill().to_numpy(dtype=float)
    vols = volume.replace([np.inf, -np.inf], np.nan).ffill().bfill().to_numpy(dtype=float)
    alpha_values = alpha.to_numpy(dtype=float)
    dir_values = direction.to_numpy(dtype=float)
    last_high_values = last_high_pos.to_numpy(dtype=float)
    last_low_values = last_low_pos.to_numpy(dtype=float)

    vwap_values = np.empty(len(frame), dtype=float)
    anchor_age_values = np.empty(len(frame), dtype=float)
    anchor_price_values = np.empty(len(frame), dtype=float)
    p_state = prices[0] * vols[0] if len(frame) else 0.0
    v_state = vols[0] if len(frame) else 1.0
    prev_dir = dir_values[0] if len(frame) else 0.0

    for i in range(len(frame)):
        anchor_idx = int(last_low_values[i] if dir_values[i] > 0.0 else last_high_values[i])
        anchor_idx = max(0, min(anchor_idx, i))
        if i == 0 or dir_values[i] != prev_dir:
            p_state = prices[anchor_idx] * vols[anchor_idx]
            v_state = vols[anchor_idx]
            for j in range(anchor_idx + 1, i + 1):
                a = float(alpha_values[j])
                p_state = (1.0 - a) * p_state + a * prices[j] * vols[j]
                v_state = (1.0 - a) * v_state + a * vols[j]
        else:
            a = float(alpha_values[i])
            p_state = (1.0 - a) * p_state + a * prices[i] * vols[i]
            v_state = (1.0 - a) * v_state + a * vols[i]
        vwap_values[i] = p_state / max(v_state, 1e-12)
        anchor_age_values[i] = float(i - anchor_idx)
        anchor_price_values[i] = prices[anchor_idx]
        prev_dir = dir_values[i]

    anchored_vwap = pd.Series(vwap_values, index=frame.index)
    anchor_age = pd.Series(anchor_age_values, index=frame.index)
    anchor_price = pd.Series(anchor_price_values, index=frame.index)
    distance_atr = _safe_ratio(close - anchored_vwap, atr).clip(-20.0, 20.0)
    slope_atr = _safe_ratio(anchored_vwap.diff().fillna(0.0), atr).clip(-10.0, 10.0)
    residual_z = _zscore((close - anchored_vwap).fillna(0.0), 50).clip(-8.0, 8.0)
    anchor_distance_atr = _safe_ratio(close - anchor_price, atr).clip(-50.0, 50.0)
    pressure = (np.sign(distance_atr.fillna(0.0)) * distance_atr.abs().clip(0.0, 5.0) * vol_ratio.clip(0.5, 2.0)).clip(-10.0, 10.0)

    features = pd.DataFrame(
        {
            "swing_vwap_distance_atr": distance_atr,
            "swing_vwap_slope_atr": slope_atr,
            "swing_vwap_residual_z_50": residual_z,
            "swing_vwap_dir": direction.clip(-1.0, 1.0),
            "swing_vwap_flip": flip,
            "swing_vwap_anchor_age": anchor_age.clip(0.0, 5000.0),
            "swing_vwap_anchor_distance_atr": anchor_distance_atr,
            "swing_vwap_alpha": alpha,
            "swing_vwap_apt": apt,
            "swing_vwap_vol_ratio": vol_ratio,
            "swing_vwap_above": (close > anchored_vwap).astype(float),
            "swing_vwap_pressure": pressure,
        },
        index=frame.index,
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return pd.concat([frame, features], axis=1)


def _gann_cycles_advanced_stack(frame: pd.DataFrame) -> pd.DataFrame:
    close = frame["close"].astype(float).abs().replace(0.0, np.nan)
    atr = frame["atr"].replace(0.0, np.nan).astype(float)
    index = pd.DatetimeIndex(frame.index)
    if index.tz is not None:
        index = index.tz_convert(None)
    days = pd.Series((index - pd.Timestamp("2000-01-01")).total_seconds() / 86400.0, index=frame.index, dtype=float)
    sqrt_price = np.sqrt(close)
    square_phase = (sqrt_price % 2.0) * np.pi
    angle_1x1 = np.degrees(np.arctan(_safe_ratio(close - close.shift(45), atr * 45.0)))
    angle_2x1 = np.degrees(np.arctan(_safe_ratio(close - close.shift(22), atr * 44.0)))
    lunar = 2.0 * np.pi * days / 29.53059
    mercury = 2.0 * np.pi * days / 87.969
    solar = 2.0 * np.pi * days / 365.2422
    cycle_20 = _cycle_strength(close.pct_change().fillna(0.0), 20)
    cycle_40 = _cycle_strength(close.pct_change().fillna(0.0), 40)
    bartels_proxy = pd.concat([cycle_20.abs(), cycle_40.abs()], axis=1).max(axis=1)
    resonance = (
        np.sin(lunar)
        + 0.5 * np.sin(mercury)
        + 0.35 * np.sin(solar)
        + cycle_20.fillna(0.0)
        + cycle_40.fillna(0.0)
    ) / 3.85
    vibration = _safe_ratio(close.pct_change().abs().rolling(9).sum(), close.pct_change().abs().rolling(36).sum()).fillna(0.0)
    gann_features = pd.DataFrame(
        {
            "gann_angle_1x1": angle_1x1 / 90.0,
            "gann_angle_2x1": angle_2x1 / 90.0,
            "gann_square9_sin": np.sin(square_phase),
            "gann_square9_cos": np.cos(square_phase),
            "gann_lunar_cycle_sin": np.sin(lunar),
            "gann_lunar_cycle_cos": np.cos(lunar),
            "gann_planetary_resonance": pd.Series(resonance, index=frame.index).clip(-1.0, 1.0),
            "gann_harmonic_resonance": pd.Series((cycle_20.fillna(0.0) + cycle_40.fillna(0.0)) / 2.0, index=frame.index).clip(-1.0, 1.0),
            "gann_vibration_energy": vibration.clip(0.0, 5.0),
            "gann_bartels_cycle_score": bartels_proxy.clip(0.0, 1.0),
        },
        index=frame.index,
    )
    lov_features = build_cycle_features(frame, prefix="gann_")
    return pd.concat([frame, gann_features, lov_features], axis=1)


def _cowan_school_factor_stack(frame: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([frame, build_cowan_features(frame)], axis=1)


def _statistical_edge_stack(frame: pd.DataFrame) -> pd.DataFrame:
    close = frame["close"].astype(float)
    returns = frame["return_1"].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    variance = returns.rolling(64, min_periods=16).var()
    variance_rank = variance.rolling(256, min_periods=64).rank(pct=True)
    stat_features = pd.DataFrame(
        {
            "stat_hurst_96": _rolling_hurst(close, 96),
            "stat_entropy_64": _rolling_entropy(returns, 64),
            "stat_fractal_dimension_64": _rolling_katz_fractal_dimension(close, 64),
            "stat_skew_64": returns.rolling(64, min_periods=16).skew(),
            "stat_kurtosis_64": returns.rolling(64, min_periods=16).kurt(),
            "stat_variance_regime": variance_rank,
            "stat_tail_risk_64": _safe_ratio(returns.abs().rolling(64, min_periods=16).max(), returns.abs().rolling(64, min_periods=16).mean()).clip(0.0, 20.0),
            "stat_autocorr_20": returns.rolling(80, min_periods=40).corr(returns.shift(20)),
        },
        index=frame.index,
    )
    return pd.concat([frame, stat_features], axis=1)


def _robust_zscore(series: pd.Series, window: int = 96) -> pd.Series:
    median = series.rolling(window, min_periods=max(24, window // 4)).median()
    mad = (series - median).abs().rolling(window, min_periods=max(24, window // 4)).median()
    return _safe_ratio(series - median, mad * 1.4826).replace([np.inf, -np.inf], np.nan)


def _anomaly_inefficiency_stack(frame: pd.DataFrame) -> pd.DataFrame:
    _close = frame["close"].astype(float)
    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    volume = frame["volume"].astype(float)
    returns = frame["return_1"].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    atr = _numeric(frame, "atr", 0.0).replace(0.0, np.nan)
    spread = _numeric(frame, "spread", 0.0).abs()
    range_atr = _safe_ratio(high - low, atr).replace([np.inf, -np.inf], np.nan)
    return_z = _robust_zscore(returns, 96)
    range_z = _robust_zscore(range_atr.fillna(0.0), 96)
    volume_z = _robust_zscore(np.log1p(volume.clip(lower=0.0)), 96)
    spread_z = _robust_zscore(spread, 96)
    sweep_bull = _numeric(frame, "smc_liquidity_sweep_bull", 0.0)
    sweep_bear = _numeric(frame, "smc_liquidity_sweep_bear", 0.0)
    displacement = _numeric(frame, "smc_displacement", 0.0)
    compression = 1.0 - _numeric(frame, "stat_variance_regime", 0.5).clip(0.0, 1.0)
    anomaly_score = (
        return_z.abs().clip(0.0, 6.0)
        + range_z.abs().clip(0.0, 6.0)
        + volume_z.abs().clip(0.0, 6.0) * 0.7
        + spread_z.abs().clip(0.0, 6.0) * 0.4
    ) / 4.0
    reversion_pressure = (
        -np.sign(return_z.fillna(0.0))
        * anomaly_score.fillna(0.0)
        * (sweep_bull + sweep_bear + 0.5).clip(0.0, 1.5)
    ).clip(-3.0, 3.0)
    breakout_pressure = (
        np.sign(returns.rolling(3, min_periods=1).sum().fillna(0.0))
        * (displacement.abs() + range_z.abs().fillna(0.0) * 0.25)
        * (1.0 + compression.fillna(0.5) * 0.5)
    ).clip(-3.0, 3.0)
    direction_bias = (breakout_pressure - reversion_pressure).clip(-4.0, 4.0)
    anomaly_features = pd.DataFrame(
        {
            "anom_return_z_96": return_z.clip(-8.0, 8.0),
            "anom_range_z_96": range_z.clip(-8.0, 8.0),
            "anom_volume_z_96": volume_z.clip(-8.0, 8.0),
            "anom_spread_z_96": spread_z.clip(-8.0, 8.0),
            "anom_score": anomaly_score.clip(0.0, 6.0),
            "anom_direction_bias": direction_bias,
            "anom_reversion_pressure": reversion_pressure,
            "anom_breakout_pressure": breakout_pressure,
        },
        index=frame.index,
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return pd.concat([frame, anomaly_features], axis=1)


def _microstructure_advanced_stack(frame: pd.DataFrame) -> pd.DataFrame:
    close = frame["close"].astype(float)
    volume = frame["volume"].astype(float)
    spread = _numeric(frame, "spread", 0.0).abs()
    price_delta = close.diff().fillna(0.0)
    tick_rule = np.sign(price_delta).replace(0.0, np.nan).ffill().fillna(0.0)
    signed_volume = tick_rule * volume
    volume_sum = volume.rolling(32, min_periods=8).sum()
    bid_pressure = volume.where(tick_rule < 0.0, 0.0).rolling(32, min_periods=8).sum()
    ask_pressure = volume.where(tick_rule > 0.0, 0.0).rolling(32, min_periods=8).sum()
    tick_acceleration = close.diff().diff()
    micro_adv = pd.DataFrame(
        {
            "micro_order_flow_imbalance": _safe_ratio(ask_pressure - bid_pressure, ask_pressure + bid_pressure).fillna(0.0).clip(-1.0, 1.0),
            "micro_bid_pressure": _safe_ratio(bid_pressure, volume_sum).fillna(0.0).clip(0.0, 1.0),
            "micro_ask_pressure": _safe_ratio(ask_pressure, volume_sum).fillna(0.0).clip(0.0, 1.0),
            "micro_volume_delta": _safe_ratio(signed_volume.rolling(32, min_periods=8).sum(), volume_sum).fillna(0.0).clip(-3.0, 3.0),
            "micro_tick_acceleration": _safe_ratio(tick_acceleration, frame["atr"].replace(0.0, np.nan)).fillna(0.0).clip(-5.0, 5.0),
            "micro_spread_pressure": _safe_ratio(spread, spread.rolling(64, min_periods=16).mean()).fillna(1.0).clip(0.0, 8.0),
        },
        index=frame.index,
    )
    return pd.concat([frame, micro_adv], axis=1)


def _alternative_data_context_stack(frame: pd.DataFrame) -> pd.DataFrame:
    close = frame["close"].astype(float)
    dxy = _numeric_any(frame, ("dxy_close", "DXY", "dxy", "dollar_index"), np.nan)
    vix = _numeric_any(frame, ("vix_close", "VIX", "vix"), np.nan)
    bonds = _numeric_any(frame, ("bond_yield_close", "us10y_close", "US10Y", "us10y", "bond_yield"), np.nan)
    alt_features = pd.DataFrame(
        {
            "alt_news_sentiment": _numeric_any(frame, ("news_sentiment_direction", "finbert_direction"), 0.0)
            * _numeric_any(frame, ("news_sentiment_confidence", "finbert_confidence"), 0.0),
            "alt_news_volatility": _numeric_any(frame, ("news_volatility_impact", "finbert_volatility_impact"), 0.0),
            "alt_twitter_sentiment": _numeric_any(frame, ("twitter_sentiment_score", "x_sentiment_score", "X_sentiment_score"), 0.0),
            "alt_reddit_sentiment": _numeric_any(frame, ("reddit_sentiment_score", "reddit_score"), 0.0),
            "alt_macro_calendar_risk": _numeric_any(frame, ("macro_calendar_risk", "macro_event_risk"), 0.0),
            "alt_central_bank_speech_risk": _numeric_any(frame, ("central_bank_speech_risk", "cb_speech_risk"), 0.0),
            "alt_vix_change": vix.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0),
            "alt_bond_yield_change": bonds.diff().replace([np.inf, -np.inf], np.nan).fillna(0.0),
            "alt_dxy_change": dxy.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0),
            "alt_dxy_corr_64": close.pct_change(fill_method=None).rolling(64, min_periods=24).corr(dxy.pct_change(fill_method=None)).fillna(0.0),
            "alt_vix_corr_64": close.pct_change(fill_method=None).rolling(64, min_periods=24).corr(vix.pct_change(fill_method=None)).fillna(0.0),
            "alt_cross_asset_risk": (
                _numeric_any(frame, ("news_volatility_impact", "finbert_volatility_impact"), 0.0).clip(0.0, 1.0)
                + vix.pct_change(fill_method=None).abs().fillna(0.0).clip(0.0, 0.10) * 10.0
                + bonds.diff().abs().fillna(0.0).clip(0.0, 0.10) * 5.0
            ).clip(0.0, 3.0),
        },
        index=frame.index,
    )
    return pd.concat([frame, alt_features], axis=1)


def _institutional_context_stack(frame: pd.DataFrame) -> pd.DataFrame:
    close = frame["close"].astype(float)
    volume = frame["volume"].astype(float).clip(lower=0.0)
    returns = close.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    atr = _numeric(frame, "atr", 0.0).replace(0.0, np.nan)

    dxy = _numeric_any(frame, ("dxy_close", "DXY", "dxy", "dollar_index"), np.nan)
    us10y = _numeric_any(frame, ("us10y_close", "US10Y", "us10y", "bond_yield_close", "bond_yield"), np.nan)
    vix = _numeric_any(frame, ("vix_close", "VIX", "vix"), np.nan)

    dxy_return_20 = dxy.pct_change(20, fill_method=None).replace([np.inf, -np.inf], np.nan)
    us10y_change_20 = us10y.diff(20).replace([np.inf, -np.inf], np.nan)
    vix_return_20 = vix.pct_change(20, fill_method=None).replace([np.inf, -np.inf], np.nan)
    primary_return_20 = close.pct_change(20, fill_method=None).replace([np.inf, -np.inf], np.nan)

    hurst_64 = _rolling_hurst(close, 64)
    hurst_192 = _rolling_hurst(close, 192)
    hurst_balance = ((hurst_64 - 0.5) * 2.0).clip(-1.0, 1.0)

    london_minutes = _minutes_to_daily_event(frame.index, 8 * 60)
    ny_minutes = _minutes_to_daily_event(frame.index, 13 * 60 + 30)
    london_proximity = (1.0 - london_minutes.abs().clip(0.0, 240.0) / 240.0).clip(0.0, 1.0)
    ny_proximity = (1.0 - ny_minutes.abs().clip(0.0, 240.0) / 240.0).clip(0.0, 1.0)
    asia, europe, us, overlap = _session_hour_flags(frame.index)

    price_delta = close.diff().fillna(0.0)
    tick_rule = np.sign(price_delta).replace(0.0, np.nan).ffill().fillna(0.0)
    signed_volume = tick_rule * volume
    buy_volume = volume.where(tick_rule > 0.0, 0.0)
    sell_volume = volume.where(tick_rule < 0.0, 0.0)
    volume_sum_20 = volume.rolling(20, min_periods=5).sum()
    volume_sum_50 = volume.rolling(50, min_periods=12).sum()
    imbalance_20 = _safe_ratio(signed_volume.rolling(20, min_periods=5).sum(), volume_sum_20).fillna(0.0)
    imbalance_50 = _safe_ratio(signed_volume.rolling(50, min_periods=12).sum(), volume_sum_50).fillna(0.0)

    institutional_features = pd.DataFrame(
        {
            "inst_hurst_64": hurst_64,
            "inst_hurst_192": hurst_192,
            "inst_hurst_trend_mode": (hurst_64 > 0.58).astype(float),
            "inst_hurst_mean_reversion_mode": (hurst_64 < 0.45).astype(float),
            "inst_hurst_regime_balance": hurst_balance,
            "inst_minutes_to_london_open": (london_minutes / 720.0).clip(-1.0, 1.0),
            "inst_london_open_proximity": london_proximity,
            "inst_minutes_to_ny_open": (ny_minutes / 720.0).clip(-1.0, 1.0),
            "inst_ny_open_proximity": ny_proximity,
            "inst_london_ny_overlap": overlap,
            "inst_relative_strength_dxy_20": (primary_return_20 - dxy_return_20).fillna(0.0).clip(-0.25, 0.25),
            "inst_relative_strength_us10y_20": (primary_return_20 - us10y_change_20).fillna(0.0).clip(-0.25, 0.25),
            "inst_relative_strength_vix_20": (primary_return_20 - vix_return_20).fillna(0.0).clip(-0.25, 0.25),
            "inst_cross_asset_confirmation": (-dxy_return_20.fillna(0.0) - us10y_change_20.fillna(0.0) - vix_return_20.fillna(0.0)).clip(-1.0, 1.0),
            "inst_volume_imbalance_20": imbalance_20.clip(-1.0, 1.0),
            "inst_volume_imbalance_50": imbalance_50.clip(-1.0, 1.0),
            "inst_volume_delta_accel": (imbalance_20 - imbalance_50).clip(-2.0, 2.0),
            "inst_buy_pressure_20": _safe_ratio(buy_volume.rolling(20, min_periods=5).sum(), volume_sum_20).fillna(0.0).clip(0.0, 1.0),
            "inst_sell_pressure_20": _safe_ratio(sell_volume.rolling(20, min_periods=5).sum(), volume_sum_20).fillna(0.0).clip(0.0, 1.0),
            "inst_session_volatility_pressure": (
                returns.abs().rolling(20, min_periods=5).mean()
                / returns.abs().rolling(96, min_periods=24).mean().replace(0.0, np.nan)
            ).fillna(1.0).clip(0.0, 8.0)
            * (0.5 + 0.25 * europe + 0.25 * us),
            "inst_atr_session_pressure": (_safe_ratio(atr, atr.rolling(96, min_periods=24).mean()).fillna(1.0).clip(0.0, 8.0)),
        },
        index=frame.index,
    ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return pd.concat([frame, institutional_features], axis=1)


def _ai_scalper_edge_stack(frame: pd.DataFrame) -> pd.DataFrame:
    return build_scalper_features(frame)


def get_default_feature_builders() -> list[FeatureBuilderSpec]:
    return [
        FeatureBuilderSpec(
            key="core_market_state",
            title="Core Market State",
            description="Base returns, ATR, RSI, volatility and range context from the stable pipeline.",
            columns=(
                "return_1",
                "return_3",
                "log_return",
                "ema_diff",
                "atr",
                "rsi",
                "zscore_50",
                "volatility_20",
                "range_position",
                "trend_strength",
            ),
            apply=_identity,
        ),
        FeatureBuilderSpec(
            key="rm_structure_stack",
            title="RM Structure",
            description="Lightweight volatility regime, momentum quality, mean-reversion pressure, breakout probability and VWAP distance features.",
            columns=RM_STRUCTURE_COLUMNS,
            apply=_rm_structure_stack,
        ),
        FeatureBuilderSpec(
            key="pairs_spread_stack",
            title="Pairs Spread",
            description="Lightweight pair-spread and correlation proxy features with safe fallback when reference symbols are unavailable.",
            columns=tuple(PAIRS_SPREAD_COLUMNS),
            apply=_pairs_spread_stack,
        ),
        FeatureBuilderSpec(
            key="return_stack",
            title="Return Stack",
            description="Multi-horizon simple and log returns.",
            columns=("return_2", "return_5", "return_8", "return_13", "return_21", "log_return_3", "log_return_5"),
            apply=_return_stack,
        ),
        FeatureBuilderSpec(
            key="ema_trend_stack",
            title="EMA Trend Stack",
            description="Fast and slow EMA spreads, ratios and distance to trend.",
            columns=(
                "ema_spread_5_13",
                "ema_spread_8_21",
                "ema_spread_13_34",
                "ema_spread_21_55",
                "ema_ratio_5_21",
                "ema_ratio_13_55",
                "close_to_ema_21",
                "close_to_ema_55",
            ),
            apply=_ema_trend_stack,
        ),
        FeatureBuilderSpec(
            key="sma_context",
            title="SMA Context",
            description="Longer moving-average ratios and ATR-normalized trend strength.",
            columns=("sma_ratio_10_50", "sma_ratio_20_100", "trend_strength_21", "trend_strength_55"),
            apply=_sma_context,
        ),
        FeatureBuilderSpec(
            key="volatility_atr_stack",
            title="Volatility and ATR",
            description="ATR ratios, true range normalization and multiple volatility windows.",
            columns=("atr_ratio_14", "atr_ratio_28", "volatility_5", "volatility_10", "volatility_50", "true_range_norm"),
            apply=_volatility_atr_stack,
        ),
        FeatureBuilderSpec(
            key="oscillator_stack",
            title="Oscillators",
            description="RSI, z-scores, ROC, stochastic oscillator and Williams %R.",
            columns=(
                "rsi_7",
                "rsi_21",
                "zscore_10",
                "zscore_20",
                "zscore_100",
                "roc_5",
                "roc_10",
                "roc_20",
                "stoch_k_14",
                "stoch_d_3",
                "williams_r_14",
            ),
            apply=_oscillator_stack,
        ),
        FeatureBuilderSpec(
            key="range_breakout_stack",
            title="Range and Breakout",
            description="Range position and breakout distance relative to ATR.",
            columns=("range_position_10", "range_position_20", "range_position_50", "breakout_distance_high_20", "breakout_distance_low_20"),
            apply=_range_breakout_stack,
        ),
        FeatureBuilderSpec(
            key="candle_volume_stack",
            title="Candle and Volume",
            description="Candle structure plus volume momentum and z-score.",
            columns=("body_ratio", "upper_wick_ratio", "lower_wick_ratio", "volume_zscore_20", "volume_roc_5"),
            apply=_candle_volume_stack,
        ),
        FeatureBuilderSpec(
            key="trend_indicators_stack",
            title="Trend Indicators",
            description="MACD family, ADX and directional movement features.",
            columns=("macd_line", "macd_signal", "macd_hist", "adx_14", "plus_di_14", "minus_di_14", "macd_to_atr"),
            apply=_trend_indicators_stack,
        ),
        FeatureBuilderSpec(
            key="bands_channels_stack",
            title="Bands and Channels",
            description="Bollinger and Donchian channel derived context.",
            columns=("bb_width", "bb_percent_b", "donchian_width_20", "donchian_position_20"),
            apply=_bands_channels_stack,
        ),
        FeatureBuilderSpec(
            key="money_flow_stack",
            title="Money Flow",
            description="MFI, OBV, CCI and volume-flow features.",
            columns=("mfi_14", "obv", "obv_roc_10", "cci_20"),
            apply=_money_flow_stack,
        ),
        FeatureBuilderSpec(
            key="calendar_session_stack",
            title="Calendar and Sessions",
            description="Day-of-week, hour, minute and month cyclic encoding plus Asia/Europe/US session flags.",
            columns=(
                "day_of_week",
                "day_of_week_sin",
                "day_of_week_cos",
                "hour",
                "hour_sin",
                "hour_cos",
                "minute_sin",
                "minute_cos",
                "month_sin",
                "month_cos",
                "week_of_year_sin",
                "week_of_year_cos",
                "session_asia",
                "session_europe",
                "session_us",
                "session_overlap",
            ),
            apply=_calendar_session_stack,
        ),
        FeatureBuilderSpec(
            key="distribution_stack",
            title="Return Distribution",
            description="Rolling skewness and kurtosis of 1-bar return.",
            columns=("rolling_skew_20", "rolling_kurt_20"),
            apply=_distribution_stack,
        ),
        FeatureBuilderSpec(
            key="swing_anchored_vwap_stack",
            title="Swing Anchored VWAP",
            description="Dynamic swing-anchored VWAP distance, slope, residual z-score, direction, flip, anchor age and adaptive parameters.",
            columns=(
                "swing_vwap_distance_atr",
                "swing_vwap_slope_atr",
                "swing_vwap_residual_z_50",
                "swing_vwap_dir",
                "swing_vwap_flip",
                "swing_vwap_anchor_age",
                "swing_vwap_anchor_distance_atr",
                "swing_vwap_alpha",
                "swing_vwap_apt",
                "swing_vwap_vol_ratio",
                "swing_vwap_above",
                "swing_vwap_pressure",
            ),
            apply=_swing_anchored_vwap_stack,
        ),
        FeatureBuilderSpec(
            key="kalman_filter_stack",
            title="Kalman Filter",
            description="Adaptive 1-D Kalman filter denoised price features: filtered price, slope, residual, gain, noise ratio, smoothness, trend state and confidence.",
            columns=(
                "kalman_price_atr",
                "kalman_slope",
                "kalman_slope_atr",
                "kalman_residual",
                "kalman_residual_atr",
                "kalman_gain",
                "kalman_noise_ratio",
                "kalman_smoothness",
                "kalman_trend_state",
                "kalman_trend_confidence",
            ),
            apply=_kalman_filter_stack,
        ),
        FeatureBuilderSpec(
            key="microstructure_stack",
            title="Microstructure",
            description="Gap, spread and VWAP-style bar structure features.",
            columns=("gap_open_close", "hl_spread_norm", "co_spread_norm", "close_to_vwap_bar"),
            apply=_microstructure_stack,
        ),
        FeatureBuilderSpec(
            key="advanced_microstructure_vol_stack",
            title="Advanced Microstructure & Volatility",
            description="OHLC realized-volatility estimators (Parkinson, Garman-Klass, Rogers-Satchell, Yang-Zhang) plus Kyle lambda, Amihud illiquidity and VPIN toxicity.",
            columns=(
                "rv_parkinson_14",
                "rv_parkinson_50",
                "rv_garman_klass_14",
                "rv_garman_klass_50",
                "rv_rogers_satchell_14",
                "rv_yang_zhang_30",
                "gk_atr_ratio",
                "kyle_lambda_20",
                "kyle_lambda_50",
                "amihud_illiq_20",
                "amihud_illiq_50",
                "order_imbalance_bvc",
                "vpin_50",
            ),
            apply=_advanced_microstructure_vol_stack,
        ),
        FeatureBuilderSpec(
            key="smart_money_concepts_stack",
            title="Smart Money Concepts",
            description="Liquidity sweeps, BOS/CHOCH, FVG, order blocks, imbalance, inducement and mitigation context.",
            columns=(
                "smc_liquidity_sweep_bull",
                "smc_liquidity_sweep_bear",
                "smc_bos_up",
                "smc_bos_down",
                "smc_choch",
                "smc_fvg_bull",
                "smc_fvg_bear",
                "smc_order_block_bull",
                "smc_order_block_bear",
                "smc_imbalance",
                "smc_displacement",
                "smc_inducement",
                "smc_internal_liquidity",
                "smc_external_liquidity_atr",
                "smc_mitigation",
                "smc_volume_confirmation",
            ),
            apply=_smart_money_concepts_stack,
        ),
        FeatureBuilderSpec(
            key="smart_money_flow_cloud_stack",
            title="Smart Money Flow Cloud",
            description="TradingView BOSWaves-inspired flow cloud: volume-weighted money flow, adaptive ATR cloud, regime switches and pullback/retest context.",
            columns=(
                "smf_cloud_basis_atr",
                "smf_cloud_width_atr",
                "smf_flow",
                "smf_flow_smoothed",
                "smf_flow_strength",
                "smf_adaptive_mult",
                "smf_upper_distance_atr",
                "smf_lower_distance_atr",
                "smf_regime",
                "smf_trend_strength",
                "smf_switch_up",
                "smf_switch_down",
                "smf_retest_bull",
                "smf_retest_bear",
            ),
            apply=_smart_money_flow_cloud_stack,
        ),
        FeatureBuilderSpec(
            key="statistical_edge_stack",
            title="Statistical Edge",
            description="Hurst exponent, entropy, fractal dimension, skewness, kurtosis, variance regimes and autocorrelation.",
            columns=(
                "stat_hurst_96",
                "stat_entropy_64",
                "stat_fractal_dimension_64",
                "stat_skew_64",
                "stat_kurtosis_64",
                "stat_variance_regime",
                "stat_tail_risk_64",
                "stat_autocorr_20",
            ),
            apply=_statistical_edge_stack,
        ),
        FeatureBuilderSpec(
            key="frama_channel_stack",
            title="FRAMA Channel",
            description="Fractal Adaptive Moving Average channel: fractal dimension, adaptive alpha, filtered trend, breakout regime and volatility channel position.",
            columns=(
                "frama_price_atr",
                "frama_slope_atr",
                "frama_alpha",
                "frama_dimension",
                "frama_channel_width_atr",
                "frama_upper_distance_atr",
                "frama_lower_distance_atr",
                "frama_channel_position",
                "frama_breakout_up",
                "frama_breakout_down",
                "frama_regime",
                "frama_volume_signal",
            ),
            apply=_frama_channel_stack,
        ),
        FeatureBuilderSpec(
            key="anomaly_inefficiency_stack",
            title="Anomaly / Inefficiency",
            description="Renaissance-style anomaly features: robust z-scores, abnormal range/volume/spread, reversion pressure, breakout pressure and directional bias.",
            columns=(
                "anom_return_z_96",
                "anom_range_z_96",
                "anom_volume_z_96",
                "anom_spread_z_96",
                "anom_score",
                "anom_direction_bias",
                "anom_reversion_pressure",
                "anom_breakout_pressure",
            ),
            apply=_anomaly_inefficiency_stack,
        ),
        FeatureBuilderSpec(
            key="microstructure_advanced_stack",
            title="Microstructure Advanced",
            description="Order-flow imbalance proxies, bid/ask pressure, volume delta, tick acceleration and spread pressure.",
            columns=(
                "micro_order_flow_imbalance",
                "micro_bid_pressure",
                "micro_ask_pressure",
                "micro_volume_delta",
                "micro_tick_acceleration",
                "micro_spread_pressure",
            ),
            apply=_microstructure_advanced_stack,
        ),
        FeatureBuilderSpec(
            key="ai_scalper_edge_stack",
            title="AI Scalper Edge",
            description="Scalper features: tick speed, delta acceleration, liquidity grab, volatility compression, FVG retest, sessions and spread pressure.",
            columns=SCALPER_FEATURE_COLUMNS,
            apply=_ai_scalper_edge_stack,
        ),
        FeatureBuilderSpec(
            key="alternative_data_context_stack",
            title="Alternative Data Context",
            description="News/social sentiment, macro/central-bank risk, VIX/DXY/bond changes and cross-asset correlations when those feeds exist.",
            columns=(
                "alt_news_sentiment",
                "alt_news_volatility",
                "alt_twitter_sentiment",
                "alt_reddit_sentiment",
                "alt_macro_calendar_risk",
                "alt_central_bank_speech_risk",
                "alt_vix_change",
                "alt_bond_yield_change",
                "alt_dxy_change",
                "alt_dxy_corr_64",
                "alt_vix_corr_64",
                "alt_cross_asset_risk",
            ),
            apply=_alternative_data_context_stack,
        ),
        FeatureBuilderSpec(
            key="institutional_context_stack",
            title="Institutional Context",
            description="Hurst regimes, London/NY timing distance, relative strength hooks and bar-proxy volume imbalance.",
            columns=(
                "inst_hurst_64",
                "inst_hurst_192",
                "inst_hurst_trend_mode",
                "inst_hurst_mean_reversion_mode",
                "inst_hurst_regime_balance",
                "inst_minutes_to_london_open",
                "inst_london_open_proximity",
                "inst_minutes_to_ny_open",
                "inst_ny_open_proximity",
                "inst_london_ny_overlap",
                "inst_relative_strength_dxy_20",
                "inst_relative_strength_us10y_20",
                "inst_relative_strength_vix_20",
                "inst_cross_asset_confirmation",
                "inst_volume_imbalance_20",
                "inst_volume_imbalance_50",
                "inst_volume_delta_accel",
                "inst_buy_pressure_20",
                "inst_sell_pressure_20",
                "inst_session_volatility_pressure",
                "inst_atr_session_pressure",
            ),
            apply=_institutional_context_stack,
        ),
        FeatureBuilderSpec(
            key="strategy_state",
            title="Strategy State",
            description="Strategy and regime-derived scores used by the meta-model.",
            columns=("momentum_score", "mean_reversion_score", "signal_strength", "regime_score", "regime_code"),
            apply=_identity,
        ),
    ]
