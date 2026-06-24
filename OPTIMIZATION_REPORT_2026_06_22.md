# AI Quant Platform — Optimization Report

## Метадані

| Поле | Значення |
|------|----------|
| **Дата створення** | 2026-06-22 |
| **Модель AI** | opencode/mimo-v2.5-free |
| **Версія платформи** | 017_CatBoost |
| **Workspace** | D:\MT5_robot\017_CatBoost |
| **Python** | 3.11.9 |
| **PyTorch** | 2.11.0+cu128 |
| **Аналітик** | AI Assistant (build mode) |
| **Статус** | PLAN ONLY — не застосовано |

---

## Part 1: Повний аналіз сценаріїв

### Архітектура платформи

**Сигнальний пайплайн:**
```
MT5 OHLCV → Feature Pipeline (90+ індикаторів, 24 стеки) → Regime Detection →
Primary Signal (Momentum/Mean Reversion) → CatBoost Meta-Labeling →
Tree Ensemble → Deep Sequence Stack → XGBoost Director →
[Foundation Features] → [RL Risk Layer] → [AI Exit] →
[Ensemble + Bayesian Meta Learner] → Risk Manager → MT5 Execution
```

**Stack Families:** current, next_gen, mamba_style, xlstm_chronos_lab, mamba2_ssd_lab, mamba3_lab

**Feature Groups (24):** core_market_state, return_stack, ema_trend_stack, sma_context, volatility_atr_stack, oscillator_stack, range_breakout_stack, candle_volume_stack, distribution_stack, trend_indicators_stack, bands_channels_stack, money_flow_stack, calendar_session_stack, microstructure_stack, smart_money_flow_cloud_stack, kalman_filter_stack, frama_channel_stack, swing_anchored_vwap_stack, gann_cycles_advanced_stack, cowan_school_factor_stack, statistical_edge_stack, anomaly_inefficiency_stack, institutional_context_stack, ai_scalper_edge_stack, alternative_data_context_stack, microstructure_advanced_stack

### Повний рейтинг сценаріїв (15 топових)

| Rank | Key | Score | Tier | Risk | Deep | RL | Sidecar |
|------|-----|-------|------|------|------|-----|---------|
| 1 | mamba3_institutional_clean_retrain | 100 | Flagship | Very High | 8+M3 | PPO | Mamba-3 |
| 2 | mamba3_gann_cowan_full_research | 100 | Flagship | Very High | 7+M3 | PPO+FinRL | Mamba-3 |
| 3 | mamba3_frontier_research | 100 | Flagship | Very High | 7+M3 | PPO | Mamba-3 |
| 4 | mamba2_super_four_ai | 100 | Flagship | Very High | 4+M2 | PPO | Mamba-2 |
| 5 | mamba3_quality_production | 100 | Production | High | 4+M3 | PPO | Mamba-3 |
| 6 | mamba2_nexus_tick_intelligence | 99 | Research | Very High | 5+M2 | PPO+SAC | Mamba-2 |
| 7 | mamba2_ssd_hybrid_systems | 99 | Production | High | 5+M2 | PPO | Mamba-2 |
| 8 | renaissance_mamba_style | 98 | Research | High | 5+M2 | PPO | Mamba-2 |
| 9 | adaptive_ai_scalping_2026 | 98 | Scalping | High | 6 | SAC | No |
| 10 | hybrid_quant_smc_lab | 96 | Production | Med-High | 7 | SAC | No |
| 11 | renaissance_lab | 97 | Research | Med-High | 4 | PPO | No |
| 12 | precision_sniper_85_lab | 93 | Precision | Med-High | 4+M2 | PPO | Mamba-2 |
| 13 | meta_label_guardian_lab | 95 | Meta-Label | Medium | 3 | No | No |
| 14 | catboost_quality_control | 93 | Baseline | Medium | 0 | No | No |
| 15 | chronos2_balanced | 92 | Benchmark | Medium | basic | No | No |

---

## Part 2: Аналіз боттлнеків

### Часовий розподіл навчання

| Стадія | % часу | Опис |
|--------|--------|------|
| Feature pipeline | 5-10% | 24 групи, включно з Kalman/FRAMA/SwingVWAP |
| CatBoost walk-forward | 5-8% | 5 folds, 200 iter |
| Tree Ensemble | 3-5% | RF + XGBoost |
| **Deep Director Stack** | **40-55%** | 4-8 архітектур x 3-21 TF x 6-36 epochs |
| Mamba sidecar (WSL/Linux) | 10-20% | 12-32 epochs, 30K-160K windows |
| Regime/AI Exit/RL | 5-10% | RF 300 trees, CatBoost, PPO 1500 steps |

### Критичні боттлнеки

1. **21 timeframe за замовчуванням** — M1/M2/M3/M4/H2/H3/H6/H8/H12 не мають сенсу
2. **36 epochs** для full_quality — validation plateau на 10-15
3. **Python for-loops** в Kalman (registry.py:531-541), FRAMA (registry.py:612-615), SwingVWAP (registry.py:703-720) — O(n^2)
4. **Послідовне навчання** архітектур замість паралельного
5. **8+ архітектур** в institutional сценаріях

### Зайві/шумні елементи

| Що | Чому зайве | Економія |
|----|-----------|----------|
| gann_cycles_advanced_stack | Псевдонаука (lunar/planetary cycles) | 1-3с + 25+ фіч |
| cowan_school_factor_stack | Псевдонаука (pentagonal geometry) | 1-2с + 15+ фіч |
| kalman_filter_stack | EMA дає 80% за O(1) | 50-200мс + 10 фіч |
| swing_anchored_vwap_stack | O(n^2) Python loop | 100мс-1с |
| roc_5/10/20 | Дублює return_5/8/13/21 | 3 фічі |
| zscore_10/20/50/100 (4шт) | Дублювання, залишити 2 | 2 фічі |
| volatility_5/10/20/50 (5+) | Дублювання, залишити 2 | 3+ фічі |
| Hurst x3 (stat+inst_64+192) | Дублювання, залишити 1 | 2 фічі |
| Volume imbalance x6 | Дублювання, залишити 2 | 4 фічі |
| distribution_stack (skew/kurt) | Low signal-to-noise | 2 фічі |
| RL 1500 steps | Випадкові дії | - |
| sma_context | Дублює ema_trend_stack | 8 фіч |

---

## Part 3: План оптимізації (Tier 1-3)

### Tier 1 — Негайні виграші (-50-70% часу)

| # | Зміна | Файл | Рядок | Було -> Стало |
|---|-------|------|-------|---------------|
| 1 | Default timeframes | config.py | 314 | 21 TF -> ["M15","M30","H1"] |
| 2 | Default timeframes | multi_arch_stack.py | 85 | 21 TF -> ["M15","M30","H1"] |
| 3 | sequence_epochs | config.py | 325 | 12 -> 10 |
| 4 | full_quality_sequence_epochs | config.py | 393 | 36 -> 15 |
| 5 | wsl_mamba2_training_epochs | config.py | 358 | 4 -> 6 |
| 6 | wsl_mamba2_min_full_epochs | config.py | 370 | 12 -> 8 |
| 7 | linux_mamba3_training_epochs | config.py | 382 | 12 -> 8 |
| 8 | full_quality_wsl_mamba2_training_epochs | config.py | 397 | 32 -> 15 |
| 9 | epochs enforcement | layer_presets.py | 6883-6926 | min 36->15, min 20->10 |
| 10 | Parallel architectures | multi_arch_stack.py | 1564 | for-loop -> ThreadPoolExecutor |

### Tier 2 — Середньострокові (додатково -30%)

| # | Зміна | Файл | Рядок | Що |
|---|-------|------|-------|-----|
| 11 | Видалити ROC | registry.py | 265-267 | roc_5/10/20 |
| 12 | Зменшити zscore | registry.py | 262-264 | 4->2 (залишити 20,100) |
| 13 | Зменшити volatility | registry.py | 252-254 | 5->1 (залишити 50) |
| 14 | Зменшити Hurst | registry.py | 946-947 | 3->1 (залишити stat_hurst_96) |
| 15 | Зменшити volume imbalance | registry.py | 888-997 | 6->2 (imbalance+delta) |
| 16 | Видалити Kalman | registry.py | 513-576 | disabled_groups |
| 17 | Спростити Swing VWAP | registry.py | 655-748 | O(n^2)->rolling або видалити |
| 18 | Збільшити RL timesteps | config.py | 489 | 2000 -> 50000 |
| 19 | Збільшити FinRL timesteps | config.py | 444 | 1500 -> 50000 |
| 20 | Видалити distribution_stack | registry.py | 294-297 | disabled_groups |

### Tier 3 — Архітектурні

| # | Зміна | Файл | Рядок | Що |
|---|-------|------|-------|-----|
| 21 | Видалити Gann/Cowan builders | registry.py | 751-796, 1212-1236 | Функції + specs |
| 22 | Gann gate -> False | feature_pipeline.py | 111-112 | return False |
| 23 | Default architectures | multi_arch_stack.py | 86 | 4->3 ["gru","tcn","tft"] |
| 24 | walk_forward_splits | ml_model.py | default | 5->3 |
| 25 | sequence_length | config.py | 309 | 128->64 |
| 26 | full_quality_sequence_length | config.py | 395 | 192->96 |
| 27 | enable_gann_layer = False | layer_presets.py | 60+ presets | True->False |

### Очікуваний результат

| Метрика | До | Після | Прискорення |
|---------|-----|-------|-------------|
| Час навчання (full_quality) | 40-90хв | 8-20хв | 4-5x |
| Час навчання (production) | 20-50хв | 5-12хв | 4x |
| Кількість фічей | 300+ | ~150 | 2x |
| Feature computation | 15-30с | 5-10с | 3x |

---

## Part 4: TOP 20 сценаріїв після оптимізацій

### Tier A — Швидкісні live-кандидати (5-25 хв)

| # | Сценарій | Час | Live | Edge |
|---|----------|-----|------|------|
| 1 | catboost_quality_control | 5-10хв | 5/5 | Pure baseline, zero deps |
| 2 | chronos_safe | 15-20хв | 4/5 | Chronos foundation context |
| 3 | tcn_live | 15-25хв | 4/5 | TCN local patterns |
| 4 | chronos2_safe | 15-20хв | 4/5 | Chronos-2 foundation |
| 5 | patchtst_tft_live | 25-35хв | 4/5 | Transformer explainability |

### Tier B — Середня складність (20-60 хв)

| # | Сценарій | Час | Live | Edge |
|---|----------|-----|------|------|
| 6 | chronos_balanced | 20-30хв | 4/5 | Balanced benchmark + RL |
| 7 | chronos2_balanced | 20-30хв | 4/5 | Chronos-2 + RL |
| 8 | meta_label_guardian_lab | 30-45хв | 4/5 | De Prado meta-labeling |
| 9 | renaissance_lab | 40-60хв | 3/5 | Anomaly hunting + HMM |
| 10 | ai_scalper_lab | 30-45хв | 3/5 | Tick-level AI scalper |
| 11 | orderflow_tick_ai_lab | 30-45хв | 3/5 | CNN+Transformer micro |

### Tier C — Важкі але потужні (45-120 хв)

| # | Сценарій | Час | Live | Edge |
|---|----------|-----|------|------|
| 12 | hybrid_quant_smc_lab | 60-90хв | 3/5 | SMC + Quant + SAC |
| 13 | renaissance_mamba_style | 45-70хв | 3/5 | Mamba-2 + Anomaly |
| 14 | mamba2_ssd_hybrid_systems | 50-80хв | 3/5 | Cleanest Mamba-2 |
| 15 | precision_balanced_80_lab | 45-75хв | 3/5 | 80% win rate target |
| 16 | mamba2_ssd_ccd_lab | 30-50хв | 3/5 | Mamba-2 control deck |
| 17 | timesnet_market_ai_lab | 35-50хв | 3/5 | Multi-period temporal |

### Tier D — Важкі research (60-180 хв)

| # | Сценарій | Час | Live | Edge |
|---|----------|-----|------|------|
| 18 | mamba3_low_latency_control | 60-90хв | 3/5 | Lean Mamba-3 |
| 19 | mamba2_super_four_ai | 90-150хв | 2/5 | Super Four + Bayesian |
| 20 | adaptive_ai_scalping_2026 | 45-70хв | 2/5 | Adaptive scalper AI |

### Рекомендований progression
```
catboost_baseline (5хв) -> chronos_safe (15хв) -> chronos_balanced (20хв)
-> meta_label_guardian (30хв) -> hybrid_quant_smc (60хв)
-> mamba2_ssd_hybrid (50хв) -> mamba2_super_four (90хв)
```

---

## Part 5: Виключені сценарії (чому)

| Сценарій | Причина виключення |
|----------|-------------------|
| mamba3_gann_cowan_full_research | Gann/Cowan видалені — втрачає ідентичність |
| mamba3_institutional_clean_retrain | Занадто важкий (8 арх, 36+ epochs) |
| mamba3_frontier_research | Занадто важкий, не для live |
| mamba2_ssd_world_models | External service dependency |
| mamba2_ssd_state_space_rl | Research-only |
| mamba2_ssd_multi_agent | Complex multi-agent, не practical |
| muzero_roadmap_lab | Disabled placeholder (score 40) |
| dreamerv3_world_model_lab | External RLlib, score 68 |
| precision_ultra_92_lab | Too restrictive, under-trades |
| precision_sniper_85_lab | Too restrictive for most markets |
| all external runtime labs | kronos/moirai/sundial/timemoe/etc — runtime N/A |
| legacy scenarios | Outdated, replaced by newer |

---

## Part 6: Технологічний стек

| Категорія | Бібліотеки |
|-----------|-----------|
| ML - Boosting | catboost==1.2.10, xgboost==3.0.5, lightgbm |
| ML - Deep Learning | torch==2.11.0+cu128 |
| ML - RL | stable_baselines3==2.8.0, FinRL==0.3.7 |
| ML - Statistical | hmmlearn==0.3.3, hdbscan==0.8.44 |
| ML - Foundation | transformers==4.57.6, TimesFM, Chronos, Moirai, FinBERT |
| Data | pandas==2.1.4, numpy==1.26.4, duckdb==1.5.3 |
| Backtesting | backtrader==1.9.78.123, vectorbt==0.28.5 |
| MT5 | MetaTrader5==5.0.5640 |
| API | fastapi==0.136.3, uvicorn==0.48.0 |
| ONNX | onnx==1.21.0, onnxruntime==1.26.0 |
| Feature Selection | scikit-learn==1.8.0, shap |
| Performance | numba==0.64.0, joblib==1.5.3 |
| Infrastructure | WSL2, ZMQ, ONNX Runtime, DuckDB |

---

*Report generated by opencode/mimo-v2.5-free on 2026-06-22*
*Status: PLAN ONLY — changes not applied*
