from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from config import AppConfig, FeatureSelectionConfig, GannResearchConfig, LayerToggleConfig
from features.feature_pipeline import FeaturePipeline
from features.orderflow_tick_ai import ORDER_FLOW_FEATURE_COLUMNS, build_orderflow_bar_proxy_features
from features.scalper import SCALPER_FEATURE_COLUMNS, apply_scalper_confidence, build_scalper_features
from models.regime.ml_regime_classifier import REGIME_LABEL_TO_CODE
from portfolio.optimizer import apply_portfolio_optimization
from quantum.meta_learner import BayesianMetaLearner, BayesianMetaLearnerConfig, signals_from_feature_row
from quantum.risk import add_institutional_portfolio_risk_columns
from regime import RegimeDetector
from stack_aliases import is_advanced_stack_family
from strategies import compute_indicators, mean_reversion_signals, momentum_signals

if TYPE_CHECKING:
    from ml_model import CatBoostMetaModel
    from models.exits.ai_exit_model import AIExitModel
    from models.regime.ml_regime_classifier import RegimeMLClassifier
    from models.rl.finrl_policy import FinRLPolicyLayer
    from models.tabular.tree_ensemble import TreeProbabilityEnsemble
    from serving.market_intelligence.orchestrator import MarketIntelligenceOrchestrator


@dataclass(slots=True)
class SignalDecision:
    symbol: str
    timestamp: pd.Timestamp
    action: str
    final_signal: int
    primary_signal: int
    strategy_name: str
    market_regime: str
    ml_probability: float
    catboost_probability: float
    tree_probability: float
    sequence_probability: float
    sequence_aligned_probability: float
    finrl_probability: float
    director_class: int
    director_signal: int
    signal_strength: float
    model_confidence: float
    model_agreement: float
    model_profile: str
    close: float
    atr: float
    volatility: float
    regime_ml_label: str
    regime_ml_confidence: float
    ai_exit_buy_hold_probability: float
    ai_exit_sell_hold_probability: float
    news_sentiment_direction: float
    news_sentiment_confidence: float
    news_volatility_impact: float
    unsupervised_regime_label: str
    unsupervised_regime_confidence: float
    rl_risk_fraction: float
    rl_order_slices: int
    rl_execution_style: str


class SignalEngine:
    def __init__(
        self,
        meta_model: CatBoostMetaModel,
        config: AppConfig | None = None,
        layer_toggles: LayerToggleConfig | None = None,
        feature_selection: FeatureSelectionConfig | None = None,
        gann_config: GannResearchConfig | None = None,
        sequence_model: Any | None = None,
        tree_ensemble: TreeProbabilityEnsemble | None = None,
        regime_ml_model: RegimeMLClassifier | None = None,
        ai_exit_model: AIExitModel | None = None,
        finrl_layer: FinRLPolicyLayer | None = None,
        market_intelligence: MarketIntelligenceOrchestrator | None = None,
        sequence_blend_weight: float = 0.35,
        ensemble_blend_weight: float = 0.20,
        finrl_blend_weight: float = 0.15,
    ) -> None:
        self.meta_model = meta_model
        self.config = config if config is not None else getattr(meta_model, "config", None)
        self.layer_toggles = layer_toggles or LayerToggleConfig()
        self.gann_config = gann_config or GannResearchConfig()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.regime_detector = RegimeDetector()
        self.feature_pipeline = FeaturePipeline(self.layer_toggles, feature_selection, self.gann_config)
        self.sequence_model = sequence_model
        self.sequence_blend_weight = float(np.clip(sequence_blend_weight, 0.0, 0.95))
        self.tree_ensemble = tree_ensemble
        self.regime_ml_model = regime_ml_model
        self.ai_exit_model = ai_exit_model
        self.finrl_layer = finrl_layer
        self.market_intelligence = market_intelligence
        self.ensemble_blend_weight = float(np.clip(ensemble_blend_weight, 0.0, 0.8))
        self.finrl_blend_weight = float(np.clip(finrl_blend_weight, 0.0, 0.8))
        quantum_uncertainty = float(getattr(self.config, "quantum_max_ensemble_uncertainty", 0.34) or 0.34)
        quantum_min_confidence = float(getattr(self.config, "quantum_min_trade_confidence", 0.52) or 0.52)
        self.quantum_meta_learner = BayesianMetaLearner(
            BayesianMetaLearnerConfig(
                uncertainty_threshold=float(np.clip(quantum_uncertainty, 0.05, 0.95)),
                min_trade_confidence=float(np.clip(quantum_min_confidence, 0.0, 1.0)),
            )
        )
        self.latest_hud_rows: list[dict[str, Any]] = []
        self.latest_sequence_metrics: list[dict[str, float]] = []
        self.latest_sequence_runtime_info: dict[str, Any] = {}
        self.latest_meta_walk_forward_metrics: list[dict[str, float]] = []
        self._timeframe_context: dict[str, pd.DataFrame] = {}
        self._spread_gate_zscore_threshold = float(getattr(self.config, "spread_gate_zscore_threshold", 3.0) or 3.0)
        self._spread_gate_enabled = bool(getattr(self.config, "spread_gate_enabled", True))
        self._session_gate_enabled = bool(getattr(self.config, "session_gate_enabled", True))
        self._session_gate_pre_event_minutes = float(
            getattr(self.config, "session_gate_pre_event_minutes", 15.0) or 15.0
        )
        self._session_gate_filter = str(getattr(self.config, "session_gate_filter", "london_ny") or "london_ny")

    def set_multi_timeframe_context(
        self,
        symbol: str,
        primary_timeframe: str,
        timeframe_frames: dict[str, pd.DataFrame],
    ) -> None:
        self._timeframe_context = {}

        def prepare_context_frame(frame: pd.DataFrame) -> pd.DataFrame:
            prepared = self.prepare_market_data(frame)
            try:
                return self.meta_model.add_meta_features(prepared)
            except Exception as exc:
                self.logger.warning("Multi-timeframe context meta-feature enrichment failed: %s", exc)
                return prepared

        def prepare_and_repair_context(frame: pd.DataFrame) -> pd.DataFrame:
            prepared = prepare_context_frame(frame)
            return self._ensure_model_required_optional_features(prepared)

        if self.sequence_model is not None and hasattr(self.sequence_model, "set_context"):
            prepared_context = {
                timeframe: prepare_and_repair_context(frame)
                for timeframe, frame in timeframe_frames.items()
                if isinstance(frame, pd.DataFrame) and not frame.empty
            }
            self._timeframe_context = {str(key).upper(): value for key, value in prepared_context.items()}
            self.sequence_model.set_context(symbol, primary_timeframe, prepared_context)
        else:
            self._timeframe_context = {
                str(timeframe).upper(): prepare_and_repair_context(frame)
                for timeframe, frame in timeframe_frames.items()
                if isinstance(frame, pd.DataFrame) and not frame.empty
            }

    def _is_advanced_sequence_stack(self) -> bool:
        advanced_stack_family = str(getattr(self.sequence_model, "stack_family", "") or "")
        return is_advanced_stack_family(advanced_stack_family)

    def _runtime_series(self, frame: pd.DataFrame, column: str, default: float) -> pd.Series:
        value = frame.get(column)
        if isinstance(value, pd.Series):
            return pd.to_numeric(value, errors="coerce").reindex(frame.index).fillna(default).astype(float)
        return pd.Series(float(default), index=frame.index, dtype=float)

    def _aligned_context_drop_atr(self, frame: pd.DataFrame, timeframe: str, lookback: int) -> pd.Series:
        context = self._timeframe_context.get(timeframe.upper())
        if context is None or context.empty or "close" not in context.columns:
            return pd.Series(0.0, index=frame.index, dtype=float)
        context_frame = context.copy()
        if "atr" not in context_frame.columns:
            context_frame = compute_indicators(context_frame)
        atr = pd.to_numeric(context_frame.get("atr"), errors="coerce").replace(0.0, np.nan)
        drop_atr = (
            pd.to_numeric(context_frame["close"], errors="coerce")
            - pd.to_numeric(context_frame["close"], errors="coerce").shift(max(int(lookback), 1))
        ) / atr
        return drop_atr.reindex(frame.index, method="ffill").fillna(0.0).astype(float)

    def _apply_countertrend_buy_filter(self, scored: pd.DataFrame, entry_confidence_threshold: float) -> None:
        scored["countertrend_buy_blocked"] = False
        scored["countertrend_buy_reason"] = ""
        scored["countertrend_m15_drop_atr"] = 0.0
        scored["countertrend_h1_drop_atr"] = 0.0
        scored["countertrend_atr_expansion"] = 1.0
        if self.config is None or not bool(getattr(self.config, "countertrend_buy_filter_enabled", True)):
            return
        if not bool(getattr(self.config, "next_gen_use_strict_risk_layer", True)):
            return
        if scored.empty or not {"close", "atr", "final_signal", "model_confidence"}.issubset(scored.columns):
            return

        close = pd.to_numeric(scored["close"], errors="coerce")
        atr = pd.to_numeric(scored["atr"], errors="coerce").replace(0.0, np.nan)
        m15_drop_atr = ((close - close.shift(4)) / atr).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        h1_drop_atr = self._aligned_context_drop_atr(scored, "H1", lookback=2)
        atr_baseline = atr.rolling(20, min_periods=8).median()
        atr_expansion = (atr / atr_baseline.replace(0.0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(1.0)
        atr_rising = (atr_expansion >= float(getattr(self.config, "countertrend_buy_atr_expansion", 1.10) or 1.10)) | (
            (atr.diff(4) > 0) & (atr >= atr_baseline.fillna(atr))
        )

        confidence_ceiling = max(
            float(getattr(self.config, "countertrend_buy_confidence_ceiling", 0.28) or 0.28),
            float(entry_confidence_threshold) + 0.03,
        )
        m15_threshold = abs(float(getattr(self.config, "countertrend_buy_m15_drop_atr", 0.85) or 0.85))
        h1_threshold = abs(float(getattr(self.config, "countertrend_buy_h1_drop_atr", 0.35) or 0.35))
        m15_down = m15_drop_atr <= -m15_threshold
        h1_down = h1_drop_atr <= -h1_threshold
        very_strong_m15_down = m15_drop_atr <= -(m15_threshold * 1.75)
        sharp_h1_down = h1_drop_atr <= -(h1_threshold * 2.0)
        low_confidence = pd.to_numeric(scored["model_confidence"], errors="coerce").fillna(0.0) < confidence_ceiling
        block = (
            (pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int) > 0)
            & low_confidence
            & m15_down.fillna(False)
            & (
                (
                    h1_down.fillna(False)
                    & (atr_rising.fillna(False) | (m15_drop_atr <= -(m15_threshold * 1.15)).fillna(False))
                )
                | very_strong_m15_down.fillna(False)
                | (sharp_h1_down.fillna(False) & atr_rising.fillna(False))
            )
        )
        scored["countertrend_m15_drop_atr"] = m15_drop_atr.astype(float)
        scored["countertrend_h1_drop_atr"] = h1_drop_atr.astype(float)
        scored["countertrend_atr_expansion"] = atr_expansion.astype(float)
        scored["countertrend_buy_blocked"] = block.astype(bool)
        scored["countertrend_buy_reason"] = np.where(
            block,
            "BUY blocked: falling M15/H1 momentum + rising ATR + low confidence",
            "",
        )
        scored["final_signal"] = np.where(block, 0, scored["final_signal"]).astype(int)

    def _apply_bearish_reversal_sell(self, scored: pd.DataFrame) -> None:
        scored["bearish_reversal_sell_active"] = False
        scored["bearish_reversal_sell_score"] = 0
        scored["bearish_reversal_sell_reason"] = ""
        if self.config is None or not bool(getattr(self.config, "bearish_reversal_sell_enabled", False)):
            return
        if not bool(getattr(self.config, "next_gen_use_strict_risk_layer", True)):
            return
        if scored.empty or not {"close", "atr", "final_signal"}.issubset(scored.columns):
            return

        close = pd.to_numeric(scored["close"], errors="coerce")
        atr = pd.to_numeric(scored["atr"], errors="coerce").replace(0.0, np.nan)
        m15_drop_atr = (
            pd.to_numeric(
                scored.get("countertrend_m15_drop_atr", (close - close.shift(4)) / atr),
                errors="coerce",
            )
            .replace([np.inf, -np.inf], np.nan)
            .fillna(0.0)
        )
        h1_drop_atr = (
            pd.to_numeric(
                scored.get("countertrend_h1_drop_atr", self._aligned_context_drop_atr(scored, "H1", lookback=2)),
                errors="coerce",
            )
            .replace([np.inf, -np.inf], np.nan)
            .fillna(0.0)
        )
        atr_baseline = atr.rolling(20, min_periods=8).median()
        atr_expansion = (
            pd.to_numeric(
                scored.get("countertrend_atr_expansion", atr / atr_baseline.replace(0.0, np.nan)),
                errors="coerce",
            )
            .replace([np.inf, -np.inf], np.nan)
            .fillna(1.0)
        )
        ema_21 = pd.to_numeric(scored.get("ema_21", close.ewm(span=21, adjust=False).mean()), errors="coerce")
        ema_55 = pd.to_numeric(scored.get("ema_55", close.ewm(span=55, adjust=False).mean()), errors="coerce")
        rolling_low_break = close < pd.to_numeric(scored["low"], errors="coerce").rolling(
            12, min_periods=4
        ).min().shift(1)

        m15_threshold = abs(float(getattr(self.config, "bearish_reversal_sell_m15_drop_atr", 0.85) or 0.85))
        h1_threshold = abs(float(getattr(self.config, "bearish_reversal_sell_h1_drop_atr", 0.50) or 0.50))
        atr_threshold = float(getattr(self.config, "bearish_reversal_sell_atr_expansion", 1.05) or 1.05)
        score_parts = pd.DataFrame(
            {
                "m15_down": m15_drop_atr <= -m15_threshold,
                "h1_down": h1_drop_atr <= -h1_threshold,
                "atr_rising": (atr_expansion >= atr_threshold)
                | ((atr.diff(4) > 0) & (atr >= atr_baseline.fillna(atr))),
                "below_ema21": close < ema_21,
                "below_ema55": close < ema_55,
                "ema21_falling": ema_21.diff(4) < 0,
                "breakdown": rolling_low_break.fillna(False),
            },
            index=scored.index,
        ).fillna(False)
        bearish_score = score_parts.astype(int).sum(axis=1)
        min_score = max(int(getattr(self.config, "bearish_reversal_sell_min_score", 4) or 4), 3)
        current_signal = pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int)
        active = (
            (current_signal > 0)
            & (bearish_score >= min_score)
            & (m15_drop_atr <= -m15_threshold)
            & (h1_drop_atr <= -h1_threshold)
        )
        scored["bearish_reversal_sell_score"] = bearish_score.astype(int)
        scored["bearish_reversal_sell_active"] = active.astype(bool)
        scored["bearish_reversal_sell_reason"] = np.where(
            active,
            "SELL override: bearish M15/H1 momentum, rising risk context and price below trend",
            "",
        )
        scored["final_signal"] = np.where(active, -1, scored["final_signal"]).astype(int)

    def _apply_regime_ev_filter(self, scored: pd.DataFrame) -> None:
        scored["regime_ev_estimate_atr"] = 0.0
        scored["regime_ev_threshold_atr"] = 0.0
        scored["regime_ev_blocked"] = False
        scored["regime_ev_reason"] = ""
        if self.config is None or not bool(getattr(self.config, "regime_ev_filter_enabled", True)):
            return
        required = {"final_signal", "ml_probability", "model_confidence", "market_regime"}
        if scored.empty or not required.issubset(scored.columns):
            return

        final_signal = pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int)
        directional_probability = pd.to_numeric(scored["ml_probability"], errors="coerce").fillna(0.5).clip(0.0, 1.0)
        confidence = pd.to_numeric(scored["model_confidence"], errors="coerce").fillna(0.0).clip(0.0, 1.0)
        strict_gate = self._runtime_series(scored, "strict_risk_gate", 1.0).clip(0.0, 1.0)
        regime = scored["market_regime"].astype(str)

        base_reward = max(float(getattr(self.config, "take_profit_multiple", 2.4) or 2.4), 0.1)
        base_loss = max(float(getattr(self.config, "atr_stop_multiple", 1.8) or 1.8), 0.1)
        cost_atr = max(float(getattr(self.config, "regime_ev_cost_atr", 0.03) or 0.03), 0.0)
        reward_factor = pd.Series(
            np.select(
                [
                    regime == "trend",
                    regime == "mean_reversion",
                    regime == "accumulation",
                    regime == "neutral",
                    regime.isin(["high_volatility", "volatility_expansion"]),
                    regime == "manipulation",
                    regime == "news_regime",
                ],
                [1.05, 0.90, 0.92, 0.88, 0.76, 0.64, 0.68],
                default=0.90,
            ),
            index=scored.index,
            dtype=float,
        )
        loss_factor = pd.Series(
            np.select(
                [
                    regime == "trend",
                    regime == "mean_reversion",
                    regime == "accumulation",
                    regime == "neutral",
                    regime.isin(["high_volatility", "volatility_expansion"]),
                    regime == "manipulation",
                    regime == "news_regime",
                ],
                [0.96, 1.02, 1.00, 1.04, 1.18, 1.28, 1.22],
                default=1.05,
            ),
            index=scored.index,
            dtype=float,
        )
        reward_atr = base_reward * reward_factor * (0.85 + 0.30 * confidence)
        loss_atr = base_loss * loss_factor * (1.08 - 0.12 * strict_gate)
        ev_atr = directional_probability * reward_atr - (1.0 - directional_probability) * loss_atr - cost_atr

        base_threshold = max(float(getattr(self.config, "regime_ev_min_atr", 0.02) or 0.02), -1.0)
        high_risk_threshold = max(
            float(getattr(self.config, "regime_ev_high_risk_min_atr", 0.08) or 0.08), base_threshold
        )
        threshold = pd.Series(base_threshold, index=scored.index, dtype=float)
        threshold = threshold.mask(
            regime.isin(["high_volatility", "volatility_expansion", "manipulation", "news_regime"]), high_risk_threshold
        )
        threshold = threshold + (1.0 - strict_gate) * 0.05

        blocked = (final_signal != 0) & (ev_atr < threshold)
        scored["regime_ev_estimate_atr"] = ev_atr.astype(float)
        scored["regime_ev_threshold_atr"] = threshold.astype(float)
        scored["regime_ev_blocked"] = blocked.astype(bool)
        scored["regime_ev_reason"] = np.where(
            blocked,
            "Entry blocked: regime-adjusted expected value below threshold",
            "",
        )
        scored["final_signal"] = np.where(blocked, 0, final_signal).astype(int)

    def _refresh_runtime_probability_columns(self, scored: pd.DataFrame) -> None:
        ml_probability = self._runtime_series(scored, "catboost_probability", 0.5)
        if self.layer_toggles.enable_ensemble_layer and self.tree_ensemble is not None:
            ml_probability = (
                1.0 - self.ensemble_blend_weight
            ) * ml_probability + self.ensemble_blend_weight * self._runtime_series(scored, "tree_probability", 0.5)
        if self.layer_toggles.enable_sequence_models and self.sequence_model is not None:
            sequence_probability = self._runtime_series(scored, "sequence_aligned_probability", 0.5)
            if getattr(self.sequence_model, "is_final_stack", False):
                ml_probability = sequence_probability
            else:
                ml_probability = (
                    1.0 - self.sequence_blend_weight
                ) * ml_probability + self.sequence_blend_weight * sequence_probability
        if (
            self.layer_toggles.enable_finrl_layer
            and self.finrl_layer is not None
            and "finrl_probability" in scored.columns
        ):
            ml_probability = (
                1.0 - self.finrl_blend_weight
            ) * ml_probability + self.finrl_blend_weight * self._runtime_series(scored, "finrl_probability", 0.5)
        if self._is_advanced_sequence_stack():
            ml_probability = pd.Series(
                np.select(
                    [
                        self._runtime_series(scored, "director_signal", 0.0) > 0,
                        self._runtime_series(scored, "director_signal", 0.0) < 0,
                    ],
                    [
                        self._runtime_series(scored, "director_buy_probability", 0.25),
                        self._runtime_series(scored, "director_sell_probability", 0.25),
                    ],
                    default=self._runtime_series(scored, "director_hold_probability", 0.5),
                ),
                index=scored.index,
                dtype=float,
            )
            strict_gate = self._runtime_series(scored, "strict_risk_gate", 1.0).clip(0.0, 1.0)
            ml_probability = (ml_probability * strict_gate + 0.5 * (1.0 - strict_gate)).clip(0.0, 1.0)
        scored["ml_probability"] = ml_probability.clip(0.0, 1.0)
        scored["model_confidence"] = (scored["ml_probability"] - 0.5).abs() * 2.0
        if self._is_advanced_sequence_stack():
            director_probabilities = pd.DataFrame(
                {
                    "sell": self._runtime_series(scored, "director_sell_probability", 0.25),
                    "hold": self._runtime_series(scored, "director_hold_probability", 0.5),
                    "buy": self._runtime_series(scored, "director_buy_probability", 0.25),
                },
                index=scored.index,
            ).clip(0.0, 1.0)
            sorted_probabilities = np.sort(director_probabilities.to_numpy(dtype=float), axis=1)
            strict_gate = self._runtime_series(scored, "strict_risk_gate", 1.0).clip(0.0, 1.0)
            scored["model_confidence"] = (
                pd.Series(
                    sorted_probabilities[:, -1] - sorted_probabilities[:, -2],
                    index=scored.index,
                    dtype=float,
                ).clip(0.0, 1.0)
                * strict_gate
            )
        scored["model_agreement"] = 1.0 - (
            self._runtime_series(scored, "sequence_probability", 0.5)
            - self._runtime_series(scored, "catboost_probability", 0.5)
        ).abs().clip(0.0, 1.0)

    def _quantum_profile_active(self) -> bool:
        return self.config is not None and bool(getattr(self.config, "bayesian_meta_learner_enabled", True))

    def _prepare_quantum_meta_inputs(self, scored: pd.DataFrame) -> None:
        scored["catboost_buy_prob"] = self._runtime_series(scored, "catboost_probability", 0.5).clip(0.0, 1.0)
        scored["catboost_sell_prob"] = (1.0 - scored["catboost_buy_prob"]).clip(0.0, 1.0)
        scored["catboost_hold_prob"] = (1.0 - (scored["catboost_buy_prob"] - 0.5).abs() * 2.0).clip(0.0, 1.0)
        scored["catboost_confidence"] = ((scored["catboost_buy_prob"] - 0.5).abs() * 2.0).clip(0.0, 1.0)
        scored["catboost_uncertainty"] = (1.0 - scored["catboost_confidence"]).clip(0.0, 1.0)
        scored["catboost_weight"] = 1.0

        scored["tree_buy_prob"] = self._runtime_series(scored, "tree_probability", 0.5).clip(0.0, 1.0)
        scored["tree_sell_prob"] = (1.0 - scored["tree_buy_prob"]).clip(0.0, 1.0)
        scored["tree_hold_prob"] = (1.0 - (scored["tree_buy_prob"] - 0.5).abs() * 2.0).clip(0.0, 1.0)
        scored["tree_confidence"] = ((scored["tree_buy_prob"] - 0.5).abs() * 2.0).clip(0.0, 1.0)
        scored["tree_uncertainty"] = (1.0 - scored["tree_confidence"]).clip(0.0, 1.0)
        scored["tree_weight"] = 0.8 if self.layer_toggles.enable_ensemble_layer else 0.25

        if "mamba2_buy_prob" not in scored.columns:
            scored["mamba2_buy_prob"] = self._runtime_series(scored, "director_buy_probability", 0.25).clip(0.0, 1.0)
        if "mamba2_sell_prob" not in scored.columns:
            scored["mamba2_sell_prob"] = self._runtime_series(scored, "director_sell_probability", 0.25).clip(0.0, 1.0)
        if "mamba2_hold_prob" not in scored.columns:
            scored["mamba2_hold_prob"] = self._runtime_series(scored, "director_hold_probability", 0.5).clip(0.0, 1.0)
        if "mamba2_confidence" not in scored.columns:
            director_probabilities = pd.DataFrame(
                {
                    "sell": self._runtime_series(scored, "director_sell_probability", 0.25),
                    "hold": self._runtime_series(scored, "director_hold_probability", 0.5),
                    "buy": self._runtime_series(scored, "director_buy_probability", 0.25),
                },
                index=scored.index,
            ).clip(0.0, 1.0)
            sorted_probabilities = np.sort(director_probabilities.to_numpy(dtype=float), axis=1)
            scored["mamba2_confidence"] = pd.Series(
                sorted_probabilities[:, -1] - sorted_probabilities[:, -2],
                index=scored.index,
                dtype=float,
            ).clip(0.0, 1.0) * self._runtime_series(scored, "strict_risk_gate", 1.0).clip(0.0, 1.0)
        if "mamba2_uncertainty" not in scored.columns:
            scored["mamba2_uncertainty"] = (
                1.0 - pd.to_numeric(scored["mamba2_confidence"], errors="coerce").fillna(0.0)
            ).clip(0.0, 1.0)
        scored["mamba2_weight"] = 1.45 if self._is_advanced_sequence_stack() else 0.9

        foundation_direction_cols = [
            column
            for column in scored.columns
            if column.startswith("foundation_") and column.endswith("_direction_strength")
        ]
        foundation_confidence_cols = [
            column for column in scored.columns if column.startswith("foundation_") and column.endswith("_confidence")
        ]
        if foundation_direction_cols:
            scored["foundation_direction"] = (
                scored.loc[:, foundation_direction_cols]
                .apply(pd.to_numeric, errors="coerce")
                .mean(axis=1)
                .fillna(0.0)
                .clip(-1.0, 1.0)
            )
        else:
            scored["foundation_direction"] = 0.0
        if foundation_confidence_cols:
            scored["foundation_confidence"] = (
                scored.loc[:, foundation_confidence_cols]
                .apply(pd.to_numeric, errors="coerce")
                .mean(axis=1)
                .fillna(0.0)
                .clip(0.0, 1.0)
            )
        else:
            scored["foundation_confidence"] = 0.0
        scored["foundation_uncertainty"] = (1.0 - scored["foundation_confidence"]).clip(0.0, 1.0)
        scored["foundation_weight"] = 0.8

        pattern_parts = []
        for column in ("hawkes_direction", "market_graph_signal", "chart_pattern_breakout_bias"):
            if column in scored.columns:
                pattern_parts.append(pd.to_numeric(scored[column], errors="coerce").fillna(0.0).clip(-1.0, 1.0))
        if pattern_parts:
            scored["pattern_direction"] = pd.concat(pattern_parts, axis=1).mean(axis=1).fillna(0.0).clip(-1.0, 1.0)
            scored["pattern_confidence"] = (
                pd.concat([part.abs() for part in pattern_parts], axis=1).mean(axis=1).fillna(0.0).clip(0.0, 1.0)
            )
        else:
            scored["pattern_direction"] = 0.0
            scored["pattern_confidence"] = 0.0
        scored["pattern_uncertainty"] = (1.0 - scored["pattern_confidence"]).clip(0.0, 1.0)
        scored["pattern_weight"] = 0.7

        scored["rl_buy_prob"] = self._runtime_series(scored, "finrl_probability", 0.5).clip(0.0, 1.0)
        scored["rl_sell_prob"] = (1.0 - scored["rl_buy_prob"]).clip(0.0, 1.0)
        scored["rl_hold_prob"] = (1.0 - (scored["rl_buy_prob"] - 0.5).abs() * 2.0).clip(0.0, 1.0)
        scored["rl_confidence"] = ((scored["rl_buy_prob"] - 0.5).abs() * 2.0).clip(0.0, 1.0)
        scored["rl_uncertainty"] = (1.0 - scored["rl_confidence"]).clip(0.0, 1.0)
        scored["rl_weight"] = 0.45 if self.layer_toggles.enable_finrl_layer else 0.15

    def _apply_quantum_meta_learner(self, scored: pd.DataFrame) -> None:
        if not self._quantum_profile_active() or scored.empty:
            scored["quantum_signal"] = 0
            scored["quantum_confidence"] = 0.0
            scored["quantum_uncertainty"] = 1.0
            scored["quantum_position_multiplier"] = 0.0
            scored["quantum_direction_mean"] = 0.0
            return

        self._prepare_quantum_meta_inputs(scored)
        signals: list[int] = []
        confidences: list[float] = []
        uncertainties: list[float] = []
        multipliers: list[float] = []
        direction_means: list[float] = []
        reasons: list[str] = []
        regimes = scored.get("market_regime", pd.Series("unknown", index=scored.index)).astype(str)
        for row, regime in zip(scored.to_dict("records"), regimes.tolist()):
            decision = self.quantum_meta_learner.predict(signals_from_feature_row(row), regime=regime)
            signals.append(1 if decision.signal == "BUY" else -1 if decision.signal == "SELL" else 0)
            confidences.append(float(decision.confidence))
            uncertainties.append(float(decision.uncertainty))
            multipliers.append(float(decision.position_multiplier))
            direction_means.append(float(decision.quantiles.get("direction_mean", 0.0)))
            reasons.append(",".join(decision.reasons[:3]))

        scored["quantum_signal"] = pd.Series(signals, index=scored.index, dtype=int)
        scored["quantum_confidence"] = pd.Series(confidences, index=scored.index, dtype=float).clip(0.0, 1.0)
        scored["quantum_uncertainty"] = pd.Series(uncertainties, index=scored.index, dtype=float).clip(0.0, 1.0)
        scored["quantum_position_multiplier"] = pd.Series(multipliers, index=scored.index, dtype=float).clip(0.0, 1.0)
        scored["quantum_direction_mean"] = pd.Series(direction_means, index=scored.index, dtype=float).clip(-1.0, 1.0)
        scored["quantum_meta_reason"] = pd.Series(reasons, index=scored.index, dtype=object)
        scored["ensemble_uncertainty"] = scored["quantum_uncertainty"]

        quantum_probability = (
            0.5 + 0.5 * scored["quantum_direction_mean"] * scored["quantum_position_multiplier"]
        ).clip(0.0, 1.0)
        blend = float(np.clip(getattr(self.config, "quantum_meta_blend_weight", 0.35) or 0.35, 0.0, 0.8))
        scored["ml_probability"] = (
            (1.0 - blend) * pd.to_numeric(scored["ml_probability"], errors="coerce").fillna(0.5)
            + blend * quantum_probability
        ).clip(0.0, 1.0)

    def _apply_quantum_entry_confirmation(self, scored: pd.DataFrame) -> None:
        if not self._quantum_profile_active() or "quantum_signal" not in scored.columns:
            scored["quantum_entry_blocked"] = False
            scored["quantum_entry_confirmation_enabled"] = False
            return
        hard_confirmation_enabled = bool(
            self.config is not None and getattr(self.config, "quantum_institutional_profile_enabled", False)
        )
        scored["quantum_entry_confirmation_enabled"] = hard_confirmation_enabled
        if not hard_confirmation_enabled:
            scored["quantum_entry_blocked"] = False
            return
        current_signal = pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int)
        quantum_signal = pd.to_numeric(scored["quantum_signal"], errors="coerce").fillna(0).astype(int)
        blocked = (current_signal != 0) & ((quantum_signal == 0) | (quantum_signal != current_signal))
        scored["quantum_entry_blocked"] = blocked.astype(bool)
        scored["final_signal"] = np.where(blocked, 0, current_signal).astype(int)
        active_after_gate = pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int) != 0
        if "quantum_confidence" in scored.columns:
            quantum_confidence = pd.to_numeric(scored["quantum_confidence"], errors="coerce").fillna(0.0).clip(0.0, 1.0)
            scored["model_confidence"] = np.where(
                active_after_gate,
                np.minimum(pd.to_numeric(scored["model_confidence"], errors="coerce").fillna(0.0), quantum_confidence),
                scored["model_confidence"],
            )

    def _apply_quantum_portfolio_risk_overlay(self, scored: pd.DataFrame) -> pd.DataFrame:
        if self.config is None or not bool(getattr(self.config, "portfolio_risk_overlay_enabled", True)):
            scored["quantum_risk_blocked"] = False
            return scored
        if not bool(getattr(self.config, "quantum_institutional_profile_enabled", False)):
            scored["quantum_volatility_pressure"] = 1.0
            scored["quantum_confidence_gate"] = 1.0
            scored["quantum_risk_multiplier"] = 1.0
            scored["quantum_risk_blocked"] = False
            return scored
        scored = add_institutional_portfolio_risk_columns(scored, self.config)
        active_signal = pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int) != 0
        risk_multiplier = (
            pd.to_numeric(scored.get("quantum_risk_multiplier"), errors="coerce").fillna(0.0).clip(0.0, 1.0)
        )
        blocked = active_signal & (risk_multiplier <= 0.0)
        scored["quantum_risk_blocked"] = blocked.astype(bool)
        scored["final_signal"] = np.where(blocked, 0, scored["final_signal"]).astype(int)
        scored["model_confidence"] = np.where(
            active_signal,
            pd.to_numeric(scored["model_confidence"], errors="coerce").fillna(0.0).clip(0.0, 1.0) * risk_multiplier,
            scored["model_confidence"],
        )
        return scored

    def _estimate_ensemble_uncertainty(self, scored: pd.DataFrame) -> pd.Series:
        final_signal = (
            pd.to_numeric(scored.get("final_signal", pd.Series(0, index=scored.index)), errors="coerce")
            .fillna(0)
            .astype(int)
        )

        def directional_probability(probability: pd.Series) -> pd.Series:
            values = pd.to_numeric(probability, errors="coerce").reindex(scored.index).clip(0.0, 1.0)
            return pd.Series(
                np.where(final_signal > 0, values, np.where(final_signal < 0, 1.0 - values, 0.5)),
                index=scored.index,
                dtype=float,
            )

        component_probabilities: list[pd.Series] = []
        if "catboost_probability" in scored.columns:
            component_probabilities.append(directional_probability(scored["catboost_probability"]))
        if self.layer_toggles.enable_ensemble_layer and "tree_probability" in scored.columns:
            component_probabilities.append(directional_probability(scored["tree_probability"]))
        if self.layer_toggles.enable_sequence_models and "sequence_aligned_probability" in scored.columns:
            component_probabilities.append(directional_probability(scored["sequence_aligned_probability"]))
        if self.layer_toggles.enable_finrl_layer and "finrl_probability" in scored.columns:
            component_probabilities.append(directional_probability(scored["finrl_probability"]))
        if {"director_buy_probability", "director_sell_probability"}.issubset(scored.columns):
            buy = self._runtime_series(scored, "director_buy_probability", 0.25).clip(0.0, 1.0)
            sell = self._runtime_series(scored, "director_sell_probability", 0.25).clip(0.0, 1.0)
            director_directional = pd.Series(
                np.where(final_signal > 0, buy, np.where(final_signal < 0, sell, 0.5)),
                index=scored.index,
                dtype=float,
            )
            component_probabilities.append(director_directional)

        if not component_probabilities:
            scored["ensemble_uncertainty_component_count"] = 0
            return pd.Series(1.0, index=scored.index, dtype=float)

        components = pd.concat(component_probabilities, axis=1)
        scored["ensemble_uncertainty_component_count"] = components.notna().sum(axis=1).astype(int)
        directional_mean = components.mean(axis=1).fillna(0.5).clip(0.0, 1.0)
        disagreement = (components.std(axis=1, ddof=0).fillna(0.0) * 2.0).clip(0.0, 1.0)
        confidence_uncertainty = 1.0 - pd.to_numeric(
            scored.get("model_confidence", pd.Series(0.0, index=scored.index)), errors="coerce"
        ).fillna(0.0).clip(0.0, 1.0)
        directional_uncertainty = (1.0 - (directional_mean - 0.5).abs() * 2.0).clip(0.0, 1.0)
        estimated = (0.55 * confidence_uncertainty + 0.30 * disagreement + 0.15 * directional_uncertainty).clip(
            0.0, 1.0
        )
        scored["ensemble_directional_probability_mean"] = directional_mean.astype(float)
        scored["ensemble_directional_disagreement"] = disagreement.astype(float)
        scored["ensemble_uncertainty_estimated"] = estimated.astype(float)
        return estimated.astype(float)

    def _apply_ensemble_uncertainty_filter(self, scored: pd.DataFrame) -> None:
        estimated_uncertainty = self._estimate_ensemble_uncertainty(scored)
        existing_uncertainty = (
            pd.to_numeric(
                scored.get("ensemble_uncertainty", pd.Series(0.0, index=scored.index)),
                errors="coerce",
            )
            .reindex(scored.index)
            .fillna(0.0)
            .clip(0.0, 1.0)
        )
        scored["ensemble_uncertainty"] = (
            pd.concat([existing_uncertainty, estimated_uncertainty], axis=1).max(axis=1).clip(0.0, 1.0)
        )

        enabled = (
            bool(getattr(self.config, "ensemble_uncertainty_filter_enabled", False))
            if self.config is not None
            else False
        )
        threshold = (
            float(getattr(self.config, "ensemble_uncertainty_filter_max_uncertainty", 0.70) or 0.70)
            if self.config is not None
            else 0.70
        )
        min_components = (
            int(getattr(self.config, "ensemble_uncertainty_filter_min_components", 2) or 2)
            if self.config is not None
            else 2
        )
        threshold = float(np.clip(threshold, 0.0, 1.0))
        min_components = max(min_components, 1)
        active_signal = pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int) != 0
        component_count = (
            pd.to_numeric(scored.get("ensemble_uncertainty_component_count"), errors="coerce").fillna(0).astype(int)
        )
        insufficient_components = active_signal & (component_count < min_components)
        high_uncertainty = active_signal & (scored["ensemble_uncertainty"] > threshold)
        blocked = enabled & (insufficient_components | high_uncertainty)

        reason = pd.Series("", index=scored.index, dtype=object)
        reason = reason.mask(insufficient_components, "insufficient_ensemble_components")
        reason = reason.mask(
            high_uncertainty,
            np.where(
                reason.astype(str) == "", "high_ensemble_uncertainty", reason.astype(str) + ";high_ensemble_uncertainty"
            ),
        )
        scored["ensemble_uncertainty_filter_enabled"] = bool(enabled)
        scored["ensemble_uncertainty_filter_threshold"] = threshold
        scored["ensemble_uncertainty_filter_min_components"] = min_components
        scored["ensemble_uncertainty_filter_blocked"] = pd.Series(blocked, index=scored.index).astype(bool)
        scored["ensemble_uncertainty_filter_reason"] = np.where(blocked, reason, "")
        if bool(enabled):
            scored["final_signal"] = np.where(blocked, 0, scored["final_signal"]).astype(int)

    def _configured_top_down_timeframes(self) -> list[str]:
        raw_value = (
            getattr(self.config, "top_down_gate_timeframes", ["D1", "H4", "H1"])
            if self.config is not None
            else ["D1", "H4", "H1"]
        )
        if isinstance(raw_value, str):
            candidates = [part.strip().upper() for part in raw_value.replace(";", ",").split(",")]
        else:
            candidates = [str(part).strip().upper() for part in list(raw_value or [])]
        selected: list[str] = []
        for timeframe in candidates:
            if timeframe and timeframe not in selected:
                selected.append(timeframe)
        return selected or ["D1", "H4", "H1"]

    def _context_direction(self, timeframe: str, target_index: pd.Index) -> tuple[pd.Series, bool]:
        context = self._timeframe_context.get(str(timeframe).upper())
        if context is None or context.empty:
            return pd.Series(0, index=target_index, dtype=int), False
        frame = context.copy()
        if "primary_signal" in frame.columns:
            direction = np.sign(pd.to_numeric(frame["primary_signal"], errors="coerce").fillna(0.0)).astype(int)
        else:
            if "close" not in frame.columns:
                return pd.Series(0, index=target_index, dtype=int), False
            if "ema_21" not in frame.columns or "ema_55" not in frame.columns:
                frame = compute_indicators(frame)
            close = pd.to_numeric(frame["close"], errors="coerce").fillna(0.0)
            ema_fast = pd.to_numeric(frame.get("ema_21", close.ewm(span=21, adjust=False).mean()), errors="coerce")
            ema_slow = pd.to_numeric(frame.get("ema_55", close.ewm(span=55, adjust=False).mean()), errors="coerce")
            direction = np.sign(ema_fast - ema_slow).astype(int)
        aligned = pd.Series(direction, index=frame.index).sort_index().reindex(target_index, method="ffill").fillna(0)
        return pd.to_numeric(aligned, errors="coerce").fillna(0).astype(int), True

    def _apply_top_down_gate(self, scored: pd.DataFrame) -> None:
        timeframes = self._configured_top_down_timeframes()
        mode = (
            str(getattr(self.config, "top_down_gate_mode", "soft") or "soft").strip().lower()
            if self.config is not None
            else "soft"
        )
        if mode not in {"audit", "soft", "strict", "disabled", "off"}:
            mode = "soft"
        enabled = bool(getattr(self.config, "top_down_gate_enabled", False)) if self.config is not None else False
        if mode in {"disabled", "off"}:
            enabled = False
        min_agreement = (
            int(getattr(self.config, "top_down_gate_min_agreement", 2) or 2) if self.config is not None else 2
        )
        min_agreement = max(1, min(min_agreement, max(len(timeframes), 1)))

        final_signal = (
            pd.to_numeric(scored.get("final_signal", pd.Series(0, index=scored.index)), errors="coerce")
            .fillna(0)
            .astype(int)
        )
        active_signal = final_signal != 0
        agreement_count = pd.Series(0, index=scored.index, dtype=int)
        available_count = pd.Series(0, index=scored.index, dtype=int)

        for timeframe in timeframes:
            direction, available = self._context_direction(timeframe, scored.index)
            column = f"top_down_{timeframe}_direction"
            scored[column] = direction.astype(int)
            if available:
                available_count = available_count + 1
                agreement_count = agreement_count + direction.eq(final_signal).astype(int)

        required_count = len(timeframes)
        if mode == "strict":
            aligned = (available_count >= required_count) & (agreement_count >= required_count)
        else:
            aligned = (available_count >= min_agreement) & (agreement_count >= min_agreement)
        insufficient_context = active_signal & (
            available_count < (required_count if mode == "strict" else min_agreement)
        )
        disagreement = active_signal & ~aligned & ~insufficient_context
        blocked = enabled & active_signal & (disagreement | (insufficient_context & (mode == "strict")))

        reason = pd.Series("", index=scored.index, dtype=object)
        reason = reason.mask(insufficient_context, "insufficient_top_down_context")
        reason = reason.mask(disagreement, "top_down_disagreement")
        scored["top_down_gate_enabled"] = bool(enabled)
        scored["top_down_gate_mode"] = mode
        scored["top_down_gate_required_timeframes"] = ",".join(timeframes)
        scored["top_down_gate_min_agreement"] = min_agreement
        scored["top_down_gate_available_count"] = available_count.astype(int)
        scored["top_down_gate_agreement_count"] = agreement_count.astype(int)
        scored["top_down_gate_aligned"] = aligned.astype(bool)
        scored["top_down_gate_blocked"] = pd.Series(blocked, index=scored.index).astype(bool)
        scored["top_down_gate_reason"] = np.where((reason.astype(str) != "") & active_signal, reason, "")
        scored["top_down_gate_original_signal"] = final_signal.astype(int)
        if bool(enabled) and mode != "audit":
            scored["final_signal"] = np.where(blocked, 0, final_signal).astype(int)

    def prepare_market_data(self, df: pd.DataFrame) -> pd.DataFrame:
        if self.layer_toggles.enable_feature_pipeline:
            return self.feature_pipeline.build(df).frame

        frame = compute_indicators(df)
        frame = momentum_signals(frame)
        frame = mean_reversion_signals(frame)
        frame = self.regime_detector.detect(frame)

        trend_mask = frame["market_regime"] == "trend"
        mr_mask = frame["market_regime"] == "mean_reversion"
        high_vol_mask = frame["market_regime"].isin(
            ["high_volatility", "volatility_expansion", "news_regime", "manipulation"]
        )

        frame["strategy_name"] = np.select(
            [trend_mask, mr_mask, high_vol_mask],
            ["momentum", "mean_reversion", "risk_off"],
            default="blended",
        )
        frame["primary_signal"] = np.select(
            [trend_mask, mr_mask, high_vol_mask],
            [frame["momentum_signal"], frame["mean_reversion_signal"], 0],
            default=np.where(
                frame["momentum_score"].abs() >= frame["mean_reversion_score"].abs(),
                frame["momentum_signal"],
                frame["mean_reversion_signal"],
            ),
        )
        frame["signal_strength"] = np.select(
            [trend_mask, mr_mask],
            [frame["momentum_score"], frame["mean_reversion_score"]],
            default=(frame["momentum_score"] + frame["mean_reversion_score"]) / 2.0,
        )
        frame["signal_strength"] = frame["signal_strength"].fillna(0.0).clip(-1.0, 1.0)
        return frame

    def _ensure_model_required_optional_features(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Materialize optional feature groups required by the loaded CatBoost artifact."""
        required = set(getattr(self.meta_model, "model_feature_columns", []) or [])
        if self.tree_ensemble is not None:
            bundle = getattr(self.tree_ensemble, "_bundle", None)
            if isinstance(bundle, dict):
                required.update(str(column) for column in list(bundle.get("feature_columns", []) or []) if str(column))
        for component in (self.ai_exit_model, self.finrl_layer):
            required.update(
                str(column) for column in list(getattr(component, "feature_columns", []) or []) if str(column)
            )
        if self.sequence_model is not None:
            trained = getattr(self.sequence_model, "_trained_models", {}) or {}
            for tf_archs in trained.values():
                if not isinstance(tf_archs, dict):
                    continue
                for arch_bundle in tf_archs.values():
                    if not isinstance(arch_bundle, dict):
                        continue
                    required.update(
                        str(column)
                        for column in list(arch_bundle.get("feature_columns", []) or [])
                        if str(column)
                    )
        if not required:
            return frame
        missing_before = [column for column in required if column not in frame.columns]
        if missing_before and self.layer_toggles.enable_feature_pipeline:
            repair_columns = [
                column
                for column in ["time", "open", "high", "low", "close", "volume", "spread", "real_volume"]
                if column in frame.columns
            ]
            repair_source = (
                frame.loc[:, repair_columns].copy()
                if repair_columns
                else frame.loc[:, ~frame.columns.duplicated()].copy()
            )
            repair_toggles = self.layer_toggles
            if any(column.startswith("gann_") for column in missing_before):
                repair_toggles = replace(repair_toggles, enable_gann_layer=True)
            if any(column.startswith("of_") or column.startswith("micro_") for column in missing_before):
                repair_toggles = replace(repair_toggles, enable_orderflow_tick_ai_layer=True)
            if any(column.startswith("alt_") for column in missing_before):
                repair_toggles = replace(repair_toggles, enable_sentiment_service=True)
            if any(column.startswith("anom_") for column in missing_before):
                repair_toggles = replace(repair_toggles, enable_unsupervised_regime_service=True)
            repaired = (
                FeaturePipeline(
                    layer_toggles=repair_toggles,
                    feature_selection=FeatureSelectionConfig(disabled_groups=[], disabled_features=[]),
                    gann_config=self.gann_config,
                )
                .build(repair_source)
                .frame
            )
            recovered_columns = [
                column for column in missing_before if column in repaired.columns and column not in frame.columns
            ]
            if recovered_columns:
                self.logger.info(
                    "Auto-building legacy feature groups required by loaded CatBoost artifact: %s recovered.",
                    len(recovered_columns),
                )
                additions = repaired.loc[:, recovered_columns]
                frame = pd.concat([frame, additions], axis=1).copy()
        # Recover OrderFlow (of_*) features when the artifact requires them but they are
        # not present (e.g. enable_orderflow_tick_ai_layer is disabled in current config).
        missing_of = [
            column for column in ORDER_FLOW_FEATURE_COLUMNS if column in required and column not in frame.columns
        ]
        if missing_of:
            self.logger.info(
                "Auto-building OrderFlow bar-proxy features required by loaded CatBoost artifact: %s missing.",
                len(missing_of),
            )
            try:
                frame = build_orderflow_bar_proxy_features(frame).copy()
            except Exception as exc:
                self.logger.warning("Failed to auto-build OrderFlow features: %s", exc)
        # Recover swing anchored VWAP (swing_vwap_*) features when the artifact requires
        # them but the group was not run (e.g. excluded during training-era pipeline run).
        _SWING_VWAP_COLUMNS = (
            "swing_vwap_distance_atr", "swing_vwap_slope_atr", "swing_vwap_residual_z_50",
            "swing_vwap_dir", "swing_vwap_flip", "swing_vwap_anchor_age",
            "swing_vwap_anchor_distance_atr", "swing_vwap_alpha", "swing_vwap_apt",
            "swing_vwap_vol_ratio", "swing_vwap_above", "swing_vwap_pressure",
        )
        missing_vwap = [
            column for column in _SWING_VWAP_COLUMNS if column in required and column not in frame.columns
        ]
        if missing_vwap:
            self.logger.info(
                "Auto-building Swing Anchored VWAP features required by loaded CatBoost artifact: %s missing.",
                len(missing_vwap),
            )
            try:
                from features.builders.registry import _swing_anchored_vwap_stack
                frame = _swing_anchored_vwap_stack(frame).copy()
            except Exception as exc:
                self.logger.warning("Failed to auto-build Swing Anchored VWAP features: %s", exc)
        # Recover Microstructure Advanced (micro_*) features when the artifact requires
        # them but enable_orderflow_tick_ai_layer is disabled in the current config.
        _MICRO_COLUMNS = (
            "micro_order_flow_imbalance", "micro_bid_pressure", "micro_ask_pressure",
            "micro_volume_delta", "micro_tick_acceleration", "micro_spread_pressure",
        )
        missing_micro = [
            column for column in _MICRO_COLUMNS if column in required and column not in frame.columns
        ]
        if missing_micro:
            self.logger.info(
                "Auto-building Microstructure Advanced features required by loaded CatBoost artifact: %s missing.",
                len(missing_micro),
            )
            try:
                from features.builders.registry import _microstructure_advanced_stack
                frame = _microstructure_advanced_stack(frame).copy()
            except Exception as exc:
                self.logger.warning("Failed to auto-build Microstructure Advanced features: %s", exc)
        missing_scalper = [
            column for column in SCALPER_FEATURE_COLUMNS if column in required and column not in frame.columns
        ]
        if missing_scalper:
            self.logger.info(
                "Auto-building AI Scalper features required by loaded CatBoost artifact: %s missing.",
                len(missing_scalper),
            )
            frame = build_scalper_features(frame).copy()
        return frame

    def _apply_spread_volatility_gate(self, scored: pd.DataFrame) -> None:
        scored["spread_gate_blocked"] = False
        scored["spread_gate_reason"] = ""
        if not self._spread_gate_enabled:
            return
        if scored.empty:
            return
        raw_spread_zscore = scored.get("of_spread_zscore")
        if raw_spread_zscore is None:
            return
        spread_zscore = pd.to_numeric(raw_spread_zscore, errors="coerce")
        if not isinstance(spread_zscore, pd.Series):
            spread_zscore = pd.Series(spread_zscore, index=scored.index, dtype="float64")
        else:
            spread_zscore = spread_zscore.reindex(scored.index)
        if spread_zscore.isna().all():
            return
        spread_zscore = spread_zscore.fillna(0.0)
        block = spread_zscore.abs() > self._spread_gate_zscore_threshold
        scored["spread_gate_blocked"] = block.astype(bool)
        scored["spread_gate_reason"] = np.where(
            block,
            "Spread z-score " + spread_zscore.abs().round(2).astype(str) + f" > {self._spread_gate_zscore_threshold}",
            "",
        )
        current_signal = scored.get("final_signal", pd.Series(0, index=scored.index))
        scored["final_signal"] = np.where(block, 0, current_signal).astype(int)

    def _apply_session_gate(self, scored: pd.DataFrame) -> None:
        scored["session_gate_blocked"] = False
        scored["session_gate_reason"] = ""
        scored["market_session"] = "unknown"
        if not self._session_gate_enabled:
            return
        if scored.empty:
            return
        try:
            from session_gate import SessionGate

            gate = SessionGate(
                pre_event_minutes=self._session_gate_pre_event_minutes,
                session_filter=self._session_gate_filter,
            )
            time_col = None
            for candidate in ["time", "datetime", "timestamp"]:
                if candidate in scored.columns:
                    time_col = candidate
                    break
            if time_col is None and isinstance(scored.index, pd.DatetimeIndex):
                scored = scored.copy()
                scored["time"] = scored.index
                time_col = "time"
            if time_col is None:
                return
            times = pd.to_datetime(scored[time_col], errors="coerce", utc=True)
            blocked = []
            reasons = []
            sessions = []
            for t in times:
                if pd.isna(t):
                    blocked.append(False)
                    reasons.append("")
                    sessions.append("unknown")
                else:
                    result = gate.check_bar(t)
                    blocked.append(result.blocked)
                    reasons.append(result.reason)
                    sessions.append(result.session)
            scored["session_gate_blocked"] = blocked
            scored["session_gate_reason"] = reasons
            scored["market_session"] = sessions
            session_block = scored["session_gate_blocked"].astype(bool)
            current_signal = scored.get("final_signal", pd.Series(0, index=scored.index))
            scored["final_signal"] = np.where(session_block, 0, current_signal).astype(int)
        except ImportError:
            pass

    def _apply_signal_decay(self, scored: pd.DataFrame) -> None:
        scored["signal_age"] = 0
        scored["signal_decay_factor"] = 1.0
        if scored.empty:
            return
        if "primary_signal" not in scored.columns:
            return
        signal = pd.to_numeric(scored["primary_signal"], errors="coerce").fillna(0).astype(int)
        signal_change = signal.diff().abs()
        signal_groups = (signal_change > 0).cumsum()
        scored["signal_age"] = signal_groups.groupby(signal_groups).cumcount()
        decay_rate = float(getattr(self.config, "signal_decay_rate", 0.05) or 0.05)
        max_age = float(getattr(self.config, "signal_decay_max_age", 20) or 20)
        scored["signal_decay_factor"] = np.exp(-decay_rate * scored["signal_age"].clip(0, max_age))
        if "model_confidence" in scored.columns:
            original_confidence = scored["model_confidence"].copy()
            scored["model_confidence"] = (original_confidence * scored["signal_decay_factor"]).clip(0.0, 1.0)
        if "ml_probability" in scored.columns:
            ml_prob = scored["ml_probability"].copy()
            deviation_from_neutral = (ml_prob - 0.5) * scored["signal_decay_factor"]
            scored["ml_probability"] = np.clip(0.5 + deviation_from_neutral, 0.0, 1.0)

    def score_frame(
        self,
        frame: pd.DataFrame,
        train_meta_model: bool = False,
        walk_forward: bool = False,
        frozen_inference: bool = False,
    ) -> pd.DataFrame:
        scored = frame.copy()
        if self.market_intelligence is not None:
            symbol_context = str(scored.attrs.get("symbol", "") or "")
            if not symbol_context and self.config is not None and getattr(self.config, "symbols", None):
                symbol_context = str(self.config.symbols[0] or "")
            scored = self.market_intelligence.enrich_market_context(
                symbol=symbol_context,
                frame=scored,
                enable_sentiment=bool(self.layer_toggles.enable_sentiment_service),
                enable_unsupervised_regime=bool(self.layer_toggles.enable_unsupervised_regime_service),
                train_services=bool(train_meta_model),
                frozen_inference=bool(frozen_inference),
            )
            if self.layer_toggles.enable_unsupervised_regime_service:
                unsupervised_threshold = max(
                    float(getattr(self.config, "unsupervised_regime_min_confidence", 0.55) or 0.55), 0.0
                )
                scored["market_regime"] = np.where(
                    pd.to_numeric(scored.get("unsupervised_regime_confidence"), errors="coerce").fillna(0.0)
                    >= unsupervised_threshold,
                    scored.get("unsupervised_regime_label", pd.Series("neutral", index=scored.index)).astype(str),
                    scored.get("market_regime", pd.Series("neutral", index=scored.index)).astype(str),
                )
                scored["regime_code"] = (
                    scored["market_regime"]
                    .map(
                        {
                            "neutral": REGIME_LABEL_TO_CODE["neutral"],
                            "trend": REGIME_LABEL_TO_CODE["trend"],
                            "mean_reversion": REGIME_LABEL_TO_CODE["mean_reversion"],
                            "high_volatility": REGIME_LABEL_TO_CODE["high_volatility"],
                            "volatility_expansion": REGIME_LABEL_TO_CODE["volatility_expansion"],
                            "accumulation": REGIME_LABEL_TO_CODE["accumulation"],
                            "manipulation": REGIME_LABEL_TO_CODE["manipulation"],
                            "news_regime": REGIME_LABEL_TO_CODE["news_regime"],
                        }
                    )
                    .fillna(0)
                    .astype(float)
                )
        self.latest_hud_rows = []
        self.latest_sequence_metrics = []
        self.latest_sequence_runtime_info = {}
        self.latest_meta_walk_forward_metrics = []
        scored = self._ensure_model_required_optional_features(scored)
        scored_with_meta = self.meta_model.add_meta_features(scored)

        if train_meta_model:
            self.meta_model.fit(scored)

        if frozen_inference:
            previous_strict = bool(getattr(self.meta_model, "strict_inference_features", False))
            self.meta_model.strict_inference_features = True
            try:
                scored["catboost_probability"] = self.meta_model.predict_probabilities(scored)
            finally:
                self.meta_model.strict_inference_features = previous_strict
        elif walk_forward:
            walk_forward_result = self.meta_model.walk_forward_predict(
                scored,
                refit_final_model=train_meta_model,
            )
            self.latest_meta_walk_forward_metrics = list(walk_forward_result.metrics)
            scored["catboost_probability"] = walk_forward_result.probabilities
        else:
            scored["catboost_probability"] = self.meta_model.predict_probabilities(scored)

        scored["tree_probability"] = 0.5
        if self.layer_toggles.enable_ensemble_layer and self.tree_ensemble is not None:
            try:
                if frozen_inference and not self.tree_ensemble.is_trained:
                    scored["tree_probability"] = 0.5
                else:
                    if train_meta_model or not self.tree_ensemble.is_trained:
                        features, labels, _weights = self.meta_model.build_dataset(scored)
                        self.tree_ensemble.fit(features, labels)
                    scored["tree_probability"] = self.tree_ensemble.predict_probabilities(scored_with_meta)
            except Exception as exc:
                self.logger.warning("Ensemble layer fallback to neutral probability: %s", exc)
                scored["tree_probability"] = 0.5

        scored["sequence_probability"] = 0.5
        scored["sequence_aligned_probability"] = 0.5
        scored["director_class"] = 1
        scored["director_signal"] = 0
        scored["director_sell_probability"] = 0.25
        scored["director_hold_probability"] = 0.5
        scored["director_buy_probability"] = 0.25
        scored["regime_router_code"] = 0.0
        scored["regime_router_confidence"] = 0.0
        scored["strict_risk_gate"] = 1.0
        scored["strict_risk_bias"] = 0.0
        scored["regime_ml_label"] = scored.get("market_regime", pd.Series("neutral", index=scored.index)).astype(str)
        scored["regime_ml_confidence"] = 0.0
        scored["ai_exit_buy_hold_probability"] = 0.5
        scored["ai_exit_sell_hold_probability"] = 0.5
        scored["ai_exit_entry_filter_active"] = False
        scored["ai_exit_entry_blocked"] = False
        if self.layer_toggles.enable_sequence_models and self.sequence_model is not None:
            try:
                feature_columns = self.meta_model.feature_columns
                if frozen_inference:
                    try:
                        sequence_probabilities = self.sequence_model.predict_probabilities(
                            scored_with_meta,
                            feature_columns,
                            allow_refit_if_missing=False,
                        )
                    except TypeError:
                        sequence_probabilities = self.sequence_model.predict_probabilities(
                            scored_with_meta,
                            feature_columns,
                        )
                elif walk_forward:
                    sequence_result = self.sequence_model.walk_forward_predict(scored_with_meta, feature_columns)
                    sequence_probabilities = sequence_result.probabilities
                else:
                    if train_meta_model:
                        self.sequence_model.fit(scored_with_meta, feature_columns)
                    sequence_probabilities = self.sequence_model.predict_probabilities(
                        scored_with_meta, feature_columns
                    )
                scored["sequence_probability"] = sequence_probabilities
                scored["sequence_aligned_probability"] = np.where(
                    scored["primary_signal"] > 0,
                    scored["sequence_probability"],
                    np.where(scored["primary_signal"] < 0, 1.0 - scored["sequence_probability"], 0.5),
                )
                if getattr(self.sequence_model, "is_final_stack", False):
                    director_classes = getattr(self.sequence_model, "latest_director_classes", pd.Series(dtype=int))
                    if isinstance(director_classes, pd.Series) and not director_classes.empty:
                        aligned_classes = director_classes.reindex(scored.index).ffill().fillna(1).astype(int)
                        scored["director_class"] = aligned_classes
                        scored["director_signal"] = (
                            scored["director_class"].map({0: -1, 1: 0, 2: 1}).fillna(0).astype(int)
                        )
                    director_sell = getattr(
                        self.sequence_model, "latest_director_sell_probabilities", pd.Series(dtype=np.float32)
                    )
                    if isinstance(director_sell, pd.Series) and not director_sell.empty:
                        scored["director_sell_probability"] = (
                            director_sell.reindex(scored.index).ffill().fillna(0.25).astype(float)
                        )
                    director_hold = getattr(
                        self.sequence_model, "latest_director_hold_probabilities", pd.Series(dtype=np.float32)
                    )
                    if isinstance(director_hold, pd.Series) and not director_hold.empty:
                        scored["director_hold_probability"] = (
                            director_hold.reindex(scored.index).ffill().fillna(0.5).astype(float)
                        )
                    director_buy = getattr(
                        self.sequence_model, "latest_director_buy_probabilities", pd.Series(dtype=np.float32)
                    )
                    if isinstance(director_buy, pd.Series) and not director_buy.empty:
                        scored["director_buy_probability"] = (
                            director_buy.reindex(scored.index).ffill().fillna(0.25).astype(float)
                        )
                    router_codes = getattr(self.sequence_model, "latest_router_codes", pd.Series(dtype=float))
                    if isinstance(router_codes, pd.Series) and not router_codes.empty:
                        scored["regime_router_code"] = (
                            router_codes.reindex(scored.index).ffill().fillna(0.0).astype(float)
                        )
                    router_conf = getattr(self.sequence_model, "latest_router_confidence", pd.Series(dtype=float))
                    if isinstance(router_conf, pd.Series) and not router_conf.empty:
                        scored["regime_router_confidence"] = (
                            router_conf.reindex(scored.index).ffill().fillna(0.0).astype(float)
                        )
                    risk_gate = getattr(self.sequence_model, "latest_strict_risk_gate", pd.Series(dtype=float))
                    if isinstance(risk_gate, pd.Series) and not risk_gate.empty:
                        scored["strict_risk_gate"] = (
                            risk_gate.reindex(scored.index).ffill().fillna(1.0).clip(0.0, 1.0).astype(float)
                        )
                    risk_bias = getattr(self.sequence_model, "latest_strict_risk_bias", pd.Series(dtype=float))
                    if isinstance(risk_bias, pd.Series) and not risk_bias.empty:
                        scored["strict_risk_bias"] = risk_bias.reindex(scored.index).ffill().fillna(0.0).astype(float)
                self.latest_hud_rows = list(getattr(self.sequence_model, "latest_hud_rows", []))
                self.latest_sequence_metrics = list(getattr(self.sequence_model, "latest_metrics", []))
                self.latest_sequence_runtime_info = dict(getattr(self.sequence_model, "latest_runtime_info", {}) or {})
            except Exception as exc:
                self.logger.warning("Sequence layer fallback to neutral probability: %s", exc)
                scored["sequence_probability"] = 0.5
                scored["sequence_aligned_probability"] = 0.5
                scored["director_class"] = 1
                scored["director_signal"] = 0
                scored["director_sell_probability"] = 0.25
                scored["director_hold_probability"] = 0.5
                scored["director_buy_probability"] = 0.25
                scored["regime_router_code"] = 0.0
                scored["regime_router_confidence"] = 0.0
                scored["strict_risk_gate"] = 1.0
                scored["strict_risk_bias"] = 0.0
                self.latest_hud_rows = []
                self.latest_sequence_metrics = []
                self.latest_sequence_runtime_info = {
                    "sequence_layer_fallback": True,
                    "fallback_error": str(exc).splitlines()[0],
                }

        # Refresh the augmented frame after ensemble/sequence probabilities are available
        # so auxiliary AI layers can use the final runtime features rather than the
        # pre-probability snapshot from the start of score_frame().
        scored_with_meta = self.meta_model.add_meta_features(scored)

        regime_feature_columns = list(
            dict.fromkeys(self.meta_model.feature_columns + ["signal_strength", "atr", "volatility_20", "regime_code"])
        )
        if self.layer_toggles.enable_regime_ml and self.regime_ml_model is not None:
            try:
                if not frozen_inference and (train_meta_model or not self.regime_ml_model.is_trained):
                    self.regime_ml_model.fit(scored_with_meta, regime_feature_columns)
                regime_labels, regime_confidence = self.regime_ml_model.predict(scored_with_meta)
                scored["regime_ml_label"] = regime_labels.astype(str)
                scored["regime_ml_confidence"] = regime_confidence.astype(float).clip(0.0, 1.0)
                override_threshold = max(float(getattr(self.config, "regime_ml_min_confidence", 0.58) or 0.58), 0.0)
                scored["market_regime"] = np.where(
                    scored["regime_ml_confidence"] >= override_threshold,
                    scored["regime_ml_label"],
                    scored["market_regime"],
                )
                scored["regime_code"] = (
                    scored["market_regime"]
                    .map(
                        {
                            "neutral": REGIME_LABEL_TO_CODE["neutral"],
                            "trend": REGIME_LABEL_TO_CODE["trend"],
                            "mean_reversion": REGIME_LABEL_TO_CODE["mean_reversion"],
                            "high_volatility": REGIME_LABEL_TO_CODE["high_volatility"],
                            "volatility_expansion": REGIME_LABEL_TO_CODE["volatility_expansion"],
                            "accumulation": REGIME_LABEL_TO_CODE["accumulation"],
                            "manipulation": REGIME_LABEL_TO_CODE["manipulation"],
                            "news_regime": REGIME_LABEL_TO_CODE["news_regime"],
                        }
                    )
                    .fillna(0)
                    .astype(float)
                )
            except Exception as exc:
                self.logger.warning("Regime ML layer fallback to heuristic regime: %s", exc)
                scored["regime_ml_label"] = scored["market_regime"].astype(str)
                scored["regime_ml_confidence"] = 0.0

        self._refresh_runtime_probability_columns(scored)
        scored_with_meta = self.meta_model.add_meta_features(scored)

        exit_feature_columns = list(
            dict.fromkeys(
                self.meta_model.feature_columns
                + [
                    "catboost_probability",
                    "tree_probability",
                    "sequence_probability",
                    "sequence_aligned_probability",
                    "ml_probability",
                    "signal_strength",
                    "model_confidence",
                    "model_agreement",
                    "atr",
                    "volatility_20",
                    "regime_code",
                    "director_signal",
                    "strict_risk_gate",
                ]
            )
        )
        ai_exit_entry_filter_active = False
        if self.layer_toggles.enable_ai_exit_layer and self.ai_exit_model is not None:
            try:
                if not frozen_inference and (train_meta_model or not self.ai_exit_model.is_trained):
                    self.ai_exit_model.fit(scored_with_meta, exit_feature_columns)
                buy_hold_probability, sell_hold_probability = self.ai_exit_model.predict_hold_probabilities(
                    scored_with_meta
                )
                scored["ai_exit_buy_hold_probability"] = buy_hold_probability.astype(float).clip(0.0, 1.0)
                scored["ai_exit_sell_hold_probability"] = sell_hold_probability.astype(float).clip(0.0, 1.0)
                if self.ai_exit_model.is_trained:
                    exit_probabilities = pd.concat(
                        [
                            scored["ai_exit_buy_hold_probability"],
                            scored["ai_exit_sell_hold_probability"],
                        ],
                        axis=0,
                    )
                    exit_probabilities = pd.to_numeric(exit_probabilities, errors="coerce").dropna()
                    # Neutral 0.50 means "AI Exit has no opinion"; it must not block all entries.
                    ai_exit_entry_filter_active = bool(
                        not exit_probabilities.empty and (exit_probabilities.sub(0.5).abs() > 1e-6).any()
                    )
            except Exception as exc:
                self.logger.warning("AI exit layer fallback to neutral hold probability: %s", exc)
                scored["ai_exit_buy_hold_probability"] = 0.5
                scored["ai_exit_sell_hold_probability"] = 0.5
                ai_exit_entry_filter_active = False
        scored["ai_exit_entry_filter_active"] = bool(ai_exit_entry_filter_active)

        scored["finrl_probability"] = 0.5
        if self.layer_toggles.enable_finrl_layer and self.finrl_layer is not None:
            try:
                if frozen_inference and not self.finrl_layer.is_trained:
                    scored["finrl_probability"] = 0.5
                else:
                    if train_meta_model or not self.finrl_layer.is_trained:
                        self.finrl_layer.fit(scored_with_meta, self.meta_model.feature_columns)
                    scored["finrl_probability"] = self.finrl_layer.predict_probabilities(
                        scored_with_meta,
                        self.meta_model.feature_columns,
                    )
            except Exception as exc:
                self.logger.warning("FinRL layer fallback to neutral probability: %s", exc)
                scored["finrl_probability"] = 0.5

        scored["ml_probability"] = scored["catboost_probability"]
        if self.layer_toggles.enable_ensemble_layer and self.tree_ensemble is not None:
            scored["ml_probability"] = (1.0 - self.ensemble_blend_weight) * scored[
                "ml_probability"
            ] + self.ensemble_blend_weight * scored["tree_probability"]
        if self.layer_toggles.enable_sequence_models and self.sequence_model is not None:
            if getattr(self.sequence_model, "is_final_stack", False):
                scored["ml_probability"] = scored["sequence_aligned_probability"]
            else:
                scored["ml_probability"] = (1.0 - self.sequence_blend_weight) * scored[
                    "ml_probability"
                ] + self.sequence_blend_weight * scored["sequence_aligned_probability"]
        if self.layer_toggles.enable_finrl_layer and self.finrl_layer is not None:
            scored["ml_probability"] = (1.0 - self.finrl_blend_weight) * scored[
                "ml_probability"
            ] + self.finrl_blend_weight * scored["finrl_probability"]
        scored["news_sentiment_direction"] = self._runtime_series(scored, "news_sentiment_direction", 0.0).clip(
            -1.0, 1.0
        )
        scored["news_sentiment_confidence"] = self._runtime_series(scored, "news_sentiment_confidence", 0.0).clip(
            0.0, 1.0
        )
        scored["news_volatility_impact"] = self._runtime_series(scored, "news_volatility_impact", 0.0).clip(0.0, 1.0)
        if self.layer_toggles.enable_sentiment_service:
            sentiment_alignment = (
                np.sign(pd.to_numeric(scored.get("primary_signal"), errors="coerce").fillna(0.0))
                * scored["news_sentiment_direction"]
                * scored["news_sentiment_confidence"]
            ).clip(-1.0, 1.0)
            sentiment_bias = (0.08 * sentiment_alignment * (1.0 - 0.35 * scored["news_volatility_impact"])).clip(
                -0.12, 0.12
            )
            scored["ml_probability"] = np.clip(scored["ml_probability"] + sentiment_bias, 0.0, 1.0)

        if self.layer_toggles.enable_regime_ml:
            regime_factor = np.select(
                [
                    scored["market_regime"] == "trend",
                    scored["market_regime"] == "mean_reversion",
                    scored["market_regime"] == "accumulation",
                    scored["market_regime"] == "neutral",
                    scored["market_regime"].isin(["high_volatility", "volatility_expansion"]),
                    scored["market_regime"] == "manipulation",
                    scored["market_regime"] == "news_regime",
                ],
                [1.05, 1.00, 0.98, 0.95, 0.82, 0.72, 0.78],
                default=1.0,
            )
            scored["ml_probability"] = np.clip(
                0.5 + (scored["ml_probability"] - 0.5) * regime_factor,
                0.0,
                1.0,
            )
        self._apply_quantum_meta_learner(scored)
        self._apply_signal_decay(scored)

        def record_signal_stage(stage_name: str) -> None:
            if "final_signal" not in scored.columns:
                return
            scored[f"signal_after_{stage_name}"] = (
                pd.to_numeric(
                    scored["final_signal"],
                    errors="coerce",
                )
                .fillna(0)
                .astype(int)
            )

        if (
            self.layer_toggles.enable_sequence_models
            and self.sequence_model is not None
            and bool(getattr(self.sequence_model, "is_final_stack", False))
        ):
            scored["final_signal"] = scored["director_signal"].astype(int)
        else:
            scored["final_signal"] = np.where(
                (scored["primary_signal"] != 0) & (scored["ml_probability"] >= self.meta_model.probability_threshold),
                scored["primary_signal"],
                0,
            )
        record_signal_stage("director_or_primary")
        self._apply_spread_volatility_gate(scored)
        self._apply_session_gate(scored)
        advanced_stack_family = str(getattr(self.sequence_model, "stack_family", "") or "")
        is_advanced_stack = is_advanced_stack_family(advanced_stack_family)
        if is_advanced_stack:
            scored["ml_probability"] = np.select(
                [scored["director_signal"] > 0, scored["director_signal"] < 0],
                [scored["director_buy_probability"], scored["director_sell_probability"]],
                default=scored["director_hold_probability"],
            )
            scored["ml_probability"] = np.clip(
                scored["ml_probability"] * scored["strict_risk_gate"] + 0.5 * (1.0 - scored["strict_risk_gate"]),
                0.0,
                1.0,
            )
            scored["final_signal"] = np.where(scored["strict_risk_gate"] < 0.35, 0, scored["final_signal"]).astype(int)
        record_signal_stage("strict_risk")
        scored["model_confidence"] = (scored["ml_probability"] - 0.5).abs() * 2.0
        if is_advanced_stack:
            director_probabilities = (
                scored[
                    [
                        "director_sell_probability",
                        "director_hold_probability",
                        "director_buy_probability",
                    ]
                ]
                .astype(float)
                .clip(0.0, 1.0)
            )
            sorted_probabilities = np.sort(director_probabilities.to_numpy(dtype=float), axis=1)
            director_margin = pd.Series(
                sorted_probabilities[:, -1] - sorted_probabilities[:, -2],
                index=scored.index,
                dtype=float,
            ).clip(0.0, 1.0)
            scored["model_confidence"] = (director_margin * scored["strict_risk_gate"]).clip(0.0, 1.0)
        self._apply_quantum_entry_confirmation(scored)
        record_signal_stage("quantum_entry")
        entry_confidence_threshold = max(float(getattr(self.config, "entry_confidence_threshold", 0.18) or 0.18), 0.0)
        confidence_gate_blocked = (
            pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int) != 0
        ) & (pd.to_numeric(scored["model_confidence"], errors="coerce").fillna(0.0) < entry_confidence_threshold)
        scored["confidence_gate_blocked"] = confidence_gate_blocked.astype(bool)
        scored["final_signal"] = np.where(
            scored["model_confidence"] < entry_confidence_threshold,
            0,
            scored["final_signal"],
        ).astype(int)
        record_signal_stage("confidence")
        self._apply_ensemble_uncertainty_filter(scored)
        record_signal_stage("ensemble_uncertainty")
        self._apply_top_down_gate(scored)
        record_signal_stage("top_down")
        if self.layer_toggles.enable_regime_ml:
            regime_context_gate_blocked = (
                scored["market_regime"].isin(["high_volatility", "volatility_expansion", "manipulation", "news_regime"])
                & (scored["model_confidence"] < (entry_confidence_threshold + 0.08))
                & (pd.to_numeric(scored["final_signal"], errors="coerce").fillna(0).astype(int) != 0)
            )
            scored["regime_context_gate_blocked"] = regime_context_gate_blocked.astype(bool)
            scored["final_signal"] = np.where(
                scored["market_regime"].isin(["high_volatility", "volatility_expansion", "manipulation", "news_regime"])
                & (scored["model_confidence"] < (entry_confidence_threshold + 0.08)),
                0,
                scored["final_signal"],
            ).astype(int)
        else:
            scored["regime_context_gate_blocked"] = False
        record_signal_stage("regime_context")
        self._apply_countertrend_buy_filter(scored, entry_confidence_threshold)
        record_signal_stage("countertrend")
        self._apply_bearish_reversal_sell(scored)
        record_signal_stage("bearish_reversal")
        self._apply_regime_ev_filter(scored)
        record_signal_stage("regime_ev")
        if bool(getattr(self.layer_toggles, "enable_ai_scalper_layer", False)) and self.config is not None:
            scored = apply_scalper_confidence(scored, self.config)
            record_signal_stage("scalper")
        ai_exit_entry_gate_enabled = bool(getattr(self.config, "ai_exit_entry_gate_enabled", True))
        if self.layer_toggles.enable_ai_exit_layer and ai_exit_entry_gate_enabled and ai_exit_entry_filter_active:
            signals_before_ai_exit_entry_gate = scored["final_signal"].astype(int).copy()
            entry_hold_probability = np.select(
                [scored["final_signal"] > 0, scored["final_signal"] < 0],
                [scored["ai_exit_buy_hold_probability"], scored["ai_exit_sell_hold_probability"]],
                default=0.5,
            )
            ai_exit_entry_hold_threshold = max(
                float(getattr(self.config, "ai_exit_entry_hold_threshold", 0.52) or 0.52),
                0.0,
            )
            ai_exit_entry_blocked = (scored["final_signal"] != 0) & (
                entry_hold_probability < ai_exit_entry_hold_threshold
            )
            gated_signal = pd.Series(
                np.where(
                    ai_exit_entry_blocked,
                    0,
                    scored["final_signal"],
                ).astype(int),
                index=scored.index,
            )
            if (signals_before_ai_exit_entry_gate != 0).any() and not (gated_signal != 0).any():
                self.logger.warning("AI exit entry gate would block all entries; keeping base entry signals unchanged.")
                scored["ai_exit_entry_blocked"] = False
            else:
                scored["ai_exit_entry_blocked"] = ai_exit_entry_blocked
                scored["final_signal"] = gated_signal
        elif self.layer_toggles.enable_ai_exit_layer:
            scored["ai_exit_entry_blocked"] = False
        record_signal_stage("ai_exit")
        if self.market_intelligence is not None:
            scored = self.market_intelligence.apply_post_signal_services(
                frame=scored,
                feature_columns=self.meta_model.feature_columns,
                enable_rl_risk=bool(self.layer_toggles.enable_rl_risk_service),
                train_services=bool(train_meta_model),
                frozen_inference=bool(frozen_inference),
            )
            record_signal_stage("market_intelligence")
        if bool(getattr(self.layer_toggles, "enable_portfolio_optimization_layer", False)) and self.config is not None:
            scored = apply_portfolio_optimization(scored, self.config)
            record_signal_stage("portfolio")
        scored = self._apply_quantum_portfolio_risk_overlay(scored)
        record_signal_stage("quantum_portfolio_risk")
        scored["model_agreement"] = 1.0 - (scored["sequence_probability"] - scored["catboost_probability"]).abs().clip(
            0.0, 1.0
        )
        if is_advanced_stack:
            scored["model_profile"] = np.where(
                scored["strict_risk_gate"] < 0.55,
                f"{advanced_stack_family}_strict_risk",
                f"{advanced_stack_family}_director",
            )
        else:
            scored["model_profile"] = np.where(
                self.layer_toggles.enable_sequence_models
                and bool(getattr(self.sequence_model, "is_final_stack", False)),
                "deep_stack_director",
                "default",
            )
        return scored

    def analyze(
        self,
        symbol: str,
        df: pd.DataFrame,
        train_meta_model: bool = False,
        frozen_inference: bool | None = None,
    ) -> tuple[pd.DataFrame, SignalDecision]:
        frame = self.prepare_market_data(df)
        frame.attrs["symbol"] = symbol
        frame = self.score_frame(
            frame,
            train_meta_model=train_meta_model,
            walk_forward=False,
            frozen_inference=(not train_meta_model) if frozen_inference is None else bool(frozen_inference),
        )

        latest = frame.iloc[-1]
        final_signal = int(latest["final_signal"])
        action = "BUY" if final_signal > 0 else "SELL" if final_signal < 0 else "HOLD"
        decision = SignalDecision(
            symbol=symbol,
            timestamp=frame.index[-1],
            action=action,
            final_signal=final_signal,
            primary_signal=int(latest["primary_signal"]),
            strategy_name=str(latest["strategy_name"]),
            market_regime=str(latest["market_regime"]),
            ml_probability=float(latest["ml_probability"]),
            catboost_probability=float(latest["catboost_probability"]),
            tree_probability=float(latest["tree_probability"]),
            sequence_probability=float(latest["sequence_probability"]),
            sequence_aligned_probability=float(latest["sequence_aligned_probability"]),
            finrl_probability=float(latest["finrl_probability"]),
            director_class=int(latest.get("director_class", 1)),
            director_signal=int(latest.get("director_signal", final_signal)),
            signal_strength=float(latest["signal_strength"]),
            model_confidence=float(latest["model_confidence"]),
            model_agreement=float(latest["model_agreement"]),
            model_profile=str(latest["model_profile"]),
            close=float(latest["close"]),
            atr=float(latest["atr"]) if not pd.isna(latest["atr"]) else 0.0,
            volatility=float(latest["volatility_20"]) if not pd.isna(latest["volatility_20"]) else 0.0,
            regime_ml_label=str(latest.get("regime_ml_label", latest["market_regime"])),
            regime_ml_confidence=float(latest.get("regime_ml_confidence", 0.0)),
            ai_exit_buy_hold_probability=float(latest.get("ai_exit_buy_hold_probability", 0.5)),
            ai_exit_sell_hold_probability=float(latest.get("ai_exit_sell_hold_probability", 0.5)),
            news_sentiment_direction=float(latest.get("news_sentiment_direction", 0.0)),
            news_sentiment_confidence=float(latest.get("news_sentiment_confidence", 0.0)),
            news_volatility_impact=float(latest.get("news_volatility_impact", 0.0)),
            unsupervised_regime_label=str(latest.get("unsupervised_regime_label", latest["market_regime"])),
            unsupervised_regime_confidence=float(latest.get("unsupervised_regime_confidence", 0.0)),
            rl_risk_fraction=float(latest.get("rl_risk_fraction", 1.0)),
            rl_order_slices=int(float(latest.get("rl_order_slices", 1.0) or 1.0)),
            rl_execution_style=str(latest.get("rl_execution_style", "market")),
        )
        return frame, decision
