# HATS-2025 architecture document: practical notes for AI Quant Platform

Source: `D:/Trading/ML/04_Knowledge_Base/Архітектура Сучасного Алгоритмічного Трейдингу.docx`.

The document describes a hybrid algorithmic trading architecture: data pipeline, feature engineering, ensemble ML, time-series deep learning, RL, meta-model arbitration, risk filtering, walk-forward validation and MT5 execution. It is conceptually very close to what AI Quant Platform has become.

The important conclusion: this document is not a reason to add another large stack blindly. It is a checklist for making the existing bot more disciplined, measurable and production-safe.

## 1. What the document gets right

### 1.1. Data pipeline is the foundation

The document correctly says that trading ML mostly succeeds or fails at the data level.

Useful for our bot:

- keep offline MT5 snapshots for training;
- reuse one downloaded dataset across queued training runs;
- save exact data manifests for every model;
- show in Training Monitor whether data was downloaded and cached;
- prevent hidden internet/MT5 dependency after `Offline Snapshot Ready`.

Current status:

- already mostly implemented through training manifests and offline snapshots;
- should be monitored more clearly in Auto Trainer and Training Monitor.

### 1.2. Stationarity and return-based features matter

The document recommends log returns and fractional differentiation.

Current status:

- `fracdiff_close` already exists in the feature pipeline;
- return/log-return features already exist;
- this aligns well with De Prado and the LSTM intraday paper.

Practical upgrade:

- show `stationarity features used: yes/no` in Model Details;
- add Researcher diagnostics for whether `fracdiff_close` improves or hurts each scenario.

### 1.3. Triple Barrier and meta-labeling are core

The document correctly points to Triple Barrier Method as better than fixed horizon labeling.

Current status:

- triple barrier and meta-labeling are already part of the bot;
- `meta_label_guardian_lab` is the right scenario for this concept.

Practical upgrade:

- show label distribution in Training Monitor;
- show success rate by barrier type:
  - TP first;
  - SL first;
  - time barrier;
  - no-trade/pass.

### 1.4. HMM/regime filters are useful

The document uses HMM as a market-regime switch.

Current status:

- we already have `regime_hmm_lab`, `regime_gmm_lab`, `regime_bayesian_switching_lab`;
- config already has `unsupervised_regime_method`;
- Hurst features are present.

Practical upgrade:

- show `current regime`, `regime confidence`, and `PnL by regime` in Model Details and Backtest Details;
- do not let regime detection silently filter trades without explaining it.

### 1.5. Ensemble/stacking is the right high-level architecture

The document suggests separate models for different jobs, then a meta-model/arbiter.

Current status:

- CatBoost meta-model;
- XGBoost Director;
- RandomForest/XGBoost tree ensemble;
- xLSTM/TCN/PatchTST/TFT/TimesNet/Mamba-style/Mamba-2 paths;
- scenario/layer presets.

Practical upgrade:

- make the `Arbiter` concept explicit in UI:
  - Generator score;
  - Regime decision;
  - Meta-label approval;
  - Risk approval;
  - Final action.

This would make the bot much easier to trust.

### 1.6. Walk-forward, purging and embargo are mandatory

The document correctly warns that most backtests lie because of leakage.

Current status:

- `datasets/splits/purged_walk_forward.py` exists;
- config includes `walk_forward_splits` and `embargo_bars`;
- backtester has walk-forward support.

Practical upgrade:

- show walk-forward status in every model:
  - splits;
  - embargo bars;
  - average split performance;
  - worst split performance;
  - stability verdict.

## 2. What is already implemented or partially implemented

### 2.1. Present in the bot

- MT5 execution terminal;
- Python backtest;
- MT5 tester integration;
- vectorbt and backtrader paths;
- CatBoost/XGBoost/RandomForest;
- xLSTM, TCN, PatchTST, TFT, TimesNet;
- Mamba-style and real Mamba-2 SSD bridge;
- FinBERT/sentiment hooks;
- HMM/GMM/Bayesian-switching scenario concepts;
- fractional differentiation;
- Hurst/statistical features;
- Gann/LOV-inspired research features;
- portfolio volatility parity layer;
- Kelly sizing toggle;
- purged walk-forward and embargo;
- Research Supervisor;
- Auto Trainer / queued training.

### 2.2. Partially present but should be made clearer

- VaR / risk-at-loss style reporting;
- Sortino and Calmar metrics;
- wavelet/SSA/EMD as safe research-only diagnostics;
- meta-model arbiter as a visible decision chain;
- feature-noise audit;
- baseline comparison;
- portfolio/cross-asset graph logic;
- RL as safe simulator-first layer, not direct live authority.

## 3. What is interesting enough to add

### 3.1. Sortino and Calmar beside Sharpe

The document recommends looking beyond accuracy and using risk-adjusted metrics.

We already added Sharpe, but should add:

- `Sortino Ratio`: like Sharpe, but penalizes downside volatility more directly;
- `Calmar Ratio`: return divided by max drawdown;
- `Expectancy`: average expected profit per trade.

Where:

- Backtest table;
- Leaderboard;
- Backtest Details;
- AI Top 10 model ranking.

Priority: high.

### 3.2. Explicit Arbiter / Decision Chain

The document's most useful architecture idea is the cascade:

1. Generators produce probability.
2. Meta-model/arbitrator checks context.
3. Risk filter approves or blocks.

In our bot, this should be visible as:

- `Generator`: CatBoost/XGBoost/sequence/Mamba score;
- `Regime`: HMM/GMM/Hurst context;
- `Meta-label`: take/skip approval;
- `Risk`: drawdown/spread/market hours/AI Exit/portfolio/Kelly;
- `Final`: BUY/SELL/HOLD/PASS.

Where:

- Backtest Details dialog;
- Live signal panel;
- Log tab;
- Model Health.

Priority: very high.

### 3.3. Feature-noise audit

The document recommends many feature types, but our experience shows that too many features can reduce robustness.

Add Researcher action:

- compare scenario with full features vs scenario profile vs minimal stable features;
- report PnL, win rate, drawdown, trades, training time and feature count;
- mark features as:
  - useful;
  - neutral;
  - harmful;
  - insufficient data.

Priority: high.

### 3.4. VaR-style risk view

The document suggests VaR. We do not need heavy institutional VaR at first. A practical lightweight version is enough:

- rolling worst expected loss over recent trades;
- percentile loss at 95% / 99%;
- "risk pressure" badge in live/backtest;
- VaR-like maximum one-trade loss estimate based on ATR/spread/slippage.

Priority: medium-high.

### 3.5. Wavelet denoising only as research mode

The document recommends wavelets instead of moving averages.

Important: do not add wavelet-denoised prices as global live input immediately.

Safe path:

- add `wavelet_denoise_research` feature group;
- train only separate scenario variants;
- compare walk-forward stability;
- only keep if it improves MT5/Python parity and does not reduce trade count too much.

Priority: medium.

### 3.6. Cross-asset graph / GNN direction later

The document mentions graph-style market relationships.

For our bot, the immediate version should not be a full GNN. It should be:

- rolling correlation;
- partial correlation / inverse covariance later;
- simple cross-asset confirmation:
  - XAUUSD vs DXY / US10Y;
  - BTC vs NASDAQ / DXY;
  - EURUSD vs DXY.

Priority: medium.

### 3.7. RL should stay constrained

The document's RL recommendation is directionally right, but risky.

Safe use:

- RL proposes:
  - risk fraction;
  - trail/partial close;
  - reduce/skip;
  - execution style.

Do not let RL directly override all risk gates.

Priority: medium, only after stable simulator/backtest validation.

## 4. What not to add blindly

### 4.1. Freqtrade / Qlib as core replacements

Freqtrade and Qlib are good external frameworks, but they should not replace our MT5 platform.

Use them only as:

- research inspiration;
- optional experiment adapters;
- benchmark references.

Reason:

- our platform is MT5/Python/GUI/model-registry specific;
- replacing the core would create fragmentation.

### 4.2. yfinance / ccxt as main data sources

For our live trading, broker/MT5 data is the source of truth.

External data can be used for:

- macro/cross-asset confirmation;
- DXY/indices/crypto external feed;
- research.

But not as the primary execution dataset for MT5 backtests.

### 4.3. StrategyQuant-style strategy generation

Genetic strategy builders can create many curve-fitted systems.

For us:

- do not integrate this as a core engine;
- use Researcher/AutoBacktest instead;
- require walk-forward + MT5 parity + out-of-sample proof.

### 4.4. Full GNN / heavy RL before decision transparency

The bot currently needs more clarity and diagnostics before adding more deep complexity.

First:

- skipped-signal report;
- arbiter chain;
- feature audit;
- Sortino/Calmar/Expectancy;
- regime PnL.

Then:

- graph models;
- RL expansion;
- wavelet research;
- heavier portfolio models.

## 5. Scenario mapping

### 5.1. `meta_label_guardian_lab`

Add:

- arbiter chain;
- label distribution;
- TP/SL/time barrier success;
- pass-zone diagnostics.

Do not add:

- heavy wavelets/GNN/RL by default.

### 5.2. `renaissance_mamba_style`

Add:

- regime PnL;
- anomaly/wavelet research variant;
- HMM/GMM confidence;
- feature-noise audit.

Do not add:

- live wavelet forecast without walk-forward proof.

### 5.3. `mamba2_nexus_tick_intelligence`

Add:

- cross-asset confirmation;
- order-flow/risk arbiter visibility;
- Sortino/Calmar/Expectancy;
- Mamba Blend impact report.

Do not add:

- RL direct live authority before simulator proof.

### 5.4. `mamba2_ssd_hybrid_systems`

Add:

- explicit "Generator -> Mamba-2 -> xLSTM -> Attention -> Risk -> MT5" trace;
- sidecar latency and device report;
- Mamba-2 contribution score.

Do not add:

- too many classic indicators.

### 5.5. `chronos_balanced`

Add:

- baseline comparison;
- clean risk metrics;
- stable live-safe feature set.

Do not add:

- heavy research features by default.

### 5.6. `hybrid_quant_smc_lab`

Add:

- SMC feature importance;
- cross-asset graph confirmation;
- regime performance;
- skipped-signal report.

## 6. Recommended implementation order

1. Backtest/Live `Decision Chain` report: Generator -> Regime -> Meta-label -> Risk -> Final.
2. Add Sortino, Calmar and Expectancy to Backtest/Leaderboard/AI Top 10.
3. Add skipped-signal breakdown: BUY candidates, SELL candidates, PASS, risk-blocked, regime-blocked, AI Exit blocked.
4. Add feature-noise audit in Researcher.
5. Add regime PnL report by HMM/GMM/Hurst state.
6. Add lightweight VaR-style risk pressure.
7. Add wavelet-denoise as research-only feature stack.
8. Add cross-asset graph confirmation.
9. Expand constrained RL only after simulator proof.

## 7. Final assessment

The document is useful as an architecture checklist. It confirms that our bot is already on the right track:

- MT5 execution;
- Python models;
- ensemble stack;
- sequence/deep models;
- Mamba-2 SSD bridge;
- meta-labeling;
- regime detection;
- portfolio risk;
- purged walk-forward;
- Research Supervisor.

The best next step is not to add more names. It is to make the existing architecture visible and measurable:

- why a signal was generated;
- why it was allowed or blocked;
- which model/layer contributed;
- which regime it happened in;
- what risk-adjusted result it produced.

If we do that, the bot becomes less of a black box and more like a real quant research platform.
