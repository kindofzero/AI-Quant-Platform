from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class MultiScaleRegimeConfig:
    timeframe_weights: dict[str, float] | None = None
    alignment_threshold: float = 0.6
    use_weighted_voting: bool = True


@dataclass
class MultiScaleRegimeResult:
    aligned_regime: str
    alignment_score: float
    timeframe_regimes: dict[str, str]
    timeframe_confidences: dict[str, float]
    is_aligned: bool


class MultiScaleRegimeDetector:
    def __init__(self, config: MultiScaleRegimeConfig | None = None) -> None:
        self.config = config or MultiScaleRegimeConfig()
        if self.config.timeframe_weights is None:
            self.config.timeframe_weights = {
                "D1": 0.15,
                "H4": 0.25,
                "H1": 0.30,
                "M30": 0.15,
                "M15": 0.15,
            }

    def detect(
        self,
        timeframe_regimes: dict[str, str],
        timeframe_confidences: dict[str, float] | None = None,
    ) -> MultiScaleRegimeResult:
        if not timeframe_regimes:
            return MultiScaleRegimeResult(
                aligned_regime="neutral",
                alignment_score=0.0,
                timeframe_regimes={},
                timeframe_confidences={},
                is_aligned=False,
            )

        if timeframe_confidences is None:
            timeframe_confidences = {tf: 1.0 for tf in timeframe_regimes}

        regime_votes: dict[str, float] = {}
        total_weight = 0.0

        for tf, regime in timeframe_regimes.items():
            weight = self.config.timeframe_weights.get(tf, 0.1)
            confidence = timeframe_confidences.get(tf, 0.5)
            weighted_weight = weight * confidence
            regime_votes[regime] = regime_votes.get(regime, 0.0) + weighted_weight
            total_weight += weighted_weight

        if total_weight <= 0:
            return MultiScaleRegimeResult(
                aligned_regime="neutral",
                alignment_score=0.0,
                timeframe_regimes=timeframe_regimes,
                timeframe_confidences=timeframe_confidences,
                is_aligned=False,
            )

        for regime in regime_votes:
            regime_votes[regime] /= total_weight

        aligned_regime = max(regime_votes, key=regime_votes.get)
        alignment_score = regime_votes[aligned_regime]

        is_aligned = alignment_score >= self.config.alignment_threshold

        return MultiScaleRegimeResult(
            aligned_regime=aligned_regime,
            alignment_score=alignment_score,
            timeframe_regimes=timeframe_regimes,
            timeframe_confidences=timeframe_confidences,
            is_aligned=is_aligned,
        )

    def detect_from_frames(
        self,
        primary_frame: pd.DataFrame,
        context_frames: dict[str, pd.DataFrame],
        regime_detector: object,
    ) -> MultiScaleRegimeResult:
        timeframe_regimes = {}
        timeframe_confidences = {}

        if hasattr(regime_detector, "detect"):
            try:
                primary_result = regime_detector.detect(primary_frame)
                if not primary_result.empty and "market_regime" in primary_result.columns:
                    last_regime = str(primary_result["market_regime"].iloc[-1])
                    regime_score = float(primary_result.get("regime_score", pd.Series([0.5])).iloc[-1])
                    timeframe_regimes["M15"] = last_regime
                    timeframe_confidences["M15"] = regime_score
            except Exception:
                pass

        for tf, frame in context_frames.items():
            if frame is None or frame.empty:
                continue
            try:
                result = regime_detector.detect(frame)
                if not result.empty and "market_regime" in result.columns:
                    last_regime = str(result["market_regime"].iloc[-1])
                    regime_score = float(result.get("regime_score", pd.Series([0.5])).iloc[-1])
                    timeframe_regimes[tf] = last_regime
                    timeframe_confidences[tf] = regime_score
            except Exception:
                continue

        return self.detect(timeframe_regimes, timeframe_confidences)

    def get_regime_confidence_adjustment(
        self,
        aligned_result: MultiScaleRegimeResult,
        base_confidence: float,
    ) -> float:
        if aligned_result.is_aligned:
            adjustment = 1.0 + (aligned_result.alignment_score - 0.5) * 0.4
        else:
            adjustment = 1.0 - (0.5 - aligned_result.alignment_score) * 0.6
        return float(np.clip(base_confidence * adjustment, 0.0, 1.0))

    def get_position_size_multiplier(self, aligned_result: MultiScaleRegimeResult) -> float:
        if aligned_result.is_aligned:
            return 1.0 + (aligned_result.alignment_score - 0.5) * 0.3
        else:
            return max(0.5, 1.0 - (0.5 - aligned_result.alignment_score) * 0.5)
