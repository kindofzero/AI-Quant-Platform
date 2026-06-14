from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(slots=True)
class GannStandaloneSignal:
    threshold: float = 0.15
    weight: float = 1.0
    require_confluence: bool = False

    def _safe_value(self, row: pd.Series, key: str, default: float = 0.0) -> float:
        if key not in row.index:
            return default
        value = pd.to_numeric(pd.Series([row.get(key)]), errors="coerce").iloc[0]
        if pd.isna(value):
            return default
        return float(value)

    def generate(
        self,
        feature_frame: pd.DataFrame,
        *,
        active_modules: list[str] | None = None,
    ) -> dict[str, object]:
        row_count = int(len(feature_frame))
        if feature_frame.empty:
            return {
                "signal": 0,
                "buy_prob": 0.0,
                "hold_prob": 1.0,
                "sell_prob": 0.0,
                "confidence": 0.0,
                "bias": 0.0,
                "confluence_score": 0.0,
                "directional_score": 0.0,
                "active_modules": list(active_modules or []),
                "row_count": row_count,
                "threshold": float(self.threshold),
                "weight": float(self.weight),
                "reason": "empty_feature_frame",
            }

        latest = feature_frame.dropna(how="all")
        if latest.empty:
            latest = feature_frame.tail(1)
        else:
            latest = latest.tail(1)
        row = latest.iloc[0]

        bias = self._safe_value(row, "gann_bias_score")
        trend_speed_signed = self._safe_value(row, "gann_trend_speed_signed")
        balance_score = self._safe_value(row, "gann_time_price_balance_score", default=0.5)
        confluence_score = self._safe_value(row, "gann_confluence_score")
        turning_zone_score = self._safe_value(row, "gann_turning_zone_score")
        price_progress = self._safe_value(row, "gann_price_progress", default=0.5)
        geometry_phase = self._safe_value(row, "gann_geometry_phase", default=0.5)

        trend_component = float(np.tanh(trend_speed_signed * 8.0))
        balance_component = float(np.clip((balance_score - 0.5) * 2.0, -1.0, 1.0))
        price_component = float(np.clip((price_progress - 0.5) * 2.0, -1.0, 1.0))
        time_component = float(np.clip((0.5 - geometry_phase) * 2.0, -1.0, 1.0))

        raw_score = (
            0.42 * bias
            + 0.28 * trend_component
            + 0.12 * balance_component
            + 0.10 * price_component
            + 0.08 * time_component
        )
        directional_score = float(np.clip(raw_score * float(self.weight), -1.0, 1.0))
        agreement_factor = float(np.clip((confluence_score + (1.0 - min(turning_zone_score, 1.0))) / 2.0, 0.0, 1.0))
        confidence = float(np.clip(abs(directional_score) * (0.55 + 0.45 * agreement_factor), 0.0, 1.0))

        if self.require_confluence and confluence_score < 0.25:
            signal = 0
            directional_prob = 0.0
            hold_prob = 1.0
            reason = "low_confluence"
        elif abs(directional_score) < float(self.threshold) or confidence < float(self.threshold):
            signal = 0
            directional_prob = confidence * 0.35
            hold_prob = float(np.clip(1.0 - directional_prob, 0.0, 1.0))
            reason = "below_threshold"
        else:
            signal = 1 if directional_score > 0 else -1
            directional_prob = float(np.clip(0.55 + 0.35 * confidence, 0.0, 0.97))
            hold_prob = float(np.clip(1.0 - directional_prob, 0.03, 0.45))
            reason = "directional_signal"

        residual = max(0.0, 1.0 - hold_prob)
        if signal > 0:
            buy_prob = residual
            sell_prob = 0.0
        elif signal < 0:
            buy_prob = 0.0
            sell_prob = residual
        else:
            half = residual / 2.0
            buy_prob = half
            sell_prob = half

        return {
            "signal": int(signal),
            "buy_prob": float(buy_prob),
            "hold_prob": float(hold_prob),
            "sell_prob": float(sell_prob),
            "confidence": float(confidence),
            "bias": float(bias),
            "confluence_score": float(confluence_score),
            "directional_score": float(directional_score),
            "trend_component": float(trend_component),
            "balance_component": float(balance_component),
            "price_component": float(price_component),
            "time_component": float(time_component),
            "turning_zone_score": float(turning_zone_score),
            "geometry_phase": float(geometry_phase),
            "active_modules": list(active_modules or []),
            "row_count": row_count,
            "threshold": float(self.threshold),
            "weight": float(self.weight),
            "reason": reason,
        }
