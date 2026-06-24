# Quant Platform Target Architecture

Практичний blueprint для перетворення `D:\MT5_robot\017_CatBoost` з MT5 trading application у повноцінну quant platform для research, portfolio-level decision making, live execution і стабільного production monitoring.

Цей документ доповнює [QUANT_PLATFORM_ROADMAP.md](/D:/MT5_robot/017_CatBoost/QUANT_PLATFORM_ROADMAP.md:1) і фокусується не на ідеях, а на цільовій структурі, модулях і порядку впровадження.

## 1. Основна мета

Платформа має одночасно вміти:

- збирати і версіонувати ринкові дані
- рахувати і кешувати фічі
- будувати datasets без leakage
- тренувати кілька сімейств моделей
- порівнювати моделі на однакових data splits
- виводити сигнали на рівні символа і портфеля
- безпечно виконувати угоди в MT5
- контролювати drift, quality і execution reality

Ключовий принцип:

- `research`, `training`, `inference`, `execution`, `monitoring` мають бути розділені

## 2. Цільова схема системи

```text
MT5 / Broker Data
    ->
Data Lake (Parquet / DuckDB)
    ->
Feature Store
    ->
Labeling + Dataset Builder
    ->
Training Pipelines
    ->
Model Registry
    ->
Inference Gateway
    ->
Signal Orchestrator
    ->
Portfolio & Risk Engine
    ->
MT5 Execution Engine
    ->
Monitoring / Drift / Reports
```

## 3. Цільова структура папок

```text
017_CatBoost/
├─ app/
│  ├─ bootstrap/
│  ├─ services/
│  └─ containers/
├─ data/
│  ├─ lake/
│  │  ├─ raw/
│  │  ├─ normalized/
│  │  ├─ features/
│  │  ├─ labels/
│  │  └─ trades/
│  ├─ snapshots/
│  └─ quality/
├─ research/
│  ├─ notebooks/
│  ├─ studies/
│  ├─ experiments/
│  └─ reports/
├─ features/
│  ├─ builders/
│  ├─ selectors/
│  ├─ store/
│  └─ schemas/
├─ labeling/
│  ├─ triple_barrier/
│  ├─ meta_labeling/
│  ├─ weights/
│  └─ regimes/
├─ datasets/
│  ├─ builders/
│  ├─ splits/
│  └─ manifests/
├─ models/
│  ├─ tabular/
│  ├─ sequence/
│  ├─ regime/
│  ├─ portfolio/
│  ├─ rl/
│  └─ onnx/
├─ training/
│  ├─ pipelines/
│  ├─ configs/
│  ├─ evaluators/
│  └─ registry/
├─ serving/
│  ├─ inference/
│  ├─ onnx_runtime/
│  ├─ selectors/
│  └─ director/
├─ signals/
│  ├─ orchestrators/
│  ├─ aggregators/
│  └─ filters/
├─ portfolio/
│  ├─ allocator/
│  ├─ exposure/
│  ├─ constraints/
│  └─ analytics/
├─ execution/
│  ├─ mt5/
│  ├─ replay/
│  ├─ sltp/
│  └─ reconciliation/
├─ monitoring/
│  ├─ drift/
│  ├─ metrics/
│  ├─ alerts/
│  └─ dashboards/
├─ ui/
│  ├─ desktop/
│  ├─ views/
│  └─ presenters/
└─ ops/
   ├─ schedules/
   ├─ deployments/
   └─ maintenance/
```

## 4. Що залишаємо з поточного проєкту

Поточний код не треба викидати. Його краще використати як `execution-ready core`.

### Залишити як основу

- [main.py](/D:/MT5_robot/017_CatBoost/main.py:1)
- [mt5_connector.py](/D:/MT5_robot/017_CatBoost/mt5_connector.py:1)
- [data_manager.py](/D:/MT5_robot/017_CatBoost/data_manager.py:1)
- [signal_engine.py](/D:/MT5_robot/017_CatBoost/signal_engine.py:1)
- [risk_manager.py](/D:/MT5_robot/017_CatBoost/risk_manager.py:1)
- [trade_manager.py](/D:/MT5_robot/017_CatBoost/trade_manager.py:1)
- [backtester.py](/D:/MT5_robot/017_CatBoost/backtester.py:1)
- [mt5_tester.py](/D:/MT5_robot/017_CatBoost/mt5_tester.py:1)
- [ui.py](/D:/MT5_robot/017_CatBoost/ui.py:1)

### Поступово винести в окремі шари

- feature engineering з `ml_model.py`
- orchestration із `main.py`
- presets і model families з `signal_engine.py`
- reporting логіку з `ui.py`

## 5. Цільові сервіси платформи

### 5.1 Data Lake Service

Відповідає за:

- зберігання raw OHLCV
- зберігання normalized bars
- зберігання spreads, volumes, tick metadata
- versioned snapshots по символах і таймфреймах

Мінімальний формат:

- `Parquet` files by symbol / timeframe / partition date
- `DuckDB` як research query layer

Почати з:

- `data/lake/raw/{symbol}/{timeframe}/YYYY/MM/*.parquet`
- `data/lake/features/{feature_set}/{symbol}/{timeframe}/...`

### 5.2 Feature Store Service

Відповідає за:

- registry фіч
- версію фіч-груп
- online/offline consistency
- materialization feature snapshots

Поточні `features/builders/` вже можна еволюційно оформити в:

- `FeatureDefinition`
- `FeatureGroup`
- `FeatureSetVersion`

### 5.3 Dataset Builder Service

Відповідає за:

- збирання datasets по обраному universe
- train / validation / test splits
- purged walk-forward
- embargo
- sample weighting
- dataset manifests

Обов’язкові артефакти:

- `dataset_manifest.json`
- `feature_columns.json`
- `label_config.json`
- `split_config.json`

### 5.4 Training Service

Окремі pipelines:

- `tabular_meta_pipeline`
- `deep_sequence_pipeline`
- `deep_director_pipeline`
- `regime_pipeline`
- `portfolio_policy_pipeline`

Кожен pipeline має повертати:

- model artifact
- metrics
- calibration
- confusion matrix / class report
- train window
- validation window
- data manifest id

### 5.5 Model Registry Service

Має зберігати:

- model name
- family
- version
- stage: `candidate / shadow / paper / live / archived`
- metrics
- dataset manifest
- feature set version
- export paths

Поточний `training/registry` можна зберегти як local-first implementation, а потім замінити на MLflow-backed registry.

### 5.6 Inference Gateway

Єдина точка, яка:

- завантажує активні моделі
- перевіряє сумісність feature set
- запускає inference
- повертає standardized payload

Формат відповіді:

```json
{
  "symbol": "XAUUSD.r",
  "timestamp": "2026-05-23T12:00:00Z",
  "director_class": 2,
  "director_action": "BUY",
  "sell_probability": 0.14,
  "hold_probability": 0.21,
  "buy_probability": 0.65,
  "confidence": 0.51,
  "agreement": 0.73,
  "regime": "trend",
  "active_models": ["xlstm", "gru", "mamba", "xgboost_director"]
}
```

### 5.7 Signal Orchestrator

Це міст між inference і execution.

Його задача:

- зібрати сигнали з різних моделей
- додати hard filters
- додати session filters
- додати macro / event filters
- вирішити: торгувати чи пропустити

Саме тут мають жити:

- `hold_abstain_policy`
- `confidence thresholds`
- `side-specific thresholds`
- `session filters`
- `regime overrides`

### 5.8 Portfolio Engine

Поточний бот орієнтований на symbol-level. Наступний рівень це portfolio-level engine.

Має вміти:

- ранжувати символи
- обмежувати корельовані позиції
- ставити exposure caps
- робити dynamic capital allocation
- враховувати daily and weekly risk budgets

Ключові модулі:

- `portfolio/allocator/position_allocator.py`
- `portfolio/exposure/exposure_manager.py`
- `portfolio/constraints/correlation_guard.py`
- `portfolio/analytics/equity_monitor.py`

### 5.9 Execution Service

Має бути виділений окремо від signal logic.

Підсервіси:

- `order_router`
- `position_reconciler`
- `trade_journal`
- `sltp_manager`
- `execution_quality_monitor`

Execution payload має бути standardized:

```json
{
  "symbol": "XAUUSD.r",
  "side": "BUY",
  "volume": 0.12,
  "entry_reason": "director_buy",
  "risk_profile": "balanced_h1",
  "stop_loss": 2345.10,
  "take_profit": 2376.80,
  "director_class": 2,
  "director_confidence": 0.64
}
```

### 5.10 Monitoring Service

Має контролювати 4 речі:

1. `Data health`
- missing bars
- spread spikes
- stale quotes
- invalid OHLCV

2. `Model health`
- drift
- class distribution shift
- confidence collapse
- disagreement spike

3. `Execution health`
- fill delay
- slippage
- modify failures
- rejected orders

4. `Portfolio health`
- drawdown
- concentration
- regime clustering
- overnight exposure

## 6. Цільова модель даних

### 6.1 Bar table

```text
symbol
timeframe
timestamp
open
high
low
close
tick_volume
real_volume
spread_points
source
snapshot_id
```

### 6.2 Feature table

```text
symbol
timeframe
timestamp
feature_set_version
feature_*
```

### 6.3 Label table

```text
symbol
timeframe
timestamp
triple_barrier_label
meta_label
holding_period
pt_level
sl_level
sample_weight
```

### 6.4 Signal table

```text
symbol
timestamp
primary_signal
director_class
director_action
sell_probability
hold_probability
buy_probability
confidence
agreement
regime
active_models
```

### 6.5 Trade table

```text
symbol
entry_time
exit_time
side
entry_price
exit_price
sl
tp
volume
commission
slippage_points
entry_spread_points
exit_reason
model_snapshot
```

## 7. Модельні контури

### 7.1 Tabular contour

Призначення:

- baseline
- explainability
- quick retraining

Моделі:

- CatBoost
- XGBoost
- RandomForest

### 7.2 Sequence contour

Призначення:

- temporal dependency extraction
- multi-timeframe sequence understanding

Моделі:

- xLSTM / sLSTM
- GRU
- Mamba-style Diagonal SSM

### 7.3 Director contour

Призначення:

- фінальне рішення `SELL / HOLD / BUY`

Модель:

- `XGBoost director`

Вхід:

- probabilities з `xLSTM`
- probabilities з `GRU`
- probabilities з `Mamba`
- regime context
- confidence features
- agreement features
- timeframe context

### 7.4 Regime contour

Призначення:

- ринковий режим
- volatility state
- trend state
- chop detection

### 7.5 Portfolio contour

Призначення:

- capital allocation
- symbol prioritization
- cross-asset balancing

## 8. Рівні зрілості платформи

### Level 1. Single-symbol lab

Є:

- MT5
- one-symbol backtest
- live dry run

### Level 2. Research platform

Є:

- feature store
- dataset versioning
- experiment tracking
- reproducible backtests

### Level 3. Model platform

Є:

- registry
- multiple model families
- ONNX deployment
- shadow inference

### Level 4. Trading platform

Є:

- portfolio allocator
- execution monitoring
- production alerts
- rollback and safe mode

## 9. Що робити першим

### Sprint A. Foundation

Зробити:

- `data/lake/` структуру
- `DuckDB` research database
- `dataset manifests`
- `feature set versioning`

Результат:

- однакова база для research, backtest і retraining

### Sprint B. Research integrity

Зробити:

- unified dataset builder
- unified backtest report schema
- drift-ready trade logs
- experiment tracking

Результат:

- можна чесно порівнювати моделі між собою

### Sprint C. Model platform

Зробити:

- train pipelines for `CatBoost`, `xLSTM`, `GRU`, `Mamba`, `XGBoost director`
- common model registry interface
- promotion rules

Результат:

- моделі перестають бути ad-hoc артефактами

### Sprint D. Portfolio layer

Зробити:

- multi-symbol scoring
- exposure caps
- correlation guard
- risk budget allocator

Результат:

- заробіток іде не тільки від якості одного сигналу, а й від правильної алокації

### Sprint E. Production monitoring

Зробити:

- drift checks
- execution divergence checks
- slippage dashboard
- auto safe mode

Результат:

- система стає live-resilient

## 10. Конкретно що я б робив у вашому коді далі

1. Створити `data/lake/` і local `DuckDB` catalog.
2. Винести `feature manifests` з current feature pipeline.
3. Створити `datasets/builders/market_dataset_builder.py`.
4. Створити `training/pipelines/director_pipeline.py`.
5. Винести `director inference` в `serving/director/director_gateway.py`.
6. Створити `portfolio/allocator/`.
7. Додати `monitoring/drift/` і `monitoring/metrics/`.

## 11. Що не робити зараз

- не переписувати все в мікросервіси
- не викидати поточний GUI
- не замінювати весь stack тільки на RL
- не робити одну гігантську universal model
- не змішувати research artifacts і live artifacts в одній папці без versioning

## 12. Цільовий фінал

У фіналі ви отримаєте:

- desktop quant terminal для ручного контролю
- research platform для перевірки ідей
- model platform для керування сімействами моделей
- portfolio engine для розподілу ризику
- MT5 execution layer для реальної торгівлі
- monitoring layer для контролю реальної якості системи

Тобто не просто `бот`, а повноцінну `quant trading platform`.
