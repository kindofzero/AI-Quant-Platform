# Codex Self-Guide: Як Вдосконалювати І Виправляти Нашу Quant AI Платформу

Цей документ є моєю робочою інструкцією для подальших змін у проєкті. Його мета: не додавати модні шари хаотично, а переводити Mamba-2 SSD, deep learning, quant research і hedge-fund discipline у перевірювані покращення програми.

## 0. Головний Принцип

Не вірити красивому backtest. Вірити тільки системі доказів:

```text
feature contract -> score distribution -> clean OOS -> Python/MT5 parity -> regime attribution -> risk gate
```

Якщо будь-який з цих кроків не пройдено, результат лишається `research`, навіть якщо PnL високий.

## 1. Що Я Взяв З Mamba-2 SSD

### Проблема

Фінансові дані мають довгу пам'ять, але ця пам'ять нестаціонарна. Transformer може бути дорогим і крихким, RNN може бути занадто слабким, TCN може втратити адаптивний long-context стан.

### Що дає Mamba-2 / SSD

Mamba-2 через Structured State Space Duality поєднує SSM-рекурентність із attention-подібною структурою обчислення. Для нас це не "кращий BUY/SELL predictor", а encoder latent market state.

### Як застосовувати

Правильно:

- `Mamba-2 -> latent state -> CatBoost/meta-label/EV`
- `Mamba-2 -> regime memory`
- `Mamba-2 -> volatility expansion / trend-chop context`

Неправильно:

- замінити всю систему одним Mamba predictor
- навчати на одному OOS і вірити equity curve
- дозволити Mamba sidecar silently zero-fill missing training features без gate

## 2. Що Я Взяв З Deep Learning For Trading

Deep learning у трейдингу має бути не forecasting-first, а EV-first.

Кандидати:

- Mamba-2: long-context state.
- PatchTST: patch-based forecasting baseline.
- iTransformer: multivariate factor interaction baseline.
- TFT: interpretable multi-horizon diagnostics.
- Chronos/MOMENT/TimesFM: frozen/pretrained feature extractors, не live alpha без перевірки.
- RL/FinRL: sizing, execution, risk throttling; не основний alpha engine.

Висновок для коду:

```text
sequence models learn context
tree models decide tabular edge
meta-label models decide tradability
EV models decide expected value
risk layer decides size
execution layer verifies reality
```

## 3. Що Я Взяв З Quant/Hedge-Fund Methods

Потрібно копіювати не секретні формули, а discipline:

- багато слабких сигналів
- costs-aware modeling
- purged/embargoed validation
- місячний clean OOS
- feature lineage
- strict promotion gates
- execution parity
- kill-switch для decay

Будь-яка школа, включно з Gann/Cowan, має бути перетворена у фактор:

```text
idea -> feature -> bucket attribution -> regime attribution -> OOS effect -> decay audit
```

## 4. Поточний Діагноз Програми

### Сильні сторони

- Є `feature_contract.py`.
- Є `model_artifact_health.py`.
- Є `quality_gates.py`.
- Є `tools/clean_oos_validation.py`.
- Є `runtime/job_worker.py`.
- Є Mamba-2 WSL bridge.
- Є `foundation_validation.py`.
- Є Gann/Cowan factor context.
- Є clean OOS і Python/MT5 validation protocol.

### Слабкі сторони

1. Нові research-шари можуть не проходити score-distribution gate автоматично.
2. `summary_status=trained` може співіснувати з blocked artifact health.
3. Mamba-2 sidecar має ризик feature mismatch і compatibility fallback.
4. MT5 IPC може ламати OOS pipeline.
5. School Risk Multiplier v1 уже показав реальний тип дефекту: model trained on `entry_*`, runtime scored on non-entry columns.
6. Деякі historical outputs можуть бути contaminated після failed reruns.

## 5. Нещодавно Знайдений Дефект: School EV Constant Score

Проблема:

```text
calibrator trained on entry_gann_* / entry_cowan_*
backtester scored gann_* / cowan_*
missing features -> imputer medians -> constant score 0.1459 -> static multiplier 0.75
```

Виправлено у:

- `backtester.py`

Що я маю пам'ятати:

- кожен EV/risk/model output повинен мати score dispersion check;
- non-constant score є мінімальна умова, але не доказ edge;
- старий OOS з constant score не можна використовувати як EV-aware evidence.

## 6. P0 Rules Перед Будь-Яким Новим Апгрейдом

Перед тим як додавати нову модель, layer або factor pack, я маю перевірити:

1. Чи є frozen feature contract?
2. Чи збігаються training/runtime columns?
3. Чи є all-null або constant features?
4. Чи має model score dispersion?
5. Чи немає silent fallback/zero-fill?
6. Чи є clean OOS після train period?
7. Чи є Python vs MT5 parity?
8. Чи не виріс drawdown/tail loss?
9. Чи є per-regime breakdown?
10. Чи не contaminated outputs після failed rerun?

Якщо відповідь негативна, я не маю називати модель production-ready.

## 7. Як Виправляти Програму

### Step 1: Evidence First

Коли user просить "покращити", спершу шукати:

- model artifact status
- feature contract mismatch
- missing artifacts
- constant score
- Python/MT5 drift
- MT5 IPC instability
- output contamination

### Step 2: Add Guard Before Feature

Якщо знайдено дефект, спершу додати gate/report, потім змінювати trading logic.

Приклад:

```text
bad: підкрутити TP/SL
good: знайти score mismatch -> fix mapping -> rerun clean OOS
```

### Step 3: Keep Research And Deployable Separate

Research features можуть бути post-score context. Deployable model input не можна змінювати без retrain або feature contract migration.

### Step 4: Prefer Lower-Bound EV

Для risk sizing використовувати:

```text
ev_lcb = predicted_ev_atr - uncertainty_penalty
```

А не:

```text
if predicted_ev high -> blindly increase risk
```

### Step 5: Promotion Requires Multi-Gate Evidence

Promotion path:

```text
research -> candidate -> validated -> paper_live -> live_ready
```

Жоден крок не можна перескочити через один сильний backtest.

## 8. Архітектура, До Якої Треба Вести Проєкт

```text
Data Lake / MT5
  -> Data Quality Gate
  -> Feature Pipeline + School Factors
  -> Feature Contract
  -> Mamba-2 Latent State Encoder
  -> CatBoost/XGBoost Meta Model
  -> Regime-Aware EV Model
  -> Conformal EV Lower-Bound
  -> Risk Governor
  -> Execution Replay
  -> Python/MT5 Parity
  -> Foundation Passport
```

## 9. Mamba-2 Integration Rule

Mamba-2 має бути окремим artifact path і output contract:

```text
mamba2_state_0..N
mamba2_trend_prob
mamba2_chop_prob
mamba2_vol_expansion_prob
mamba2_uncertainty
mamba2_runtime_health
```

Не можна дозволяти Mamba-2 напряму відкривати угоду. Він має давати context.

## 10. Risk Layer Rule

Risk layer не має бути PnL optimizer. Він має зменшувати probability of ruin.

Risk multiplier має враховувати:

- EV lower-bound
- regime residual
- spread/liquidity
- current drawdown
- model agreement
- session quality
- portfolio heat

## 11. MT5 / Execution Rule

Якщо Python і MT5 не збігаються, Python backtest не є достатнім доказом.

Особливо перевіряти:

- signal export path
- lot sizing
- spread/slippage
- entry timestamp
- exit reason
- M1 replay alignment
- terminal IPC health

## 12. Що Вважати Справжнім Покращенням

Покращенням є не лише більше PnL.

Справжнє покращення:

- нижчий max drawdown
- кращий tail loss
- стабільніший month-to-month EV
- менший Python/MT5 drift
- менше contaminated/ambiguous runs
- більше explainable regime robustness
- менше hidden fallback

## 13. Мій Стандарт Відповіді На Нову Ідею User

Для кожної ідеї я маю відповідати так:

1. Яка проблема?
2. Які існують рішення?
3. Їх слабкі сторони.
4. Новіший/SOTA підхід.
5. Як зробити краще для нашого бота.
6. Які ризики.
7. Який validation gate.
8. Який найменший безпечний кодовий крок.

## 14. Найважливіші Файли

- `backtester.py` - school risk overlay, simulation, sizing.
- `feature_contract.py` - feature schema.
- `model_artifact_health.py` - artifact readiness.
- `quality_gates.py` - readiness/parity/drift gates.
- `tools/clean_oos_validation.py` - clean OOS plan/queue.
- `runtime/job_worker.py` - queued Python/MT5 jobs.
- `serving/mamba2_wsl/client.py` - Mamba-2 bridge lifecycle.
- `models/catalog/*_stack_status.json` - active model state.
- `research/validation/*` - evidence and reports.

## 15. Non-Negotiable

Якщо я бачу:

- constant score,
- missing runtime features,
- artifact health blocked,
- MT5 IPC failure,
- Python/MT5 mismatch,
- train/test overlap,
- no OOS,
- no cost model,

я маю зупинити promotion і спершу виправити evidence pipeline.

