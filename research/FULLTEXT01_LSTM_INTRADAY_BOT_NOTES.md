# FULLTEXT01: LSTM intraday forecasting - practical notes for AI Quant Platform

Source: `D:/Trading/ML/04_Knowledge_Base/FULLTEXT01.pdf`.

Document identified as: `LSTM-based Directional Stock Price Forecasting for Intraday Quantitative Trading`, Isabella Ross, KTH Royal Institute of Technology, 2023.

This is not a broad ML textbook. It is a focused research thesis about using LSTM to predict stock direction/returns and then converting predictions into long-only and long-short intraday trading decisions. For our bot, the value is not "add another LSTM", because we already have xLSTM, TCN, PatchTST, TFT, TimesNet, Mamba-style and Mamba-2 SSD paths. The value is in the trading discipline around labels, thresholds, pass decisions, validation, feature noise and portfolio-style evaluation.

## 1. What is genuinely useful for our bot

### 1.1. Predict return difference, not raw price

The thesis repeatedly points to a useful distinction: predicting raw price level is less practical than predicting return/direction or return difference.

For our bot:

- keep training targets focused on `future_return`, `direction`, `triple_barrier outcome`, and `meta-label success`;
- avoid letting sequence models overfit to absolute price levels;
- add a diagnostic in model details: `target_type = price / return / direction / triple_barrier / meta_label`;
- prefer normalized returns and regime-aware labels for BTC, XAUUSD and EURUSD.

Best scenarios:

- `meta_label_guardian_lab`;
- `precision_balanced_80`;
- `mamba2_nexus_tick_intelligence`;
- `chronos_balanced`;
- `renaissance_mamba_style`.

### 1.2. Add a clean PASS zone around weak predictions

The thesis uses a trading decision structure: long, short or pass. This is very relevant to our confidence logic.

For our bot:

- `confidence` should not only mean "how sure the model is";
- it should define a no-trade band where the model is not sufficiently directional;
- AutoBacktest should optimize the no-trade band together with risk and blend;
- backtest details should show how many signals were skipped due to `PASS`.

Practical GUI improvement:

- In Backtest Details, show:
  - `BUY candidates`;
  - `SELL candidates`;
  - `PASS / skipped`;
  - `executed trades`;
  - `skipped because confidence too low`;
  - `skipped because risk/AI Exit/regime blocked`.

This would directly answer many questions like: "Why did the last backtest open no trades?"

### 1.3. Higher confidence can increase win rate but lower opportunity

The thesis shows an important trade-off: stricter thresholds can improve directional accuracy, but reduce the number of trades and can miss profitable moves.

For our bot:

- do not optimize only win rate;
- always score presets by:
  - monthly profit;
  - win rate;
  - profit factor;
  - max drawdown;
  - trades/month;
  - Sharpe;
  - MT5/Python parity.

This supports our current direction: `precision_*` scenarios should target high win rate, but the leaderboard must punish too few trades.

### 1.4. Technical indicators may add noise

The thesis found that stock-specific technical indicators did not necessarily improve the LSTM model. This matches what we have already seen: feature count can grow fast, but more features can reduce robustness.

For our bot:

- keep the new feature-profile system;
- do not enable every feature stack for every scenario;
- treat heavy indicators as scenario-specific, not global defaults;
- use Researcher to detect feature redundancy and leakage.

Practical rule:

- `live_safe`: fewer, stable features;
- `scalper`: microstructure/session/liquidity features;
- `renaissance`: anomaly/regime/statistical features;
- `meta_label`: features that explain when the primary signal fails;
- `mamba2_*`: sequence/multi-timeframe/order-flow features.

### 1.5. Validate before normalization to avoid leakage

The thesis explicitly separates train/validation/test before scaling. This is critical.

For our bot:

- confirm every dataset builder performs split before fitting scalers;
- save scaler metadata per model version;
- in Model Details show:
  - training period;
  - validation period;
  - test/backtest period;
  - scaler fitted on training only: yes/no;
  - leakage guard status.

This belongs in Training Monitor and model export metadata.

### 1.6. Early stopping should be mandatory for deep models

The thesis emphasizes monitoring validation loss and stopping before the model learns noise.

For our bot:

- deep sequence models should always save:
  - best epoch;
  - final epoch;
  - validation loss;
  - validation metric;
  - early stopping reason;
  - checkpoint path;
- if training stopped at 7 epochs while the user requested 12, GUI should explain why.

This directly connects to our recent confusion about "why only 7 epochs?"

### 1.7. Compare against a simple baseline

The thesis uses ARIMA as a baseline. We do not need ARIMA as a main production model, but we do need baselines.

For our bot:

- every trained model should be compared against:
  - naive direction baseline;
  - previous-bar momentum;
  - simple moving-average/ATR strategy;
  - current stable model;
  - optional ARIMA/linear baseline for research.

Researcher should flag:

- "This new model is not better than baseline";
- "This new model has higher PnL but worse drawdown";
- "This model only wins because it trades more risk."

### 1.8. Portfolio-style evaluation matters even for one symbol

The thesis evaluates long-only and long-short portfolios, not only single prediction accuracy.

For our bot:

- single-symbol trading still needs portfolio-style risk reporting:
  - equity curve;
  - max drawdown;
  - recovery;
  - Sharpe;
  - average trade;
  - expectancy;
  - monthly PnL;
  - risk-adjusted PnL.

For multi-symbol scanner:

- add "top predicted opportunity" ranking;
- choose between symbols by expected return / risk / spread / regime;
- do not let the bot select only the highest raw signal if volatility or spread makes it unsafe.

## 2. What is already present in our bot

### 2.1. Sequence models

Already present:

- xLSTM;
- GRU;
- TCN;
- PatchTST;
- TFT-style;
- TimesNet;
- Mamba-style;
- Mamba-2 SSD bridge;
- multi-architecture stack.

Conclusion:

We do not need to add plain LSTM as a new headline feature. It is already surpassed by our current stack.

### 2.2. Long/short/pass logic

Already partially present through:

- confidence threshold;
- strict risk gate;
- AI Exit;
- regime filters;
- `Director` / BUY-HOLD-SELL outputs.

Missing:

- clean, visible `PASS` diagnostics;
- skipped-signal breakdown in backtest details;
- no-trade band optimization in AutoBacktest.

### 2.3. Sharpe/MDD/PnL metrics

Already present:

- Sharpe in backtest table;
- drawdown;
- net PnL;
- profit percent;
- win rate;
- trades.

Needs improvement:

- Sharpe should be computed consistently for Python and MT5 runs;
- show annualization assumptions;
- color-code Sharpe;
- add expectancy and trades/month more prominently.

### 2.4. Feature profiles

Already present:

- scenario-specific feature profile logic;
- enabled/disabled feature stacks;
- many engineered feature families.

Needs improvement:

- report which features were actually used by each model;
- show "missing expected features" only as diagnostics, not as fatal unless scenario requires them;
- add feature importance grouped by feature stack.

## 3. What should not be copied blindly

### 3.1. Do not copy the very high accuracy expectation

The thesis reports extremely high directional accuracy in its setting. For our bot, this should be treated cautiously.

Reasons:

- daily stock data is different from M15 forex/crypto/metal trading;
- intraday broker spread/slippage matters;
- data leakage risk is always high in time-series experiments;
- high accuracy can come from threshold/pass filtering and not from true universal predictability.

For our bot:

- do not chase 99% accuracy;
- target realistic combinations:
  - win rate 60-80%;
  - profit factor > 1.8;
  - low drawdown;
  - sufficient trades/month;
  - MT5/Python parity.

### 3.2. Do not add many classic indicators globally

The thesis itself warns that technical indicators may not improve the sequence model.

For our bot:

- do not enable every indicator for all scenarios;
- keep Kalman/FRAMA/SMC/VWAP as scenario-controlled features;
- use Researcher to decide if each feature group helps.

### 3.3. Do not make ARIMA a main scenario

ARIMA is useful as a baseline. It should not become a headline production scenario.

Possible use:

- Researcher baseline comparison;
- sanity check for "deep model adds value or not".

## 4. Best implementation ideas from this paper

### 4.1. Backtest skipped-signal report

Add to Backtest Details:

- total model signals;
- weak confidence skipped;
- risk gate skipped;
- AI Exit skipped;
- market hours skipped;
- spread skipped;
- no new closed bar skipped;
- regime skipped;
- executed trades;
- skipped profitable moves;
- skipped losing moves.

Priority: high.

Why:

This solves recurring confusion when a model opens only 0-2 trades.

### 4.2. Scenario-specific no-trade band optimizer

Add to AutoBacktest:

- optimize `confidence`;
- optimize `pass threshold`;
- optimize Mamba Blend;
- optimize risk;
- optimize AI Exit threshold.

Score:

`score = monthly_profit * drawdown_penalty * trade_count_penalty * parity_penalty * sharpe_bonus`

Priority: high.

### 4.3. Early-stopping transparency

Add to Training Monitor:

- requested epochs;
- completed epochs;
- best epoch;
- early stopping trigger;
- validation metric;
- checkpoint restored: yes/no.

Priority: high.

### 4.4. Feature-noise audit

Add Researcher task:

- compare model with full features vs scenario profile vs minimal returns-only features;
- report:
  - PnL difference;
  - win rate difference;
  - drawdown difference;
  - feature count;
  - training time.

Priority: medium-high.

### 4.5. Baseline comparison pack

For each new model, automatically evaluate:

- naive momentum;
- moving-average/ATR baseline;
- previous active model;
- current selected stable model;
- optional ARIMA-like baseline.

Priority: medium.

### 4.6. Direction-first training view

In Model Details, add:

- direction accuracy;
- magnitude error;
- return RMSE;
- class distribution;
- threshold/pass distribution.

Priority: medium.

## 5. Scenario mapping

### 5.1. `meta_label_guardian_lab`

Use:

- pass-zone diagnostics;
- label imbalance;
- skipped-signal report;
- uncertainty/pass filtering.

Avoid:

- heavy indicator expansion by default.

### 5.2. `precision_balanced_80` / `precision_sniper_85_lab`

Use:

- stricter threshold optimization;
- trades/month penalty;
- Sharpe and drawdown checks.

Avoid:

- optimizing only win rate.

### 5.3. `mamba2_nexus_tick_intelligence`

Use:

- return-difference targets;
- no-trade band;
- multi-timeframe sequence context;
- order-flow confirmation.

Avoid:

- assuming sequence complexity automatically improves results.

### 5.4. `chronos_balanced`

Use:

- simple baseline benchmark;
- clean validation split;
- moderate confidence threshold.

Avoid:

- too many extra feature stacks.

### 5.5. `renaissance_mamba_style`

Use:

- anomaly/regime filters;
- pass-zone;
- baseline comparison;
- seasonal/regime edge detection.

Avoid:

- treating all anomalies as trade signals.

## 6. Recommended next steps

1. Add `skipped signal diagnostics` to Python and MT5 backtest details.
2. Add early-stopping explanation to Training Monitor.
3. Add AutoBacktest optimizer for `confidence/pass threshold`.
4. Add feature-noise audit in Researcher.
5. Add baseline comparison pack for every new trained model.
6. Add Model Details fields for `target_type`, `direction accuracy`, `return RMSE`, `pass distribution`.

## 7. Final assessment

This paper is useful, but not because of LSTM itself. Our bot already has more advanced sequence models. The important lesson is:

- forecast returns/direction, not raw prices;
- use a no-trade/pass zone;
- validate without leakage;
- do not blindly add indicators;
- use early stopping and explain it;
- measure strategy quality with Sharpe, MDD, trade count and portfolio-style metrics;
- compare every advanced model against simple baselines.

The best concrete upgrade from this paper is a better backtest/training explanation layer: show why the bot traded, why it skipped, and whether the model is truly better than a simple baseline.
