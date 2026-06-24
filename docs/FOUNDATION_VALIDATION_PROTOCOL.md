# Foundation Validation Protocol

Мета: не довіряти одному красивому бектесту. Модель можна рухати до live тільки тоді,
коли є достатньо доказів з Python, MT5, parity та reproducibility.

## Статуси

- `research` - модель або прогін ще не має достатньо доказів.
- `candidate` - є позитивний бектест, але бракує повної Python/MT5 перевірки або стабільності.
- `validated` - Python і MT5 підтверджують модель на frozen конфігурації.
- `paper_live` - модель достатньо сильна для demo/paper спостереження з малим ризиком.
- `live_ready` - резервний майбутній статус після forward/paper/live observation.
- `rejected` - мінусовий PnL, критично мало угод, слабкий PF або провал quality gate.

## Що перевіряється

1. `score` бектесту: загальний бал ефективності.
2. `quality_status`: мінімальні докази, trades, PF, drawdown, expectancy.
3. `reproducibility_status`: чи є manifest/config/model id/report.
4. `parity_score`: наскільки Python і MT5 пояснювано збігаються.
5. Наявність двох двигунів: Python `custom_event/m1_replay` і MT5 Strategy Tester.
6. Чистий часовий розділ: `train_end_date` має бути раніше `test_start_date`.
7. Сила обох engines: Python і MT5 мають бути прибутковими, з достатньою кількістю угод,
   прийнятним PF і контрольованим drawdown.

## Жорсткі promotion caps

- Якщо `train_end_date >= test_start_date`, рядок не може бути вище `candidate`.
- Якщо немає same-period Python/MT5 parity, рядок не може бути вище `candidate`.
- Якщо `parity_score < 75`, рядок не може бути вище `candidate`.
- Якщо один із engines має слабкий PF, мало угод, мінусовий PnL або drawdown вище 20%,
  рядок не може бути вище `candidate`.
- `paper_live` для passport вимагає щонайменше 3 clean paired OOS periods,
  `best_parity_score >= 85`, сильні Python/MT5 результати і drawdown не вище 20%.

## Правило для Mamba-2 SSD

Для серйозної Mamba-2 SSD моделі мінімальний шлях:

1. Train.
2. Frozen Python backtest: `custom_event`, `m1_replay`, execution TF `M1`.
3. MT5 backtest на тому самому періоді.
4. Parity compare.
5. Foundation passport.
6. Тільки після цього demo/paper observation.

## Команда

```powershell
python tools\foundation_validate.py --model-id MODEL_ID --symbol BTCUSD --timeframe M15 --family mamba2_ssd_lab --rebuild-leaderboard
```

Результат пишеться в `research/validation/foundation_passport_<MODEL>_<SYMBOL>_<TF>.json`.

## Clean paired OOS queue

Планування або постановка в чергу clean OOS матриці:

```powershell
python tools\clean_oos_validation.py --models M0041:XAUUSD:M15:mamba2_ssd_lab,M0043:EURUSD:M15:mamba2_ssd_lab,M0039:EURUSD:M15:mamba2_ssd_lab --months 3 --enqueue --refresh-passports
```

Запуск конкретного job без зачіпання старіших queued задач:

```powershell
python runtime\job_worker.py --job-id JOB_ID
```

Для повної матриці запускати jobs послідовно: Python backtest і MT5 backtest для кожного
місяця, після чого перебудувати leaderboard і passport.

