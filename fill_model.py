from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class FillModelConfig:
    base_fill_probability: float = 0.95
    spread_penalty_factor: float = 0.05
    volume_impact_factor: float = 0.1
    latency_ms: int = 100
    latency_price_impact_bps: float = 0.5
    session_fill_adjustment: dict[str, float] | None = None
    max_slippage_multiplier: float = 3.0


@dataclass
class FillResult:
    filled: bool
    fill_price: float
    slippage_points: float
    fill_probability: float
    rejection_reason: str


class RealisticFillModel:
    def __init__(self, config: FillModelConfig | None = None) -> None:
        self.config = config or FillModelConfig()
        if self.config.session_fill_adjustment is None:
            self.config.session_fill_adjustment = {
                "asia": 0.85,
                "london": 1.0,
                "overlap": 1.0,
                "new_york": 0.98,
                "off_hours": 0.80,
            }

    def estimate_fill(
        self,
        side: int,
        entry_price: float,
        spread_points: float = 0.0,
        volume: float = 0.1,
        tick_size: float = 0.0001,
        session: str = "london",
        bar_time: pd.Timestamp | None = None,
    ) -> FillResult:
        fill_prob = self.config.base_fill_probability

        spread_penalty = spread_points * self.config.spread_penalty_factor
        fill_prob -= spread_penalty

        volume_penalty = volume * self.config.volume_impact_factor
        fill_prob -= volume_penalty

        session_adj = self.config.session_fill_adjustment.get(session, 1.0)
        fill_prob *= session_adj

        fill_prob = max(0.1, min(1.0, fill_prob))

        filled = np.random.random() < fill_prob

        if not filled:
            return FillResult(
                filled=False,
                fill_price=entry_price,
                slippage_points=0.0,
                fill_probability=fill_prob,
                rejection_reason=f"Fill probability {fill_prob:.2%} below threshold",
            )

        base_slippage = spread_points * 0.1
        volume_slippage = volume * self.config.volume_impact_factor * 2
        latency_slippage = self.config.latency_price_impact_bps * entry_price / 10000

        total_slippage = base_slippage + volume_slippage + latency_slippage

        max_slippage = spread_points * self.config.max_slippage_multiplier
        total_slippage = min(total_slippage, max_slippage)

        slippage_noise = np.random.normal(0, total_slippage * 0.3)
        total_slippage = max(0, total_slippage + slippage_noise)

        slippage_points = total_slippage
        slippage_price = slippage_points * tick_size

        if side > 0:
            fill_price = entry_price + slippage_price
        else:
            fill_price = entry_price - slippage_price

        return FillResult(
            filled=True,
            fill_price=fill_price,
            slippage_points=slippage_points,
            fill_probability=fill_prob,
            rejection_reason="",
        )

    def estimate_exit_fill(
        self,
        side: int,
        exit_price: float,
        spread_points: float = 0.0,
        session: str = "london",
        is_stop_loss: bool = False,
        is_take_profit: bool = False,
    ) -> FillResult:
        fill_prob = self.config.base_fill_probability

        if is_stop_loss:
            fill_prob *= 0.90
        elif is_take_profit:
            fill_prob *= 0.95

        session_adj = self.config.session_fill_adjustment.get(session, 1.0)
        fill_prob *= session_adj
        fill_prob = max(0.1, min(1.0, fill_prob))

        filled = np.random.random() < fill_prob

        if not filled:
            return FillResult(
                filled=False,
                fill_price=exit_price,
                slippage_points=0.0,
                fill_probability=fill_prob,
                rejection_reason=f"Exit fill probability {fill_prob:.2%} below threshold",
            )

        if is_stop_loss:
            slippage = spread_points * 0.3
        elif is_take_profit:
            slippage = spread_points * 0.1
        else:
            slippage = spread_points * 0.2

        slippage_noise = np.random.normal(0, slippage * 0.2)
        slippage = max(0, slippage + slippage_noise)

        tick_size = 0.0001
        slippage_price = slippage * tick_size

        if side > 0:
            fill_price = exit_price - slippage_price
        else:
            fill_price = exit_price + slippage_price

        return FillResult(
            filled=True,
            fill_price=fill_price,
            slippage_points=slippage,
            fill_probability=fill_prob,
            rejection_reason="",
        )

    def estimate_latency_slippage(
        self,
        price_at_signal: float,
        price_at_execution: float,
        tick_size: float = 0.0001,
    ) -> float:
        price_diff = abs(price_at_execution - price_at_signal)
        slippage_points = price_diff / tick_size
        expected_slippage = self.config.latency_price_impact_bps * price_at_signal / 10000 / tick_size
        return max(0, slippage_points - expected_slippage)
