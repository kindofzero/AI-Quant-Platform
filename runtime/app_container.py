from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from config import AppConfig, MT5Credentials
from data_manager import DataManager
from data_lake import LocalDataLake
from datasets.builders.dataset_manifest import DatasetManifestStore
from datasets.builders.market_dataset_builder import MarketDatasetBuilder
from datasets.builders.training_dataset_builder import TrainingDatasetBuilder
from features.store.feature_set_registry import FeatureSetRegistry
from mt5_connector import MT5Connector
from mt5_tester import MT5StrategyTesterBridge
from risk_manager import RiskManager
from serving.market_intelligence.news_ingest_service import NewsIngestService, NewsIngestServiceConfig
from training.experiment_leaderboard import ExperimentLeaderboard
from training.model_registry import FileModelRegistry
from training.pipelines.manifest_training_pipeline import ManifestAwareTrainingPipeline
from training.pipelines.multi_model_orchestrator import MultiModelTrainingOrchestrator


@dataclass(slots=True)
class AppDependencies:
    connector: MT5Connector
    data_manager: DataManager
    data_lake: LocalDataLake
    dataset_manifest_store: DatasetManifestStore
    feature_set_registry: FeatureSetRegistry
    market_dataset_builder: MarketDatasetBuilder
    training_dataset_builder: TrainingDatasetBuilder
    model_registry: FileModelRegistry
    experiment_leaderboard: ExperimentLeaderboard
    news_ingest_service: NewsIngestService
    splitter: object
    training_pipeline: ManifestAwareTrainingPipeline
    multi_model_orchestrator: MultiModelTrainingOrchestrator
    risk_manager: RiskManager
    mt5_tester: MT5StrategyTesterBridge


def build_app_dependencies(
    *,
    root: Path,
    config: AppConfig,
    signal_stack_factory: Callable[..., object],
    director_stack_factory: Callable[..., object],
    mamba2_trainer_factory: Callable[..., object],
) -> AppDependencies:
    credentials = MT5Credentials(
        login=int(config.mt5_login or 0),
        password=str(config.mt5_password or ""),
        server=str(config.mt5_server or ""),
    )
    connector = MT5Connector(config.terminal_path, credentials, magic_number=config.magic_number)
    data_manager = DataManager(connector, cache_dir=config.cache_dir)
    data_lake = LocalDataLake(root)
    dataset_manifest_store = DatasetManifestStore(root, data_lake=data_lake)
    feature_set_registry = FeatureSetRegistry(root, data_lake=data_lake)
    market_dataset_builder = MarketDatasetBuilder(root, data_lake, dataset_manifest_store)
    training_dataset_builder = TrainingDatasetBuilder(
        root,
        dataset_manifest_store,
        feature_set_registry,
    )
    model_registry = FileModelRegistry(root / config.registry_dir)
    experiment_leaderboard = ExperimentLeaderboard(root)
    news_ingest_service = NewsIngestService(
        NewsIngestServiceConfig(
            output_path=config.sentiment_news_feed_path,
            enabled=config.news_ingest_enabled,
            refresh_interval_minutes=config.news_ingest_refresh_minutes,
            request_timeout_seconds=config.news_ingest_request_timeout_seconds,
            allow_insecure_ssl_fallback=config.news_ingest_allow_insecure_ssl_fallback,
            max_entries_per_source=config.news_ingest_max_entries_per_source,
            max_total_records=config.news_ingest_max_total_records,
            google_news_enabled=config.news_ingest_google_news_enabled,
            google_news_language=config.news_ingest_google_news_language,
            google_news_region=config.news_ingest_google_news_region,
            google_news_ceid=config.news_ingest_google_news_ceid,
            extra_rss_urls=list(config.news_ingest_extra_rss_urls),
        )
    )

    from datasets.splits.purged_walk_forward import PurgedWalkForwardSplitter

    splitter = PurgedWalkForwardSplitter(
        walk_forward_splits=config.walk_forward_splits,
        embargo_bars=config.embargo_bars,
    )
    training_pipeline = ManifestAwareTrainingPipeline(
        root,
        dataset_manifest_store,
        splitter,
    )
    multi_model_orchestrator = MultiModelTrainingOrchestrator(
        project_root=root,
        manifest_store=dataset_manifest_store,
        training_dataset_builder=training_dataset_builder,
        catboost_pipeline=training_pipeline,
        signal_stack_factory=signal_stack_factory,
        director_stack_factory=director_stack_factory,
        mamba2_trainer_factory=mamba2_trainer_factory,
        config=config,
    )
    risk_manager = RiskManager(
        risk_per_trade=config.risk_per_trade,
        max_drawdown=config.max_drawdown,
        profit_lock_trigger=config.profit_lock_trigger,
        profit_lock_giveback=config.profit_lock_giveback,
        max_trades_per_day=config.max_trades_per_day,
        atr_stop_multiple=config.atr_stop_multiple,
        take_profit_multiple=config.take_profit_multiple,
        entry_confidence_threshold=config.entry_confidence_threshold,
        ai_exit_entry_gate_enabled=config.ai_exit_entry_gate_enabled,
        ai_exit_close_management_enabled=config.ai_exit_close_management_enabled,
        ai_exit_entry_hold_threshold=config.ai_exit_entry_hold_threshold,
        ai_exit_close_threshold=config.ai_exit_close_threshold,
        ai_exit_force_close_threshold=config.ai_exit_force_close_threshold,
        ai_exit_min_profit_atr=config.ai_exit_min_profit_atr,
        max_consecutive_losses=getattr(config, "max_consecutive_losses", 3),
        daily_loss_limit=getattr(config, "daily_loss_limit", 0.02),
    )
    mt5_tester = MT5StrategyTesterBridge(
        project_root=root,
        terminal_path=config.terminal_path,
        tester_terminal_path=config.tester_terminal_path,
        connector=connector,
        data_manager=data_manager,
        risk_manager=risk_manager,
        layer_toggles=config.layer_toggles,
        signal_stack_factory=signal_stack_factory,
        magic_number=config.magic_number,
        initial_deposit=config.backtest_initial_deposit,
        tester_model=config.mt5_tester_model,
        execution_delay_ms=config.mt5_execution_delay_ms,
        currency=config.backtest_currency,
        context_timeframes=list(config.sequence_timeframes),
        close_on_flat_signal=bool(getattr(config, "backtest_close_on_flat_signal", True)),
    )
    return AppDependencies(
        connector=connector,
        data_manager=data_manager,
        data_lake=data_lake,
        dataset_manifest_store=dataset_manifest_store,
        feature_set_registry=feature_set_registry,
        market_dataset_builder=market_dataset_builder,
        training_dataset_builder=training_dataset_builder,
        model_registry=model_registry,
        experiment_leaderboard=experiment_leaderboard,
        news_ingest_service=news_ingest_service,
        splitter=splitter,
        training_pipeline=training_pipeline,
        multi_model_orchestrator=multi_model_orchestrator,
        risk_manager=risk_manager,
        mt5_tester=mt5_tester,
    )
