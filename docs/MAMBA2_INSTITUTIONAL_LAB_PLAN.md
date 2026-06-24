# Institutional Mamba-2 Lab Plan

Цей документ описує цільовий технічний план, як перетворити поточний `next_gen` стек у повноцінний `institutional Mamba-2 lab` без зламу `current`.

Мета не в тому, щоб просто замінити `Mamba-1` на `Mamba-2`, а в тому, щоб побудувати окрему дослідницько-продакшн систему:

- `true Mamba-2 sequence core`
- `xLSTM / GRU specialists`
- `TimesFM / Chronos / Moirai` як foundation features
- `XGBoost director`
- `regime router`
- `strict risk layer`
- `forward-only validation`
- `MT5 parity verification`
- `portfolio-ready execution controls`

---

## 1. Ціль

Побудувати другу сім'ю стеку:

- `current = stable live stack`
- `next_gen = institutional Mamba-2 lab`

де `next_gen`:

1. тренується окремо по символу, таймфрейму і family
2. має окремі моделі `mamba2`
3. використовує тільки чесний `forward workflow`
4. проходить:
   - `Python backtest`
   - `MT5 backtest`
   - `dry-run live`
5. може бути піднятий до multi-symbol / portfolio режиму

---

## 2. Поточний стан

У проєкті вже є:

- `current` і `next_gen` як окремі family
- `Training Workspace`
- `Scanner`
- `Strict Forward Mode`
- `per-symbol models`
- `foundation feature scaffold`
- `next_gen router`
- `strict risk gate`
- `GPU-ready deep runtime`

Це сильна база. Але зараз `next_gen` ще не є фінальним institutional lab, тому що:

- `Mamba-2` ще не виділений як окремий справжній core
- specialists ще не розділені як production-grade stack
- foundation outputs ще не зведені до стандартизованого feature contract
- немає portfolio-level risk kernel
- немає leaderboard / experiment registry саме під `current vs next_gen`

---

## 3. Цільова архітектура

### 3.1 Stack Families

- `current`
  - live-safe baseline
  - `CatBoost + Tree + xLSTM/GRU/Mamba1 + director`

- `next_gen`
  - research / promotion candidate
  - `Mamba-2 + specialists + foundation features + router + risk gate + director`

### 3.2 Main Layers In next_gen

1. `Market + feature layer`
2. `Foundation feature layer`
3. `Sequence specialists`
4. `Regime router`
5. `Strict risk gate`
6. `Director`
7. `Execution adapter`
8. `Forward validation and MT5 verification`

---

## 4. Що має бути в фінальній версії

### 4.1 True Mamba-2 Core

Потрібен окремий модуль, який не змішується з legacy `multi_arch_stack`.

Цільові файли:

- `models/sequence/mamba2_core.py`
- `models/sequence/mamba2_head.py`
- `training/pipelines/mamba2_trainer.py`

Що має бути всередині:

- configurable `d_model`
- configurable `d_state`
- configurable `expand`
- configurable `d_conv`
- configurable `head_dim`
- configurable `chunk_len`
- support for:
  - `cuda`
  - `amp`
  - `checkpointing`
  - `cpu fallback`

Що зберігати:

- `models/families/next_gen/sequence/<SYMBOL>_<TF>_mamba2.pkl`
- окремий status metadata:
  - `stack_variant = mamba2`
  - `mamba_core_version`
  - `runtime_info`

### 4.2 Specialists Layer

Потрібно чітко розділити ролі:

- `xLSTM`
  - long-pattern specialist
- `GRU`
  - short-reaction specialist
- `Mamba-2`
  - efficient long-context specialist

Цільові файли:

- `models/sequence/specialists/xlstm_specialist.py`
- `models/sequence/specialists/gru_specialist.py`
- `models/sequence/specialists/mamba2_specialist.py`

Кожен specialist повинен видавати:

- `sell_prob`
- `hold_prob`
- `buy_prob`
- `confidence`
- `uncertainty`
- `specialist_state`

### 4.3 Foundation Feature Contract

Foundation models не повинні напряму відкривати ордер. Вони мають давати стандартизований контекст.

Цільові файли:

- `models/foundation/foundation_contract.py`
- `models/foundation/timesfm_adapter.py`
- `models/foundation/chronos_adapter.py`
- `models/foundation/moirai_adapter.py`

Стандартизовані outputs:

- `direction_sign`
- `spread_width`
- `forecast_dispersion`
- `horizon_consistency`
- `forecast_strength`

Після цього:

- `TimesFM`
- `Chronos`
- `Moirai`

стають нормальними tabular features для `director`, а не окремими напівсирими сигналами.

### 4.4 Regime Router

Router повинен бути окремим шаром, а не просто helper.

Цільові файли:

- `models/regime/router_contract.py`
- `models/regime/heuristic_router.py`
- `models/regime/trend_strength_router.py`
- `models/regime/volatility_balance_router.py`
- `models/regime/router_meta.py`

Що має вирішувати router:

- `trend`
- `range`
- `high_volatility`
- `low_quality`
- `blocked`

Що має віддавати:

- `route_name`
- `route_confidence`
- `allow_trade`
- `risk_profile`
- `notes`

### 4.5 Strict Risk Layer

Це не просто `risk_per_trade`.

Цільові файли:

- `risk/risk_gate.py`
- `risk/risk_profiles.py`
- `risk/portfolio_limits.py`

Що має перевіряти:

- model confidence
- disagreement penalty
- spread penalty
- volatility penalty
- session quality
- correlation cap
- max symbol heat
- daily kill-switch

Outputs:

- `risk_gate_score`
- `allow_entry`
- `size_multiplier`
- `kill_reason`

### 4.6 Director

Director має працювати як meta-decision layer.

Цільовий файл:

- `models/director/next_gen_director_v2.py`

Inputs:

- specialist probabilities
- specialist confidence
- foundation contract features
- router output
- risk gate output
- base tabular features

Outputs:

- `SELL`
- `HOLD`
- `BUY`
- `director_confidence`
- `director_reason`

Director краще лишити tree-based (`XGBoost`), бо він дуже практичний як meta-layer.

---

## 5. Forward-Only Validation Engine

Оце критично.

Institutional lab не може користуватись train/test overlap.

Потрібно посилити:

- `datasets/splits/purged_walk_forward.py`
- `training/pipelines/manifest_training_pipeline.py`
- `training/pipelines/multi_model_orchestrator.py`

Що треба додати:

1. `promotion_candidate` tag
2. `forward_validation_manifest`
3. `oos leaderboard`
4. `strict rejection if overlap`

Має бути окремий результат:

- `train metrics`
- `validation metrics`
- `forward metrics`
- `mt5 verification metrics`

---

## 6. MT5 Parity Layer

Потрібно зробити, щоб `next_gen` можна було чесно звіряти:

- `Python backtest`
- `MT5 backtest`

Цільові файли:

- `backtester.py`
- `mt5_tester.py`
- `mql5/CatBoostSignalReplayEA.mq5`

Що треба доробити:

1. окремий `strict parity replay mode`
2. один і той самий signal export path
3. однаковий lot sizing contract
4. окремий compare report:
   - trades count
   - signal count
   - pnl diff
   - drawdown diff

Outputs:

- `outputs/mt5_python_compare_<SYMBOL>_<TF>.json`

---

## 7. Portfolio Layer

Для 2-5 символів це обов'язково.

Цільові файли:

- `portfolio/allocator.py`
- `portfolio/correlation_guard.py`
- `portfolio/exposure_manager.py`

Що треба вміти:

- max simultaneous positions
- max same-side exposure
- correlation block
- symbol cooldown
- heat limit by asset class

---

## 8. Experiment Registry And Leaderboard

Потрібен окремий облік досліджень.

Цільові файли:

- `research/leaderboards/mamba_style_leaderboard.py`
- `research/reports/next_gen_promotion_report.py`
- `models/catalog/family_registry.json`

Що треба зберігати:

- symbol
- timeframe
- stack family
- stack variant
- router mode
- foundation mode
- training period
- forward period
- backtest result
- mt5 result
- promotion decision

Це дозволить чесно порівнювати:

- `current`
- `next_gen`
- `foundation modes`
- `router modes`

---

## 9. GUI Roadmap

Потрібно додати окремі GUI-блоки без руйнування поточної логіки.

### 9.1 Training Workspace

Додати:

- `Model variant`
  - `mamba1`
  - `mamba2`
- `Promotion status`
- `Forward score`
- `MT5 parity score`

### 9.2 Scanner

Додати:

- `ready_for_live`
- `model_family`
- `promotion_candidate`
- `correlation_warning`

### 9.3 New Tab

Окрема вкладка:

- `Lab`

Що там показувати:

- leaderboard
- best current
- best next_gen
- promotion candidates
- rejected candidates

---

## 10. Поетапний план впровадження

### Sprint 1. Mamba-2 Separation

Ціль:
- відокремити `Mamba-2` як окремий модуль

Роботи:

- додати `mamba2_core.py`
- додати `mamba2_trainer.py`
- додати `stack_variant = mamba2`
- зберігати окремий artifact

Done when:

- `next_gen` більше не залежить від old `mamba1` artifact path

### Sprint 2. Specialist Contract

Ціль:
- стандартизувати outputs усіх specialists

Роботи:

- common output schema
- confidence / uncertainty
- disagreement scoring

Done when:

- director отримує єдиний вхідний контракт

### Sprint 3. Foundation Contract

Ціль:
- прибрати ad-hoc foundation features

Роботи:

- adapters
- normalized features
- versioned contract

Done when:

- `all / timesfm_only / chronos_only / moirai_only` порівнюються чесно

### Sprint 4. Router + Risk Gate V2

Ціль:
- зробити реальний gating layer

Роботи:

- router output contract
- risk gate contract
- block / allow logic

Done when:

- `HOLD` стає осмисленим рішенням, а не просто fallback

### Sprint 5. Forward + MT5 Parity

Ціль:
- чесна валідація

Роботи:

- strict compare mode
- compare report
- no-overlap enforcement

Done when:

- `Python vs MT5` різниця пояснювана і контрольована

### Sprint 6. Portfolio Layer

Ціль:
- multi-symbol live readiness

Роботи:

- allocator
- correlation guard
- exposure caps

Done when:

- можна безпечніше запускати 2-5 символів

### Sprint 7. Promotion Lab

Ціль:
- зробити `next_gen` research lab керованим

Роботи:

- leaderboard
- promotion candidate report
- GUI lab tab

Done when:

- видно, що саме готово до live, а що ще ні

---

## 11. Що робити першим прямо зараз

Найправильніший порядок:

1. `Sprint 1`
   - відділити справжній `Mamba-2` artifact path і trainer
2. `Sprint 2`
   - стандартизувати specialists outputs
3. `Sprint 5`
   - дотиснути strict forward + MT5 parity

Чому саме так:

- без цього `next_gen` ще не можна вважати чистим lab
- foundation / router / risk уже є базово
- але core і validation треба добити першими

---

## 12. Practical Rule

Поки цей план не доведений до `Sprint 5+`, `next_gen` треба сприймати як:

- `research candidate`

а не як:

- `default live stack`

Поки що:

- `current` = safe operational stack
- `next_gen` = controlled promotion pipeline

Саме так працює здоровий institutional workflow.
