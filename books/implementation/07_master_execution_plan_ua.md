# Master Execution Plan: Досконале Вдосконалення Quant AI MT5 Платформи

Цей план визначає порядок розвитку програми після аналізу Mamba-2 SSD, deep learning для трейдингу, quant/hedge-fund методів і поточного стану коду. Його ціль: перетворити платформу з набору сильних research-компонентів у контрольовану institutional-grade систему з доказовою валідацією.

## Головна Ідея

Ми не будуємо "ще одну модель". Ми будуємо систему, де кожен шар має свою роль:

```text
Data Quality
  -> Feature Contract
  -> Score Distribution Gate
  -> Clean OOS
  -> Python/MT5 Parity
  -> Regime-Aware EV
  -> Risk Governor
  -> Mamba-2 Latent State
  -> Portfolio/Execution Layer
```

Порядок саме такий, бо Mamba-2, RL, foundation models і Gann/Cowan factors мають сенс тільки тоді, коли evidence pipeline не пропускає constant scores, feature mismatch, artifact drift і MT5 execution mismatch.

## Stage 0 - Freeze The Current Truth

### Проблема

У проєкті вже є багато outputs, models і reports. Частина результатів може бути contaminated: failed MT5 rerun міг лишити старі файли, `summary_status=trained` може співіснувати з `artifact_health=blocked`, а старий School Risk OOS мав constant EV score.

### Мета

Створити базову карту поточного стану: що валідне, що research-only, що blocked.

### Кроки

1. Зібрати inventory:
   - active model catalog files;
   - model artifact health;
   - latest backtest outputs;
   - clean OOS plans;
   - MT5/Python parity reports;
   - Mamba-2 bridge health.

2. Позначити кожен результат:
   - `valid_evidence`;
   - `research_only`;
   - `contaminated_or_failed`;
   - `blocked_by_artifact_health`;
   - `needs_mt5_parity`;
   - `needs_score_distribution_check`.

3. Створити один зведений report:
   - `research/validation/platform_truth_snapshot_<timestamp>/REPORT.md`

### Done When

- Є один truth snapshot.
- Жоден старий output не використовується без status/confidence label.
- School Risk pre-fix OOS позначено як static haircut baseline, не EV-aware evidence.

### Ризики

- Можна втратити час на аудит замість "покращення".
- Але без цього ми будемо оптимізувати шум.

## Stage 1 - Evidence Gates First

### Проблема

Найнебезпечніша помилка для quant-проєкту: система дає красивий backtest, але модель фактично бачить неправильні фічі або constant score.

### Мета

Зробити так, щоб дефекти типу School EV constant score не могли пройти непомічено.

### Кроки

1. Додати `tools/validate_score_distribution.py`.

   Перевіряти:

   - `*_score*` columns;
   - `*_probability*` columns;
   - `*_risk_multiplier*` columns;
   - std, min/max, quantiles;
   - per-month dispersion;
   - per-regime dispersion, якщо режим є.

2. Додати gate у backtest report:

   - якщо score std близький до 0 -> `review`;
   - якщо expected dynamic multiplier має одну константу -> `review`;
   - якщо all-null feature columns -> `blocked`.

3. Додати output contamination guard:

   - не копіювати output після failed subprocess;
   - записувати `source_returncode`;
   - записувати `source_file_mtime`;
   - записувати `source_run_status`.

4. Додати artifact readiness gate у clean OOS selection:

   - `model_artifact_health.status != passed` -> не вище `candidate`;
   - `summary_status=trained` не достатній.

### Done When

- Будь-який OOS report містить score distribution section.
- Failed rerun не може створити fake-valid pair.
- Blocked artifact health не потрапляє у promotion як deployable.

### Чому Це Перед Mamba-2

Mamba-2 зробить систему складнішою. Якщо gates слабкі, складніша модель лише збільшить кількість прихованих помилок.

## Stage 2 - MT5 IPC And Python/MT5 Parity Stabilization

### Проблема

Зараз MT5 IPC може падати: `Pipe server didn't answer in 60 sec`. Без MT5 parity Python backtest не є production evidence.

### Мета

Зробити MT5 validation передбачуваною, діагностованою і повторюваною.

### Кроки

1. Додати MT5 preflight health:

   - знайти active `terminal64.exe`;
   - визначити portable path;
   - перевірити duplicate/conflicting terminals;
   - перевірити IPC readiness;
   - записати preflight report.

2. Якщо MT5 IPC unhealthy:

   - fail early;
   - не запускати backtest;
   - не перезаписувати outputs;
   - показати actionable reason.

3. Уніфікувати Python/MT5 comparison:

   - trade count;
   - entry time drift;
   - side drift;
   - lot sizing drift;
   - entry/exit price drift;
   - PnL drift;
   - drawdown drift.

4. Створити paired OOS compare tool:

   - `tools/compare_clean_oos_pairs.py`

### Done When

- MT5 job або проходить, або дає чіткий health failure.
- Для кожного OOS місяця є Python/MT5 parity row.
- Leaderboard не підвищує модель без parity.

### Практичний Ризик

MT5 може бути нестабільним через одночасні portable terminals. Треба уникати примусового закриття терміналів без явної дії користувача.

## Stage 3 - Revalidate School Factors And School Risk Multiplier

### Проблема

Gann/Cowan factors уже додані, але School Risk Multiplier pre-fix OOS не є валідним EV-aware тестом.

### Мета

Перевірити, чи school factors дають реальний EV або лише випадковий bucket spread.

### Кроки

1. Перезапустити clean OOS після mapping fix:

   - EURUSD M0043;
   - XAUUSD M0041;
   - March/April/May 2026;
   - OFF vs ON;
   - Python then MT5.

2. Перевірити:

   - `entry_gann_*` count;
   - `entry_cowan_*` count;
   - `entry_school_ev_score_atr` dispersion;
   - `entry_school_risk_multiplier` distribution;
   - monthly PnL/DD/PF;
   - tail loss;
   - per-regime effect.

3. Перекалібрувати EV:

   - leave-month-out;
   - residual by regime;
   - no direct promotion if Spearman weak;
   - compare `school_only`, `school_regime`, `school_model_context`.

4. Перейти від raw EV до lower-bound:

   ```text
   ev_lcb = predicted_ev_atr - residual_quantile_by_regime
   ```

### Done When

- Score non-constant.
- Multiplier non-degenerate.
- ON покращує drawdown/tail risk або EV stability без руйнування PF.
- Є Python/MT5 parity.

### Рішення Якщо Результат Слабкий

Не викидати Gann/Cowan одразу. Перевести їх у:

- research-only context;
- feature attribution;
- regime-specific signal;
- no hard risk multiplier until stronger evidence.

## Stage 4 - Artifact And Feature Contract Hardening

### Проблема

Поточний health-аудит показав: `mamba2_ssd_lab` stack status може бути `trained`, але readiness `blocked` через artifact containment/metadata issues.

### Мета

Зробити модельні артефакти самодостатніми, версіонованими і непридатними до silent mismatch.

### Кроки

1. Посилити `model_artifact_health.py`:

   - чітко розділити required vs optional artifacts;
   - special handling для family-level artifacts;
   - report artifact containment problem без двозначності.

2. Посилити `feature_contract.py`:

   - train/runtime hash;
   - column order;
   - post-score context flag;
   - school-factor context flag;
   - Mamba2 sidecar feature schema.

3. Додати deployable mode:

   - missing runtime features -> blocked;
   - research compatibility fill -> allowed only with explicit `research_compatibility_mode`.

4. Оновити clean OOS:

   - не queue deployable validation для blocked artifacts;
   - дозволити research validation з warning.

### Done When

- Немає ситуації "trained, але незрозуміло чи deployable".
- Кожен model status має clear readiness class.
- Feature mismatch неможливо пропустити мовчки.

## Stage 5 - Regime-Aware EV Lower-Bound V2

### Проблема

Оптимізація raw predicted EV може бути overconfident. У trading systems важливіше не середній прогноз, а нижня межа очікуваної цінності.

### Мета

Побудувати EV layer, який управляє ризиком на базі uncertainty, regime і cost sensitivity.

### Кроки

1. Визначити target:

   ```text
   target_return_atr = pnl / (abs(units) * entry_atr)
   ```

2. Додати uncertainty:

   - residual quantile by regime;
   - conformal interval;
   - month-level residual;
   - symbol-level residual.

3. Risk mapping:

   ```text
   ev_lcb <= 0          -> reduce/block
   ev_lcb small > 0     -> neutral risk
   ev_lcb strong        -> normal/good risk
   ev_lcb strong + stable regime + low DD -> capped uplift
   ```

4. Додати cost stress:

   - spread +25%;
   - spread +50%;
   - spread +100%;
   - slippage stress;
   - session-specific costs.

### Done When

- EV model має calibration report.
- Risk multiplier залежить від lower-bound.
- Cost stress не руйнує edge.
- Worst-month behavior прийнятний.

## Stage 6 - Mamba-2 SSD Latent State Prototype

### Проблема

Платформа має Mamba-2 sidecar, але Mamba-2 треба використовувати як standardized latent state, а не як магічний predictor.

### Мета

Створити Mamba-2 feature pack, який можна чесно порівняти з PatchTST/iTransformer/TFT baselines.

### Кроки

1. Визначити input tensor:

   - ATR-normalized returns;
   - OHLC body/wick/range;
   - volatility compression/expansion;
   - spread/session;
   - Gann/Cowan school factors;
   - regime features.

2. Визначити outputs:

   ```text
   mamba2_state_0..N
   mamba2_trend_prob
   mamba2_chop_prob
   mamba2_vol_expansion_prob
   mamba2_uncertainty
   mamba2_embedding_norm
   ```

3. Додати Mamba2 artifact metadata:

   - feature columns;
   - sequence length;
   - target;
   - train period;
   - architecture params;
   - runtime hash.

4. Додати baselines:

   - PatchTST;
   - iTransformer;
   - simple TCN/GRU;
   - CatBoost-only control.

5. Порівняти не forecasting loss, а trading utility:

   - meta-label lift;
   - EV lift;
   - lower tail improvement;
   - regime stability;
   - latency.

### Done When

- Mamba-2 state features мають versioned contract.
- Є ablation: with/without Mamba-2 state.
- Mamba-2 проходить clean OOS і MT5 parity як context layer.

## Stage 7 - Director And Ensemble V2

### Проблема

Багато моделей без чіткого director contract можуть давати несумісні сигнали.

### Мета

Створити director, який приймає standardized outputs і вирішує trade/no-trade/side/risk context.

### Inputs

- CatBoost probabilities.
- Tree ensemble confidence.
- Mamba-2 latent state.
- Specialist probabilities.
- Regime router.
- School EV lower-bound.
- Risk gate output.
- Execution cost state.

### Outputs

```text
final_signal
director_confidence
trade_allowed
risk_profile
decision_reason
uncertainty
```

### Кроки

1. Стандартизувати specialist output schema.
2. Додати disagreement score.
3. Додати director feature contract.
4. Навчити tree-based director.
5. Перевірити OOS.

### Done When

- HOLD є осмисленим рішенням.
- Director має explainable reasons.
- Disagreement знижує risk, а не ігнорується.

## Stage 8 - Portfolio And Multi-Symbol Risk

### Проблема

Навіть хороша single-symbol model може зламати рахунок через correlated exposure.

### Мета

Підготувати систему до 2-5 символів із контрольованим aggregate risk.

### Кроки

1. Додати portfolio heat:

   - total exposure;
   - same-side exposure;
   - symbol heat;
   - asset-class heat.

2. Додати correlation guard:

   - rolling return correlation;
   - signal correlation;
   - drawdown co-movement.

3. Додати portfolio allocator:

   - volatility parity;
   - EV lower-bound weighting;
   - drawdown throttle.

4. Додати daily kill-switch:

   - max daily loss;
   - max consecutive losses;
   - broker/execution anomaly stop.

### Done When

- Multi-symbol backtest має portfolio report.
- Risk caps реально змінюють lot sizing.
- No hidden overexposure.

## Stage 9 - Production Observation Loop

### Проблема

Навіть validated model може деградувати після deployment.

### Мета

Створити observation loop для paper/live-ready переходу.

### Кроки

1. Paper live mode:

   - no real risk або мінімальний risk;
   - collect fills;
   - compare intended vs actual execution.

2. Drift monitoring:

   - feature drift;
   - score drift;
   - regime distribution drift;
   - EV residual drift.

3. Decay rules:

   - if EV residual worsens -> reduce risk;
   - if parity drift grows -> pause;
   - if drawdown threshold hit -> kill-switch.

4. Weekly/monthly research report:

   - what worked;
   - what failed;
   - which regimes are dangerous;
   - whether model remains valid.

### Done When

- Live/paper behavior is audited.
- Model can be downgraded automatically.
- Promotion is reversible.

## Timeline And Priority

### Sprint A - 1 to 2 days

Ціль: stop false evidence.

1. Score Distribution Gate.
2. Output Contamination Guard.
3. MT5 IPC Health Gate.
4. Platform Truth Snapshot.

### Sprint B - 2 to 4 days

Ціль: validate current improvements.

1. Fresh School Risk OOS after mapping fix.
2. Paired Python/MT5 compare.
3. Regime attribution report.
4. Artifact readiness integration.

### Sprint C - 4 to 7 days

Ціль: EV V2.

1. Conformal EV lower-bound.
2. Cost stress tests.
3. Risk multiplier V2.
4. Promotion report.

### Sprint D - 1 to 2 weeks

Ціль: Mamba-2 SSD production-grade context.

1. Mamba-2 feature contract.
2. Latent state outputs.
3. Baseline comparison vs PatchTST/iTransformer.
4. OOS ablation.

### Sprint E - 2+ weeks

Ціль: institutional platform.

1. Director V2.
2. Portfolio heat guard.
3. Paper/live observation loop.
4. Automated decay monitor.

## Decision Matrix

| Decision | Promote | Keep Research | Reject |
|---|---|---|---|
| Score dispersion | Non-constant, stable | Non-constant but unstable | Constant |
| OOS | Multi-month positive or risk-improving | Mixed | Fails most months |
| MT5 parity | High | Explainable medium drift | Unexplained drift |
| Drawdown | Lower or controlled | Similar | Worse tail |
| EV lower-bound | Positive in target regimes | Weak but useful context | Negative |
| Artifact health | Passed | Review | Blocked |
| Feature contract | Exact | Explicit research compatibility | Silent mismatch |

## What Not To Do

- Do not tune TP/SL to hide model defects.
- Do not promote `summary_status=trained` without artifact health.
- Do not trust one high-PnL run.
- Do not treat Gann/Cowan as truth without factor audit.
- Do not let Mamba-2 sidecar silently fill missing features in deployable mode.
- Do not compare Python ON vs stale Python OFF outputs.
- Do not ignore MT5 IPC failure.

## Final Target

The platform should become:

```text
robust research machine
  + honest validation engine
  + Mamba-2 latent market state
  + regime-aware EV lower-bound
  + strict risk and execution governance
```

The strongest version is not the most complex model. It is the system that knows when not to trade.

