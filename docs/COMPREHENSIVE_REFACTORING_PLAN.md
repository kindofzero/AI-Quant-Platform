# Комплексний план рефакторингу MT5 CatBoost Trading Platform

**Дата створення:** 2026-06-14
**Мета:** Перетворення монолітного trading-боту на підтримувану, швидку, тестовану платформу

---

## ФАЗА 0: Аудит та підготовка (1-2 дні)

### Опис
Збір метрик поточного стану кодової бази, фіксація baseline-показників, підготовка інфраструктури для змін.

### Кроки

**0.1 Створити test harness**
- Встановити `pytest`, `pytest-cov`, `pytest-mock`
- Створити `pyproject.toml` з конфігурацією тестування
- Створити `tests/conftest.py` з загальними фікстурами (мок MT5, тестові дані)
- Створити `tests/fixtures/` з JSON-файлами тестових market data

**0.2 Зафіксувати baseline метрики**
- Підрахувати LOC для кожного файлу (main.py, backtester.py, signal_engine.py, тощо)
- Заміряти час запуску бектесту на тестовому датасеті
- Заміряти час live-циклу (від отримання тіку до видачі сигналу)
- Заміряти час завантаження моделей

**0.3 Створити backup гілку**
```
git checkout -b pre-refactor-backup
git commit -m "backup: full codebase before comprehensive refactoring"
git checkout main
```

**0.4 Створити staging-гілку для кожної фази**
```
git checkout -b phase-1-testing
git checkout -b phase-2-config
git checkout -b phase-3-services
...
```

---

## ФАЗА 1: Тестування ядра (3-5 днів)

### Опис
Додати unit-тести для критичних фінансових модулів ДО початку рефакторингу. Це створить safety net.

### Кроки

**1.1 Тести для `risk_manager.py` (пріоритет — найвищий)**
```python
# tests/test_risk_manager.py
- test_position_size_calculation_basic
- test_position_size_with_zero_stop_distance
- test_position_size_respects_volume_min_max
- test_can_trade_respects_max_drawdown
- test_can_trade_respects_profit_lock
- test_can_trade_respects_daily_cap
- test_trailing_stop_long_position
- test_trailing_stop_short_position
- test_trailing_stop_breakeven_trigger
- test_dynamic_take_profit_trend_regime
- test_dynamic_take_profit_mean_reversion
- test_initial_protection_confidence_scaling
- test_initial_protection_regime_adjustment
- test_risk_budget_multiplier_next_gen
- test_risk_budget_multiplier_deep_stack
- test_equity_protection_drawdown
- test_equity_protection_profit_lock
```

**1.2 Тести для `strategies.py`**
```python
# tests/test_strategies.py
- test_compute_indicators_basic
- test_compute_indicators_nan_handling
- test_momentum_signals_buy_condition
- test_momentum_signals_sell_condition
- test_mean_reversion_signals_oversold
- test_mean_reversion_signals_overbought
- test_true_range_calculation
- test_rsi_boundaries
- test_zscore_calculation
```

**1.3 Тести для `regime.py`**
```python
# tests/test_regime.py
- test_detect_trend_regime
- test_detect_mean_reversion_regime
- test_detect_high_volatility
- test_detect_accumulation
- test_detect_neutral
- test_regime_score_values
```

**1.4 Тести для `ml_model.py`**
```python
# tests/test_ml_model.py
- test_fractional_differentiate
- test_build_dataset_basic
- test_build_dataset_empty_signals
- test_walk_forward_splits
- test_purged_walk_forward_no_overlap
- test_predict_probabilities_untrained
- test_align_inference_features_missing
- test_align_inference_features_strict_mode
```

**1.5 Інтеграційний тест signal_engine**
```python
# tests/test_signal_engine.py
- test_score_frame_produces_valid_output
- test_countertrend_buy_filter_blocks
- test_bearish_reversal_sell_overrides
- test_ensemble_uncertainty_filter
- test_top_down_gate_strict_mode
- test_quantum_meta_learner_blending
```

**1.6 Coverage target: 80% для risk_manager, strategies, regime; 60% для ml_model, signal_engine**

---

## ФАЗА 2: Immutable Config + валідація (2-3 дні)

### Опис
Замінити мутований `AppConfig` на immutable конфігурацію з pydantic валідацією. Це усуне race conditions та невалідні стани.

### Кроки

**2.1 Створити `config_schema.py` з pydantic моделями**
```python
# config_schema.py
from pydantic import BaseModel, Field, validator

class LayerToggles(BaseModel):
    use_legacy_signal_pipeline: bool = True
    enable_feature_pipeline: bool = False
    # ... всі 27 toggle-ів з валідацією

class AppConfig(BaseModel):
    terminal_path: str
    symbols: list[str] = ["XAUUSD.r"]
    risk_per_trade: float = Field(0.01, ge=0.001, le=0.10)
    max_drawdown: float = Field(0.15, ge=0.01, le=0.50)
    # ... всі параметри з bounds

    @validator('timeframe')
    def validate_timeframe(cls, v):
        allowed = {"M1","M5","M15","M30","H1","H4","D1","W1","MN1"}
        if v not in allowed:
            raise ValueError(f'timeframe must be one of {allowed}')
        return v
```

**2.2 Створити `ConfigSnapshot` — frozen версію**
```python
class ConfigSnapshot:
    """Immutable snapshot конфігу на момент старту сесії"""
    def __init__(self, config: AppConfig):
        self._data = config.dict()

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def __getattr__(self, name):
        if name.startswith('_'):
            return super().__getattribute__(name)
        return self._data.get(name)
```

**2.3 Міграція `load_config()`**
- Старий `config.py:load_config()` залишається для зворотної сумісності
- Новий `config_schema.py:load_validated_config()` використовує pydantic
- Додати `config.validate()` який кидає винятки при невалідних значеннях

**2.4 Прибрати мутацію конфігу з оркестраторів**
- Замінити `self.config.sequence_train_max_samples = 30000` на передачу параметрів через method args
- Створити `TrainingOverrides` dataclass для тимчасових змін під час навчання

---

## ФАЗА 3: DI та Service Layer (5-7 днів)

### Опис
Розбити `TradingApplication` (1,892 рядки) на незалежні сервіси з явною залежністю. Це найважливіша фаза.

### Кроки

**3.1 Визначити сервіси (Domain-Driven Decomposition)**
```
services/
  model_service.py          # завантаження, кешування, versioning моделей
  trading_service.py        # live loop, обробка позицій
  signal_service.py         # scoring, gating, blending (з signal_engine)
  backtest_service.py       # симуляція, equity curve
  config_service.py         # immutable config management
  mt5_service.py            # з'єднання, синхронізація, credentials
  data_service.py           # dataset loading, caching, manifests
  report_service.py         # генерація звітів, equity curves
  model_version_service.py  # versioning, snapshots, promotion
```

**3.2 Створити `ModelService` (вилучити з main.py)**
```python
# services/model_service.py
class ModelService:
    def __init__(self, config: ConfigSnapshot, root: Path):
        self._config = config
        self._root = root
        self._cache: dict[str, CatBoostMetaModel] = {}  # model cache!

    def get_catboost(self, symbol: str, timeframe: str) -> CatBoostMetaModel:
        key = f"{symbol}:{timeframe}"
        if key not in self._cache:
            self._cache[key] = self._load_model(symbol, timeframe)
        return self._cache[key]

    def invalidate_cache(self, symbol: str = None):
        if symbol:
            self._cache = {k: v for k, v in self._cache.items() if not k.startswith(symbol)}
        else:
            self._cache.clear()

    def load_sequence_stack(self, symbol: str, timeframe: str) -> MultiArchitectureSequenceStack:
        # ... завантаження DL-моделей з кешем

    def get_director_stack(self, symbol: str, timeframe: str):
        # ... завантаження director
```

**3.3 Створити `TradingService` (вилучити live loop з main.py)**
```python
# services/trading_service.py
class TradingService:
    def __init__(self, config, mt5_service, model_service, signal_service, risk_manager):
        self._config = config
        self._mt5 = mt5_service
        self._models = model_service
        self._signals = signal_service
        self._risk = risk_manager

    def run_live_cycle(self, symbol: str, timeframe: str) -> list[TradeActionResult]:
        # single cycle of live trading
        ...

    def start_live_session(self, symbols: list[str], timeframe: str, stop_event: Event):
        # continuous live loop
        ...
```

**3.4 Створити `ConfigService` з immutable snapshots**
```python
# services/config_service.py
class ConfigService:
    def __init__(self, config_path: Path):
        self._path = config_path
        self._snapshot = self._load_and_validate()

    @property
    def snapshot(self) -> ConfigSnapshot:
        return self._snapshot

    def create_session_overrides(self, **kwargs) -> ConfigSnapshot:
        """Створює новий snapshot з тимчасовими змінами"""
        overrides = self._snapshot._data.copy()
        overrides.update(kwargs)
        return ConfigSnapshot(AppConfig(**overrides))
```

**3.5 Мігрувати `TradingApplication` на використання сервісів**
```python
# main.py (після рефакторингу — ~150 рядків)
class TradingApplication:
    def __init__(self, config: AppConfig):
        self.config_service = ConfigService(config)
        self.mt5_service = MT5Service(self.config_service.snapshot)
        self.model_service = ModelService(self.config_service.snapshot, self.root)
        self.data_service = DataService(self.config_service.snapshot, self.root)
        self.signal_service = SignalService(self.model_service, self.config_service.snapshot)
        self.risk_manager = RiskManager.from_config(self.config_service.snapshot)
        self.trading_service = TradingService(
            self.config_service.snapshot, self.mt5_service,
            self.model_service, self.signal_service, self.risk_manager
        )
        self.backtest_service = BacktestService(self.config_service.snapshot, self.model_service, self.data_service)
        self.report_service = ReportService(self.root)
        self.model_version_service = ModelVersionService(self.config_service.snapshot, self.root)
```

**3.6 Прибрати проксі-патерн з оркестраторів**
- Замінити `__getattr__` на явну передачу сервісів через конструктор
- Оркестратори стають stateless — приймають inputs, повертають outputs

---

## ФАЗА 4: Очищення main.py (2-3 дні)

### Опис
Видалити всі обгорткові методи та перенести business logic у відповідні сервіси.

### Кроки

**4.1 Видалити ~40 wrapper-методів з TradingApplication**
- `_read_text_with_detected_encoding` → викликати напряму з `mt5_terminal_config`
- `_file_sha256` → напряму з `mt5_terminal_config`
- `_upsert_ini_key` → напряму з `mt5_terminal_config`
- `_symbol_key` → utility function
- `_symbol_alias_candidates` → utility function
- `_parse_iso_date` → utility function
- `_normalize_path_key` → `ModelCatalogOrchestrator`
- `_root_relative_path` → utility function
- `_walk_forward_accuracy_values` → `ModelQualityOrchestrator`
- `_training_quality_preset_key` → `ConfigService`
- `_is_full_quality_training_mode` → `ConfigService`
- `_should_restore_manifest_contract_for_training` → `ConfigService`
- `_full_quality_float` → `ConfigService`
- `_full_quality_float_from_mapping` → `ConfigService`

**4.2 Перенести model version management**
- Всі `_model_version_*` методи → `ModelVersionService`
- `_build_model_version_id`, `_model_number_index_path`, `_load_model_number_index`
- `_save_model_number_index`, `_assign_model_number_in_index`
- `_write_model_numbered_status`, `_set_model_number_record`
- `_model_snapshot_signature`, `_sync_active_status_to_model_version`
- `_ensure_all_model_numbers`, `_snapshot_model_stack_version`
- `activate_model_stack_version`, `delete_model_stack_version`

**4.3 Перенести model catalog methods**
- `_collect_model_bundle_files` → `ModelCatalogOrchestrator`
- `_remap_bundle_paths` → `ModelCatalogOrchestrator`
- `_legacy_current_artifact_paths` → `ModelCatalogOrchestrator`
- `_symbol_model_artifact_paths` → `ModelCatalogOrchestrator`
- `_component_artifact_path_overrides` → `ModelCatalogOrchestrator`
- `_migrate_legacy_current_artifacts` → `ModelCatalogOrchestrator`
- `_resolved_symbol_model_artifact_paths` → `ModelCatalogOrchestrator`
- `_write_symbol_model_status` → `ModelCatalogOrchestrator`
- `_compact_model_status_snapshot` → `ModelCatalogOrchestrator`

**4.4 Перенести backtest/live helpers**
- `_enforce_forward_boundary` → `BacktestService`
- `_enforce_expected_model_id` → `BacktestService`
- `_capture_market_snapshot` → `DataService`
- `_capture_backtest_snapshots` → `DataService`
- `_validate_backtest_period` → `BacktestService`
- `_validate_backtest_primary_dataset` → `BacktestService`
- `_history_unavailable_message` → `DataService`
- `_warm_up_python_backtest_history` → `DataService`
- `_trim_live_frame`, `_trim_live_context` → `TradingService`
- `_recover_live_connection` → `TradingService`
- `_serialize_decision`, `_serialize_actions` → `TradingService`

**4.5 Result: main.py ≤ 200 рядків**

---

## ФАЗА 5: Реструктуризація signal_engine.py (3-4 дні)

### Опис
Розбити 1,305-рядковий SignalEngine на модулі за responsibility.

### Кроки

**5.1 Виділити signal_gating.py (filtrowa.signaliv)**
```python
# signal/gating.py
class SignalGating:
    def apply_countertrend_filter(self, scored: pd.DataFrame, config) -> pd.DataFrame
    def apply_bearish_reversal(self, scored: pd.DataFrame, config) -> pd.DataFrame
    def apply_regime_ev_filter(self, scored: pd.DataFrame, config) -> pd.DataFrame
    def apply_ensemble_uncertainty_filter(self, scored: pd.DataFrame, config) -> pd.DataFrame
    def apply_top_down_gate(self, scored: pd.DataFrame, config, context) -> pd.DataFrame
    def apply_quantum_entry_confirmation(self, scored: pd.DataFrame, config) -> pd.DataFrame
    def apply_portfolio_risk_overlay(self, scored: pd.DataFrame, config) -> pd.DataFrame
```

**5.2 Виділити signal_blending.py (zvedennya.signaliv)**
```python
# signal/blending.py
class SignalBlender:
    def blend_probabilities(self, scored: pd.DataFrame, weights: BlendWeights) -> pd.Series
    def compute_model_confidence(self, scored: pd.DataFrame) -> pd.Series
    def compute_model_agreement(self, scored: pd.DataFrame) -> pd.Series
    def apply_quantum_meta_learner(self, scored: pd.DataFrame, meta_learner) -> pd.DataFrame
```

**5.3 Виділити signal_scoring.py (otsinka.modeliv)**
```python
# signal/scoring.py
class ModelScorer:
    def score_catboost(self, frame, meta_model) -> pd.Series
    def score_sequence(self, frame, sequence_model) -> pd.Series
    def score_tree_ensemble(self, frame, tree_ensemble) -> pd.Series
    def score_finrl(self, frame, finrl_layer) -> pd.Series
    def score_director(self, frame, director_stack) -> pd.DataFrame
```

**5.4 Створити signal/pipeline.py — координатор**
```python
# signal/pipeline.py
class SignalPipeline:
    def __init__(self, config, models: ModelService):
        self._scorer = ModelScorer(models)
        self._blender = SignalBlender(config)
        self._gating = SignalGating(config)

    def process(self, frame, context=None) -> pd.DataFrame:
        scored = self._scorer.score_all(frame)
        scored = self._blender.blend(scored)
        scored = self._gating.apply_all(scored, context)
        return scored
```

**5.5 Залишити `signal_engine.py` як thin facade (для backward compatibility)**

---

## ФАЗА 6: Оптимізація продуктивності (3-5 днів)

### Опис
Прискорити critical paths: inference, feature computation, model loading.

### Кроки

**6.1 Model Caching в ModelService**
```python
# Проблема: моделі завантажуються при кожному циклі
# Рішення: singleton cache з LRU eviction
class ModelService:
    _catboost_cache: LRUCache[str, CatBoostMetaModel] = LRUCache(maxsize=16)
    _sequence_cache: LRUCache[str, MultiArchitectureSequenceStack] = LRUCache(maxsize=8)
```

**6.2 ONNX export для CatBoost**
```python
# ml_model.py — додати метод
def export_onnx(self, path: Path):
    self.model.save_model(
        str(path),
        format="onnx",
        export_parameters={"onnx_opset_version": 13}
    )

# serving/onnx_runtime/ — додати CatBoost ONNX runner
class CatBoostONNXRunner:
    def __init__(self, onnx_path: Path):
        self.session = ort.InferenceSession(str(onnx_path))

    def predict(self, features: np.ndarray) -> np.ndarray:
        return self.session.run(None, {"input": features})[1][:, 1]
```

**6.3 Parallel Symbol Scoring**
```python
# services/trading_service.py
from concurrent.futures import ProcessPoolExecutor

class TradingService:
    def score_symbols_parallel(self, symbols: list[str], timeframe: str) -> dict[str, SignalDecision]:
        with ProcessPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(self._score_single, sym, timeframe): sym
                for sym in symbols
            }
            results = {}
            for future in as_completed(futures):
                sym = futures[future]
                results[sym] = future.result()
            return results
```

**6.4 Feature Computation Caching**
```python
# data/cache.py
class FeatureCache:
    def __init__(self, cache_dir: Path):
        self._dir = cache_dir
        self._hash_cache: dict[str, Path] = {}

    def get_or_compute(self, data_hash: str, compute_fn, *args) -> pd.DataFrame:
        cache_path = self._dir / f"{data_hash}.parquet"
        if cache_path.exists():
            return pd.read_parquet(cache_path)
        result = compute_fn(*args)
        result.to_parquet(cache_path)
        return result
```

**6.5 Lazy Loading для рідко використовуваних моделей**
- FinRL, Ensemble Layer, Sentiment — завантажувати тільки коли `enable_*_layer = True`
- Gann Features — обчислювати тільки коли `enable_gann_layer = True`

**6.6 Batch Inference для Sequence Models**
```python
# Замість predict для кожного рядка окремо:
def batch_predict(self, frames: list[pd.DataFrame]) -> list[pd.Series]:
    batch = torch.cat([self._to_tensor(f) for f in frames], dim=0)
    with torch.no_grad(), torch.cuda.amp.autocast():
        outputs = self.model(batch)
    return self._split_outputs(outputs, [len(f) for f in frames])
```

---

## ФАЗА 7: Restructuring training_orchestrator.py (4-6 днів)

### Опис
Розбити найбільший файл (2,594 рядки) на підмодулі.

### Кроки

**7.1 Виділити quality_profiles.py**
```python
# orchestration/quality_profiles.py
class TrainingQualityProfileRegistry:
    """Registry замість 300-рядкового if/elif"""

    _profiles: dict[str, Callable] = {}

    @classmethod
    def register(cls, name: str):
        def decorator(fn):
            cls._profiles[name] = fn
            return fn
        return decorator

    @classmethod
    def prepare(cls, name: str, config, **kwargs) -> dict:
        return cls._profiles[name](config, **kwargs)

@TrainingQualityProfileRegistry.register("full_quality")
def prepare_full_quality(config, **kwargs):
    return {
        "sequence_epochs": config.full_quality_sequence_epochs,
        "sequence_hidden_size": config.full_quality_sequence_hidden_size,
        # ...
    }
```

**7.2 Виділити sidecar_training.py**
```python
# orchestration/sidecar_training.py
class Mamba2SidecarTrainer:
    def __init__(self, config, wsl_bridge):
        ...

    def train(self, dataset, progress_callback=None) -> SidecarResult:
        ...

class Mamba3SidecarTrainer:
    def __init__(self, config, linux_bridge):
        ...

    def train(self, dataset, progress_callback=None) -> SidecarResult:
        ...
```

**7.3 Виділити training_recovery.py**
```python
# orchestration/training_recovery.py
class TrainingRecoveryManager:
    def find_stale_checkpoint(self, max_age_hours: int) -> Path | None:
        ...

    def resume_from_checkpoint(self, checkpoint_path: Path) -> TrainingState:
        ...

    def cleanup_stale_artifacts(self):
        ...
```

**7.4 Виділити training_reports.py**
```python
# orchestration/training_reports.py
class TrainingReportGenerator:
    def generate_html_report(self, summary: dict, metrics: dict) -> Path:
        ...

    def generate_parity_report(self, payload: dict) -> Path:
        ...

    def register_experiment(self, symbol, timeframe, summary, manifest):
        ...
```

**7.5 Залишити TrainingOrchestrator як coordinator (~300-400 рядків)**

---

## ФАЗА 8: Restructuring backtester.py (3-4 дні)

### Опис
Розбити 1,574-рядковий Backtester на компоненти.

### Кроки

**8.1 Виділити backtest/simulation.py**
```python
# backtest/simulation.py
class BarSimulator:
    """Core bar-by-bar simulation loop"""
    def __init__(self, config, risk_manager, trade_manager):
        ...

    def run(self, dataset, signal_engine, start_equity) -> SimulationResult:
        ...
```

**8.2 Виділити backtest/execution.py**
```python
# backtest/execution.py
class ExecutionSimulator:
    """Intrabar SL/TP resolution, pessimistic/optimistic modes"""
    def resolve_intrabar(self, position, bar, mode) -> TradeActionResult:
        ...

    def replay_m1(self, dataset, decisions, config) -> list[TradeActionResult]:
        ...
```

**8.3 Виділити backtest/equity.py**
```python
# backtest/equity.py
class EquityCurveBuilder:
    def build(self, trades, initial_deposit) -> pd.DataFrame:
        ...

    def compute_metrics(self, equity_curve) -> BacktestMetrics:
        ...
```

**8.4 Виділити backtest/engines.py**
```python
# backtest/engines.py
class CustomEventEngine:
    def run(self, config, dataset, signal_engine) -> BacktestResult:
        ...

class VectorBTEngine:
    def run(self, config, dataset, signal_engine) -> BacktestResult:
        ...

class MT5TesterEngine:
    def run(self, config, dataset, signal_engine) -> BacktestResult:
        ...
```

---

## ФАЗА 9: Тестування інтеграції та regression (2-3 дні)

### Опис
Додати integration тests після рефакторингу, зафіксувати regression baseline.

### Кроки

**9.1 Backtest Regression Tests**
```python
# tests/test_backtest_regression.py
- test_xauusd_m15_full_quality_equity_curve
  # Зберігає expected equity curve в fixtures/
  # Порівнює max 2% відхилення

- test_xauusd_m15_profit_factor_above_threshold
- test_xauusd_m15_max_drawdown_below_threshold
```

**9.2 Signal Pipeline Integration Tests**
```python
# tests/test_signal_pipeline_integration.py
- test_full_pipeline_produces_valid_signals
- test_pipeline_with_missing_sequence_model
- test_pipeline_with_missing_tree_ensemble
- test_pipeline_regime_switching
```

**9.3 Config Validation Tests**
```python
# tests/test_config_validation.py
- test_rejects_invalid_timeframe
- test_rejects_out_of_bounds_risk_per_trade
- test_rejects_negative_max_drawdown
- test_valid_config_loads_successfully
```

**9.4 Service Integration Tests**
```python
# tests/test_services_integration.py
- test_model_service_caching
- test_config_service_immutable_snapshots
- test_trading_service_position_lifecycle
```

---

## ФАЗА 10: CI/CD та моніторинг (2-3 дні)

### Опис
Автоматизація тестування та деплою.

### Кроки

**10.1 Створити GitHub Actions pipeline**
```yaml
# .github/workflows/test.yml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: pytest tests/ --cov=. --cov-report=xml
      - uses: codecov/codecov-action@v4
```

**10.2 Додати linting (ruff)**
```bash
ruff check . --fix
ruff format .
```

**10.3 Додати type checking (mypy)**
```bash
mypy main.py ml_model.py signal_engine.py risk_manager.py --ignore-missing-imports
```

**10.4 Створити pre-commit hooks**
```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.5.0
    hooks:
      - id: ruff
      - id: ruff-format
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.10.0
    hooks:
      - id: mypy
```

**10.5 Додати monitoring для live trading**
```python
# monitoring/live_monitor.py
class LiveTradingMonitor:
    def __init__(self, metrics_collector):
        self._metrics = metrics_collector

    def record_cycle_latency(self, latency_ms: float):
        self._metrics.histogram("live_cycle_latency_ms", latency_ms)

    def record_signal_confidence(self, confidence: float):
        self._metrics.histogram("signal_confidence", confidence)

    def record_trade_outcome(self, pnl: float):
        self._metrics.histogram("trade_pnl", pnl)
```

---

## ЗАГАЛЬНИЙ ТАЙМЛАЙН

| Фаза | Опис | Дні | Залежить від |
|------|------|-----|-------------|
| 0 | Аудит та підготовка | 1-2 | — |
| 1 | Тестування ядра | 3-5 | Фаза 0 |
| 2 | Immutable Config | 2-3 | Фаза 0 |
| 3 | DI та Service Layer | 5-7 | Фаза 1, 2 |
| 4 | Очищення main.py | 2-3 | Фаза 3 |
| 5 | Restructuring signal_engine | 3-4 | Фаза 3 |
| 6 | Продуктивність | 3-5 | Фаза 3 |
| 7 | Restructuring training_orchestrator | 4-6 | Фаза 3 |
| 8 | Restructuring backtester | 3-4 | Фаза 3 |
| 9 | Integration tests | 2-3 | Фаза 4-8 |
| 10 | CI/CD та моніторинг | 2-3 | Фаза 9 |
| **Разом** | | **30-45 днів** | |

---

## ПІДСУМКОВІ МЕТРИКИ ДО/ПІСЛЯ

| Метрика | До | Після (ціль) |
|---------|-----|-------------|
| main.py рядків | 1,892 | ≤200 |
| signal_engine.py рядків | 1,305 | ~200 (facade) + 4 модулі |
| backtester.py рядків | 1,574 | ~150 (facade) + 4 модулі |
| training_orchestrator.py рядків | 2,594 | ~400 + 4 модулі |
| Тест coverage (core) | 0% | ≥70% |
| Model loading time | ~5s (кожен цикл) | ~0.5s (cached) |
| Inference latency | ~50ms | ~15ms (ONNX) |
| Time до нового символу | н/а | fast adaptation |
| CI/CD | відсутній | кожен push |

---

## РЕКОМЕНДОВАНІ ІНСТРУМЕНТИ

| Інструмент | Застосування |
|-----------|-------------|
| `pydantic` | Config validation |
| `pytest` + `pytest-cov` | Testing |
| `ruff` | Linting + formatting |
| `mypy` | Type checking |
| `pre-commit` | Git hooks |
| `onnxruntime` | Fast inference |
| `torch.compile` | DL acceleration |
| `joblib` | Parallel computation |
| `diskcache` | Feature/result caching |
| `structlog` | Structured logging |
