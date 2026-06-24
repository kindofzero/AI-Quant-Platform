from __future__ import annotations

from pathlib import Path
from typing import Any

from models.sequence.mamba_style_director import MambaStyleDirectorConfig, MambaStyleDirectorStack
from models.sequence.multi_arch_stack import MultiArchitectureSequenceStack, MultiArchStackConfig
from models.sequence.simple_sequence_stack import SimpleSequenceConfig, SimpleSequenceStack
from models.sequence.next_gen_director import NextGenDirectorConfig, NextGenDirectorStack
from models.sequence.xlstm_chronos_lab_director import XLSTMChronosLabDirectorConfig, XLSTMChronosLabDirectorStack
from stack_aliases import ADVANCED_STACK_FAMILIES, MAMBA_STYLE_FAMILY, is_mamba_style_family


class DirectorStackFactory:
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

    def build_director_stack(self, symbol: str, timeframe: str) -> MultiArchitectureSequenceStack | SimpleSequenceStack:
        model_path = self._resolved_symbol_model_artifact_paths(symbol, timeframe, self.config.stack_family)["director"]
        if str(getattr(self.config, "training_quality_preset", "")).lower() == "production_fast" or str(getattr(self.config, "sequence_backend", "")).lower() == "light_stack":
            return SimpleSequenceStack(
                SimpleSequenceConfig(
                    sequence_length=int(getattr(self.config, "sequence_length", 128) or 128),
                    max_samples=int(getattr(self.config, "sequence_train_max_samples", 30000) or 30000),
                    use_xgboost_stacker=bool(getattr(getattr(self.config, "layer_toggles", object()), "enable_xgboost_stacker", True)),
                    random_seed=42,
                )
            )

        from models.foundation.next_gen_foundation_service import NextGenFoundationConfig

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
            stop_event=self._training_stop_event,
        )
        if self.config.stack_family in ADVANCED_STACK_FAMILIES:
            foundation_sources = list(self.config.resolved_next_gen_foundation_sources())
            if self.config.stack_family in {"xlstm_chronos_lab", "mamba2_ssd_lab"}:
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
                artifacts = self._resolved_symbol_model_artifact_paths(symbol, timeframe, MAMBA_STYLE_FAMILY)
                return MambaStyleDirectorStack(
                    MambaStyleDirectorConfig(
                        next_gen_config=next_gen_config,
                        mamba2_core_path=artifacts.get("mamba2_core"),
                    ),
                    artifact_path=model_path,
                )
            if self.config.stack_family in {"xlstm_chronos_lab", "mamba2_ssd_lab"}:
                director_profile = (
                    "mamba2_ssd_wsl_director"
                    if self.config.stack_family == "mamba2_ssd_lab"
                    else "xlstm_chronos_parallel"
                )
                return XLSTMChronosLabDirectorStack(
                    XLSTMChronosLabDirectorConfig(
                        next_gen_config=next_gen_config,
                        stack_family=self.config.stack_family,
                        stack_variant=self._stack_variant(self.config.stack_family),
                        lab_profile=director_profile,
                        chronos_priority=self.config.stack_family != "mamba2_ssd_lab",
                    ),
                    artifact_path=model_path,
                )
            return NextGenDirectorStack(
                next_gen_config,
                artifact_path=model_path,
            )
        return MultiArchitectureSequenceStack(
            base_stack_config,
            artifact_path=model_path,
        )
