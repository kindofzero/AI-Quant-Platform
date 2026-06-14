# Smolyakov ML Algorithms 2026: what is useful for AI Quant Platform

Джерело: `D:/Trading/ML/04_Knowledge_Base/Вадим Смоляков - Алгоритмы машинного обучения (2025).pdf`.

Це не фінансова книга на рівні De Prado, а сильна алгоритмічна база: probabilistic ML, MCMC, variational inference, supervised/unsupervised learning, Bayesian optimization, ensembles, HMM/GMM, PCA, portfolio covariance, VAE anomaly detection, attention/transformers.

Для нашого торгового бота цінність книги не в тому, щоб додати “ще один SVM”, а в тому, щоб зробити платформу більш науковою: краще uncertainty, режими, anomaly detection, hyperparameter search, ensemble governance і portfolio/risk graph.

## 1. Що з книги вже частково є в боті

1. `Hidden Markov Models / GMM regimes`
   - У нас уже є `regime_hmm_lab`, `regime_gmm_lab`, `regime_bayesian_switching_lab`.
   - У config є `unsupervised_regime_method`.
   - Це правильний напрямок для trend / mean-reversion / volatility expansion / manipulation / news regime.

2. `Ensembles`
   - Є CatBoost, XGBoost, RandomForest, XGBoost Director, Ensemble Layer.
   - Є сценарії, де ensemble використовується як confirmation layer.

3. `Transformers / attention`
   - Є PatchTST/TFT-style сценарії.
   - Є `orderflow_cnn_transformer`.
   - Є Mamba-2 + xLSTM + attention-style сценарії.

4. `VAE anomaly`
   - У налаштуваннях уже є `anomaly_use_temporal_vae` і сценарії з `tcn_vae_temporal`.
   - Потрібно довести це до більш прозорого monitor/report рівня.

5. `Portfolio optimization`
   - Є `portfolio_optimization_layer`, volatility parity, target volatility, correlation lookback.
   - Це базовий, але корисний фундамент.

6. `Class imbalance`
   - Є sample weighting і meta-labeling.
   - Потрібно додати більш явні class-weight diagnostics.

## 2. Найцікавіше для нашого бота

### 2.1. Bayesian Optimization для пресетів і гіперпараметрів

Книга виділяє Bayesian optimization як спосіб розумно шукати параметри, а не перебирати все вручну.

Що додати:

- `Bayesian Preset Optimizer` у Researcher або AutoBacktest.
- Цільова функція не тільки `Net PnL`, а multi-objective score:
  - profit per month;
  - win rate;
  - max drawdown;
  - profit factor;
  - Sharpe/Deflated Sharpe;
  - trades/month;
  - MT5/Python parity penalty.

Що оптимізувати:

- confidence threshold;
- risk %;
- Mamba Blend;
- ATR stop multiple;
- TP multiple;
- AI Exit thresholds;
- max spread;
- live entry on closed bar;
- scenario-specific router.

Де застосувати:

- `AutoBacktest`;
- `Control presets`;
- `Researcher`.

Чому це важливо:

Зараз ми часто вручну пробуємо 0.10, 0.20, 0.30 confidence/blend. Bayesian optimizer буде сам пропонувати наступну найперспективнішу комбінацію.

### 2.2. Gaussian Process / Bayesian regression для uncertainty

Книга розбирає Bayesian regression і Gaussian Process regression. Для трейдингу це цікаво не як головний прогноз, а як оцінка невизначеності.

Що додати:

- `Uncertainty Layer`.
- Для кожного сигналу рахувати:
  - forecast mean;
  - uncertainty band;
  - confidence decay;
  - “do not trade if uncertainty too high”.

Де застосувати:

- `meta_label_guardian_lab`;
- `precision_*`;
- `mamba2_ssd_hybrid_systems`;
- `live_safe` scenarios.

Практичне правило:

Якщо модель каже BUY, але uncertainty ширша за очікуваний TP, угода має бути пропущена або risk має бути зменшений.

### 2.3. HMM/GMM regime layer треба зробити більш видимим

У книзі HMM/GMM — класичний спосіб шукати приховані стани. Для нашого бота це одна з найкорисніших тем.

Що покращити:

- У Model Details показувати:
  - скільки regimes знайдено;
  - який regime зараз;
  - win rate по кожному regime;
  - profit factor по кожному regime;
  - drawdown по кожному regime.

Де застосувати:

- `renaissance_mamba_style`;
- `regime_gmm_lab`;
- `regime_hmm_lab`;
- `meta_label_guardian_lab`;
- `hybrid_quant_smc_lab`;
- `mamba2_nexus_tick_intelligence`.

Чому це важливо:

Одна і та сама модель може заробляти тільки в trend-regime і зливати у chop-regime. Нам потрібно бачити це в GUI.

### 2.4. Active Learning для Researcher

Книга згадує active learning: модель сама визначає, які приклади найцінніші для донавчання.

Що додати:

- Researcher має знаходити “невпевнені” ділянки:
  - probability near 0.50;
  - disagreement між CatBoost/XGBoost/sequence/Mamba;
  - великі збитки після високої confidence;
  - missed large moves.

Після цього Researcher пропонує:

- “Дотренувати модель на періоді X”;
- “Зробити окремий scenario variant для BTC volatility regime”;
- “Знизити/підняти confidence only for regime 2”.

Де застосувати:

- `Researcher`;
- `Auto Trainer`;
- `Top 10 model ranking`.

### 2.5. VAE anomaly detector

Книга має VAE для anomaly detection у time series. У нас уже є заготовка `anomaly_use_temporal_vae`, але її треба зробити більш практичною.

Що додати:

- `Temporal VAE Anomaly Score`.
- У backtest details показувати:
  - anomaly score at entry;
  - чи блокував anomaly filter угоду;
  - PnL по low/medium/high anomaly buckets.

Де застосувати:

- `renaissance_*`;
- `mamba2_nexus_tick_intelligence`;
- `orderflow_tick_ai_lab`;
- `precision_*`.

Практичне правило:

Anomaly не завжди означає “не торгувати”. У trend breakout anomaly може бути edge, а в illiquid chop anomaly може бути danger.

### 2.6. Inverse covariance / graph structure для portfolio і cross-market logic

Книга торкається структури залежностей, inverse covariance і портфельних зв'язків.

Для нас це важливо для:

- XAUUSD ↔ DXY ↔ US10Y;
- BTC ↔ NASDAQ ↔ DXY;
- EURUSD ↔ DXY;
- multi-symbol risk.

Що додати:

- `Cross-Asset Graph Layer`.
- Рахувати rolling partial correlations / inverse covariance.
- Показувати:
  - current correlation regime;
  - чи підтверджує DXY сигнал по XAUUSD;
  - чи BTC рухається разом із risk-on basket.

Де застосувати:

- `hybrid_quant_smc_lab`;
- `mamba2_nexus_tick_intelligence`;
- `transformer_timeseries_lab`;
- `portfolio_optimization_layer`.

### 2.7. Imbalanced data diagnostics

Книга окремо згадує роботу з незбалансованими даними. У трейдингу це критично: хороших trades може бути мало, а “no trade” дуже багато.

Що додати:

- У Training Monitor:
  - label distribution;
  - positive/negative ratio;
  - no-signal count;
  - class weights;
  - minority class recall.

Де застосувати:

- всі meta-labeling сценарії;
- precision high win-rate сценарії;
- AI Exit training.

### 2.8. PCA / dimensionality reduction як diagnostics, не як blind feature compressor

PCA може бути корисним, але небезпечним у трейдингу, бо важко пояснювати сигнал.

Що варто зробити:

- Не замінювати features на PCA у live.
- Додати PCA тільки як Researcher diagnostic:
  - чи фічі дублюються;
  - скільки компонент пояснюють 80/90/95% variance;
  - які feature groups найбільше корелюють.

Це допоможе зменшувати шум у feature set.

### 2.9. Simulated annealing / stochastic search

Книга згадує оптимізаційні підходи. Для нас це другий пріоритет після Bayesian optimization.

Де може бути корисно:

- пошук комбінацій scenario/layers;
- portfolio allocation;
- AutoBacktest search.

Але:

- Не запускати в live.
- Тільки Researcher / offline optimization.

## 3. Що не варто додавати як окремі trading-модулі

1. `Perceptron`
   - Занадто базовий. У нас CatBoost/XGBoost/sequence models сильніші.

2. `Naive Bayes`
   - Може бути навчальним baseline, але для ринкових залежностей слабкий.

3. `KNN regression`
   - Важкий і нестабільний для live, погано масштабується.

4. `SVM`
   - Може працювати на маленьких наборах, але для наших feature stacks і частих retrain не пріоритет.

5. `t-SNE`
   - Добре для візуалізації, але не для production signal.

## 4. Найкращі практичні поліпшення по пріоритету

### Priority 1

1. Bayesian Preset Optimizer для AutoBacktest.
2. Regime performance report: win/PF/DD по кожному HMM/GMM regime.
3. Training Monitor label imbalance diagnostics.
4. Researcher active-learning proposals.

### Priority 2

5. Temporal VAE anomaly score у backtest/live details.
6. Cross-Asset Graph Layer через rolling correlation / inverse covariance.
7. Uncertainty Layer на Gaussian Process або Bayesian regression proxy.
8. PCA feature redundancy diagnostics.

### Priority 3

9. Simulated annealing для scenario/layer search.
10. Density model / mixture diagnostics for rare regime detection.

## 5. Як це розподілити по сценаріях

### `meta_label_guardian_lab`

Додати:

- imbalance diagnostics;
- active learning;
- uncertainty filter;
- regime performance report.

Не додавати:

- важкий VAE by default;
- portfolio graph, якщо торгується один символ.

### `renaissance_mamba_style` / `renaissance_mamba2_ssd_lab`

Додати:

- HMM/GMM regime report;
- VAE anomaly score;
- active learning;
- Bayesian optimizer for anomaly thresholds;
- PCA redundancy diagnostics.

### `mamba2_nexus_tick_intelligence`

Додати:

- VAE anomaly;
- cross-asset graph;
- uncertainty layer;
- Bayesian optimizer for blend/confidence/execution thresholds.

### `hybrid_quant_smc_lab`

Додати:

- cross-asset graph;
- regime report;
- Bayesian optimizer;
- feature group importance.

### `precision_*`

Додати:

- imbalance diagnostics;
- uncertainty filter;
- Bayesian optimizer;
- deflated/probabilistic Sharpe.

### `chronos_balanced` / live-safe

Додати:

- uncertainty filter;
- regime performance report.

Не додавати:

- VAE, simulated annealing, heavy cross-asset graph by default.

## 6. Короткий висновок

Ця книга корисна для нашого бота не як джерело “нової магічної моделі”, а як джерело інженерних шарів:

- Bayesian optimization для розумного пошуку параметрів;
- HMM/GMM для режимів;
- VAE для anomaly;
- Gaussian Process/Bayesian regression для uncertainty;
- inverse covariance для cross-market/portfolio;
- active learning для Researcher;
- imbalance diagnostics для чесного training.

Якщо De Prado дає нам фінансову ML-дисципліну, то Smolyakov дає алгоритмічний інструментарій, який можна акуратно розкласти по сценаріях.
