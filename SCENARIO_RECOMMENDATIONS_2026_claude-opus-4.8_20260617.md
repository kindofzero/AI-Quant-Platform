# Висновки щодо найперспективніших торгових сценаріїв MT5_robot на 2026 рік
## (емпіричний аналіз out-of-sample лідерборду)

---

## 1. Ідентифікація документа

| Поле | Значення |
|---|---|
| Назва | Емпіричний рейтинг тренувальних сценаріїв MT5_robot на 2026 |
| Дата створення (UTC) | 2026-06-17T09:42:20Z (Wed, 17 Jun 2026 09:42 GMT) |
| Дата створення (локальна) | 2026-06-17 11:42:20 +0200 |
| UNIX timestamp (ms) | 1781689340000 |
| Автор аналізу (модель) | Claude Opus 4.8 |
| Model ID | claude-opus-4-8[1m] |
| Платформа | Anthropic Claude Code (CLI) |
| Knowledge cutoff моделі | Січень 2026 |
| Workspace / проєкт | D:\MT5_robot\017_CatBoost |
| Git branch | feature_new_transformations |
| Git commit | 0126c79e0125970f1281fbf83f879471c3a68de1 (0126c79) |
| Користувач репозиторію | Quant Dev <quant@local> |
| Хост | kindofzero |
| Метод | Ранжування за **реальними out-of-sample прогонами**, не за конфіг-цілями чи описами пресетів |

### Джерела даних
| Джерело | Деталі / відбиток |
|---|---|
| `research/leaderboards/experiment_leaderboard.csv` | 616 рядків (615 прогонів); md5 `f03c86682a3fbfdf5e393b4fc26ce141` |
| `research/leaderboards/experiment_leaderboard_summary.json` | ключі: entries, leaderboard_entries, best, paths |
| `layer_presets.py` | 42 визначення `LayerPreset(`, ~100 ключів пресетів (з аліасами) |
| `AI_SCENARIO_RECOMMENDATIONS_2026_gpt-5.5_20260617.md` | дока-попередник (gpt-5.5), 74 сценарії — для звірки |

### Критерії відбору (за запитом користувача)
Бал (score) + winrate + профіт (profit factor / net PnL) + **мінімальна просадка** + готовність до production (evidence_grade / validation_status) у 2026.

---

## 2. Головні застереження (без них рейтинг оманливий)

1. **Зі ~100 пресетів реально бектестилися лише 8.** Решта (включно з флагманом `frontier_2026_apex`, усіма foundation-стеками Chronos-2 / TimesFM / Moirai / TimesNet / Kronos / Sundial, усіма RL-лабами PPO/SAC/TD3/DreamerV3/MuZero, а також `precision_sniper_85` і `precision_balanced_80`) — **не мають жодного бектесту**. Це гіпотези, не результати.

2. **Майже всі «вау» бали (score 97–99, pf 6–60, DD 2–5%) — це `OOS=False`**: тестове вікно лежить усередині або впритул до тренувального (часто 1 місяць). Це **перенавчання**. У рейтингу нижче враховані лише **136 чесно out-of-sample прогонів** із 200 із угодами.

3. **MaxDD у конфізі ≠ MaxDD у реальності.** Цільові ліміти ризику в пресеті — не виміряний результат. Приклад: `precision_ultra_92` має конфіг «MaxDD 4%», але **OOS втратив гроші** (pf 0.98, DD 21–29%).

### Пресети, що МАЮТЬ емпіричні дані (8)
`hybrid_quant_smc_lab`, `mamba2_hybrid_reasoning_stack`, `mamba2_state_space_rl_stack`, `mamba2_super_four_ai_stack`, `mamba3_frontier_research_stack`, `mamba3_quality_production_stack`, `precision_ultra_92_stack`, `renaissance_lab`.

### Пресети БЕЗ даних (теорія, приклади)
`frontier_2026_apex`, `adaptive_ai_scalping_2026`, `precision_sniper_85_*`, `precision_balanced_80_*`, `chronos2_*`, `timesfm`/`moirai_moe_prob_lab`, `timesnet_market_ai`, `kronos_finance_lab`, `sundial_prob_lab`, `tirex_xlstm_lab`, `dreamerv3_world_model_lab`, `rl_ppo/sac/td3_sb3_lab`, `muzero_roadmap_lab`, `mamba2_ssd_control_deck`, `nexus_tick_mamba2_stack` та ін. (~95 ключів).

---

## 3. Рейтинг за чесним OOS

### 🥇 №1 — `mamba2_state_space_rl_stack` — єдиний, що склав цільовий профіль на OOS
Усі 3 OOS-прогони стабільні, без катастроф; 2 з них — найвищий грейд `deployable_candidate`.

| Symbol/TF | Score | Winrate | Profit Factor | MaxDD | Угод | Період тесту | Grade |
|---|---|---|---|---|---|---|---|
| EURUSD M15 | 80.7 | 63.4% | 2.63 | 16.4% | 194 | OOS | review |
| EURUSD M15 | 66.0 | 65.8% | 2.80 | **4.3%** | 190 | 2026-01→02 | **deployable_candidate** |
| EURUSD M15 | 56.3 | 63.7% | 2.15 | **5.3%** | 193 | 2026-01→02 | **deployable_candidate** |
| **Середнє по пресету** | **67.7** | **64.3%** | **2.53** | **8.7%** | — | n=3 | 2× deployable |

**Архітектура (чому працює):** не ставка на екзотику — Mamba-2 sidecar навіть не підмішується (`wsl_mamba2_blend_weight 0.0`, `next_gen_foundation_mode disabled`). Реально працює класичний «де-Прадо» конвеєр: **triple-barrier + meta-labeling + sample weighting**, ядро **xLSTM + TCN + XGBoost-stacker**, плюс оборона: **RL-ризик (PPO) + FinRL + AI-Exit + Regime ML фільтр + unsupervised regime + portfolio optimization**. Ключові налаштування: `ml_probability_threshold 0.68`, `atr_stop_multiple 1.8`, `take_profit_multiple 2.2`, `profit_lock_trigger 0.10`, `max_trades_per_day 3`.

**Вердикт:** головний live-кандидат на 2026.

### 🥈 №2 — `hybrid_quant_smc_lab` — найвища стеля, але біполярно нестабільний
Найкращий поодинокий OOS: XAUUSD M15 — score 97.0, wr 75.3%, pf 4.55, DD 5.0%, 292 угоди. **АЛЕ** той самий пресет OOS видає катастрофи: DD 80–96%, pf < 1, негативний sortino (десятки прогонів, переважно на XAUEUR). n=148, середній DD ~39%. Придатний **лише** з жорстким відбором: тільки XAUUSD/EURUSD M15 + хардкорний risk-gate. Наосліп — ні.

### 🥉 №3 (умовно) — `mamba3_quality_production_stack`
In-sample winrate ~59%, але OOS просідає: wr ~50%, pf ~1.1, DD 23–26%, n=12, 0 deployable. Як alpha-движок цікавий, як готовий бот — ні. Доречно поєднувати з Precision-захистом.

---

## 4. Куди НЕ йти (за даними)

| Пресет / напрям | Проблема (OOS) |
|---|---|
| `precision_ultra_92_stack` | Збитковий OOS: wr 39–43%, pf 0.98, DD 21–29% (BTC). Конфіг «MaxDD 4%» не підтверджено. |
| `precision_sniper_85`, `precision_balanced_80` | Жодних даних. Гарні налаштування ≠ результати. |
| `mamba2_super_four_ai_stack` | OOS pf ~1.9, DD 21–22%, частина прогонів збиткова. |
| `mamba2_hybrid_reasoning_stack` | OOS pf переважно < 1.2, багато rejected. |
| **Символ `XAUEUR` M15** | Кладовище: десятки прогонів DD 70–96%. Edge живе на **XAUUSD та EURUSD M15**. |

> **Розбіжність із докою gpt-5.5:** та дока ставить Precision/Sniper №1 за конфіг-лімітами MaxDD 4–6%. Емпірично це не підтверджується (ultra_92 збитковий OOS, sniper/balanced без даних). Цей звіт із тим рейтингом не згоден.

---

## 5. Теоретично перспективні — валідувати ПЕРЕД довірою
`frontier_2026_apex` і foundation-стек (Chronos-2 covariate, TimesFM, Moirai-MoE, TiRex/xLSTM) — архітектурно справді рівень 2026 і варті дослідницького часу, **але жодного бектесту немає**. Не приймати флагманський статус на віру; прогнати walk-forward OOS перед будь-якою ставкою.

---

## 6. Рекомендований план дій на 2026
1. **Основний live-трек:** `mamba2_state_space_rl_stack`, символи **XAUUSD + EURUSD M15**; мета — довести і 3-й прогон до `deployable_candidate`.
2. **Чесна валідація:** не 1-місячні вікна — multi-window **walk-forward OOS** (тест `tests/test_purged_walk_forward.py`) + реалістичні витрати (`fill_model.py`, `adaptive_slippage.py` — увімкнути).
3. **Дослідницький трек:** прогнати `frontier_2026_apex` і Chronos-2 стек через той самий OOS-протокол; порівнювати з №1 на рівних.
4. **Перед live:** мін. 6–12 міс. безперервного OOS + перевірка Python↔MT5 parity (багато прогонів падали на `missing_python_mt5_parity`).

**Підсумок:** єдиний сценарій, що *доведено* дає високий winrate + профіт + низьку просадку поза вибіркою — **`mamba2_state_space_rl_stack`**. Усе інше — або перенавчання, або поки що гіпотеза.

---

*Згенеровано Claude Opus 4.8 (claude-opus-4-8) у Claude Code, 2026-06-17T09:42:20Z. Аналіз базується на `experiment_leaderboard.csv` (md5 f03c86682a3fbfdf5e393b4fc26ce141, 615 прогонів) станом на commit 0126c79.*
