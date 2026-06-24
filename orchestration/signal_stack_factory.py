from __future__ import annotations

from pathlib import Path
from typing import Any

from ml_model import CatBoostMetaModel
from models.exits.ai_exit_model import AIExitModel, AIExitModelConfig
from models.regime.ml_regime_classifier import RegimeMLClassifier, RegimeMLConfig
from models.sequence.linux_mamba3_sidecar import LinuxMamba3SequenceSidecar
from models.sequence.lstm_model import SequenceModelConfig, SequenceProbabilityModel
from models.sequence.mamba_style_director import MambaStyleDirectorConfig, MambaStyleDirectorStack
from models.sequence.multi_arch_stack import MultiArchitectureSequenceStack, MultiArchStackConfig
from models.sequence.next_gen_director import NextGenDirectorConfig, NextGenDirectorStack
from models.sequence.wsl_mamba2_sidecar import WSLMamba2SequenceSidecar
from models.sequence.xlstm_chronos_lab_director import XLSTMChronosLabDirectorConfig, XLSTMChronosLabDirectorStack
from models.tabular.tree_ensemble import TreeProbabilityEnsemble
from serving.mamba2_wsl.client import Mamba2BridgeClient
from serving.mamba3_linux.client import Mamba3BridgeClient
from signal_engine import SignalEngine
from stack_aliases import ADVANCED_STACK_FAMILIES, is_mamba_style_family


class SignalStackFactory:
    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    @property
    def config(self) -> Any:
        return self.app.config

    @property
    def root(self) -> Path:
        return self.app.root

    def build_signal_stack(self, symbol: str, timeframe: str) -> tuple[CatBoostMetaModel, SignalEngine]:
        from models.foundation.next_gen_foundation_service import NextGenFoundationConfig
        from models.rl.finrl_policy import FinRLPolicyConfig, FinRLPolicyLayer
        from serving.market_intelligence.orchestrator import MarketIntelligenceOrchestrator
        from serving.market_intelligence.risk_execution_service import (
            RLRiskExecutionService,
            RLRiskExecutionServiceConfig,
        )
        from serving.market_intelligence.sentiment_service import NewsSentimentService, SentimentServiceConfig
        from serving.market_intelligence.unsupervised_regime_service import (
            UnsupervisedRegimeService,
            UnsupervisedRegimeServiceConfig,
        )

        artifacts = self._resolved_symbol_model_artifact_paths(symbol, timeframe, self.config.stack_family)
        model_path = artifacts["catboost"]
        sequence_model_path = artifacts["sequence"]
        multi_arch_model_path = artifacts["director"]
        onnx_model_path = artifacts["onnx"]
        tree_model_path = artifacts["trees"]
        finrl_model_path = artifacts["finrl"].with_suffix("")
        meta_model = CatBoostMetaModel(
            model_path=model_path,
            layer_toggles=self.config.layer_toggles,
            feature_selection=self.config.feature_selection,
            gann_config=self.config.gann,
            model_registry=self.model_registry,
            probability_threshold=self.config.ml_probability_threshold,
            walk_forward_splits=self.config.walk_forward_splits,
            embargo_bars=self.config.embargo_bars,
            calibrate_probabilities=getattr(self.config, "probability_calibration_enabled", False),
            calibration_method=getattr(self.config, "probability_calibration_method", "isotonic"),
        )
        if self.config.sequence_backend == "multi_arch_stack":
            base_stack_config = MultiArchStackConfig(
                sequence_length=self.config.sequence_length,
                prediction_horizon=self.config.sequence_horizon,
                min_samples=self.config.sequence_min_samples,
                walk_forward_splits=self.config.walk_forward_splits,
                hidden_size=self.config.sequence_hidden_size,
                num_layers=self.config.sequence_num_layers,
                dropout=self.config.sequence_dropout,
                epochs=self.config.sequence_epochs,
                batch_size=self.config.sequence_batch_size,
                gpu_batch_size=self.config.sequence_gpu_batch_size,
                cpu_batch_size=self.config.sequence_cpu_batch_size,
                learning_rate=self.config.sequence_learning_rate,
                device=self.config.sequence_device or self.config.training_device,
                use_amp=self.config.sequence_use_amp,
                pin_memory=self.config.sequence_pin_memory,
                num_workers=self.config.sequence_num_workers,
                prefetch_factor=self.config.sequence_prefetch_factor,
                persistent_workers=self.config.sequence_persistent_workers,
                use_torch_compile=self.config.sequence_use_torch_compile,
                probability_threshold=self.config.ml_probability_threshold,
                timeframes=list(self.config.sequence_timeframes),
                architectures=self.config.active_deep_sequence_architectures(),
                use_xgboost_stacker=bool(self.config.layer_toggles.enable_xgboost_stacker),
                xgb_estimators=self.config.sequence_xgb_estimators,
                xgb_max_depth=self.config.sequence_xgb_max_depth,
                xgb_learning_rate=self.config.sequence_xgb_learning_rate,
                max_train_samples=int(getattr(self.config, "sequence_train_max_samples", 0) or 0),
                progress_callback=self._training_progress_callback,
            )
            if self.config.stack_family in ADVANCED_STACK_FAMILIES:
                foundation_sources = list(self.config.resolved_next_gen_foundation_sources())
                if self.config.stack_family in {"xlstm_chronos_lab", "mamba2_ssd_lab", "mamba3_lab"}:
                    if not foundation_sources:
                        foundation_sources = ["chronos"]
                    base_stack_config.architectures = list(base_stack_config.architectures or ["slstm"])
                    base_stack_config.use_xgboost_stacker = True
                foundation_enabled = bool(self.config.next_gen_use_foundation_features and self.config.normalized_next_gen_foundation_mode() != "disabled")
                next_gen_config = NextGenDirectorConfig(
                    base_config=base_stack_config,
                    variant=self._stack_variant(self.config.stack_family),
                    use_foundation_features=foundation_enabled,
                    foundation_sources=foundation_sources,
                    foundation_config=NextGenFoundationConfig(
                        enabled=foundation_enabled,
                        sources=foundation_sources,
                        primary_timeframe=timeframe,
                        device=self.config.next_gen_foundation_device,
                        context_length=self.config.next_gen_foundation_context_length,
                        prediction_length=self.config.next_gen_foundation_prediction_length,
                        stride=self.config.next_gen_foundation_stride,
                        max_windows=self.config.next_gen_foundation_max_windows,
                        timesfm_model_path=self.config.next_gen_timesfm_model_path,
                        chronos_model_path=self.config.next_gen_chronos_model_path,
                        chronos2_model_path=self.config.next_gen_chronos2_model_path,
                        moirai_model_path=self.config.next_gen_moirai_model_path,
                    ),
                    use_regime_router=bool(self.config.next_gen_use_regime_router),
                    regime_router_mode=self.config.next_gen_router_mode,
                    use_strict_risk_layer=bool(self.config.next_gen_use_strict_risk_layer),
                )
                if is_mamba_style_family(self.config.stack_family):
                    sequence_model = MambaStyleDirectorStack(
                        MambaStyleDirectorConfig(
                            next_gen_config=next_gen_config,
                            mamba2_core_path=artifacts.get("mamba2_core"),
                        ),
                        artifact_path=multi_arch_model_path,
                    )
                elif self.config.stack_family in {"xlstm_chronos_lab", "mamba2_ssd_lab", "mamba3_lab"}:
                    director_family = self.config.stack_family
                    director_variant = self._stack_variant(self.config.stack_family)
                    director_profile = (
                        "mamba2_ssd_wsl_director"
                        if self.config.stack_family == "mamba2_ssd_lab"
                        else ("mamba3_linux_director" if self.config.stack_family == "mamba3_lab" else "xlstm_chronos_parallel")
                    )
                    sequence_model = XLSTMChronosLabDirectorStack(
                        XLSTMChronosLabDirectorConfig(
                            next_gen_config=next_gen_config,
                            stack_family=director_family,
                            stack_variant=director_variant,
                            lab_profile=director_profile,
                            chronos_priority=self.config.stack_family not in {"mamba2_ssd_lab", "mamba3_lab"},
                        ),
                        artifact_path=multi_arch_model_path,
                    )
                else:
                    sequence_model = NextGenDirectorStack(
                        next_gen_config,
                        artifact_path=multi_arch_model_path,
                    )
            else:
                sequence_model = MultiArchitectureSequenceStack(
                    base_stack_config,
                    artifact_path=multi_arch_model_path,
                )
        else:
            sequence_model = SequenceProbabilityModel(
                model_path=sequence_model_path,
                config=SequenceModelConfig(
                    sequence_length=self.config.sequence_length,
                    prediction_horizon=self.config.sequence_horizon,
                    min_samples=self.config.sequence_min_samples,
                    walk_forward_splits=self.config.walk_forward_splits,
                    blend_weight=self.config.sequence_blend_weight,
                    backend=self.config.sequence_backend,
                    hidden_size=self.config.sequence_hidden_size,
                    num_layers=self.config.sequence_num_layers,
                    dropout=self.config.sequence_dropout,
                    epochs=self.config.sequence_epochs,
                    batch_size=self.config.sequence_batch_size,
                    gpu_batch_size=self.config.sequence_gpu_batch_size,
                    cpu_batch_size=self.config.sequence_cpu_batch_size,
                    learning_rate=self.config.sequence_learning_rate,
                    export_onnx=self.config.sequence_export_onnx,
                    use_onnx_inference=self.config.layer_toggles.enable_onnx_inference,
                    device=self.config.sequence_device or self.config.training_device,
                    use_amp=self.config.sequence_use_amp,
                    pin_memory=self.config.sequence_pin_memory,
                    num_workers=self.config.sequence_num_workers,
                    prefetch_factor=self.config.sequence_prefetch_factor,
                    persistent_workers=self.config.sequence_persistent_workers,
                    use_torch_compile=self.config.sequence_use_torch_compile,
                    enabled=self.config.layer_toggles.enable_sequence_models,
                ),
                model_registry=self.model_registry if self.config.layer_toggles.enable_model_registry else None,
                onnx_model_path=onnx_model_path,
            )
        if self._is_mamba2_ssd_context() or (
            self.config.normalized_experimental_foundation_runtime() == "mamba2_ssd_wsl"
            and bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False))
        ):
            sequence_model = WSLMamba2SequenceSidecar(
                sequence_model,
                artifact_path=artifacts["wsl_mamba2"],
                client=Mamba2BridgeClient(
                    host=str(getattr(self.config, "wsl_mamba2_bridge_host", "127.0.0.1") or "127.0.0.1"),
                    port=int(getattr(self.config, "wsl_mamba2_bridge_port", 8765) or 8765),
                    distro=str(getattr(self.config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
                    venv_path=str(getattr(self.config, "wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"),
                    workspace=self.root,
                    timeout_seconds=float(getattr(self.config, "wsl_mamba2_bridge_timeout_seconds", 3.0) or 3.0),
                ),
                blend_weight=self._mamba2_ssd_effective_blend_weight(),
                auto_start=True if self._is_mamba2_ssd_context() else bool(getattr(self.config, "wsl_mamba2_bridge_auto_start", False)),
                workspace=self.root,
            )
        if self._is_mamba3_context() or (
            self.config.normalized_experimental_foundation_runtime() == "mamba3_ssm_linux"
            and bool(getattr(self.config, "linux_mamba3_bridge_enabled", False))
        ):
            sequence_model = LinuxMamba3SequenceSidecar(
                sequence_model,
                artifact_path=artifacts["linux_mamba3"],
                client=Mamba3BridgeClient(
                    host=str(getattr(self.config, "linux_mamba3_bridge_host", "127.0.0.1") or "127.0.0.1"),
                    port=int(getattr(self.config, "linux_mamba3_bridge_port", 8766) or 8766),
                    distro=str(getattr(self.config, "linux_mamba3_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
                    venv_path=str(getattr(self.config, "linux_mamba3_bridge_venv_path", "~/.venvs/mamba3_bot") or "~/.venvs/mamba3_bot"),
                    workspace=self.root,
                    timeout_seconds=float(getattr(self.config, "linux_mamba3_bridge_timeout_seconds", 3.0) or 3.0),
                ),
                blend_weight=self._mamba3_effective_blend_weight(),
                auto_start=True if self._is_mamba3_context() else bool(getattr(self.config, "linux_mamba3_bridge_auto_start", False)),
                workspace=self.root,
            )
        tree_ensemble = TreeProbabilityEnsemble(tree_model_path)
        regime_ml_model = RegimeMLClassifier(
            artifacts["regime_ml"],
            config=RegimeMLConfig(
                horizon_bars=self.config.regime_ml_horizon_bars,
                min_confidence=self.config.regime_ml_min_confidence,
            ),
        )
        ai_exit_model = AIExitModel(
            artifacts["ai_exit"],
            config=AIExitModelConfig(
                horizon_bars=self.config.ai_exit_horizon_bars,
            ),
        )
        finrl_layer = FinRLPolicyLayer(
            finrl_model_path,
            config=FinRLPolicyConfig(
                total_timesteps=self.config.finrl_total_timesteps,
                reward_scaling=self.config.finrl_reward_scaling,
                cost_pct=self.config.finrl_cost_pct,
                initial_cash=self.config.backtest_initial_deposit,
                device="cpu",
                algorithm=self.config.finrl_algorithm,
                runtime=self.config.finrl_runtime,
            ),
        )
        rl_risk_layer = FinRLPolicyLayer(
            artifacts["rl_risk"].with_suffix(""),
            config=FinRLPolicyConfig(
                total_timesteps=self.config.rl_risk_total_timesteps,
                reward_scaling=self.config.rl_risk_reward_scaling,
                cost_pct=self.config.rl_risk_cost_pct,
                initial_cash=self.config.backtest_initial_deposit,
                device="cpu",
                algorithm=self.config.rl_risk_algorithm,
                runtime=self.config.rl_risk_runtime,
            ),
        )
        market_intelligence = MarketIntelligenceOrchestrator(
            sentiment_service=NewsSentimentService(
                SentimentServiceConfig(
                    model_mode=self.config.sentiment_model_mode,
                    news_feed_path=self.config.sentiment_news_feed_path,
                    finbert_model_path=self.config.sentiment_finbert_model_path,
                    finbert_model_id=self.config.sentiment_finbert_model_id,
                    allow_remote_model_download=self.config.sentiment_allow_model_download,
                    allow_insecure_ssl_fallback=self.config.sentiment_allow_insecure_ssl_fallback,
                    llm_model_path=self.config.sentiment_llm_model_path,
                    lookback_minutes=self.config.sentiment_lookback_minutes,
                    min_confidence=self.config.sentiment_min_confidence,
                ),
                ingest_service=self.news_ingest_service,
                tracked_symbols=list(self.config.symbols),
            ),
            unsupervised_regime_service=UnsupervisedRegimeService(
                artifacts["unsupervised_regime"],
                config=UnsupervisedRegimeServiceConfig(
                    method=self.config.unsupervised_regime_method,
                    states=self.config.unsupervised_regime_states,
                    min_samples=self.config.unsupervised_regime_min_samples,
                    min_confidence=self.config.unsupervised_regime_min_confidence,
                ),
            ),
            rl_risk_service=RLRiskExecutionService(
                rl_risk_layer,
                config=RLRiskExecutionServiceConfig(
                    min_fraction=self.config.rl_risk_min_fraction,
                    max_fraction=self.config.rl_risk_max_fraction,
                    max_slices=self.config.rl_execution_max_slices,
                    limit_bias_threshold=self.config.rl_execution_limit_bias_threshold,
                ),
            ),
        )
        signal_engine = SignalEngine(
            meta_model,
            config=self.config,
            layer_toggles=self.config.layer_toggles,
            feature_selection=self.config.feature_selection,
            gann_config=self.config.gann,
            sequence_model=sequence_model,
            tree_ensemble=tree_ensemble,
            regime_ml_model=regime_ml_model,
            ai_exit_model=ai_exit_model,
            finrl_layer=finrl_layer,
            market_intelligence=market_intelligence,
            sequence_blend_weight=self.config.sequence_blend_weight,
            ensemble_blend_weight=self.config.ensemble_blend_weight,
            finrl_blend_weight=self.config.finrl_blend_weight,
        )
        return meta_model, signal_engine

