from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import traceback
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from threading import Event
from typing import Any

import numpy as np
import pandas as pd

from feature_contract import build_feature_contract
from quantum.institutional_profile import apply_institutional_training_profile, institutional_profile_enabled
from serving.mamba2_wsl.client import Mamba2BridgeClient
from training_fingerprint import training_fingerprint


class TrainingOrchestrator:
    """Owns training, recovery, and sidecar workflows extracted from TradingApplication."""

    _APP_STATE_ATTRS = {"_training_progress_callback", "_training_stop_event"}

    def __init__(self, app: Any) -> None:
        object.__setattr__(self, "app", app)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in self._APP_STATE_ATTRS:
            setattr(self.app, name, value)
            return
        object.__setattr__(self, name, value)

    def build_training_dataset_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        symbol: str,
        timeframe: str,
    ) -> dict[str, object]:
        return self.app.build_training_dataset_from_manifest(
            manifest_path=manifest_path,
            symbol=symbol,
            timeframe=timeframe,
        )

    def train_catboost_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        symbol: str,
        timeframe: str,
    ) -> dict[str, object]:
        return self.app.train_catboost_from_manifest(
            manifest_path=manifest_path,
            symbol=symbol,
            timeframe=timeframe,
        )

    def _enforce_commodity_nextgen_quality_baseline(
        self,
        *,
        symbol: str,
        timeframe: str,
        progress_callback: object | None = None,
    ) -> None:
        scenario = str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower()
        family = self._artifact_family(str(getattr(self.config, "stack_family", "") or ""))
        normalized_symbol = re.sub(r"[^A-Z0-9]", "", symbol.strip().upper())
        guarded_symbols = {"XAUUSD", "WTI", "USOIL", "XTIUSD", "WTICOUSD", "WTIUSD"}
        if normalized_symbol not in guarded_symbols or timeframe.strip().upper() != "M15":
            return
        if family != "next_gen" or scenario != "hybrid_quant_smc_lab":
            return
        if bool(getattr(self.config, "clean_retrain_enabled", False)) or self._is_full_quality_training_mode():
            return

        changed: list[str] = []
        if int(getattr(self.config, "sequence_train_max_samples", 0) or 0) != 30000:
            self.config.sequence_train_max_samples = 30000
            changed.append("max_samples=30000")
        for attr, label in (
            ("enable_timesnet_layer", "TimesNet=OFF"),
            ("enable_gru_layer", "GRU=OFF"),
            ("enable_mamba_layer", "Mamba=OFF"),
        ):
            if bool(getattr(self.config.layer_toggles, attr, False)):
                setattr(self.config.layer_toggles, attr, False)
                changed.append(label)
        if changed:
            self.logger.info(
                "Applied commodity next_gen quality baseline override | symbol=%s | %s",
                symbol,
                ", ".join(changed),
            )
            self._emit(
                progress_callback,
                {
                    "type": "status",
                    "message": f"Applied {symbol} next_gen quality baseline override: " + ", ".join(changed),
                },
            )

    def _training_quality_snapshot(self) -> dict[str, object]:
        return {
            "stack_family": self._artifact_family(str(getattr(self.config, "stack_family", "") or "")),
            "scenario": str(getattr(self.config, "selected_stack_scenario", "") or ""),
            "training_quality_preset": self._training_quality_preset_key(),
            "training_quality_mode": str(getattr(self.config, "training_quality_mode", "") or ""),
            "clean_retrain": {
                "enabled": bool(getattr(self.config, "clean_retrain_enabled", False)),
                "force_new_version": bool(getattr(self.config, "clean_retrain_force_new_version", True)),
                "ignore_existing_artifacts": bool(
                    getattr(self.config, "clean_retrain_ignore_existing_artifacts", False)
                ),
                "rebuild_feature_contract": bool(getattr(self.config, "clean_retrain_rebuild_feature_contract", False)),
                "block_activation_until_gates": bool(
                    getattr(self.config, "clean_retrain_block_activation_until_gates", False)
                ),
            },
            "layer_preset": str(getattr(self.config, "selected_layer_preset", "") or ""),
            "runtime": str(getattr(self.config, "experimental_foundation_runtime", "") or ""),
            "router": str(getattr(self.config, "next_gen_router_mode", "") or ""),
            "foundation_mode": str(getattr(self.config, "next_gen_foundation_mode", "") or ""),
            "strict_risk": bool(getattr(self.config, "next_gen_use_strict_risk_layer", False)),
            "sequence_length": int(getattr(self.config, "sequence_length", 0) or 0),
            "sequence_hidden_size": int(getattr(self.config, "sequence_hidden_size", 0) or 0),
            "sequence_epochs": int(getattr(self.config, "sequence_epochs", 0) or 0),
            "sequence_train_max_samples": int(getattr(self.config, "sequence_train_max_samples", 0) or 0),
            "sequence_gpu_batch_size": int(getattr(self.config, "sequence_gpu_batch_size", 0) or 0),
            "sequence_cpu_batch_size": int(getattr(self.config, "sequence_cpu_batch_size", 0) or 0),
            "sequence_timeframes": list(getattr(self.config, "sequence_timeframes", []) or []),
            "sequence_architectures": list(getattr(self.config, "sequence_architectures", []) or []),
            "foundation_max_windows": int(getattr(self.config, "next_gen_foundation_max_windows", 0) or 0),
            "amp": bool(getattr(self.config, "sequence_use_amp", False)),
            "pin_memory": bool(getattr(self.config, "sequence_pin_memory", False)),
            "num_workers": int(getattr(self.config, "sequence_num_workers", 0) or 0),
            "prefetch_factor": int(getattr(self.config, "sequence_prefetch_factor", 0) or 0),
            "persistent_workers": bool(getattr(self.config, "sequence_persistent_workers", False)),
            "wsl_mamba2_bridge_enabled": bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False)),
            "wsl_mamba2_train_sidecar": bool(getattr(self.config, "wsl_mamba2_train_sidecar", False)),
            "wsl_mamba2_blend_weight": float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0),
            "wsl_mamba2_training_epochs": int(getattr(self.config, "wsl_mamba2_training_epochs", 0) or 0),
            "wsl_mamba2_training_d_model": int(getattr(self.config, "wsl_mamba2_training_d_model", 0) or 0),
            "wsl_mamba2_training_max_windows": int(getattr(self.config, "wsl_mamba2_training_max_windows", 0) or 0),
            "wsl_mamba2_full_training_enabled": bool(getattr(self.config, "wsl_mamba2_full_training_enabled", False)),
            "full_quality_thresholds": {
                "min_catboost_wf_accuracy": float(
                    getattr(self.config, "full_quality_min_catboost_wf_accuracy", 0.0) or 0.0
                ),
                "min_deep_wf_accuracy": float(getattr(self.config, "full_quality_min_deep_wf_accuracy", 0.0) or 0.0),
                "min_last_wf_accuracy": float(getattr(self.config, "full_quality_min_last_wf_accuracy", 0.0) or 0.0),
                "min_backtest_score": float(getattr(self.config, "full_quality_min_backtest_score", 0.0) or 0.0),
                "min_profit_factor": float(getattr(self.config, "full_quality_min_profit_factor", 0.0) or 0.0),
                "min_win_rate": float(getattr(self.config, "full_quality_min_win_rate", 0.0) or 0.0),
                "max_drawdown_pct": float(getattr(self.config, "full_quality_max_drawdown_pct", 0.0) or 0.0),
            },
            "auto_resume_training_after_crash": bool(getattr(self.config, "auto_resume_training_after_crash", False)),
            "regime_ev_filter_enabled": bool(getattr(self.config, "regime_ev_filter_enabled", False)),
            "enable_school_factor_context": bool(getattr(self.config, "enable_school_factor_context", False)),
            "school_risk_multiplier_enabled": bool(getattr(self.config, "school_risk_multiplier_enabled", False)),
            "gann": asdict(self.config.gann),
            "layer_toggles": asdict(self.config.layer_toggles),
            "feature_selection": {
                "disabled_groups": list(getattr(self.config.feature_selection, "disabled_groups", []) or []),
                "disabled_features": list(getattr(self.config.feature_selection, "disabled_features", []) or []),
            },
        }

    def _set_training_config_value(
        self, changes: list[str], attr: str, value: object, label: str | None = None
    ) -> None:
        if not hasattr(self.config, attr):
            return
        old_value = getattr(self.config, attr)
        if old_value == value:
            return
        setattr(self.config, attr, value)
        changes.append(f"{label or attr}={value}")

    def _set_training_layer_toggle(self, changes: list[str], attr: str, value: bool, label: str | None = None) -> None:
        if not hasattr(self.config.layer_toggles, attr):
            return
        old_value = bool(getattr(self.config.layer_toggles, attr, False))
        if old_value == bool(value):
            return
        setattr(self.config.layer_toggles, attr, bool(value))
        changes.append(f"{label or attr}={'ON' if value else 'OFF'}")

    def _set_training_feature_groups(self, changes: list[str], disabled_groups: list[str]) -> None:
        ordered = list(dict.fromkeys(str(group) for group in disabled_groups if str(group).strip()))
        current = list(getattr(self.config.feature_selection, "disabled_groups", []) or [])
        if current == ordered:
            return
        self.config.feature_selection.disabled_groups = ordered
        changes.append("disabled_groups=" + ",".join(ordered if ordered else ["none"]))

    def _restore_training_contract_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        changes: list[str],
        warnings: list[str],
    ) -> None:
        try:
            manifest = self.dataset_manifest_store.load(manifest_path)
        except Exception as exc:
            warnings.append(f"manifest_contract_unavailable:{exc}")
            return

        active_layers = [
            str(layer).strip() for layer in list(getattr(manifest, "active_layers", []) or []) if str(layer).strip()
        ]
        layer_map = {
            "legacy_signal_pipeline": "use_legacy_signal_pipeline",
            "feature_pipeline": "enable_feature_pipeline",
            "gann_layer": "enable_gann_layer",
            "triple_barrier_labeling": "enable_triple_barrier_labeling",
            "meta_labeling": "enable_meta_labeling",
            "sample_weighting": "enable_sample_weighting",
            "model_registry": "enable_model_registry",
            "sequence_models": "enable_sequence_models",
            "xlstm_layer": "enable_xlstm_layer",
            "tcn_layer": "enable_tcn_layer",
            "patchtst_layer": "enable_patchtst_layer",
            "tft_layer": "enable_tft_layer",
            "timesnet_layer": "enable_timesnet_layer",
            "orderflow_tick_ai_layer": "enable_orderflow_tick_ai_layer",
            "ai_scalper_layer": "enable_ai_scalper_layer",
            "gru_layer": "enable_gru_layer",
            "mamba_layer": "enable_mamba_layer",
            "xgboost_stacker": "enable_xgboost_stacker",
            "regime_ml": "enable_regime_ml",
            "ai_exit_layer": "enable_ai_exit_layer",
            "sentiment_service": "enable_sentiment_service",
            "unsupervised_regime_service": "enable_unsupervised_regime_service",
            "rl_risk_service": "enable_rl_risk_service",
            "portfolio_optimization_layer": "enable_portfolio_optimization_layer",
            "ensemble_layer": "enable_ensemble_layer",
            "finrl_layer": "enable_finrl_layer",
            "onnx_inference": "enable_onnx_inference",
        }
        if active_layers:
            active_set = set(active_layers)
            for layer_name, toggle_attr in layer_map.items():
                self._set_training_layer_toggle(
                    changes,
                    toggle_attr,
                    layer_name in active_set,
                    f"manifest:{layer_name}",
                )
            if "gann_layer" in active_set:
                self.config.gann.enabled = True
                if str(getattr(self.config.gann, "mode", "") or "").lower() == "off":
                    self.config.gann.mode = "stacked"
                    changes.append("manifest:gann=stacked")
            elif (
                getattr(self.config.gann, "enabled", False)
                or str(getattr(self.config.gann, "mode", "") or "").lower() != "off"
            ):
                self.config.gann.enabled = False
                self.config.gann.mode = "off"
                changes.append("manifest:gann=OFF")

        feature_selection = getattr(manifest, "feature_selection", None)
        if isinstance(feature_selection, dict):
            disabled_groups = list(feature_selection.get("disabled_groups", []) or [])
        else:
            disabled_groups = list(getattr(feature_selection, "disabled_groups", []) or [])
        if disabled_groups or feature_selection is not None:
            self._set_training_feature_groups(changes, [str(group) for group in disabled_groups])

    def _lock_training_to_local_artifacts(self) -> None:
        """Prevent late network downloads once MT5 market data has been snapshotted."""
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_DATASETS_OFFLINE"] = "1"
        os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
        if bool(getattr(self.config, "training_force_local_model_files", True)):
            self.config.sentiment_allow_model_download = False
            self.config.news_ingest_enabled = False

    def _activate_training_offline_snapshot_mode(
        self,
        *,
        symbol: str,
        timeframe: str,
        source_manifest_path: Path,
        progress_callback: object | None = None,
    ) -> None:
        self._lock_training_to_local_artifacts()
        try:
            self.connector.shutdown()
        except Exception as exc:
            self.logger.warning("MT5 shutdown after training snapshot failed: %s", exc)
        self._emit(
            progress_callback,
            {
                "type": "train_stage",
                "stage_key": "offline_snapshot_ready",
                "title": "Offline Snapshot Ready",
                "status": "done",
                "percent": 48.0,
                "message": "MT5 data snapshot is complete. Training is now local/offline.",
                "detail": str(source_manifest_path.resolve()),
                "component": "offline_snapshot_ready",
            },
        )
        self._emit(
            progress_callback,
            {
                "type": "status",
                "message": (
                    f"Offline training snapshot ready for {symbol} {timeframe}. "
                    "You can disconnect the internet now; training uses local parquet/model files."
                ),
            },
        )
        self.logger.info(
            "Offline training snapshot ready | symbol=%s | timeframe=%s | manifest=%s",
            symbol,
            timeframe,
            source_manifest_path,
        )

    def _prepare_training_quality_profile(
        self,
        *,
        symbol: str,
        timeframe: str,
        manifest_path: str | Path,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        family = self._artifact_family(str(getattr(self.config, "stack_family", "") or ""))
        scenario = str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower()
        timeframe_key = timeframe.strip().upper()
        before = self._training_quality_snapshot()
        changes: list[str] = []
        warnings: list[str] = []
        quality_preset = self._training_quality_preset_key()
        full_quality = self._is_full_quality_training_mode()
        fast_quality = quality_preset == "fast"
        smoke_quality = bool(getattr(self.config, "training_smoke_test_mode", False))
        clean_retrain = bool(getattr(self.config, "clean_retrain_enabled", False))
        production_fast = quality_preset == "production_fast" or family == "production_fast"
        if production_fast:
            for attr, value in (
                ("training_quality_preset", "production_fast"),
                ("stack_family", "production_fast"),
                ("selected_stack_scenario", "production_fast_light_sequence"),
                ("selected_layer_preset", "production_fast_light_stack"),
                ("sequence_backend", "light_stack"),
                ("sequence_length", 128),
                ("sequence_epochs", 6),
                ("sequence_train_max_samples", 30000),
                ("sequence_min_samples", 640),
                ("next_gen_router_mode", "disabled"),
                ("next_gen_foundation_mode", "disabled"),
                ("next_gen_use_foundation_features", False),
                ("next_gen_use_regime_router", False),
                ("experimental_foundation_runtime", "disabled"),
                ("wsl_mamba2_bridge_enabled", False),
                ("wsl_mamba2_train_sidecar", False),
                ("wsl_mamba2_blend_weight", 0.0),
                ("linux_mamba3_bridge_enabled", False),
                ("linux_mamba3_bridge_auto_start", False),
                ("linux_mamba3_train_sidecar", False),
                ("mamba3_blend_weight", 0.0),
                ("backtest_mamba3_blend_weight", 0.0),
                ("clean_retrain_enabled", False),
                ("clean_retrain_force_new_version", False),
                ("clean_retrain_ignore_existing_artifacts", False),
                ("clean_retrain_rebuild_feature_contract", False),
                ("research_supervisor_enabled", False),
                ("quantum_institutional_profile_enabled", False),
                ("quantum_require_institutional_contract", False),
                ("bayesian_meta_learner_enabled", False),
            ):
                self._set_training_config_value(changes, attr, value)
            if list(getattr(self.config, "sequence_architectures", []) or []) != ["gru", "tcn", "mamba"]:
                self.config.sequence_architectures = ["gru", "tcn", "mamba"]
                changes.append("sequence_architectures=gru,tcn,mamba")
            if list(getattr(self.config, "next_gen_foundation_sources", []) or []):
                self.config.next_gen_foundation_sources = []
                changes.append("foundation_sources=none")
            for attr, value, label in (
                ("enable_feature_pipeline", True, "feature_pipeline"),
                ("enable_triple_barrier_labeling", True, "triple_barrier"),
                ("enable_sequence_models", True, "sequence_models"),
                ("enable_gru_layer", True, "GRU"),
                ("enable_tcn_layer", True, "TCN"),
                ("enable_mamba_layer", True, "Mamba lightweight"),
                ("enable_xgboost_stacker", True, "XGBoost stacker"),
                ("enable_xlstm_layer", False, "xLSTM"),
                ("enable_patchtst_layer", False, "PatchTST"),
                ("enable_tft_layer", False, "TFT"),
                ("enable_timesnet_layer", False, "TimesNet"),
                ("enable_orderflow_tick_ai_layer", False, "OrderFlow"),
                ("enable_finrl_layer", False, "FinRL"),
                ("enable_sentiment_service", False, "sentiment"),
                ("enable_unsupervised_regime_service", False, "unsupervised_regime"),
                ("enable_rl_risk_service", False, "rl_risk"),
            ):
                self._set_training_layer_toggle(changes, attr, value, label)
            warnings.append("production_fast safety lock active: foundation, sidecars and multi_arch research layers disabled")
            after = self._training_quality_snapshot()
            return {
                "before": before,
                "after": after,
                "changes": changes,
                "warnings": warnings,
                "institutional_profile": {},
                "manifest_path": str(manifest_path),
            }
        mamba3_quality_production = family == "mamba3_lab" and scenario == "mamba3_quality_production"
        mamba3_gann_cowan_full = family == "mamba3_lab" and scenario == "mamba3_gann_cowan_full_research"
        full_quality_sample_cap = max(
            30000, int(getattr(self.config, "full_quality_sequence_train_max_samples", 120000) or 120000)
        )
        full_quality_epochs = max(20, int(getattr(self.config, "full_quality_sequence_epochs", 36) or 36))
        full_quality_hidden = max(48, int(getattr(self.config, "full_quality_sequence_hidden_size", 96) or 96))
        full_quality_length = max(160, int(getattr(self.config, "full_quality_sequence_length", 192) or 192))
        full_quality_foundation_windows = max(
            384, int(getattr(self.config, "full_quality_foundation_max_windows", 1536) or 1536)
        )
        sequence_length = full_quality_length if full_quality else (128 if fast_quality else 160)
        sequence_hidden = full_quality_hidden if full_quality else (32 if fast_quality else 48)
        sequence_epochs = full_quality_epochs if full_quality else (12 if fast_quality else 20)
        sequence_gpu_batch = 128 if (full_quality or fast_quality) else 192
        sequence_batch = 128
        sequence_cpu_batch = 64
        sequence_sample_cap = full_quality_sample_cap if full_quality else 30000
        sequence_min_samples = 520 if fast_quality else (1000 if full_quality else 520)
        foundation_windows = full_quality_foundation_windows if full_quality else (192 if fast_quality else 384)
        if mamba3_quality_production:
            sequence_length = 160
            sequence_hidden = 64
            sequence_epochs = 20 if not fast_quality else 12
            sequence_batch = 48
            sequence_gpu_batch = 64
            sequence_cpu_batch = 48
            sequence_sample_cap = 30000
            sequence_min_samples = 640
            foundation_windows = 384
        dataloader_num_workers = 0 if mamba3_quality_production else 2
        dataloader_prefetch_factor = None if mamba3_quality_production else 2
        dataloader_persistent_workers = False if mamba3_quality_production else True
        if smoke_quality:
            sequence_length = max(8, int(getattr(self.config, "training_smoke_sequence_length", 32) or 32))
            sequence_hidden = max(8, int(getattr(self.config, "training_smoke_sequence_hidden_size", 16) or 16))
            sequence_epochs = max(1, int(getattr(self.config, "training_smoke_sequence_epochs", 1) or 1))
            sequence_gpu_batch = 16
            sequence_batch = 16
            sequence_cpu_batch = 16
            sequence_sample_cap = max(
                128, int(getattr(self.config, "training_smoke_sequence_train_max_samples", 1200) or 1200)
            )
            sequence_min_samples = max(12, int(getattr(self.config, "training_smoke_sequence_min_samples", 24) or 24))
            foundation_windows = max(1, int(getattr(self.config, "training_smoke_foundation_max_windows", 16) or 16))
            dataloader_num_workers = 0
            dataloader_prefetch_factor = None
            dataloader_persistent_workers = False
            changes.append("training_smoke_test_mode=minimal_no_promotion")
        if clean_retrain:
            for attr, value in (
                ("auto_resume_training_after_crash", False),
                ("full_quality_respect_manifest_contract", False),
                ("clean_retrain_force_new_version", True),
                ("clean_retrain_ignore_existing_artifacts", True),
                ("clean_retrain_rebuild_feature_contract", True),
                ("clean_retrain_block_activation_until_gates", True),
            ):
                self._set_training_config_value(changes, attr, value)
            changes.append(
                "clean_retrain_policy=new_version+ignore_existing_artifacts+rebuild_contract+gated_activation"
            )
        institutional_profile_report: dict[str, object] = {}
        if institutional_profile_enabled(self.config, stack_family=family):
            institutional_profile_report = apply_institutional_training_profile(self.config, changes)
            changes.append("institutional_profile=quantum_institutional_v1")

        advanced_m15 = timeframe_key == "M15" and family in {"next_gen", "mamba2_ssd_lab", "mamba3_lab", "xlstm_chronos_lab", "mamba_style"}
        if advanced_m15:
            for attr, value in (
                ("sequence_backend", "multi_arch_stack"),
                ("sequence_length", sequence_length),
                ("sequence_hidden_size", sequence_hidden),
                ("sequence_epochs", sequence_epochs),
                ("sequence_batch_size", sequence_batch),
                ("sequence_gpu_batch_size", sequence_gpu_batch),
                ("sequence_cpu_batch_size", sequence_cpu_batch),
                ("sequence_train_max_samples", sequence_sample_cap),
                ("sequence_min_samples", sequence_min_samples),
                ("sequence_use_amp", True),
                ("sequence_pin_memory", True),
                ("sequence_num_workers", dataloader_num_workers),
                ("sequence_prefetch_factor", dataloader_prefetch_factor),
                ("sequence_persistent_workers", dataloader_persistent_workers),
                ("sequence_use_torch_compile", False),
                ("next_gen_router_mode", "volatility_balance"),
                ("next_gen_use_strict_risk_layer", True),
                ("next_gen_foundation_max_windows", foundation_windows),
                ("auto_resume_training_after_crash", False),
                ("regime_ev_filter_enabled", False),
                ("enable_school_factor_context", False),
                ("school_risk_multiplier_enabled", False),
            ):
                self._set_training_config_value(changes, attr, value)
            if list(getattr(self.config, "sequence_timeframes", []) or []) != ["M15", "M30", "H1"]:
                self.config.sequence_timeframes = ["M15", "M30", "H1"]
                changes.append("sequence_timeframes=M15,M30,H1")
            target_architectures = ["slstm", "tcn", "patchtst"]
            if full_quality and not mamba3_quality_production:
                target_architectures = [
                    "tcn",
                    "tft",
                    "gru",
                    "timesnet",
                ]
            elif smoke_quality:
                target_architectures = ["tcn"]
            elif fast_quality:
                target_architectures = ["tcn", "gru"]
            if list(getattr(self.config, "sequence_architectures", []) or []) != target_architectures:
                self.config.sequence_architectures = target_architectures
                changes.append("sequence_architectures=" + ",".join(target_architectures))
            for attr, value, label in (
                ("enable_feature_pipeline", True, "feature_pipeline"),
                ("enable_triple_barrier_labeling", True, "triple_barrier"),
                ("enable_meta_labeling", True, "meta_labeling"),
                ("enable_sample_weighting", True, "sample_weighting"),
                ("enable_model_registry", True, "model_registry"),
                ("enable_sequence_models", True, "sequence_models"),
                ("enable_xlstm_layer", True, "xLSTM"),
                ("enable_tcn_layer", not smoke_quality, "TCN"),
                ("enable_patchtst_layer", not smoke_quality, "PatchTST"),
                ("enable_tft_layer", not smoke_quality, "TFT"),
                ("enable_orderflow_tick_ai_layer", not smoke_quality, "OrderFlow"),
                ("enable_xgboost_stacker", True, "XGBoost stacker"),
                ("enable_unsupervised_regime_service", True, "unsupervised_regime"),
                ("enable_rl_risk_service", not smoke_quality, "rl_risk"),
                ("enable_ensemble_layer", True, "ensemble"),
                ("enable_timesnet_layer", full_quality and not smoke_quality, "TimesNet"),
                ("enable_ai_scalper_layer", False, "AI Scalper"),
                ("enable_gru_layer", full_quality and not smoke_quality, "GRU"),
                ("enable_mamba_layer", full_quality and not smoke_quality, "Mamba"),
                ("enable_finrl_layer", full_quality and not smoke_quality, "FinRL"),
                ("enable_onnx_inference", False, "ONNX"),
            ):
                self._set_training_layer_toggle(changes, attr, value, label)
            if mamba3_quality_production:
                for attr, value, label in (
                    ("enable_tft_layer", False, "TFT"),
                    ("enable_orderflow_tick_ai_layer", False, "OrderFlow"),
                    ("enable_timesnet_layer", False, "TimesNet"),
                    ("enable_gru_layer", False, "GRU"),
                    ("enable_mamba_layer", False, "Mamba"),
                    ("enable_finrl_layer", False, "FinRL"),
                ):
                    self._set_training_layer_toggle(changes, attr, value, label)

        if family == "next_gen" and (scenario == "hybrid_quant_smc_lab" or advanced_m15):
            for attr, value in (
                (
                    "next_gen_foundation_mode",
                    "disabled" if smoke_quality else ("all" if full_quality else "chronos_only"),
                ),
                ("experimental_foundation_runtime", "disabled" if smoke_quality else "kronos"),
                ("wsl_mamba2_bridge_enabled", False),
                ("wsl_mamba2_train_sidecar", False),
                ("wsl_mamba2_blend_weight", 0.0),
                ("next_gen_use_foundation_features", False if smoke_quality else True),
            ):
                self._set_training_config_value(changes, attr, value)
            if full_quality and list(getattr(self.config, "next_gen_foundation_sources", []) or []) != [
                "timesfm",
                "chronos",
                "moirai",
            ]:
                self.config.next_gen_foundation_sources = ["timesfm", "chronos", "moirai"]
                changes.append("foundation_sources=timesfm,chronos,moirai")
            self._set_training_layer_toggle(changes, "enable_sentiment_service", True, "sentiment")
            self._set_training_layer_toggle(changes, "enable_portfolio_optimization_layer", True, "portfolio_optimizer")
            self._set_training_layer_toggle(changes, "enable_gann_layer", False, "Gann layer")
            if (
                getattr(self.config.gann, "enabled", False)
                or str(getattr(self.config.gann, "mode", "") or "").lower() != "off"
            ):
                self.config.gann.enabled = False
                self.config.gann.mode = "off"
                changes.append("gann=OFF")
            self._set_training_feature_groups(changes, [])
        elif family == "mamba2_ssd_lab":
            institutional_mamba2_profile = institutional_profile_enabled(self.config, stack_family=family)
            for attr, value in (
                ("next_gen_foundation_mode", "timesfm_chronos2_moirai" if institutional_mamba2_profile else "disabled"),
                (
                    "next_gen_use_foundation_features",
                    True
                    if institutional_mamba2_profile
                    else bool(getattr(self.config, "next_gen_use_foundation_features", False)),
                ),
                ("experimental_foundation_runtime", "mamba2_ssd_wsl"),
                ("wsl_mamba2_bridge_enabled", True),
                ("wsl_mamba2_train_sidecar", True),
                ("wsl_mamba2_blend_weight", 0.0),
                (
                    "wsl_mamba2_training_epochs",
                    max(
                        int(getattr(self.config, "wsl_mamba2_training_epochs", 4) or 4),
                        int(getattr(self.config, "full_quality_wsl_mamba2_training_epochs", 32) or 32),
                    )
                    if full_quality
                    else (12 if fast_quality else int(getattr(self.config, "wsl_mamba2_training_epochs", 4) or 4)),
                ),
                (
                    "wsl_mamba2_training_d_model",
                    int(getattr(self.config, "full_quality_wsl_mamba2_training_d_model", 192) or 192)
                    if full_quality
                    else (96 if fast_quality else int(getattr(self.config, "wsl_mamba2_training_d_model", 128) or 128)),
                ),
                (
                    "wsl_mamba2_training_batch_size",
                    int(getattr(self.config, "full_quality_wsl_mamba2_training_batch_size", 8) or 8)
                    if full_quality
                    else (
                        64 if fast_quality else int(getattr(self.config, "wsl_mamba2_training_batch_size", 64) or 64)
                    ),
                ),
                (
                    "wsl_mamba2_training_max_windows",
                    int(getattr(self.config, "full_quality_wsl_mamba2_max_windows", 120000) or 120000)
                    if full_quality
                    else 30000,
                ),
                (
                    "wsl_mamba2_sidecar_max_rows",
                    int(getattr(self.config, "full_quality_wsl_mamba2_max_rows", 160000) or 160000)
                    if full_quality
                    else 30000,
                ),
                (
                    "wsl_mamba2_full_training_max_rows",
                    int(getattr(self.config, "full_quality_wsl_mamba2_max_rows", 160000) or 160000)
                    if full_quality
                    else 30000,
                ),
                ("wsl_mamba2_full_training_enabled", bool(full_quality)),
            ):
                self._set_training_config_value(changes, attr, value)
            if smoke_quality:
                for attr, value in (
                    (
                        "wsl_mamba2_training_epochs",
                        max(1, int(getattr(self.config, "training_smoke_wsl_mamba2_training_epochs", 1) or 1)),
                    ),
                    ("wsl_mamba2_training_d_model", 32),
                    ("wsl_mamba2_training_batch_size", 16),
                    (
                        "wsl_mamba2_training_max_windows",
                        max(32, int(getattr(self.config, "training_smoke_wsl_mamba2_max_windows", 256) or 256)),
                    ),
                    (
                        "wsl_mamba2_sidecar_max_rows",
                        max(128, int(getattr(self.config, "training_smoke_wsl_mamba2_max_rows", 1200) or 1200)),
                    ),
                    (
                        "wsl_mamba2_full_training_max_rows",
                        max(128, int(getattr(self.config, "training_smoke_wsl_mamba2_max_rows", 1200) or 1200)),
                    ),
                    ("wsl_mamba2_full_training_enabled", False),
                ):
                    self._set_training_config_value(changes, attr, value)
            if institutional_mamba2_profile and list(getattr(self.config, "next_gen_foundation_sources", []) or []) != [
                "timesfm",
                "chronos2",
                "moirai",
            ]:
                self.config.next_gen_foundation_sources = ["timesfm", "chronos2", "moirai"]
                changes.append("foundation_sources=timesfm,chronos2,moirai")
            self._set_training_layer_toggle(changes, "enable_sentiment_service", True, "sentiment")
            self._set_training_layer_toggle(changes, "enable_portfolio_optimization_layer", True, "portfolio_optimizer")
            self._set_training_layer_toggle(changes, "enable_regime_ml", True, "regime_ml")
            self._set_training_layer_toggle(changes, "enable_gann_layer", True, "Gann layer")
            if (
                not getattr(self.config.gann, "enabled", False)
                or str(getattr(self.config.gann, "mode", "") or "").lower() != "stacked"
            ):
                self.config.gann.enabled = True
                self.config.gann.mode = "stacked"
                self.config.gann.apply_in_training = True
                self.config.gann.apply_in_backtest = True
                self.config.gann.apply_in_live = False
                changes.append("gann=stacked")
            self._set_training_feature_groups(
                changes,
                []
                if institutional_profile_enabled(self.config, stack_family=family)
                else [
                    "sma_context",
                    "money_flow_stack",
                    "gann_cycles_advanced_stack",
                    "alternative_data_context_stack",
                ],
            )
        elif family == "mamba3_lab":
            institutional_mamba3_profile = (
                institutional_profile_enabled(self.config, stack_family=family) and not smoke_quality
            )
            mamba3_target_blend = 0.32 if mamba3_gann_cowan_full else 0.30
            for attr, value in (
                (
                    "next_gen_foundation_mode",
                    "disabled" if smoke_quality else ("all" if institutional_mamba3_profile else "disabled"),
                ),
                (
                    "next_gen_use_foundation_features",
                    False if smoke_quality else (True if institutional_mamba3_profile else False),
                ),
                ("experimental_foundation_runtime", "mamba3_ssm_linux"),
                ("linux_mamba3_bridge_enabled", True),
                ("linux_mamba3_bridge_auto_start", True),
                ("linux_mamba3_train_sidecar", True),
                ("mamba3_blend_weight", mamba3_target_blend),
                ("backtest_mamba3_blend_weight", mamba3_target_blend),
                (
                    "linux_mamba3_training_epochs",
                    max(int(getattr(self.config, "linux_mamba3_training_epochs", 12) or 12), 24)
                    if institutional_mamba3_profile
                    else (12 if fast_quality else int(getattr(self.config, "linux_mamba3_training_epochs", 12) or 12)),
                ),
                (
                    "linux_mamba3_training_d_model",
                    max(int(getattr(self.config, "linux_mamba3_training_d_model", 96) or 96), 192)
                    if institutional_mamba3_profile
                    else (96 if fast_quality else int(getattr(self.config, "linux_mamba3_training_d_model", 96) or 96)),
                ),
                ("linux_mamba3_training_batch_size", 4),
                ("linux_mamba3_training_max_windows", 120000 if institutional_mamba3_profile else 30000),
                ("linux_mamba3_sidecar_max_rows", 160000 if institutional_mamba3_profile else 30000),
            ):
                self._set_training_config_value(changes, attr, value)
            if smoke_quality:
                for attr, value in (
                    (
                        "linux_mamba3_training_epochs",
                        max(1, int(getattr(self.config, "training_smoke_linux_mamba3_training_epochs", 1) or 1)),
                    ),
                    ("linux_mamba3_training_d_model", 64),
                    ("linux_mamba3_training_batch_size", 1),
                    (
                        "linux_mamba3_training_max_windows",
                        max(32, int(getattr(self.config, "training_smoke_linux_mamba3_max_windows", 256) or 256)),
                    ),
                    (
                        "linux_mamba3_sidecar_max_rows",
                        max(128, int(getattr(self.config, "training_smoke_linux_mamba3_max_rows", 1200) or 1200)),
                    ),
                ):
                    self._set_training_config_value(changes, attr, value)
            if institutional_mamba3_profile and list(getattr(self.config, "next_gen_foundation_sources", []) or []) != [
                "timesfm",
                "chronos",
                "moirai",
            ]:
                self.config.next_gen_foundation_sources = ["timesfm", "chronos", "moirai"]
                changes.append("foundation_sources=timesfm,chronos,moirai")
            self._set_training_layer_toggle(
                changes, "enable_sentiment_service", not mamba3_quality_production, "sentiment"
            )
            self._set_training_layer_toggle(changes, "enable_portfolio_optimization_layer", True, "portfolio_optimizer")
            self._set_training_layer_toggle(changes, "enable_regime_ml", True, "regime_ml")
            self._set_training_layer_toggle(changes, "enable_gann_layer", True, "Gann layer")
            if (
                not getattr(self.config.gann, "enabled", False)
                or str(getattr(self.config.gann, "mode", "") or "").lower() != "stacked"
            ):
                self.config.gann.enabled = True
                self.config.gann.mode = "stacked"
                self.config.gann.apply_in_training = True
                self.config.gann.apply_in_backtest = True
                self.config.gann.apply_in_live = False
                changes.append("gann=stacked")
            self._set_training_feature_groups(
                changes,
                []
                if institutional_mamba3_profile
                else (["distribution_stack", "microstructure_advanced_stack"] if mamba3_quality_production else []),
            )
        elif family == "xlstm_chronos_lab" and advanced_m15:
            for attr, value in (
                ("sequence_architectures", ["slstm", "tcn", "patchtst"]),
                ("next_gen_foundation_mode", "disabled"),
                ("next_gen_use_foundation_features", False),
                ("next_gen_use_regime_router", True),
                ("next_gen_use_strict_risk_layer", True),
                ("experimental_foundation_runtime", "disabled"),
                ("wsl_mamba2_bridge_enabled", False),
                ("wsl_mamba2_train_sidecar", False),
                ("wsl_mamba2_blend_weight", 0.0),
                ("linux_mamba3_bridge_enabled", False),
                ("linux_mamba3_train_sidecar", False),
                ("mamba3_blend_weight", 0.0),
            ):
                self._set_training_config_value(changes, attr, value)
            for attr, value, label in (
                ("enable_gann_layer", False, "Gann"),
                ("enable_orderflow_tick_ai_layer", False, "OrderFlow"),
                ("enable_ai_scalper_layer", False, "AI Scalper"),
                ("enable_sentiment_service", False, "Sentiment"),
                ("enable_tft_layer", True, "TFT"),
                ("enable_timesnet_layer", False, "TimesNet"),
                ("enable_gru_layer", False, "GRU"),
                ("enable_mamba_layer", False, "Mamba"),
                ("enable_finrl_layer", False, "FinRL"),
                ("enable_xgboost_stacker", True, "XGBoost stacker"),
                ("enable_regime_ml", True, "Regime ML"),
                ("enable_unsupervised_regime_service", True, "Unsupervised Regime"),
                ("enable_ai_exit_layer", True, "AI Exit"),
                ("enable_ensemble_layer", True, "Ensemble"),
            ):
                self._set_training_layer_toggle(changes, attr, value, label)
            self._set_training_feature_groups(changes, [])
            if (
                getattr(self.config.gann, "enabled", False)
                or str(getattr(self.config.gann, "mode", "") or "").lower() != "off"
            ):
                self.config.gann.enabled = False
                self.config.gann.mode = "off"
                changes.append("gann=OFF")
        elif family == "mamba_style" and advanced_m15:
            for attr, value in (
                ("sequence_architectures", ["slstm", "tcn", "patchtst"]),
                ("next_gen_foundation_mode", "disabled"),
                ("next_gen_use_foundation_features", False),
                ("next_gen_use_regime_router", True),
                ("next_gen_use_strict_risk_layer", True),
                ("experimental_foundation_runtime", "disabled"),
                ("wsl_mamba2_bridge_enabled", False),
                ("wsl_mamba2_train_sidecar", False),
                ("wsl_mamba2_blend_weight", 0.0),
                ("linux_mamba3_bridge_enabled", False),
                ("linux_mamba3_train_sidecar", False),
                ("mamba3_blend_weight", 0.0),
            ):
                self._set_training_config_value(changes, attr, value)
            for attr, value, label in (
                ("enable_gann_layer", False, "Gann"),
                ("enable_orderflow_tick_ai_layer", False, "OrderFlow"),
                ("enable_ai_scalper_layer", False, "AI Scalper"),
                ("enable_sentiment_service", False, "Sentiment"),
                ("enable_tft_layer", True, "TFT"),
                ("enable_timesnet_layer", False, "TimesNet"),
                ("enable_gru_layer", False, "GRU"),
                ("enable_mamba_layer", False, "Mamba"),
                ("enable_finrl_layer", False, "FinRL"),
                ("enable_xgboost_stacker", True, "XGBoost stacker"),
                ("enable_regime_ml", True, "Regime ML"),
                ("enable_unsupervised_regime_service", True, "Unsupervised Regime"),
                ("enable_ai_exit_layer", True, "AI Exit"),
                ("enable_ensemble_layer", True, "Ensemble"),
            ):
                self._set_training_layer_toggle(changes, attr, value, label)
            self._set_training_feature_groups(changes, [])
            if (
                getattr(self.config.gann, "enabled", False)
                or str(getattr(self.config.gann, "mode", "") or "").lower() != "off"
            ):
                self.config.gann.enabled = False
                self.config.gann.mode = "off"
                changes.append("gann=OFF")
        elif advanced_m15:
            warnings.append(f"no_family_specific_profile:{family}")

        if int(getattr(self.config, "sequence_gpu_batch_size", 0) or 0) > 256:
            self.config.sequence_gpu_batch_size = 256
            changes.append("sequence_gpu_batch_size=256")
        if int(getattr(self.config, "sequence_num_workers", 0) or 0) > 4:
            self.config.sequence_num_workers = 4
            changes.append("sequence_num_workers=4")

        if self._should_restore_manifest_contract_for_training() and family not in {"mamba3_lab"}:
            self._restore_training_contract_from_manifest(
                manifest_path=manifest_path,
                changes=changes,
                warnings=warnings,
            )
        elif full_quality:
            warnings.append("manifest_contract_override_skipped:full_quality")

        feature_contract = build_feature_contract(
            layer_toggles=self.config.layer_toggles,
            feature_selection=self.config.feature_selection,
            gann_config=self.config.gann,
            **self._runtime_semantic_contract_kwargs(family),
        )

        # --- Contract reconciliation: enforce disabled_groups as single source of truth ---
        # Dual-source-of-truth guard. A disabled feature group (e.g. money_flow_stack
        # -> mfi_14/obv/obv_roc_10/cci_20) must NOT leak any column into the active
        # feature contract. A leak is what later makes consumers select columns that
        # are absent from the built frame and raise a bare KeyError aborting the whole
        # model-stack training. Detect, prune, log and record any leak here at origin.
        try:
            _disabled_groups = list(feature_contract.get('disabled_groups', []) or [])
            if not _disabled_groups:
                _disabled_groups = list(getattr(self.config.feature_selection, 'disabled_groups', []) or [])
            if _disabled_groups:
                from features.builders.registry import get_default_feature_builders as _gdfb
                _group_cols = {spec.key: set(spec.columns) for spec in _gdfb()}
                _disabled_cols: set[str] = set()
                for _g in _disabled_groups:
                    _disabled_cols |= _group_cols.get(_g, set())
                _contract_cols = list(feature_contract.get('feature_columns', []) or [])
                _leaked = [c for c in _contract_cols if c in _disabled_cols]
                if _leaked:
                    _pruned = [c for c in _contract_cols if c not in _disabled_cols]
                    feature_contract['feature_columns'] = _pruned
                    if 'feature_count' in feature_contract:
                        feature_contract['feature_count'] = len(_pruned)
                    feature_contract['contract_reconciliation'] = {
                        'pruned_disabled_group_columns': _leaked,
                        'disabled_groups': list(_disabled_groups),
                    }
                    self.logger.warning(
                        'Preflight contract reconciliation: pruned %d disabled-group '
                        'column(s) that leaked into the active feature contract: %s',
                        len(_leaked), _leaked,
                    )
        except Exception as _exc:  # reconciliation must never abort training
            self.logger.warning('Preflight contract reconciliation skipped: %s', _exc)

        # --- Feature-contract drift guard (warm-start safety, option A) -------
        # If warm-start reuse is requested but the previously-active model was
        # trained on a DIFFERENT feature contract, reloading its frozen
        # sub-models raises a bare KeyError on the missing feature columns
        # (e.g. money-flow mfi_14/obv/obv_roc_10/cci_20) during warm-load.
        # Detect that drift and transparently fall back to a clean retrain for
        # THIS run (skip reuse -> train fresh sub-models). No silent zeros.
        try:
            if not bool(getattr(self.config, 'clean_retrain_ignore_existing_artifacts', False)):
                _new_cols = list(feature_contract.get('feature_columns', []) or [])
                _new_hash = str(feature_contract.get('feature_profile_hash', '') or '')
                _sym_key = re.sub(r'[^A-Z0-9]', '', str(symbol).upper())
                _status_path = self.root / 'models' / 'catalog' / 'current' / (_sym_key + '_' + str(timeframe_key) + '_stack_status.json')
                _prev_cols, _prev_hash = [], ''
                if _status_path.exists():
                    _prev = json.loads(_status_path.read_text(encoding='utf-8'))
                    _pfc = _prev.get('feature_contract', {}) if isinstance(_prev, dict) else {}
                    _prev_cols = list(_pfc.get('feature_columns', []) or [])
                    _prev_hash = str(_pfc.get('feature_profile_hash', '') or _prev.get('feature_profile_hash', '') or '')
                _drift_reason = ''
                if _prev_cols and _new_cols:
                    _missing = sorted(set(_prev_cols) - set(_new_cols))
                    if _missing:
                        _drift_reason = 'prev_model_requires_' + str(len(_missing)) + '_features_absent_from_new_contract:' + str(_missing[:6])
                elif _prev_hash and _new_hash and _prev_hash != _new_hash:
                    _drift_reason = 'feature_profile_hash_changed:prev=' + _prev_hash + ':new=' + _new_hash
                if _drift_reason:
                    self.config.clean_retrain_ignore_existing_artifacts = True
                    self.config.clean_retrain_rebuild_feature_contract = True
                    changes.append('warm_start_to_clean_retrain_on_contract_drift')
                    warnings.append('contract_drift_auto_clean:' + _drift_reason)
                    try:
                        self.logger.warning('Feature-contract drift for %s %s (%s); warm-start would reuse incompatible frozen sub-models -> auto clean retrain (fresh). Reason: %s', symbol, timeframe_key, family, _drift_reason)
                    except Exception:
                        pass
        except Exception as _drift_exc:
            try:
                warnings.append('contract_drift_check_failed:' + type(_drift_exc).__name__)
            except Exception:
                pass
        # ---------------------------------------------------------------------
        after = self._training_quality_snapshot()
        report_dir = self.root / ".runtime" / "training_preflight"
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / (
            f"{re.sub(r'[^A-Z0-9]', '', symbol.upper())}_{timeframe_key}_{family}_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "symbol": symbol,
            "timeframe": timeframe_key,
            "manifest_path": str(Path(manifest_path)),
            "family": family,
            "scenario": str(getattr(self.config, "selected_stack_scenario", "") or ""),
            "clean_retrain": {
                "enabled": bool(getattr(self.config, "clean_retrain_enabled", False)),
                "force_new_version": bool(getattr(self.config, "clean_retrain_force_new_version", True)),
                "ignore_existing_artifacts": bool(
                    getattr(self.config, "clean_retrain_ignore_existing_artifacts", False)
                ),
                "rebuild_feature_contract": bool(getattr(self.config, "clean_retrain_rebuild_feature_contract", False)),
                "block_activation_until_gates": bool(
                    getattr(self.config, "clean_retrain_block_activation_until_gates", False)
                ),
            },
            "changes": changes,
            "warnings": warnings,
            "before": before,
            "after": after,
            "feature_contract": {
                "feature_profile_hash": feature_contract.get("feature_profile_hash", ""),
                "feature_count": feature_contract.get("feature_count", 0),
                "disabled_groups": feature_contract.get("disabled_groups", []),
                "active_layers": feature_contract.get("active_layers", []),
                "institutional_profile": feature_contract.get("institutional_profile", {}),
            },
            "institutional_profile": institutional_profile_report,
        }
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        if changes:
            self.logger.info(
                "Applied training quality preflight | symbol=%s | timeframe=%s | family=%s | changes=%s | features=%s hash=%s | report=%s",
                symbol,
                timeframe_key,
                family,
                ", ".join(changes),
                feature_contract.get("feature_count", 0),
                feature_contract.get("feature_profile_hash", ""),
                report_path,
            )
            self._emit(
                progress_callback,
                {
                    "type": "status",
                    "message": (
                        f"Training preflight locked profile: {family} | "
                        f"features={feature_contract.get('feature_count', 0)} | "
                        f"hash={feature_contract.get('feature_profile_hash', '')}"
                    ),
                },
            )
        return report

    def _coerce_training_labels(self, labels: object) -> pd.Series:
        if isinstance(labels, pd.DataFrame):
            if "meta_label" in labels.columns:
                series = labels["meta_label"]
            elif "label" in labels.columns:
                series = labels["label"]
            elif len(labels.columns) == 1:
                series = labels.iloc[:, 0]
            else:
                raise ValueError(f"Cannot resolve label column from dataset columns: {list(labels.columns)}")
        elif isinstance(labels, pd.Series):
            series = labels
        else:
            series = pd.Series(labels)
        return pd.to_numeric(series, errors="coerce").fillna(0).astype(int)

    def _replace_component_payload(self, components: list[dict[str, object]], payload: dict[str, object]) -> None:
        component_name = str(payload.get("component", "") or "")
        for index, component in enumerate(components):
            if str(component.get("component", "") or "") == component_name:
                components[index] = payload
                return
        components.append(payload)

    # Optional sidecar components: failures here are downgraded to warnings and
    # do NOT block model promotion when core components are trained.
    _OPTIONAL_SIDECAR_COMPONENTS = {"wsl_mamba2_sidecar", "linux_mamba3_sidecar"}

    def _summarize_component_payloads(self, components: list[dict[str, object]]) -> tuple[str, str]:
        """Compute overall training status from component payloads.

        Optional sidecar components (``wsl_mamba2_sidecar``, ``linux_mamba3_sidecar``)
        are *not* counted as blocking errors.  If only sidecars failed but the core
        stack (catboost / deep_director / trees) is trained, the result is ``trained``
        rather than ``trained_with_warnings``.
        """
        core_components = [
            component
            for component in components
            if isinstance(component, dict)
            and str(component.get("component", "") or "").strip().lower() not in self._OPTIONAL_SIDECAR_COMPONENTS
        ]
        sidecar_components = [
            component
            for component in components
            if isinstance(component, dict)
            and str(component.get("component", "") or "").strip().lower() in self._OPTIONAL_SIDECAR_COMPONENTS
        ]
        core_statuses = [str(component.get("status", "") or "").strip().lower() for component in core_components]
        sidecar_statuses = [str(component.get("status", "") or "").strip().lower() for component in sidecar_components]
        # Core-component errors always block promotion.
        if "error" in core_statuses and any(status in {"trained", "fallback"} for status in core_statuses):
            return "trained_with_warnings", "Multi-model training completed with warnings. Check component statuses."
        if "error" in core_statuses:
            return "error", "Multi-model training failed. Check component statuses."
        if "quality_failed" in core_statuses and any(status in {"trained", "fallback"} for status in core_statuses):
            return (
                "trained_with_warnings",
                "Multi-model training completed, but at least one component failed quality gates.",
            )
        if "quality_failed" in core_statuses:
            return "trained_with_warnings", "Multi-model training did not meet quality gates."
        if "fallback" in core_statuses:
            return (
                "trained_with_fallback",
                "Multi-model training completed with CPU fallback for at least one deep component.",
            )
        # Core stack is fully trained.  If only optional sidecars failed, still
        # return ``trained`` so the model can be promoted and registered.
        if any(status == "trained" for status in core_statuses):
            if "error" in sidecar_statuses or "quality_failed" in sidecar_statuses:
                # Log the sidecar issue but do not block promotion.
                return (
                    "trained",
                    "Multi-model training orchestrator completed (one or more optional sidecars failed; check reports).",
                )
            return "trained", "Multi-model training orchestrator completed."
        return "skipped", "No model components reached trained state."

    @staticmethod
    def _format_duration(seconds: float) -> str:
        total = max(0, int(round(float(seconds))))
        hours, remainder = divmod(total, 3600)
        minutes, secs = divmod(remainder, 60)
        if hours:
            return f"{hours}h {minutes}m {secs}s"
        if minutes:
            return f"{minutes}m {secs}s"
        return f"{secs}s"

    def _write_multi_model_training_report(
        self,
        *,
        report_path: str | Path,
        status: str,
        source_manifest_path: str,
        training_manifest_path: str,
        components: list[dict[str, object]],
        started_at: str = "",
        finished_at: str = "",
        duration_seconds: float | None = None,
    ) -> Path:
        target = Path(report_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "status": status,
            "source_manifest_path": str(Path(source_manifest_path).resolve()) if source_manifest_path else "",
            "training_manifest_path": str(Path(training_manifest_path).resolve()) if training_manifest_path else "",
            "started_at": started_at,
            "finished_at": finished_at,
            "duration_seconds": round(float(duration_seconds), 3) if duration_seconds is not None else None,
            "components": components,
        }
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return target

    def train_model_stack_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        progress_callback: object | None = None,
        stop_event: Event | None = None,
        resume: bool = False,
    ) -> dict[str, object]:
        started_at_dt = datetime.now()
        started_perf = time.perf_counter()
        recovery_checkpoint_path: Path | None = None
        recovery_symbol = str(self.config.symbols[0] if self.config.symbols else "").strip()
        recovery_timeframe = str(self.config.timeframe).strip().upper()
        try:
            recovery_manifest = self.dataset_manifest_store.load(manifest_path)
            recovery_symbol = str(getattr(recovery_manifest, "symbol", "") or recovery_symbol)
            recovery_timeframe = str(getattr(recovery_manifest, "timeframe", "") or recovery_timeframe).upper()
        except Exception:
            pass
        self._enforce_commodity_nextgen_quality_baseline(
            symbol=recovery_symbol,
            timeframe=recovery_timeframe,
            progress_callback=progress_callback,
        )
        self._prepare_training_quality_profile(
            symbol=recovery_symbol,
            timeframe=recovery_timeframe,
            manifest_path=manifest_path,
            progress_callback=progress_callback,
        )
        if recovery_symbol and recovery_timeframe:
            recovery_checkpoint_path = self._write_training_recovery_checkpoint(
                symbol=recovery_symbol,
                timeframe=recovery_timeframe,
                stage="manifest_components_running",
                status="running",
                source_manifest_path=manifest_path,
                message="Training model stack from manifest.",
            )
        recovery_heartbeat_state: dict[str, object] = {"updated_at": 0.0, "stage": ""}

        def _checkpoint_training_progress(payload: dict[str, object]) -> None:
            if progress_callback is not None:
                progress_callback(payload)
            if not (recovery_symbol and recovery_timeframe and recovery_checkpoint_path is not None):
                return
            if not isinstance(payload, dict):
                return
            event_type = str(payload.get("type", "") or "").strip().lower()
            if event_type not in {"train_stage", "progress"}:
                return
            stage_key = str(
                payload.get("stage_key")
                or payload.get("component")
                or payload.get("mode")
                or "manifest_components_running"
            ).strip()
            now = time.time()
            last_stage = str(recovery_heartbeat_state.get("stage", "") or "")
            last_update = float(recovery_heartbeat_state.get("updated_at", 0.0) or 0.0)
            if stage_key == last_stage and (now - last_update) < 45.0:
                return
            recovery_heartbeat_state["stage"] = stage_key
            recovery_heartbeat_state["updated_at"] = now
            event_status = str(payload.get("status", "") or "").strip().lower()
            checkpoint_status = "stopped" if event_status == "stopped" else "running"
            progress_snapshot = {
                "event_type": event_type,
                "stage_key": stage_key,
                "component": str(payload.get("component", "") or ""),
                "status": event_status,
                "percent": payload.get("percent", ""),
                "message": str(payload.get("message", "") or ""),
                "detail": str(payload.get("detail", "") or ""),
                "heartbeat_at": datetime.now().isoformat(timespec="seconds"),
            }
            self._write_training_recovery_checkpoint(
                symbol=recovery_symbol,
                timeframe=recovery_timeframe,
                stage=f"progress_{stage_key}",
                status=checkpoint_status,
                source_manifest_path=manifest_path,
                summary={"progress_snapshot": progress_snapshot},
                message=str(payload.get("message", "") or "Training progress heartbeat."),
            )

        orchestrator_progress_callback = (
            _checkpoint_training_progress if recovery_checkpoint_path is not None else progress_callback
        )
        previous_stop_event = self._training_stop_event
        previous_progress_callback = self._training_progress_callback
        self._training_stop_event = stop_event
        self._training_progress_callback = progress_callback
        self._raise_if_training_stopped(
            stop_event,
            progress_callback,
            stage_key="resume_prepare" if resume else "manifest_prepare",
            percent=40.0,
            detail=str(manifest_path),
        )
        try:
            result = self.multi_model_orchestrator.train_from_manifest(
                manifest_path=manifest_path,
                layer_toggles=self.config.layer_toggles,
                feature_selection=self.config.feature_selection,
                progress_callback=orchestrator_progress_callback,
                stop_event=stop_event,
            )
            self._raise_if_training_stopped(
                stop_event, progress_callback, stage_key="manifest_components", percent=88.0, detail=str(manifest_path)
            )
        except Exception as exc:
            if recovery_symbol and recovery_timeframe:
                self._write_training_recovery_checkpoint(
                    symbol=recovery_symbol,
                    timeframe=recovery_timeframe,
                    stage="manifest_components_error",
                    status="error",
                    source_manifest_path=manifest_path,
                    message=str(exc),
                )
            raise
        finally:
            self._training_stop_event = previous_stop_event
            self._training_progress_callback = previous_progress_callback
        summary = {
            "status": result.status,
            "message": result.message,
            "source_manifest_path": result.source_manifest_path,
            "training_manifest_path": result.training_manifest_path,
            "report_path": result.report_path,
            "started_at": started_at_dt.isoformat(timespec="seconds"),
            "components": [
                {
                    "component": component.component,
                    "status": component.status,
                    "message": component.message,
                    "artifact_path": component.artifact_path,
                    "report_path": component.report_path,
                    "sample_count": component.sample_count,
                    "feature_count": component.feature_count,
                    "metrics": component.metrics or {},
                }
                for component in result.components
            ],
        }
        summary["resumed"] = bool(resume)
        if recovery_symbol and recovery_timeframe:
            self._write_training_recovery_checkpoint(
                symbol=recovery_symbol,
                timeframe=recovery_timeframe,
                stage="manifest_components_finished",
                status="running",
                source_manifest_path=str(result.source_manifest_path or manifest_path),
                training_manifest_path=str(result.training_manifest_path or ""),
                report_path=str(result.report_path or ""),
                summary=summary,
                message="Core model-stack components finished; sidecar/status may still be pending.",
            )
        if self._should_train_wsl_mamba2_sidecar():
            self._raise_if_training_stopped(
                stop_event,
                progress_callback,
                stage_key="before_wsl_mamba2_sidecar",
                percent=89.0,
                detail=str(manifest_path),
            )
            try:
                sidecar_manifest_path = result.training_manifest_path or str(manifest_path)
                if recovery_symbol and recovery_timeframe:
                    self._write_training_recovery_checkpoint(
                        symbol=recovery_symbol,
                        timeframe=recovery_timeframe,
                        stage="wsl_mamba2_sidecar_running",
                        status="running",
                        source_manifest_path=str(result.source_manifest_path or manifest_path),
                        training_manifest_path=str(sidecar_manifest_path),
                        report_path=str(result.report_path or ""),
                        summary=summary,
                        message="WSL Mamba-2 sidecar is running in isolated recovery-safe mode.",
                    )
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "wsl_mamba2_sidecar",
                        "title": "WSL Mamba-2 Sidecar",
                        "status": "running",
                        "percent": 90.0,
                        "message": "Training real Mamba-2 SSD sidecar in WSL",
                        "detail": str(sidecar_manifest_path),
                        "component": "wsl_mamba2_sidecar",
                    },
                )
                sidecar_payload = self._train_wsl_mamba2_sidecar_from_manifest(
                    manifest_path=sidecar_manifest_path,
                    progress_callback=progress_callback,
                    resume=resume,
                )
                self._raise_if_training_stopped(
                    stop_event,
                    progress_callback,
                    stage_key="after_wsl_mamba2_sidecar",
                    percent=92.0,
                    detail=str(sidecar_payload.get("artifact_path", "")),
                )
                summary["components"].append(sidecar_payload)
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "wsl_mamba2_sidecar",
                        "title": "WSL Mamba-2 Sidecar",
                        "status": "done" if sidecar_payload.get("status") == "trained" else "error",
                        "percent": 92.0,
                        "message": str(sidecar_payload.get("message", "")),
                        "detail": str(sidecar_payload.get("artifact_path", "")),
                        "component": "wsl_mamba2_sidecar",
                    },
                )
            except InterruptedError:
                raise
            except Exception as exc:
                sidecar_payload = {
                    "component": "wsl_mamba2_sidecar",
                    "status": "error",
                    "message": f"WSL Mamba-2 sidecar failed safely without blocking the main stack: {exc}",
                    "artifact_path": "",
                    "report_path": "",
                    "sample_count": 0,
                    "feature_count": 0,
                    "metrics": {},
                }
                summary["components"].append(sidecar_payload)
                self.logger.warning("WSL Mamba-2 sidecar training failed safely: %s", exc)
        if self._should_train_linux_mamba3_sidecar():
            self._raise_if_training_stopped(
                stop_event,
                progress_callback,
                stage_key="before_linux_mamba3_sidecar",
                percent=92.0,
                detail=str(manifest_path),
            )
            try:
                sidecar_manifest_path = result.training_manifest_path or str(manifest_path)
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "linux_mamba3_sidecar",
                        "title": "Linux Mamba-3 Sidecar",
                        "status": "running",
                        "percent": 93.0,
                        "message": "Training real Mamba-3 sidecar in Linux",
                        "detail": str(sidecar_manifest_path),
                        "component": "linux_mamba3_sidecar",
                    },
                )
                sidecar_payload = self._train_linux_mamba3_sidecar_from_manifest(
                    manifest_path=sidecar_manifest_path,
                    progress_callback=progress_callback,
                    resume=resume,
                )
                self._raise_if_training_stopped(
                    stop_event,
                    progress_callback,
                    stage_key="after_linux_mamba3_sidecar",
                    percent=94.0,
                    detail=str(sidecar_payload.get("artifact_path", "")),
                )
                summary["components"].append(sidecar_payload)
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "linux_mamba3_sidecar",
                        "title": "Linux Mamba-3 Sidecar",
                        "status": "done" if sidecar_payload.get("status") == "trained" else "error",
                        "percent": 94.0,
                        "message": str(sidecar_payload.get("message", "")),
                        "detail": str(sidecar_payload.get("artifact_path", "")),
                        "component": "linux_mamba3_sidecar",
                    },
                )
            except InterruptedError:
                raise
            except Exception as exc:
                sidecar_payload = {
                    "component": "linux_mamba3_sidecar",
                    "status": "error",
                    "message": f"Linux Mamba-3 sidecar failed safely without blocking the main stack: {exc}",
                    "artifact_path": "",
                    "report_path": "",
                    "sample_count": 0,
                    "feature_count": 0,
                    "metrics": {},
                }
                summary["components"].append(sidecar_payload)
                self.logger.warning("Linux Mamba-3 sidecar training failed safely: %s", exc)
        if recovery_symbol and recovery_timeframe:
            self._write_training_recovery_checkpoint(
                symbol=recovery_symbol,
                timeframe=recovery_timeframe,
                stage="write_report_pending",
                status="running",
                source_manifest_path=str(result.source_manifest_path or manifest_path),
                training_manifest_path=str(result.training_manifest_path or ""),
                report_path=str(result.report_path or ""),
                summary=summary,
                message="All train components finished; report/status registration may still be pending.",
            )
        finished_at_dt = datetime.now()
        duration_seconds = max(0.0, time.perf_counter() - started_perf)
        summary["finished_at"] = finished_at_dt.isoformat(timespec="seconds")
        summary["duration_seconds"] = round(duration_seconds, 3)
        summary["duration_human"] = self._format_duration(duration_seconds)
        final_status, final_message = self._summarize_component_payloads(list(summary.get("components", [])))
        summary["status"] = final_status
        summary["message"] = final_message
        self._write_multi_model_training_report(
            report_path=str(summary.get("report_path", "") or ""),
            status=final_status,
            source_manifest_path=str(summary.get("source_manifest_path", "") or ""),
            training_manifest_path=str(summary.get("training_manifest_path", "") or ""),
            components=list(summary.get("components", [])),
            started_at=str(summary.get("started_at", "") or ""),
            finished_at=str(summary.get("finished_at", "") or ""),
            duration_seconds=duration_seconds,
        )
        self.logger.info(
            "Completed multi-model training from manifest %s status=%s report=%s",
            manifest_path,
            summary["status"],
            result.report_path,
        )
        if recovery_symbol and recovery_timeframe and recovery_checkpoint_path is not None:
            self._write_training_recovery_checkpoint(
                symbol=recovery_symbol,
                timeframe=recovery_timeframe,
                stage="report_written_pending_registration",
                status="running",
                source_manifest_path=str(summary.get("source_manifest_path", "") or manifest_path),
                training_manifest_path=str(summary.get("training_manifest_path", "") or ""),
                report_path=str(summary.get("report_path", "") or ""),
                summary=summary,
                message="Training report written; active status/version snapshot may still be pending.",
            )
        return summary

    def _training_recovery_dir(self) -> Path:
        path = self.root / ".runtime" / "training_recovery"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _training_recovery_key(self, *, symbol: str, timeframe: str, manifest_path: str | Path) -> str:
        family = self._artifact_family(self.config.stack_family)
        raw = f"{family}|{symbol}|{timeframe}|{Path(manifest_path).resolve()}".encode("utf-8", errors="replace")
        digest = hashlib.sha1(raw).hexdigest()[:12]
        return f"{self._symbol_key(symbol)}_{timeframe.upper()}_{family}_{digest}"

    def _write_training_recovery_checkpoint(
        self,
        *,
        symbol: str,
        timeframe: str,
        stage: str,
        status: str,
        source_manifest_path: str | Path = "",
        training_manifest_path: str | Path = "",
        report_path: str | Path = "",
        summary: dict[str, object] | None = None,
        message: str = "",
    ) -> Path:
        manifest_for_key = source_manifest_path or training_manifest_path or report_path or f"{symbol}_{timeframe}"
        checkpoint_path = (
            self._training_recovery_dir()
            / f"{self._training_recovery_key(symbol=symbol, timeframe=timeframe, manifest_path=manifest_for_key)}.json"
        )
        payload = {
            "status": status,
            "stage": stage,
            "message": message,
            "symbol": symbol,
            "timeframe": timeframe.upper(),
            "stack_family": self._artifact_family(self.config.stack_family),
            "selected_stack_scenario": str(getattr(self.config, "selected_stack_scenario", "") or ""),
            "selected_layer_preset": str(getattr(self.config, "selected_layer_preset", "") or ""),
            "source_manifest_path": str(Path(source_manifest_path).resolve()) if source_manifest_path else "",
            "training_manifest_path": str(Path(training_manifest_path).resolve()) if training_manifest_path else "",
            "report_path": str(Path(report_path).resolve()) if report_path else "",
            "summary": summary or {},
            "pid": os.getpid(),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "recovery_version": 1,
        }
        try:
            payload["training_fingerprint"] = training_fingerprint(
                config=self.config,
                manifest_path=source_manifest_path or training_manifest_path or None,
            )
        except Exception:
            payload["training_fingerprint"] = {}
        checkpoint_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return checkpoint_path

    def _read_training_recovery_checkpoint(self, checkpoint_path: str | Path) -> dict[str, object]:
        path = Path(checkpoint_path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"Invalid training recovery checkpoint: {path}")
        payload.setdefault("checkpoint_path", str(path.resolve()))
        return payload

    def list_interrupted_training_checkpoints(self) -> list[dict[str, object]]:
        checkpoints: list[dict[str, object]] = []
        max_age_hours = max(1, int(getattr(self.config, "training_recovery_max_age_hours", 72) or 72))
        cutoff = time.time() - max_age_hours * 3600
        for path in self._training_recovery_dir().glob("*.json"):
            try:
                if path.stat().st_mtime < cutoff:
                    continue
                payload = self._read_training_recovery_checkpoint(path)
            except Exception:
                continue
            status = str(payload.get("status", "") or "").strip().lower()
            if status in {"completed", "registered", "cleared"}:
                continue
            payload["checkpoint_path"] = str(path.resolve())
            payload["_mtime"] = path.stat().st_mtime
            checkpoints.append(payload)
        return sorted(checkpoints, key=lambda item: float(item.get("_mtime", 0.0) or 0.0), reverse=True)

    def latest_interrupted_training_checkpoint(self) -> dict[str, object] | None:
        checkpoints = self.list_interrupted_training_checkpoints()
        return checkpoints[0] if checkpoints else None

    def _complete_training_recovery_checkpoint(
        self,
        checkpoint_path: str | Path,
        *,
        summary: dict[str, object],
        status_path: str | Path = "",
        version_status_path: str | Path = "",
        stage: str = "registered",
        message: str = "",
    ) -> None:
        path = Path(checkpoint_path)
        try:
            payload = self._read_training_recovery_checkpoint(path)
        except Exception:
            payload = {}
        payload.update(
            {
                "status": "completed",
                "stage": stage,
                "summary": summary,
                "status_path": str(Path(status_path).resolve()) if status_path else "",
                "version_status_path": str(Path(version_status_path).resolve()) if version_status_path else "",
                "completed_at": datetime.now().isoformat(timespec="seconds"),
                "updated_at": datetime.now().isoformat(timespec="seconds"),
            }
        )
        if message:
            payload["message"] = message
        promotion_status = str(summary.get("promotion_status", "") or "").strip()
        if promotion_status:
            payload["promotion_status"] = promotion_status
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def recover_interrupted_training(
        self,
        *,
        checkpoint_path: str | Path | None = None,
        progress_callback: object | None = None,
        stop_event: Event | None = None,
    ) -> dict[str, object]:
        checkpoint = (
            self._read_training_recovery_checkpoint(checkpoint_path)
            if checkpoint_path
            else self.latest_interrupted_training_checkpoint()
        )
        if not checkpoint:
            return {"status": "skipped", "message": "No interrupted training checkpoint found.", "components": []}

        source_manifest_path = str(checkpoint.get("source_manifest_path", "") or "").strip()
        training_manifest_path = str(checkpoint.get("training_manifest_path", "") or "").strip()
        manifest_path = (
            source_manifest_path
            if source_manifest_path and Path(source_manifest_path).exists()
            else training_manifest_path
        )
        if not manifest_path or not Path(manifest_path).exists():
            raise FileNotFoundError(f"Training recovery manifest is missing: {manifest_path or '-'}")

        symbol = str(checkpoint.get("symbol", "") or self.config.symbols[0]).strip()
        timeframe = str(checkpoint.get("timeframe", "") or self.config.timeframe).strip().upper()
        if not symbol or not timeframe:
            manifest = self.dataset_manifest_store.load(manifest_path)
            symbol = symbol or str(getattr(manifest, "symbol", "") or self.config.symbols[0])
            timeframe = timeframe or str(getattr(manifest, "timeframe", "") or self.config.timeframe).upper()

        checkpoint_file = str(checkpoint.get("checkpoint_path", "") or checkpoint_path or "")
        self._write_training_recovery_checkpoint(
            symbol=symbol,
            timeframe=timeframe,
            stage="manual_recovery_running",
            status="running",
            source_manifest_path=source_manifest_path or manifest_path,
            training_manifest_path=training_manifest_path,
            report_path=str(checkpoint.get("report_path", "") or ""),
            summary=dict(checkpoint.get("summary", {}) or {}),
            message="Manual recovery resumed interrupted training.",
        )
        self._emit(
            progress_callback,
            {
                "type": "train_stage",
                "stage_key": "manual_recovery",
                "title": "Manual Recovery",
                "status": "running",
                "percent": 5.0,
                "message": "Resuming interrupted training checkpoint",
                "detail": manifest_path,
                "component": "manual_recovery",
            },
        )
        previous_active_version_status_path = self._capture_previous_active_model_version(symbol, timeframe)
        try:
            summary = self.train_model_stack_from_manifest(
                manifest_path=manifest_path,
                progress_callback=progress_callback,
                stop_event=stop_event,
                resume=True,
            )
        except BaseException as exc:
            interrupted = isinstance(exc, (InterruptedError, KeyboardInterrupt))
            if not interrupted:
                self.logger.error(
                    "Training recovery path failed; full traceback:\n%s",
                    traceback.format_exc(),
                )
            failure_status = "interrupted" if interrupted else "error"
            failure_summary: dict[str, object] = {
                "status": failure_status,
                "message": str(exc) or failure_status,
                "source_manifest_path": manifest_path,
                "promotion_status": "not_promoted",
            }
            restored_previous = self._restore_previous_active_model_version(
                previous_active_version_status_path,
                failure_summary,
                progress_callback,
                reason="manual_recovery_interrupted" if interrupted else "manual_recovery_error",
                message=(
                    "Manual recovery was interrupted; restored previous trained model version."
                    if interrupted
                    else "Manual recovery failed; restored previous trained model version."
                ),
            )
            self._write_training_recovery_checkpoint(
                symbol=symbol,
                timeframe=timeframe,
                stage="manual_recovery_interrupted" if interrupted else "manual_recovery_error",
                status=failure_status,
                source_manifest_path=source_manifest_path or manifest_path,
                training_manifest_path=training_manifest_path,
                report_path=str(checkpoint.get("report_path", "") or ""),
                summary=failure_summary,
                message=(
                    "Manual recovery was interrupted; previous trained model version restored."
                    if restored_previous and interrupted
                    else "Manual recovery failed; previous trained model version restored."
                    if restored_previous
                    else str(exc) or failure_status
                ),
            )
            raise
        status_path = self._write_symbol_model_status(symbol=symbol, timeframe=timeframe, summary=summary)
        written_status: dict[str, object] = {}
        try:
            written_status = json.loads(status_path.read_text(encoding="utf-8"))
        except Exception:
            written_status = {}
        written_summary_status = (
            str(written_status.get("summary_status", written_status.get("status", summary.get("status", ""))) or "")
            .strip()
            .lower()
        )
        if written_summary_status != "trained":
            summary["status"] = written_summary_status or str(summary.get("status", "") or "")
            summary["status_file"] = str(status_path.resolve())
            summary["quality_gate_validation"] = written_status.get("quality_gate_validation", {})
            summary["message"] = str(
                written_status.get(
                    "summary_message",
                    "Recovered training candidate was blocked by quality gates and was not promoted.",
                )
                or ""
            )
            summary["promotion_status"] = "quality_gate_blocked"
            restored_previous = self._restore_previous_active_model_version(
                previous_active_version_status_path,
                summary,
                progress_callback,
                reason="manual_recovery_quality_gate_blocked",
                message="Recovered training candidate was blocked by quality gates; restored previous trained model version.",
            )
            if checkpoint_file:
                self._complete_training_recovery_checkpoint(
                    checkpoint_file,
                    summary=summary,
                    status_path=status_path,
                    version_status_path="",
                    stage="manual_recovery_quality_gate_blocked_previous_restored"
                    if restored_previous
                    else "manual_recovery_quality_gate_blocked",
                    message=(
                        "Recovered training candidate was blocked by quality gates; previous trained model version restored."
                        if restored_previous
                        else "Recovered training candidate was blocked by quality gates."
                    ),
                )
            self._emit(
                progress_callback,
                {
                    "type": "train_stack_result",
                    "operation": "auto_recover_training",
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "stack_family": self.config.stack_family,
                    "source_manifest_path": str(summary.get("source_manifest_path", manifest_path) or manifest_path),
                    "summary": summary,
                },
            )
            return summary
        version_status_path: Path | None = None
        try:
            version_status_path = self._snapshot_model_stack_version(
                symbol=symbol,
                timeframe=timeframe,
                stack_family=self.config.stack_family,
                status_path=status_path,
            )
            summary["model_version_status_file"] = str(version_status_path.resolve())
        except Exception as exc:
            self.logger.warning("Could not snapshot recovered model version: %s", exc)
        summary["status_file"] = str(status_path.resolve())
        self._register_training_experiment(
            symbol=symbol,
            timeframe=timeframe,
            summary=summary,
            manifest_path=manifest_path,
            start_date=str(summary.get("training_start_date", "") or ""),
            end_date=str(summary.get("training_end_date", "") or ""),
        )
        if checkpoint_file:
            self._complete_training_recovery_checkpoint(
                checkpoint_file,
                summary=summary,
                status_path=status_path,
                version_status_path=version_status_path or "",
            )
        self._emit(
            progress_callback,
            {
                "type": "train_stack_result",
                "operation": "auto_recover_training",
                "symbol": symbol,
                "timeframe": timeframe,
                "stack_family": self.config.stack_family,
                "source_manifest_path": str(summary.get("source_manifest_path", manifest_path) or manifest_path),
                "summary": summary,
            },
        )
        return summary

    def _manifest_has_sidecar_training_artifacts(self, manifest: object) -> bool:
        artifacts = getattr(manifest, "artifacts", {}) or {}
        if artifacts.get("processed_parquet"):
            return True
        required = ("features_parquet", "labels_parquet", "weights_parquet")
        return all(bool(artifacts.get(key)) for key in required)

    def _should_use_full_wsl_mamba2_training(self) -> bool:
        return self._is_mamba2_ssd_context() and bool(getattr(self.config, "wsl_mamba2_full_training_enabled", False))

    def _manifest_has_source_snapshots(self, manifest: object) -> bool:
        return any(bool(record.get("parquet_path")) for record in list(getattr(manifest, "snapshot_records", []) or []))

    def _resolve_wsl_mamba2_sidecar_manifest_path(self, manifest_path: str | Path) -> Path:
        """Prefer the processed training dataset manifest needed by the WSL sidecar."""
        original_path = Path(manifest_path).resolve()
        manifest = self.dataset_manifest_store.load(original_path)
        if self._should_use_full_wsl_mamba2_training():
            source_manifest_path = str((getattr(manifest, "artifacts", {}) or {}).get("source_manifest_path", "") or "")
            if source_manifest_path and Path(source_manifest_path).exists():
                try:
                    source_manifest = self.dataset_manifest_store.load(source_manifest_path)
                    if self._manifest_has_source_snapshots(source_manifest):
                        return Path(source_manifest_path).resolve()
                except Exception:
                    pass
            if self._manifest_has_source_snapshots(manifest):
                return original_path
        if self._manifest_has_sidecar_training_artifacts(manifest):
            return original_path

        expected_source_path = str(original_path)
        training_dir = self.root / "datasets" / "manifests" / "training_dataset"
        if not training_dir.exists():
            return original_path

        candidates: list[tuple[float, Path]] = []
        for candidate in training_dir.glob("*.json"):
            try:
                candidate_manifest = self.dataset_manifest_store.load(candidate)
            except Exception:
                continue
            if str(getattr(candidate_manifest, "symbol", "") or "") != str(getattr(manifest, "symbol", "") or ""):
                continue
            if (
                str(getattr(candidate_manifest, "timeframe", "") or "").upper()
                != str(getattr(manifest, "timeframe", "") or "").upper()
            ):
                continue
            if not self._manifest_has_sidecar_training_artifacts(candidate_manifest):
                continue
            source_manifest_path = str(
                (getattr(candidate_manifest, "artifacts", {}) or {}).get("source_manifest_path", "") or ""
            )
            if source_manifest_path and str(Path(source_manifest_path).resolve()) != expected_source_path:
                continue
            candidates.append((candidate.stat().st_mtime, candidate.resolve()))

        if candidates:
            return max(candidates, key=lambda item: item[0])[1]
        return original_path

    def _sidecar_python_executable(self) -> str:
        executable = Path(sys.executable)
        if executable.name.lower() == "pythonw.exe":
            console_python = executable.with_name("python.exe")
            if console_python.exists():
                return str(console_python)
        return str(executable)

    def _run_wsl_mamba2_sidecar_in_subprocess(
        self,
        *,
        csv_path: Path,
        artifact_path: Path,
        feature_columns: list[str],
        target_column: str,
        sequence_length: int,
        epochs: int,
        batch_size: int,
        learning_rate: float,
        d_model: int,
        resume: bool,
        timeout_seconds: float,
        restart_bridge: bool = False,
        attempt_name: str = "primary",
    ) -> dict[str, object]:
        request_dir = self.root / ".runtime" / "mamba2_sidecar"
        request_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        request_path = request_dir / f"request_{stamp}_{attempt_name}.json"
        result_path = request_dir / f"result_{stamp}_{attempt_name}.json"
        logs_dir = self.root / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        stdout_path = logs_dir / f"mamba2_sidecar_{stamp}_{attempt_name}.out.log"
        stderr_path = logs_dir / f"mamba2_sidecar_{stamp}_{attempt_name}.err.log"
        request_payload = {
            "workspace": str(self.root.resolve()),
            "host": str(getattr(self.config, "wsl_mamba2_bridge_host", "127.0.0.1") or "127.0.0.1"),
            "port": int(getattr(self.config, "wsl_mamba2_bridge_port", 8765) or 8765),
            "distro": str(getattr(self.config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
            "venv_path": str(
                getattr(self.config, "wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"
            ),
            "bridge_timeout_seconds": float(getattr(self.config, "wsl_mamba2_bridge_timeout_seconds", 3.0) or 3.0),
            "start_wait_seconds": 75.0,
            "restart_bridge": bool(restart_bridge),
            "csv_path": str(csv_path.resolve()),
            "artifact_path": str(artifact_path.resolve()),
            "feature_columns": list(feature_columns),
            "target_column": target_column,
            "max_windows": int(getattr(self.config, "wsl_mamba2_training_max_windows", 30000) or 30000),
            "sequence_length": int(sequence_length),
            "epochs": int(epochs),
            "batch_size": int(batch_size),
            "learning_rate": float(learning_rate),
            "d_model": int(d_model),
            "resume": bool(resume),
            "timeout_seconds": float(timeout_seconds),
            "result_path": str(result_path.resolve()),
        }
        request_path.write_text(json.dumps(request_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        command = [
            self._sidecar_python_executable(),
            str((self.root / "serving" / "mamba2_wsl" / "sidecar_runner.py").resolve()),
            str(request_path.resolve()),
        ]
        child_env = os.environ.copy()
        existing_pythonpath = str(child_env.get("PYTHONPATH", "") or "")
        child_env["PYTHONPATH"] = (
            str(self.root.resolve())
            if not existing_pythonpath
            else str(self.root.resolve()) + os.pathsep + existing_pythonpath
        )
        started_perf = time.perf_counter()
        try:
            completed = subprocess.run(
                command,
                cwd=str(self.root),
                env=child_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(90.0, float(timeout_seconds) + 180.0),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            stdout_path.write_text(str(exc.stdout or ""), encoding="utf-8")
            stderr_path.write_text(str(exc.stderr or ""), encoding="utf-8")
            return {
                "ok": False,
                "error": f"Isolated Mamba-2 sidecar attempt timed out after {timeout_seconds:.0f}s.",
                "attempt": attempt_name,
                "request_path": str(request_path.resolve()),
                "stdout_path": str(stdout_path.resolve()),
                "stderr_path": str(stderr_path.resolve()),
                "duration_seconds": round(time.perf_counter() - started_perf, 3),
            }
        stdout_path.write_text(str(completed.stdout or ""), encoding="utf-8")
        stderr_path.write_text(str(completed.stderr or ""), encoding="utf-8")
        result: dict[str, object] = {}
        if result_path.exists():
            try:
                loaded = json.loads(result_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    result = loaded
            except Exception as exc:
                result = {"ok": False, "error": f"Could not read isolated sidecar result: {exc}"}
        if not result:
            result = {"ok": False, "error": "Isolated sidecar finished without writing a result file."}
        if int(completed.returncode or 0) != 0 and not bool(result.get("ok", False)):
            return_code = int(completed.returncode or 0)
            crash_hint = ""
            if return_code in {-1073741819, 3221225477}:
                crash_hint = " Native access violation was contained in the isolated child process."
            result.setdefault("ok", False)
            result.setdefault(
                "error",
                f"Isolated Mamba-2 sidecar attempt exited with code {return_code}.{crash_hint}",
            )
        result.setdefault("ok", bool(result.get("ok", False)))
        result["attempt"] = attempt_name
        result["request_path"] = str(request_path.resolve())
        result["result_path"] = str(result_path.resolve())
        result["stdout_path"] = str(stdout_path.resolve())
        result["stderr_path"] = str(stderr_path.resolve())
        result["subprocess_returncode"] = int(completed.returncode or 0)
        result["duration_seconds"] = round(time.perf_counter() - started_perf, 3)
        return result

    def _run_linux_mamba3_sidecar_in_subprocess(
        self,
        *,
        csv_path: Path,
        artifact_path: Path,
        feature_columns: list[str],
        target_column: str,
        sequence_length: int,
        epochs: int,
        batch_size: int,
        learning_rate: float,
        d_model: int,
        resume: bool,
        timeout_seconds: float,
        restart_bridge: bool = False,
        attempt_name: str = "primary",
    ) -> dict[str, object]:
        request_dir = self.root / ".runtime" / "mamba3_sidecar"
        request_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        request_path = request_dir / f"request_{stamp}_{attempt_name}.json"
        result_path = request_dir / f"result_{stamp}_{attempt_name}.json"
        logs_dir = self.root / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        stdout_path = logs_dir / f"mamba3_sidecar_{stamp}_{attempt_name}.out.log"
        stderr_path = logs_dir / f"mamba3_sidecar_{stamp}_{attempt_name}.err.log"
        request_payload = {
            "workspace": str(self.root.resolve()),
            "host": str(getattr(self.config, "linux_mamba3_bridge_host", "127.0.0.1") or "127.0.0.1"),
            "port": int(getattr(self.config, "linux_mamba3_bridge_port", 8766) or 8766),
            "distro": str(getattr(self.config, "linux_mamba3_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
            "venv_path": str(
                getattr(self.config, "linux_mamba3_bridge_venv_path", "~/.venvs/mamba3_bot") or "~/.venvs/mamba3_bot"
            ),
            "bridge_timeout_seconds": float(getattr(self.config, "linux_mamba3_bridge_timeout_seconds", 3.0) or 3.0),
            "start_wait_seconds": 75.0,
            "restart_bridge": bool(restart_bridge),
            "csv_path": str(csv_path.resolve()),
            "artifact_path": str(artifact_path.resolve()),
            "feature_columns": list(feature_columns),
            "target_column": target_column,
            "max_windows": int(getattr(self.config, "linux_mamba3_training_max_windows", 30000) or 30000),
            "sequence_length": int(sequence_length),
            "epochs": int(epochs),
            "batch_size": int(batch_size),
            "learning_rate": float(learning_rate),
            "d_model": int(d_model),
            "resume": bool(resume),
            "timeout_seconds": float(timeout_seconds),
            "result_path": str(result_path.resolve()),
        }
        request_path.write_text(json.dumps(request_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        command = [
            self._sidecar_python_executable(),
            str((self.root / "serving" / "mamba3_linux" / "sidecar_runner.py").resolve()),
            str(request_path.resolve()),
        ]
        child_env = os.environ.copy()
        existing_pythonpath = str(child_env.get("PYTHONPATH", "") or "")
        child_env["PYTHONPATH"] = (
            str(self.root.resolve())
            if not existing_pythonpath
            else str(self.root.resolve()) + os.pathsep + existing_pythonpath
        )
        started_perf = time.perf_counter()
        try:
            completed = subprocess.run(
                command,
                cwd=str(self.root),
                env=child_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(90.0, float(timeout_seconds) + 180.0),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            stdout_path.write_text(str(exc.stdout or ""), encoding="utf-8")
            stderr_path.write_text(str(exc.stderr or ""), encoding="utf-8")
            return {
                "ok": False,
                "error": f"Isolated Mamba-3 sidecar attempt timed out after {timeout_seconds:.0f}s.",
                "attempt": attempt_name,
                "request_path": str(request_path.resolve()),
                "stdout_path": str(stdout_path.resolve()),
                "stderr_path": str(stderr_path.resolve()),
                "duration_seconds": round(time.perf_counter() - started_perf, 3),
            }
        stdout_path.write_text(str(completed.stdout or ""), encoding="utf-8")
        stderr_path.write_text(str(completed.stderr or ""), encoding="utf-8")
        result: dict[str, object] = {}
        if result_path.exists():
            try:
                loaded = json.loads(result_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    result = loaded
            except Exception as exc:
                result = {"ok": False, "error": f"Could not read isolated sidecar result: {exc}"}
        if not result:
            result = {"ok": False, "error": "Isolated sidecar finished without writing a result file."}
        if int(completed.returncode or 0) != 0 and not bool(result.get("ok", False)):
            result.setdefault("ok", False)
            result.setdefault(
                "error", f"Isolated Mamba-3 sidecar attempt exited with code {int(completed.returncode or 0)}."
            )
        result.setdefault("ok", bool(result.get("ok", False)))
        result["attempt"] = attempt_name
        result["request_path"] = str(request_path.resolve())
        result["result_path"] = str(result_path.resolve())
        result["stdout_path"] = str(stdout_path.resolve())
        result["stderr_path"] = str(stderr_path.resolve())
        result["subprocess_returncode"] = int(completed.returncode or 0)
        result["duration_seconds"] = round(time.perf_counter() - started_perf, 3)
        return result

    def _train_linux_mamba3_sidecar_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        progress_callback: object | None = None,
        resume: bool = False,
    ) -> dict[str, object]:
        started_at_dt = datetime.now()
        started_perf = time.perf_counter()
        sidecar_manifest_path = self._resolve_wsl_mamba2_sidecar_manifest_path(manifest_path)
        manifest = self.dataset_manifest_store.load(sidecar_manifest_path)
        symbol = manifest.symbol
        timeframe = manifest.timeframe
        artifacts = self._symbol_model_artifact_paths(symbol, timeframe, self.config.stack_family)
        meta_model, signal_engine = self._signal_stack(symbol, timeframe)
        processed_parquet = str(manifest.artifacts.get("processed_parquet", "") or "")
        prepared_frame_for_sidecar: pd.DataFrame | None = None
        if not processed_parquet:
            source_manifest_path = str(manifest.artifacts.get("source_manifest_path", "") or "")
            if source_manifest_path and Path(source_manifest_path).exists():
                try:
                    source_manifest = self.dataset_manifest_store.load(source_manifest_path)
                    for record in list(getattr(source_manifest, "snapshot_records", []) or []):
                        if not isinstance(record, dict):
                            continue
                        record_timeframe = str(record.get("timeframe", "") or "").upper()
                        record_role = str(record.get("role", "") or "").lower()
                        parquet_path = str(record.get("parquet_path", "") or "")
                        if (
                            record_timeframe == str(timeframe).upper()
                            and record_role in {"primary", ""}
                            and parquet_path
                        ):
                            processed_parquet = parquet_path
                            break
                except Exception as exc:
                    self.logger.warning("Could not resolve source manifest for Linux Mamba-3 sidecar fallback: %s", exc)
        if processed_parquet and Path(processed_parquet).exists():
            raw_frame = pd.read_parquet(processed_parquet)
            if "time" in raw_frame.columns:
                raw_frame["time"] = pd.to_datetime(raw_frame["time"], utc=True)
                raw_frame = raw_frame.set_index("time").sort_index()
            prepared_frame = meta_model.add_meta_features(signal_engine.prepare_market_data(raw_frame))
            prepared_frame_for_sidecar = prepared_frame
            labeled_frame = meta_model.triple_barrier_labeling(prepared_frame)
            feature_columns = [column for column in meta_model.feature_columns if column in labeled_frame.columns]
            dataset = labeled_frame.dropna(subset=feature_columns + ["meta_label"]).copy()
            features = dataset[feature_columns]
            labels = dataset["meta_label"].astype(int)
        else:
            features, labels, _weights = self.training_pipeline.load_training_dataset_from_manifest(
                manifest=manifest,
                meta_model=meta_model,
                signal_engine=signal_engine,
            )
        smoke_quality = bool(getattr(self.config, "training_smoke_test_mode", False))
        sidecar_sequence_floor = max(64, int(getattr(self.config, "sequence_length", 96) or 96) + 24)
        label_class_count = int(pd.Series(labels).nunique(dropna=True)) if not labels.empty else 0
        if prepared_frame_for_sidecar is not None and (len(features) < sidecar_sequence_floor or label_class_count < 2):
            fallback_feature_columns = [
                column
                for column in meta_model.feature_columns
                if column in prepared_frame_for_sidecar.columns
                and pd.api.types.is_numeric_dtype(prepared_frame_for_sidecar[column])
            ]
            fallback_frame = prepared_frame_for_sidecar.copy()
            if (
                len(fallback_frame) >= sidecar_sequence_floor
                and fallback_feature_columns
                and "close" in fallback_frame.columns
            ):
                close = pd.to_numeric(fallback_frame["close"], errors="coerce")
                horizon = max(1, int(getattr(self.config, "sequence_horizon", 3) or 3))
                future_return = (close.shift(-horizon) / close - 1.0).replace([np.inf, -np.inf], np.nan)
                if "atr" in fallback_frame.columns:
                    atr_threshold = (
                        pd.to_numeric(fallback_frame["atr"], errors="coerce").abs()
                        / close.replace(0.0, np.nan).abs()
                        * 0.05
                    )
                else:
                    atr_threshold = future_return.abs().rolling(48, min_periods=8).median() * 0.35
                threshold = atr_threshold.fillna(future_return.abs().median() * 0.35).clip(lower=0.00005)
                side = pd.Series(0, index=fallback_frame.index, dtype=int)
                side.loc[future_return > threshold] = 1
                side.loc[future_return < -threshold] = -1
                valid_mask = future_return.notna()
                fallback_frame = fallback_frame.loc[valid_mask].copy()
                side = side.loc[fallback_frame.index]
                if side.nunique(dropna=True) >= 2:
                    fallback_features = (
                        fallback_frame[fallback_feature_columns].replace([np.inf, -np.inf], np.nan).copy()
                    )
                    finite_counts = fallback_features.notna().sum(axis=0)
                    fallback_features = fallback_features[
                        [
                            column
                            for column in fallback_features.columns
                            if int(finite_counts.get(column, 0))
                            >= max(8, min(sidecar_sequence_floor, len(fallback_features) // 2))
                        ]
                    ]
                    medians = fallback_features.median(axis=0, numeric_only=True)
                    fallback_features = fallback_features.fillna(medians).fillna(0.0)
                    fallback_features["primary_signal"] = side.astype(int)
                    features = fallback_features
                    labels = pd.Series((side != 0).astype(int), index=fallback_features.index)
                    self.logger.info(
                        "Using forward-return fallback dataset for Linux Mamba-3 sidecar | rows=%s | previous_rows=%s | smoke=%s",
                        len(features),
                        len(dataset) if "dataset" in locals() else 0,
                        smoke_quality,
                    )
        if features.empty or labels.empty:
            return {
                "component": "linux_mamba3_sidecar",
                "status": "skipped_insufficient_samples",
                "message": "Training dataset is empty after manifest feature preparation.",
                "artifact_path": str(artifacts["linux_mamba3"].resolve()),
                "report_path": "",
                "sample_count": 0,
                "feature_count": 0,
                "metrics": {},
            }

        training_frame = features.copy()
        labels = self._coerce_training_labels(labels).reindex(training_frame.index).fillna(0).astype(int)
        if "primary_signal" in training_frame.columns:
            side = pd.to_numeric(training_frame["primary_signal"], errors="coerce").fillna(0.0).clip(-1, 1)
            target = np.where(labels.to_numpy() > 0, np.sign(side.to_numpy()), 0)
        else:
            target = np.where(labels.to_numpy() > 0, 1, 0)
        training_frame["mamba3_target"] = target.astype(int)
        max_sidecar_rows = int(getattr(self.config, "linux_mamba3_sidecar_max_rows", 30000) or 30000)
        if max_sidecar_rows > 0 and len(training_frame) > max_sidecar_rows:
            training_frame = training_frame.tail(max_sidecar_rows).copy()
        feature_columns = [
            column
            for column in training_frame.columns
            if column != "mamba3_target" and pd.api.types.is_numeric_dtype(training_frame[column])
        ]
        output_dir = self.root / "outputs" / "mamba3_linux" / "training"
        output_dir.mkdir(parents=True, exist_ok=True)
        csv_path = (
            output_dir / f"linux_mamba3_train_{self._symbol_key(symbol)}_{timeframe}_{sidecar_manifest_path.stem}.csv"
        )
        training_frame[feature_columns + ["mamba3_target"]].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_csv(
            csv_path, index=False
        )

        institutional_mamba3_profile = (
            institutional_profile_enabled(self.config, stack_family="mamba3_lab") and not smoke_quality
        )
        sidecar_epochs = max(
            1,
            min(
                int(getattr(self.config, "linux_mamba3_training_epochs", 12) or 12),
                64 if institutional_mamba3_profile else 20,
            ),
        )
        sidecar_sequence_length = max(
            32,
            min(int(getattr(self.config, "sequence_length", 96) or 96), 256 if institutional_mamba3_profile else 128),
        )
        sidecar_batch_size = max(1, min(int(getattr(self.config, "linux_mamba3_training_batch_size", 4) or 4), 4))
        sidecar_d_model = max(
            64,
            min(
                int(getattr(self.config, "linux_mamba3_training_d_model", 96) or 96),
                256 if institutional_mamba3_profile else 192,
            ),
        )
        sidecar_learning_rate = float(getattr(self.config, "linux_mamba3_training_learning_rate", 0.00055) or 0.00055)
        sidecar_timeout_seconds = 900.0 if smoke_quality else (3600.0 if institutional_mamba3_profile else 1800.0)
        attempts = [
            {
                "attempt_name": "primary",
                "sequence_length": sidecar_sequence_length,
                "batch_size": sidecar_batch_size,
                "d_model": sidecar_d_model,
                "learning_rate": sidecar_learning_rate,
                "restart_bridge": False,
            }
        ]
        if bool(getattr(self.config, "linux_mamba3_sidecar_retry_enabled", True)):
            attempts.append(
                {
                    "attempt_name": "safe_retry",
                    "sequence_length": max(32, min(sidecar_sequence_length, 96)),
                    "batch_size": 1,
                    "d_model": max(64, min(sidecar_d_model, 96)),
                    "learning_rate": min(sidecar_learning_rate, 0.00045),
                    "restart_bridge": True,
                }
            )
        result: dict[str, object] = {"ok": False, "error": "No isolated Mamba-3 sidecar attempt was executed."}
        for attempt in attempts:
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "linux_mamba3_sidecar",
                    "title": "Linux Mamba-3 Sidecar",
                    "status": "running",
                    "percent": 93.0,
                    "message": f"Training isolated Linux Mamba-3 sidecar ({attempt['attempt_name']})",
                    "detail": f"seq={attempt['sequence_length']} | batch={attempt['batch_size']} | d_model={attempt['d_model']}",
                    "component": "linux_mamba3_sidecar",
                },
            )
            result = self._run_linux_mamba3_sidecar_in_subprocess(
                csv_path=csv_path,
                artifact_path=artifacts["linux_mamba3"],
                feature_columns=feature_columns,
                target_column="mamba3_target",
                sequence_length=int(attempt["sequence_length"]),
                epochs=sidecar_epochs,
                batch_size=int(attempt["batch_size"]),
                learning_rate=float(attempt["learning_rate"]),
                d_model=int(attempt["d_model"]),
                resume=resume,
                timeout_seconds=sidecar_timeout_seconds,
                restart_bridge=bool(attempt["restart_bridge"]),
                attempt_name=str(attempt["attempt_name"]),
            )
            if bool(result.get("ok", False)):
                sidecar_sequence_length = int(attempt["sequence_length"])
                sidecar_batch_size = int(attempt["batch_size"])
                sidecar_d_model = int(attempt["d_model"])
                sidecar_learning_rate = float(attempt["learning_rate"])
                break
            self.logger.warning(
                "Isolated Linux Mamba-3 sidecar attempt failed | attempt=%s | error=%s",
                attempt["attempt_name"],
                result.get("error", ""),
            )
            _m3_err = str(result.get("error", "") or "").lower()
            if any(_m in _m3_err for _m in ("not enough clean rows", "not enough rows", "insufficient", "no such distribution", "distribution not found", "is not installed", "wsl is not")):
                self.logger.warning(
                    "Skipping remaining Linux Mamba-3 sidecar retries (non-retryable error: %s)",
                    result.get("error", ""),
                )
                break

        finished_at_dt = datetime.now()
        duration_seconds = max(0.0, time.perf_counter() - started_perf)
        status = "trained" if bool(result.get("ok", False)) else "error"
        message = (
            "Real Mamba-3 Linux sidecar trained and exported."
            if bool(result.get("ok", False))
            else str(result.get("error", "Linux Mamba-3 training failed"))
        )
        metrics = dict(result.get("metrics", {}) or {})
        report_path = (
            self.root / "research" / "reports" / f"linux_mamba3_sidecar_train_{sidecar_manifest_path.stem}.json"
        )
        report_payload = {
            "component": "linux_mamba3_sidecar",
            "source_manifest_path": str(Path(manifest_path).resolve()),
            "sidecar_training_manifest_path": str(sidecar_manifest_path),
            "csv_path": str(csv_path.resolve()),
            "artifact_path": str(artifacts["linux_mamba3"].resolve()),
            "started_at": started_at_dt.isoformat(timespec="seconds"),
            "finished_at": finished_at_dt.isoformat(timespec="seconds"),
            "duration_seconds": round(duration_seconds, 3),
            "duration_human": self._format_duration(duration_seconds),
            "requested_epochs": sidecar_epochs,
            "sequence_length": sidecar_sequence_length,
            "batch_size": sidecar_batch_size,
            "d_model": sidecar_d_model,
            "learning_rate": sidecar_learning_rate,
            "feature_columns": feature_columns,
            "target_distribution": {
                str(key): int(value)
                for key, value in training_frame["mamba3_target"].value_counts().sort_index().to_dict().items()
            },
            "bridge_result": result,
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return {
            "component": "linux_mamba3_sidecar",
            "status": status,
            "message": message,
            "artifact_path": str(artifacts["linux_mamba3"].resolve()),
            "report_path": str(report_path.resolve()),
            "sample_count": int(len(training_frame)),
            "feature_count": int(len(feature_columns)),
            "metrics": {
                **metrics,
                "started_at": started_at_dt.isoformat(timespec="seconds"),
                "finished_at": finished_at_dt.isoformat(timespec="seconds"),
                "duration_seconds": round(duration_seconds, 3),
                "duration_human": self._format_duration(duration_seconds),
                "device": str(result.get("device", "") or ""),
                "requested_epochs": sidecar_epochs,
                "sequence_length": sidecar_sequence_length,
                "batch_size": sidecar_batch_size,
                "d_model": sidecar_d_model,
                "blend_weight": self._mamba3_effective_blend_weight(),
            },
        }

    def _train_wsl_mamba2_sidecar_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        progress_callback: object | None = None,
        resume: bool = False,
    ) -> dict[str, object]:
        started_at_dt = datetime.now()
        started_perf = time.perf_counter()
        sidecar_manifest_path = self._resolve_wsl_mamba2_sidecar_manifest_path(manifest_path)
        manifest = self.dataset_manifest_store.load(sidecar_manifest_path)
        symbol = manifest.symbol
        timeframe = manifest.timeframe
        artifacts = self._symbol_model_artifact_paths(symbol, timeframe, self.config.stack_family)
        meta_model, signal_engine = self._signal_stack(symbol, timeframe)
        processed_parquet = str(manifest.artifacts.get("processed_parquet", "") or "")
        if processed_parquet and Path(processed_parquet).exists():
            raw_frame = pd.read_parquet(processed_parquet)
            if "time" in raw_frame.columns:
                raw_frame["time"] = pd.to_datetime(raw_frame["time"], utc=True)
                raw_frame = raw_frame.set_index("time").sort_index()
            prepared_frame = meta_model.add_meta_features(signal_engine.prepare_market_data(raw_frame))
            labeled_frame = meta_model.triple_barrier_labeling(prepared_frame)
            feature_columns = [column for column in meta_model.feature_columns if column in labeled_frame.columns]
            dataset = labeled_frame.dropna(subset=feature_columns + ["meta_label"]).copy()
            features = dataset[feature_columns]
            labels = dataset["meta_label"].astype(int)
        elif self._should_use_full_wsl_mamba2_training() and self._manifest_has_source_snapshots(manifest):
            source_parquet = self.multi_model_orchestrator._resolve_source_parquet(manifest)
            raw_frame = self.multi_model_orchestrator._load_frame(source_parquet)
            try:
                context_frames = self.multi_model_orchestrator._load_context_frames(manifest, raw_frame)
                signal_engine.set_multi_timeframe_context(symbol, timeframe, context_frames)
            except Exception:
                pass
            prepared_frame = signal_engine.prepare_market_data(raw_frame)
            prepared_frame, _filled_orderflow_columns = self.multi_model_orchestrator._ensure_orderflow_proxy_columns(
                prepared_frame
            )
            prepared_frame = meta_model.add_meta_features(prepared_frame)
            feature_columns = list(meta_model.feature_columns)
            self.multi_model_orchestrator._ensure_numeric_feature_columns(prepared_frame, feature_columns, default=0.0)
            features = prepared_frame[feature_columns].replace([np.inf, -np.inf], np.nan).fillna(0.0)
            horizon = max(1, int(getattr(self.config, "sequence_horizon", 2) or 2))
            close = pd.to_numeric(raw_frame["close"], errors="coerce").reindex(features.index).ffill()
            forward_return = (close.shift(-horizon) / close - 1.0).replace([np.inf, -np.inf], np.nan)
            volatility = (
                close.pct_change().rolling(max(32, int(getattr(self.config, "sequence_length", 96) or 96) // 2)).std()
            )
            fallback_vol = float(volatility.replace([np.inf, -np.inf], np.nan).dropna().median() or 0.0)
            volatility = volatility.fillna(fallback_vol).clip(lower=0.0)
            deadzone_multiple = float(
                getattr(self.config, "wsl_mamba2_full_training_return_deadzone_vol_multiple", 0.12) or 0.12
            )
            deadzone = volatility * max(0.0, deadzone_multiple)
            labels = pd.Series(
                np.where(forward_return > deadzone, 1, np.where(forward_return < -deadzone, -1, 0)),
                index=features.index,
                dtype=int,
            )
            valid_mask = forward_return.notna()
            features = features.loc[valid_mask].copy()
            labels = labels.loc[valid_mask].astype(int)
        else:
            features, labels, _weights = self.training_pipeline.load_training_dataset_from_manifest(
                manifest=manifest,
                meta_model=meta_model,
                signal_engine=signal_engine,
            )
        if features.empty or labels.empty:
            return {
                "component": "wsl_mamba2_sidecar",
                "status": "skipped_insufficient_samples",
                "message": "Training dataset is empty after manifest feature preparation.",
                "artifact_path": str(artifacts["wsl_mamba2"].resolve()),
                "report_path": "",
                "sample_count": 0,
                "feature_count": 0,
                "metrics": {},
            }

        training_frame = features.copy()
        labels = self._coerce_training_labels(labels).reindex(training_frame.index).fillna(0).astype(int)
        full_wsl_mamba2_training = bool(self._should_use_full_wsl_mamba2_training())
        if self._should_use_full_wsl_mamba2_training():
            target = labels.to_numpy()
        elif "primary_signal" in training_frame.columns:
            side = pd.to_numeric(training_frame["primary_signal"], errors="coerce").fillna(0.0).clip(-1, 1)
            target = np.where(labels.to_numpy() > 0, np.sign(side.to_numpy()), 0)
        else:
            target = np.where(labels.to_numpy() > 0, 1, 0)
        training_frame["mamba2_target"] = target.astype(int)
        if self._is_mamba2_ssd_context():
            configured_sequence_length = int(getattr(self.config, "sequence_length", 96) or 96)
            max_sequence_length = 256 if full_wsl_mamba2_training else 128
            configured_sequence_length = max(32, min(configured_sequence_length, max_sequence_length))
            if full_wsl_mamba2_training:
                max_sidecar_rows = int(getattr(self.config, "wsl_mamba2_full_training_max_rows", 30000) or 30000)
                min_full_windows = int(getattr(self.config, "wsl_mamba2_min_full_windows", 30000) or 30000)
                if min_full_windows > 0:
                    max_sidecar_rows = max(max_sidecar_rows, min_full_windows + configured_sequence_length - 1)
            else:
                max_sidecar_rows = int(getattr(self.config, "wsl_mamba2_sidecar_max_rows", 30000) or 30000)
            if max_sidecar_rows > 0 and len(training_frame) > max_sidecar_rows:
                original_rows = int(len(training_frame))
                training_frame = training_frame.tail(max_sidecar_rows).copy()
                self.logger.info(
                    "Capped WSL Mamba-2 sidecar training rows | symbol=%s | timeframe=%s | original_rows=%s | capped_rows=%s | full_mode=%s",
                    symbol,
                    timeframe,
                    original_rows,
                    int(len(training_frame)),
                    bool(self._should_use_full_wsl_mamba2_training()),
                )
        feature_columns = [
            column
            for column in training_frame.columns
            if column != "mamba2_target" and pd.api.types.is_numeric_dtype(training_frame[column])
        ]
        output_dir = self.root / "outputs" / "mamba2_wsl" / "training"
        output_dir.mkdir(parents=True, exist_ok=True)
        csv_path = (
            output_dir / f"wsl_mamba2_train_{self._symbol_key(symbol)}_{timeframe}_{sidecar_manifest_path.stem}.csv"
        )
        training_frame[feature_columns + ["mamba2_target"]].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_csv(
            csv_path, index=False
        )

        sidecar_epochs = int(getattr(self.config, "wsl_mamba2_training_epochs", 4) or 4)
        if self._is_mamba2_ssd_context() and not full_wsl_mamba2_training:
            # In the GUI, the visible "Epochs" field is the user's main training budget.
            # Keep the real WSL Mamba-2 SSD sidecar aligned with that visible value.
            sidecar_epochs = int(getattr(self.config, "sequence_epochs", sidecar_epochs) or sidecar_epochs)
        if self._is_mamba2_ssd_context():
            max_sidecar_epochs = 64 if full_wsl_mamba2_training else 20
            sidecar_epochs = max(1, min(int(sidecar_epochs), max_sidecar_epochs))
        sidecar_sequence_length = int(getattr(self.config, "sequence_length", 96) or 96)
        sidecar_batch_size = int(getattr(self.config, "wsl_mamba2_training_batch_size", 64) or 64)
        sidecar_d_model = int(getattr(self.config, "wsl_mamba2_training_d_model", 128) or 128)
        if self._is_mamba2_ssd_context():
            max_sequence_length = 256 if full_wsl_mamba2_training else 128
            max_batch_size = 16 if full_wsl_mamba2_training else 4
            max_d_model = 256 if full_wsl_mamba2_training else 96
            sidecar_sequence_length = max(32, min(sidecar_sequence_length, max_sequence_length))
            sidecar_batch_size = max(1, min(sidecar_batch_size, max_batch_size))
            sidecar_d_model = max(32, min(sidecar_d_model, max_d_model))
        sidecar_learning_rate = float(getattr(self.config, "wsl_mamba2_training_learning_rate", 0.0007) or 0.0007)
        sidecar_timeout_seconds = (
            float(getattr(self.config, "wsl_mamba2_full_training_timeout_seconds", 3600.0) or 3600.0)
            if self._should_use_full_wsl_mamba2_training()
            else 3600.0
        )
        isolate_sidecar = bool(getattr(self.config, "wsl_mamba2_sidecar_isolate_process", True))
        retry_sidecar = bool(getattr(self.config, "wsl_mamba2_sidecar_retry_enabled", True))
        if isolate_sidecar:
            attempts = [
                {
                    "attempt_name": "primary",
                    "sequence_length": sidecar_sequence_length,
                    "batch_size": sidecar_batch_size,
                    "d_model": sidecar_d_model,
                    "learning_rate": sidecar_learning_rate,
                    "restart_bridge": False,
                }
            ]
            if retry_sidecar:
                retry_sequence_cap = 160 if full_wsl_mamba2_training else 96
                retry_d_model_cap = 128 if full_wsl_mamba2_training else 64
                attempts.append(
                    {
                        "attempt_name": "safe_retry",
                        "sequence_length": max(32, min(sidecar_sequence_length, retry_sequence_cap)),
                        "batch_size": max(1, min(sidecar_batch_size, 2)),
                        "d_model": max(32, min(sidecar_d_model, retry_d_model_cap)),
                        "learning_rate": min(sidecar_learning_rate, 0.00055),
                        "restart_bridge": True,
                    }
                )
            result = {"ok": False, "error": "No isolated Mamba-2 sidecar attempt was executed."}
            for attempt in attempts:
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "wsl_mamba2_sidecar",
                        "title": "WSL Mamba-2 Sidecar",
                        "status": "running",
                        "percent": 90.0,
                        "message": f"Training isolated WSL Mamba-2 sidecar ({attempt['attempt_name']})",
                        "detail": f"seq={attempt['sequence_length']} | batch={attempt['batch_size']} | d_model={attempt['d_model']}",
                        "component": "wsl_mamba2_sidecar",
                    },
                )
                result = self._run_wsl_mamba2_sidecar_in_subprocess(
                    csv_path=csv_path,
                    artifact_path=artifacts["wsl_mamba2"],
                    feature_columns=feature_columns,
                    target_column="mamba2_target",
                    sequence_length=int(attempt["sequence_length"]),
                    epochs=sidecar_epochs,
                    batch_size=int(attempt["batch_size"]),
                    learning_rate=float(attempt["learning_rate"]),
                    d_model=int(attempt["d_model"]),
                    resume=resume,
                    timeout_seconds=sidecar_timeout_seconds,
                    restart_bridge=bool(attempt["restart_bridge"]),
                    attempt_name=str(attempt["attempt_name"]),
                )
                if bool(result.get("ok", False)):
                    sidecar_sequence_length = int(attempt["sequence_length"])
                    sidecar_batch_size = int(attempt["batch_size"])
                    sidecar_d_model = int(attempt["d_model"])
                    sidecar_learning_rate = float(attempt["learning_rate"])
                    break
                self.logger.warning(
                    "Isolated WSL Mamba-2 sidecar attempt failed | attempt=%s | error=%s",
                    attempt["attempt_name"],
                    result.get("error", ""),
                )
                _wsl_err = str(result.get("error", "") or "").lower()
                if any(_m in _wsl_err for _m in ("not enough clean rows", "not enough rows", "insufficient", "no such distribution", "distribution not found", "is not installed", "wsl is not")):
                    self.logger.warning(
                        "Skipping remaining WSL Mamba-2 sidecar retries (non-retryable error: %s)",
                        result.get("error", ""),
                    )
                    break
        else:
            client = Mamba2BridgeClient(
                host=str(getattr(self.config, "wsl_mamba2_bridge_host", "127.0.0.1") or "127.0.0.1"),
                port=int(getattr(self.config, "wsl_mamba2_bridge_port", 8765) or 8765),
                distro=str(getattr(self.config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
                venv_path=str(
                    getattr(self.config, "wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"
                ),
                workspace=self.root,
                timeout_seconds=float(getattr(self.config, "wsl_mamba2_bridge_timeout_seconds", 3.0) or 3.0),
            )
            if not client.is_running():
                start_result = client.start(wait_seconds=75)
                if not bool(start_result.get("ok", False)):
                    raise RuntimeError(f"Could not start WSL Mamba-2 bridge: {start_result.get('error', '')}")
            result = client.train_trading_model(
                csv_path=csv_path,
                artifact_path=artifacts["wsl_mamba2"],
                feature_columns=feature_columns,
                target_column="mamba2_target",
                max_windows=int(getattr(self.config, "wsl_mamba2_training_max_windows", 30000) or 30000),
                sequence_length=sidecar_sequence_length,
                epochs=sidecar_epochs,
                batch_size=sidecar_batch_size,
                learning_rate=sidecar_learning_rate,
                d_model=sidecar_d_model,
                resume=resume,
                timeout_seconds=sidecar_timeout_seconds,
            )
        finished_at_dt = datetime.now()
        duration_seconds = max(0.0, time.perf_counter() - started_perf)
        status = "trained" if bool(result.get("ok", False)) else "error"
        message = (
            "Real Mamba-2 SSD WSL sidecar trained and exported."
            if bool(result.get("ok", False))
            else str(result.get("error", "WSL Mamba-2 training failed"))
        )
        metrics = dict(result.get("metrics", {}) or {})
        quality_failures: list[str] = []
        quality_window_gate: dict[str, int | float] = {}
        if self._should_use_full_wsl_mamba2_training() and bool(result.get("ok", False)):
            min_windows = int(getattr(self.config, "wsl_mamba2_min_full_windows", 30000) or 30000)
            min_epochs = int(getattr(self.config, "wsl_mamba2_min_full_epochs", 24) or 24)
            window_count = int(metrics.get("window_count", 0) or 0)
            trained_epochs = int(metrics.get("trained_epochs", 0) or 0)
            row_count = int(metrics.get("row_count", 0) or len(training_frame))
            max_possible_windows = max(0, row_count - int(sidecar_sequence_length) + 1)
            near_full_window_floor = int(max(1, min_windows) * 0.95)
            effective_min_windows = min_windows
            if max_possible_windows > 0 and max_possible_windows < min_windows:
                if max_possible_windows >= near_full_window_floor:
                    effective_min_windows = max_possible_windows
                    self.logger.info(
                        "Adjusted WSL Mamba-2 full-training window gate to exported CSV capacity | "
                        "symbol=%s | timeframe=%s | rows=%s | sequence_length=%s | requested_windows=%s | effective_windows=%s",
                        symbol,
                        timeframe,
                        row_count,
                        sidecar_sequence_length,
                        min_windows,
                        effective_min_windows,
                    )
                else:
                    quality_failures.append(f"available_windows {max_possible_windows} < required {min_windows}")
            quality_window_gate = {
                "requested_min_windows": int(min_windows),
                "effective_min_windows": int(effective_min_windows),
                "row_count": int(row_count),
                "sequence_length": int(sidecar_sequence_length),
                "max_possible_windows": int(max_possible_windows),
                "near_full_window_floor": int(near_full_window_floor),
            }
            if window_count < effective_min_windows:
                quality_failures.append(f"window_count {window_count} < required {effective_min_windows}")
            if trained_epochs < min_epochs:
                quality_failures.append(f"trained_epochs {trained_epochs} < required {min_epochs}")
            if quality_failures:
                status = "quality_failed"
                message = "WSL Mamba-2 full training did not meet quality gates: " + "; ".join(quality_failures)
        report_path = self.root / "research" / "reports" / f"wsl_mamba2_sidecar_train_{sidecar_manifest_path.stem}.json"
        report_payload = {
            "component": "wsl_mamba2_sidecar",
            "source_manifest_path": str(Path(manifest_path).resolve()),
            "sidecar_training_manifest_path": str(sidecar_manifest_path),
            "csv_path": str(csv_path.resolve()),
            "artifact_path": str(artifacts["wsl_mamba2"].resolve()),
            "started_at": started_at_dt.isoformat(timespec="seconds"),
            "finished_at": finished_at_dt.isoformat(timespec="seconds"),
            "duration_seconds": round(duration_seconds, 3),
            "duration_human": self._format_duration(duration_seconds),
            "requested_epochs": sidecar_epochs,
            "sequence_length": sidecar_sequence_length,
            "batch_size": sidecar_batch_size,
            "d_model": sidecar_d_model,
            "learning_rate": sidecar_learning_rate,
            "isolated_process": bool(isolate_sidecar),
            "feature_columns": feature_columns,
            "target_distribution": {
                str(key): int(value)
                for key, value in training_frame["mamba2_target"].value_counts().sort_index().to_dict().items()
            },
            "bridge_result": result,
            "quality_failures": quality_failures,
            "quality_window_gate": quality_window_gate,
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return {
            "component": "wsl_mamba2_sidecar",
            "status": status,
            "message": message,
            "artifact_path": str(artifacts["wsl_mamba2"].resolve()),
            "report_path": str(report_path.resolve()),
            "sample_count": int(len(training_frame)),
            "feature_count": int(len(feature_columns)),
            "metrics": {
                **metrics,
                "started_at": started_at_dt.isoformat(timespec="seconds"),
                "finished_at": finished_at_dt.isoformat(timespec="seconds"),
                "duration_seconds": round(duration_seconds, 3),
                "duration_human": self._format_duration(duration_seconds),
                "device": str(result.get("device", "") or ""),
                "requested_epochs": sidecar_epochs,
                "sequence_length": sidecar_sequence_length,
                "batch_size": sidecar_batch_size,
                "d_model": sidecar_d_model,
                "isolated_process": bool(isolate_sidecar),
                "attempt": str(result.get("attempt", "") or ""),
                "request_path": str(result.get("request_path", "") or ""),
                "result_path": str(result.get("result_path", "") or ""),
                "stdout_path": str(result.get("stdout_path", "") or ""),
                "stderr_path": str(result.get("stderr_path", "") or ""),
                "full_training_enabled": bool(self._should_use_full_wsl_mamba2_training()),
                "quality_failures": quality_failures,
                "quality_window_gate": quality_window_gate,
            },
        }

    def train_model_stack(
        self,
        *,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        progress_callback: object | None = None,
        stop_event: Event | None = None,
        resume: bool = False,
    ) -> dict[str, object]:
        self._training_progress_callback = progress_callback
        self._training_stop_event = stop_event
        self._enforce_commodity_nextgen_quality_baseline(
            symbol=symbol,
            timeframe=timeframe,
            progress_callback=progress_callback,
        )
        source_manifest_path: Path | None = None
        self._emit_progress(
            progress_callback, "train_stack", 2, f"Connecting to MT5 for model-stack training: {symbol}"
        )
        self.connector.connect()
        try:
            self._raise_if_training_stopped(
                stop_event, progress_callback, stage_key="connect_mt5", percent=4.0, detail=f"{symbol} {timeframe}"
            )
            self._emit(
                progress_callback,
                {"type": "status", "message": f"Preparing model-stack training for {symbol} {timeframe}"},
            )
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "connect_mt5",
                    "title": "Connect MT5",
                    "status": "done",
                    "percent": 6.0,
                    "message": f"Connected to MT5 for {symbol}",
                    "detail": f"symbol={symbol} | timeframe={timeframe}",
                    "component": "connect_mt5",
                },
            )
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "history_preflight",
                    "title": "MT5 History Preflight",
                    "status": "running",
                    "percent": 8.0,
                    "message": f"Preparing MT5 history for {symbol}",
                    "detail": f"symbol={symbol} | timeframe={timeframe}",
                    "component": "history_preflight",
                },
            )
            self._prepare_mt5_history_session(symbol, timeframe)
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "history_preflight",
                    "title": "MT5 History Preflight",
                    "status": "done",
                    "percent": 10.0,
                    "message": f"MT5 history session prepared for {symbol}",
                    "detail": f"symbol={symbol} | timeframe={timeframe}",
                    "component": "history_preflight",
                },
            )
            self._emit_progress(progress_callback, "train_stack", 12, f"Loading primary dataset for {symbol}")
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "load_primary_dataset",
                    "title": "Primary Dataset",
                    "status": "running",
                    "percent": 12.0,
                    "message": f"Loading primary dataset for {symbol}",
                    "detail": f"{start_date or '-'} .. {end_date or '-'}",
                    "component": "load_primary_dataset",
                },
            )
            dataset = self._load_backtest_dataset(symbol, timeframe, bars, start_date, end_date)
            self._raise_if_training_stopped(
                stop_event,
                progress_callback,
                stage_key="load_primary_dataset",
                percent=22.0,
                detail=f"rows={len(dataset)}",
            )
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "load_primary_dataset",
                    "title": "Primary Dataset",
                    "status": "done",
                    "percent": 22.0,
                    "message": f"Loaded primary dataset for {symbol}",
                    "detail": f"rows={len(dataset)} | timeframe={timeframe}",
                    "component": "load_primary_dataset",
                },
            )
            self._emit_progress(progress_callback, "train_stack", 25, f"Loading multi-timeframe context for {symbol}")
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "load_context",
                    "title": "Multi-Timeframe Context",
                    "status": "running",
                    "percent": 25.0,
                    "message": f"Loading multi-timeframe context for {symbol}",
                    "detail": ", ".join(self.config.sequence_timeframes),
                    "component": "load_context",
                },
            )
            timeframe_context = self._load_multi_timeframe_datasets(
                symbol, timeframe, bars, start_date, end_date, primary_dataset=dataset
            )
            self._raise_if_training_stopped(
                stop_event,
                progress_callback,
                stage_key="load_context",
                percent=34.0,
                detail=f"timeframes={', '.join(sorted(timeframe_context.keys()))}",
            )
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "load_context",
                    "title": "Multi-Timeframe Context",
                    "status": "done",
                    "percent": 34.0,
                    "message": f"Loaded multi-timeframe context for {symbol}",
                    "detail": f"timeframes={', '.join(sorted(timeframe_context.keys()))}",
                    "component": "load_context",
                },
            )
            snapshots = self._capture_backtest_snapshots(
                symbol=symbol,
                timeframe=timeframe,
                dataset=dataset,
                timeframe_context=timeframe_context,
                source="train_stack",
                start_date=start_date,
                end_date=end_date,
            )
            self._emit_progress(progress_callback, "train_stack", 38, "Saving source manifest")
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "save_manifest",
                    "title": "Source Manifest",
                    "status": "running",
                    "percent": 38.0,
                    "message": "Saving source manifest",
                    "detail": f"snapshots={len(snapshots)}",
                    "component": "save_manifest",
                },
            )
            source_manifest_path = self._persist_dataset_manifest(
                manifest_type="stack_training_source",
                symbol=symbol,
                timeframe=timeframe,
                bars=bars,
                start_date=start_date,
                end_date=end_date,
                snapshots=snapshots,
                parameters={
                    "selected_preset": self.config.selected_layer_preset,
                    "sequence_backend": self.config.sequence_backend,
                    "stack_family": self.config.stack_family,
                    "next_gen_router_mode": self.config.next_gen_router_mode,
                    "active_layers": list(self.config.layer_toggles.active_layers()),
                    "training_offline_after_data_download": bool(
                        getattr(self.config, "training_offline_after_data_download", True)
                    ),
                    "training_force_local_model_files": bool(
                        getattr(self.config, "training_force_local_model_files", True)
                    ),
                    "clean_retrain": {
                        "enabled": bool(getattr(self.config, "clean_retrain_enabled", False)),
                        "force_new_version": bool(getattr(self.config, "clean_retrain_force_new_version", True)),
                        "ignore_existing_artifacts": bool(
                            getattr(self.config, "clean_retrain_ignore_existing_artifacts", False)
                        ),
                        "rebuild_feature_contract": bool(
                            getattr(self.config, "clean_retrain_rebuild_feature_contract", False)
                        ),
                        "block_activation_until_gates": bool(
                            getattr(self.config, "clean_retrain_block_activation_until_gates", False)
                        ),
                    },
                },
                notes={
                    "builder": "train_model_stack",
                    "offline_training": (
                        "MT5 OHLCV/context data is snapshotted into parquet files before component training. "
                        "When training_offline_after_data_download is true, MT5 is disconnected and Hugging Face/Transformers are locked to local files before training begins."
                    ),
                },
            )
            self._raise_if_training_stopped(
                stop_event,
                progress_callback,
                stage_key="save_manifest",
                percent=45.0,
                detail=str(source_manifest_path.resolve()),
            )
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "save_manifest",
                    "title": "Source Manifest",
                    "status": "done",
                    "percent": 45.0,
                    "message": "Saved source manifest",
                    "detail": str(source_manifest_path.resolve()),
                    "component": "save_manifest",
                },
            )
            self._write_training_recovery_checkpoint(
                symbol=symbol,
                timeframe=timeframe,
                stage="source_manifest_ready",
                status="running",
                source_manifest_path=source_manifest_path,
                message="MT5 data snapshot is saved; training can be resumed offline from this manifest.",
            )
            if bool(getattr(self.config, "training_offline_after_data_download", True)):
                self._activate_training_offline_snapshot_mode(
                    symbol=symbol,
                    timeframe=timeframe,
                    source_manifest_path=source_manifest_path,
                    progress_callback=progress_callback,
                )
            previous_active_version_status_path = self._capture_previous_active_model_version(symbol, timeframe)
            self._emit_progress(progress_callback, "train_stack", 55, "Training model stack components")
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "train_components",
                    "title": "Model Components",
                    "status": "running",
                    "percent": 55.0,
                    "message": "Training model stack components",
                    "detail": self.config.stack_family,
                    "component": "train_components",
                },
            )
            try:
                summary = self.train_model_stack_from_manifest(
                    manifest_path=source_manifest_path,
                    progress_callback=progress_callback,
                    stop_event=stop_event,
                    resume=resume,
                )
            except BaseException as exc:
                interrupted = isinstance(exc, (InterruptedError, KeyboardInterrupt))
                if not interrupted:
                    self.logger.error(
                        "Model-stack component training failed; full traceback:\n%s",
                        traceback.format_exc(),
                    )
                failure_status = "interrupted" if interrupted else "error"
                failure_summary: dict[str, object] = {
                    "status": failure_status,
                    "message": str(exc) or failure_status,
                    "source_manifest_path": str(source_manifest_path.resolve()),
                    "training_start_date": start_date or "",
                    "training_end_date": end_date or "",
                    "promotion_status": "not_promoted",
                }
                restored_previous = self._restore_previous_active_model_version(
                    previous_active_version_status_path,
                    failure_summary,
                    progress_callback,
                    reason="training_interrupted" if interrupted else "training_error",
                    message=(
                        "Training was interrupted; restored previous trained model version."
                        if interrupted
                        else "Training failed; restored previous trained model version."
                    ),
                )
                self._write_training_recovery_checkpoint(
                    symbol=symbol,
                    timeframe=timeframe,
                    stage="train_components_interrupted" if interrupted else "train_components_error",
                    status=failure_status,
                    source_manifest_path=source_manifest_path,
                    message=(
                        "Training was interrupted; previous trained model version restored."
                        if restored_previous and interrupted
                        else "Training failed; previous trained model version restored."
                        if restored_previous
                        else str(exc) or failure_status
                    ),
                )
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "train_components",
                        "title": "Model Components",
                        "status": "warning" if interrupted else "error",
                        "percent": 93.0,
                        "message": str(failure_summary.get("message", failure_status)),
                        "detail": f"status={failure_status}",
                        "component": "train_components",
                    },
                )
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stack_result",
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "stack_family": self.config.stack_family,
                        "bars": bars,
                        "start_date": start_date or "",
                        "end_date": end_date or "",
                        "source_manifest_path": str(source_manifest_path.resolve()),
                        "summary": failure_summary,
                    },
                )
                raise
            self._raise_if_training_stopped(
                stop_event,
                progress_callback,
                stage_key="train_components",
                percent=93.0,
                detail=str(source_manifest_path.resolve()),
            )
            summary["training_start_date"] = start_date or ""
            summary["training_end_date"] = end_date or ""
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "train_components",
                    "title": "Model Components",
                    "status": "done" if str(summary.get("status", "")).lower() != "error" else "error",
                    "percent": 93.0,
                    "message": str(summary.get("message", "Component training finished")),
                    "detail": f"status={summary.get('status', '-')}",
                    "component": "train_components",
                },
            )
            summary_status = str(summary.get("status", "") or "").strip().lower()

            def _complete_recovery_for_training_run(
                *,
                stage: str,
                message: str,
                status_path: str | Path = "",
                version_status_path: str | Path = "",
            ) -> None:
                seen_paths: set[str] = set()
                manifest_candidates = [
                    source_manifest_path,
                    str(summary.get("source_manifest_path", "") or ""),
                ]
                for manifest_candidate in manifest_candidates:
                    if not manifest_candidate:
                        continue
                    try:
                        checkpoint_path = (
                            self._training_recovery_dir()
                            / f"{self._training_recovery_key(symbol=symbol, timeframe=timeframe, manifest_path=manifest_candidate)}.json"
                        )
                        checkpoint_key = str(checkpoint_path.resolve())
                    except Exception:
                        continue
                    if checkpoint_key in seen_paths:
                        continue
                    seen_paths.add(checkpoint_key)
                    self._complete_training_recovery_checkpoint(
                        checkpoint_path,
                        summary=summary,
                        status_path=status_path,
                        version_status_path=version_status_path,
                        stage=stage,
                        message=message,
                    )

            def _emit_training_result() -> None:
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stack_result",
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "stack_family": self.config.stack_family,
                        "bars": bars,
                        "start_date": start_date or "",
                        "end_date": end_date or "",
                        "source_manifest_path": str(source_manifest_path.resolve()),
                        "summary": summary,
                    },
                )

            if summary_status != "trained":
                summary["promotion_status"] = "not_promoted"
                restored_previous = self._restore_previous_active_model_version(
                    previous_active_version_status_path,
                    summary,
                    progress_callback,
                    reason="failed_candidate",
                    message="Training candidate was not promoted; restored previous trained model version.",
                )
                _complete_recovery_for_training_run(
                    stage="not_promoted_previous_restored" if restored_previous else "not_promoted",
                    message=(
                        "Training candidate was not promoted; previous trained model version restored."
                        if restored_previous
                        else "Training candidate was not promoted."
                    ),
                )
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "write_status",
                        "title": "Status & Registry",
                        "status": "warning",
                        "percent": 99.0,
                        "message": "Candidate was not promoted because it did not finish with status=trained.",
                        "detail": f"status={summary_status}",
                        "component": "write_status",
                    },
                )
                _emit_training_result()
                self._emit_progress(progress_callback, "train_stack", 100, "Training candidate was not promoted")
                return summary
            if bool(getattr(self.config, "training_smoke_test_mode", False)) and bool(
                getattr(self.config, "training_smoke_block_promotion", True)
            ):
                summary["promotion_status"] = "smoke_not_promoted"
                summary["smoke_test"] = True
                restored_previous = self._restore_previous_active_model_version(
                    previous_active_version_status_path,
                    summary,
                    progress_callback,
                    reason="smoke_test_no_promotion",
                    message="Smoke training completed; active trained model version was preserved.",
                )
                _complete_recovery_for_training_run(
                    stage="smoke_completed_previous_restored" if restored_previous else "smoke_completed",
                    message=(
                        "Smoke training completed; previous trained model version restored."
                        if restored_previous
                        else "Smoke training completed without promotion."
                    ),
                )
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "write_status",
                        "title": "Status & Registry",
                        "status": "warning",
                        "percent": 99.0,
                        "message": "Smoke training completed without promoting the 1-epoch model.",
                        "detail": "training_smoke_test_mode=true",
                        "component": "write_status",
                    },
                )
                _emit_training_result()
                self._emit_progress(progress_callback, "train_stack", 100, "Smoke training completed without promotion")
                return summary
            status_path = self._write_symbol_model_status(symbol=symbol, timeframe=timeframe, summary=summary)
            written_status: dict[str, object] = {}
            try:
                written_status = json.loads(status_path.read_text(encoding="utf-8"))
            except Exception:
                written_status = {}
            written_summary_status = (
                str(written_status.get("summary_status", written_status.get("status", summary.get("status", ""))) or "")
                .strip()
                .lower()
            )
            if written_summary_status != "trained":
                summary["status"] = written_summary_status or str(summary.get("status", "") or "")
                summary["status_file"] = str(status_path.resolve())
                summary["quality_gate_validation"] = written_status.get("quality_gate_validation", {})
                summary["message"] = str(
                    written_status.get(
                        "summary_message",
                        "Training candidate was blocked by quality gates and was not promoted.",
                    )
                    or ""
                )
                summary["promotion_status"] = "quality_gate_blocked"
                restored_previous = self._restore_previous_active_model_version(
                    previous_active_version_status_path,
                    summary,
                    progress_callback,
                    reason="quality_gate_blocked",
                    message="Training candidate was blocked by quality gates; restored previous trained model version.",
                )
                _complete_recovery_for_training_run(
                    stage="quality_gate_blocked_previous_restored" if restored_previous else "quality_gate_blocked",
                    message=(
                        "Training candidate was blocked by quality gates; previous trained model version restored."
                        if restored_previous
                        else "Training candidate was blocked by quality gates."
                    ),
                    status_path=status_path,
                )
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "write_status",
                        "title": "Status & Registry",
                        "status": "warning",
                        "percent": 99.0,
                        "message": "Candidate was not promoted because quality gates did not pass.",
                        "detail": f"status={written_summary_status or '-'}",
                        "component": "write_status",
                    },
                )
                _emit_training_result()
                self._emit_progress(
                    progress_callback, "train_stack", 100, "Training candidate was blocked by quality gates"
                )
                return summary
            try:
                version_status_path = self._snapshot_model_stack_version(
                    symbol=symbol,
                    timeframe=timeframe,
                    stack_family=self.config.stack_family,
                    status_path=status_path,
                )
                summary["model_version_status_file"] = str(version_status_path.resolve())
            except Exception as exc:
                self.logger.warning("Could not snapshot trained model version: %s", exc)
            summary["status_file"] = str(status_path.resolve())
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "write_status",
                    "title": "Status & Registry",
                    "status": "running",
                    "percent": 96.0,
                    "message": "Writing status and experiment registry",
                    "detail": str(status_path.resolve()),
                    "component": "write_status",
                },
            )
            self._register_training_experiment(
                symbol=symbol,
                timeframe=timeframe,
                summary=summary,
                manifest_path=str(source_manifest_path.resolve()),
                start_date=start_date,
                end_date=end_date,
            )
            summary["promotion_status"] = "promoted"
            _complete_recovery_for_training_run(
                stage="registered",
                message="Training candidate was promoted and registered.",
                status_path=status_path,
                version_status_path=summary.get("model_version_status_file", "") or "",
            )
            self._emit(
                progress_callback,
                {
                    "type": "train_stage",
                    "stage_key": "write_status",
                    "title": "Status & Registry",
                    "status": "done",
                    "percent": 99.0,
                    "message": "Saved status and experiment registry",
                    "detail": str(status_path.resolve()),
                    "component": "write_status",
                },
            )
            payload = {
                "type": "train_stack_result",
                "symbol": symbol,
                "timeframe": timeframe,
                "stack_family": self.config.stack_family,
                "bars": bars,
                "start_date": start_date or "",
                "end_date": end_date or "",
                "source_manifest_path": str(source_manifest_path.resolve()),
                "summary": summary,
            }
            self._emit(progress_callback, payload)
            self._emit_progress(progress_callback, "train_stack", 100, "Model stack training finished")
            self._emit(progress_callback, {"type": "status", "message": f"Model stack training finished for {symbol}"})
            return summary
        except InterruptedError as exc:
            source_manifest_text = str(source_manifest_path.resolve()) if isinstance(source_manifest_path, Path) else ""
            summary = {
                "status": "stopped",
                "message": str(exc),
                "source_manifest_path": source_manifest_text,
                "training_manifest_path": "",
                "report_path": "",
                "components": [],
            }
            self._emit(
                progress_callback,
                {
                    "type": "train_stack_result",
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "stack_family": self.config.stack_family,
                    "bars": bars,
                    "start_date": start_date or "",
                    "end_date": end_date or "",
                    "source_manifest_path": source_manifest_text,
                    "summary": summary,
                },
            )
            return summary
        finally:
            self._training_progress_callback = None
            self._training_stop_event = None
            self.connector.shutdown()