from __future__ import annotations

import numpy as np
import pandas as pd

VOLUME_PROFILE_COLUMNS = [
    "vp_poc_distance_atr",
    "vp_vah_distance_atr",
    "vp_val_distance_atr",
    "vp_volume_skew",
    "vp_volume_concentration",
    "vp_price_position_in_range",
    "vp_buy_pressure",
    "vp_sell_pressure",
    "vp_delta_volume_ratio",
    "vp_high_volume_node",
    "vp_low_volume_node",
    "vp_distribution_shape",
]


def build_volume_profile_features(
    frame: pd.DataFrame,
    lookback: int = 100,
    n_bins: int = 20,
    poc_window: int = 20,
) -> pd.DataFrame:
    result = frame.copy()
    if result.empty or len(result) < 10:
        for col in VOLUME_PROFILE_COLUMNS:
            result[col] = 0.0
        return result

    close = pd.to_numeric(result.get("close"), errors="coerce")
    high = pd.to_numeric(result.get("high"), errors="coerce")
    low = pd.to_numeric(result.get("low"), errors="coerce")
    volume = pd.to_numeric(result.get("volume", pd.Series(1.0, index=result.index)), errors="coerce").fillna(1.0)
    atr = pd.to_numeric(result.get("atr"), errors="coerce").replace(0.0, np.nan)

    poc_distances = []
    vah_distances = []
    val_distances = []
    volume_skews = []
    volume_concentrations = []
    price_positions = []
    buy_pressures = []
    sell_pressures = []
    delta_ratios = []
    hvn_indicators = []
    lvn_indicators = []
    dist_shapes = []

    for i in range(len(result)):
        start = max(0, i - lookback)
        window_close = close.iloc[start:i + 1].values
        window_high = high.iloc[start:i + 1].values
        window_low = low.iloc[start:i + 1].values
        window_volume = volume.iloc[start:i + 1].values

        if len(window_close) < 10 or np.all(np.isnan(window_close)):
            poc_distances.append(0.0)
            vah_distances.append(0.0)
            val_distances.append(0.0)
            volume_skews.append(0.0)
            volume_concentrations.append(0.0)
            price_positions.append(0.5)
            buy_pressures.append(0.5)
            sell_pressures.append(0.5)
            delta_ratios.append(1.0)
            hvn_indicators.append(0.0)
            lvn_indicators.append(0.0)
            dist_shapes.append(0.0)
            continue

        valid_mask = ~np.isnan(window_close)
        window_close = window_close[valid_mask]
        window_high = window_high[valid_mask]
        window_low = window_low[valid_mask]
        window_volume = window_volume[valid_mask]

        if len(window_close) < 10:
            poc_distances.append(0.0)
            vah_distances.append(0.0)
            val_distances.append(0.0)
            volume_skews.append(0.0)
            volume_concentrations.append(0.0)
            price_positions.append(0.5)
            buy_pressures.append(0.5)
            sell_pressures.append(0.5)
            delta_ratios.append(1.0)
            hvn_indicators.append(0.0)
            lvn_indicators.append(0.0)
            dist_shapes.append(0.0)
            continue

        price_min = np.nanmin(window_low)
        price_max = np.nanmax(window_high)
        price_range = price_max - price_min

        if price_range <= 0:
            poc_distances.append(0.0)
            vah_distances.append(0.0)
            val_distances.append(0.0)
            volume_skews.append(0.0)
            volume_concentrations.append(0.0)
            price_positions.append(0.5)
            buy_pressures.append(0.5)
            sell_pressures.append(0.5)
            delta_ratios.append(1.0)
            hvn_indicators.append(0.0)
            lvn_indicators.append(0.0)
            dist_shapes.append(0.0)
            continue

        bin_edges = np.linspace(price_min, price_max, n_bins + 1)
        bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2
        bin_volumes = np.zeros(n_bins)

        for j in range(len(window_close)):
            bin_idx = np.searchsorted(bin_edges[1:-1], window_close[j])
            bin_idx = min(bin_idx, n_bins - 1)
            bin_volumes[bin_idx] += window_volume[j]

        poc_idx = np.argmax(bin_volumes)
        poc_price = bin_centers[poc_idx]

        total_vol = bin_volumes.sum()
        if total_vol > 0:
            cum_vol = np.cumsum(bin_volumes)
            va_70_mask = cum_vol >= total_vol * 0.15
            va_70_end_mask = cum_vol <= total_vol * 0.85
            va_indices = np.where(va_70_mask & va_70_end_mask)[0]
            if len(va_indices) > 0:
                vah_price = bin_centers[va_indices[-1]]
                val_price = bin_centers[va_indices[0]]
            else:
                vah_price = price_max
                val_price = price_min
        else:
            vah_price = price_max
            val_price = price_min

        current_atr = atr.iloc[i] if not pd.isna(atr.iloc[i]) and atr.iloc[i] > 0 else 1.0
        current_close = close.iloc[i] if not pd.isna(close.iloc[i]) else poc_price

        poc_dist = (current_close - poc_price) / current_atr
        vah_dist = (vah_price - current_close) / current_atr
        val_dist = (current_close - val_price) / current_atr

        if total_vol > 0:
            mean_vol = bin_volumes.mean()
            std_vol = bin_volumes.std()
            skew = (bin_volumes - mean_vol).mean() ** 3 / (std_vol ** 3 + 1e-10) if std_vol > 0 else 0.0
        else:
            skew = 0.0

        if total_vol > 0:
            top_3_vol = np.sort(bin_volumes)[-3:].sum() if len(bin_volumes) >= 3 else bin_volumes.sum()
            concentration = top_3_vol / total_vol
        else:
            concentration = 0.0

        price_pos = (current_close - price_min) / price_range if price_range > 0 else 0.5

        recent_close = window_close[-min(10, len(window_close)):]
        recent_volume = window_volume[-min(10, len(window_volume)):]
        if len(recent_close) > 1:
            price_direction = np.sign(np.diff(recent_close))
            buy_vol = recent_volume[1:][price_direction > 0].sum()
            sell_vol = recent_volume[1:][price_direction < 0].sum()
            total_recent_vol = buy_vol + sell_vol
            buy_pressure = buy_vol / total_recent_vol if total_recent_vol > 0 else 0.5
            sell_pressure = sell_vol / total_recent_vol if total_recent_vol > 0 else 0.5
        else:
            buy_pressure = 0.5
            sell_pressure = 0.5

        if sell_pressure > 0:
            delta_ratio = buy_pressure / sell_pressure
        else:
            delta_ratio = 2.0

        hvn = 1.0 if (total_vol > 0 and bin_volumes[poc_idx] > mean_vol * 1.5) else 0.0
        lvn = 1.0 if (total_vol > 0 and bin_volumes[poc_idx] < mean_vol * 0.5) else 0.0

        if len(bin_volumes) > 2 and bin_volumes.sum() > 0:
            normalized_vols = bin_volumes / bin_volumes.sum()
            entropy = -np.sum(normalized_vols * np.log2(normalized_vols + 1e-10))
            max_entropy = np.log2(n_bins)
            dist_shape = entropy / max_entropy if max_entropy > 0 else 0.5
        else:
            dist_shape = 0.5

        poc_distances.append(poc_dist)
        vah_distances.append(vah_dist)
        val_distances.append(val_dist)
        volume_skews.append(skew)
        volume_concentrations.append(concentration)
        price_positions.append(price_pos)
        buy_pressures.append(buy_pressure)
        sell_pressures.append(sell_pressure)
        delta_ratios.append(delta_ratio)
        hvn_indicators.append(hvn)
        lvn_indicators.append(lvn)
        dist_shapes.append(dist_shape)

    result["vp_poc_distance_atr"] = poc_distances
    result["vp_vah_distance_atr"] = vah_distances
    result["vp_val_distance_atr"] = val_distances
    result["vp_volume_skew"] = volume_skews
    result["vp_volume_concentration"] = volume_concentrations
    result["vp_price_position_in_range"] = price_positions
    result["vp_buy_pressure"] = buy_pressures
    result["vp_sell_pressure"] = sell_pressures
    result["vp_delta_volume_ratio"] = delta_ratios
    result["vp_high_volume_node"] = hvn_indicators
    result["vp_low_volume_node"] = lvn_indicators
    result["vp_distribution_shape"] = dist_shapes

    return result
