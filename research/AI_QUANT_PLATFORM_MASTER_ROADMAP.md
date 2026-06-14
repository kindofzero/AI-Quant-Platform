# AI Quant Platform: master roadmap after De Prado, Smolyakov, LSTM Intraday and HATS-2025 review

This roadmap combines the practical conclusions from:

- `DE_PRADO_HIGH_LEVEL_CODE_NOTES.md`
- `SMOLYAKOV_ML_2026_BOT_NOTES.md`
- `FULLTEXT01_LSTM_INTRADAY_BOT_NOTES.md`
- `HATS_2025_ARCHITECTURE_BOT_NOTES.md`

The goal is not to add more impressive model names. The goal is to make the platform more scientific, explainable, stable and profitable under real MT5 conditions.

## 1. Core principle

The platform should evolve from "many models and many options" into a controlled quant research and execution system:

1. Data is clean and reproducible.
2. Labels are financially meaningful.
3. Validation prevents leakage.
4. Models are compared against baselines.
5. Every decision is explainable.
6. Risk gates are visible.
7. Backtests are realistic.
8. Researcher proposes improvements from evidence, not guesses.
9. Live trading uses only models that passed frozen-model validation.

## 2. Level 1 roadmap: data and dataset integrity

### 2.1. Offline-first MT5 data snapshots

Problem:

- Training and backtests can fail when MT5 history is not downloaded.
- Auto Trainer can fail after the first queued run if data is missing or MT5 rejects the symbol/range.

Roadmap:

1. Before any training queue starts, download all required OHLCV/tick/M1 data once.
2. Save a shared `offline snapshot manifest`.
3. Reuse the same local snapshot for all queued scenarios.
4. Show `Offline Snapshot Ready` in Training Monitor.
5. If data is missing, stop before training and show exact missing symbol/timeframe/date range.

Priority: critical.

Expected effect:

- Auto Trainer can run overnight without internet after snapshot is ready.
- Fewer failed runs from `Cannot fetch rates range`.

### 2.2. Dataset manifest as model contract

Every trained model should store:

- symbol;
- timeframe;
- training period;
- validation period;
- feature set hash;
- label method;
- scaler method;
- MT5 data source;
- scenario;
- stack family;
- runtime;
- model id.

Priority: critical.

Expected effect:

- We can always know exactly what a model was trained on.
- Model export/import becomes safer.

### 2.3. Split before scaling

Rule:

- Train/validation/test split must happen before fitting scalers.

Roadmap:

1. Add `scaler_fitted_on_train_only: yes/no` to model metadata.
2. Add leakage warning in Model Details if missing.
3. Make this a hard requirement for new serious models.

Priority: critical.

Source logic:

- LSTM intraday paper and De Prado both support strict separation to avoid look-ahead bias.

## 3. Level 2 roadmap: labels and targets

### 3.1. Direction/return labels instead of raw price

Roadmap:

1. Prefer `future_return`, `direction`, `triple_barrier`, and `meta_label` targets.
2. Avoid training main classifiers on raw price level.
3. Show `target_type` in Model Details.

Priority: high.

Best scenarios:

- `meta_label_guardian_lab`
- `precision_balanced_80`
- `mamba2_nexus_tick_intelligence`
- `renaissance_mamba_style`

### 3.2. Triple Barrier as default serious labeling

Roadmap:

1. Triple Barrier remains the main professional label method.
2. Add detailed barrier diagnostics:
   - TP first;
   - SL first;
   - time barrier;
   - no-trade/pass;
   - class balance.
3. Show these in Training Monitor and Model Details.

Priority: critical.

Source logic:

- De Prado: event-driven labels and triple barrier are better than naive fixed horizon.
- HATS: confirms Triple Barrier as a professional labeling block.

### 3.3. Meta-labeling as Trader B

Roadmap:

1. Primary model proposes BUY/SELL.
2. Meta-label model decides if the trade is worth taking.
3. Risk layer decides size or blocks.
4. Backtest/Live Details must show this chain.

Priority: critical.

Best scenario:

- `meta_label_guardian_lab`

## 4. Level 3 roadmap: validation and anti-overfitting

### 4.1. Purged walk-forward validation

Roadmap:

1. Continue using purged walk-forward and embargo.
2. Show walk-forward metrics per model:
   - split count;
   - embargo bars;
   - average PnL;
   - worst split PnL;
   - win rate by split;
   - drawdown by split;
   - stability verdict.

Priority: critical.

### 4.2. CPCV and Deflated Sharpe later

Roadmap:

1. Add Combinatorial Purged Cross Validation for research-grade models.
2. Add Probabilistic Sharpe and Deflated Sharpe to Researcher reports.
3. Use these for model ranking, not necessarily for every lightweight backtest.

Priority: medium-high.

Source logic:

- De Prado: standard backtests overstate performance; Deflated Sharpe helps punish multiple testing.

### 4.3. Baseline comparison pack

Every new model should be compared against:

- naive previous-bar direction;
- simple momentum;
- MA/ATR baseline;
- old active model;
- current stable model;
- optional ARIMA-like baseline.

Priority: high.

Expected effect:

- Prevents "complex model that is worse than simple baseline".

## 5. Level 4 roadmap: feature engineering discipline

### 5.1. Scenario-specific feature profiles

Rule:

- No global "enable everything".

Roadmap:

1. Keep feature profiles per scenario.
2. Show which feature groups were used by each model.
3. Add missing/disabled feature list in Model Details.
4. Add feature group count and feature hash to model registry.

Priority: high.

### 5.2. Feature-noise audit

Researcher should test:

- full features;
- scenario profile;
- minimal returns-only profile;
- profile without each major feature group.

Report:

- PnL;
- win rate;
- drawdown;
- trades;
- training time;
- feature count;
- verdict: useful/neutral/harmful.

Priority: high.

Source logic:

- LSTM intraday paper: more technical indicators did not always improve the model.
- Smolyakov: dimensionality reduction/diagnostics are useful.
- HATS: feature engineering is powerful, but must be controlled.

### 5.3. High-value feature groups

Keep and evaluate:

- log returns;
- fractional differentiation;
- ATR/volatility;
- Hurst;
- regime state;
- session context;
- spread/tick age;
- order-flow imbalance;
- SMC/liquidity/FVG;
- Kalman trend/noise;
- relative strength/cross-asset;
- sentiment when data exists.

Priority: high.

### 5.4. Research-only feature groups

Use only with walk-forward proof:

- wavelet denoising;
- SSA/EMD spectral cycles;
- Gann/planetary/geometric features;
- heavy anomaly features;
- cross-asset graph expansion.

Priority: medium.

## 6. Level 5 roadmap: model architecture

### 6.1. Current stable stack

Core production candidates:

- CatBoost meta-model;
- XGBoost/RandomForest ensemble;
- xLSTM;
- TCN;
- PatchTST/TFT/TimesNet where useful;
- Mamba-2 SSD only when the WSL bridge and sidecar proof are active.

Priority: maintain and stabilize.

### 6.2. Do not add plain LSTM as a headline feature

Reason:

- The LSTM intraday paper is useful, but our stack already has stronger sequence models.

Use LSTM only as:

- baseline;
- component in xLSTM/sequence stack;
- comparison model.

Priority: low.

### 6.3. Mamba-2 SSD path

Roadmap:

1. Keep Mamba-2 SSD scenarios separate from Mamba-style legacy/NGSE.
2. Always show:
   - bridge status;
   - device;
   - CUDA/CPU;
   - sidecar contribution;
   - Blend;
   - runtime latency.
3. Backtest and live details must show whether Mamba-2 SSD was actually used.

Priority: critical for Mamba-2 scenarios.

### 6.4. Transformer / attention path

Use for:

- multi-timeframe context;
- cross-market reasoning;
- long context;
- variable selection.

Avoid:

- enabling heavy transformers by default in live-safe scenarios.

Priority: medium-high.

### 6.5. RL path

Safe role:

- position sizing;
- trail/partial close;
- risk adjustment;
- skip/reduce decision;
- execution style.

Unsafe role:

- direct uncontrolled live entry/exit override.

Roadmap:

1. Keep RL behind risk constraints.
2. Train in simulator/backtest first.
3. Show RL recommendation separately from final decision.

Priority: medium.

## 7. Level 6 roadmap: decision chain and explainability

### 7.1. Decision Chain report

Every backtest and live signal should show:

1. Generator score.
2. Sequence/deep model score.
3. Regime state.
4. Meta-label approval.
5. AI Exit opinion.
6. Risk gate.
7. Spread/session/market-hours filter.
8. Final action: BUY/SELL/HOLD/PASS.

Priority: critical.

Expected effect:

- We stop guessing why the bot opened or skipped a trade.

### 7.2. Skipped Signals Report

Show:

- BUY candidates;
- SELL candidates;
- HOLD/PASS;
- skipped low confidence;
- skipped by AI Exit;
- skipped by strict risk;
- skipped by market hours;
- skipped by spread;
- skipped by regime;
- skipped by no-new-bar.

Priority: critical.

Source logic:

- LSTM intraday paper's long/short/pass framing.
- Our recurring issue: backtests with few or zero trades need explanation.

### 7.3. Model contribution report

For ensemble decisions, show:

- CatBoost score;
- XGBoost Director score;
- sequence score;
- Mamba/Mamba-2 score;
- regime score;
- final weighted score.

Priority: high.

## 8. Level 7 roadmap: risk engine

### 8.1. Risk metrics expansion

Add beside Sharpe:

- Sortino;
- Calmar;
- expectancy;
- average win/loss;
- risk-adjusted monthly profit;
- trade frequency per month.

Priority: high.

### 8.2. Lightweight VaR-style risk pressure

Roadmap:

1. Add rolling 95% and 99% loss percentile.
2. Add current ATR/spread/slippage risk pressure.
3. Show risk color:
   - green: normal;
   - yellow: elevated;
   - red: danger.

Priority: medium-high.

### 8.3. Kelly sizing only as constrained helper

Roadmap:

1. Use Half-Kelly or fractional Kelly only.
2. Cap by max risk%.
3. Never let Kelly override drawdown/risk gates.

Priority: medium.

### 8.4. Portfolio and cross-asset risk

Roadmap:

1. Track correlation between active symbols.
2. Add cross-asset confirmation for XAUUSD/BTC/EURUSD.
3. Later add inverse covariance / graph layer.

Priority: medium.

## 9. Level 8 roadmap: backtesting and leaderboard

### 9.1. Backtest realism ladder

Backtests should be tagged by realism:

1. `Python proxy`: fast, useful for search.
2. `M1/tick replay`: more realistic.
3. `MT5 tester`: broker-specific, most trusted.
4. `Forward paper/live`: final proof.

Priority: high.

### 9.2. Python vs MT5 parity

Roadmap:

1. Show parity difference:
   - trades;
   - PnL;
   - win rate;
   - drawdown;
   - signal count.
2. Penalize leaderboard score when Python and MT5 disagree too much.

Priority: high.

### 9.3. Leaderboard ranking

Ranking should use:

- monthly profit;
- win rate;
- profit factor;
- drawdown;
- Sharpe/Sortino/Calmar;
- trades/month;
- MT5/Python parity;
- model age;
- forward result if available.

Priority: high.

## 10. Level 9 roadmap: Researcher / AutoScientist

### 10.1. Evidence-driven proposals

Researcher should generate proposals from:

- failed backtests;
- top model patterns;
- feature importance drift;
- regime underperformance;
- skipped signal stats;
- Python/MT5 mismatch;
- drawdown clusters;
- model training warnings.

Priority: high.

### 10.2. Active learning queue

Researcher should identify:

- uncertain predictions;
- high-confidence losses;
- missed large moves;
- model disagreement periods;
- bad regimes.

Then propose:

- retrain on specific period;
- add/remove feature group;
- adjust confidence;
- create scenario variant;
- run AutoBacktest batch.

Priority: high.

### 10.3. Safe experiment loop

Researcher should never directly change live logic.

Workflow:

1. Generate hypothesis.
2. Create experiment.
3. Run backtest.
4. Compare baseline.
5. Write verdict.
6. Only then suggest GUI/app changes.

Priority: critical.

## 11. Level 10 roadmap: GUI and operator experience

### 11.1. Scenario-first control system

Rule:

- Scenario is the master mechanism.

When user selects scenario, it should set:

- stack family;
- layer preset;
- features;
- foundation model;
- sequence backend;
- router;
- runtime;
- Mamba Blend default;
- risk style;
- training defaults.

Priority: high.

### 11.2. Explain every important control

Every important field should have:

- tooltip;
- Ukrainian explanation;
- when to use;
- when not to use;
- whether retraining is required.

Priority: medium-high.

### 11.3. Process state visibility

Top bar should always show:

- current active model;
- current process;
- running/stopped/error;
- progress percent;
- elapsed time;
- ETA;
- active runtime device.

Priority: high.

## 12. Level 11 roadmap: production/live trading

### 12.1. Frozen-model live principle

Rule:

- Live should use frozen trained models, not hidden retraining.

Priority: critical.

### 12.2. Live safety checklist

Before live:

- model is trained;
- MT5 data available;
- MT5 connected;
- spread normal;
- risk gate active;
- market-hours setting understood;
- AI Exit setting understood;
- Mamba-2 bridge status known if relevant;
- last backtest/MT5 parity acceptable.

Priority: critical.

### 12.3. Live decision logging

Each live cycle should log:

- bar time;
- signal scores;
- decision chain;
- skipped reason;
- order result;
- management action;
- SL/TP movement;
- current drawdown.

Priority: high.

## 13. Level 12 roadmap: model registry and governance

### 13.1. Model identity

Every model needs:

- sequential model id;
- active/archive status;
- scenario;
- family;
- symbol;
- timeframe;
- trained date;
- data manifest;
- feature hash;
- metrics summary.

Priority: critical.

### 13.2. Model lifecycle

States:

- training;
- trained;
- trained_with_warnings;
- failed;
- archived;
- active.

Only one model should show `ACTIVE` for current selected trading context.

Priority: high.

### 13.3. Model details

Model Details should include:

- components trained;
- device used;
- epochs requested/completed;
- early stopping reason;
- feature count;
- feature groups;
- label distribution;
- walk-forward metrics;
- best backtests;
- warnings.

Priority: high.

## 14. Implementation phases

### Phase 0: stabilize and explain

Goal:

- Stop confusion and hidden behavior.

Tasks:

1. Decision Chain.
2. Skipped Signals Report.
3. Model Details expansion.
4. Training early-stopping explanation.
5. Backtest parity report.

Expected result:

- We understand every trade and every skipped trade.

### Phase 1: stronger metrics

Tasks:

1. Sortino.
2. Calmar.
3. Expectancy.
4. Trades/month.
5. Risk-adjusted monthly profit.
6. Lightweight VaR pressure.

Expected result:

- Leaderboard ranks models more honestly.

### Phase 2: research discipline

Tasks:

1. Feature-noise audit.
2. Baseline comparison pack.
3. Regime PnL report.
4. Active learning proposals.
5. Bayesian optimizer for AutoBacktest presets.

Expected result:

- Researcher becomes useful as a real quant assistant.

### Phase 3: scenario intelligence

Tasks:

1. Scenario-first controls.
2. Scenario-specific feature profiles.
3. Mamba-2 contribution report.
4. Regime-aware thresholds.
5. Precision scenario optimizer.

Expected result:

- Scenarios become real trading mechanisms, not just labels.

### Phase 4: advanced research

Tasks:

1. CPCV.
2. Deflated Sharpe.
3. Wavelet research stack.
4. Cross-asset graph.
5. Constrained RL execution.
6. Portfolio optimization expansion.

Expected result:

- Platform moves toward hedge-fund-style research infrastructure.

### Phase 5: production hardening

Tasks:

1. Full live cycle logging.
2. Crash recovery.
3. MT5 reconnect + safe resume.
4. Model export/import verification.
5. Server deployment checklist.
6. Resource/memory monitor.

Expected result:

- Bot can run unattended with less operational risk.

## 15. What to avoid

Avoid:

- adding every model from every paper;
- enabling every feature globally;
- optimizing only win rate;
- trusting Python backtests without MT5 parity;
- letting RL control live trades directly;
- using Mamba-2 label unless real Mamba-2 SSD sidecar contributed;
- live wavelet/Gann/SSA/EMD without walk-forward proof;
- replacing MT5 core with external frameworks like Freqtrade/Qlib.

## 16. Highest-impact next 10 tasks

1. Backtest/Live Decision Chain.
2. Skipped Signals Report.
3. Sortino + Calmar + Expectancy.
4. Regime PnL by HMM/GMM/Hurst state.
5. Feature-noise audit in Researcher.
6. Baseline comparison pack for every new model.
7. Early-stopping explanation in Training Monitor.
8. Python/MT5 parity score in Leaderboard.
9. Bayesian AutoBacktest optimizer.
10. Mamba-2 SSD contribution proof in every Mamba-2 backtest/live decision.

## 17. Final direction

The platform should not become a pile of models. It should become a controlled quant operating system:

- data layer;
- feature layer;
- labeling layer;
- model layer;
- meta-label arbiter;
- regime layer;
- risk layer;
- execution layer;
- backtest/validation layer;
- Researcher layer;
- GUI/operator layer.

The most profitable improvement right now is likely not a new AI model. It is transparency and selection quality:

- know why the model traded;
- know why it skipped;
- know which regime works;
- know which features help;
- know whether MT5 confirms Python;
- know whether the model beats a simple baseline.

After that, Mamba-2 SSD, RL, wavelets, cross-asset graphs and advanced portfolio logic become much safer and more valuable.
