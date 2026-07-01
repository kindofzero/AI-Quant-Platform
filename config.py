from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from stack_aliases import canonical_stack_family

# Resolve installation paths without hardcoding an absolute drive layout.
# Priority: explicit environment variable -> path relative to the MT5 robot root.
# MT5_ROBOT_ROOT defaults to the parent of this repository (e.g. ``D:\MT5_robot``),
# which keeps existing single-machine setups working while remaining portable.
_REPO_ROOT = Path(__file__).resolve().parent
_MT5_ROOT = Path(os.getenv("MT5_ROBOT_ROOT", str(_REPO_ROOT.parent)))


def _default_terminal_path() -> str:
    return os.getenv("MT5_TERMINAL_PATH") or str(_MT5_ROOT / "FPMarketsPortable" / "terminal64.exe")


def _default_password_file() -> str:
    return os.getenv("MT5_PASSWORD_FILE") or str(_MT5_ROOT / "FPMarketsPortable" / "password.txt")


def _default_external_model_env_root() -> str:
    return os.getenv("MT5_EXTERNAL_MODEL_ENV_ROOT") or str(_MT5_ROOT / "00__Forecasting Plus" / ".model_envs")


PASSWORD_PATTERNS = {
    "login": r"(?:логін|login)\s+(\d+)",
    "password": r"(?:пасворд|password)\s+([^\r\n]+)",
    "server": r"(?:сервер|server)\s+([^\r\n]+)",
}


@dataclass(slots=True)
class MT5Credentials:
    login: int
    password: str
    server: str


@dataclass(slots=True)
class LayerToggleConfig:
    use_legacy_signal_pipeline: bool = True
    enable_feature_pipeline: bool = False
    enable_gann_layer: bool = False
    enable_triple_barrier_labeling: bool = False
    enable_meta_labeling: bool = False
    enable_sample_weighting: bool = False
    enable_model_registry: bool = False
    enable_sequence_models: bool = False
    enable_xlstm_layer: bool = False
    enable_tcn_layer: bool = False
    enable_patchtst_layer: bool = False
    enable_tft_layer: bool = False
    enable_timesnet_layer: bool = False
    enable_orderflow_tick_ai_layer: bool = False
    enable_ai_scalper_layer: bool = False
    enable_gru_layer: bool = False
    enable_mamba_layer: bool = False
    enable_xgboost_stacker: bool = True
    enable_regime_ml: bool = False
    enable_ai_exit_layer: bool = False
    enable_sentiment_service: bool = False
    enable_unsupervised_regime_service: bool = False
    enable_rl_risk_service: bool = False
    enable_portfolio_optimization_layer: bool = False
    enable_ensemble_layer: bool = False
    enable_finrl_layer: bool = False
    enable_onnx_inference: bool = False
    skip_training_auxiliary_scored_frame: bool = False

    def active_layers(self) -> list[str]:
        active: list[str] = []
        if self.use_legacy_signal_pipeline:
            active.append("legacy_signal_pipeline")
        if self.enable_feature_pipeline:
            active.append("feature_pipeline")
        if self.enable_gann_layer:
            active.append("gann_layer")
        if self.enable_triple_barrier_labeling:
            active.append("triple_barrier_labeling")
        if self.enable_meta_labeling:
            active.append("meta_labeling")
        if self.enable_sample_weighting:
            active.append("sample_weighting")
        if self.enable_model_registry:
            active.append("model_registry")
        if self.enable_sequence_models:
            active.append("sequence_models")
            if self.enable_xlstm_layer:
                active.append("xlstm_layer")
            if self.enable_tcn_layer:
                active.append("tcn_layer")
            if self.enable_patchtst_layer:
                active.append("patchtst_layer")
            if self.enable_tft_layer:
                active.append("tft_layer")
            if self.enable_timesnet_layer:
                active.append("timesnet_layer")
            if self.enable_orderflow_tick_ai_layer:
                active.append("orderflow_tick_ai_layer")
            if self.enable_ai_scalper_layer:
                active.append("ai_scalper_layer")
            if self.enable_gru_layer:
                active.append("gru_layer")
            if self.enable_mamba_layer:
                active.append("mamba_layer")
            if self.enable_xgboost_stacker:
                active.append("xgboost_stacker")
        if self.enable_regime_ml:
            active.append("regime_ml")
        if self.enable_ai_exit_layer:
            active.append("ai_exit_layer")
        if self.enable_sentiment_service:
            active.append("sentiment_service")
        if self.enable_unsupervised_regime_service:
            active.append("unsupervised_regime_service")
        if self.enable_rl_risk_service:
            active.append("rl_risk_service")
        if self.enable_portfolio_optimization_layer:
            active.append("portfolio_optimization_layer")
        if self.enable_ensemble_layer:
            active.append("ensemble_layer")
        if self.enable_finrl_layer:
            active.append("finrl_layer")
        if self.enable_onnx_inference:
            active.append("onnx_inference")
        return active


@dataclass(slots=True)
class FeatureSelectionConfig:
    enabled: bool = False
    method: str = "shap_corr_topk"
    shap_importance_threshold: float = 0.0005
    correlation_threshold: float = 0.95
    max_features: int = 50
    min_features: int = 20
    save_selected_features: bool = True
    selected_features_filename: str = "selected_features.json"
    apply_to_catboost: bool = True
    apply_to_sequence_models: bool = True
    recompute_after_each_training: bool = True
    fallback_to_all_features_if_too_few: bool = True
    disabled_groups: list[str] = field(default_factory=list)
    disabled_features: list[str] = field(default_factory=list)


@dataclass(slots=True)
class GannResearchConfig:
    enabled: bool = False
    mode: str = "off"
    apply_in_training: bool = True
    apply_in_backtest: bool = True
    apply_in_live: bool = False
    modules: list[str] = field(default_factory=lambda: ["time_price", "geometry", "cycles", "events"])
    weight: float = 1.0
    standalone_threshold: float = 0.15
    feature_prefix: str = "gann_"
    require_confluence: bool = False

    def normalized_mode(self) -> str:
        mode = (self.mode or "off").strip().lower()
        return mode if mode in {"off", "standalone", "stacked"} else "off"

    def normalized_modules(self) -> list[str]:
        allowed = {"time_price", "geometry", "cycles", "events"}
        values = [str(value).strip().lower() for value in self.modules]
        selected = [value for value in values if value in allowed]
        return selected or ["time_price", "geometry", "cycles", "events"]


@dataclass(slots=True)
class AppConfig:
    terminal_path: str = field(default_factory=_default_terminal_path)
    tester_terminal_path: str | None = None
    password_file: str = field(default_factory=_default_password_file)
    mt5_login: int = 0
    mt5_password: str = ""
    mt5_server: str = ""
    symbols: list[str] = field(default_factory=lambda: ["XAUUSD.r"])
    symbol_search_filter: str = ""
    stack_family: str = "current"
    selected_stack_scenario: str = "safe"
    selected_layer_preset: str = "legacy_safe"
    timeframe: str = "M15"
    history_bars: int = 5000
    backtest_start_date: str = ""
    backtest_end_date: str = ""
    training_start_date: str = ""
    training_end_date: str = ""
    training_quality_preset: str = "full_quality"
    training_quality_mode: str = ""
    training_smoke_test_mode: bool = False
    training_smoke_block_promotion: bool = True
    training_smoke_sequence_epochs: int = 1
    training_smoke_sequence_length: int = 32
    training_smoke_sequence_hidden_size: int = 16
    training_smoke_sequence_train_max_samples: int = 1200
    training_smoke_sequence_min_samples: int = 24
    training_smoke_foundation_max_windows: int = 16
    training_smoke_wsl_mamba2_training_epochs: int = 1
    training_smoke_wsl_mamba2_max_windows: int = 256
    training_smoke_wsl_mamba2_max_rows: int = 1200
    training_smoke_linux_mamba3_training_epochs: int = 1
    training_smoke_linux_mamba3_max_windows: int = 256
    training_smoke_linux_mamba3_max_rows: int = 1200
    training_offline_after_data_download: bool = True
    training_force_local_model_files: bool = True
    clean_retrain_enabled: bool = False
    clean_retrain_force_new_version: bool = True
    clean_retrain_ignore_existing_artifacts: bool = True
    clean_retrain_rebuild_feature_contract: bool = True
    clean_retrain_block_activation_until_gates: bool = True
    auto_resume_training_after_crash: bool = False
    training_recovery_max_age_hours: int = 72
    backtest_initial_deposit: float = 10000.0
    backtest_engine: str = "custom_event"
    backtest_allow_engine_fallback: bool = False
    backtest_freeze_wsl_mamba2_sidecar: bool = True
    backtest_wsl_mamba2_blend_weight: float = 0.0
    backtest_lot_mode: str = "auto"
    backtest_fixed_lot: float = 0.10
    refresh_seconds: int = 30
    live_market_hours_enforced: bool = True
    live_market_daily_close_hour: int = 23
    live_market_daily_reopen_hour: int = 1
    live_entry_on_new_bar_only: bool = True
    live_manage_positions_intrabar: bool = True
    live_lightweight_intrabar_management: bool = True
    live_prepare_bars: int = 512
    live_analysis_bars: int = 768
    live_context_bars: int = 1024
    live_reconnect_attempts: int = 3
    live_reconnect_delay_seconds: int = 3
    auto_resume_live_after_disconnect: bool = False
    auto_launch_and_resume_live_on_windows_startup: bool = False
    last_live_session_armed: bool = False
    last_live_symbols: list[str] = field(default_factory=list)
    last_live_timeframe: str = ""
    last_live_bars: int = 0
    last_live_refresh_seconds: int = 0
    last_live_dry_run: bool = True
    risk_per_trade: float = 0.015
    max_drawdown: float = 0.0
    profit_lock_trigger: float = 0.0
    profit_lock_giveback: float = 0.0
    max_trades_per_day: int = 5
    max_consecutive_losses: int = 3
    daily_loss_limit: float = 0.02
    atr_stop_multiple: float = 1.55
    take_profit_multiple: float = 2.2
    ml_probability_threshold: float = 0.65
    entry_confidence_threshold: float = 0.30
    countertrend_buy_filter_enabled: bool = True
    countertrend_buy_confidence_ceiling: float = 0.35
    countertrend_buy_m15_drop_atr: float = 0.65
    countertrend_buy_h1_drop_atr: float = 0.35
    countertrend_buy_atr_expansion: float = 1.10
    bearish_reversal_sell_enabled: bool = True
    bearish_reversal_sell_min_score: int = 4
    bearish_reversal_sell_m15_drop_atr: float = 0.85
    bearish_reversal_sell_h1_drop_atr: float = 0.50
    bearish_reversal_sell_atr_expansion: float = 1.05
    regime_ev_filter_enabled: bool = False
    regime_ev_min_atr: float = 0.02
    regime_ev_high_risk_min_atr: float = 0.08
    regime_ev_cost_atr: float = 0.03
    school_risk_multiplier_enabled: bool = False
    school_risk_allow_missing: bool = False
    school_ev_model_path: str = ""
    school_ev_residual_quantile: float = 0.50
    school_ev_cost_stress_atr: float = 0.0
    school_risk_min_multiplier: float = 0.50
    school_risk_neutral_multiplier: float = 0.75
    school_risk_good_multiplier: float = 1.00
    school_risk_elite_multiplier: float = 1.25
    spread_points_backtest: float = 12.0
    backtest_slippage_points: float = 3.0
    backtest_intrabar_mode: str = "pessimistic"
    backtest_execution_mode: str = "m1_replay"
    backtest_execution_timeframe: str = "M1"
    backtest_use_historical_spread: bool = True
    backtest_close_open_positions_at_end: bool = True
    backtest_close_on_flat_signal: bool = True
    backtest_mt5_parity_mode: bool = True
    backtest_allow_walk_forward_refit: bool = False
    backtest_use_model_risk_multiplier: bool = False
    backtest_forward_mode: bool = True
    backtest_forward_require_explicit_dates: bool = True
    backtest_forward_require_training_period: bool = True
    backtest_validate_primary_data: bool = True
    backtest_enforce_signal_integrity: bool = True
    backtest_min_primary_bars: int = 300
    backtest_min_short_primary_bars: int = 50
    backtest_currency: str = "EUR"
    commission_per_lot: float = 7.0
    mt5_tester_model: int = 4
    mt5_execution_delay_ms: int = 150
    walk_forward_splits: int = 5
    embargo_bars: int = 12
    # Probability calibration (Roadmap 3.1): fit an isotonic/Platt map on the
    # out-of-fold walk-forward predictions so catboost_probability reflects true
    # outcome frequencies (better position sizing). Default OFF — enabling changes
    # the probability scale, so re-validate ml_probability_threshold on backtest.
    probability_calibration_enabled: bool = False
    probability_calibration_method: str = "isotonic"  # "isotonic" | "platt"
    sequence_length: int = 48
    sequence_horizon: int = 3
    sequence_min_samples: int = 120
    sequence_blend_weight: float = 0.35
    sequence_backend: str = "torch_lstm"
    sequence_timeframes: list[str] = field(default_factory=lambda: ["M1", "M2", "M3", "M4", "M5", "M6", "M10", "M12", "M15", "M20", "M30", "H1", "H2", "H3", "H4", "H6", "H8", "H12", "D1", "W1", "MN1"])
    sequence_architectures: list[str] = field(default_factory=lambda: ["slstm"])
    orderflow_tick_window: int = 128
    orderflow_book_depth_levels: int = 10
    orderflow_sequence_blend_weight: float = 0.18
    orderflow_min_ticks: int = 256
    orderflow_use_market_book: bool = True
    orderflow_use_ticks: bool = True
    sequence_hidden_size: int = 32
    sequence_num_layers: int = 1
    sequence_dropout: float = 0.0
    sequence_epochs: int = 12
    sequence_batch_size: int = 64
    sequence_gpu_batch_size: int = 256
    sequence_cpu_batch_size: int = 64
    sequence_train_max_samples: int = 0
    sequence_learning_rate: float = 0.001
    sequence_export_onnx: bool = True
    next_gen_router_mode: str = "heuristic"
    next_gen_foundation_mode: str = "all"
    next_gen_use_foundation_features: bool = True
    next_gen_foundation_sources: list[str] = field(default_factory=lambda: ["timesfm", "chronos", "moirai"])
    next_gen_use_regime_router: bool = True
    next_gen_use_strict_risk_layer: bool = True
    next_gen_foundation_device: str = "auto"
    next_gen_foundation_context_length: int = 256
    next_gen_foundation_prediction_length: int = 16
    next_gen_foundation_stride: int = 64
    next_gen_foundation_max_windows: int = 96
    next_gen_timesfm_model_path: str = "external_models/timesfm-2.0-500m-pytorch"
    next_gen_chronos_model_path: str = "external_models/chronos-bolt-tiny"
    next_gen_chronos2_model_path: str = "external_models/chronos-2"
    next_gen_moirai_model_path: str = "external_models/moirai-1.0-R-small"
    external_model_env_root: str = field(default_factory=_default_external_model_env_root)
    experimental_foundation_runtime: str = "disabled"
    wsl_mamba2_bridge_enabled: bool = False
    wsl_mamba2_bridge_auto_start: bool = False
    wsl_mamba2_bridge_host: str = "127.0.0.1"
    wsl_mamba2_bridge_port: int = 8765
    wsl_mamba2_bridge_distro: str = "Ubuntu-24.04"
    wsl_mamba2_bridge_venv_path: str = "~/.venvs/mamba2_bot"
    wsl_mamba2_bridge_timeout_seconds: float = 3.0
    wsl_mamba2_train_sidecar: bool = True
    wsl_mamba2_blend_weight: float = 0.25
    wsl_mamba2_training_epochs: int = 4
    wsl_mamba2_training_batch_size: int = 64
    wsl_mamba2_training_learning_rate: float = 0.0007
    wsl_mamba2_training_d_model: int = 128
    wsl_mamba2_sidecar_max_rows: int = 30000
    wsl_mamba2_full_training_max_rows: int = 30000
    wsl_mamba2_training_max_windows: int = 30000
    wsl_mamba2_sidecar_isolate_process: bool = True
    wsl_mamba2_sidecar_retry_enabled: bool = True
    wsl_mamba2_full_training_enabled: bool = False
    wsl_mamba2_full_training_use_source_rows: bool = True
    wsl_mamba2_min_full_windows: int = 30000
    wsl_mamba2_min_full_epochs: int = 12
    wsl_mamba2_full_training_timeout_seconds: float = 3600.0
    wsl_mamba2_full_training_return_deadzone_vol_multiple: float = 0.12
    linux_mamba3_bridge_enabled: bool = False
    linux_mamba3_bridge_auto_start: bool = False
    linux_mamba3_bridge_host: str = "127.0.0.1"
    linux_mamba3_bridge_port: int = 8766
    linux_mamba3_bridge_distro: str = "Ubuntu-24.04"
    linux_mamba3_bridge_venv_path: str = "~/.venvs/mamba2_bot"
    linux_mamba3_bridge_timeout_seconds: float = 3.0
    linux_mamba3_train_sidecar: bool = True
    mamba3_blend_weight: float = 0.30
    linux_mamba3_training_epochs: int = 12
    linux_mamba3_training_batch_size: int = 4
    linux_mamba3_training_learning_rate: float = 0.00055
    linux_mamba3_training_d_model: int = 96
    linux_mamba3_training_max_windows: int = 30000
    linux_mamba3_sidecar_max_rows: int = 30000
    linux_mamba3_sidecar_isolate_process: bool = True
    linux_mamba3_sidecar_retry_enabled: bool = True
    backtest_freeze_linux_mamba3_sidecar: bool = True
    backtest_mamba3_blend_weight: float = 0.30
    full_quality_sequence_train_max_samples: int = 120000
    full_quality_sequence_epochs: int = 36
    full_quality_sequence_hidden_size: int = 96
    full_quality_sequence_length: int = 192
    full_quality_foundation_max_windows: int = 1536
    full_quality_wsl_mamba2_training_epochs: int = 32
    full_quality_wsl_mamba2_training_d_model: int = 192
    full_quality_wsl_mamba2_training_batch_size: int = 8
    full_quality_wsl_mamba2_max_windows: int = 120000
    full_quality_wsl_mamba2_max_rows: int = 160000
    full_quality_min_catboost_wf_accuracy: float = 0.52
    full_quality_min_deep_wf_accuracy: float = 0.50
    full_quality_min_last_wf_accuracy: float = 0.52
    full_quality_min_backtest_score: float = 70.0
    full_quality_min_profit_factor: float = 1.25
    full_quality_min_win_rate: float = 0.52
    full_quality_max_drawdown_pct: float = 0.20
    full_quality_require_deep_director: bool = True
    full_quality_require_backtest_metrics: bool = False
    full_quality_respect_manifest_contract: bool = False
    quantum_institutional_profile_enabled: bool = True
    quantum_require_institutional_contract: bool = True
    bayesian_meta_learner_enabled: bool = True
    quantum_min_trade_confidence: float = 0.52
    quantum_max_ensemble_uncertainty: float = 0.34
    ensemble_uncertainty_filter_enabled: bool = False
    ensemble_uncertainty_filter_max_uncertainty: float = 0.70
    ensemble_uncertainty_filter_min_components: int = 2
    top_down_gate_enabled: bool = False
    top_down_gate_mode: str = "soft"
    top_down_gate_timeframes: list[str] = field(default_factory=lambda: ["D1", "H4", "H1"])
    top_down_gate_min_agreement: int = 2
    quantum_max_volatility_pressure: float = 1.65
    portfolio_risk_overlay_enabled: bool = True
    pattern_detector_hawkes_enabled: bool = True
    pattern_detector_gnn_enabled: bool = True
    pattern_detector_vit_enabled: bool = False
    training_device: str = "auto"
    sequence_device: str = "auto"
    sequence_use_amp: bool = True
    sequence_pin_memory: bool = True
    sequence_num_workers: int = 2
    sequence_prefetch_factor: int = 2
    sequence_persistent_workers: bool = True
    sequence_use_torch_compile: bool = False
    sequence_xgb_estimators: int = 120
    sequence_xgb_max_depth: int = 3
    sequence_xgb_learning_rate: float = 0.05
    ensemble_blend_weight: float = 0.20
    finrl_blend_weight: float = 0.15
    finrl_algorithm: str = "ppo"
    finrl_runtime: str = "stable_baselines3"
    finrl_total_timesteps: int = 1500
    finrl_reward_scaling: float = 0.0001
    finrl_cost_pct: float = 0.001
    sentiment_model_mode: str = "finbert"
    sentiment_news_feed_path: str = "data/news/live_headlines.jsonl"
    sentiment_finbert_model_path: str = "external_models/finbert"
    sentiment_finbert_model_id: str = "ProsusAI/finbert"
    sentiment_allow_model_download: bool = True
    sentiment_allow_insecure_ssl_fallback: bool = True
    sentiment_llm_model_path: str = ""
    sentiment_lookback_minutes: int = 180
    sentiment_min_confidence: float = 0.55
    news_ingest_enabled: bool = True
    news_ingest_refresh_minutes: int = 15
    news_ingest_request_timeout_seconds: int = 15
    news_ingest_allow_insecure_ssl_fallback: bool = True
    news_ingest_max_entries_per_source: int = 10
    news_ingest_max_total_records: int = 400
    news_ingest_google_news_enabled: bool = True
    news_ingest_google_news_language: str = "en-US"
    news_ingest_google_news_region: str = "US"
    news_ingest_google_news_ceid: str = "US:en"
    news_ingest_extra_rss_urls: list[str] = field(default_factory=list)
    anomaly_detection_enabled: bool = False
    anomaly_detection_method: str = "robust_zscore_hmm"
    anomaly_zscore_window: int = 96
    anomaly_zscore_threshold: float = 2.5
    anomaly_min_regime_confidence: float = 0.58
    anomaly_use_isolation_forest: bool = True
    anomaly_use_liquidity_sweep: bool = True
    anomaly_use_temporal_vae: bool = False
    anomaly_use_tcn_detector: bool = False
    risk_engine_mode: str = "strict_rules"
    bayesian_risk_enabled: bool = False
    monte_carlo_risk_enabled: bool = False
    monte_carlo_risk_paths: int = 500
    kelly_sizing_enabled: bool = False
    dynamic_leverage_enabled: bool = False
    cross_market_reasoning_enabled: bool = False
    cross_market_reference_symbols: list[str] = field(default_factory=lambda: ["DXY", "US100", "US500", "BTCUSD", "XAUUSD"])
    multi_timeframe_context_map: str = "H4=context,H1=bias,M15=setup,M5=execution,tick=micro_timing"
    unsupervised_regime_method: str = "gmm"
    unsupervised_regime_states: int = 6
    unsupervised_regime_min_samples: int = 240
    unsupervised_regime_min_confidence: float = 0.55
    rl_risk_total_timesteps: int = 2000
    rl_risk_algorithm: str = "ppo"
    rl_risk_runtime: str = "stable_baselines3"
    rl_risk_reward_scaling: float = 0.0001
    rl_risk_cost_pct: float = 0.001
    rl_risk_min_fraction: float = 0.25
    rl_risk_max_fraction: float = 1.00
    rl_execution_max_slices: int = 3
    rl_execution_limit_bias_threshold: float = 0.62
    portfolio_optimization_method: str = "volatility_parity"
    portfolio_volatility_target: float = 0.12
    portfolio_correlation_lookback: int = 96
    portfolio_max_symbol_weight: float = 0.35
    portfolio_min_symbol_weight: float = 0.02
    portfolio_rebalance_bars: int = 16
    regime_ml_horizon_bars: int = 8
    regime_ml_min_confidence: float = 0.58
    ai_exit_preset: str = "balanced"
    ai_exit_entry_gate_enabled: bool = True
    ai_exit_close_management_enabled: bool = True
    ai_exit_horizon_bars: int = 6
    ai_exit_entry_hold_threshold: float = 0.52
    ai_exit_close_threshold: float = 0.42
    ai_exit_force_close_threshold: float = 0.25
    ai_exit_min_profit_atr: float = 0.25
    scalper_confidence_threshold: float = 0.78
    scalper_max_spread_points: float = 35.0
    scalper_min_displacement_atr: float = 0.65
    scalper_min_volatility_compression: float = 0.18
    scalper_session_filter: str = "london_ny"
    scalper_allow_signal_override: bool = False
    scalper_use_rl_constraints: bool = True
    adaptive_scalper_enabled: bool = False
    adaptive_scalper_min_score: float = 0.72
    adaptive_scalper_use_online_learning: bool = False
    adaptive_scalper_self_retraining: bool = False
    tick_collector_enabled: bool = True
    tick_collector_max_ticks: int = 50000
    research_supervisor_enabled: bool = True
    research_supervisor_auto_on_startup: bool = False
    research_supervisor_max_leaderboard_rows: int = 500
    research_supervisor_min_trades_for_claim: int = 20
    research_supervisor_output_dir: str = "research/supervisor"
    research_supervisor_dialogue_enabled: bool = True
    research_supervisor_auto_codex_request: bool = True
    scalper_stop_atr_multiple: float = 0.8
    scalper_take_profit_atr_multiple: float = 1.2
    scalper_trailing_atr_multiple: float = 0.55
    cache_dir: str = "cache"
    model_dir: str = "models"
    model_catalog_dir: str = "models/catalog"
    log_dir: str = "logs"
    dataset_dir: str = "datasets"
    feature_store_dir: str = "features/store"
    registry_dir: str = "training/registry"
    dry_run: bool = True
    magic_number: int = 170017
    enable_school_factor_context: bool = False
    session_enable_school_factor_context_override: bool = False
    session_school_risk_multiplier_override: bool = False
    layer_toggles: LayerToggleConfig = field(default_factory=LayerToggleConfig)
    feature_selection: FeatureSelectionConfig = field(default_factory=FeatureSelectionConfig)
    gann: GannResearchConfig = field(default_factory=GannResearchConfig)

    def normalized_stack_family(self) -> str:
        return canonical_stack_family(self.stack_family)

    def normalized_next_gen_foundation_mode(self) -> str:
        mode = (self.next_gen_foundation_mode or "all").strip().lower()
        allowed = {
            "all",
            "timesfm_only",
            "chronos_only",
            "chronos2_only",
            "moirai_only",
            "timesfm_chronos",
            "timesfm_chronos2",
            "timesfm_moirai",
            "chronos_moirai",
            "chronos2_moirai",
            "timesfm_chronos2_moirai",
            "timegpt_only",
            "ttm_only",
            "timegpt_ttm",
            "disabled",
        }
        return mode if mode in allowed else "all"

    def normalized_experimental_foundation_runtime(self) -> str:
        runtime = (self.experimental_foundation_runtime or "disabled").strip().lower()
        allowed = {
            "disabled",
            "chronosx",
            "fincast_tsfm",
            "kronos",
            "moirai_moe",
            "sundial",
            "timemoe",
            "tirex",
            "timesfm_env",
            "mamba2_ssd_wsl",
            "mamba3_ssm_linux",
        }
        return runtime if runtime in allowed else "disabled"

    def resolved_next_gen_foundation_sources(self) -> list[str]:
        mode = self.normalized_next_gen_foundation_mode()
        mapping = {
            "all": ["timesfm", "chronos", "moirai"],
            "timesfm_only": ["timesfm"],
            "chronos_only": ["chronos"],
            "chronos2_only": ["chronos2"],
            "moirai_only": ["moirai"],
            "timesfm_chronos": ["timesfm", "chronos"],
            "timesfm_chronos2": ["timesfm", "chronos2"],
            "timesfm_moirai": ["timesfm", "moirai"],
            "chronos_moirai": ["chronos", "moirai"],
            "chronos2_moirai": ["chronos2", "moirai"],
            "timesfm_chronos2_moirai": ["timesfm", "chronos2", "moirai"],
            "timegpt_only": ["timegpt"],
            "ttm_only": ["ttm"],
            "timegpt_ttm": ["timegpt", "ttm"],
            "disabled": [],
        }
        return list(mapping.get(mode, ["timesfm", "chronos", "moirai"]))

    def active_deep_sequence_architectures(self) -> list[str]:
        selected: list[str] = []
        if self.layer_toggles.enable_tcn_layer:
            selected.append("tcn")
        if self.layer_toggles.enable_tft_layer:
            selected.append("tft")
        return selected or list(self.sequence_architectures)

    @property
    def gann_enabled(self) -> bool:
        return bool(self.gann.enabled) and self.gann.normalized_mode() != "off"

    def normalized_gann_mode(self) -> str:
        return self.gann.normalized_mode()

    def resolved_gann_modules(self) -> list[str]:
        return self.gann.normalized_modules()

    def ensure_runtime_dirs(self, root: Path) -> None:
        for relative in (
            self.cache_dir,
            self.model_dir,
            self.model_catalog_dir,
            self.log_dir,
            self.dataset_dir,
            "data",
            "data/lake",
            "data/lake/raw",
            "data/lake/normalized",
            "data/lake/features",
            "data/lake/labels",
            "data/lake/trades",
            "data/quality",
            "data/snapshots",
            "data/news",
            self.feature_store_dir,
            self.registry_dir,
            "outputs",
            "outputs/gann",
            "research/experiments",
            "research/gann",
            "research/gann/reports",
            "research/reports",
            "datasets/raw",
            "datasets/processed",
            "datasets/manifests",
            "datasets/splits",
            "external_model_envs",
            "features/builders",
            "labeling",
            "models/tabular",
            "models/sequence",
            "models/regime",
            "models/onnx",
            "serving/onnx_runtime",
            "serving/mamba2_wsl",
            "portfolio",
            "monitoring",
            "notebooks",
        ):
            (root / relative).mkdir(parents=True, exist_ok=True)


def load_password_file(path: str | Path) -> MT5Credentials:
    raw_text = Path(path).read_text(encoding="cp1251")
    values: dict[str, str] = {}
    for key, pattern in PASSWORD_PATTERNS.items():
        match = re.search(pattern, raw_text, flags=re.IGNORECASE)
        if not match:
            raise ValueError(f"Cannot parse '{key}' from password file: {path}")
        values[key] = match.group(1).strip()
    return MT5Credentials(
        login=int(values["login"]),
        password=values["password"],
        server=values["server"],
    )


def save_password_file(path: str | Path, credentials: MT5Credentials) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = (
        f"login {int(credentials.login)}\n"
        f"password {credentials.password}\n"
        f"server {credentials.server}\n"
    )
    target.write_text(payload, encoding="cp1251")
    return target


def load_config(path: str | Path | None = None) -> AppConfig:
    if path is None:
        default_path = Path("config.json")
        if default_path.exists():
            path = default_path
        else:
            module_default_path = Path(__file__).resolve().with_name("config.json")
            if module_default_path.exists():
                path = module_default_path
    if path is None:
        return AppConfig()

    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if "layer_toggles" in payload and isinstance(payload["layer_toggles"], dict):
        payload["layer_toggles"] = LayerToggleConfig(**payload["layer_toggles"])
    if "feature_selection" in payload and isinstance(payload["feature_selection"], dict):
        payload["feature_selection"] = FeatureSelectionConfig(**payload["feature_selection"])
    if "gann" in payload and isinstance(payload["gann"], dict):
        payload["gann"] = GannResearchConfig(**payload["gann"])
    payload.pop("mamba2_entry_confidence_threshold", None)
    valid_fields = set(AppConfig.__dataclass_fields__.keys())
    payload = {k: v for k, v in payload.items() if k in valid_fields}
    if str(payload.get("selected_stack_scenario", "") or "").strip().lower() in {"ssd_parallel", "mamba2_ssd_lab"}:
        payload["selected_stack_scenario"] = "microservice_alpha"
    if str(payload.get("experimental_foundation_runtime", "") or "").strip().lower() == "mamba2_ssd":
        payload["experimental_foundation_runtime"] = "mamba2_ssd_wsl"
    if str(payload.get("experimental_foundation_runtime", "") or "").strip().lower() in {"mamba3", "mamba3_linux"}:
        payload["experimental_foundation_runtime"] = "mamba3_ssm_linux"
    # Research overlays are deliberately session-local unless a caller enables
    # them after load. Persisting them silently changes old model contracts and
    # can make a previously validated artifact backtest through a different
    # signal path after an application restart.
    payload["regime_ev_filter_enabled"] = False
    payload["enable_school_factor_context"] = False
    payload["school_risk_multiplier_enabled"] = False
    config = AppConfig(**payload)
    if not str(getattr(config, "mt5_password", "") or "").strip():
        password_file = str(getattr(config, "password_file", "") or "").strip()
        if password_file and Path(password_file).exists():
            try:
                credentials = load_password_file(password_file)
                config.mt5_login = credentials.login
                config.mt5_password = credentials.password
                config.mt5_server = credentials.server
            except Exception:
                pass
    config.stack_family = config.normalized_stack_family()
    normalized_family = config.normalized_stack_family()
    normalized_runtime = config.normalized_experimental_foundation_runtime()
    normalized_scenario = str(getattr(config, "selected_stack_scenario", "") or "").strip().lower()
    explicit_mamba2_ssd = normalized_family == "mamba2_ssd_lab" or "mamba2_ssd" in normalized_scenario
    explicit_mamba3 = normalized_family == "mamba3_lab" or "mamba3" in normalized_scenario
    mamba2_ssd_context = explicit_mamba2_ssd or (normalized_runtime == "mamba2_ssd_wsl" and not explicit_mamba3)
    mamba3_context = explicit_mamba3 or (normalized_runtime == "mamba3_ssm_linux" and not explicit_mamba2_ssd)
    if mamba2_ssd_context:
        config.experimental_foundation_runtime = "mamba2_ssd_wsl"
        config.wsl_mamba2_bridge_enabled = True
        config.wsl_mamba2_bridge_auto_start = True
        config.wsl_mamba2_train_sidecar = True
        config.wsl_mamba2_blend_weight = max(0.0, min(float(config.wsl_mamba2_blend_weight or 0.0), 1.0))
    if mamba3_context:
        config.experimental_foundation_runtime = "mamba3_ssm_linux"
        config.linux_mamba3_bridge_enabled = True
        config.linux_mamba3_bridge_auto_start = True
        config.linux_mamba3_train_sidecar = True
        config.mamba3_blend_weight = max(0.0, min(float(config.mamba3_blend_weight or 0.30), 1.0))
    return config


def save_default_config(path: str | Path = "config.json") -> Path:
    config = AppConfig()
    target = Path(path)
    payload = asdict(config)
    payload["mt5_password"] = ""
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


def save_config(config: AppConfig, path: str | Path = "config.json") -> Path:
    target = Path(path)
    config.stack_family = canonical_stack_family(config.stack_family)
    payload = asdict(config)
    password = str(payload.get("mt5_password", "") or "")
    if password:
        try:
            save_password_file(
                payload.get("password_file") or config.password_file,
                MT5Credentials(
                    login=int(payload.get("mt5_login", 0) or 0),
                    password=password,
                    server=str(payload.get("mt5_server", "") or ""),
                ),
            )
        except Exception:
            pass
    payload["mt5_password"] = ""
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target
