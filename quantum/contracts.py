from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np


def _finite_float(value: object, default: float = 0.0) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if np.isfinite(result) else default


def _clip01(value: object, default: float = 0.0) -> float:
    return max(0.0, min(_finite_float(value, default), 1.0))


@dataclass(slots=True)
class FoundationForecast:
    source: str
    p10: float = 0.0
    p50: float = 0.0
    p90: float = 0.0
    confidence: float = 0.0
    latency_ms: float = 0.0
    horizon: int = 0
    dispersion: float = 0.0
    horizon_consistency: float = 0.0
    direction_strength: float = 0.0

    def to_features(self, prefix: str | None = None) -> dict[str, float]:
        key = (prefix or self.source).strip().lower().replace("-", "_")
        return {
            f"{key}_p10": float(self.p10),
            f"{key}_p50": float(self.p50),
            f"{key}_p90": float(self.p90),
            f"{key}_confidence": float(self.confidence),
            f"{key}_dispersion": float(self.dispersion),
            f"{key}_horizon_consistency": float(self.horizon_consistency),
            f"{key}_direction_strength": float(self.direction_strength),
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class MambaState:
    direction_buy: float = 0.0
    direction_sell: float = 0.0
    direction_hold: float = 1.0
    confidence: float = 0.0
    uncertainty: float = 1.0
    embedding_norm: float = 0.0
    trend_prob: float = 0.0
    chop_prob: float = 0.0
    vol_expansion_prob: float = 0.0
    latent_state: list[float] = field(default_factory=list)

    def to_features(self, prefix: str = "mamba2") -> dict[str, float]:
        features = {
            f"{prefix}_buy_prob": _clip01(self.direction_buy),
            f"{prefix}_sell_prob": _clip01(self.direction_sell),
            f"{prefix}_hold_prob": _clip01(self.direction_hold),
            f"{prefix}_confidence": _clip01(self.confidence),
            f"{prefix}_uncertainty": _clip01(self.uncertainty, 1.0),
            f"{prefix}_embedding_norm": max(_finite_float(self.embedding_norm), 0.0),
            f"{prefix}_trend_prob": _clip01(self.trend_prob),
            f"{prefix}_chop_prob": _clip01(self.chop_prob),
            f"{prefix}_vol_expansion_prob": _clip01(self.vol_expansion_prob),
        }
        for index, value in enumerate(self.latent_state[:64]):
            features[f"{prefix}_state_{index:02d}"] = _finite_float(value)
        return features

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PatternSignal:
    name: str
    direction: float = 0.0
    confidence: float = 0.0
    intensity: float = 0.0
    next_event_probability: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_features(self, prefix: str | None = None) -> dict[str, float]:
        key = (prefix or self.name).strip().lower().replace("-", "_")
        return {
            f"{key}_direction": max(-1.0, min(_finite_float(self.direction), 1.0)),
            f"{key}_confidence": _clip01(self.confidence),
            f"{key}_intensity": max(_finite_float(self.intensity), 0.0),
            f"{key}_next_event_probability": _clip01(self.next_event_probability),
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ModelSignal:
    name: str
    buy_probability: float = 0.0
    sell_probability: float = 0.0
    hold_probability: float = 1.0
    confidence: float = 0.0
    uncertainty: float = 1.0
    weight: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def directional_score(self) -> float:
        return max(-1.0, min(_finite_float(self.buy_probability) - _finite_float(self.sell_probability), 1.0))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class EnsembleDecision:
    signal: str
    confidence: float
    uncertainty: float
    position_multiplier: float
    regime: str = "unknown"
    model_weights: dict[str, float] = field(default_factory=dict)
    quantiles: dict[str, float] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_foundation_forecast(source: str, payload: dict[str, Any], *, horizon: int = 0) -> FoundationForecast:
    p10 = _finite_float(payload.get("p10", payload.get("low", 0.0)))
    p50 = _finite_float(payload.get("p50", payload.get("median", payload.get("point", 0.0))))
    p90 = _finite_float(payload.get("p90", payload.get("high", 0.0)))
    spread = abs(p90 - p10)
    scale = max(abs(p50), abs(p10), abs(p90), 1e-9)
    dispersion = min(spread / scale, 10.0)
    direction_strength = max(-1.0, min(p50 / scale, 1.0)) if p50 else 0.0
    raw_confidence = payload.get("confidence")
    confidence = _clip01(raw_confidence, default=max(0.0, 1.0 - min(dispersion, 1.0)))
    consistency = _clip01(payload.get("horizon_consistency", 1.0 - min(dispersion, 1.0)), default=0.0)
    return FoundationForecast(
        source=source,
        p10=p10,
        p50=p50,
        p90=p90,
        confidence=confidence,
        latency_ms=max(_finite_float(payload.get("latency_ms")), 0.0),
        horizon=int(payload.get("horizon", horizon) or horizon or 0),
        dispersion=dispersion,
        horizon_consistency=consistency,
        direction_strength=direction_strength,
    )
