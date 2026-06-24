# AI Quant Platform

Повноцінний Python-застосунок для MetaTrader 5 з:

- live-підключенням до MT5
- завантаженням та кешуванням OHLCV
- стратегіями `Momentum` і `Mean Reversion`
- `Regime Detection`
- CatBoost `meta-labeling`
- modular feature pipeline з 50+ і тепер 90+ ознак
- optional `Tree Ensemble`
- optional deep sequence stack
- `Triple Barrier Method`
- `Fractional Differentiation`
- `Purged Walk-Forward`
- multi-timeframe deep inference від `M1` до `MN1`
- `sLSTM` / `GRU` / `Mamba`-style sequence models
- `XGBoost` stacker поверх deep sequence outputs
- `HUD` і `Model Health` для візуального контролю моделей
- backtest і walk-forward evaluation
- більш реалістичний Python backtest: historical spread, slippage, bid/ask, intrabar SL/TP
- більш реалістичний MT5 tester: `Model=4` real ticks + execution delay
- live execution, trailing stop і dynamic take profit

## Структура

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
- `ui.py`
- `config.py`
- `config.json`
- `data_lake.py`
- `datasets/builders/dataset_manifest.py`

## GUI launch

Double-click:

```text
D:\MT5_robot\017_CatBoost\run_app.bat
```

або:

```powershell
python main.py --mode ui
```

У GUI є:

- visual symbol selector
- MT5-style market watch by categories
- timeframe / bars / date range / deposit / lot controls
- risk control поруч із депозитом
- `Run backtest`, `Run MT5 Tester`, `Start live`, `Stop live`
- `Info` button with user guide
- live signals table
- open positions table
- backtest results tab
- `Layers` tab
- `Calculation selector`
- `HUD` tab
- `Model Health` tab
- `Training` tab
- log tab

## Training Workspace

У GUI тепер є окрема вкладка `Training`, де можна:

- тренувати dedicated stack для конкретного символу
- задавати:
  - `epochs`
  - `batch`
  - `GPU batch`
  - `CPU batch`
  - `sequence length`
  - `min samples`
  - `hidden size`
  - `device`
  - `AMP`
  - multi-timeframe deep set
- бачити:
  - progress bar
  - training status
  - training log
  - history of train runs
  - last report path
  - status file path

Інструкція збережена у файлі:

- `D:\MT5_robot\017_CatBoost\BOT_GUIDE.md`

## Швидкий старт

Для основного MT5/GUI середовища став `requirements.txt`. Не став `requirements-lock.txt`
як production target: це широкий знімок workstation environment з optional research-пакетами,
які мають взаємні dependency conflicts. Деталі: `docs/DEPENDENCY_ENVIRONMENTS.md`.

```powershell
cd D:\MT5_robot\017_CatBoost
python -m pip install -r requirements.txt
python main.py --mode symbols --search EURUSD
python main.py --mode backtest --symbols EURUSD.r,XAUUSD.r --timeframe M15 --bars 4000
python main.py --mode research-dataset --symbols XAUUSD.r --timeframe M15 --source python_backtest --role primary --zone raw --limit-snapshots 1
python main.py --mode build-training-dataset --symbols XAUUSD.r --timeframe M15 --manifest-path D:\MT5_robot\017_CatBoost\datasets\manifests\research_dataset\your_manifest.json
python main.py --mode train-manifest --symbols XAUUSD.r --timeframe M15 --manifest-path D:\MT5_robot\017_CatBoost\datasets\manifests\training_dataset\your_training_manifest.json
python main.py --mode train-stack --symbols XAUUSD.r --timeframe M15 --manifest-path D:\MT5_robot\017_CatBoost\datasets\manifests\research_dataset\your_manifest.json
python main.py --mode live --symbols EURUSD.r --timeframe M15 --dry-run
```

## Manifest-Based Training

Тепер платформа вміє тренувати не тільки один CatBoost, а цілий стек моделей з одного manifest.

`train-stack` робить:

1. будує `training_dataset`, якщо на вході ще research/source manifest
2. тренує `CatBoost meta-model`
3. тренує `Tree Ensemble` (`RandomForest + XGBoost`)
4. тренує `deep director stack`:
   - `xLSTM / sLSTM`
   - `GRU`
   - `Mamba`
   - фінальний `XGBoost director`
5. зберігає зведений JSON-report у `research/reports`

## GPU-Ready Deep Training

Deep training pipeline тепер уже підготовлений під `CUDA`:

- `xLSTM / GRU / Mamba` використовують unified runtime layer
- підтримуються:
  - `device = auto / cpu / cuda`
  - `AMP`
  - `GradScaler`
  - `pin_memory`
  - `DataLoader workers`
  - optional `torch.compile`
- якщо `CUDA` недоступна або стоїть CPU-only build `torch`, програма автоматично переходить у `CPU fallback` і явно фіксує причину в runtime metrics

Важливо:

- код уже `GPU-ready`
- але для реального навчання на `RTX 3090` потрібен `CUDA-enabled PyTorch`

Приклад:

```powershell
python main.py --mode train-stack --symbols XAUUSD.r --timeframe M15 --manifest-path D:\MT5_robot\017_CatBoost\datasets\manifests\research_dataset_large\your_manifest.json
```

Артефакти після `train-stack`:

- `models/XAUUSD.r_M15.cbm`
- `models/tabular/XAUUSD.r_M15_trees.pkl`
- `models/sequence/XAUUSD.r_M15_multi_arch_stack.pkl`
- `models/catalog/XAUUSD.r_M15_stack_status.json`
- `research/reports/multi_model_train_report_*.json`

Важливий нюанс:

- якщо source manifest містить тільки primary timeframe, deep director тренується на доступних таймфреймах
- якщо source manifest містить context snapshots, deep director використовує і їх теж
- кожен символ і таймфрейм тепер мають власний dedicated model stack та окремий status-file

## Реальний MT5 Strategy Tester

- Кнопка `Run MT5 Tester` запускає справжній тест у MetaTrader 5, а не тільки Python-симуляцію.
- Для тестера використовується окремий portable terminal:
  - `D:\MT5_robot\FPMarketsPortable_Tester\terminal64.exe`
- Це потрібно, щоб тестер не конфліктував з основним MT5 instance, який програма використовує через Python API.
- Після запуску створюються:
  - signal CSV у `D:\MetaQuotes\Terminal\Common\Files\CatBoostSignals`
  - tester ini у `D:\MT5_robot\FPMarketsPortable_Tester\MQL5\Profiles\Tester`
  - HTML report у `D:\MT5_robot\FPMarketsPortable_Tester\reports`

## Як це працює

1. Програма читає `login / password / server` з `password.txt`.
2. Підключається до `terminal64.exe` через Python `MetaTrader5`.
3. Качає історичні OHLCV у `cache/`.
4. Рахує індикатори та режими ринку.
5. Генерує primary signal:
   - trend regime -> momentum
   - mean reversion regime -> mean reversion
   - high volatility -> risk-off
6. CatBoost виконує `meta-labeling` і вирішує, чи пропускати primary signal далі.
7. Якщо активні додаткові шари, бот може:
   - додати `Tree Ensemble`
   - додати `Sequence Models`
   - додати multi-timeframe `deep_hud_stack`
8. У `deep_hud_stack` бот:
   - збирає дані по всіх `21` таймфреймах MT5:
     `M1, M2, M3, M4, M5, M6, M10, M12, M15, M20, M30, H1, H2, H3, H4, H6, H8, H12, D1, W1, MN1`
   - навчає `sLSTM`, `GRU`, `Mamba`-style models
   - передає їхні probabilities в `XGBoost` stacker
   - `XGBoost` працює як director і видає `SELL / HOLD / BUY`
   - execution layer напряму використовує цей `SELL / HOLD / BUY` director decision
9. Trade manager:
   - відкриває позицію
   - ставить `SL/TP`
   - оновлює `SL/TP` через `order_modify` wrapper (`TRADE_ACTION_SLTP`)
   - закриває позицію при зміні сигналу

## Deep Stack Mode

У вкладці `Layers` є preset:

- `deep_hud_stack`

Він вмикає:

- modular feature pipeline
- CatBoost meta-labeling
- sequence models
- `multi_arch_stack` backend

`multi_arch_stack` це двоетапний pipeline:

1. На кожному таймфреймі навчаються:
   - `sLSTM`-style block
   - `GRU`
   - `Diagonal SSM / Mamba`-style block
2. Кожна архітектура видає 3-класову оцінку:
   - `0 SELL`
   - `1 HOLD`
   - `2 BUY`
3. Їхні outputs збираються в `XGBoost`
4. `XGBoost` формує фінальний 3-класовий director decision

У цьому режимі GUI показує:

- `HUD`:
  - timeframe
  - action
  - confidence
  - agreement
  - probabilities окремих архітектур
- `Model Health`:
  - стан моделей
  - accuracy
  - samples
  - backend
  - службові notes

## Adaptive Risk And Protection

У звичайному режимі `SL`, `TP`, trailing і dynamic TP рахуються через `ATR` та market regime.

У `deep_hud_stack` додатково використовуються:

- `model_confidence`
- `model_agreement`
- `model_profile`

Це впливає на:

- risk multiplier
- розмір позиції
- агресивність trailing stop
- distance до take profit
- пропуск слабких угод

## Важливо перед live trading

- За замовчуванням у `config.json` увімкнено `"dry_run": true`.
- Для реальної відправки ордерів змініть `"dry_run": false` або запустіть live без dry-run у конфігу.
- У live-циклі програма кожні `refresh_seconds`:
  - оновлює дані
  - перевіряє сигнал
  - керує відкритими позиціями
  - підтягуює trailing stop і dynamic TP

## Приклад запуску live

```powershell
python main.py --mode live --symbols EURUSD.r --timeframe M15
```

## Артефакти

- `cache/` -> історичні дані
- `models/` -> CatBoost models
- `logs/app.log` -> логи застосунку
- `outputs/` -> результати бектесту

## Next-Gen Foundation Stack

У програмі тепер є окрема сім'я стеків:

- `current`
- `next_gen`

`current` лишається старим стабільним шляхом.

`next_gen` працює паралельно і використовує:

- `xLSTM`
- `GRU`
- `NGSE` / `Next-Gen Sequence Ensemble` director
- `TimesFM` features
- `Chronos` features
- `Moirai` features
- `regime router`
- `strict risk gate`

Локальні foundation-моделі збережені тут:

- [timesfm-2.0-500m-pytorch](/D:/MT5_robot/017_CatBoost/external_models/timesfm-2.0-500m-pytorch)
- [chronos-bolt-tiny](/D:/MT5_robot/017_CatBoost/external_models/chronos-bolt-tiny)
- [moirai-1.0-R-small](/D:/MT5_robot/017_CatBoost/external_models/moirai-1.0-R-small)

Щоб увімкнути `next_gen`:

1. У `Layers` або `Training` виберіть `Stack family = next_gen`
2. У `Layers` або `Training` виберіть `Foundation mode`
   - `all`
   - `timesfm_only`
   - `chronos_only`
   - `moirai_only`
   - комбіновані режими
   - `disabled`
3. Увімкніть `Sequence Models`
4. Поставте `Sequence backend = multi_arch_stack`
5. Увімкніть:
   - `xLSTM Layer`
   - `GRU Layer`
   - `Mamba Layer`
   - `XGBoost Stacker`
6. За потреби виберіть `Advanced router`
7. За потреби увімкніть `Strict risk gate`

Останній smoke-test `next_gen foundation stack` збережений тут:

- [next_gen_foundation_smoke_20260524.json](/D:/MT5_robot/017_CatBoost/outputs/next_gen_foundation_smoke_20260524.json)

У цьому smoke-test:

- `TimesFM` завантажився на `cuda`
- `Chronos` завантажився на `cuda`
- `Moirai` завантажився на `cpu`
- director відпрацював `non-neutral`
