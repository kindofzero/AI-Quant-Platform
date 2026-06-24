# ТОП-10 СЦЕНАРІЇВ ДЛЯ ТЕСТУВАННЯ 2026

> Аналіз проведено: 2026-06-12
> Джерело: `layer_presets.py` (~100+ сценаріїв)
> Проект: AI Quant Platform (017_CatBoost)

---

## Ранг 1: `frontier_2026_apex`

**Назва:** Frontier 2026 Apex
**Опис:** Флагманський сценарій 2026 року. Найпотужніша комбінація всього.
**Stack Family:** `mamba2_ssd_lab`
**Група:** Mamba-2 SSD

### Архітектури
- xLSTM (regime memory)
- PatchTST (market-structure transformer)
- TFT (variable-selection)
- TimesNet (multi-period cycles)
- OrderFlow CNN/Transformer (microstructure)
- XGBoost Director (фінальне рішення)
- Real Mamba-2 SSD через WSL sidecar

### Foundation Models
- TimesFM 2.0
- Chronos-2
- Moirai
- Всі три одночасно (`timesfm_chronos2_moirai`)

### Key Settings
| Параметр | Значення |
|----------|----------|
| ml_probability_threshold | 0.59 |
| entry_confidence_threshold | 0.20 |
| sequence_blend_weight | 0.40 |
| ensemble_blend_weight | 0.18 |
| sequence_horizon | 2 |
| sequence_train_max_samples | 30000 |
| wsl_mamba2_blend_weight | 0.14 |
| atr_stop_multiple | 1.40 |
| take_profit_multiple | 2.10 |
| max_drawdown | 0.08 |
| profit_lock_trigger | 0.12 |
| profit_lock_giveback | 0.035 |

### Увімкнені компоненти
- Triple Barrier Labeling
- Meta Labeling
- Sample Weighting
- Model Registry
- XGBoost Stacker
- Regime ML
- AI Exit
- Sentiment Service
- Unsupervised Regime (Bayesian Switching, 6 states)
- RL Risk (SAC, stable_baselines3)
- Portfolio Optimization (Volatility Parity)
- Ensemble Layer
- Anomaly Detection (Isolation Forest + Liquidity Sweep + Temporal VAE)
- Cross-Market Reasoning (DXY, US100, US500, BTCUSD, XAUUSD)
- Bayesian Risk Engine
- Monte Carlo Risk (1000 paths)
- Kelly Sizing
- Dynamic Leverage

### Ризики
- Дуже висока складність → може переобучитися
- Потрібен `full_quality` тренінг
- Тільки для дослідників

---

## Ранг 2: `mamba2_nexus_tick_intelligence`

**Назва:** Nexus Tick Intelligence
**Опис:** №1 найвищо-технологічний research flagship. Tick/order-flow → Mamba-2 → xLSTM → Attention → XGBoost → RL → Bayesian risk.
**Stack Family:** `mamba2_ssd_lab`
**Група:** Mamba-2 SSD

### Архітектури
- xLSTM (regime memory)
- TCN (local patterns)
- PatchTST (market-structure)
- TFT (variable-selection)
- OrderFlow CNN/Transformer (microstructure)
- AI Scalper (автоматичний скальпінг)
- XGBoost Director
- Real Mamba-2 SSD sidecar

### Foundation Models
- Disabled (фокус на tick data)

### Key Settings
| Параметр | Значення |
|----------|----------|
| ml_probability_threshold | 0.62 |
| entry_confidence_threshold | 0.19 |
| sequence_blend_weight | 0.40 |
| sequence_length | 192 |
| sequence_horizon | 2 |
| sequence_min_samples | 520 |
| sequence_epochs | 9 |
| sequence_batch_size | 64 |
| sequence_gpu_batch_size | 256 |
| atr_stop_multiple | 1.45 |
| take_profit_multiple | 2.05 |

### Увімкнені компоненти
- Всі 5 архітектур увімкнені
- AI Scalper + Adaptive Scalper (min_score=0.74)
- FinRL Policy Layer (SAC)
- TCN + VAE Anomaly Detection
- Cross-Market Reasoning
- Bayesian Risk Engine
- Monte Carlo Risk (750 paths)
- Kelly Sizing
- Dynamic Leverage
- RL Execution (max_slices=4, limit_bias_threshold=0.64)
- OrderFlow: tick_window=256, book_depth=10

### Ризики
- Найбільш складний сценарій
- Тільки для дослідників
- Потрібен GPU для навчання

---

## Ранг 3: `hybrid_quant_smc_lab`

**Назва:** Hybrid AI Quant SMC
**Опис:** Найкращий практичний кандидат для live. SMC + статистика + цикли + AI + RL.
**Stack Family:** `next_gen`
**Група:** General

### Архітектури
- xLSTM
- TCN
- PatchTST
- TFT
- OrderFlow CNN/Transformer
- XGBoost Director

### Foundation Models
- Chronos Only
- Kronos (experimental_foundation_runtime)

### Key Settings
| Параметр | Значення |
|----------|----------|
| sequence_length | 160 |
| sequence_min_samples | 640 |
| sequence_epochs | 20 |
| sequence_batch_size | 128 |
| sequence_gpu_batch_size | 192 |
| sequence_hidden_size | 48 |
| sequence_dropout | 0.05 |
| sequence_timeframes | M15, M30, H1, H4, D1 |
| rl_risk_algorithm | SAC |
| portfolio_volatility_target | 0.12 |

### Увімкнені компоненти
- Sentiment Service
- Unsupervised Regime (GMM)
- RL Risk (SAC, stable_baselines3)
- Portfolio Optimization (Volatility Parity)
- AI Exit
- Ensemble Layer
- AMP (Automatic Mixed Precision)

### Опис
Описаний як "головний практичний challenger до Mamba-2 Hybrid в A/B тестах". Збалансований між складністю та стабільністю.

### Ризики
- Помірний ризик
- Ідеальний для live-тестування

---

## Ранг 4: `precision_sniper_85_lab`

**Назва:** Precision Sniper 85
**Опис:** Снайперський сценарій з метою 85%+ win rate. Мало угод, але дуже точних.
**Stack Family:** `mamba2_ssd_lab`
**Група:** Precision / Sniper

### Архітектури
- xLSTM
- TCN
- PatchTST
- OrderFlow CNN/Transformer
- XGBoost Director
- Real Mamba-2 SSD sidecar

### Key Settings
| Параметр | Значення |
|----------|----------|
| ml_probability_threshold | 0.70 |
| entry_confidence_threshold | 0.36 |
| max_trades_per_day | 2 |
| max_drawdown | 0.06 |
| profit_lock_trigger | 0.10 |
| profit_lock_giveback | 0.03 |
| ai_exit_entry_hold_threshold | 0.60 |
| ai_exit_close_threshold | 0.46 |
| ai_exit_force_close_threshold | 0.28 |
| ai_exit_min_profit_atr | 0.20 |
| ai_exit_horizon_bars | 8 |
| wsl_mamba2_blend_weight | 0.15 |

### Увімкнені компоненти
- AI Entry Gate
- AI Close Management
- Regime ML
- Unsupervised Regime
- RL Risk (PPO)
- Mamba-2 SSD sidecar
- Precision Sniper AI Exit Preset

### Ризики
- Мало угод → може не набрати статистику
- Тільки для терплячих
- Високий ml_probability_threshold = 0.70

---

## Ранг 5: `mamba3_institutional_clean_retrain`

**Назва:** Mamba-3 Institutional Clean Retrain
**Опис:** Повний інституційний profile з чистим перетренуванням. Всі 8 архітектур.
**Stack Family:** `mamba3_lab`
**Група:** Mamba-3

### Архітектури (8 штук!)
1. sLSTM
2. TCN
3. PatchTST
4. TFT
5. OrderFlow CNN/Transformer
6. GRU
7. Mamba
8. TimesNet

### Foundation Models
- TimesFM
- Chronos
- Moirai
- Всі три (`next_gen_foundation_mode: all`)

### Key Settings
| Параметр | Значення |
|----------|----------|
| sequence_length | 192 |
| sequence_hidden_size | 96 |
| sequence_epochs | 36 |
| sequence_batch_size | 128 |
| sequence_train_max_samples | 120000 |
| sequence_min_samples | 1000 |
| linux_mamba3_training_epochs | 24 |
| linux_mamba3_training_d_model | 192 |
| linux_mamba3_training_max_windows | 120000 |
| linux_mamba3_sidecar_max_rows | 160000 |
| mamba3_blend_weight | 0.30 |
| atr_stop_multiple | 1.55 |
| take_profit_multiple | 2.20 |

### Увімкнені компоненти
- Clean Retrain (нова версія, новий feature contract)
- Block Activation Until Quality Gates Pass
- Quantum Institutional Profile
- All Foundation Sources
- All 8 Deep Architectures
- Linux Mamba-3 Sidecar
- FinRL (PPO via Ray RLlib)
- Portfolio Optimization
- Ensemble Layer
- Sentiment Service
- OrderFlow

### Ризики
- Дуже довге навчання (години/дні)
- Потрібен GPU
- Тільки для research/training

---

## Ранг 6: `renaissance_mamba_style`

**Назва:** Renaissance Mamba-2 SSD Lab
**Опис:** Renaissance-style anomaly/inefficiency research. Шукати "приховані режими" та аномалії.
**Stack Family:** `mamba2_ssd_lab`
**Група:** Renaissance / Anomaly

### Архітектури
- xLSTM
- TCN
- Mamba (diagonal SSM)
- OrderFlow CNN/Transformer
- XGBoost Director
- Real Mamba-2 SSD sidecar

### Key Settings
| Параметр | Значення |
|----------|----------|
| ml_probability_threshold | 0.61 |
| entry_confidence_threshold | 0.24 |
| sequence_length | 128 |
| sequence_epochs | 8 |
| unsupervised_regime_method | hmm |
| unsupervised_regime_states | 6 |
| unsupervised_regime_min_confidence | 0.60 |
| anomaly_zscore_window | 144 |
| anomaly_zscore_threshold | 2.65 |
| wsl_mamba2_blend_weight | 0.15 |
| rl_risk_algorithm | ppo |
| rl_risk_min_fraction | 0.18 |
| rl_risk_max_fraction | 0.75 |

### Увімкнені компоненти
- Anomaly Detection (Robust Z-Score + HMM + Mamba-2 SSD)
- Isolation Forest
- Liquidity Sweep
- Unsupervised Regime (HMM, 6 states)
- Bayesian Switching Regime Detection
- RL Risk (PPO)
- Portfolio Optimization (Volatility Parity)
- Ensemble Layer

### Ризики
- Аномалії рідкісні → мало даних для навчання
- Тільки для дослідників
- HMM може бути нестабільним

---

## Ранг 7: `mamba2_ssd_hybrid_systems`

**Назва:** Hybrid Systems Mamba-2 SSD
**Опис:** Найчистіша Mamba-2 архітектура для реального тестування.
**Stack Family:** `mamba2_ssd_lab`
**Група:** Mamba-2 SSD

### Архітектури
- xLSTM
- TCN
- PatchTST
- TFT
- OrderFlow CNN/Transformer
- XGBoost Director
- Real Mamba-2 SSD sidecar

### Key Settings
| Параметр | Значення |
|----------|----------|
| ml_probability_threshold | 0.60 |
| entry_confidence_threshold | 0.18 |
| sequence_blend_weight | 0.38 |
| sequence_length | 128 |
| sequence_horizon | 3 |
| sequence_min_samples | 360 |
| sequence_epochs | 8 |
| atr_stop_multiple | 1.7 |
| take_profit_multiple | 2.4 |

### Опис
Чистий pipeline: Market Data → Feature Extraction → Mamba-2 SSD → xLSTM → Attention → RL → MT5
- Mamba = швидкість + низька латентність
- xLSTM = пам'ять режимів
- Attention = зв'язки між ринками

### Увімкнені компоненти
- AI Exit
- Sentiment Service
- Unsupervised Regime
- RL Risk (PPO)
- Portfolio Optimization (Volatility Parity)
- Ensemble Layer
- Cross-Market Reasoning

### Ризики
- Помірний ризик
- Чистіша архітектура = легше діагностувати проблеми

---

## Ранг 8: `chronos2_balanced`

**Назва:** Chronos-2 Balanced
**Опис:** Найкращий benchmark для Chronos-2. Практичний live-safe варіант.
**Stack Family:** `xlstm_chronos_lab`
**Група:** General

### Архітектури
- xLSTM
- XGBoost Director

### Foundation Models
- Chronos-2 Only

### Key Settings
| Параметр | Значення |
|----------|----------|
| sequence_backend | multi_arch_stack |
| next_gen_router_mode | heuristic |
| next_gen_foundation_mode | chronos2_only |
| next_gen_use_strict_risk_layer | True |
| next_gen_use_regime_router | True |

### Увімкнені компоненти
- AI Exit
- Unsupervised Regime
- RL Risk
- Strict Risk Layer
- Regime Router

### Опис
Описаний як "стабільний control для A/B тестів проти Mamba-2 та Hybrid SMC". Помірні налаштування, без зайвого.

### Ризики
- Низький ризик
- Ідеальний як baseline для порівняння

---

## Ранг 9: `mamba3_quality_production`

**Назва:** Mamba-3 Quality Production
**Опис:** Найкращий практичний Mamba-3 кандидат для production.
**Stack Family:** `mamba3_lab`
**Група:** Mamba-3

### Архітектури
- Компактний deep sequence stack
- XGBoost Director
- Real Linux Mamba-3 sidecar

### Key Settings
| Параметр | Значення |
|----------|----------|
| ml_probability_threshold | 0.62 |
| entry_confidence_threshold | 0.24 |
| mamba3_blend_weight | 0.30 |
| backtest_mamba3_blend_weight | 0.30 |
| training_quality_preset | full_quality |
| linux_mamba3_train_sidecar | True |

### Увімкнені компоненти
- AI Exit
- Unsupervised Regime
- RL Risk
- Linux Mamba-3 Sidecar
- Full Quality Training

### Опис
Стабільний CatBoost/XGBoost director, компактний deep sequence stack, real Linux Mamba-3 blended at 0.30. Створений для production, не для research.

### Ризики
- Низький ризик
- Готовий до live

---

## Ранг 10: `catboost_quality_control`

**Назва:** CatBoost Quality Control
**Опис:** Найпростіший control сценарій. Тільки CatBoost/XGBoost, без deep learning.
**Stack Family:** `current`
**Група:** Quality Benchmarks

### Архітектури
- CatBoost (meta-labeling)
- XGBoost (stacker)
- RandomForest
- LightGBM
- **Без deep learning**

### Key Settings
| Параметр | Значення |
|----------|----------|
| ml_probability_threshold | 0.60 |
| entry_confidence_threshold | 0.22 |
| training_quality_preset | full_quality |
| enable_sequence_models | False |
| enable_rl_risk_service | False |
| enable_ensemble_layer | True |

### Увімкнені компоненти
- AI Exit
- Unsupervised Regime
- Ensemble Layer
- Meta-Labeling
- Sample Weighting
- Triple Barrier Labeling

### Опис
Ідеальний baseline для порівняння: "чи deep learning взагалі покращує результат?" Жодних зовнішніх runtime (WSL, Linux).

### Ризики
- Мінімальний ризик
- Але може бути гіршим за deep learning варіанти

---

## ПОРІВНЯЛЬНА ТАБЛИЦЯ ТОП-10

| # | Сценарій | Архітектури | Foundation | RL | Anomaly | Складність | Live-ready |
|---|----------|-------------|------------|-----|---------|------------|------------|
| 1 | frontier_2026_apex | xLSTM,PatchTST,TFT,TimesNet,OrderFlow | TimesFM+Chronos2+Moirai | SAC | VAE+IF+LS | Дуже висока | Ні |
| 2 | nexus_tick_intelligence | xLSTM,TCN,PatchTST,TFT,OrderFlow | - | PPO+SAC | TCN+VAE+IF+LS | Дуже висока | Ні |
| 3 | hybrid_quant_smc | xLSTM,TCN,PatchTST,TFT,OrderFlow | Chronos | SAC | - | Середня | **Так** |
| 4 | precision_sniper_85 | xLSTM,TCN,PatchTST,OrderFlow | - | PPO | - | Середня | **Так** |
| 5 | mamba3_institutional | 8 архітектур | TimesFM+Chronos+Moirai | PPO | - | Дуже висока | Ні |
| 6 | renaissance_mamba | xLSTM,TCN,Mamba | - | PPO | HMM+IF+LS | Висока | Ні |
| 7 | hybrid_systems | xLSTM,TCN,PatchTST,TFT,OrderFlow | - | PPO | - | Середня | **Так** |
| 8 | chronos2_balanced | xLSTM | Chronos2 | PPO | - | Низька | **Так** |
| 9 | mamba3_quality | compact stack | - | PPO | - | Низька | **Так** |
| 10 | catboost_control | - | - | - | - | Мінімальна | **Так** |

---

## РЕКОМЕНДАЦІЇ ДЛЯ 2026

### Для live-тестування (послідовно)
1. `chronos2_balanced` → baseline
2. `hybrid_quant_smc` → покращення
3. `mamba2_ssd_hybrid_systems` → максимальна якість

### Для research
1. `frontier_2026_apex` → флагман
2. `mamba2_nexus_tick_intelligence` → tick-level
3. `renaissance_mamba_style` → anomaly detection

### Для benchmark
1. `catboost_quality_control` → без DL baseline
2. `chronos2_balanced` → з DL baseline
3. `mamba3_quality_production` → Mamba-3 baseline

### Для precision
1. `precision_sniper_85_lab` → 85% win rate target
2. `precision_balanced_80_lab` → 80% win rate target
3. `precision_ultra_92_lab` → 92% win rate target (research only)

---

## ДОДАТКОВІ СЦЕНАРІЇ ДЛЯ АБСОЛЮТНИХ ТЕСТІВ

### RL-експерименти
- `rl_ppo_sb3_lab` — PPO для risk sizing
- `rl_sac_sb3_lab` — SAC для continuous action
- `rl_td3_sb3_lab` — TD3 для conservative control
- `rl_dreamerv3_rllib_lab` — DreamerV3 world model

### Regime Detection
- `regime_gmm_lab` — Gaussian Mixture
- `regime_bayesian_switching_lab` — Bayesian switching
- `regime_hmm_lab` — Hidden Markov Model
- `regime_hdbscan_lab` — HDBSCAN density clustering

### World Models
- `dreamerv3_world_model_lab` — DreamerV3 latent simulation
- `mamba2_ssd_world_models` — World-model research
- `muzero_roadmap_lab` — MuZero planning (roadmap)

### Foundation Proxy
- `kronos_finance_lab` — Kronos finance proxy
- `chronosx_covariate_lab` — ChronosX covariates
- `fincast_finance_lab` — FinCast TSFM
- `moirai_moe_prob_lab` — MOIRAI-MoE probabilistic
- `sundial_prob_lab` — Sundial probabilistic
- `timemoe_scale_lab` — Time-MoE scale
- `tirex_xlstm_lab` — TiRex xLSTM

### Спеціалізовані
- `ai_scalper_lab` — standalone scalper
- `orderflow_tick_ai_lab` — order-flow focus
- `news_sentiment_alpha` — event-driven sentiment
- `institutional_feature_edge_lab` — feature engineering alpha
- `renaissance_mamba_style` — anomaly/inefficiency

---

*Збережено: D:\MT5_robot\017_CatBoost\TOP_SCENARIOS_2026.md*
