# Quant Platform Roadmap

Технічний roadmap для розвитку `D:\MT5_robot\017_CatBoost` з поточного MT5 Python-бота в production-grade quant platform з deep learning, ONNX inference і portfolio-level risk engine.

## 1. Цільова архітектура

Ціль не в тому, щоб "прикрутити LSTM", а в тому, щоб розділити систему на незалежні шари:

1. `Execution Layer`
- MT5 integration
- order routing
- SL/TP management
- trailing / dynamic TP
- failover / reconnect

2. `Data Layer`
- historical OHLCV
- feature store
- event calendar
- cross-symbol / cross-asset context
- market microstructure features

3. `Research Layer`
- labeling
- walk-forward validation
- purging / embargo
- experiment tracking
- model comparison

4. `Model Layer`
- tabular ML
- sequence DL
- regime models
- exit / sizing models

5. `Inference Layer`
- ONNX export
- ONNX Runtime sessions
- CPU / CUDA / TensorRT / OpenVINO execution
- low-latency scoring

6. `Portfolio Layer`
- alpha aggregation
- exposure control
- correlation-aware sizing
- kill-switches

## 2. Цільова структура проєкту

Поточну структуру краще еволюційно розширити, а не ламати.

### Поточні файли, які зберігаємо

- `main.py`
- `mt5_connector.py`
- `data_manager.py`
- `strategies.py`
- `regime.py`
- `ml_model.py`
- `signal_engine.py`
- `risk_manager.py`
- `trade_manager.py`
- `backtester.py`
- `mt5_tester.py`
- `ui.py`

### Нові папки

- `research/`
- `research/experiments/`
- `research/reports/`
- `datasets/`
- `datasets/raw/`
- `datasets/processed/`
- `features/`
- `features/builders/`
- `features/store/`
- `labeling/`
- `models/`
- `models/tabular/`
- `models/sequence/`
- `models/regime/`
- `models/onnx/`
- `training/`
- `training/pipelines/`
- `training/configs/`
- `serving/`
- `serving/onnx_runtime/`
- `portfolio/`
- `monitoring/`
- `notebooks/`

## 3. Що робити з кожним поточним модулем

### `main.py`

Перетворити з простого orchestration файлу у bootstrap layer.

Що додати:

- окремі режими:
  - `research`
  - `train`
  - `export-onnx`
  - `infer`
  - `portfolio-backtest`
  - `shadow-live`
- dependency container / app factory
- централізований config loader
- запуск model registry
- запуск inference provider

Що винести:

- частину логіки створення моделей
- частину backtest orchestration
- частину runtime configuration

### `mt5_connector.py`

Лишити як low-level gateway до MT5.

Що додати:

- health check heartbeat
- reconnect policy
- slippage capture
- symbol metadata cache
- deal / order history readers
- economic calendar hooks, якщо будуть окремі джерела

Що не додавати сюди:

- ML логіку
- signal generation
- portfolio logic

### `data_manager.py`

Зараз це OHLCV loader. Треба зробити data service.

Що додати:

- historical range loader by date
- multi-symbol synchronized panel loader
- local Parquet / Feather cache
- intraday session filters
- resampling service
- data quality checks:
  - duplicate bars
  - missing bars
  - suspicious spikes
  - timezone normalization

Нові методи:

- `fetch_multi_symbol_range(...)`
- `align_symbol_panel(...)`
- `save_dataset_snapshot(...)`
- `load_dataset_snapshot(...)`
- `validate_dataset(...)`

### `strategies.py`

Тут мають лишитись rule-based alpha blocks.

Що додати:

- breakout alpha
- volatility compression / expansion alpha
- carry / trend persistence alpha
- session-based alpha
- cross-sectional momentum alpha

Ціль:

- мати не одну стратегію, а library of alpha generators

### `regime.py`

Перетворити в окремий regime engine.

Що додати:

- simple statistical regimes:
  - trend
  - mean reversion
  - low vol
  - high vol
  - event risk
- ML regime classifier
- regime persistence score
- regime transition matrix

Майбутня еволюція:

- hidden Markov baseline
- neural regime classifier

### `ml_model.py`

Це має стати model layer, але не перевантажувати один файл назавжди.

На першому етапі:

- лишити CatBoost meta-model як baseline
- винести спільні утиліти:
  - feature selection
  - walk-forward
  - purging
  - embargo
  - sample weights

Потім розділити на:

- `models/tabular/catboost_meta.py`
- `models/tabular/lightgbm_meta.py`
- `models/sequence/lstm_model.py`
- `models/sequence/tcn_model.py`
- `models/sequence/tft_model.py`
- `models/regime/regime_classifier.py`

### `signal_engine.py`

Перетворити в decision engine.

Цільова схема:

1. rule-based alpha signal
2. regime adjustment
3. tabular meta-model filter
4. sequence model score
5. ensemble combiner
6. final execution signal

Що додати:

- score normalization
- model voting
- confidence blending
- signal cooldown
- signal conflict resolution

Ключові нові сутності:

- `SignalComponent`
- `ModelScore`
- `EnsembleDecision`
- `ExecutionIntent`

### `risk_manager.py`

Перетворити в portfolio-aware risk engine.

Зараз тут є:

- risk per trade
- max drawdown
- max trades per day
- SL/TP math

Що додати:

- max symbol exposure
- max asset-class exposure
- max correlated exposure
- max overnight exposure
- volatility targeting
- dynamic leverage caps
- loss streak throttling
- news blackout filter
- model confidence multiplier

Нові методи:

- `portfolio_risk_budget(...)`
- `correlation_adjusted_size(...)`
- `risk_multiplier_from_regime(...)`
- `risk_multiplier_from_model_confidence(...)`

### `trade_manager.py`

Перетворити у policy + execution manager.

Що додати:

- pre-trade checks
- order slicing для великих обсягів
- execution quality capture
- stateful trade lifecycle
- advanced exit policies
- shadow execution mode

Нові exit-модулі:

- `time_stop`
- `volatility_stop`
- `regime_exit`
- `confidence_decay_exit`

### `backtester.py`

Перетворити з single-asset simulator у research backtest engine.

Що додати:

- date-range backtest already added
- fixed/auto lot already added
- multi-symbol portfolio backtest
- correlation-aware backtest
- event-driven simulation
- richer cost model:
  - spread
  - commission
  - slippage
  - variable session liquidity
- benchmark statistics

Що має рахувати:

- CAGR
- Sharpe
- Sortino
- Calmar
- turnover
- average holding time
- hit ratio by regime
- contribution by strategy
- contribution by model family

### `mt5_tester.py`

Лишити як bridge до реального MT5 Strategy Tester.

Що додати:

- parameter sweeps
- batch test launcher
- report collector
- parse MT5 HTML reports
- optimization result ingestion

Ціль:

- використовувати MT5 не тільки для single replay test
- а й для серій оптимізацій і regression checks

### `ui.py`

Перетворити з control panel у lightweight trader workstation.

Що додати:

- model selector
- research mode tab
- ONNX provider status
- performance monitor
- live model confidence
- portfolio exposure panel
- open report button
- experiment comparison

Майбутні вкладки:

- `Research`
- `Models`
- `Portfolio`
- `Execution`
- `Diagnostics`

## 4. Нові модулі, які треба створити

### `features/feature_pipeline.py`

Призначення:

- єдина збірка фіч
- однакова логіка для train / backtest / live

Що має будувати:

- returns ladder
- rolling z-scores
- ATR family
- realized volatility
- Parkinson / Garman-Klass volatility
- momentum across horizons
- mean reversion distances
- volume shocks
- session encodings
- cross-symbol relative strength

### `features/feature_store.py`

Призначення:

- зберігати готові snapshots фіч
- версіонувати набір фіч
- запобігати train/live drift

### `labeling/triple_barrier.py`

Призначення:

- чиста реалізація Triple Barrier Method

Методи:

- `apply_barriers(...)`
- `label_outcomes(...)`
- `compute_vertical_barrier(...)`

### `labeling/meta_labeling.py`

Призначення:

- зібрати target для meta-model

### `labeling/sample_weights.py`

Призначення:

- volatility weighting
- uniqueness weighting
- event importance weighting

### `training/experiment_runner.py`

Призначення:

- запуск серії експериментів
- збереження метрик
- збереження конфігів
- збереження feature manifest

### `training/model_registry.py`

Призначення:

- реєстрація production моделей

Що зберігати:

- `model_name`
- `version`
- `train_window`
- `valid_window`
- `features_version`
- `metrics`
- `artifact_path`
- `onnx_path`
- `status`

### `serving/onnx_runtime/session_manager.py`

Призначення:

- завантаження ONNX моделей
- кешування sessions
- вибір execution provider

Що підтримати:

- `CPUExecutionProvider`
- `CUDAExecutionProvider`
- `TensorrtExecutionProvider`
- `OpenVINOExecutionProvider`

### `serving/onnx_runtime/inference_service.py`

Призначення:

- єдиний API для online inference

Методи:

- `predict_meta(...)`
- `predict_sequence(...)`
- `predict_regime(...)`
- `predict_exit_policy(...)`

### `portfolio/allocator.py`

Призначення:

- розподіл ризику між символами

Методи:

- `rank_opportunities(...)`
- `allocate_risk_budget(...)`
- `cap_correlated_positions(...)`

### `monitoring/drift_monitor.py`

Призначення:

- data drift
- feature drift
- score drift
- live vs backtest divergence

## 5. Модельний стек 2.0

### Layer 1: Baseline models

Першими мають бути:

- CatBoost
- LightGBM

Їхня роль:

- сильний baseline
- explainability
- low-latency
- cheap retraining

### Layer 2: Sequence models

Другими додаємо:

- `LSTM`
- `GRU`
- `TCN`

Використання:

- short-term path prediction
- barrier hit probability
- exit timing support

### Layer 3: Advanced temporal model

Після baseline і sequence:

- `Temporal Fusion Transformer`

Його роль:

- multi-horizon forecasting
- attention over time
- interpretability
- richer temporal context

### Layer 4: Ensemble

Остаточна production схема:

- tabular score
- sequence score
- regime score
- volatility forecast
- confidence combiner

## 6. Де саме використовувати LSTM / Neural Network

### Не робити

- не ставити LSTM як єдиний signal engine
- не замінювати нею risk manager
- не запускати її без strong baseline

### Робити

1. `LSTM для barrier probability`
- чи дійде ціна до TP швидше, ніж до SL

2. `LSTM для return distribution features`
- прогноз short-horizon path shape

3. `NN для regime classification`
- state probabilities

4. `NN для exit policy`
- чи варто виходити раніше

5. `NN для volatility forecast`
- next-N-bar realized vol

## 7. ONNX план інтеграції

### Навіщо

- один production format
- швидший inference
- простіший deployment
- hardware acceleration

### Що робити

1. Train model in PyTorch
2. Export to `ONNX`
3. Validate parity:
- PyTorch output vs ONNX output
4. Run via `onnxruntime`
5. Benchmark:
- CPU
- CUDA
- TensorRT
- OpenVINO

### Що експортувати першим

1. LSTM model
2. TCN model
3. regime classifier
4. exit policy model

### Що не треба експортувати першим

- CatBoost можна лишити нативним на першому етапі
- потім уже уніфікувати

## 8. План по етапах розробки

### Phase 1. Research foundation

Тривалість:

- 1-2 тижні

Роботи:

- створити `features/`
- створити `labeling/`
- створити `training/`
- винести feature engineering з runtime в окремий pipeline
- зробити reproducible dataset snapshots
- зробити purged walk-forward as default

Результат:

- стабільна research база без leakage

### Phase 2. Strong tabular stack

Тривалість:

- 1-2 тижні

Роботи:

- CatBoost v2
- LightGBM benchmark
- richer feature set
- model registry
- experiment tracker

Результат:

- сильний baseline перед deep learning

### Phase 3. Sequence deep learning

Тривалість:

- 2-4 тижні

Роботи:

- LSTM model
- GRU or TCN benchmark
- train/infer API
- sequence dataset window builder
- probability calibration

Результат:

- перша production-grade sequence модель

### Phase 4. ONNX production inference

Тривалість:

- 1-2 тижні

Роботи:

- ONNX export pipeline
- ONNX Runtime session manager
- latency benchmark
- model parity tests

Результат:

- inference stack готовий до live

### Phase 5. Regime + portfolio intelligence

Тривалість:

- 2-3 тижні

Роботи:

- regime classifier
- exposure allocator
- correlation caps
- multi-symbol scoring

Результат:

- бот стає portfolio system, а не single-signal robot

### Phase 6. Smart exits

Тривалість:

- 1-2 тижні

Роботи:

- volatility-aware exits
- time-stop policies
- confidence decay exits
- exit model experiments

Результат:

- сильніший trade management

### Phase 7. Production hardening

Тривалість:

- 1-2 тижні

Роботи:

- drift monitoring
- shadow mode
- live vs backtest comparison
- incident logging
- restart recovery

Результат:

- live-ready platform

## 9. Найближчі конкретні задачі по коду

### Sprint 1

1. Створити:
- `features/feature_pipeline.py`
- `labeling/triple_barrier.py`
- `labeling/meta_labeling.py`
- `training/model_registry.py`

2. Оновити:
- `data_manager.py`
- `ml_model.py`
- `signal_engine.py`

3. Додати:
- experiment manifest JSON
- dataset snapshot manifest JSON

### Sprint 2

1. Створити:
- `models/sequence/lstm_model.py`
- `training/pipelines/train_lstm.py`
- `serving/onnx_runtime/session_manager.py`

2. Додати:
- ONNX export command
- ONNX inference smoke tests

### Sprint 3

1. Створити:
- `portfolio/allocator.py`
- `monitoring/drift_monitor.py`

2. Оновити:
- `risk_manager.py`
- `trade_manager.py`
- `ui.py`

## 10. Які метрики мають вирішувати, чи модель іде в live

Не достатньо тільки `net_pnl`.

Потрібен мінімальний production gate:

- stable walk-forward performance
- positive expectancy
- controlled max drawdown
- acceptable turnover
- acceptable profit factor
- stable performance across regimes
- low inference latency
- output parity between research and live

## 11. Рекомендований порядок впровадження

Правильний порядок:

1. research foundation
2. stronger feature engineering
3. stronger baseline tabular models
4. sequence models
5. ONNX inference
6. portfolio allocator
7. smart exit models
8. monitoring and production hardening

Неправильний порядок:

1. одразу робити "великий AI"
2. одразу лізти в RL
3. одразу міняти весь signal engine на LSTM

## 12. Висновок

Поточний проєкт уже має хорошу основу:

- MT5 integration
- GUI
- Python backtest
- real MT5 tester replay
- CatBoost meta-model
- dynamic SL/TP framework

Найсильніший наступний крок:

- зробити `research + feature + model registry + ONNX inference` як окремий шар

Найбільш практична цільова машина:

- `CatBoost baseline`
- `LSTM/TCN sequence score`
- `regime classifier`
- `ONNX Runtime production inference`
- `portfolio-aware risk allocation`
- `adaptive exit policies`

Це і буде не просто бот, а справжня quant platform.
