from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from serving.market_intelligence.risk_execution_service import RLRiskExecutionService
    from serving.market_intelligence.sentiment_service import NewsSentimentService
    from serving.market_intelligence.unsupervised_regime_service import UnsupervisedRegimeService


@dataclass(slots=True)
class MarketIntelligenceOrchestrator:
    sentiment_service: NewsSentimentService | None = None
    unsupervised_regime_service: UnsupervisedRegimeService | None = None
    rl_risk_service: RLRiskExecutionService | None = None

    def enrich_market_context(
        self,
        *,
        symbol: str,
        frame: pd.DataFrame,
        enable_sentiment: bool,
        enable_unsupervised_regime: bool,
        train_services: bool,
        frozen_inference: bool,
    ) -> pd.DataFrame:
        enriched = frame.copy()
        if enable_sentiment and self.sentiment_service is not None:
            enriched = self.sentiment_service.annotate_frame(symbol, enriched)
        else:
            enriched["news_sentiment_direction"] = 0.0
            enriched["news_sentiment_confidence"] = 0.0
            enriched["news_volatility_impact"] = 0.0
            enriched["news_sentiment_records"] = 0.0

        if enable_unsupervised_regime and self.unsupervised_regime_service is not None:
            if not frozen_inference and (train_services or not self.unsupervised_regime_service.is_trained):
                self.unsupervised_regime_service.fit(enriched)
            labels, confidence = self.unsupervised_regime_service.predict(enriched)
            enriched["unsupervised_regime_label"] = labels.astype(str)
            enriched["unsupervised_regime_confidence"] = confidence.astype(float).clip(0.0, 1.0)
        else:
            enriched["unsupervised_regime_label"] = "neutral"
            enriched["unsupervised_regime_confidence"] = 0.0
        return enriched

    def apply_post_signal_services(
        self,
        *,
        frame: pd.DataFrame,
        feature_columns: list[str],
        enable_rl_risk: bool,
        train_services: bool,
        frozen_inference: bool,
    ) -> pd.DataFrame:
        enriched = frame.copy()
        if enable_rl_risk and self.rl_risk_service is not None:
            if not frozen_inference and (train_services or not self.rl_risk_service.is_trained):
                self.rl_risk_service.fit(enriched, feature_columns)
            directives = self.rl_risk_service.predict_directives(enriched, feature_columns)
            for column in directives.columns:
                enriched[column] = directives[column]
        else:
            enriched["rl_policy_probability"] = 0.5
            enriched["rl_risk_fraction"] = 1.0
            enriched["rl_execution_score"] = 0.0
            enriched["rl_order_slices"] = 1.0
            enriched["rl_execution_style"] = "market"
        return enriched
