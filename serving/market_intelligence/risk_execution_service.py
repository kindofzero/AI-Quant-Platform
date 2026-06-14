from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

from models.rl.finrl_policy import FinRLPolicyLayer


@dataclass(slots=True)
class RLRiskExecutionServiceConfig:
    min_fraction: float = 0.25
    max_fraction: float = 1.0
    max_slices: int = 3
    limit_bias_threshold: float = 0.62


class RLRiskExecutionService:
    def __init__(
        self,
        policy_layer: FinRLPolicyLayer,
        config: RLRiskExecutionServiceConfig | None = None,
    ) -> None:
        self.policy_layer = policy_layer
        self.config = config or RLRiskExecutionServiceConfig()
        self.logger = logging.getLogger(self.__class__.__name__)

    @property
    def is_trained(self) -> bool:
        return bool(self.policy_layer.is_trained)

    def fit(self, frame: pd.DataFrame, feature_columns: list[str]) -> None:
        self.policy_layer.fit(frame, feature_columns)

    def predict_directives(self, frame: pd.DataFrame, feature_columns: list[str]) -> pd.DataFrame:
        directives = pd.DataFrame(index=frame.index)
        directives["rl_policy_probability"] = 0.5
        directives["rl_risk_fraction"] = 1.0
        directives["rl_execution_score"] = 0.0
        directives["rl_order_slices"] = 1.0
        directives["rl_execution_style"] = "market"
        if frame.empty:
            return directives

        try:
            policy_probability = self.policy_layer.predict_probabilities(frame, feature_columns).astype(float).clip(0.0, 1.0)
        except Exception as exc:
            self.logger.warning("RL risk service fallback to neutral directives: %s", exc)
            return directives

        strength = pd.to_numeric(frame.get("model_confidence"), errors="coerce").fillna(
            pd.to_numeric(frame.get("ml_probability"), errors="coerce").sub(0.5).abs().mul(2.0).fillna(0.0)
        )
        sentiment_support = (
            np.sign(pd.to_numeric(frame.get("primary_signal"), errors="coerce").fillna(0.0))
            * pd.to_numeric(frame.get("news_sentiment_direction"), errors="coerce").fillna(0.0)
            * pd.to_numeric(frame.get("news_sentiment_confidence"), errors="coerce").fillna(0.0)
        ).clip(-1.0, 1.0)
        volatility_penalty = pd.to_numeric(frame.get("news_volatility_impact"), errors="coerce").fillna(0.0)
        volatility_penalty += (
            pd.to_numeric(frame.get("unsupervised_regime_confidence"), errors="coerce").fillna(0.0)
            * (pd.to_numeric(frame.get("unsupervised_regime_label"), errors="coerce") * 0.0)
        )
        high_vol_mask = frame.get("market_regime", pd.Series("", index=frame.index)).astype(str).eq("high_volatility")
        volatility_penalty = (volatility_penalty + high_vol_mask.astype(float) * 0.25).clip(0.0, 1.0)
        execution_score = (
            policy_probability * 0.45
            + strength.clip(0.0, 1.0) * 0.35
            + sentiment_support.clip(0.0, 1.0) * 0.20
            - volatility_penalty * 0.30
        ).clip(0.0, 1.0)
        risk_fraction = (
            float(self.config.min_fraction)
            + (float(self.config.max_fraction) - float(self.config.min_fraction)) * execution_score
        ).clip(float(self.config.min_fraction), float(self.config.max_fraction))

        slices = np.where(
            (execution_score >= float(self.config.limit_bias_threshold)) & (volatility_penalty >= 0.35),
            np.where(execution_score >= 0.82, min(int(self.config.max_slices), 3), min(int(self.config.max_slices), 2)),
            1,
        )
        execution_style = np.where(slices > 1, "staggered_limit", "market")

        directives["rl_policy_probability"] = policy_probability
        directives["rl_risk_fraction"] = pd.Series(risk_fraction, index=frame.index, dtype=float)
        directives["rl_execution_score"] = pd.Series(execution_score, index=frame.index, dtype=float)
        directives["rl_order_slices"] = pd.Series(slices, index=frame.index, dtype=float)
        directives["rl_execution_style"] = pd.Series(execution_style, index=frame.index, dtype=object)
        return directives
