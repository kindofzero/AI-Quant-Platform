from __future__ import annotations

import numpy as np
import pandas as pd


class RegimeDetector:
    def detect(self, df: pd.DataFrame) -> pd.DataFrame:
        frame = df.copy()
        # Do not use bfill here: backward filling can leak future volatility
        # values into earlier bars. Keep the regime detector causal for
        # backtests, walk-forward validation and live inference.
        volatility = frame["volatility_20"].ffill()
        vol_high = volatility.rolling(200, min_periods=20).quantile(0.75)
        trend = frame["trend_strength"].abs()

        trend_mask = trend > 0.9
        mean_revert_mask = (frame["zscore_50"].abs() > 1.2) & (trend < 0.7)
        high_vol_mask = volatility > vol_high
        accumulation_mask = (volatility < volatility.rolling(200, min_periods=20).quantile(0.35)) & (trend < 0.45)

        frame["market_regime"] = np.select(
            [high_vol_mask, trend_mask, mean_revert_mask, accumulation_mask],
            ["volatility_expansion", "trend", "mean_reversion", "accumulation"],
            default="neutral",
        )
        frame["regime_score"] = np.select(
            [frame["market_regime"] == "trend", frame["market_regime"] == "mean_reversion"],
            [trend.clip(0, 3) / 3.0, frame["zscore_50"].abs().clip(0, 3) / 3.0],
            default=0.25,
        )
        return frame
