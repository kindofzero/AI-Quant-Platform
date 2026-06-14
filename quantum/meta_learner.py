from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np

from quantum.contracts import EnsembleDecision, ModelSignal


@dataclass(slots=True)
class BayesianMetaLearnerConfig:
    uncertainty_threshold: float = 0.28
    agreement_boost_threshold: float = 0.72
    min_trade_confidence: float = 0.52
    high_uncertainty_multiplier: float = 0.25
    neutral_band: float = 0.08


class BayesianMetaLearner:
    """Deterministic Bayesian-style ensemble layer for institutional stack outputs.

    The class does not pretend to train a full probabilistic neural network. It provides
    a production-safe uncertainty contract: weighted model agreement, posterior-like
    mean direction, and disagreement penalty. A trainable MC-dropout model can later
    replace the internals without changing the output schema.
    """

    def __init__(self, config: BayesianMetaLearnerConfig | None = None) -> None:
        self.config = config or BayesianMetaLearnerConfig()

    def predict(self, signals: Iterable[ModelSignal], *, regime: str = "unknown") -> EnsembleDecision:
        items = [signal for signal in signals if signal.weight > 0]
        if not items:
            return EnsembleDecision(
                signal="HOLD",
                confidence=0.0,
                uncertainty=1.0,
                position_multiplier=0.0,
                regime=regime,
                reasons=["no_model_signals"],
            )
        weights = np.array([max(float(item.weight), 0.0) for item in items], dtype=float)
        weights = weights / weights.sum() if weights.sum() > 0 else np.ones(len(items), dtype=float) / len(items)
        directions = np.array([float(item.directional_score) for item in items], dtype=float)
        confidences = np.array([max(0.0, min(float(item.confidence), 1.0)) for item in items], dtype=float)
        model_uncertainties = np.array([max(0.0, min(float(item.uncertainty), 1.0)) for item in items], dtype=float)

        weighted_direction = float(np.dot(weights, directions))
        disagreement = float(np.sqrt(np.dot(weights, (directions - weighted_direction) ** 2)))
        confidence = float(np.dot(weights, confidences) * (1.0 - min(disagreement, 1.0)))
        uncertainty = float(min(1.0, 0.55 * disagreement + 0.45 * np.dot(weights, model_uncertainties)))

        reasons: list[str] = []
        if uncertainty > self.config.uncertainty_threshold:
            reasons.append("high_ensemble_uncertainty")
        if abs(weighted_direction) < self.config.neutral_band:
            signal = "HOLD"
            reasons.append("direction_inside_neutral_band")
        elif confidence < self.config.min_trade_confidence:
            signal = "HOLD"
            reasons.append("confidence_below_min_trade_threshold")
        else:
            signal = "BUY" if weighted_direction > 0 else "SELL"

        position_multiplier = confidence
        if uncertainty > self.config.uncertainty_threshold:
            position_multiplier *= self.config.high_uncertainty_multiplier
        if abs(weighted_direction) >= self.config.agreement_boost_threshold and uncertainty <= self.config.uncertainty_threshold:
            position_multiplier = min(1.0, position_multiplier * 1.15)
            reasons.append("strong_model_agreement")
        if signal == "HOLD":
            position_multiplier = 0.0

        return EnsembleDecision(
            signal=signal,
            confidence=max(0.0, min(confidence, 1.0)),
            uncertainty=uncertainty,
            position_multiplier=max(0.0, min(position_multiplier, 1.0)),
            regime=regime,
            model_weights={item.name: float(weight) for item, weight in zip(items, weights)},
            quantiles={
                "direction_mean": weighted_direction,
                "direction_disagreement": disagreement,
                "confidence_mean": float(np.dot(weights, confidences)),
            },
            reasons=reasons or ["ensemble_ok"],
        )


def signals_from_feature_row(row: dict[str, object]) -> list[ModelSignal]:
    """Build model signals from standardized row features when available."""

    result: list[ModelSignal] = []
    for prefix in ("catboost", "tree", "mamba2", "foundation", "pattern", "rl"):
        buy = row.get(f"{prefix}_buy_prob", row.get(f"{prefix}_buy_probability"))
        sell = row.get(f"{prefix}_sell_prob", row.get(f"{prefix}_sell_probability"))
        hold = row.get(f"{prefix}_hold_prob", row.get(f"{prefix}_hold_probability", 1.0))
        if buy is None and sell is None:
            direction = row.get(f"{prefix}_direction_strength", row.get(f"{prefix}_direction"))
            if direction is None:
                continue
            direction_float = float(direction or 0.0)
            buy = max(direction_float, 0.0)
            sell = max(-direction_float, 0.0)
            hold = max(0.0, 1.0 - abs(direction_float))
        result.append(
            ModelSignal(
                name=prefix,
                buy_probability=float(buy or 0.0),
                sell_probability=float(sell or 0.0),
                hold_probability=float(hold or 0.0),
                confidence=float(row.get(f"{prefix}_confidence", 0.0) or 0.0),
                uncertainty=float(row.get(f"{prefix}_uncertainty", 1.0) or 1.0),
                weight=float(row.get(f"{prefix}_weight", 1.0) or 1.0),
            )
        )
    return result
