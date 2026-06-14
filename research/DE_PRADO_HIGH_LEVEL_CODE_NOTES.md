# De Prado code upgrade notes for AI Quant Platform

Цей документ — практичний витяг з книги Marcos Lopez de Prado `Advances in Financial Machine Learning` / рос. переклад `Машинное обучение: алгоритмы для бизнеса`.

Мета не переказати книгу, а перетворити її ідеї на конкретні поліпшення коду торгового бота.

## 1. Що вже є в боті

1. `Triple Barrier`
   - Є модуль `labeling/triple_barrier.py`.
   - Уже ставить верхній бар'єр, нижній бар'єр і вертикальний time limit.
   - Використовується як якісніша заміна простого `close[t+n] > close[t]`.

2. `Meta-labeling`
   - Є `labeling/meta_labeling.py`.
   - Логіка правильна: primary strategy дає напрямок, meta-model вирішує, чи брати сигнал.
   - Є сценарій `meta_label_guardian_lab`.

3. `Sample weighting`
   - Є базова вага через volatility rank і signal strength.
   - Це корисно, але ще не повністю відповідає De Prado uniqueness/concurrency logic.

4. `Fractional differentiation`
   - Є `fracdiff_close`.
   - Сенс правильний: зробити ряд більш стаціонарним, але не вбити пам'ять.

5. `Purged walk-forward + embargo`
   - Є `datasets/splits/purged_walk_forward.py` і embargo bars.
   - Це краще за звичайний shuffled KFold.

6. `Sharpe`
   - Є annualized Sharpe у backtest.
   - Потрібно додати Probabilistic Sharpe і Deflated Sharpe для захисту від красивих випадкових результатів.

## 2. Що треба підняти до hedge-fund рівня

### 2.1. Event-driven sampling через CUSUM

Проблема:

Зараз модель часто вчиться на регулярних барах. У фінансах це створює багато майже однакових прикладів і зайвий шум.

Що зробити:

- Додати `CUSUM Event Sampler`.
- Генерувати навчальні події тільки тоді, коли ціна/return відхилилась на значущий поріг.
- Поріг робити adaptive: ATR, volatility або EWMA volatility.

Де застосувати:

- `meta_label_guardian_lab`
- `renaissance_mamba_style`
- `renaissance_mamba2_ssd_lab`
- `mamba2_nexus_tick_intelligence`
- `precision_*`

Очікуваний ефект:

- Менше шумних samples.
- Краща якість labels.
- Менше випадкового overfit на “мертвих” барах.

### 2.2. Triple barrier має враховувати volatility target

Поточний стан:

Бар'єри вже через ATR multiples.

Що поліпшити:

- Зберігати для кожної події:
  - entry time;
  - exit time;
  - barrier touched;
  - realized return;
  - volatility target на момент входу;
  - side;
  - holding bars.
- Дати GUI можливість окремо налаштовувати:
  - vertical barrier bars;
  - profit-taking multiple;
  - stop-loss multiple;
  - minimum return target;
  - symmetric/asymmetric barriers.

Де застосувати:

- Усі сценарії з `Triple Barrier`.
- Особливо `meta_label_guardian_lab`, `precision_*`, `mamba2_ssd_*`.

### 2.3. Справжня sample uniqueness

Проблема:

Якщо багато trades перекриваються в часі, вони не є незалежними прикладами. Звичайне sample weighting переоцінює такі сигнали.

Що зробити:

- Для кожної події знати інтервал `[t0, t1]`.
- Рахувати concurrency: скільки інших подій активні в той самий час.
- Рахувати uniqueness: середня частка унікальності події.
- Вага прикладу = функція `abs(return) * uniqueness * time_decay`.

Де кодово:

- Новий модуль: `labeling/sample_uniqueness.py`.
- Підключити в `MetaLabelingDatasetBuilder.sample_weights`.

Очікуваний ефект:

- Менше переоцінки кластерів однакових сигналів.
- Стабільніший live, особливо на M15/M5.

### 2.4. Sequential bootstrap

Проблема:

Звичайний bootstrap бере samples випадково і може набрати купу перекритих/дублюючих подій.

Що зробити:

- Додати `SequentialBootstrapSampler`.
- Для bagging/RandomForest/XGBoost ensemble вибирати samples так, щоб максимізувати середню uniqueness.

Де застосувати:

- `Tree Ensemble`
- `XGBoost Director`
- `Ensemble Layer`
- `renaissance_*`
- `meta_label_guardian_lab`

Очікуваний ефект:

- Краща незалежність дерев.
- Менше overfit.
- Більш чесний feature importance.

### 2.5. Purged CV треба зробити interval-aware

Поточний стан:

Є purged walk-forward через fixed embargo bars.

Що покращити:

- Purge має враховувати реальний `t1` кожної події, а не тільки fixed bars.
- Якщо train event перетинається з test event по часу, його треба прибирати.
- Embargo має бути відсотком або функцією holding period/volatility, а не тільки статичним числом.

Де застосувати:

- `datasets/splits/purged_walk_forward.py`
- `ml_model.py`
- training pipelines.

Очікуваний ефект:

- Менше leakage.
- Більш чесні out-of-sample метрики.

### 2.6. CPCV: Combinatorial Purged Cross-Validation

Проблема:

Один walk-forward шлях може випадково бути добрим або поганим.

Що зробити:

- Додати optional `CPCV Splitter`.
- Розбивати період на N груп і тестувати кілька purged комбінацій.
- Давати не одну оцінку, а розподіл результатів.

Де застосувати:

- Backtest diagnostics.
- Researcher.
- Leaderboard ranking.

Метрики:

- mean return;
- median return;
- worst decile return;
- probability of loss;
- Sharpe distribution;
- drawdown distribution.

### 2.7. Deflated Sharpe Ratio

Проблема:

Коли ми тестуємо багато сценаріїв, один майже завжди буде виглядати “геніально” випадково.

Що зробити:

- Додати:
  - Probabilistic Sharpe Ratio;
  - Deflated Sharpe Ratio;
  - number of trials / model attempts;
  - skew/kurtosis adjustment.

Де показувати:

- `Backtest Runs`
- `Leaderboard`
- `AI Top 10 Trained Models`
- detailed backtest window.

Правило:

- Звичайний Sharpe — лише первинна оцінка.
- Probabilistic/Deflated Sharpe — чи можна довіряти результату після багатьох спроб.

### 2.8. Feature importance без самообману

Проблема:

Звичайна importance у дерев може брехати через substitution effects і корельовані фічі.

Що зробити:

- Додати 3 види importance:
  - MDI: Mean Decrease Impurity;
  - MDA: Mean Decrease Accuracy на purged CV;
  - SFI: Single Feature Importance.
- Для груп фіч показувати group importance:
  - Kalman;
  - SMC;
  - VWAP;
  - FRAMA;
  - Order Flow;
  - Regime;
  - Session;
  - Gann/Cycles;
  - Alternative data.

Де показувати:

- Model details.
- Researcher.
- Scenario comparison.

### 2.9. Bet sizing через probability, not only signal

Поточний стан:

Є risk %, lot auto/fixed, Kelly hooks і RL risk.

Що покращити:

- Розмір позиції має залежати від:
  - predicted probability;
  - confidence;
  - class imbalance;
  - meta-label quality;
  - volatility;
  - drawdown state;
  - concurrency;
  - active correlated exposure.

Практична формула:

`size = base_risk * probability_edge * confidence * regime_multiplier * drawdown_multiplier * uniqueness_multiplier`

Де застосувати:

- `risk_manager.py`
- `RL Risk Service`
- live trading.

### 2.10. Backtest має мати “research hygiene”

Додати в detailed backtest:

- model id;
- scenario;
- feature profile;
- disabled groups;
- active layers;
- train period;
- test period;
- whether frozen model was used;
- whether MT5 parity mode was used;
- Sharpe / PSR / DSR;
- max drawdown;
- time under water;
- trades per month;
- average holding time;
- execution engine;
- spread/slippage/commission;
- number of tested scenarios before this result.

Це потрібно, щоб не плутати “красива цифра” з реально надійною моделлю.

## 3. Найцінніші ідеї для нашого бота по пріоритету

1. `Interval-aware sample uniqueness`
   - Найважливіший наступний крок для De Prado-рівня.

2. `Event-driven CUSUM sampling`
   - Зменшить шум у навчанні.

3. `Probabilistic + Deflated Sharpe`
   - Захистить від фальшивих топів у leaderboard.

4. `CPCV`
   - Дасть не один backtest, а розподіл надійності.

5. `Feature group importance`
   - Дасть Researcher змогу пропонувати, які фічі викидати або лишати.

6. `Probability-based bet sizing`
   - Важливіше для live, ніж ще одна нейромережа.

7. `Sequential bootstrap`
   - Корисно для ensemble і XGBoost/RandomForest.

## 4. Що не треба робити зараз

1. Не треба просто додавати ще сотні фіч.
   - Потрібна якість подій, labels і validation, а не кількість колонок.

2. Не треба довіряти одному великому backtest.
   - Потрібні purged/CPCV/MT5 parity/forward windows.

3. Не треба робити AI Exit головним фільтром поверх meta-labeling.
   - Meta-labeling вже є Trader B. AI Exit має бути додатковим runtime-filter, а не дублером.

4. Не треба вмикати всі layers одночасно у live.
   - Спочатку scenario-specific feature profile, потім порівняння.

## 5. Рекомендована послідовність реалізації

1. Додати `event_id`, `t0`, `t1`, `barrier_outcome`, `target_return` у labels parquet.
2. Реалізувати `sample_uniqueness.py`.
3. Підключити uniqueness weights у `MetaLabelingDatasetBuilder`.
4. Додати `CUSUM Event Sampler` як optional layer.
5. Зробити interval-aware purged splitter.
6. Додати PSR/DSR у `performance_metrics.py`.
7. Додати feature group importance report.
8. Додати CPCV як research-only validation mode.
9. Підключити probability-based sizing у risk manager.
10. Оновити GUI/Info/Researcher, щоб це було видимо й контрольовано.

## 6. Практичний висновок

Найбільший приріст якості зараз дасть не нова “модна” модель, а правильна фінансова ML-інфраструктура:

- події замість кожного бара;
- правильні labels;
- sample uniqueness;
- purged validation;
- deflated метрики;
- чесний leaderboard;
- risk sizing від probability/confidence.

Саме це відрізняє красивий домашній backtest від більш професійної quant-системи.
