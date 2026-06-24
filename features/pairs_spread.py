from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class PairsConfig:
    lookback_window: int = 100
    zscore_window: int = 20
    half_life_window: int = 50
    min_correlation: float = 0.6
    max_pairs: int = 5


PAIRS_SPREAD_COLUMNS = [
    "pairs_spread_zscore",
    "pairs_spread_mean_reversion_signal",
    "pairs_hedge_ratio",
    "pairs_spread_momentum",
    "pairs_spread_volatility",
    "pairs_cointegration_score",
    "pairs_regime_alignment",
]


class PairsSpreadAnalyzer:
    def __init__(self, config: PairsConfig | None = None) -> None:
        self.config = config or PairsConfig()
        self.pair_cache: dict[str, dict] = {}

    def compute_pair_features(
        self,
        primary_series: pd.Series,
        secondary_series: pd.Series,
        pair_name: str = "default",
    ) -> pd.DataFrame:
        if len(primary_series) < self.config.lookback_window:
            return pd.DataFrame({col: 0.0 for col in PAIRS_SPREAD_COLUMNS}, index=primary_series.index)

        aligned = pd.DataFrame({
            "primary": pd.to_numeric(primary_series, errors="coerce"),
            "secondary": pd.to_numeric(secondary_series, errors="coerce"),
        }).dropna()

        if len(aligned) < self.config.lookback_window:
            return pd.DataFrame({col: 0.0 for col in PAIRS_SPREAD_COLUMNS}, index=primary_series.index)

        result = pd.DataFrame(index=aligned.index)
        result["pairs_spread_zscore"] = self._compute_spread_zscore(aligned)
        result["pairs_spread_mean_reversion_signal"] = -result["pairs_spread_zscore"].clip(-3.0, 3.0) / 3.0
        result["pairs_hedge_ratio"] = self._compute_rolling_hedge_ratio(aligned)
        result["pairs_spread_momentum"] = self._compute_spread_momentum(aligned)
        result["pairs_spread_volatility"] = self._compute_spread_volatility(aligned)
        result["pairs_cointegration_score"] = self._compute_cointegration_score(aligned)
        result["pairs_regime_alignment"] = self._compute_regime_alignment(aligned)

        for col in PAIRS_SPREAD_COLUMNS:
            if col not in result.columns:
                result[col] = 0.0

        full_result = pd.DataFrame({col: 0.0 for col in PAIRS_SPREAD_COLUMNS}, index=primary_series.index)
        for col in PAIRS_SPREAD_COLUMNS:
            full_result.loc[result.index, col] = result[col].values

        return full_result

    def _compute_spread_zscore(self, aligned: pd.DataFrame) -> pd.Series:
        hedge_ratio = self._compute_rolling_hedge_ratio(aligned)
        spread = aligned["primary"] - hedge_ratio * aligned["secondary"]
        spread_mean = spread.rolling(self.config.zscore_window, min_periods=5).mean()
        spread_std = spread.rolling(self.config.zscore_window, min_periods=5).std()
        zscore = (spread - spread_mean) / spread_std.replace(0, np.nan)
        return zscore.replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-5.0, 5.0)

    def _compute_rolling_hedge_ratio(self, aligned: pd.DataFrame) -> pd.Series:
        primary = aligned["primary"]
        secondary = aligned["secondary"]
        hedge_ratios = []
        for i in range(len(aligned)):
            start = max(0, i - self.config.half_life_window)
            p_window = primary.iloc[start:i + 1]
            s_window = secondary.iloc[start:i + 1]
            if len(p_window) < 10 or s_window.std() == 0:
                hedge_ratios.append(1.0)
            else:
                cov = np.cov(p_window, s_window)[0, 1]
                var = s_window.var()
                hedge_ratios.append(cov / var if var > 0 else 1.0)
        return pd.Series(hedge_ratios, index=aligned.index)

    def _compute_spread_momentum(self, aligned: pd.DataFrame) -> pd.Series:
        hedge_ratio = self._compute_rolling_hedge_ratio(aligned)
        spread = aligned["primary"] - hedge_ratio * aligned["secondary"]
        momentum = spread.diff(5) / spread.rolling(20, min_periods=5).std().replace(0, np.nan)
        return momentum.replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(-3.0, 3.0)

    def _compute_spread_volatility(self, aligned: pd.DataFrame) -> pd.Series:
        hedge_ratio = self._compute_rolling_hedge_ratio(aligned)
        spread = aligned["primary"] - hedge_ratio * aligned["secondary"]
        spread_vol = spread.rolling(self.config.zscore_window, min_periods=5).std()
        mean_vol = spread_vol.rolling(self.config.lookback_window, min_periods=10).mean()
        return (spread_vol / mean_vol.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(1.0)

    def _compute_cointegration_score(self, aligned: pd.DataFrame) -> pd.Series:
        primary = aligned["primary"]
        secondary = aligned["secondary"]
        scores = []
        for i in range(len(aligned)):
            start = max(0, i - self.config.lookback_window)
            p_window = primary.iloc[start:i + 1]
            s_window = secondary.iloc[start:i + 1]
            if len(p_window) < 20:
                scores.append(0.0)
            else:
                corr = p_window.corr(s_window)
                scores.append(abs(corr) if not np.isnan(corr) else 0.0)
        return pd.Series(scores, index=aligned.index)

    def _compute_regime_alignment(self, aligned: pd.DataFrame) -> pd.Series:
        hedge_ratio = self._compute_rolling_hedge_ratio(aligned)
        spread = aligned["primary"] - hedge_ratio * aligned["secondary"]
        spread_mean = spread.rolling(self.config.lookback_window, min_periods=10).mean()
        above_mean = (spread > spread_mean).astype(float)
        rolling_above = above_mean.rolling(20, min_periods=5).mean()
        alignment = (rolling_above - 0.5).abs() * 2.0
        return alignment.fillna(0.0)

    def find_correlated_pairs(
        self,
        price_data: pd.DataFrame,
        min_correlation: float | None = None,
    ) -> list[tuple[str, str, float]]:
        if min_correlation is None:
            min_correlation = self.config.min_correlation

        if price_data.empty or len(price_data.columns) < 2:
            return []

        returns = price_data.pct_change().dropna()
        # Drop zero-variance columns to avoid corrcoef NaN (c /= stddev)
        returns = returns.loc[:, returns.std(numeric_only=True) > 0]
        if returns.shape[1] < 2:
            return []
        corr_matrix = returns.corr()

        pairs = []
        columns = list(corr_matrix.columns)
        for i in range(len(columns)):
            for j in range(i + 1, len(columns)):
                corr_val = corr_matrix.iloc[i, j]
                if abs(corr_val) >= min_correlation:
                    pairs.append((columns[i], columns[j], float(corr_val)))

        pairs.sort(key=lambda x: abs(x[2]), reverse=True)
        return pairs[:self.config.max_pairs]
