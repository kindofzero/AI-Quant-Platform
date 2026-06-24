from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class AdaptiveSlippageConfig:
    base_slippage_points: float = 3.0
    spread_component_factor: float = 0.2
    volume_impact_k: float = 0.5
    volatility_scalar: float = 1.0
    session_multipliers: dict[str, float] | None = None
    max_slippage_points: float = 20.0
    min_slippage_points: float = 0.5


class AdaptiveSlippageModel:
    def __init__(self, config: AdaptiveSlippageConfig | None = None) -> None:
        self.config = config or AdaptiveSlippageConfig()
        if self.config.session_multipliers is None:
            self.config.session_multipliers = {
                "asia": 1.3,
                "london": 1.0,
                "overlap": 0.9,
                "new_york": 1.0,
                "off_hours": 1.5,
            }

    def estimate_slippage(
        self,
        volume: float = 0.1,
        spread_points: float = 12.0,
        volatility: float = 0.01,
        session: str = "london",
        order_type: str = "market",
        bar_volume: float = 1000.0,
        avg_bar_volume: float = 1000.0,
    ) -> float:
        base = self.config.base_slippage_points

        spread_component = spread_points * self.config.spread_component_factor

        vol_ratio = bar_volume / max(avg_bar_volume, 1.0)
        volume_impact = self.config.volume_impact_k * math.sqrt(max(volume, 0.01)) * vol_ratio

        vol_scalar = 1.0 + volatility * self.config.volatility_scalar * 100

        session_mult = self.config.session_multipliers.get(session, 1.0)

        if order_type == "limit":
            order_mult = 0.3
        elif order_type == "stop":
            order_mult = 1.2
        else:
            order_mult = 1.0

        total_slippage = (base + spread_component + volume_impact) * vol_scalar * session_mult * order_mult

        total_slippage = max(self.config.min_slippage_points, min(total_slippage, self.config.max_slippage_points))

        return total_slippage

    def estimate_slippage_from_features(
        self,
        spread_zscore: float = 0.0,
        tick_intensity: float = 1.0,
        volatility: float = 0.01,
        session: str = "london",
        volume_delta_ratio: float = 1.0,
    ) -> float:
        base = self.config.base_slippage_points

        spread_component = max(0, spread_zscore * 2.0)

        volume_impact = self.config.volume_impact_k * math.sqrt(abs(volume_delta_ratio))

        vol_scalar = 1.0 + volatility * self.config.volatility_scalar * 100

        intensity_mult = 1.0 + (tick_intensity - 1.0) * 0.3

        session_mult = self.config.session_multipliers.get(session, 1.0)

        total_slippage = (base + spread_component + volume_impact) * vol_scalar * session_mult * intensity_mult

        total_slippage = max(self.config.min_slippage_points, min(total_slippage, self.config.max_slippage_points))

        return total_slippage

    def apply_to_frame(
        self,
        frame: pd.DataFrame,
        tick_size: float = 0.0001,
    ) -> pd.DataFrame:
        result = frame.copy()
        if result.empty:
            result["adaptive_slippage_points"] = self.config.base_slippage_points
            result["adaptive_slippage_price"] = self.config.base_slippage_points * tick_size
            return result

        spread_zscore = pd.to_numeric(
            result.get("of_spread_zscore", pd.Series(0.0, index=result.index)), errors="coerce"
        ).fillna(0.0)
        tick_intensity = pd.to_numeric(
            result.get("of_tick_intensity", pd.Series(1.0, index=result.index)), errors="coerce"
        ).fillna(1.0)
        volatility = pd.to_numeric(
            result.get("volatility_20", pd.Series(0.01, index=result.index)), errors="coerce"
        ).fillna(0.01)
        volume_delta = pd.to_numeric(
            result.get("of_delta_pressure", pd.Series(1.0, index=result.index)), errors="coerce"
        ).fillna(1.0)

        session_series = result.get("market_session", pd.Series("london", index=result.index))
        if isinstance(session_series, pd.Series):
            sessions = session_series.fillna("london").tolist()
        else:
            sessions = ["london"] * len(result)

        slippages = []
        for i in range(len(result)):
            slp = self.estimate_slippage_from_features(
                spread_zscore=float(spread_zscore.iloc[i]),
                tick_intensity=float(tick_intensity.iloc[i]),
                volatility=float(volatility.iloc[i]),
                session=sessions[i] if i < len(sessions) else "london",
                volume_delta_ratio=float(abs(volume_delta.iloc[i])) if not pd.isna(volume_delta.iloc[i]) else 1.0,
            )
            slippages.append(slp)

        result["adaptive_slippage_points"] = slippages
        result["adaptive_slippage_price"] = [s * tick_size for s in slippages]

        return result
