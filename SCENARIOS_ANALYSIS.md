# Аналіз всіх сценаріїв навчання

**Всього сценаріїв:** 74
**Дата аналізу:** 2026-06-16

## Група: General

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | adaptive_ai_scalping_2026 | Adaptive AI Scalping 2026 | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing; Tree ensemble; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 2 | ai_scalper_lab | AI Scalper Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing; Tree ensemble; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 3 | balanced | Balanced | next_gen | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | N | N | N | Tree ensemble | Без AI exit; Без regime ML; Слабкий entry gate (0.18) |
| 4 | chronos2_balanced | Chronos-2 Balanced | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 5 | chronos2_btc_lab | Chronos-2 BTC Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | N | Y | AI Exit management; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation | Без regime ML |
| 6 | chronos2_research | Chronos-2 Research | xlstm_chronos_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | N | Y | AI Exit management; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation | Без regime ML |
| 7 | chronos2_safe | Chronos-2 Safe | xlstm_chronos_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | N | N | AI Exit management; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation | Без regime ML |
| 8 | chronos2_scalper_context | Chronos-2 Scalper Context | xlstm_chronos_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | N | Y | AI Exit management; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation | Без regime ML |
| 9 | chronos_balanced | Chronos Balanced | next_gen | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing | Без regime ML; Слабкий entry gate (0.18) |
| 10 | chronos_safe | Chronos Safe | next_gen | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | AI Exit management | Без regime ML; Слабкий entry gate (0.18) |
| 11 | chronosx_covariate_lab | ChronosX Covariate Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 12 | current_safe | Current Safe | current | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | N | N | N | Найшвидший (CatBoost only) | Без AI exit; Без regime ML; Слабкий entry gate (0.18) |
| 13 | fincast_finance_lab | FinCast Finance Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 14 | hybrid_quant_smc_lab | Hybrid AI Quant SMC | next_gen | slstm, tcn | ~30-60 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing; Tree ensemble | Без regime ML; Слабкий entry gate (0.18) |
| 15 | institutional_feature_edge_lab | Institutional Feature Edge Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 16 | kronos_finance_lab | Kronos Finance Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 17 | microservice_alpha | Microservice Alpha | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 18 | moirai_moe_prob_lab | MOIRAI-MoE Prob Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 19 | news_sentiment_alpha | News Sentiment Alpha | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 20 | orderflow_tick_ai_lab | Order Flow Tick AI Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 21 | patchtst_tft_live | PatchTST TFT Live | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 22 | regime_bayesian_switching_lab | Regime Bayesian Switching Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | Найшвидший (CatBoost only); AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 23 | regime_gmm_lab | Regime GMM Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | Найшвидший (CatBoost only); AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 24 | regime_hdbscan_lab | Regime HDBSCAN Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | Найшвидший (CatBoost only); AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 25 | regime_hmm_lab | Regime HMM Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | Найшвидший (CatBoost only); AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 26 | renaissance_lab | Renaissance Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Chronos foundation | Слабкий entry gate (0.18) |
| 27 | renaissance_mamba1_lab | Renaissance Mamba-1 Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | - | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Жорсткий entry (0.35); Chronos foundation | - |
| 28 | research | Research | mamba_style | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | N | N | N | - | Без AI exit; Без regime ML; Слабкий entry gate (0.18) |
| 29 | rl_dreamerv3_rllib_lab | RL DreamerV3 RLlib Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 30 | rl_ppo_sb3_lab | RL PPO SB3 Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 31 | rl_sac_sb3_lab | RL SAC SB3 Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 32 | rl_td3_sb3_lab | RL TD3 SB3 Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 33 | safe | Safe | next_gen | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | N | N | N | - | Без AI exit; Без regime ML; Слабкий entry gate (0.18) |
| 34 | sundial_prob_lab | Sundial Prob Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | Найшвидший (CatBoost only); AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 35 | tcn_benchmark | TCN Benchmark | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | N | N | N | Chronos foundation | Без AI exit; Без regime ML; Слабкий entry gate (0.18) |
| 36 | tcn_live | TCN Live | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 37 | timemoe_scale_lab | Time-MoE Scale Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | N | N | Y | Найшвидший (CatBoost only); RL risk sizing; Chronos foundation | Без AI exit; Без regime ML; Слабкий entry gate (0.18) |
| 38 | tirex_xlstm_lab | TiRex xLSTM Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | Y | N | N | Найшвидший (CatBoost only); AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 39 | transformer_timeseries_lab | Transformer Time-Series Lab | xlstm_chronos_lab | catboost | ~5-20 хв | 0.6 | 0.18 | 15% | - | N | N | N | Chronos foundation | Без AI exit; Без regime ML; Слабкий entry gate (0.18) |

## Група: Mamba-2 SSD

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | frontier_2026_apex | Frontier 2026 Apex | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 8% | 12% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (8%); Profit lock (12%); Жорсткий entry (0.35) | - |
| 2 | mamba2_nexus_tick_intelligence | Nexus Tick Intelligence | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) | - |
| 3 | mamba2_ssd_ccd_lab | Mamba-2 SSD Control Deck | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | N | N | AI Exit management; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) | Без regime ML |
| 4 | mamba2_ssd_hybrid_systems | Hybrid Systems Mamba-2 SSD | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) | - |
| 5 | mamba2_ssd_wsl_lab | Mamba-2 SSD WSL Lab | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | N | N | AI Exit management; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) | Без regime ML |
| 6 | mamba2_super_four_ai | Mamba-2 Super Four AI | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 8% | 12% | N | Y | Y | Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (8%); Profit lock (12%); Жорсткий entry (0.35) | Без AI exit |

## Група: Mamba-3

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | chronos_xlstm_quality_benchmark | Chronos xLSTM Quality Benchmark | xlstm_chronos_lab | slstm, tcn, patchtst | ~30-60 хв | 0.68 | 0.35 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Мульти-архітектурний (3 arch); Жорсткий entry (0.35); Chronos foundation | Без regime ML |
| 2 | mamba3_frontier_research | Mamba-3 Frontier Research | mamba3_lab | slstm, tcn, orderflow_cnn_transformer | ~30-60 хв | 0.68 | 0.35 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing; Мульти-архітектурний (3 arch); Жорсткий entry (0.35); Mamba3 sidecar | Без regime ML |
| 3 | mamba3_gann_cowan_full_research | Mamba-3 Gann/Cowan Full Research | mamba3_lab | slstm, tcn, gru, mamba | ~1.5-2.5 год | 0.68 | 0.35 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing; Tree ensemble; Мульти-архітектурний (4 arch); Жорсткий entry (0.35); Mamba3 sidecar | Без regime ML |
| 4 | mamba3_institutional_clean_retrain | Mamba-3 Institutional Clean Retrain | mamba3_lab | slstm, tcn, gru, mamba, timesnet | ~1.5-2.5 год | 0.68 | 0.35 | 15% | 10% | Y | N | Y | AI Exit management; RL risk sizing; Tree ensemble; Мульти-архітектурний (5 arch); Profit lock (10%); Жорсткий entry (0.35); Mamba3 sidecar | Без regime ML |
| 5 | mamba3_low_latency_control | Mamba-3 Low Latency Control | mamba3_lab | slstm, tcn | ~30-60 хв | 0.68 | 0.35 | 15% | - | N | N | N | Найшвидший (CatBoost only); Жорсткий entry (0.35); Mamba3 sidecar | Без AI exit; Без regime ML |
| 6 | mamba3_quality_production | Mamba-3 Quality Production | mamba3_lab | slstm, tcn, patchtst | ~30-60 хв | 0.68 | 0.35 | 15% | - | Y | N | Y | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Мульти-архітектурний (3 arch); Жорсткий entry (0.35); Mamba3 sidecar | Без regime ML |
| 7 | mamba3_ssm_linux_lab | Mamba-3 SSM Linux Lab | mamba3_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Mamba3 sidecar | - |

## Група: Meta-Labeling / Risk

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | meta_label_guardian_lab | De Prado Meta-Label Guardian | xlstm_chronos_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | N | Y | N | Regime ML filter; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation | Без AI exit |

## Група: Mimo

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | mimo_catboost_baseline | Mimo 1: CatBoost Baseline | current | catboost | ~5-20 хв | 0.68 | 0.35 | 6% | 10% | Y | Y | N | Найшвидший (CatBoost only); AI Exit management; Regime ML filter; Tree ensemble; Низький drawdown (6%); Profit lock (10%); Жорсткий entry (0.35) | - |
| 2 | mimo_gold_trend_balanced | Mimo 9: Gold Trend Balanced | mamba3_lab | slstm, tcn, patchtst | ~30-60 хв | 0.68 | 0.35 | 8% | 8% | N | N | N | Найшвидший (CatBoost only); Мульти-архітектурний (3 arch); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar | Без AI exit; Без regime ML |
| 3 | mimo_mamba3_frontier_research | Mimo 10: Mamba-3 Frontier Research | mamba3_lab | slstm, tcn, orderflow_cnn_transformer | ~30-60 хв | 0.68 | 0.35 | 10% | 8% | N | N | N | Найшвидший (CatBoost only); Мульти-архітектурний (3 arch); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar | Без AI exit; Без regime ML |
| 4 | mimo_mamba3_low_latency | Mimo 2: Mamba-3 Low Latency | mamba3_lab | slstm, tcn | ~30-60 хв | 0.68 | 0.35 | 8% | 8% | N | N | N | Найшвидший (CatBoost only); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar | Без AI exit; Без regime ML |
| 5 | mimo_mamba3_quality_production | Mimo 4: Mamba-3 Quality Production | mamba3_lab | slstm, tcn, patchtst, xlstm, mamba | ~1.5-2.5 год | 0.68 | 0.35 | 10% | 8% | N | N | N | Найшвидший (CatBoost only); Мульти-архітектурний (5 arch); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar | Без AI exit; Без regime ML |
| 6 | mimo_mamba3_ssm_linux | Mimo 3: Mamba-3 SSM Linux | mamba3_lab | slstm, tcn, patchtst | ~30-60 хв | 0.68 | 0.35 | 10% | 8% | N | N | N | Мульти-архітектурний (3 arch); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar | Без AI exit; Без regime ML |
| 7 | mimo_precision_balanced_80 | Mimo 5: Precision Balanced 80 | mamba2_ssd_lab | slstm, tcn, patchtst | ~30-60 хв | 0.72 | 0.4 | 8% | 10% | N | N | N | Найшвидший (CatBoost only); Мульти-архітектурний (3 arch); Низький drawdown (8%); Profit lock (10%); Жорсткий entry (0.4) | Без AI exit; Без regime ML |
| 8 | mimo_renaissance_mamba1 | Mimo 6: Renaissance Mamba-1 | mamba2_ssd_lab | slstm, tcn | ~30-60 хв | 0.68 | 0.35 | 8% | 8% | N | N | N | Найшвидший (CatBoost only); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35) | Без AI exit; Без regime ML |
| 9 | mimo_xlstm_chronos_balanced | Mimo 8: xLSTM Chronos Balanced | xlstm_chronos_lab | xlstm | ~5-20 хв | 0.68 | 0.35 | 8% | 8% | N | N | N | Найшвидший (CatBoost only); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35); Chronos foundation | Без AI exit; Без regime ML |
| 10 | mimo_xlstm_chronos_safe | Mimo 7: xLSTM Chronos Safe | xlstm_chronos_lab | xlstm | ~5-20 хв | 0.68 | 0.35 | 8% | 8% | N | N | N | Найшвидший (CatBoost only); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35); Chronos foundation | Без AI exit; Без regime ML |

## Група: Multi-Agent

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | mamba2_ssd_multi_agent | Multi-Agent Mamba-2 SSD | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) | - |

## Група: Precision / Sniper

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | precision_balanced_80_lab | Precision Balanced 80 | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 8% | 12% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (8%); Profit lock (12%); Жорсткий entry (0.35) | - |
| 2 | precision_sniper_85_lab | Precision Sniper 85 | mamba2_ssd_lab | slstm,tcn,patchtst | ~5-20 хв | 0.68 | 0.35 | 6% | 10% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (6%); Profit lock (10%); Жорсткий entry (0.35) | - |
| 3 | precision_ultra_92_lab | Precision Ultra 92 | mamba2_ssd_lab | slstm,tcn,patchtst,tft | ~5-20 хв | 0.68 | 0.35 | 4% | 8% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (4%); Profit lock (8%); Жорсткий entry (0.35) | - |

## Група: Quality Benchmarks

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | catboost_quality_control | CatBoost Quality Control | current | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | - | Y | N | N | Найшвидший (CatBoost only); AI Exit management; Tree ensemble; Жорсткий entry (0.35) | Без regime ML |

## Група: Renaissance / Anomaly

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | renaissance_mamba_style | Renaissance Mamba-2 SSD Lab | mamba2_ssd_lab | slstm,tcn,mamba | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | N | Y | Y | Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) | Без AI exit |

## Група: State Space + RL

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | mamba2_ssd_state_space_rl | State Space + RL Systems | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) | - |

## Група: Transformer / TCN

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | timesnet_market_ai_lab | TimesNet Market AI Lab | xlstm_chronos_lab | slstm, tft | ~30-60 хв | 0.6 | 0.18 | 15% | - | Y | N | N | AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |

## Група: World Models

| # | Key | Назва | Family | Архітектури | Час | ML Threshold | Entry Threshold | MaxDD | Profit Lock | AI Exit | Regime | RL Risk | Сильні сторони | Слабкі сторони |
|:-:|-----|-------|--------|-------------|-----|:------------:|:---------------:|:-----:|:-----------:|:-------:|:------:|:-------:|----------------|----------------|
| 1 | dreamerv3_world_model_lab | DreamerV3 World Model Lab | xlstm_chronos_lab | slstm, timesnet | ~30-60 хв | 0.6 | 0.18 | 15% | - | Y | N | Y | AI Exit management; RL risk sizing; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |
| 2 | mamba2_ssd_world_models | World Models Mamba-2 SSD | mamba2_ssd_lab | catboost | ~5-20 хв | 0.68 | 0.35 | 15% | 10% | Y | Y | Y | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) | - |
| 3 | muzero_roadmap_lab | MuZero Roadmap Lab | xlstm_chronos_lab | slstm, timesnet | ~30-60 хв | 0.6 | 0.18 | 15% | - | Y | N | N | AI Exit management; Chronos foundation | Без regime ML; Слабкий entry gate (0.18) |

## Підсумкова таблиця (всі сценарії)

| # | Key | Назва | Архітектури | Час | MaxDD | Сильні сторони |
|:-:|-----|-------|:-----------:|:---:|:-----:|----------------|
| 1 | adaptive_ai_scalping_2026 | Adaptive AI Scalping 2026 | 1 | ~5-20 хв | 15% | AI Exit management; RL risk sizing; Tree ensemble; Chronos foundation |
| 2 | ai_scalper_lab | AI Scalper Lab | 1 | ~5-20 хв | 15% | AI Exit management; RL risk sizing; Tree ensemble; Chronos foundation |
| 3 | balanced | Balanced | 1 | ~5-20 хв | 15% | Tree ensemble |
| 4 | chronos2_balanced | Chronos-2 Balanced | 1 | ~5-20 хв | 15% | AI Exit management; RL risk sizing; Chronos foundation |
| 5 | chronos2_btc_lab | Chronos-2 BTC Lab | 1 | ~5-20 хв | 15% | AI Exit management; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation |
| 6 | chronos2_research | Chronos-2 Research | 1 | ~5-20 хв | 15% | AI Exit management; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation |
| 7 | chronos2_safe | Chronos-2 Safe | 1 | ~5-20 хв | 15% | AI Exit management; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation |
| 8 | chronos2_scalper_context | Chronos-2 Scalper Context | 1 | ~5-20 хв | 15% | AI Exit management; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation |
| 9 | chronos_balanced | Chronos Balanced | 1 | ~5-20 хв | 15% | AI Exit management; RL risk sizing |
| 10 | chronos_safe | Chronos Safe | 1 | ~5-20 хв | 15% | AI Exit management |
| 11 | chronosx_covariate_lab | ChronosX Covariate Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation |
| 12 | current_safe | Current Safe | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only) |
| 13 | fincast_finance_lab | FinCast Finance Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation |
| 14 | hybrid_quant_smc_lab | Hybrid AI Quant SMC | 2 | ~30-60 хв | 15% | AI Exit management; RL risk sizing; Tree ensemble |
| 15 | institutional_feature_edge_lab | Institutional Feature Edge Lab | 1 | ~5-20 хв | 15% | AI Exit management; Chronos foundation |
| 16 | kronos_finance_lab | Kronos Finance Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation |
| 17 | microservice_alpha | Microservice Alpha | 1 | ~5-20 хв | 15% | AI Exit management; RL risk sizing; Chronos foundation |
| 18 | moirai_moe_prob_lab | MOIRAI-MoE Prob Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation |
| 19 | news_sentiment_alpha | News Sentiment Alpha | 1 | ~5-20 хв | 15% | AI Exit management; Chronos foundation |
| 20 | orderflow_tick_ai_lab | Order Flow Tick AI Lab | 1 | ~5-20 хв | 15% | AI Exit management; Chronos foundation |
| 21 | patchtst_tft_live | PatchTST TFT Live | 1 | ~5-20 хв | 15% | AI Exit management; Chronos foundation |
| 22 | regime_bayesian_switching_lab | Regime Bayesian Switching Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; Chronos foundation |
| 23 | regime_gmm_lab | Regime GMM Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; Chronos foundation |
| 24 | regime_hdbscan_lab | Regime HDBSCAN Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; Chronos foundation |
| 25 | regime_hmm_lab | Regime HMM Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; Chronos foundation |
| 26 | renaissance_lab | Renaissance Lab | 1 | ~5-20 хв | 15% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Chronos foundation |
| 27 | renaissance_mamba1_lab | Renaissance Mamba-1 Lab | 1 | ~5-20 хв | 15% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Жорсткий entry (0.35); Chronos foundation |
| 28 | research | Research | 1 | ~5-20 хв | 15% | - |
| 29 | rl_dreamerv3_rllib_lab | RL DreamerV3 RLlib Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation |
| 30 | rl_ppo_sb3_lab | RL PPO SB3 Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation |
| 31 | rl_sac_sb3_lab | RL SAC SB3 Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation |
| 32 | rl_td3_sb3_lab | RL TD3 SB3 Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Chronos foundation |
| 33 | safe | Safe | 1 | ~5-20 хв | 15% | - |
| 34 | sundial_prob_lab | Sundial Prob Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; Chronos foundation |
| 35 | tcn_benchmark | TCN Benchmark | 1 | ~5-20 хв | 15% | Chronos foundation |
| 36 | tcn_live | TCN Live | 1 | ~5-20 хв | 15% | AI Exit management; Chronos foundation |
| 37 | timemoe_scale_lab | Time-MoE Scale Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); RL risk sizing; Chronos foundation |
| 38 | tirex_xlstm_lab | TiRex xLSTM Lab | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; Chronos foundation |
| 39 | transformer_timeseries_lab | Transformer Time-Series Lab | 1 | ~5-20 хв | 15% | Chronos foundation |
| 40 | frontier_2026_apex | Frontier 2026 Apex | 1 | ~5-20 хв | 8% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (8%); Profit lock (12%); Жорсткий entry (0.35) |
| 41 | mamba2_nexus_tick_intelligence | Nexus Tick Intelligence | 1 | ~5-20 хв | 15% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) |
| 42 | mamba2_ssd_ccd_lab | Mamba-2 SSD Control Deck | 1 | ~5-20 хв | 15% | AI Exit management; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) |
| 43 | mamba2_ssd_hybrid_systems | Hybrid Systems Mamba-2 SSD | 1 | ~5-20 хв | 15% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) |
| 44 | mamba2_ssd_wsl_lab | Mamba-2 SSD WSL Lab | 1 | ~5-20 хв | 15% | AI Exit management; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) |
| 45 | mamba2_super_four_ai | Mamba-2 Super Four AI | 1 | ~5-20 хв | 8% | Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (8%); Profit lock (12%); Жорсткий entry (0.35) |
| 46 | chronos_xlstm_quality_benchmark | Chronos xLSTM Quality Benchmark | 3 | ~30-60 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Мульти-архітектурний (3 arch); Жорсткий entry (0.35); Chronos foundation |
| 47 | mamba3_frontier_research | Mamba-3 Frontier Research | 3 | ~30-60 хв | 15% | AI Exit management; RL risk sizing; Мульти-архітектурний (3 arch); Жорсткий entry (0.35); Mamba3 sidecar |
| 48 | mamba3_gann_cowan_full_research | Mamba-3 Gann/Cowan Full Research | 4 | ~1.5-2.5 год | 15% | AI Exit management; RL risk sizing; Tree ensemble; Мульти-архітектурний (4 arch); Жорсткий entry (0.35); Mamba3 sidecar |
| 49 | mamba3_institutional_clean_retrain | Mamba-3 Institutional Clean Retrain | 5 | ~1.5-2.5 год | 15% | AI Exit management; RL risk sizing; Tree ensemble; Мульти-архітектурний (5 arch); Profit lock (10%); Жорсткий entry (0.35); Mamba3 sidecar |
| 50 | mamba3_low_latency_control | Mamba-3 Low Latency Control | 2 | ~30-60 хв | 15% | Найшвидший (CatBoost only); Жорсткий entry (0.35); Mamba3 sidecar |
| 51 | mamba3_quality_production | Mamba-3 Quality Production | 3 | ~30-60 хв | 15% | Найшвидший (CatBoost only); AI Exit management; RL risk sizing; Мульти-архітектурний (3 arch); Жорсткий entry (0.35); Mamba3 sidecar |
| 52 | mamba3_ssm_linux_lab | Mamba-3 SSM Linux Lab | 1 | ~5-20 хв | 15% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Mamba3 sidecar |
| 53 | meta_label_guardian_lab | De Prado Meta-Label Guardian | 1 | ~5-20 хв | 15% | Regime ML filter; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35); Chronos foundation |
| 54 | mimo_catboost_baseline | Mimo 1: CatBoost Baseline | 1 | ~5-20 хв | 6% | Найшвидший (CatBoost only); AI Exit management; Regime ML filter; Tree ensemble; Низький drawdown (6%); Profit lock (10%); Жорсткий entry (0.35) |
| 55 | mimo_gold_trend_balanced | Mimo 9: Gold Trend Balanced | 3 | ~30-60 хв | 8% | Найшвидший (CatBoost only); Мульти-архітектурний (3 arch); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar |
| 56 | mimo_mamba3_frontier_research | Mimo 10: Mamba-3 Frontier Research | 3 | ~30-60 хв | 10% | Найшвидший (CatBoost only); Мульти-архітектурний (3 arch); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar |
| 57 | mimo_mamba3_low_latency | Mimo 2: Mamba-3 Low Latency | 2 | ~30-60 хв | 8% | Найшвидший (CatBoost only); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar |
| 58 | mimo_mamba3_quality_production | Mimo 4: Mamba-3 Quality Production | 5 | ~1.5-2.5 год | 10% | Найшвидший (CatBoost only); Мульти-архітектурний (5 arch); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar |
| 59 | mimo_mamba3_ssm_linux | Mimo 3: Mamba-3 SSM Linux | 3 | ~30-60 хв | 10% | Мульти-архітектурний (3 arch); Profit lock (8%); Жорсткий entry (0.35); Mamba3 sidecar |
| 60 | mimo_precision_balanced_80 | Mimo 5: Precision Balanced 80 | 3 | ~30-60 хв | 8% | Найшвидший (CatBoost only); Мульти-архітектурний (3 arch); Низький drawdown (8%); Profit lock (10%); Жорсткий entry (0.4) |
| 61 | mimo_renaissance_mamba1 | Mimo 6: Renaissance Mamba-1 | 2 | ~30-60 хв | 8% | Найшвидший (CatBoost only); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35) |
| 62 | mimo_xlstm_chronos_balanced | Mimo 8: xLSTM Chronos Balanced | 1 | ~5-20 хв | 8% | Найшвидший (CatBoost only); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35); Chronos foundation |
| 63 | mimo_xlstm_chronos_safe | Mimo 7: xLSTM Chronos Safe | 1 | ~5-20 хв | 8% | Найшвидший (CatBoost only); Низький drawdown (8%); Profit lock (8%); Жорсткий entry (0.35); Chronos foundation |
| 64 | mamba2_ssd_multi_agent | Multi-Agent Mamba-2 SSD | 1 | ~5-20 хв | 15% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) |
| 65 | precision_balanced_80_lab | Precision Balanced 80 | 1 | ~5-20 хв | 8% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (8%); Profit lock (12%); Жорсткий entry (0.35) |
| 66 | precision_sniper_85_lab | Precision Sniper 85 | 1 | ~5-20 хв | 6% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (6%); Profit lock (10%); Жорсткий entry (0.35) |
| 67 | precision_ultra_92_lab | Precision Ultra 92 | 1 | ~5-20 хв | 4% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Низький drawdown (4%); Profit lock (8%); Жорсткий entry (0.35) |
| 68 | catboost_quality_control | CatBoost Quality Control | 1 | ~5-20 хв | 15% | Найшвидший (CatBoost only); AI Exit management; Tree ensemble; Жорсткий entry (0.35) |
| 69 | renaissance_mamba_style | Renaissance Mamba-2 SSD Lab | 1 | ~5-20 хв | 15% | Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) |
| 70 | mamba2_ssd_state_space_rl | State Space + RL Systems | 1 | ~5-20 хв | 15% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) |
| 71 | timesnet_market_ai_lab | TimesNet Market AI Lab | 2 | ~30-60 хв | 15% | AI Exit management; Chronos foundation |
| 72 | dreamerv3_world_model_lab | DreamerV3 World Model Lab | 2 | ~30-60 хв | 15% | AI Exit management; RL risk sizing; Chronos foundation |
| 73 | mamba2_ssd_world_models | World Models Mamba-2 SSD | 1 | ~5-20 хв | 15% | AI Exit management; Regime ML filter; RL risk sizing; Tree ensemble; Profit lock (10%); Жорсткий entry (0.35) |
| 74 | muzero_roadmap_lab | MuZero Roadmap Lab | 2 | ~30-60 хв | 15% | AI Exit management; Chronos foundation |

## Рекомендації

### Для початківців
1. `mimo_catboost_baseline` — baseline за 5 хв
2. `mimo_xlstm_chronos_safe` — консервативний за 20 хв
3. `mimo_mamba3_low_latency` — lean deep за 30 хв

### Для продвинутих
1. `mimo_mamba3_ssm_linux` — повний Mamba3 за 1 год
2. `mimo_precision_balanced_80` — precision за 1.5 год
3. `mimo_mamba3_quality_production` — quality за 2 год

### Для research
1. `mimo_mamba3_frontier_research` — максимальний стек за 8+ год
2. `renaissance_mamba_style` — anomaly-based
3. `hybrid_quant_smc_lab` — institutional SMC
