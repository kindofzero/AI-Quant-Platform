# 3-Year Deep Stack And GPU Training Plan

Цей документ описує конкретний технічний план для дослідження і впровадження стеку:

- `3 years of history`
- `M15, M30, H1, H4, D1`
- `xLSTM + GRU + Mamba`
- `XGBoost director`
- `walk-forward`
- `MT5 tester`
- `live`

Окремо тут є план, як перевести навчання deep-моделей на `GPU` (`RTX 3090 24 GB`).

## 1. Ціль

Побудувати reproducible research pipeline для одного символу, наприклад `XAUUSD.r`, який:

1. збирає multi-timeframe dataset за `3 роки`
2. будує `SELL / HOLD / BUY` labels
3. тренує:
   - `xLSTM / sLSTM`
   - `GRU`
   - `Mamba-style Diagonal SSM`
4. передає їхні outputs у `XGBoost director`
5. перевіряє все через:
   - `walk-forward`
   - `Python backtest`
   - `MT5 Strategy Tester`
6. після цього переходить у `dry-run live`

## 2. Чому саме 3 роки і ці таймфрейми

Рекомендований набір:

- `M15`
- `M30`
- `H1`
- `H4`
- `D1`

Причина:

- `M15 / M30` дають торговий setup
- `H1 / H4` дають контекст і середньостроковий напрямок
- `D1` дає regime filter

`3 роки` це хороший компроміс:

- достатньо ринкових режимів
- дані ще не надто застарілі
- обсяг навчання реалістичний навіть для локальної машини

## 3. Цільова архітектура

### Data Layer

- history source: `MT5`
- storage:
  - `data/lake/raw`
  - `data/lake/normalized`
  - `datasets/processed`
  - `datasets/manifests`

### Dataset Layer

- `research_dataset`
- `training_dataset`
- `feature_set_version`
- `split_manifest`

### Model Layer

- `CatBoost meta-model`
- `Tree Ensemble`
- `xLSTM`
- `GRU`
- `Mamba`
- `XGBoost director`

### Validation Layer

- `purged walk-forward`
- `Python backtest`
- `MT5 tester`

### Live Layer

- `dry-run`
- `small-size live`
- `full live`

## 4. Що вже є в коді

У поточному проєкті вже є:

- `data_lake.py`
- `datasets/builders/dataset_manifest.py`
- `datasets/builders/market_dataset_builder.py`
- `datasets/builders/training_dataset_builder.py`
- `datasets/splits/purged_walk_forward.py`
- `training/pipelines/manifest_training_pipeline.py`
- `training/pipelines/multi_model_orchestrator.py`
- `models/sequence/multi_arch_stack.py`

Тобто база вже побудована. Основний next step — не створювати все з нуля, а розширити існуючий pipeline.

## 5. План впровадження по етапах

### Phase A. 3-Year Dataset Pipeline

Ціль:
- навчитися стабільно збирати `3-year multi-timeframe dataset`

Що додати:

1. `datasets/builders/multi_timeframe_training_dataset_builder.py`
   - builder, який збирає один training manifest одразу для:
   - `M15, M30, H1, H4, D1`

2. У manifest додати:
   - `primary_timeframe`
   - `context_timeframes`
   - `history_years`
   - `sequence_lengths_by_timeframe`
   - `label_horizon_by_timeframe`

3. Додати CLI/GUI режим:
   - `build-mtf-training-dataset`

Очікуваний результат:
- один training dataset manifest для 3 років і 5 таймфреймів

### Phase B. 3-Class Labeling

Ціль:
- стандартизувати target як `SELL / HOLD / BUY`

Що зробити:

1. окремий модуль:
   - `labeling/director_labels.py`

2. Логіка:
   - future return over horizon
   - ATR-based neutral band
   - optional triple barrier overlay

3. Output:
   - `0 = SELL`
   - `1 = HOLD`
   - `2 = BUY`

4. Додати:
   - class balance report
   - hold ratio report

Очікуваний результат:
- прозорий labeling-pipeline для `XGBoost director`

### Phase C. Deep Director Research Pipeline

Ціль:
- навчати весь deep stack не всередині лише runtime, а як окремий research pipeline

Що додати:

1. `training/pipelines/deep_director_pipeline.py`
   - train xLSTM
   - train GRU
   - train Mamba
   - build director features
   - train XGBoost director

2. `training/pipelines/director_reports.py`
   - walk-forward metrics
   - class distribution
   - agreement metrics
   - confidence metrics

3. `training/artifacts/`
   - зберігати окремі артефакти по компонентах:
   - `xlstm.pt`
   - `gru.pt`
   - `mamba.pt`
   - `director_xgb.json|pkl`
   - `director_bundle.pkl`

Очікуваний результат:
- reproducible full deep-stack training

### Phase D. Backtest And MT5 Validation

Ціль:
- перевіряти deep director не лише offline metrics, а й на execution path

Що зробити:

1. Додати режим:
   - `backtest-director`

2. У payload зберігати:
   - `director_class`
   - `sell_probability`
   - `hold_probability`
   - `buy_probability`

3. Додати comparison report:
   - `Python backtest vs MT5 tester`

Очікуваний результат:
- зрозуміло, чи переноситься edge з research у MT5 tester

## 6. План переходу на GPU

Зараз deep stack у проєкті тренується переважно на `CPU`, хоча PyTorch уже використовується.

Проблема:

- моделі не переносяться на `cuda`
- тензори не переносяться на `cuda`
- немає `autocast`
- немає `GradScaler`
- `DataLoader` не налаштований під GPU

### 6.1. Що треба додати в конфіг

У `config.py` додати:

- `training_device: str = "auto"`
- `sequence_device: str = "auto"`
- `sequence_use_amp: bool = True`
- `sequence_pin_memory: bool = True`
- `sequence_num_workers: int = 4`
- `sequence_prefetch_factor: int = 2`
- `sequence_persistent_workers: bool = True`
- `sequence_use_torch_compile: bool = False`
- `sequence_gpu_batch_size: int = 256`
- `sequence_cpu_batch_size: int = 64`

Логіка:

- `auto`:
  - якщо є `cuda` -> використовувати GPU
  - інакше CPU

### 6.2. Новий runtime module

Додати:

- `training/runtime/device.py`

Функції:

- `resolve_torch_device(config) -> torch.device`
- `supports_amp(device) -> bool`
- `recommended_batch_size(device, vram_gb) -> int`
- `gpu_summary() -> dict`

### 6.3. Що змінити в `multi_arch_stack.py`

У [multi_arch_stack.py](/D:/MT5_robot/017_CatBoost/models/sequence/multi_arch_stack.py:1) потрібно:

1. визначити `self.device`
2. переносити model на device:
   - `model.to(self.device)`
3. переносити batch tensors:
   - `batch_x = batch_x.to(self.device, non_blocking=True)`
   - `batch_y = batch_y.to(self.device, non_blocking=True)`
4. використовувати:
   - `torch.cuda.amp.autocast`
   - `torch.cuda.amp.GradScaler`
5. для inference:
   - `with torch.no_grad():`
   - тензори теж на `device`
6. `DataLoader`:
   - `pin_memory=True`
   - `num_workers > 0`
   - `persistent_workers=True`

### 6.4. Що змінити в `lstm_model.py`

У [lstm_model.py](/D:/MT5_robot/017_CatBoost/models/sequence/lstm_model.py:1) зробити те саме для PyTorch backend:

- `torch_lstm`
- потенційний `torch_gru` якщо буде окремо винесений

### 6.5. Що не чіпати першим

Не рекомендую зараз тягнути на GPU:

- `TensorFlow/Keras` path  
  У вас already видно DLL issue, тому перший GPU-прохід краще робити через `PyTorch`

- `CatBoost / XGBoost` GPU path  
  Це можна додати пізніше, але найбільший профіт зараз дасть саме deep sequence training

## 7. Практичний порядок GPU-міграції

### Step 1

Додати device abstraction:

- `training/runtime/device.py`
- config toggles

### Step 2

Перевести `MultiArchitectureSequenceStack` на:

- `cuda`
- `amp`
- GPU-aware DataLoader

### Step 3

Зробити benchmark:

- `training/benchmarks/gpu_benchmark.py`

Він має міряти:

- CPU time
- GPU time
- memory usage
- samples/sec

### Step 4

Прогнати benchmark на:

- `1 month`
- `1 year`
- `3 years`

### Step 5

Після цього зафіксувати production defaults:

- batch size
- sequence lengths
- number of workers
- amp on/off

## 8. Очікуваний ефект від RTX 3090

Залізо:

- `RTX 3090 24 GB`
- `64 GB RAM`
- `Ryzen 9 5950X`

Очікування:

- `1 month` deep training: секунди / хвилини
- `1 year` deep training: десятки хвилин
- `3 years` deep training:
  - на CPU: може бути години
  - на GPU: реально опустити до десятків хвилин або близько години, залежно від batch size і числа таймфреймів

## 9. Рекомендований research protocol

Для першого серйозного прогону:

- symbol:
  - `XAUUSD.r`
- history:
  - `2023-05-01 -> 2026-05-01`
- timeframes:
  - `M15, M30, H1, H4, D1`
- models:
  - `xLSTM`
  - `GRU`
  - `Mamba`
  - `XGBoost director`
- risk:
  - `1%`
- validation:
  - `purged walk-forward`
- deployment checks:
  - Python backtest
  - MT5 tester
  - dry-run live

## 10. Що буде критерієм успіху

Стек вважається перспективним, якщо:

1. у більшості walk-forward windows:
   - `PnL > 0`
   - `Profit Factor > 1.2`
2. немає катастрофічного drawdown
3. Python backtest і MT5 tester не суперечать один одному повністю
4. deep director кращий за baseline:
   - `mean_reversion_session`
   - `gold_trend_balanced`

## 11. Найближчий практичний план робіт

### Sprint 1

- додати `training/runtime/device.py`
- додати config-параметри під GPU
- перевести `multi_arch_stack.py` на `cuda + amp`

### Sprint 2

- додати `multi_timeframe_training_dataset_builder.py`
- додати `director_labels.py`
- зібрати `3-year XAUUSD.r` dataset

### Sprint 3

- додати `deep_director_pipeline.py`
- зберігати окремі `xlstm/gru/mamba/director` артефакти
- побудувати benchmark report

### Sprint 4

- прогнати:
  - walk-forward
  - Python backtest
  - MT5 tester
- порівняти з baseline presets

## 12. Головний висновок

Для вашого проєкту найрозумніший наступний крок:

- не збільшувати хаотично кількість моделей,
- а спочатку зробити `правильний 3-year multi-timeframe research pipeline`,
- і паралельно перевести deep training на `GPU`.

Саме це дасть найбільший practical приріст, а не просто “ще один новий шар”.
