# Довідка по AI Quant Platform

![AI Quant Platform logo](assets/ai_quant_platform_mark_128.png)

**AI Quant Platform** — це multi-model trading intelligence платформа для MT5: вона поєднує backtest, live trading, навчання моделей, Mamba-2 SSD bridge, сценарії стеків, risk-gate, AI Exit, Auto Trainer і внутрішнього Research Supervisor.

Цей файл зберігає повну інструкцію по роботі з ботом.

У самій програмі ця довідка відкривається у структурованому `Центрі довідки`.

Основні вкладки центру довідки:

- `Секції довідки`
- `Питання`
- `Внутрішні меню`

Найзручніше читати довідку саме через ці вкладки.

Файл знаходиться тут:

`D:\MT5_robot\017_CatBoost\BOT_GUIDE.md`

## 1. Що робить бот

Бот:

- підключається до MetaTrader 5
- читає список символів і групує їх по категоріях
- завантажує історичні дані
- робить backtest
- запускає live cycle
- генерує `BUY / SELL / HOLD`
- відкриває і супроводжує позиції
- оновлює `SL / TP`

## 2. Як запустити програму

Найпростіший спосіб:

1. Відкрити `D:\MT5_robot\017_CatBoost`
2. Подвійним кліком запустити `run_app.bat`

Альтернатива:

```powershell
cd D:\MT5_robot\017_CatBoost
python main.py --mode ui
```

Якщо програма не стартує:

1. Запустіть `run_app_debug.bat`
2. Подивіться текст помилки в консолі

## 3. Що є у вікні програми

Ліва панель:

- `Symbol filter` для пошуку
- `Market Watch` як у MT5 по категоріях
- `Select group` для вибору всієї групи
- `Clear selection`
- параметри `Timeframe`, `Bars`, `Refresh sec`
- поля `Start date` і `End date` для періоду backtest
- кнопки `Pick` біля дат для вибору з календаря
- поле `Initial deposit`
- режим `Lot mode`
- поле `Lot size`
- перемикач `Dry run orders`
- кнопки `Run Python Backtest`, `Run MT5 Backtest`, `Start live`, `Stop live`, `Info`

У `Training Workspace`:

- блок `Trained Models`
- кнопки `Train dedicated stack`, `Refresh model status`, `Open last report`, `Open status file`
- блок `Training Controls`
- картка `Trained Model`
- історія навчання і лог

У вкладці `Leaderboard`:

- порівняння `current`, `next_gen`, `mamba_style`
- фільтри по family, run type і symbol
- best cards:
  - `Best Overall`
  - `Best Current`
  - `Best Next Gen`
  - `Best Mamba Style`
- таблиця всіх experiment runs з `PnL`, `Win Rate`, `Profit Factor`, `Drawdown`, parity delta

Що робить кожна головна кнопка:

- `Run Python Backtest`
  - знаходиться у лівій панелі
  - запускає внутрішній Python backtest
  - він найшвидший для перевірки ідей

- `Run MT5 Backtest`
  - запускає реальний `MetaTrader 5 Strategy Tester`
  - це фінальна перевірка перед live

- `Train dedicated stack`
  - запускає навчання моделей прямо з `Training Workspace`
  - програма сама:
    - завантажує історію
    - зберігає source manifest
    - будує training dataset
    - тренує `CatBoost`
    - тренує `Tree Ensemble`
    - тренує `xLSTM / GRU / Mamba + XGBoost director`

- `Trained Models`
  - показує всі вже натреновані stack-и
  - дозволяє вибрати готову модель для `live` або `backtest`
  - при виборі автоматично підлаштовує:
    - символ
    - timeframe
    - `Stack family`
    - `Scenario`
    - ключові stack settings цієї моделі

- `Start live`
  - запускає live-цикл

- `Stop live`
  - зупиняє live-цикл

- `Info`
  - відкриває цю довідку

Праворуч:

- картки `Mode`, `Account`, `Equity`, `PnL`, `Signal`
- вкладка `Signals`
- вкладка `HUD`
- вкладка `Model Health`
- вкладка `Positions`
- вкладка `Backtest`
- вкладка `Layers`
- вкладка `Log`

У програмі також є верхнє внутрішнє меню:

- `Програма`
  - `Відкрити довідку`
  - `Відкрити файл довідки`
  - `Вихід`

- `Навігація`
  - швидкий перехід між усіма головними вкладками

- `Дії`
  - швидкий запуск:
    - `Run Python Backtest`
    - `Run MT5 Backtest`
    - `Start Live`
    - `Stop Live`
  - а також:
    - `Refresh Trained Models`
    - `Refresh Leaderboard`

- `Довідка`
  - швидкий перехід до ключових секцій довідки

У вкладці `Layers` можна:

- залишити поточний стабільний `legacy` режим
- увімкнути modular feature pipeline
- відкрити `Feature selector`
- увімкнути triple barrier
- увімкнути meta-labeling
- увімкнути sample weighting
- увімкнути model registry
- увімкнути sequence layer
- окремо увімкнути `xLSTM Layer`
- окремо увімкнути `TCN Layer`
- окремо увімкнути `GRU Layer`
- окремо увімкнути `Mamba Layer`
- окремо увімкнути `XGBoost Stacker`
- увімкнути ensemble layer
- увімкнути FinRL layer
- увімкнути ONNX inference
- вибрати `Sequence backend`
- застосувати готовий preset, включно з `deep_hud_stack`
- застосувати готовий preset `mamba_xlstm_xgb`
- застосувати готовий preset `mamba_gru_xgb`
- застосувати готовий preset `xlstm_gru_xgb`
- застосувати готовий preset `xlstm_chronos_safe`
- застосувати готовий preset `xlstm_chronos_balanced`
- застосувати готовий preset `finbert_event_alpha`
- застосувати готовий preset `xlstm_tcn_xgb`
- застосувати готовий preset `xlstm_tcn_live`

## 3.1. Як правильно обирати stack family

У програмі `Stack family` означає не одну конкретну модель, а **цілу архітектуру**, за якою бот будує сигнал.

Просте правило:

- `current`
  - найбільш простий і стабільний сімейний стек
  - підходить, якщо потрібен спокійний baseline
  - найкращий для першого бойового старту, коли важливі стабільність і простота

- `next_gen`
  - основний advanced practical стек
  - поєднує tabular, sequence, director, router і foundation context
  - підходить, якщо хочеться сильніший production-like режим

- `mamba_style`
  - research-family з акцентом на `Mamba-2`
  - більш експериментальний і важчий
  - підходить для дослідження і порівняння з `next_gen`, але не завжди є найкращим першим live-кандидатом

- `xlstm_chronos_lab`
  - нова паралельна гілка з акцентом на `xLSTM + Chronos`
  - побудована як **Windows-friendly microservice track**
  - використовує окремі AI-сервіси:
    - `NLP Sentiment Service`
    - `Unsupervised Regime Service`
    - `RL Risk Service`
  - підходить, якщо хочеться досліджувати більш сучасний multi-AI стек без прив’язки до Linux-only `mamba-ssm`

Найкоротше правило вибору:

- якщо хочете найспокійніший старт: `current`
- якщо хочете найкращий practical advanced режим: `next_gen`
- якщо хочете досліджувати Mamba-2: `mamba_style`
- якщо хочете нову microservice-гілку на `xLSTM + Chronos`: `xlstm_chronos_lab`

## 3.2. Як працюють сценарії Safe / Balanced / Research

У блоці `Current Stack Summary` тепер є selector `Scenario`.

Сценарій керує одразу кількома речами:

- `Stack family`
- базовим `Layer preset`
- ключовими `ON/OFF` layer-ами
- `Sequence backend`
- `Advanced router`
- `Foundation mode`
- `Strict risk gate`

Сценарії:

- `current_safe`
  - стабільний baseline на базі `current`
  - без deep sequence stack
  - хороший варіант, якщо потрібен найпростіший і найлегший практичний режим

- `safe`
  - практичний live-first варіант
  - базується на `next_gen`
  - використовує deep stack, `TimesFM-only`, strict risk і без зайвих experimental layer-ів
  - це найкращий режим для стабільного старту

- `balanced`
  - більш повний advanced режим
  - теж базується на `next_gen`
  - але включає більше ensemble/foundation складових
  - дає сильніший контекст, але важчий у train/live

- `research`
  - дослідницький варіант
  - базується на `mamba_style`
  - підходить для перевірки користі `Mamba-2` і нових ідей
  - не є першим вибором для найобережнішого live

- `microservice_alpha`
  - окремий parallel-сценарій
  - базується на `xlstm_chronos_lab`
  - вмикає:
    - `xLSTM` як основне sequence-ядро
    - `Chronos` як foundation forecasting context
    - `NLP Sentiment Service`
    - `Unsupervised Regime Service`
    - `RL Risk Service`
    - `AI Exit Layer`
  - створений для backtest/live-порівняння нової багатошарової AI-архітектури

- `tcn_benchmark`
  - окремий comparison-сценарій
  - теж базується на `xlstm_chronos_lab`
  - вмикає `xLSTM + TCN + Chronos`
  - вимикає допоміжні AI-сервіси, щоб чесніше оцінювати саме внесок `TCN`

- `chronos_safe`
  - найобережніший live-first сценарій для нового стеку
  - теж базується на `xlstm_chronos_lab`
  - вмикає:
    - `xLSTM`
    - `Chronos`
    - `AI Exit Layer`
    - `Unsupervised Regime`
  - вимикає:
    - `FinBERT sentiment`
    - `RL risk`
    - `TCN`
  - найкращий старт, якщо хочеться новий стек без зайвих залежностей від новинного фіда

- `chronos_balanced`
  - збалансований сценарій нового стеку
  - теж базується на `xlstm_chronos_lab`
  - вмикає:
    - `xLSTM`
    - `Chronos`
    - `AI Exit Layer`
    - `Unsupervised Regime`
    - `RL Risk Service`
  - вимикає `FinBERT sentiment`
  - корисний, якщо хочеться вже сильніший ризик-менеджмент без dependence on news feed

- `news_sentiment_alpha`
  - новинний/event-driven сценарій
  - теж базується на `xlstm_chronos_lab`
  - вмикає:
    - `xLSTM`
    - `Chronos`
    - `FinBERT sentiment`
    - `AI Exit Layer`
    - `Unsupervised Regime`
  - вимикає `RL Risk Service`
  - найкраще підходить для:
    - `XAUUSD`
    - `USDJPY`
    - інших macro-sensitive символів

- `tcn_live`
  - практичний live-сценарій для `TCN`
  - теж базується на `xlstm_chronos_lab`
  - вмикає:
    - `xLSTM`
    - `TCN`
    - `Chronos`
    - `AI Exit Layer`
    - `Unsupervised Regime`
  - вимикає `FinBERT` і `RL`
  - це кращий шлях для live-оцінки `TCN`, ніж чистий benchmark without filters

Практичне правило:

- для реального спокійного live: `safe`
- для сильнішого advanced тесту: `balanced`
- для дослідження: `research`
- для нової microservice AI-архітектури: `microservice_alpha`
- для найобережнішого нового стеку: `chronos_safe`
- для збалансованого нового стеку: `chronos_balanced`
- для новинного тесту: `news_sentiment_alpha`
- для live-перевірки `TCN`: `tcn_live`

## 3.2.1. Навіщо окрема паралельна гілка xLSTM + Chronos

Поточний `mamba_style` потрібно **залишити живим і вибираємим**, бо він уже:

- інтегрований у GUI
- має натреновані артефакти
- підтримує backtest / MT5 backtest / live
- використовується як реальний research baseline

Тому новий стек зроблений **не як заміна**, а як окрема паралельна доріжка:

- `Stack family = xlstm_chronos_lab`
- `Scenario = microservice_alpha`

Для прямого порівняння temporal-архітектур тепер є ще:

- `Stack family = xlstm_chronos_lab`
- `Scenario = tcn_benchmark`

Практичний сенс:

- `mamba_style` лишається як Mamba-oriented research baseline
- `xlstm_chronos_lab` стає окремим sandbox для нової Windows-friendly multi-AI архітектури
- обидві гілки можна train/backtest-ити окремо
- артефакти, статуси і bundle-и не змішуються

## 3.2.2. Архітектура паралельної гілки xLSTM + Chronos

Нова гілка будується з 4 логічних рівнів.

### 3.2.2.1. Рівень 1. NLP-сервіс сентименту

Мета:

- швидко прочитати останні фінансові новини
- видати вектор:
  - `news_sentiment_direction`
  - `news_sentiment_confidence`
  - `news_volatility_impact`

Як це працює:

- якщо локальна папка `external_models/finbert` вже існує, сервіс використовує її
- якщо локальної моделі ще нема, але `transformers` доступний і `sentiment_allow_model_download = true`, програма автоматично намагається завантажити `ProsusAI/finbert`
- після успішного першого завантаження модель кешується в `external_models/finbert`
- якщо runtime або модель недоступні, сервіс автоматично переходить у heuristic fallback
- джерелом новин зараз є:
  - `data/news/live_headlines.jsonl`

Формат одного запису:

```json
{"timestamp":"2026-05-27T12:30:00Z","symbols":["XAUUSD","USDJPY"],"title":"Fed surprises with dovish tone","body":"..."}
```

Що важливо:

- це працює як **service-ready architecture**
- тобто сервіс уже можна вмикати/вимикати галочкою і враховувати в backtest
- для live програма тепер має простий новинний ingest і сама може підживлювати `data/news/live_headlines.jsonl`
- auto-refresh news feed виконується тільки коли аналіз іде по майже поточному часу, щоб historical backtest не тягнув інтернет дарма

Ручний запуск ingest:

```powershell
python main.py --mode news-ingest --symbols XAUUSD,EURUSD
```

Після цього стрічка новин збережеться у:

- `data/news/live_headlines.jsonl`

### 3.2.2.2. Рівень 2. Сервіс unsupervised-режимів ринку

Мета:

- визначити, в якому режимі ринку ми зараз:
  - `neutral`
  - `trend`
  - `mean_reversion`
  - `high_volatility`

Поточна реалізація:

- це **unsupervised Gaussian Mixture / clustering service**
- він навчається без цільових label-ів напрямку
- будує latent market-state групи і потім мапить їх у практичні режими

Чому так:

- це стабільний Windows-friendly unsupervised старт
- його можна чесно тренувати, вмикати, вимикати і тестувати
- це безпечніше для production path, ніж намагатись одразу вшити важку HMM/autoencoder-схему без окремої валідації

### 3.2.2.3. Рівень 3. Предиктивне ядро: xLSTM + Chronos

Мета:

- залишити сильний tabular/director стек
- але зробити нову family з явним акцентом на:
  - `xLSTM` як sequence-ядро
  - `Chronos` як foundation forecasting context

Що це означає practically:

- `GRU` і `Mamba` в цьому сценарії за замовчуванням вимкнені
- `Chronos` є основним foundation source
- гілка має окрему family-ідентичність:
  - `xlstm_chronos_lab`

Окремо є ще `TCN Layer`:

- це `Temporal Convolutional Network`
- він додає dilated temporal-convolution sequence block
- працює як ще одна architecture option усередині `multi_arch_stack`
- його найзручніше оцінювати через `Scenario = tcn_benchmark`

### 3.2.2.4. Рівень 4. RL Risk Service

Мета:

- не вирішувати тільки “входимо чи ні”
- а ще дати AI-відповідь на питання:
  - який відсоток ризику дати цій угоді
  - чи варто виконувати її як звичайний market-style вхід
  - чи signal уже сильний enough для `staggered_limit` execution plan

Що важливо:

- сервіс використовує PPO-style policy layer
- він уже дає:
  - `rl_risk_fraction`
  - `rl_execution_score`
  - `rl_order_slices`
  - `rl_execution_style`

Чесний нюанс:

- у поточному MT5 execution path програма ще **не розкладає** реальний live-вхід на кілька limit-ордерів
- тобто зараз `rl_execution_style` і `rl_order_slices` працюють як:
  - runtime/backtest directives
  - risk/execution intelligence
  - коментар для подальшого execution-layer розвитку

А `rl_risk_fraction` уже реально бере участь у розрахунку розміру позиції.

## 3.2.3. Мікросервісна архітектура: як це розкладено по модулях

Нова AI-архітектура винесена в окремий service-layer:

- `serving/market_intelligence/sentiment_service.py`
- `serving/market_intelligence/unsupervised_regime_service.py`
- `serving/market_intelligence/risk_execution_service.py`
- `serving/market_intelligence/orchestrator.py`

Логіка така:

1. `Sentiment Service`
2. `Unsupervised Regime Service`
3. `Predictive Core`
4. `RL Risk Service`
5. `RiskManager / TradeManager`

Тобто:

- AI-сервіси не захардкоджені прямо в один монолітний блок
- їх можна окремо:
  - включати
  - вимикати
  - тренувати
  - оцінювати в backtest

## 3.2.4. Як користуватись гілкою xLSTM + Chronos уже зараз

1. У `Current Stack Summary` вибери:
   - `Scenario = microservice_alpha`
2. Програма сама поставить:
   - `Stack family = xlstm_chronos_lab`
3. Перевір layer-и:
   - `Sequence Models`
   - `xLSTM Layer`
   - `AI Exit Layer`
   - `NLP Sentiment Service`
   - `Unsupervised Regime`
   - `RL Risk Service`
4. Далі:
   - `Train dedicated stack`
   - `Run Python Backtest`
   - `Run MT5 Backtest`
5. Порівнюй окремо з:
   - `Scenario = research`
   - `Stack family = mamba_style`

## 3.2.5. Як оцінювати нові AI-шари чесно

Правильний порядок:

1. `microservice_alpha` з усіма новими AI шарами `OFF`
2. увімкнути лише `NLP Sentiment Service`
3. окремо перевірити лише `Unsupervised Regime`
4. окремо перевірити лише `RL Risk Service`
5. потім перевірити всі разом

Що дивитись:

- `win rate`
- `net pnl`
- `profit factor`
- `drawdown`
- чи зменшилась кількість слабких входів
- чи став розмір позиції здоровішим у важких режимах

## 3.2.6. П'ять найкращих сценаріїв по нових стеках

Якщо потрібно вибрати лише **5 найкращих сценаріїв**, я б рекомендував саме ці:

### 3.2.6.1. `chronos_safe`

Найкращий стартовий сценарій для нового стеку.

Коли використовувати:

- для першого чесного backtest
- для першого обережного live
- коли хочеш мінімум зовнішніх залежностей
- коли хочеш чисте порівняння нового ядра проти `next_gen` або `mamba_style`

Чому він сильний:

- `xLSTM + Chronos`
- `AI Exit`
- `Unsupervised Regime`
- без зайвої агресії

### 3.2.6.2. `chronos_balanced`

Найкращий загальний practical-сценарій нового стеку.

Коли використовувати:

- якщо `chronos_safe` уже показав нормальну стабільність
- якщо хочеш сильніший, але ще керований варіант
- якщо потрібен основний кандидат на новий production-like стек

Чому він сильний:

- `xLSTM + Chronos`
- `AI Exit`
- `Unsupervised Regime`
- `RL Risk Service`

Це мій головний кандидат на **основний новий стек** після базового прогону `chronos_safe`.

### 3.2.6.3. `kronos_finance_lab`

Найкращий finance-native research-сценарій.

Коли використовувати:

- якщо хочеш перевірити, чи зовнішній фінансово-спеціалізований runtime дає щось понад `Chronos`
- якщо тестуєш `XAUUSD`, `EURUSD`, `USDJPY`
- якщо хочеш окремо порівняти внутрішній стек і зовнішній `Kronos`-напрямок

Чому він сильний:

- це найцікавіший зовнішній `proxy_lab` для фінансових рядів
- він уже підключений через external runtime registry
- його легко порівнювати проти `chronos_balanced`

### 3.2.6.4. `tcn_live`

Найкращий сценарій для live-перевірки `TCN`.

Коли використовувати:

- якщо `TCN` уже показав користь у benchmark
- якщо хочеш більш легкий temporal stack
- якщо потрібен live-friendly режим без зайвого news-залежного шуму

Чому він сильний:

- `xLSTM + TCN`
- `AI Exit`
- `Unsupervised Regime`
- простіший і практичний temporal comparison-path

### 3.2.6.5. `microservice_alpha`

Найповніший і найагресивніший новий сценарій.

Коли використовувати:

- для research
- для перевірки максимально повної AI-архітектури
- якщо хочеш подивитися, як стек поводиться з усіма новими сервісами разом

Чому він сильний:

- вмикає одразу нові AI-сервіси
- дає найширший контекст
- найкращий для дослідження майбутнього напрямку системи

Важливий нюанс:

- це не обов'язково перший live-вибір
- це скоріше **найповніший research-режим**

### 3.2.6.6. Практичний порядок запуску

Я б запускав їх саме так:

1. `chronos_safe`
2. `chronos_balanced`
3. `kronos_finance_lab`
4. `tcn_live`
5. `microservice_alpha`

### 3.2.6.7. Що не ввійшло в топ-5, але теж корисне

- `news_sentiment_alpha`
  - дуже корисний, якщо в тебе стабільно працює `news ingest` і є локальний `FinBERT`
  - але він більш залежний від новинного потоку, тому я не ставлю його в базовий топ-5

- `tcn_benchmark`
  - дуже корисний для чистого A/B порівняння архітектур
  - але це радше інструмент benchmark-а, ніж один із 5 головних бойових сценаріїв

## 3.2.6A. Усі сценарії: що означає кожен і коли його запускати

Нижче зібрані **всі сценарії**, які зараз є в програмі.

Правильний спосіб запуску будь-якого сценарію:

1. Відкрити `Layers`
2. У `Scenario` вибрати потрібний сценарій
3. Натиснути `Apply scenario`
4. Запустити `Train dedicated stack`
5. Потім:
   - `Run Python Backtest`
   - `Run MT5 Backtest`
6. І лише після цього думати про `Start live`

### 3.2.6A.1. Сценарії сімейства `current`

#### 3.2.6A.1.1. `current_safe`

- Найпростіший і найлегший baseline.
- Без deep sequence stack.
- Добрий для швидкої перевірки:
  - чи символ узагалі торгується адекватно
  - чи не зламана базова логіка
  - чи варто взагалі порівнювати складніші стекі

Коли використовувати:

- коли потрібен чистий baseline
- коли хочеш швидкий backtest без важких AI-шарів

### 3.2.6A.2. Сценарії сімейства `next_gen`

#### 3.2.6A.2.1. `safe`

- Головний обережний advanced-сценарій старшого стеку.
- Використовує:
  - deep stack
  - `TimesFM only`
  - `Strict risk`
- Це хороший сценарій для practical live-first роботи.

Коли використовувати:

- якщо хочеш сильніший стек, але без нового `xlstm_chronos_lab`
- якщо потрібен надійний advanced-кандидат

#### 3.2.6A.2.2. `balanced`

- Посилена версія `safe`.
- Додає:
  - `ensemble`
  - повніший foundation context
- Сильніший, але важчий.

Коли використовувати:

- для research
- для порівняння з `safe`
- коли хочеш максимум із `next_gen`

#### 3.2.6A.2.3. `research`

- Research-режим для `mamba_style`.
- Контрольований сценарій із:
  - `TimesFM only`
  - строгим risk-контуром
- Найкраще підходить для експериментів і порівнянь, а не як перший live-кандидат.

Коли використовувати:

- якщо тестуєш `mamba_style`
- якщо хочеш окремо оцінити research-гілку проти `next_gen` або `xlstm_chronos_lab`

### 3.2.6A.3. Сценарії сімейства `xlstm_chronos_lab`

#### 3.2.6A.3.1. `chronos_safe`

- Найкращий новий practical стартовий сценарій.
- Використовує:
  - `xLSTM + Chronos`
  - `AI Exit`
  - `Unsupervised Regime`
- Не залежить від news feed і не включає RL-ризик.

Коли використовувати:

- як перший сценарій нового стеку
- як стартовий кандидат для live

#### 3.2.6A.3.2. `chronos_balanced`

- Посилена версія `chronos_safe`.
- Додає:
  - `RL Risk Service`
- Це один із найкращих сценаріїв, якщо хочеш сильніший, але ще практичний стек.

Коли використовувати:

- після `chronos_safe`
- якщо хочеш основний новий бойовий сценарій

#### 3.2.6A.3.3. `microservice_alpha`

- Найповніший новий AI-сценарій.
- Вмикає:
  - `Sentiment Service`
  - `Unsupervised Regime`
  - `RL Risk`
  - `AI Exit`
- Це вже сценарій під повну мікросервісну AI-архітектуру.

Коли використовувати:

- для research
- для глибоких порівнянь
- для перевірки повної AI-схеми

#### 3.2.6A.3.4. `news_sentiment_alpha`

- Новинний сценарій.
- Основний акцент:
  - `FinBERT sentiment`
  - regime context
- Найкраще показує себе там, де макро-новини реально рухають ринок.

Коли використовувати:

- для `XAUUSD`
- для `USDJPY`
- коли хочеш перевірити користь news/NLP шару

#### 3.2.6A.3.5. `tcn_benchmark`

- Чистий benchmark-сценарій.
- Створений для чесного порівняння:
  - `xLSTM`
  - `xLSTM + TCN`
- Тут немає зайвих додаткових AI-шарів.

Коли використовувати:

- для A/B тесту архітектури
- для оцінки, чи TCN реально щось додає

#### 3.2.6A.3.6. `tcn_live`

- Обережний live-варіант для `TCN`.
- Використовує:
  - `xLSTM + TCN`
  - `AI Exit`
  - `Unsupervised Regime`
- Без news і без RL-залежності.

Коли використовувати:

- якщо `tcn_benchmark` показав користь
- якщо хочеш перевірити TCN ближче до live

#### 3.2.6A.3.7. `kronos_finance_lab`

- Finance-native lab через зовнішній `Kronos`.
- Основа:
  - збалансований core
  - `AI Exit`
  - `RL Risk`
- Добрий сценарій для перевірки, чи financial-specialist runtime дає перевагу.

Коли використовувати:

- після `chronos_balanced`
- для перевірки зовнішнього financial runtime

#### 3.2.6A.3.8. `chronosx_covariate_lab`

- Сценарій у стилі `ChronosX`.
- Акцент на:
  - covariates
  - news
  - regime
  - RL
- Підходить для дослідження зовнішніх факторів і контексту.

Коли використовувати:

- для research
- коли хочеш тестувати зовнішні фактори, а не тільки ціну

#### 3.2.6A.3.9. `fincast_finance_lab`

- Financial TSFM lab.
- Зроблений більш обережним у плані виходів і збереження капіталу.
- Це хороший сценарій для порівняння із `chronos_balanced`.

Коли використовувати:

- якщо хочеш більш фінансово-спеціалізований TSFM напрямок
- якщо хочеш порівняти `FinCast` проти `Chronos`

#### 3.2.6A.3.10. `moirai_moe_prob_lab`

- Probabilistic/MoE сценарій.
- Використовує:
  - `Moirai only`
  - `RL Risk`
  - `AI Exit`
- Більш research-oriented, ніж live-first.

Коли використовувати:

- якщо хочеш тестувати імовірнісний foundation runtime
- для порівняння з `chronos_balanced` і `kronos_finance_lab`

#### 3.2.6A.3.11. `sundial_prob_lab`

- Ще один probabilistic lab.
- Більш обережний за `moirai_moe_prob_lab`.
- Без RL-шару, з сильнішим акцентом на обережний regime/risk контекст.

Коли використовувати:

- для спокійного probabilistic research
- якщо хочеш менш агресивний lab

#### 3.2.6A.3.12. `timemoe_scale_lab`

- Scale-oriented MoE сценарій.
- Основа:
  - `xLSTM + TCN`
  - `RL Risk`
- Підходить для перевірки важчого зовнішнього MoE runtime.

Коли використовувати:

- для масштабних research-порівнянь
- якщо хочеш оцінити heavier MoE runtime

#### 3.2.6A.3.13. `tirex_xlstm_lab`

- TiRex-inspired xLSTM lab.
- Використовує:
  - `Chronos` context
  - `AI Exit`
  - optional regime overlay
- Це ще один варіант xLSTM-oriented зовнішнього сценарію.

Коли використовувати:

- якщо хочеш окремо порівняти TiRex-style підхід
- як додатковий benchmark проти `chronos_safe`

### 3.2.6A.4. Практична порада: з яких сценаріїв починати

Якщо не хочеш тонути у великій кількості варіантів, стартуй так:

1. `current_safe`
2. `safe`
3. `chronos_safe`
4. `chronos_balanced`
5. `kronos_finance_lab`

Якщо потрібен новинний режим:

- `news_sentiment_alpha`

Якщо треба перевірити TCN:

- `tcn_benchmark`
- потім `tcn_live`

## 3.2.7. Зовнішні forecasting runtime-и: що вже підключено

У боті тепер є окремий шар для зовнішніх forecasting-оточень, які лежать у:

- `D:\MT5_robot\00__Forecasting Plus\.model_envs`

Важливо:

- це зараз **не прямий unified inference layer** для всіх моделей
- це **керований lab-runtime registry**
- він показує:
  - який зовнішній runtime вибраний
  - чи його env реально готовий
  - який це тип інтеграції:
    - `proxy_lab`
    - `parity_reference`

Що це означає:

- `proxy_lab`
  - бот використовує найближчий стабільний внутрішній стек як основу
  - а зовнішній runtime фіксується як окремий research/lab-напрямок
  - це чесний спосіб порівнювати нові ідеї, не ламаючи live-архітектуру

- `parity_reference`
  - зовнішнє оточення використовується як reference/env-перевірка
  - не як окремий production-мозок

Доступні зовнішні runtime-и:

1. `chronosx`
   - ціль: covariates / зовнішні фактори поверх `Chronos`
   - рекомендований сценарій: `chronosx_covariate_lab`

2. `kronos`
   - ціль: finance-native candlestick research
   - рекомендований сценарій: `kronos_finance_lab`

3. `fincast_tsfm`
   - ціль: financial TSFM research
   - рекомендований сценарій: `fincast_finance_lab`

4. `moirai_moe`
   - ціль: probabilistic / MoE напрямок
   - рекомендований сценарій: `moirai_moe_prob_lab`

5. `sundial`
   - ціль: probabilistic research
   - рекомендований сценарій: `sundial_prob_lab`

6. `timemoe`
   - ціль: scale-up / MoE experimentation
   - рекомендований сценарій: `timemoe_scale_lab`

7. `tirex`
   - ціль: xLSTM-oriented external runtime
   - рекомендований сценарій: `tirex_xlstm_lab`

8. `timesfm_env`
   - ціль: parity/reference env
   - використовується більше як зовнішній reference, а не окремий lab-сценарій

Як цим користуватись:

1. У `Current Stack Summary` вибери один із сценаріїв:
   - `kronos_finance_lab`
   - `chronosx_covariate_lab`
   - `fincast_finance_lab`
   - `moirai_moe_prob_lab`
   - `sundial_prob_lab`
   - `timemoe_scale_lab`
   - `tirex_xlstm_lab`
2. Натисни `Apply scenario`.
3. Подивись у `Backtest Help`:
   - який `External runtime lab` обрано
   - який у нього `status`
   - який у нього `integration`
4. Далі запускай:
   - `Train dedicated stack`
   - `Run Python Backtest`
   - `Run MT5 Backtest`

Важливий чесний нюанс:

- якщо runtime показаний як `ready`, це означає:
  - env знайдений
  - Python усередині env є
  - ключові модулі знаходяться
- це **не означає**, що кожна з цих моделей уже повністю вшита у внутрішній unified inference path бота

Тобто:

- `ready` = зовнішнє оточення готове до подальшої глибшої інтеграції
- `proxy_lab` = новий сценарій уже можна чесно ганяти як research stack comparison

## 3.3. Що означають ключові налаштування під стеком

## 3.3.1. Як читати блок `Current Stack Summary`

У верхній частині вкладки `Layers` є блок `Current Stack Summary`.

Він керує не однією окремою моделлю, а всією архітектурою поточного стеку:

- який `Stack family` використовується
- який `Scenario` застосовується
- який `Layer preset` накладається
- який `Sequence backend` працює
- який `Foundation mode` додає forecasting context
- чи працює `Strict risk gate`

Правильний порядок роботи з цим блоком:

1. вибрати `Stack family`
2. вибрати `Scenario`
3. натиснути `Apply scenario`
4. якщо треба, уточнити `Layer preset`
5. якщо треба, вручну підкоригувати layer-и нижче
6. тільки після цього запускати:
   - `Train dedicated stack`
   - `Run Python Backtest`
   - `Run MT5 Backtest`

### 3.3.1.1. `Stack family`

Це сімейство архітектури, тобто головний тип стеку.

Доступні варіанти:

- `current`
  - найпростіший і найлегший baseline
  - хороший для стабільного старту і простого live

- `next_gen`
  - основний advanced production-like стек
  - хороший practical вибір для серйозного live

- `mamba_style`
  - research-гілка з Mamba-oriented логікою
  - підходить для досліджень і порівнянь

- `xlstm_chronos_lab`
  - нова Windows-friendly гілка
  - орієнтована на `xLSTM / TCN / Chronos` і нові AI-сервіси

Просте правило:

- якщо потрібен baseline: `current`
- якщо потрібен найкращий practical advanced стек: `next_gen`
- якщо потрібен Mamba research: `mamba_style`
- якщо потрібен новий xLSTM/Chronos стек: `xlstm_chronos_lab`

### 3.3.1.2. `Scenario`

`Scenario` це готовий бойовий рецепт.

Він одразу задає:

- `Stack family`
- `Layer preset`
- ключові `ON/OFF` layer-и
- `Sequence backend`
- `Foundation mode`
- `Advanced router`
- `Strict risk gate`

Приклади:

- `current_safe`
- `safe`
- `balanced`
- `research`
- `chronos_safe`
- `chronos_balanced`
- `news_sentiment_alpha`
- `tcn_benchmark`
- `tcn_live`
- `microservice_alpha`

Важливо:

- `Scenario` ширший за `Layer preset`
- якщо ти міняєш сценарій, то фактично міняєш увесь стек
- після серйозної зміни сценарію краще вважати, що потрібен retrain

### 3.3.1.3. `Apply scenario`

Ця кнопка застосовує вибраний `Scenario`.

Що відбувається:

- підставляється потрібний `Stack family`
- змінюється базовий `Layer preset`
- виставляються потрібні toggle-и
- оновлюються:
  - `Sequence backend`
  - `Foundation mode`
  - `Advanced router`
  - `Strict risk gate`

Практика:

- вибрав `chronos_balanced`
- натиснув `Apply scenario`
- лише потім дивишся, що реально увімкнулось

### 3.3.1.4. `Layer preset`

`Layer preset` це готовий локальний набір layer-ів і параметрів.

Він зазвичай визначає:

- які layer-и `ON/OFF`
- поріг `ml_probability_threshold`
- `sequence_blend_weight`
- `sequence_length`
- `take_profit_multiple`
- `atr_stop_multiple`
- частину deep training налаштувань

Приклади preset-ів:

- `legacy_safe`
- `deep_hud_stack`
- `xlstm_chronos_safe`
- `xlstm_chronos_balanced`
- `finbert_event_alpha`
- `xlstm_tcn_xgb`
- `xlstm_tcn_live`
- `mamba_xlstm_xgb`
- `mamba_gru_xgb`
- `xlstm_gru_xgb`

Різниця:

- `Scenario` = рецепт усієї архітектури
- `Layer preset` = готова комбінація layer-ів і робочих параметрів

### 3.3.1.5. `Apply preset`

Ця кнопка застосовує вибраний `Layer preset`.

Коли це корисно:

- для A/B тестів
- для швидкого перемикання між stack-комбінаціями
- коли family вже правильна, але хочеться змінити саме layer-композицію

### 3.3.1.6. `Backtest presets`

Ця кнопка запускає або готує серію preset-based перевірок.

Для чого вона:

- швидко порівняти кілька готових preset-ів
- знайти, який preset кращий на одному символі й одному періоді
- не клацати кожен стек вручну по одному

### 3.3.1.7. `Sequence backend`

Це engine, який виконує sequence-логіку.

Типові варіанти:

- `torch_lstm`
- `multi_arch_stack`
- `keras_lstm`
- `keras_transformer`

Що означають:

- `torch_lstm`
  - легший і простіший шлях
  - корисний для baseline-перевірок

- `multi_arch_stack`
  - головний сучасний backend
  - може комбінувати:
    - `xLSTM`
    - `TCN`
    - `GRU`
    - `Mamba`
  - це найважливіший backend для нових стеків

- `keras_lstm`
  - legacy/альтернативний шлях

- `keras_transformer`
  - експериментальніший sequence runtime

Рекомендація:

- для `next_gen`, `mamba_style`, `xlstm_chronos_lab` майже завжди використовуй `multi_arch_stack`
- `torch_lstm` лишай для легких baseline-тестів

### 3.3.1.8. `Advanced router`

Це логіка, яка допомагає стеку інтерпретувати контекст ринку.

Типові варіанти:

- `heuristic`
- `trend_strength`
- `volatility_balance`
- `disabled`

Що означають:

- `heuristic`
  - найздоровіший default
  - збалансований старт

- `trend_strength`
  - сильніший акцент на трендову поведінку

- `volatility_balance`
  - сильніший акцент на volatility-aware routing

- `disabled`
  - без додаткового router-контексту

Рекомендація:

- якщо не впевнений: `heuristic`
- `disabled` використовуй тільки для чистих comparison-тестів

### 3.3.1.9. `Foundation mode`

Це які foundation forecasting-моделі підмішуються в стек.

Типові режими:

- `disabled`
- `timesfm_only`
- `chronos_only`
- `moirai_only`
- `all`
- `timesfm_chronos`
- `timesfm_moirai`
- `chronos_moirai`

Що означають:

- `disabled`
  - без foundation context

- `timesfm_only`
  - легший і стабільний foundation-layer

- `chronos_only`
  - головний foundation-режим для `xlstm_chronos_lab`

- `moirai_only`
  - окрема foundation-гілка

- `all`
  - максимальний context
  - важчий у train/live

Практика:

- `next_gen`
  - старт: `timesfm_only`

- `mamba_style`
  - старт: `timesfm_only`

- `xlstm_chronos_lab`
  - старт: `chronos_only`

- `all`
  - тільки після baseline-порівняння

### 3.3.1.10. `Strict risk gate`

Це один із найважливіших risk-фільтрів.

Що він робить:

- навіть якщо модель каже `BUY` або `SELL`
- gate може сказати:
  - сигнал занадто слабкий
  - режим занадто ризиковий
  - краще залишити `HOLD`

Тобто:

- це не окрема predictive-model
- це строгий фільтр безпеки поверх AI-рішення

Коли тримати `ON`:

- майже завжди для live
- майже завжди для practical backtest

Коли можна `OFF`:

- лише для research
- коли хочеш перевірити “голої” модельної логіки без risk-фільтра

Де керується:

- вкладка `Layers`
- блок `Current Stack Summary`
- картка `4. Risk gate`
- галочка `Strict risk gate`

Додаткове місце:

- вкладка `Training`
- секція `Setup`
- галочка `Strict risk gate`

Як читати галочку:

- галочка стоїть: `Strict risk gate = ON`
- галочка знята: `Strict risk gate = OFF`

Важливо:

- якщо після ручної зміни натиснути `Apply scenario` або `Apply preset`, сценарій може знову виставити `Strict risk gate` у своє дефолтне значення
- правильний порядок для ручного тесту: спочатку `Apply scenario`, потім вручну зміни `Strict risk gate`, потім `Save layer settings`

Які параметри впливають на поведінку `Strict risk gate`:

- `Max DD %`
  - максимальна дозволена просадка
  - чим нижче значення, тим обережніше поводиться система

- `Risk %`
  - ризик на одну угоду
  - високий ризик робить слабкі сигнали небезпечнішими

- `Entry confidence`
  - мінімальна впевненість входу
  - якщо confidence високий, кількість угод може різко впасти

- `Profit-lock trigger %`
  - рівень прибутку, після якого система починає сильніше захищати накопичений результат

- `Profit-lock giveback %`
  - скільки прибутку дозволено віддати назад перед захисним режимом

- ATR / stop distance
  - якщо стоп виходить нелогічний, занадто близький, занадто далекий або ATR некоректний, вхід може бути заблокований

- market regime / volatility context
  - у режимах паніки, різкого volatility expansion, manipulation або news regime фільтр стає суворішим

- spread / slippage
  - погані умови виконання можуть зменшити або заблокувати вхід

Практична порада:

- для live краще тримати `Strict risk gate = ON`
- для діагностики малого числа угод можна зробити один A/B-тест з `Strict risk gate = OFF`
- якщо після вимкнення кількість угод різко росте, це означає, що проблема не в моделі, а в risk-gate або суміжних фільтрах
- не переходь у live з `Strict risk gate = OFF`, доки окремий backtest не покаже, що ризик контрольований

### 3.3.1.11. Як цим користуватись на практиці

#### 3.3.1.11.1. Варіант 1. Хочу просто хороший новий стек

1. `Stack family = xlstm_chronos_lab`
2. `Scenario = chronos_safe`
3. `Apply scenario`
4. `Train dedicated stack`
5. `Run Python Backtest`
6. `Run MT5 Backtest`
7. якщо все добре, думай про live

#### 3.3.1.11.2. Варіант 2. Хочу сильніший новий стек

1. `Stack family = xlstm_chronos_lab`
2. `Scenario = chronos_balanced`
3. `Apply scenario`
4. retrain
5. backtest
6. compare vs `chronos_safe`

#### 3.3.1.11.3. Варіант 3. Хочу тестувати FinBERT

1. `Stack family = xlstm_chronos_lab`
2. `Scenario = news_sentiment_alpha`
3. `Apply scenario`
4. переконайся, що працює news feed
5. retrain
6. backtest

#### 3.3.1.11.4. Варіант 4. Хочу перевірити користь TCN

1. `Stack family = xlstm_chronos_lab`
2. `Scenario = tcn_benchmark`
3. `Apply scenario`
4. retrain
5. backtest
6. compare vs `chronos_safe`

#### 3.3.1.11.5. Варіант 5. Хочу TCN вже ближче до live

1. `Stack family = xlstm_chronos_lab`
2. `Scenario = tcn_live`
3. `Apply scenario`
4. retrain
5. backtest
6. якщо стабільно, можна думати про live

Найздоровіше правило:

- не міняй одночасно:
  - `Scenario`
  - `Layer preset`
  - `Foundation mode`
  - `Sequence backend`
- і не оцінюй усе це як одну зміну

Правильніше:

1. змінюєш одну велику річ
2. retrain
3. Python backtest
4. MT5 backtest
5. порівняння

`Sequence backend`

- визначає, який deep sequence backend використовувати
- для сучасних стеків правильний вибір зазвичай:
  - `multi_arch_stack`

`Advanced router`

- допомагає директору зрозуміти режим ринку
- найздоровіший стартовий варіант:
  - `heuristic`

`Foundation mode`

- вмикає або вимикає foundation forecasting context
- основні режими:
  - `disabled`
  - `timesfm_only`
  - `all`

Простий сенс:

- `disabled`
  - без foundation контексту

- `timesfm_only`
  - легший і чистіший варіант
  - найкращий старт для `mamba_style`
  - дуже хороший стартовий режим і для `next_gen`

- `all`
  - `TimesFM + Chronos + Moirai`
  - максимально повний foundation режим
  - важчий у train/live

`Strict risk gate`

- додатковий risk-фільтр
- він може не пустити угоду навіть тоді, коли модель хоче `BUY` або `SELL`
- у більшості випадків його краще тримати `ON`

## 3.4. Призначення кожного layer-а

### Базові data / labeling layer-и

`Legacy Signal Pipeline`

- старий стабільний сигнальний шлях
- корисний як baseline і як запасний сумісний контур

`Modular Feature Pipeline`

- сучасний modular конструктор ознак
- рахує engineered features і є основою нового стеку

`Triple Barrier`

- формує labels через бар’єри, а не через примітивний рух ціни
- ближче до реального трейдингу

`Meta-labeling`

- допомагає моделі вчитися не тільки напрямку, а й тому, чи варто взагалі входити

`Sample Weighting`

- дає важливішим прикладам більшу вагу під час train

### Управління моделями

`Model Registry`

- зберігає metadata, status і артефакти натренованих моделей
- корисно майже завжди тримати `ON`

### Sequence / temporal layer-и

`Sequence Models`

- вмикає часовий deep-шар як клас
- якщо він `OFF`, sequence-частина у фінальному рішенні не бере участі

`xLSTM Layer`

- temporal block у стилі sLSTM/xLSTM
- добре ловить часові патерни

`GRU Layer`

- легший рекурентний sequence-блок
- практичний і часто дуже корисний

`Mamba Layer`

- сучасний state-space / Mamba-style sequence-блок
- особливо доречний для `next_gen` і `mamba_style`

### Fusion / director layer-и

`XGBoost Stacker`

- агрегує outputs deep sequence-моделей не простим середнім, а stacker-ом
- один із найважливіших layer-ів advanced стеку

`Ensemble Layer`

- додає змішування CatBoost, XGBoost, RandomForest та інших табличних outputs
- сильний додатковий ensemble-рівень, але не обов’язковий для першого стабільного запуску

### Experimental / reserve layer-и

`Regime ML`

- окремий ML-based regime classifier
- класифікує режим ринку як:
  - `trend`
  - `mean_reversion`
  - `neutral`
  - `high_volatility`
- може підміняти heuristic regime, якщо його власна впевненість достатньо висока
- найкраще тестувати як окремий `ON/OFF` layer через backtest

`AI Exit Layer`

- окремий hold/exit AI-шар
- не шукає новий напрямок, а оцінює:
  - чи варто взагалі входити в угоду
  - чи варто тримати вже відкриту угоду далі
- впливає на:
  - фільтрацію слабких входів
  - раннє закриття слабких або “видихлих” угод
- працює в:
  - `live`
  - `Python backtest`
  - `MT5 backtest replay`
- теж найкраще оцінювати як окремий `ON/OFF` layer

`FinRL Layer`

- reinforcement learning policy blend
- важкий і експериментальний шар
- без окремого дослідження краще тримати `OFF`

`ONNX Inference`

- runtime/scoring optimization layer
- більше про inference-путь, ніж про покращення якості сигналу

`Gann Research Layer`

- окремий optional research-layer
- може працювати:
  - `standalone`
  - `stacked`
- за замовчуванням краще тримати `OFF`, а вмикати лише як окремий контрольований експеримент

## 3.5. Які layer-и найважливіші

Найважливіші для сучасного стеку:

- `Modular Feature Pipeline`
- `Triple Barrier`
- `Meta-labeling`
- `Sample Weighting`
- `Sequence Models`
- `xLSTM Layer`
- `GRU Layer`
- `Mamba Layer`
- `XGBoost Stacker`

Середньої важливості:

- `Model Registry`
- `Ensemble Layer`

Поки що experimental / другорядні:

- `Regime ML`
- `AI Exit Layer`
- `FinRL Layer`
- `ONNX Inference`
- `Gann Research Layer`

## 3.6. Коли обов’язково треба перетренувати модель

Якщо змінюються layer-и, що впливають на features або model stack, це вже **нова модель**, а не стара.

Краще вважати, що retrain потрібен, якщо ви:

- вмикаєте або вимикаєте `Gann`
- вмикаєте або вимикаєте `Modular Feature Pipeline`
- вмикаєте або вимикаєте `Sequence Models`
- додаєте або знімаєте `xLSTM / GRU / Mamba`
- вмикаєте або вимикаєте `XGBoost Stacker`
- змінюєте `Foundation mode`
- вмикаєте або вимикаєте `Regime ML`
- вмикаєте або вимикаєте `AI Exit Layer`

Просте правило:

- серйозно змінили layers або foundation/routing
- значить треба новий `Train dedicated stack`

## 3.7. Готові практичні конфігурації

### Safe

Найкращий старт для спокійного live:

- `Stack family = next_gen`
- `Scenario = safe`
- `Sequence backend = multi_arch_stack`
- `Advanced router = heuristic`
- `Foundation mode = timesfm_only`
- `Strict risk gate = ON`

Layer-и:

- `Legacy Signal Pipeline = ON`
- `Modular Feature Pipeline = ON`
- `Triple Barrier = ON`
- `Meta-labeling = ON`
- `Sample Weighting = ON`
- `Model Registry = ON`
- `Sequence Models = ON`
- `xLSTM Layer = ON`
- `GRU Layer = ON`
- `Mamba Layer = ON`
- `XGBoost Stacker = ON`
- `Ensemble Layer = OFF`
- `Regime ML = OFF`
- `FinRL Layer = OFF`
- `ONNX Inference = OFF`
- `Gann Research Layer = OFF`

### Current Safe

Для простого і стабільного baseline:

- `Stack family = current`
- `Scenario = current_safe`
- `Sequence backend = torch_lstm`
- `Foundation mode = disabled`
- `Strict risk gate = ON`

Layer-и:

- `Legacy Signal Pipeline = ON`
- `Modular Feature Pipeline = ON`
- `Triple Barrier = ON`
- `Meta-labeling = ON`
- `Sample Weighting = ON`
- `Model Registry = ON`
- `Sequence Models = OFF`
- `xLSTM Layer = OFF`
- `GRU Layer = OFF`
- `Mamba Layer = OFF`
- `XGBoost Stacker = ON`
- `Ensemble Layer = OFF`
- `Regime ML = OFF`
- `FinRL Layer = OFF`
- `ONNX Inference = OFF`
- `Gann Research Layer = OFF`

### Balanced

Сильніший advanced practical режим:

- `Stack family = next_gen`
- `Scenario = balanced`
- `Sequence backend = multi_arch_stack`
- `Advanced router = heuristic`
- `Foundation mode = all`
- `Strict risk gate = ON`

Layer-и:

- такі самі базові, як у `Safe`
- але:
  - `Ensemble Layer = ON`

### Research

Для дослідження Mamba-2:

- `Stack family = mamba_style`
- `Scenario = research`
- `Sequence backend = multi_arch_stack`
- `Advanced router = heuristic`
- `Foundation mode = timesfm_only`
- `Strict risk gate = ON`

Layer-и:

- базові modern layer-и `ON`
- `Ensemble Layer = OFF`
- `Regime ML = OFF`
- `FinRL Layer = OFF`
- `ONNX Inference = OFF`
- `Gann Research Layer = OFF` на першому train

## 3.8. Практичний порядок роботи зі стеком

Найздоровіший порядок такий:

1. Оберіть `Stack family`
2. Оберіть `Scenario`
3. За потреби уточніть `Layer preset`
4. Не міняйте одразу все вручну
5. Запустіть `Train dedicated stack`
6. Перевірте `Run Python Backtest`
7. Перевірте `Run MT5 Backtest`
8. Лише після цього переходьте до `Start live`

Просте правило:

- `Python Backtest` = швидкий research filter
- `MT5 Backtest` = більш реалістичний execution filter
- `Live` = фінальна перевірка

У верхній частині головного вікна є `Progress` bar.

Він показує прогрес для:

- завантаження символів
- Python backtest
- запуску MT5 tester
- навчання dedicated stack
- підготовки live engine
- live cycle / очікування між циклами

## 3.9. Як правильно тренувати модель крок за кроком

Нижче найправильніший і найменш болючий спосіб навчати модель у цій програмі.

Головний принцип:

- одна модель = один символ + один таймфрейм + один стек + один сценарій

Приклади:

- `XAUUSD / M15 / next_gen / safe`
- `EURUSD / M15 / current / current_safe`
- `XAUUSD / M15 / mamba_style / research`

Якщо ви міняєте щось із цього списку, це вже **інша модель**, і її треба тренувати окремо.

### Крок 1. Підготуйте символ

Перед навчанням:

1. Підключіть програму до MT5
2. Дочекайтесь, поки `Market Watch` заповниться
3. Виберіть **рівно один** символ

Важливо:

- `Train dedicated stack` треба запускати для одного символу
- не треба виділяти одразу `XAUUSD` і `EURUSD`
- для кожного символу буде своя окрема модель

### Крок 2. Виберіть таймфрейм

Далі виберіть `Timeframe`.

Найчастіше для цього бота:

- `M15`

Чому:

- під нього вже добре налаштовані основні ланцюжки train / backtest / live
- він достатньо швидкий, але не такий шумний, як дрібні таймфрейми

### Крок 3. Виберіть стек і сценарій

Спочатку у вкладці `Layers` вибираєте:

- `Stack family`
- `Scenario`

Найпростіше правило:

- `current + current_safe`
  - якщо хочете найпростіший і найлегший baseline
- `next_gen + safe`
  - якщо хочете найкращий практичний старт
- `next_gen + balanced`
  - якщо хочете повніший і сильніший advanced стек
- `mamba_style + research`
  - якщо хочете досліджувати Mamba-2

Дуже важливо:

- спочатку обирайте `Scenario`
- не вмикайте руками багато layer-ів одразу
- краще стартувати з готового сценарію, а не з хаотичного ручного набору

### Крок 4. Виставте train-вікно

У `Training Workspace` задайте:

- `Train start`
- `Train end`

Просте правило:

- train-період має бути достатньо довгим
- але не настільки старим, щоб брокер уже не віддавав історію

Практично:

- для першого train часто добре:
  - `2024-01-01 -> 2026-01-01`
- якщо символ новий або історія коротша:
  - беріться за більш пізню дату старту

Якщо програма пише щось типу:

- `Cannot fetch rates range`
- `Invalid params`

це найчастіше означає:

- для цього символу на цьому брокері нема такої глибокої історії
- треба змістити `Train start` ближче до сьогодення

### Крок 5. Налаштуйте train-параметри

У `Training Workspace` є поля типу:

- `Device`
- `Epochs`
- `Batch`
- `GPU batch`
- `CPU batch`
- `Seq length`
- `Hidden size`
- `Min samples`
- `Deep TFs`
- `Use AMP`

Що вони означають просто:

- `Device`
  - де тренувати: `cpu`, `cuda` або `auto`
- `Epochs`
  - скільки разів deep-модель проходить по даних
- `Batch`
  - скільки прикладів обробляти за один крок
- `Seq length`
  - скільки останніх барів бачить sequence-модель
- `Hidden size`
  - ширина внутрішнього представлення deep-моделі
- `Min samples`
  - мінімум прикладів, нижче якого train можуть пропустити
- `Deep TFs`
  - які додаткові таймфрейми брати як multi-timeframe context
- `Use AMP`
  - змішана точність для швидшого GPU-train

Якщо не хочете ускладнювати, нормальний стартовий орієнтир такий:

- `Device = auto`
- `Epochs = 12`
- `Batch = 64`
- `GPU batch = 64`
- `CPU batch = 64`
- `Seq length = 48`
- `Min samples = 200`
- `Deep TFs = M15, M30, H1, H4, D1`
- `Use AMP = ON`

Для `next_gen` зазвичай достатньо:

- `Hidden size = 32`

Для `mamba_style` частіше логічніше:

- `Hidden size = 64`

### Крок 6. Перевірте foundation і risk options

Перед стартом train подивіться ще на:

- `Foundation mode`
- `Advanced router`
- `Strict risk gate`

Найздоровіші стартові варіанти:

- для `next_gen`
  - `Foundation mode = timesfm_only`
  - `Advanced router = heuristic`
  - `Strict risk gate = ON`

- для `mamba_style`
  - `Foundation mode = timesfm_only`
  - `Advanced router = heuristic`
  - `Strict risk gate = ON`

- для `current`
  - найчастіше foundation можна лишити `disabled`

### Крок 7. Запустіть `Train dedicated stack`

Після цього програма сама виконує ланцюжок:

1. бере історію з MT5
2. збирає `source manifest`
3. будує `training dataset`
4. рахує features
5. готує labels
6. тренує `CatBoost`
7. тренує `Tree Ensemble`
8. якщо ввімкнений deep stack:
   - тренує `xLSTM`
   - тренує `GRU`
   - тренує `Mamba`
9. якщо це `mamba_style`:
   - окремо тренує `mamba2_core`
10. збирає фінальний director / stack
11. пише status file і report

Простою мовою:

- вам не треба вручну запускати кожну частину
- `Train dedicated stack` запускає весь конвеєр сам

### Крок 8. Дивіться прогрес правильно

Під час навчання дивіться:

- `Progress`
- `Training Monitor`
- `Training log`
- popup/status повідомлення після завершення

Що вважати нормою:

- спочатку йде підготовка даних
- потім можуть швидко з'явитися артефакти `CatBoost` і `trees`
- deep-частина часто займає найдовше

Що не треба лякатися:

- train не завжди рівномірно рухається
- інколи дані готуються довго, а потім етапи проходять швидше

### Крок 9. Перевірте результат після train

Після завершення обов'язково перевіряйте:

- `Refresh model status`
- `Open last report`
- `Open status file`

Що ви хочете побачити:

- `status = trained`
- або хоча б зрозумілий partial result без критичних збоїв

Де лежать результати:

- status:
  - `models\catalog\<family>\<SYMBOL>_<TF>_stack_status.json`
- моделі:
  - `models\families\<family>\...`
- звіт:
  - `research\reports\multi_model_train_report_*.json`

### Крок 10. Не переходьте одразу в live

Після train правильний порядок такий:

1. `Run Python Backtest`
2. `Run MT5 Backtest`
3. лише потім `Start live`

Чому:

- train каже, що модель зібралась
- Python backtest каже, чи ідея взагалі жива
- MT5 backtest каже, чи execution ближчий до реальності
- live уже перевіряє справжній ринок

### Коли обов'язково треба тренувати заново

Переtrain потрібен, якщо ви:

- змінили `Stack family`
- змінили `Scenario`
- увімкнули або вимкнули важливі layer-и
- змінили `Foundation mode`
- змінили `Sequence backend`
- змінили stack для іншого символу
- змінили таймфрейм

Просте правило:

- новий символ = новий train
- новий timeframe = новий train
- інший стек або сценарій = новий train

### Коли можна не тренувати заново

Не треба новий train лише через зміну:

- `Risk %`
- `Initial deposit`
- `Entry confidence`
- `SL / TP` множників
- MT5 логіна або рахунку

Це впливає на:

- execution
- risk
- live/backtest поведінку

але не змінює самі ваги моделі.

### Найтиповіші помилки під час навчання

1. Тренувати одразу кілька символів
   - так не треба

2. Вмикати багато experimental layer-ів одразу
   - потім важко зрозуміти, що реально допомогло

3. Одразу після train запускати live
   - без backtest це занадто ризиковано

4. Плутати old model і new stack
   - якщо змінили стек, це вже не та сама модель

5. Гнатися за "найважчим" режимом
   - важчий стек не завжди кращий

### Найздоровіший навчальний шлях для простої людини

Якщо хочете без хаосу, робіть так:

1. Виберіть один символ
2. Виберіть `M15`
3. У `Layers` поставте сценарій:
   - `current_safe`
   - або `safe`
   - або `research`
4. У `Training Workspace` задайте train dates
5. Натисніть `Train dedicated stack`
6. Перевірте `status` і `report`
7. Запустіть `Run Python Backtest`
8. Запустіть `Run MT5 Backtest`
9. Лише після цього думайте про `Start live`

### Що обирати для першого train

Найпростіші стартові варіанти:

- якщо хочете найпростішу базу:
  - `current + current_safe`

- якщо хочете найкращий practical старт:
  - `next_gen + safe`

- якщо хочете досліджувати Mamba-2:
  - `mamba_style + research`

## 3.10. Як використовувати вже натреновані моделі

У `Training Workspace` тепер є окремий блок `Trained Models`.

Він потрібен для 2 задач:

- швидко побачити, які моделі вже натреновані
- взяти готову модель і одразу застосувати її до основних `backtest/live` контролів

Що показує цей блок:

- `family`
- `symbol`
- `tf`
- `status`
- `variant`
- `scenario`
- `trained`
- `period`

Як ним користуватись:

1. Відкрийте `Training Workspace`
2. У блоці `Trained Models` виберіть потрібний рядок
3. Натисніть `Use selected model`

Після цього програма автоматично:

- вибере потрібний символ
- поставить потрібний `Timeframe`
- переключить `Stack family`
- підставить найбільш відповідний `Scenario`
- підвантажить stack settings цієї моделі
- оновить основні налаштування для `Run Python Backtest`, `Run MT5 Backtest` і `Start live`

Це означає:

- не треба вручну згадувати, на якому стеці ця модель тренувалась
- не треба вручну знову шукати символ і перемикати стек

Додаткові кнопки:

- `Refresh trained models`
  - перечитує список status-файлів і оновлює каталог
- `Open selected report`
  - відкриває train-report саме цієї моделі
- `Open selected status`
  - відкриває status-file саме цієї моделі

Практичний сенс:

- якщо вже є готова модель `EURUSD / M15 / mamba_style`, ви можете просто вибрати її
- і програма сама підготує controls під цю модель для backtest або live

## 4. Як працювати з програмою щодня

Рекомендований порядок:

1. Відкрийте програму через `run_app.bat`.
2. Натисніть `Load symbols`.
3. У `Market Watch` виберіть один або кілька інструментів.
4. Виставте `Timeframe`, `Bars` або `Start date / End date`.
5. Виставте `Initial deposit` і `Risk %`.
6. У вкладці `Layers`:
   - або лишіть стабільний режим
   - або виберіть preset
7. Натисніть `Run Python Backtest` для швидкої перевірки.
8. Натисніть `Run MT5 Backtest` для реалістичної перевірки.
9. У `Training Workspace` натисніть `Train dedicated stack`, якщо хочете перенавчити весь стек моделей на поточному режимі.
10. Переходьте до `Start live` тільки після цього.

Практичне правило:

- `Run Python Backtest` = швидко перевірити
- `Run MT5 Backtest` = перевірити ближче до реального ринку
- `Train dedicated stack` = оновити моделі
- `Start live` = уже торгувати

## 5. Приклад: backtest по золоту XAUUSD.r на M15 з депозитом 500 EUR

Робочий сценарій:

1. У `Market Watch` виберіть `XAUUSD.r`.
2. Виставте:
   - `Timeframe = M15`
   - `Start date = 2026-04-01`
   - `End date = 2026-05-01`
   - `Initial deposit = 500`
   - `Risk % = 1`
   - `Lot mode = Auto`
3. Вкладка `Layers`:
   - якщо хочете найкращий practical режим саме для `XAUUSD.r M15`, виберіть `mean_reversion_session`
   - натисніть `Apply preset`
4. Натисніть `Run backtest`.
5. Подивіться вкладку `Backtest`.

Що важливо читати в таблиці `Backtest`:

- `Win Rate`
- `Net PnL`
- `Profit %`
- `End Balance`
- `Drawdown`
- `director`
- `sell / hold / buy`

Після цього:

6. Натисніть `Run MT5 Tester` для того самого символу й періоду.
7. Порівняйте Python backtest і MT5 tester.
8. Якщо хочете оновити весь стек моделей саме під цей режим, у `Training Workspace` натисніть `Train dedicated stack`.

## 6. Який режим зараз вважати найкращим

Є 3 корисні орієнтири:

### Найкращий preset загалом по всій програмі

- `gold_trend_balanced`

Це найкращий загальний preset по великому audit, якщо дивитися не тільки на прибуток, а й на плавність equity.

### Найкраща комбінація по плавності росту

- `mean_reversion_session + H1`

Це найсильніший режим, якщо головна мета саме рівніший і стабільніший ріст.

### Найкращий practical режим для золота на M15

- `mean_reversion_session`

Для місячного режиму на `XAUUSD.r` і `M15` це зараз найкращий приклад, якщо ви тестуєте саме такий сценарій.

Правило вибору:

- потрібен `універсальний` режим -> `gold_trend_balanced`
- потрібен `найплавніший` режим -> `mean_reversion_session + H1`
- потрібен `режим для XAUUSD.r M15` -> `mean_reversion_session`

У вікні `Feature selector` можна:

- галочками вимикати цілі групи ознак
- окремо вимикати або вмикати конкретні feature columns
- зберегти вибір у `config.json`
- залишити modular pipeline активним, але лише з потрібним набором ознак

Як працює `Sequence Models`:

- бот будує часові windows по активних ознаках
- sequence model вчиться прогнозувати короткий напрямок руху
- для `BUY` береться пряма sequence probability
- для `SELL` береться обернена probability
- далі вона змішується з CatBoost score
- фінальний сигнал відкривається тільки після цього змішаного score

Якщо вибраний `Sequence backend = multi_arch_stack`, тоді під `Sequence Models` з’являється ще один рівень:

- `xLSTM Layer` -> sLSTM/xLSTM-style temporal block
- `GRU Layer` -> GRU temporal block
- `Mamba Layer` -> diagonal SSM / Mamba-style block
- `XGBoost Stacker` -> збирає probabilities deep-моделей у фінальний stack score

У повному deep-режимі бот тепер використовує всі `21` таймфрейми MT5:

- `M1, M2, M3, M4, M5, M6, M10, M12, M15, M20, M30`
- `H1, H2, H3, H4, H6, H8, H12`
- `D1, W1, MN1`

Важливий нюанс:

- можна увімкнути всі 3 deep-моделі разом
- можна лишити тільки частину, наприклад `xLSTM + Mamba`
- якщо вимкнути `XGBoost Stacker`, deep stack використовує простіший `mean stack`

Готовий варіант для цього режиму:

- preset `mamba_xlstm_xgb`
- preset `mamba_gru_xgb`
- preset `xlstm_gru_xgb`

`mamba_xlstm_xgb` автоматично вмикає:

- `Sequence Models`
- `xLSTM Layer`
- `Mamba Layer`
- `XGBoost Stacker`

І автоматично лишає вимкненим:

- `GRU Layer`
- `Ensemble Layer`
- `FinRL Layer`

`mamba_gru_xgb` автоматично вмикає:

- `Sequence Models`
- `GRU Layer`
- `Mamba Layer`
- `XGBoost Stacker`

І автоматично лишає вимкненим:

- `xLSTM Layer`
- `Ensemble Layer`
- `FinRL Layer`

`xlstm_gru_xgb` автоматично вмикає:

- `Sequence Models`
- `xLSTM Layer`
- `GRU Layer`
- `XGBoost Stacker`

І автоматично лишає вимкненим:

- `Mamba Layer`
- `Ensemble Layer`
- `FinRL Layer`

Тепер для sequence layer можна вибирати backend:

- `torch_lstm`
- `multi_arch_stack`
- `keras_lstm`
- `keras_transformer`

Це задається у вкладці `Layers` у полі `Sequence backend`.

## Навчання моделей через manifests

Тепер платформа вміє тренувати моделі не лише вручну через live/backtest запуск, а і як окремий reproducible pipeline з manifest-ів.

Є 3 режими:

- `research-dataset`
- `build-training-dataset`
- `train-manifest`
- `train-stack`

Що робить `train-stack`:

1. бере `research_dataset` або `training_dataset` manifest
2. якщо треба, автоматично будує `training_dataset`
3. тренує `CatBoost meta-model`
4. тренує `Tree Ensemble`
5. тренує `deep director stack`

Під `deep director stack` мається на увазі:

- `xLSTM / sLSTM`
- `GRU`
- `Mamba`
- `XGBoost director`

Це можна запускати двома способами:

- з консолі через `python main.py --mode train-stack ...`
- прямо з GUI через кнопку `Train dedicated stack`

Якщо запускати з GUI:

1. виберіть рівно один символ
2. задайте `Timeframe`
3. задайте `Bars` або `Start date / End date`
4. виберіть preset у `Layers`
5. натисніть `Train dedicated stack`

Після цього програма:

1. сама зібрає source manifest
2. сама побудує training dataset
3. сама запустить оркестратор навчання
4. покаже підсумок у popup-вікні і в `Log`

Приклад запуску:

```powershell
python main.py --mode train-stack --symbols XAUUSD.r --timeframe M15 --manifest-path D:\MT5_robot\017_CatBoost\datasets\manifests\research_dataset_large\your_manifest.json
```

Після цього з’являються:

- `models\XAUUSD.r_M15.cbm`
- `models\tabular\XAUUSD.r_M15_trees.pkl`
- `models\sequence\XAUUSD.r_M15_multi_arch_stack.pkl`
- `research\reports\multi_model_train_report_*.json`

Що містить зведений report:

- source manifest
- training manifest
- статус кожного компонента
- шляхи до артефактів
- кількість sample-ів
- кількість features
- walk-forward метрики
- розподіл director-класів
- `HUD` snapshot після навчання

Важливий нюанс:

- якщо source manifest містить лише `primary` snapshot, deep director тренується на доступному одному таймфреймі
- якщо manifest містить також `context` snapshots, deep director використовує їх як multi-timeframe context

Як працює `multi_arch_stack`:

- бот навчає 3 різні deep sequence-моделі:
  - `sLSTM` style block
  - `GRU`
  - `Diagonal SSM` style `Mamba`
- це робиться окремо по кожному таймфрейму
- далі їхні probabilities передаються в `XGBoost` stacker
- stacker створює фінальну глибинну directional probability
- у цьому режимі deep stack є головним probabilistic engine для sequence layer

Таймфрейми, які може використовувати deep stack:

- `M1, M2, M3, M4, M5, M6, M10, M12, M15, M20, M30`
- `H1, H2, H3, H4, H6, H8, H12`
- `D1, W1, MN1`

Що таке preset `deep_hud_stack`:

- це готовий режим для multi-timeframe deep stack
- він:
  - вмикає modular feature pipeline
  - вмикає sequence models
  - ставить `Sequence backend = multi_arch_stack`
  - робить deep stack головним sequence engine
  - підлаштовує `SL / TP`
  - зменшує `max trades per day`

Як працює `Ensemble Layer`:

- CatBoost лишається базовою meta-model
- додатково тренуються `RandomForest` і `XGBoost`
- їхній середній score змішується з CatBoost

Як працює `FinRL Layer`:

- тренується окремий RL policy layer
- використовується `FinRL` / `stable-baselines3`
- policy score не відкриває угоду сам
- він додається як ще один probability layer до фінального blended score

Що показує вкладка `HUD`:

- кожен активний timeframe
- `action`
- `stack probability`
- `confidence`
- `agreement`
- `accuracy`
- `samples`
- окремо probabilities від:
  - `sLSTM`
  - `GRU`
  - `Mamba`
- `state`

Як читати `HUD`:

- `stack probability`:
  - близько `0.50` -> моделі не мають сильного напрямку
  - ближче до `1.00` -> сильніший `BUY`
  - ближче до `0.00` -> сильніший `SELL`
- `confidence`:
  - показує силу відхилення від нейтрального `0.50`
- `agreement`:
  - показує, наскільки 3 deep-моделі схожі між собою
- `state`:
  - `ready` -> моделей і даних достатньо
  - `low_sample` -> замало прикладів
  - `fallback` -> stack не зміг дати нормальний прогноз

Що показує вкладка `Model Health`:

- `component`
- `backend`
- `state`
- `accuracy`
- `confidence`
- `agreement`
- `samples`
- `notes`

У `Model Health` видно:

- стан моделей по кожному timeframe
- окремий рядок для `STACK/<primary timeframe>`
- walk-forward validation split-и
- чи модель у робочому стані
- скільки прикладів модель реально бачила

## 4. Як вибрати символи

1. У лівому блоці знайдіть потрібну категорію
2. Розкрийте групу, наприклад `Forex Majors Raw` або `Metals Gold Raw`
3. Клікніть по потрібному символу
4. Для кількох символів утримуйте `Ctrl`
5. Для вибору всієї категорії:

- поставте фокус на групу
- натисніть `Select group`

Якщо нічого не вибрано, програма бере символи з `config.json`.

## 4.1. Як працює new deep stack по кроках

Коли активний `deep_hud_stack`, pipeline такий:

1. Бот завантажує primary timeframe
2. Додатково він завантажує інші таймфрейми:

- `M1`
- `M5`
- `M15`
- `M30`
- `H1`
- `H4`
- `D1`
- `W1`
- `MN1`

3. Для кожного timeframe будується feature frame
4. По кожному timeframe навчаються 3 моделі:

- `sLSTM`
- `GRU`
- `Mamba`

5. Для кожного timeframe бот отримує 3 probabilities
6. Потім збирає їх у `XGBoost` stacker
7. Stacker рахує фінальну глибинну directional probability
8. Далі:

- якщо probability висока -> `BUY`
- якщо probability низька -> `SELL`
- якщо модель не впевнена -> `HOLD`

9. `HUD` показує ймовірності по таймфреймах
10. `Model Health` показує стан і метрики моделей

## 5. Як зробити backtest

### Варіант 1. Python backtest

1. Запустіть програму
2. Виберіть один або кілька символів
3. Виберіть `Timeframe`
4. Вкажіть `Bars`
5. Якщо хочете тест за конкретний період, заповніть:

- `Start date` у форматі `YYYY-MM-DD`
- `End date` у форматі `YYYY-MM-DD`

Або натисніть кнопку `Pick` біля потрібного поля і виберіть дату з календаря.

6. Якщо поля дат порожні, бот використовує останні `Bars` барів
7. Вкажіть `Initial deposit`
8. Виберіть `Lot mode`

Варіанти:

- `Auto` -> бот сам рахує обсяг від ризику
- `Fixed` -> бот бере лот із поля `Lot size`

9. Якщо `Lot mode = Fixed`, задайте `Lot size`
10. Натисніть `Run backtest`
11. Дочекайтесь завершення

За потреби перед запуском відкрийте вкладку `Layers` і виберіть, які шари зараз активні.

Якщо хочете тестувати саме новий deep stack:

1. Відкрийте `Layers`
2. Виберіть `deep_hud_stack`
3. Натисніть `Apply preset`
4. Натисніть `Save layer settings`
5. Після цього запускайте `Run backtest`

Результати дивіться у вкладці `Backtest`.

Що зберігається після backtest:

- trades CSV у `D:\MT5_robot\017_CatBoost\outputs`
- equity CSV у `D:\MT5_robot\017_CatBoost\outputs`

Приклад файлів:

- `backtest_EURUSD.r_M15_trades.csv`
- `backtest_EURUSD.r_M15_equity.csv`

Якщо активний `deep_hud_stack`, Python backtest додатково:

- тренує 3 deep-моделі по багатьох таймфреймах
- збирає `HUD rows`
- збирає `Model Health rows`
- використовує адаптивний risk profile для deep stack

### Варіант 2. Реальний MT5 Strategy Tester

Цей режим запускає не внутрішню симуляцію Python, а справжній тест у `MetaTrader 5 Strategy Tester`.

#### Коли використовувати саме `Run MT5 Tester`

Використовуйте `Run MT5 Tester`, якщо хочете:

- побачити тест саме в MT5
- отримати офіційний MT5 HTML report
- перевірити, як EA виконує входи, виходи і супровід у середовищі MT5
- запускати visual test у вікні терміналу

#### Що бот робить автоматично

Після натискання `Run MT5 Tester` бот сам:

1. Підключається до MT5
2. Завантажує історію для вибраного символу
3. Рахує індикатори, regime, сигнали і ML filter
4. Формує файл сигналів для MT5
5. Копіює та компілює спеціальний EA для replay сигналів
6. Створює конфіг запуску tester
7. Відкриває окремий MT5 terminal і стартує реальний тест
8. Зберігає HTML report

#### Дуже важливе правило

Для `Run MT5 Tester` потрібно вибрати рівно один символ.

Якщо вибрати:

- `0` символів, бот не зрозуміє, що тестувати
- `2` або більше символів, GUI покаже попередження

#### Покрокова інструкція

1. Запустіть програму через `run_app.bat`
2. Натисніть `Load symbols`, якщо список ще не завантажився
3. У `Market Watch` знайдіть потрібний інструмент
4. Виділіть тільки один символ
5. Переконайтесь, що внизу ліворуч у `Selected:` показаний саме один інструмент
6. Виберіть `Timeframe`
7. У полі `Bars` вкажіть кількість барів для підготовки сигналів
8. Якщо потрібен конкретний період тесту, заповніть:

- `Start date`
- `End date`

Або використайте кнопки `Pick` біля полів дати.

9. Вкажіть `Initial deposit`
10. Виберіть `Lot mode`
11. Якщо потрібно, задайте `Lot size`
12. Натисніть `Run MT5 Tester`
13. Дочекайтесь, поки бот:

- підготує дані
- натренує meta-model
- збере signal file
- скомпілює EA
- відкриє окремий tester terminal

14. Після цього відкриється окреме вікно MT5 tester
15. Дочекайтесь завершення тесту
16. Після завершення відкрийте HTML report

#### Як вибрати правильні параметри

`Timeframe`

- `M15` підходить для більшості стандартних перевірок
- `H1` дає повільніший, але чистіший тест
- `M5` дає більше угод, але більше шуму

`Bars`

- `500` для швидкої перевірки, чи все запускається
- `1500` - `3000` для нормального тесту
- `5000+` для глибшого історичного прогону, якщо MT5 має достатню історію

`Initial deposit`

- це стартовий баланс, з якого починається backtest
- він впливає на risk-based лот у режимі `Auto`
- у MT5 tester це значення підставляється в параметр `Deposit`

`Lot mode`

- `Auto` означає, що бот сам рахує обсяг від відсотка ризику
- `Fixed` означає, що бот завжди бере лот із поля `Lot size`

`Lot size`

- використовується тільки коли `Lot mode = Fixed`
- приклад: `0.10`, `0.50`, `1.00`

`Layers`

- `Legacy Signal Pipeline` -> поточний базовий шлях
- `Modular Feature Pipeline` -> розширений шлях з 50+ feature columns
- інші layer switches вмикаються поступово, коли ви хочете тестувати нову архітектуру

Якщо ви тільки перевіряєте, чи все працює, починайте з:

- `Timeframe = M15`
- `Bars = 500` або `800`
- `Initial deposit = 10000`
- `Lot mode = Auto`

#### Що ви побачите в програмі

Після натискання кнопки у вкладці `Log` з’являться записи про:

- підготовку MT5 Strategy Tester
- шлях до signal file
- шлях до `set` файлу
- шлях до `ini` файлу
- шлях до HTML report
- `pid` процесу tester terminal

У вкладці `Backtest` теж з’явиться рядок з позначкою `MT5`.

#### Яке вікно відкривається

Бот запускає окремий термінал:

`D:\MT5_robot\FPMarketsPortable_Tester\terminal64.exe`

Це окремий portable instance MT5. Він потрібен, щоб:

- не заважати основному `FPMarketsPortable`
- не ламати live-підключення Python API
- дозволити MT5 tester стартувати стабільно

#### Де саме лежать файли MT5 backtest

`Signal file`

- `D:\MetaQuotes\Terminal\Common\Files\CatBoostSignals`

Приклад:

- `signal_EURUSD_r_M15.csv`

`Tester terminal`

- `D:\MT5_robot\FPMarketsPortable_Tester`

`EA source and binary`

- `D:\MT5_robot\FPMarketsPortable_Tester\MQL5\Experts`

`Tester launch ini`

- `D:\MT5_robot\FPMarketsPortable_Tester\MQL5\Profiles\Tester`

Приклад:

- `CatBoostSignalReplayEA.EURUSD_r.M15.ini`

`HTML report`

- `D:\MT5_robot\FPMarketsPortable_Tester\reports`

Приклад:

- `CatBoostSignalReplayEA.EURUSD_r.M15.htm`

`Tester logs`

- `D:\MT5_robot\FPMarketsPortable_Tester\Logs`
- `D:\MT5_robot\FPMarketsPortable_Tester\Tester\logs`

#### Як зрозуміти, що тест реально стартував

Ознаки успішного запуску:

- відкрився окремий термінал MT5 tester
- у `Log` програми є `MT5 tester launched`
- у `D:\MT5_robot\FPMarketsPortable_Tester\Logs` з’явився новий лог
- у логу MT5 є рядки на кшталт:
  - `launched with ...ini`
  - `automatical testing started`
  - `last test passed with result "successfully finished"`

#### Як відкрити результат

Після завершення тесту відкрийте HTML report вручну:

1. Відкрийте папку `D:\MT5_robot\FPMarketsPortable_Tester\reports`
2. Знайдіть файл з назвою символу і таймфрейму
3. Відкрийте `.htm` подвійним кліком

У звіті MT5 ви побачите:

- параметри тесту
- графік балансу
- історію угод
- входи та виходи
- спрацювання `SL / TP`

#### Що саме тестує MT5 у цьому режимі

MT5 не вигадує сигнали сам.

Логіка така:

1. Python-бот обчислює сигнали
2. Бот записує їх у CSV
3. Спеціальний EA у MT5 читає цей CSV
4. EA у тестері відкриває і супроводжує угоди за цими сигналами
5. MT5 формує офіційний тестовий результат

Тобто:

- сигнал генерує Python
- виконання backtest робить MT5

#### Рекомендований порядок роботи для MT5 tester

1. Спочатку перевірте запуск на `Bars = 500`
2. Потім запустіть нормальний тест на `1500 - 3000` барів
3. Відкрийте HTML report
4. Перевірте історію угод
5. Подивіться, чи адекватно працювали `SL`, `TP`, trailing і dynamic updates
6. Лише після цього переходьте до live dry-run

#### Якщо MT5 tester не стартував

Перевірте по порядку:

1. Чи вибраний рівно один символ
2. Чи не введено `Bars = 0`
3. Чи доступний цей символ у MT5
4. Чи не закритий основний рахунок
5. Чи є записи про помилку у вкладці `Log`
6. Чи є помилка у `logs\app.log`
7. Чи створився файл:

- `D:\MT5_robot\FPMarketsPortable_Tester\MQL5\Profiles\Tester\*.ini`

8. Чи створився HTML report у:

- `D:\MT5_robot\FPMarketsPortable_Tester\reports`

Якщо `ini` створився, але report не з’явився:

- відкрийте `D:\MT5_robot\FPMarketsPortable_Tester\Logs`
- відкрийте найновіший `.log`
- перевірте, чи є там `automatical testing started`

#### Швидкий сценарій для першого запуску

Для першої перевірки робіть так:

1. Відкрийте програму
2. Виберіть `EURUSD.r`
3. Поставте `Timeframe = M15`
4. Поставте `Bars = 800`
5. Натисніть `Run MT5 Tester`
6. Дочекайтесь створення report
7. Відкрийте `D:\MT5_robot\FPMarketsPortable_Tester\reports`
8. Відкрийте `CatBoostSignalReplayEA.EURUSD_r.M15.htm`

## 6. Як працювати з ботом в реальному часі

### Безпечний режим

Спочатку рекомендується запускати лише у `Dry run orders = ON`.

У цьому режимі:

- сигнали рахуються реально
- обсяг позиції рахується реально
- `SL / TP` рахуються реально
- але реальний ордер у MT5 не відправляється

### Live запуск

1. Запустіть програму
2. Виберіть символ або групу символів
3. Виберіть `Timeframe`
4. Вкажіть `Bars`
5. Вкажіть `Refresh sec`
6. Для тестового live залиште `Dry run orders` увімкненим
7. Натисніть `Start live`

Що відбувається далі:

1. Бот підключається до MT5
2. Завантажує історію
3. Готує модель для кожного символу
4. Запускає цикл оновлення
5. Кожні `Refresh sec` секунд:

- оновлює OHLCV
- рахує features
- визначає regime
- будує primary signal
- фільтрує його CatBoost meta-model
- перевіряє відкриті позиції
- при потребі оновлює `SL / TP`

Якщо активний `deep_hud_stack`, live режим ще й:

- рахує multi-timeframe deep stack
- оновлює вкладку `HUD`
- оновлює вкладку `Model Health`
- коригує risk multiplier під поточну впевненість моделей

### Рекомендований live режим для `M15`

Для `M15` не рекомендується приймати нове рішення на кожному тіку.

Найздоровіший режим:

- `Live entry only on new bar = ON`
- `Manage open trades intra-bar = ON`
- `Refresh sec = 15` або `30`

Що це означає:

- новий ордер відкривається тільки коли з'явилась нова закрита `M15` свічка
- відкриті позиції можна супроводжувати частіше всередині поточного бару
- це зменшує шум і наближає live-логіку до того, як модель реально тренується на барах

Для першого реального запуску на `M15` рекомендується:

- один символ
- `Dry run orders = ON`
- `Strict Forward Mode = ON`
- `Risk % = 0.5` або `1.0`
- спочатку `Run backtest`
- потім `Run MT5 Tester`
- тільки після цього `Start live`

### Як зупинити live

Натисніть `Stop live`.

## 7. Як увімкнути реальні ордери

Увага: це вже реальна торгівля.

Перед live trading:

1. Переконайтесь, що MT5 відкритий і авторизований
2. Переконайтесь, що символи доступні
3. Перевірте розмір ризику
4. Спочатку прогоніть `Dry run`
5. Лише після цього вимикайте `Dry run orders`

Коли `Dry run orders = OFF`, бот може:

- відкрити позицію
- закрити позицію
- змінити `SL / TP`

## 8. Як працює сигнал

Бот використовує:

- `Momentum`
- `Mean Reversion`
- `Regime Detection`
- `CatBoost` як ML filter
- optional `Tree Ensemble`
- optional `Sequence Models`
- optional `Deep HUD Stack`

Важливо:

- ML не створює сигнал сам
- ML лише вирішує, чи пропускати primary signal далі

## 8.1. Сканер трендів по символах

У програмі є окрема вкладка `Scanner`.

Важливо:

- scanner запускається тільки вручну
- scanner не змінює live/backtest логіку сам по собі
- scanner лише ранжує символи за силою тренду

Що робить scanner:

1. Підключається до MT5
2. Бере всі символи або символи по `Filter`
3. Завантажує останні бари по вибраному `Timeframe`
4. Рахує `trend_score`
5. Показує рейтинг

Основні поля:

- `trend_score`
  - загальна сила тренду
- `bias`
  - `LONG`, `SHORT` або `FLAT`
- `ADX`
  - сила тренду
- `breakout`
  - чи є breakout із локального діапазону
- `atr_move`
  - сила руху відносно ATR
- `spread_points`
  - поточний спред
- `tick_age_sec`
  - наскільки свіжий останній тик
- `trade_mode`
  - режим торгівлі символу
- `tradable_now`
  - груба практична оцінка, чи символ зараз придатний до торгівлі

Практичне використання:

- спочатку дивіться `tradable_now = YES`
- потім дивіться `trend_score`
- потім перевіряйте, чи для символу є натренована модель
- тільки після цього запускайте backtest/tester/live

### Базовий шлях сигналу

У стандартному режимі логіка така:

1. Бот бере OHLCV з MT5
2. Рахує features та market regime
3. Будує `primary_signal` через momentum або mean reversion
4. Готує meta-labeling dataset
5. `CatBoost` оцінює ймовірність того, що signal варто брати
6. Якщо ймовірність вища за поріг, бот видає `BUY` або `SELL`
7. Якщо ні, бот видає `HOLD`

### Як працює багатошаровий signal stack

Коли увімкнені додаткові шари, сигнал проходить через кілька рівнів:

1. `Primary signal layer`
2. `CatBoost meta-model`
3. `Tree ensemble`, якщо він увімкнений
4. `Sequence model`, якщо він увімкнений
5. `FinRL layer`, якщо він увімкнений
6. Фінальний blend або final-stack decision

Це означає:

- strategy дає напрямок
- ML і sequence шари оцінюють якість входу
- фінальний probability score використовується для рішення `BUY / SELL / HOLD`

### Як працює `deep_hud_stack`

Preset `deep_hud_stack` запускає окремий глибокий pipeline:

1. Для одного символу бот завантажує кілька таймфреймів
2. Для кожного таймфрейму рахує feature pipeline
3. На кожному таймфреймі навчає 3 окремі моделі:

- `sLSTM`-style
- `GRU`
- `Diagonal SSM / Mamba`-style

4. Кожна модель повертає probability по своєму таймфрейму
5. Для кожного таймфрейму глибокий блок будує 3-класовий висновок:

- `0 = SELL`
- `1 = HOLD`
- `2 = BUY`

6. Далі outputs усіх deep-моделей збираються в `XGBoost` stacker
7. Саме `XGBoost` працює як director і повертає фінальний 3-класовий decision
8. Поточний execution pipeline напряму бере цей director decision:
   - `0 = SELL`
   - `1 = HOLD`
   - `2 = BUY`

У цьому режимі:

- deep stack може бути фінальним signal engine
- звичайний blend відходить на другий план
- `HUD` показує, що бачать окремі таймфрейми й архітектури

### Що показує confidence

`model_confidence` показує, наскільки впевнено фінальний stack підтримує поточний сигнал.

Простіше:

- вище confidence -> вхід сильніший
- нижче confidence -> бот або зменшує ризик, або може пропустити угоду

### Що показує agreement

`model_agreement` показує, наскільки узгоджені між собою моделі й таймфрейми.

Простіше:

- високий agreement -> більшість моделей дивляться в один бік
- низький agreement -> є конфлікт між таймфреймами або архітектурами

### Що показує model profile

`model_profile` описує стиль поточного рішення:

- `baseline`
- `blended`
- `deep_stack`

Це поле використовується не лише для відображення, а й для risk logic.

## 9. Як працює супровід позиції

Після відкриття позиції бот:

- ставить стартовий `Stop Loss`
- ставить стартовий `Take Profit`
- використовує `ATR-based stop`
- використовує `trailing stop`
- використовує `dynamic TP`
- змінює `SL / TP`, коли змінюється ринок або сигнал

У звичайному режимі це робиться через volatility, regime і силу probability.

У `deep_hud_stack` до цього ще додаються:

- `model_confidence`
- `model_agreement`
- `model_profile`

### Як саме визначається `Stop Loss`

Стартовий `Stop Loss` бот рахує від `ATR`.

Логіка:

1. Бот бере поточний `ATR`
2. Множить його на `atr_stop_multiple`
3. Якщо ринок у режимі `high_volatility`, стоп робиться ширшим
4. Для `BUY`:

- `SL = entry_price - ATR * stop_multiple`

5. Для `SELL`:

- `SL = entry_price + ATR * stop_multiple`

Що це означає просто:

- чим вища волатильність, тим далі стоїть стоп
- чим спокійніший ринок, тим стоп ближче

Якщо активний `deep_stack`, логіка додатково коригується:

- високий confidence -> стоп може бути трохи ширшим, щоб не вибивало сильний рух
- низький confidence -> стоп робиться обережнішим
- слабкий agreement -> бот зменшує aggressiveness і може не відкривати вхід узагалі

### Як саме визначається `Take Profit`

Стартовий `Take Profit` теж рахується від `ATR`.

Логіка:

1. Бот бере `take_profit_multiple`
2. Якщо regime = `trend`, тейк робиться ширшим
3. Якщо regime = `mean_reversion`, тейк робиться ближчим
4. Для `BUY`:

- `TP = entry_price + ATR * tp_multiple`

5. Для `SELL`:

- `TP = entry_price - ATR * tp_multiple`

У `deep_stack` тейк теж адаптується:

- високий confidence + високий agreement -> бот дає позиції більше простору
- середній confidence -> бот тримає стандартний ATR-based target
- слабкий confidence -> тейк не відсувається занадто далеко

### Що відбувається після відкриття угоди

Після входу `SL/TP` не залишаються статичними.

Бот далі:

1. Стежить за новими барами
2. Перераховує волатильність
3. Дивиться на regime
4. Оцінює силу сигналу
5. Рухається за ціною через `trailing stop`
6. Розтягує або підтягує `dynamic take profit`

Якщо активний `deep_stack`, у цей процес ще входить:

7. Оцінка `model_confidence`
8. Оцінка `model_agreement`
9. Адаптація risk budget multiplier

### Як працює trailing stop

Для `BUY`:

- коли ціна йде в плюс, стоп підтягується вгору
- якщо рух достатній, стоп може перейти в `breakeven`
- далі він підтягується приблизно за ціною через множник ATR

Для `SELL`:

- логіка дзеркальна
- стоп рухається вниз за ціною

У `deep_stack` trailing поводиться по-різному:

- сильний узгоджений сигнал -> trailing дає ринку трохи більше повітря
- слабкий сигнал -> trailing підтягнеться агресивніше

### Як працює dynamic take profit

`Dynamic TP` не просто стоїть на одному місці.

Бот:

1. Дивиться на regime
2. Дивиться на силу сигналу
3. Якщо рух сильний, дає позиції більше простору
4. Якщо умови слабші, не відсуває тейк занадто далеко

Просто кажучи:

- сильний тренд -> тейк може бути далі
- слабший рух -> тейк ближче

У `deep_stack` рішення уточнюється ще й станом моделей:

- якщо моделі впевнені й узгоджені, тейк може відсуватись далі
- якщо узгодженість падає, бот раніше фіксує прибуток

### Вплив вибору лота на backtest

Якщо `Lot mode = Auto`:

- лот залежить від депозиту
- лот залежить від відстані до `SL`
- ширший стоп -> менший лот
- вужчий стоп -> більший лот

Якщо `Lot mode = Fixed`:

- лот не залежить від депозиту
- лот не залежить від ATR
- змінюються тільки `SL/TP`, але обсяг лишається тим, який ви задали вручну

### Як працює risk multiplier у deep stack

Коли активний `deep_hud_stack`, бот додатково масштабує ризик на угоду.

Ідея така:

1. Бот бере базовий `Risk %`
2. Дивиться на `model_confidence`
3. Дивиться на `model_agreement`
4. Будує risk multiplier
5. Уже від нього рахує final position size

Простіше:

- сильні моделі -> ближче до повного дозволеного ризику
- слабкі моделі -> менший фактичний ризик
- дуже слабкий сигнал -> угода може бути пропущена

## 10. Як працює багатошаровий режим

Тепер бот може працювати не тільки в старому режимі, а й у layered architecture.

Ідея така:

1. `Legacy` режим лишається робочим завжди
2. Нові шари можна вмикати по одному
3. Ви не зобов’язані одразу переходити на всю нову систему

Приклад безпечного порядку:

1. `Legacy Signal Pipeline = ON`
2. `Modular Feature Pipeline = ON`
3. Потім увімкнути `Triple Barrier`
4. Потім `Meta-labeling`
5. Потім `Sample Weighting`
6. Потім `Model Registry`
7. Пізніше sequence / ensemble / ONNX

Окремий advanced шлях:

1. `Layer preset = deep_hud_stack`
2. `Sequence Models = ON`
3. `Sequence backend = multi_arch_stack`
4. Запуск `Run backtest` або `Start live`
5. Аналіз вкладок `HUD` і `Model Health`

Це вже повноцінний multi-timeframe deep workflow.

## 11. Скільки ознак тепер використовує modular pipeline

У modular feature pipeline бот рахує вже значно більше ніж 50 ознак.

Сюди входять:

- multi-horizon returns
- log returns
- EMA spreads
- SMA ratios
- ATR ratios
- RSI family
- z-score family
- volatility family
- range position family
- trend strength family
- ROC family
- stochastic features
- Williams %R
- MACD family
- ADX / DI
- Bollinger features
- Donchian channel features
- CCI
- MFI
- OBV
- candle body / wick features
- volume anomalies
- breakout distances
- close-to-EMA distances
- rolling skew / kurtosis
- day of week
- hour / minute cyclic features
- market session flags
- month / week seasonality
- microstructure features
- signal / regime features

Точний активний feature count видно:

- у вкладці `Layers`
- у блоці `Backtest Help`

Якщо хочете відняти зайві ознаки або протестувати інший набір:

1. Відкрийте вкладку `Layers`
2. Натисніть `Feature selector`
3. Увімкніть або вимкніть потрібні групи
4. Увімкніть або вимкніть окремі features
5. Натисніть `Save feature settings`

Після цього backtest і live pipeline будуть використовувати вже новий набір ознак, якщо увімкнений `Modular Feature Pipeline`.

## 12. Як програма працює всередині

Нижче повна логіка роботи програми від запуску до відкриття угоди.

### 1. Конфігурація і запуск

Після запуску `run_app.bat` програма:

- читає `config.json`
- читає логін / пароль / сервер з `password.txt`
- створює потрібні робочі папки
- готує логування
- відкриває GUI

У конфігу задаються:

- символи за замовчуванням
- таймфрейм
- кількість барів
- ризик
- SL / TP параметри
- увімкнені або вимкнені шари
- backend sequence-моделі
- параметри ensemble / FinRL / ONNX

### 2. Підключення до MetaTrader 5

Коли потрібні дані або торгівля, програма:

- запускає MT5 terminal через Python API
- виконує `initialize()`
- виконує `login()`
- перевіряє account info
- перевіряє, що потрібний символ доступний

Через це програма може:

- читати список інструментів
- завантажувати історію
- читати поточні ціни
- відкривати позиції
- змінювати SL / TP
- закривати позиції

### 3. Шар даних

Після вибору символу і таймфрейму програма через `DataManager`:

- завантажує OHLCV
- кешує дані локально
- може завантажити або останні `N bars`
- або конкретний діапазон дат
- у live режимі постійно оновлює останню серію

Тобто база для всього пайплайну це pandas DataFrame з:

- `open`
- `high`
- `low`
- `close`
- `volume`
- `time index`

### 4. Генерація ознак

Далі вмикається feature pipeline.

Є два режими:

- `Legacy`
- `Modular Feature Pipeline`

`Legacy` використовує невеликий стабільний набір ознак.

`Modular` використовує великий набір груп ознак, які можна включати і виключати:

- returns
- EMA / SMA
- ATR / volatility
- oscillators
- range / breakout
- candle / volume
- MACD / ADX
- Bollinger / Donchian
- CCI / MFI / OBV
- calendar / sessions
- microstructure
- strategy / regime state

Окремий нюанс:

- через `Feature selector` можна вимкнути цілу групу
- або вимкнути окрему конкретну ознаку

Це впливає на:

- тренування моделей
- генерацію сигналів
- Python backtest
- live режим
- MT5 tester signal export

### 5. Ядро стратегії

Після генерації ознак програма рахує базову торгову логіку:

- `Momentum`
- `Mean Reversion`
- `Regime Detection`

Regime detection визначає, який зараз стан ринку:

- `trend`
- `mean_reversion`
- `high_volatility`
- `neutral`

Після цього формується:

- `strategy_name`
- `primary_signal`
- `signal_strength`

Важливо:

- це ще не фінальний ордерний сигнал
- це лише первинна ідея ринку, яку потім фільтрують моделі

### 6. Meta-labeling і de Prado layer

Далі працює дослідницький ML-шар у стилі Marcos López de Prado.

Використовується:

- `fractional differentiation`
- `triple barrier labeling`
- `meta-labeling`
- `sample weighting`
- `purged walk-forward`

Що це означає practically:

- primary strategy каже `BUY` або `SELL`
- triple barrier перевіряє, що сталося далі:
  - take profit
  - stop loss
  - time limit
- meta-model вчиться не створювати напрямок, а вирішувати:
  - чи брати цей сигнал
  - чи не брати цей сигнал

Тобто ML тут не придумує торгівлю з нуля.
ML тут фільтрує strategy signal.

### 7. Базова модель CatBoost

Перший основний ML layer:

- `CatBoostMetaModel`

Він:

- бере активні ознаки
- будує dataset тільки на signal rows
- навчається на meta-label
- повертає `catboost_probability`

Це базовий probability score, навколо якого вже будуються інші шари.

### 8. Ансамблевий шар

Якщо увімкнений `Ensemble Layer`, програма:

- тренує `RandomForest`
- тренує `XGBoost`
- усереднює їхній score
- отримує `tree_probability`

Потім цей score змішується з CatBoost.

Сенс цього:

- не покладатися лише на одну табличну модель
- мати більш стійкий blended probability

### 9. Глибинний послідовнісний шар

Якщо увімкнений `Sequence Models`, програма будує часові windows із активних ознак.

Є три backends:

- `torch_lstm`
- `keras_lstm`
- `keras_transformer`

Що вони роблять:

- беруть sequence останніх барів
- намагаються оцінити короткий майбутній рух
- повертають `sequence_probability`

Далі програма перетворює її у `sequence_aligned_probability`:

- для `BUY` бере пряму probability
- для `SELL` бере обернену probability

Потім цей score змішується з базовим ML score.

### 10. ONNX-шар

Для `torch_lstm` програма може:

- експортувати sequence model у `ONNX`
- виконувати inference через `ONNX Runtime`

Це потрібно для:

- більш production-like inference
- швидшого запуску моделі
- окремого execution layer без retrain логіки

Якщо `ONNX Inference` вимкнено, sequence layer використовує звичайний backend моделі.

### 11. FinRL-шар

Якщо увімкнений `FinRL Layer`, програма:

- створює окремий RL environment
- навчає policy через `FinRL / stable-baselines3`
- policy повертає свій probability-like score

Важливий нюанс:

- FinRL layer не відкриває угоду сам
- він не заміняє базову strategy logic
- він лише додає ще один confidence layer у blended probability

Зараз цей шар треба сприймати як:

- experimental policy overlay

а не як головне execution ядро.

### 12. Фінальний blended score

Після цього програма складає фінальну `ml_probability`.

У неї можуть входити:

- CatBoost
- tree ensemble
- sequence model
- FinRL layer

Потім застосовується правило:

- якщо `primary_signal != 0`
- і `ml_probability >= threshold`
- тоді сигнал пропускається
- інакше стає `HOLD`

Отже фінальний `BUY / SELL / HOLD` народжується не з однієї моделі, а з кількох шарів.

### 13. Python backtest

`Run backtest` робить швидкий research backtest усередині Python.

Він:

- бере історичні дані
- рахує всі активні ознаки
- будує сигнали
- робить walk-forward scoring
- симулює угоди
- враховує spread і commission
- веде equity curve
- зберігає trades і equity у CSV

Тепер Python backtest став значно реалістичнішим:

- використовує історичний `spread` з MT5, якщо він є в даних
- додає окремий `slippage`
- моделює вхід через `ask` для `BUY` і через `bid` для `SELL`
- моделює вихід через `bid/ask`, а не просто по `close`
- оновлює `trailing stop` і `dynamic TP` на відкритті нового бару, як це робить MT5 replay EA
- дозволяє угоді відкритися і закритися в тому самому барі
- у неоднозначному барі, де могли бути і `SL`, і `TP`, за замовчуванням бере більш консервативний сценарій
- може примусово закривати відкриту позицію в кінці тесту

Нові реалістичні параметри живуть у `config.json`:

- `backtest_slippage_points`
- `backtest_intrabar_mode`
- `backtest_use_historical_spread`
- `backtest_close_open_positions_at_end`

Python backtest швидкий і зручний для:

- research
- tuning
- перевірки ідей

Але він все одно є simulation.

### 14. MT5 Strategy Tester

`Run MT5 Tester` працює інакше.

Програма:

1. генерує сигнали в Python
2. експортує їх у CSV
3. компілює спеціальний EA
4. пише `.set` і `.ini`
5. запускає окремий portable MT5 tester terminal

Далі вже MetaTrader 5 програє угоди у своєму середовищі.

Це ближче до execution reality, ніж Python simulation.

Тепер MT5 tester також запускається в більш правдивому режимі:

- `Model=4` -> `Every tick based on real ticks`
- `ExecutionMode=150` -> додається execution delay
- валюта тесту тепер узгоджена як `EUR`
- EA компілюється з коректним include path для `Trade.mqh`

Ці параметри задаються через:

- `mt5_tester_model`
- `mt5_execution_delay_ms`
- `backtest_currency`

### 15. Live-торгівля

У `Start live` логіка така:

1. для кожного символу готується signal stack
2. завантажується історія
3. робиться первинне навчання активних шарів
4. далі кожні `N seconds` оновлюється realtime dataset
5. генерується нове рішення
6. `TradeManager` вирішує, що робити з позицією

У live режимі програма:

- може відкривати позицію
- може закривати позицію
- може перевертати позицію
- може пересувати SL
- може пересувати TP

### 16. Керування ризиком

RiskManager відповідає за:

- `risk per trade`
- `max drawdown`
- `profit lock`
- `max trades per day`
- initial ATR-based stop
- initial ATR-based take profit
- trailing stop
- dynamic take profit
- lot sizing

Це працює і в backtest, і в live execution.

### 16.1. Як працюють `Max DD` і `Profit-lock` на рахунку `500 EUR`

У лівому блоці `Trade Settings` є 3 окремі ручки:

- `Max DD %`
- `Profit-lock trigger %`
- `Profit-lock giveback %`

Вони відповідають на 3 різні питання:

1. який максимальний відкат від піку equity ти готовий дозволити
2. після якого вже заробленого прибутку треба почати берегти прибуток
3. який відсоток від уже набраного прибутку можна віддати назад

#### `Max DD %`

Це жорсткий захист від занадто великої просадки.

Логіка:

- бот дивиться на поточний `equity`
- запам'ятовує найвищий `equity` у сесії або бектесті
- якщо відкат від цього піку стає більшим за `Max DD %`, нові входи блокуються

Приклад для `500 EUR`:

- `Max DD % = 10`
- стартовий баланс: `500`
- бот виріс до `540`
- 10% від піку `540` = `54 EUR`
- якщо `equity` впаде приблизно до `486 EUR`, нові входи зупиняться

Важливо:

- цей ліміт дивиться не тільки від старту `500`
- він дивиться від найвищого досягнутого `equity`

#### `Profit-lock trigger %`

Це не стоп, а момент “озброєння” захисту прибутку.

Логіка:

- поки бот не виріс достатньо, `profit-lock` не працює
- коли прибуток від стартового `equity` досягає заданого рівня, profit-lock вмикається

Приклад для `500 EUR`:

- `Profit-lock trigger % = 20`
- 20% від `500` = `100 EUR`
- отже profit-lock озброїться, коли `equity` дійде до `600 EUR`

До `600 EUR` цей захист ще не активний.

#### `Profit-lock giveback %`

Це правило після того, як profit-lock уже озброївся.

Логіка:

- бот дивиться, який максимальний прибуток уже був досягнутий
- потім дивиться, яку частину цього прибутку було віддано назад
- якщо віддано більше, ніж `Profit-lock giveback %`, нові входи блокуються

Приклад для `500 EUR`:

- `Profit-lock trigger % = 20`
- profit-lock озброївся після `600 EUR`
- далі бот виріс до `650 EUR`
- піковий прибуток = `150 EUR`
- `Profit-lock giveback % = 30`
- 30% від `150 EUR` = `45 EUR`

Отже якщо `equity` впаде з `650` до приблизно `605 EUR`, нові входи зупиняться.

#### Різниця між `Max DD` і `Profit-lock`

- `Max DD %` захищає від загальної просадки
- `Profit-lock` захищає вже накопичений прибуток

Простою мовою:

- `Max DD` = “не дай системі сильно впасти”
- `Profit-lock` = “якщо вже добре заробили, не віддай назад занадто багато”

#### Що відбувається після спрацювання

Коли спрацьовує:

- `Max DD`
- або `Profit-lock`

бот:

- не відкриває нові угоди

але:

- не кидає вже відкриті позиції
- продовжує їх супроводжувати
- може модифікувати `SL/TP`
- може закривати позиції

#### Рекомендовані стартові значення для `500 EUR`

Обережний режим:

- `Max DD % = 5`
- `Profit-lock trigger % = 10`
- `Profit-lock giveback % = 20`

Збалансований режим:

- `Max DD % = 8`
- `Profit-lock trigger % = 15`
- `Profit-lock giveback % = 25`

Агресивніший режим:

- `Max DD % = 12`
- `Profit-lock trigger % = 20`
- `Profit-lock giveback % = 30`

Найздоровіший старт для малого рахунку:

- `Max DD % = 8`
- `Profit-lock trigger % = 15`
- `Profit-lock giveback % = 25`
- `Risk % = 0.5 - 1.0`
- `Entry confidence = 0.20`
- краще `1` символ, а не `2` одразу

#### Просте правило

Якщо хочеш:

- меншу просадку -> зменшуй `Max DD` і `giveback`
- дати боту більше простору -> збільшуй `trigger` і `giveback`

#### Значення `0`

Для цих полів:

- `0` = вимкнено

Тобто:

- `Max DD % = 0` -> ліміт просадки вимкнений
- `Profit-lock trigger % = 0` -> profit-lock вимкнений
- `Profit-lock giveback % = 0` -> profit-lock теж фактично вимкнений

### 17. Як визначається Stop Loss і Take Profit

При відкритті угоди програма бере:

- сторону угоди
- ціну входу
- `ATR`
- поточний regime

Після цього:

- `SL` ставиться на основі `ATR x stop multiple`
- `TP` ставиться на основі `ATR x take profit multiple`

Далі йде адаптація:

- якщо ринок trend -> TP може ставати ширшим
- якщо volatility висока -> stop може ставати ширшим
- якщо позиція йде в плюс -> trailing підтягне stop
- якщо сила сигналу змінилась -> dynamic TP може зміститися

### 18. Чому програма може давати різні результати в різних режимах

Є кілька причин:

- Python backtest працює по барах
- MT5 tester працює всередині MetaTrader engine
- live працює з оновленням у реальному часі

Тому можуть відрізнятись:

- момент входу
- момент виходу
- intrabar SL/TP
- spread behavior
- fill logic
- результат trailing stop

### 19. GUI і керування

Головне вікно містить:

- Market Watch
- налаштування backtest / live
- `Signals`
- `Positions`
- `Backtest`
- `Layers`
- `Log`

У `Layers` можна:

- вмикати і вимикати шари
- вибирати backend sequence-моделі
- відкривати `Feature selector`
- зберігати все в `config.json`

У верхній частині є `Progress` bar.

Він показує прогрес для:

- loading symbols
- Python backtest
- MT5 tester launch
- live model preparation
- live cycle / waiting

### 20. Що найважливіше пам’ятати

- strategy дає первинний напрямок
- ML / DL / RL шари фільтрують і підсилюють рішення
- не всі шари треба вмикати одразу
- safest режим це поступове включення
- Python backtest потрібен для research
- MT5 tester потрібен для більш реалістичної перевірки
- live trading треба запускати спочатку в `Dry run`

## 12.1. Які AI-підходи реально є в боті

Нижче не “маркетингова назва”, а реальна карта того, які типи AI вже є в програмі.

### 1. Навчання з учителем (Supervised Learning)

Це головне ядро системи.

Сюди входять:

- `CatBoostMetaModel`
- `Tree ensemble`
- `Regime ML`
- `AI Exit Layer`
- частина `XGBoost stacker`

Що це означає:

- модель бачить historical features
- знає train target
- і вчиться:
  - брати або не брати сигнал
  - визначати режим
  - вирішувати, чи тримати угоду далі

Практично:

- це основний тип AI у боті
- якщо сказати просто, бот зараз в першу чергу `supervised ML system`

### 2. Глибинне та послідовнісне навчання

Це другий великий шар.

Сюди входять:

- `xLSTM`
- `GRU`
- `Mamba`
- `multi_arch_stack`
- `NextGenDirectorStack`
- `MambaStyleDirectorStack`

Що це означає:

- моделі дивляться не на один рядок ознак
- а на послідовність барів у часі
- тобто вчаться бачити temporal structure ринку

Практично:

- це найважливіше для `next_gen`
- це дуже важливо для `mamba_style`

### 3. Навчання з підкріпленням (RL)

У боті RL є, але як optional layer, не як головний двигун.

Сюди входить:

- `FinRL Layer`

Що він робить:

- може додавати policy-style probability до фінального рішення
- може бути research-layer для окремих експериментів

Важливо:

- якщо `FinRL Layer = OFF`, RL у бойовій логіці не бере участі
- тобто підтримка RL є, але вона не є центром поточного live-режиму

### 4. Foundation-моделі часових рядів

Це pretrained forecasting layer.

Сюди входять:

- `TimesFM`
- `Chronos`
- `Moirai`

Що вони роблять:

- дають foundation-level forecasting context
- не відкривають угоди самі
- а підсилюють director / stack logic

Практично:

- для safe practical режиму часто достатньо `timesfm_only`
- `all` варто вмикати після чесного порівняння

### 5. Правилова та евристична логіка

Бот не є “чистою нейромережею”.

Є ще великий rule-based шар:

- `RiskManager`
- `TradeManager`
- `strict risk gate`
- `ATR stop`
- `dynamic TP`
- `profit-lock`
- `max drawdown`
- `daily trade cap`

Тобто по факту бот — це:

- `AI decision stack`
- плюс `rule-based execution and risk control`

### 6. Ансамблева логіка

У боті майже все побудовано як комітет моделей, а не як одна модель.

Сюди входять:

- `CatBoost + tree ensemble`
- `sequence models`
- `director stack`
- `foundation context`
- optional `Regime ML`
- optional `AI Exit Layer`
- optional `FinRL`

Практично:

- бот більше схожий на комітет аналітиків
- ніж на одну “магічну” модель

### 7. Навчання без учителя (Unsupervised Learning)

У класичному сенсі unsupervised learning зараз не є сильним production-шаром.

Тобто в поточному бойовому стеку немає окремого головного шару на кшталт:

- `KMeans market regimes`
- `HDBSCAN clusters`
- `autoencoder latent clustering`
- `unsupervised anomaly regime engine`

Висновок:

- `supervised` — так, це ядро
- `deep sequence` — так, дуже важливо
- `RL` — так, як optional layer
- `unsupervised` — майже ні, не як основна бойова частина

### Коротка таблиця

| Підхід | Є в боті | Для чого | Наскільки важливий зараз |
|---|---|---|---|
| Supervised Learning | Так | Основний сигнал, regime, exit | Дуже важливий |
| Deep Sequence Learning | Так | Temporal structure ринку | Дуже важливий |
| Foundation Forecasting | Так | Додатковий forecasting context | Важливий |
| Reinforcement Learning | Частково | Optional policy blend | Другорядний / research |
| Unsupervised Learning | Майже ні | Немає окремого бойового ядра | Низька роль |

## 12.2. Реальна структура бота по папках і модулях

Нижче практична карта проєкту, щоб було зрозуміло, де що живе.

### 1. Головні керуючі файли

- `main.py`
  - головна orchestration-логіка
  - зв’язує MT5, train, backtest, live, manifests, registry
- `ui.py`
  - весь desktop GUI
- `config.py`
  - структура конфігу
- `config.json`
  - поточні робочі налаштування

Як це читати:

- `main.py` = мозок програми як системи
- `ui.py` = усе, що ти бачиш у вікні
- `config.json` = поточний практичний стан програми

### 2. Дані і підготовка ринку

- `data_manager.py`
  - завантаження історії
  - робота з OHLCV
- `data_lake.py`
  - data lake snapshots
- `datasets\builders`
  - manifests
  - research/training dataset building
- `datasets\splits`
  - purged walk-forward split logic

Практично:

- якщо треба зрозуміти, звідки бот бере ринок, дивись сюди

### 3. Ядро сигналу, моделей і виконання

- `signal_engine.py`
  - основна signal-scoring логіка
  - саме тут збираються шари в один signal frame
- `ml_model.py`
  - базовий `CatBoostMetaModel`
- `strategies.py`
  - базові strategy signal-і
- `regime.py`
  - heuristic regime logic
- `risk_manager.py`
  - SL/TP, volume, risk, locks
- `trade_manager.py`
  - open / close / modify / live position management
- `backtester.py`
  - Python backtest engine
- `mt5_tester.py`
  - MT5 Strategy Tester bridge
- `mt5_connector.py`
  - MT5 connection / orders / account access

Практично:

- хочеш зрозуміти, як бот думає — дивись `signal_engine.py`
- хочеш зрозуміти, як бот торгує — дивись `trade_manager.py` і `risk_manager.py`

### 4. Моделі

`models\sequence`

- sequence/deep stack
- `lstm_model.py`
- `multi_arch_stack.py`
- `next_gen_director.py`
- `mamba_style_director.py`
- `mamba2_core.py`

`models\tabular`

- tree ensemble / tabular helpers

`models\foundation`

- foundation services для `TimesFM / Chronos / Moirai`

`models\rl`

- `FinRL Layer`

`models\regime`

- `Regime ML`

`models\exits`

- `AI Exit Layer`

Практично:

- якщо тебе цікавить саме “які моделі ми маємо”, головна папка — `models`

### 5. Інфраструктура навчання

- `training\pipelines`
  - orchestrator-и і training pipelines
- `training\model_registry.py`
  - model registry
- `training\experiment_leaderboard.py`
  - leaderboard / ranking логіка
- `training\runtime`
  - device/runtime helpers

Практично:

- якщо тренування ламається або треба змінювати train-flow, дивись `training`

### 6. Research, звіти та результати

- `research`
  - benchmark scripts
  - audits
  - reports
- `outputs`
  - backtest results
  - parity reports
  - audits
  - summary artifacts
- `logs`
  - `app.log`

Практично:

- хочеш знайти, що реально сталося — дивись:
  - `logs\app.log`
  - `outputs`
  - `research\reports`

### 7. Сторона live-виконання

- `mql5`
  - MT5 replay EA
- `serving\onnx_runtime`
  - ONNX serving helpers
- `portfolio`
  - portfolio-related helpers
- `monitoring`
  - monitoring helpers

## 12.3. Як один live/backtest цикл проходить через систему

Ось найважливіший practical маршрут.

### 1. Запуск

Програма читає:

- `config.json`
- MT5 credentials
- поточний stack/scenario/layer state

### 2. Завантаження даних

Через `DataManager` і `MT5Connector` завантажуються:

- історичні бари
- поточні тики
- за потреби multi-timeframe context

### 3. Конвеєр ознак (feature pipeline)

З OHLCV будуються:

- returns
- trend features
- volatility features
- breakout / range
- session / calendar
- strategy state
- інші feature-groups modular pipeline

### 4. Ядро стратегії

Базова логіка формує:

- `market_regime`
- `strategy_name`
- `primary_signal`
- `signal_strength`

### 5. Стек моделей

Потім включається AI-шар:

- `CatBoost`
- optional `tree ensemble`
- optional `sequence stack`
- optional `director`
- optional `foundation`
- optional `Regime ML`
- optional `AI Exit Layer`
- optional `FinRL`

### 6. Фінальне рішення

На виході з’являються:

- `ml_probability`
- `model_confidence`
- `model_agreement`
- `final_signal`

### 7. Ризик і виконання

Потім `RiskManager` і `TradeManager` вирішують:

- чи можна входити
- яким лотом
- де ставити `SL`
- де ставити `TP`
- чи треба modify/open/close

### 8. Backtest або live

Після цього:

- `Python backtest` програє рішення на історії
- `MT5 backtest` replay-ить signal export у tester
- `live` відправляє реальні або dry-run ордери через MT5

### Схема однією стрічкою

`MT5/data -> features -> strategy core -> AI stack -> risk -> execution`

## 12.4. Як користуватись ботом на практиці: 4 основні сценарії

Нижче найкорисніші практичні сценарії, без зайвої теорії.

### Сценарій 1. Я хочу просто торгувати вже натренованою моделлю

1. Відкрий `Training Workspace`
2. У блоці `Trained Models` вибери потрібну модель
3. Натисни `Use selected model`
4. Переконайся, що:
   - символ підставився правильно
   - `Stack family` і `Scenario` підставились правильно
5. Перевір `Backtest Help`
6. Зроби короткий:
   - `Run Python Backtest`
   - `Run MT5 Backtest`
7. Якщо все ок, запускай:
   - `Start live`

### Сценарій 2. Я хочу натренувати нову модель

1. Вибери один символ
2. Вибери `Timeframe`
3. У `Layers` вибери:
   - `Stack family`
   - `Scenario`
   - за потреби layer-и
4. Якщо міняєш stack/layer-и, пам’ятай:
   - це вже нова модель
5. Вкажи:
   - `Train start`
   - `Train end`
6. Запусти:
   - `Train dedicated stack`
7. Після train:
   - перевір `Trained Models`
   - перевір `Backtest`
   - тільки потім думай про live

### Сценарій 3. Я хочу перевірити, чи новий layer реально корисний

Найправильніший порядок:

1. Візьми один символ
2. Візьми один період
3. Натренуй baseline:
   - `layer OFF`
4. Прогони:
   - `Python backtest`
   - `MT5 backtest`
5. Потім увімкни той самий layer:
   - `layer ON`
6. Перетренуй модель
7. Прогони ті самі backtests
8. Порівнюй:
   - `Net PnL`
   - `Win Rate`
   - `Drawdown`
   - `Profit Factor`
   - кількість угод

Приклади правильних `ON/OFF` тестів:

- `Regime ML OFF` vs `Regime ML ON`
- `AI Exit OFF` vs `AI Exit ON`
- `Gann OFF` vs `Gann ON`
- `FinRL OFF` vs `FinRL ON`

### Сценарій 4. Я хочу перенести модель на інший комп’ютер

1. У `Trained Models` вибери модель
2. Натисни `Export selected model`
3. Bundle з’явиться в:
   - `exports\model_bundles`
4. На іншому ПК натисни:
   - `Import model bundle`
5. Після імпорту модель одразу стане готовою для:
   - `Backtest`
   - `Live`

Важливо:

- foundation models типу `TimesFM` bundle не дублює
- їх треба мати на іншому ПК окремо

## 12.5. Які AI layer-и реально керують виходом

Нижче проста карта того, які layer-и впливають на:

- `Direction`
- `Confidence`
- `Entry`
- `Exit`
- `Size`
- `SL/TP`

| Layer | Direction | Confidence | Entry | Exit | Size | SL/TP |
|---|---|---:|---:|---:|---:|---:|
| `CatBoost / tabular core` | так | так | так | ні | ні | ні |
| `Sequence stack (xLSTM / TCN / GRU / Mamba)` | так | так | так | ні | ні | ні |
| `XGBoost Stacker / Director` | так | так | так | ні | ні | ні |
| `Sentiment Service (FinBERT)` | ні прямо | так | так непрямо | ні | ні | ні |
| `Regime ML` | ні прямо | так | так | ні | ні | ні |
| `Unsupervised Regime` | ні прямо | так непрямо | так непрямо | ні | ні | ні |
| `AI Exit Layer` | ні | ні | так | так | ні | ні |
| `RL Risk Service` | ні | ні | ні | ні | так | ні |
| `FinRL Layer` | ні прямо | так | так непрямо | ні | ні | ні |
| `Strict risk gate` | ні | так через фільтр | так | ні | ні | ні |
| `RiskManager / trailing / dynamic TP` | ні | ні | ні | так | так частково | так |

Що це означає простими словами:

- `Direction`
  - хто вирішує `BUY / SELL / HOLD`
  - головні: `CatBoost`, `Sequence stack`, `Director`

- `Confidence`
  - хто підсилює або послаблює віру в сигнал
  - головні: `Sentiment`, `Regime ML`, `Unsupervised Regime`, `FinRL`

- `Entry`
  - хто вирішує, чи пускати угоду
  - головні: `Director`, `AI Exit`, `Strict risk gate`

- `Exit`
  - хто вирішує, чи раніше закрити позицію
  - головний AI-layer: `AI Exit Layer`
  - далі вже rule-based частина:
    - `signal_flip`
    - `trailing_stop`
    - `dynamic_take_profit`

- `Size`
  - хто впливає на розмір позиції
  - головний AI-layer: `RL Risk Service`
  - далі вже це застосовує `RiskManager`

- `SL/TP`
  - зараз це переважно не AI
  - ними керують:
    - `RiskManager`
    - `trailing_stop`
    - `dynamic_take_profit`

Найкоротше:

- `Core / Director` каже: **куди**
- `Sentiment / Regime` каже: **наскільки віримо**
- `AI Exit` каже: **чи варто входити / чи вже пора виходити**
- `RL Risk` каже: **яким обсягом входити**
- `RiskManager` каже: **де захищати позицію**

## 13. Чому Python backtest і MT5 tester можуть давати різні результати

Тепер бот вирівняний краще: `MT5 tester` бере walk-forward сигнали, ближчі до Python backtest, а не full-sample fitted сигнали.

Також Python backtest тепер ближчий до реального execution, тому що:

- використовує historical spread
- використовує bid/ask logic
- використовує slippage
- має intrabar-модель для `SL/TP`
- оновлює захисні рівні до перевірки бару, як MT5 replay EA

Але повністю однакових результатів все одно може не бути, тому що:

- Python backtest симулює угоди по барах
- MT5 tester програє виконання всередині MetaTrader engine
- у MT5 може бути інша внутрішньобарна послідовність руху ціни
- spread / execution / fill logic у MT5 ближчі до реального terminal behavior
- Python backtest використовує спрощену модель комісії та виконання
- trailing stop і dynamic TP в Python оновлюються дискретно по барах
- у MT5 tester спрацьовування SL/TP може відбутися інакше всередині бару

Найважливіша різниця:

- `Python backtest` = research / fast simulation
- `MT5 tester` = ближче до execution reality MetaTrader 5

Тому нормальна практика така:

1. Ідею перевіряти через `Run backtest`
2. Потім перевіряти її через `Run MT5 Tester`
3. Якщо результати сильно різняться, дивитися:

- spread
- stop / tp logic
- lot sizing
- intrabar behavior
- signal timing

## 14. Де зберігаються всі дані

### Конфіг

- `D:\MT5_robot\017_CatBoost\config.json`

### Кеш історичних даних

- `D:\MT5_robot\017_CatBoost\cache`

### Сховище даних (`data lake`)

- `D:\MT5_robot\017_CatBoost\data\lake\raw`
- `D:\MT5_robot\017_CatBoost\data\lake\catalog.duckdb`

### Маніфести датасетів

- `D:\MT5_robot\017_CatBoost\datasets\manifests`

### Research-датасети

- `D:\MT5_robot\017_CatBoost\datasets\processed`

### Навчені моделі

- `D:\MT5_robot\017_CatBoost\models`

### Логи програми

- `D:\MT5_robot\017_CatBoost\logs\app.log`

### Результати backtest

- `D:\MT5_robot\017_CatBoost\outputs`

### Як зібрати research dataset з data lake

Можна зібрати reproducible dataset прямо з уже збережених lake snapshots:

```powershell
python main.py --mode research-dataset --symbols XAUUSD.r --timeframe M15 --source python_backtest --role primary --zone raw --limit-snapshots 1
```

Це:

- читає snapshots з `catalog.duckdb`
- збирає deduplicated dataset по `time`
- зберігає `.parquet` у `datasets/processed`
- створює окремий manifest у `datasets/manifests`

### Як зібрати versioned training dataset

Після `research dataset` можна зібрати окремий `training dataset`, який уже містить:

- `features`
- `labels`
- `sample weights`
- `feature_set_version`

Команда:

```powershell
python main.py --mode build-training-dataset --symbols XAUUSD.r --timeframe M15 --manifest-path D:\MT5_robot\017_CatBoost\datasets\manifests\research_dataset\your_manifest.json
```

Це:

- бере `research_dataset` manifest
- запускає поточний feature / signal / labeling pipeline
- зберігає `features.parquet`
- зберігає `labels.parquet`
- зберігає `weights.parquet`
- реєструє `feature_set_version`
- створює окремий `training_dataset` manifest

Feature set version зберігається в:

- `D:\MT5_robot\017_CatBoost\features\store\versions`

### Як запустити manifest-aware training pipeline

Можна тренувати поточний CatBoost pipeline прямо з dataset manifest:

```powershell
python main.py --mode train-manifest --symbols XAUUSD.r --timeframe M15 --manifest-path D:\MT5_robot\017_CatBoost\datasets\manifests\training_dataset\your_training_manifest.json
```

Це:

- читає `processed_parquet` з manifest
- готує ринкові фічі через поточний signal pipeline
- будує purged walk-forward split manifest
- запускає training/report pipeline
- зберігає training report у `research/reports`

Якщо dataset занадто малий або після labeling не лишилось trainable sample-ів, pipeline не падає, а повертає:

- `status = skipped_insufficient_samples`

Це нормальний захисний режим для слабких або занадто коротких датасетів.

### Результати реального MT5 tester

- `D:\MT5_robot\FPMarketsPortable_Tester\reports`

### Файли запуску MT5 tester

- `D:\MT5_robot\FPMarketsPortable_Tester\MQL5\Profiles\Tester`

### Файли сигналів для MT5 tester

- `D:\MetaQuotes\Terminal\Common\Files\CatBoostSignals`

### Ця інструкція

- `D:\MT5_robot\017_CatBoost\BOT_GUIDE.md`

### План `3-year deep stack + GPU training`

- `D:\MT5_robot\017_CatBoost\DEEP_STACK_3Y_GPU_PLAN.md`

### План `institutional Mamba Style`

- `D:\MT5_robot\017_CatBoost\MAMBA2_INSTITUTIONAL_LAB_PLAN.md`

## 15. Топ сценарії і рейтинг систем

Цей блок зберігає окремий reference по найприбутковіших сценаріях, щоб до нього можна було завжди повернутися через кнопку `Info`.

Умови цього benchmark:

- період: `2026-04-01 -> 2026-05-01`
- стартовий баланс: `500 EUR`
- ризик: `1%` на угоду
- `Lot mode = Auto`
- символи:
  - `XAUUSD.r`
  - `EURUSD.r`
  - `US500`
- системи:
  - `mean_reversion_session`
  - `deep_hud_stack`
  - `gold_trend_balanced`

Файли результатів:

- raw sweep:
  - `D:\MT5_robot\017_CatBoost\outputs\scenario_sweep_compact_20260523.csv`
- top-5 with MT5 verification:
  - `D:\MT5_robot\017_CatBoost\outputs\scenario_top5_mt5_verified_20260523.csv`
- system ranking:
  - `D:\MT5_robot\017_CatBoost\outputs\scenario_system_ranking_compact_20260523.csv`

### Топ-5 найприбутковіших сценаріїв

1. `XAUUSD.r | M15 | mean_reversion_session`
   - `Net PnL = +99.88`
   - `Win Rate = 81.82%`
   - `End Balance = 599.88`
   - `Drawdown = 0.86%`
   - MT5 report:
     - `D:\MT5_robot\017_CatBoost\outputs\mt5_report_XAUUSD_r_M15_mean_reversion_session_20260523.htm`

2. `XAUUSD.r | M15 | deep_hud_stack`
   - `Net PnL = +91.46`
   - `Win Rate = 62.22%`
   - `End Balance = 591.46`
   - `Drawdown = 2.05%`
   - MT5 report:
     - `D:\MT5_robot\017_CatBoost\outputs\mt5_report_XAUUSD_r_M15_deep_hud_stack_20260523.htm`

3. `XAUUSD.r | M30 | mean_reversion_session`
   - `Net PnL = +59.52`
   - `Win Rate = 63.64%`
   - `End Balance = 559.52`
   - `Drawdown = 0.88%`
   - MT5 report:
     - `D:\MT5_robot\017_CatBoost\outputs\mt5_report_XAUUSD_r_M30_mean_reversion_session_20260523.htm`

4. `US500 | M30 | mean_reversion_session`
   - `Net PnL = +48.37`
   - `Win Rate = 69.23%`
   - `End Balance = 548.37`
   - `Drawdown = 0.48%`
   - MT5 report:
     - `D:\MT5_robot\017_CatBoost\outputs\mt5_report_US500_M30_mean_reversion_session_20260523.htm`

5. `EURUSD.r | M30 | deep_hud_stack`
   - `Net PnL = +45.85`
   - `Win Rate = 52.78%`
   - `End Balance = 545.85`
   - `Drawdown = 1.57%`
   - MT5 report:
     - `D:\MT5_robot\017_CatBoost\outputs\mt5_report_EURUSD_r_M30_deep_hud_stack_20260523.htm`

### Рейтинг систем

1. `mean_reversion_session`
   - `9 runs`
   - `8 profitable`
   - `total Net PnL = +276.73`
   - `avg Net PnL = +30.75`

2. `deep_hud_stack`
   - `9 runs`
   - `7 profitable`
   - `total Net PnL = +196.83`
   - `avg Net PnL = +21.87`

3. `gold_trend_balanced`
   - `7 runs`
   - `5 profitable`
   - `total Net PnL = +76.91`
   - `avg Net PnL = +10.99`

### Практичний висновок

- якщо потрібен максимальний прибуток зараз:
  - `XAUUSD.r + M15 + mean_reversion_session`
- якщо потрібен сильний deep-режим:
  - `XAUUSD.r + M15 + deep_hud_stack`
- якщо потрібна найкраща система загалом серед цього benchmark:
  - `mean_reversion_session`

### Як повторити цей сценарій у програмі

Для найкращого сценарію:

1. Виберіть `XAUUSD.r`
2. Поставте:
   - `Timeframe = M15`
   - `Start date = 2026-04-01`
   - `End date = 2026-05-01`
   - `Initial deposit = 500`
   - `Risk % = 1`
   - `Lot mode = Auto`
3. У вкладці `Layers` виберіть `mean_reversion_session`
4. Натисніть `Apply preset`
5. Натисніть `Run backtest`
6. Потім натисніть `Run MT5 Tester`
7. За потреби натисніть `Train dedicated stack`

### Як це працює

- `Run backtest`
  - швидкий внутрішній Python backtest
- `Run MT5 Tester`
  - реальний `MetaTrader 5 Strategy Tester`
- `Train dedicated stack`
  - перенавчання:
    - `CatBoost`
    - `Tree Ensemble`
    - `xLSTM / GRU / Mamba + XGBoost director`

### Окрема модель для кожного символу

Програма тепер працює в режимі `dedicated symbol stack`:

- кожен символ має власні артефакти моделі
- кожен таймфрейм має власний model stack
- `XAUUSD.r M15` і `EURUSD.r M15` не ділять одну модель між собою
- після `Train dedicated stack` створюється status-файл:
  - `models/catalog/<SYMBOL>_<TIMEFRAME>_stack_status.json`

Це означає:

- `backtest`
  - використовує symbol-scoped model paths
- `MT5 tester`
  - використовує symbol-scoped model paths
- `live`
  - використовує symbol-scoped model paths

У лівій панелі GUI під `Selected` видно поточний стан dedicated stack для вибраного символу.

### Вкладка Training

У програмі тепер є окрема вкладка `Training`.

Там можна:

- запускати `Train dedicated stack`
- дивитися окремий `training progress`
- дивитися `training log`
- бачити `training history`
- відкривати:
  - останній `report`
  - `status file`

Параметри, які можна міняти прямо у вкладці:

- `epochs`
- `batch`
- `GPU batch`
- `CPU batch`
- `sequence length`
- `min samples`
- `hidden size`
- `device`
- `AMP`
- список deep timeframes

У блоці `Selected Stack` видно:

- які моделі зараз входять у стек
- скільки всього моделей буде тренуватись
- для якого символу і таймфрейму тренується dedicated stack

### GPU-ready deep training

Deep stack тепер уже підготовлений під `GPU/CUDA`:

- `xLSTM`, `GRU`, `Mamba` тренуються через unified runtime layer
- підтримуються:
  - `device = auto / cpu / cuda`
  - `AMP`
  - `GradScaler`
  - `pin_memory`
  - `DataLoader workers`
  - optional `torch.compile`
- якщо `CUDA` недоступна або встановлений `CPU-only torch`, програма автоматично переходить у `CPU fallback`
- причина fallback записується в runtime metrics і показується в train-stack log

Важливо:

- код уже готовий до `RTX 3090`
- але для реального GPU-тренування потрібен `CUDA-enabled PyTorch`

### Сімейства стеків: `current` / `next_gen` / `mamba_style`

У програмі тепер є дві паралельні сім'ї стеків:

- `current`
- `next_gen`

`current`:

- старий стабільний стек
- використовує вже знайомий `CatBoost + Tree + xLSTM/GRU/Mamba + director`

`next_gen`:

- окрема нова сім'я
- не перетирає `current`
- має власні status/model файли
- може використовувати foundation-model features

Щоб тренувати саме `next_gen`:

1. Відкрийте `Training`
2. Виберіть `Stack family = next_gen`
3. Виберіть `Foundation mode`
4. Виберіть `Advanced router`
5. За потреби увімкніть `Strict risk gate`
6. Натисніть `Train dedicated stack`

Щоб тестувати саме `next_gen`:

1. Відкрийте `Layers`
2. Виберіть `Stack family = next_gen`
3. Виберіть `Foundation mode`
4. Увімкніть:
   - `Sequence Models`
   - `xLSTM Layer`
   - `GRU Layer`
   - `Mamba Layer`
   - `XGBoost Stacker`
5. Поставте `Sequence backend = multi_arch_stack`
6. Натисніть `Save layer settings`
7. Після цього запускайте:
   - `Run backtest`
   - або `Run MT5 Tester`

Режими `Foundation mode`:

- `all`
- `timesfm_only`
- `chronos_only`
- `moirai_only`
- `timesfm_chronos`
- `timesfm_moirai`
- `chronos_moirai`
- `disabled`

### Foundation-model features у next_gen

У `next_gen` підключені локальні foundation-моделі:

- [timesfm-2.0-500m-pytorch](/D:/MT5_robot/017_CatBoost/external_models/timesfm-2.0-500m-pytorch)
- [chronos-bolt-tiny](/D:/MT5_robot/017_CatBoost/external_models/chronos-bolt-tiny)
- [moirai-1.0-R-small](/D:/MT5_robot/017_CatBoost/external_models/moirai-1.0-R-small)

Вони не замінюють увесь стек напряму. Зараз вони додають у `next_gen` додаткові forecast-ознаки:

- `foundation_timesfm_signal`
- `foundation_timesfm_spread`
- `foundation_chronos_signal`
- `foundation_chronos_spread`
- `foundation_moirai_signal`
- `foundation_moirai_spread`

Далі ці ознаки йдуть у `next_gen director` разом із:

- `regime router`
- `strict risk gate`
- multi-timeframe sequence features

### Як зрозуміти, що foundation-моделі реально працюють

Під час `next_gen` smoke-test було підтверджено:

- `TimesFM` -> `loaded@cuda`
- `Chronos` -> `loaded@cuda`
- `Moirai` -> `loaded@cpu`

Звіт цього тесту:

- [next_gen_foundation_smoke_20260524.json](/D:/MT5_robot/017_CatBoost/outputs/next_gen_foundation_smoke_20260524.json)

Там видно:

- `stack_family = next_gen`
- `stack_variant = ngse` / `NGSE` (Next-Gen Sequence Ensemble; старий сумісний alias: `mamba2_scaffold`)
- `foundation_status`
- `director_counts`
- `runtime_info`

### Копіювання логів

У вкладці `Training` є кнопка:

- `Copy training log`

У вкладці `Log` є кнопка:

- `Copy app log`

Також правий клік по полю логу відкриває меню:

- `Copy selection`
- `Copy all`

## 16. Рекомендований порядок роботи

1. Запустити `run_app.bat`
2. Відкрити `Info`
3. Вибрати символи
4. Зробити backtest
5. Подивитися результати у `Backtest`
6. Запустити `Start live` у `Dry run`
7. Перевірити сигнали, позиції та лог
8. Лише після перевірки переходити до реальних ордерів

## 17. Якщо щось не працює

1. Подивіться вкладку `Log`
2. Подивіться файл `logs\app.log`
3. Запустіть `run_app_debug.bat`
4. Перевірте, чи MT5 термінал доступний
5. Перевірте, чи не закритий рахунок або символ
## Order Flow / Tick AI: CNN + Transformer Hybrid

### Що це робить

`Order Flow / Tick AI` — це окремий керований шар для аналізу дуже близької до ринку структури:

- стакан / market book;
- тики;
- microstructure;
- delta;
- imbalance;
- spread expansion;
- liquidity sweep pressure.

У Layers його можна вмикати або вимикати галочкою `Order Flow / Tick AI`. Готовий сценарій для тесту: `orderflow_tick_ai_lab`.

### Як працює модель

Всередині додано архітектуру `orderflow_cnn_transformer`:

- `CNN` ловить короткі локальні імпульси: різке розширення spread, серії aggressive ticks, локальний дисбаланс.
- `Transformer` аналізує послідовність цих імпульсів і дивиться, чи складаються вони в сильний BUY/SELL/HOLD контекст.
- `XGBoost director`, якщо увімкнений, може змішувати цей голос з іншими deep-layer голосами.

### Які ознаки додаються

Коли шар увімкнений, бот додає order-flow features:

- `of_spread_points_proxy` — поточний/історичний spread.
- `of_spread_zscore` — наскільки spread розширився відносно норми.
- `of_price_delta` — коротка зміна ціни.
- `of_signed_volume` — volume з напрямком tick rule.
- `of_cumulative_delta` — накопичена delta.
- `of_delta_pressure` — зміна cumulative delta.
- `of_buy_imbalance` — перевага покупців.
- `of_sell_imbalance` — перевага продавців.
- `of_imbalance` — чистий дисбаланс buy проти sell.
- `of_microprice_proxy` — proxy microprice.
- `of_microprice_distance` — дистанція ціни до microprice proxy.
- `of_tick_rule` — напрямок останнього tick руху.
- `of_tick_intensity` — інтенсивність тикового/volume руху.
- `of_liquidity_sweep_score` — ознака можливого sweep / різкого зняття ліквідності.

### Важливий нюанс для backtest

Якщо в backtest є тільки OHLCV/M15 bars, бот будує bar-proxy order-flow ознаки з `volume`, `spread`, candle pressure і range. Це корисно для A/B порівняння, але це не те саме, що справжній tick/order-book backtest.

Для максимального ефекту в live потрібні якісні тики й market book від MT5/брокера. У коді вже є окремі функції для читання `copy_ticks_range` і `market_book_snapshot`, щоб надалі підключати повну tick/book історію.

### Як користуватись

1. Відкрий `Layers`.
2. Увімкни `Order Flow / Tick AI`.
3. Або вибери сценарій `orderflow_tick_ai_lab`.
4. Натисни `Apply scenario`.
5. Натренуй нову model version.
6. Запускай backtest на тих самих датах, що й базова модель, щоб чесно порівняти результат.

Після ввімкнення цього шару стару модель використовувати як “ту саму” вже не можна: змінюється набір features і додається нова deep-архітектура, тому потрібне нове тренування.

## RL Self-Learning Lab: PPO / SAC / TD3 / DreamerV3

### Що додано

У боті є керований `RL Risk Service` і optional `FinRL Layer`. Тепер для них можна вибирати алгоритм і runtime:

- `PPO`
- `SAC`
- `TD3`
- `DreamerV3`
- `Stable-Baselines3`
- `Ray RLlib`

У `Training Workspace -> Setup` є блок `RL Self-Learning Lab`, де можна вибрати:

- `RL Risk algo`
- `RL Risk runtime`
- `FinRL algo`
- `FinRL runtime`

### Що реально підключено зараз

`Stable-Baselines3` реально використовується для:

- `PPO`
- `SAC`
- `TD3`

Ці алгоритми тренуються через той самий trading environment, який уже використовував PPO: стан включає features, ціну, позицію і cash ratio, а дія є continuous action від `-1` до `+1`.

`DreamerV3` і `Ray RLlib` зараз додані як experimental selectable режим. У desktop live вони безпечно fallback-яться до PPO, якщо окремий RLlib service не підключений. Це зроблено спеціально, щоб не зламати роботу програми і не підвісити live через важкий research runtime.

### Який алгоритм тестувати

- `PPO` — перший базовий тест. Найстабільніший і найменш вибагливий.
- `SAC` — добрий кандидат для risk sizing, бо працює з continuous action і краще досліджує простір дій.
- `TD3` — схожий напрямок continuous-control, але часто більш консервативний і менш шумний.
- `DreamerV3` — перспективний world-model підхід, але його краще тестувати окремим research-сервісом через Ray RLlib, не напряму всередині desktop GUI.

### Готові сценарії

- `rl_ppo_sb3_lab`
- `rl_sac_sb3_lab`
- `rl_td3_sb3_lab`
- `rl_dreamerv3_rllib_lab`

Для чесного порівняння:

1. Вибери один RL-сценарій.
2. Натисни `Apply scenario`.
3. Натренуй нову model version.
4. Запусти backtest на однаковому періоді.
5. Порівняй `Net PnL`, `Win Rate`, `Profit Factor`, `Drawdown`, кількість угод і стабільність.

### Важливо

RL у цьому боті не має самостійно “вгадувати напрямок” замість основного AI. Його практична роль:

- зменшити ризик при слабкому сигналі;
- підняти risk fraction при сильному сигналі;
- запропонувати execution score;
- за потреби розбити виконання на кілька частин.

Тобто RL тут — це risk/execution brain, а не повна заміна CatBoost/xLSTM/Chronos/Order Flow ядра.

## Regime Detection AI

### Що це

`Regime Detection AI` — це окремий AI-модуль, який визначає не напрямок угоди, а стан ринку. Він допомагає основному ядру зрозуміти, у якому середовищі зараз працює стратегія.

Модуль визначає такі режими:

- `trend`
- `mean_reversion`
- `volatility_expansion`
- `accumulation`
- `manipulation`
- `news_regime`
- `neutral`

### Які методи доступні

У `Training Workspace -> Setup -> Regime Detection AI` можна вибрати метод:

- `gmm` — Gaussian Mixture Model, базовий стабільний режим.
- `bayesian_switching` — Bayesian Gaussian switching, м'якший probabilistic режим.
- `kmeans` — швидкий кластерний baseline.
- `clustering` — alias для кластерного режиму.
- `hmm` — Hidden Markov Models, якщо встановлений `hmmlearn`; інакше безпечно fallback на GMM.
- `hdbscan` — density clustering, якщо встановлений `hdbscan`; інакше безпечно fallback на GMM.

### Як бот використовує режими

- `trend` — дозволяє трендовій логіці працювати агресивніше.
- `mean_reversion` — підходить для відкатів і повернення до середнього.
- `volatility_expansion` — сигналізує про розширення волатильності; слабкі входи фільтруються жорсткіше.
- `accumulation` — показує стискання/накопичення перед потенційним рухом.
- `manipulation` — означає підозру на sweep, spread spike або різкий order-flow дисбаланс.
- `news_regime` — означає, що новини або sentiment можуть сильно впливати на ціну.

### Готові сценарії

- `regime_gmm_lab`
- `regime_bayesian_switching_lab`
- `regime_hmm_lab`
- `regime_hdbscan_lab`

Для чесного тесту:

1. Вибери regime-сценарій.
2. Натисни `Apply scenario`.
3. Натренуй нову модель.
4. Запусти backtest на тих самих датах, що і базовий сценарій.
5. Порівняй win rate, drawdown, profit factor, кількість угод і те, чи не стало занадто мало входів.

### Важливо

Regime Detection AI не відкриває угоди сам. Його роль — контекст і фільтр. Якщо режим `manipulation`, `news_regime` або `volatility_expansion`, бот може ставати обережнішим, особливо якщо confidence низький.

## 18. AI Scalper Workspace

### 18.1. Що це

`AI Scalper Workspace` — це майже окремий інструмент усередині платформи для швидких входів. Його задача не просто “дати більше угод”, а пропускати тільки ті короткі входи, де зійшлися структура, імпульс, ліквідність, session timing, spread і confidence.

Готовий сценарій: `ai_scalper_lab`.

Готовий layer preset: `ai_scalper_lab`.

### 18.2. Чому не LSTM

Для скальпера старий LSTM/GRU/Mamba-style стек не є головним шляхом. У готовому сценарії `ai_scalper_lab` вони вимкнені.

Скальпер використовує:

- `LightGBM-capable Tree Ensemble` для direction поруч із CatBoost baseline
- `PatchTST` для time-series context
- `TFT` для feature/attention context
- `CNN + Transformer` через `Order Flow / Tick AI`
- `PPO/SAC/TD3` для risk/execution, але тільки через rule constraints

### 18.3. Логіка входу

Порядок такий:

1. Regime detection
2. Liquidity sweep / liquidity grab
3. Displacement candle
4. FVG retest
5. AI confidence scoring
6. Execution

Приклад:

- BUY probability = 0.78
- Regime confidence = HIGH
- Volatility = EXPANDING
- Liquidity sweep detected = TRUE
- Spread filter = OK
- Session = London або NY open

Тільки тоді scalper дозволяє вхід.

### 18.4. Які features дають edge

`AI Scalper Edge` додає окремі ознаки:

- `scalper_tick_speed` — швидкість руху тика або bar-proxy руху
- `scalper_delta` — buyer/seller pressure proxy
- `scalper_delta_acceleration` — прискорення delta
- `scalper_liquidity_grab_bull`
- `scalper_liquidity_grab_bear`
- `scalper_displacement_atr`
- `scalper_volatility_compression`
- `scalper_compression_breakout`
- `scalper_fvg_retest_bull`
- `scalper_fvg_retest_bear`
- `scalper_london_open`
- `scalper_ny_open`
- `scalper_asia_range_position`
- `scalper_spread_pressure`

### 18.5. Risk management

Для скальпера стоп не фіксований. Він адаптивний:

- `Stop ATR` — стоп у ATR-одиницях
- `Take profit ATR` — тейк у ATR-одиницях
- `Trailing ATR` — підтягування стопа, коли ціна пішла у правильний бік

Dynamic position sizing залежить від:

- volatility
- drawdown
- confidence
- regime
- rule constraints

### 18.6. Spread filter

Для скальпера spread критичний.

Не торгувати, якщо:

- spread високий
- rollover
- низька ліквідність
- session filter не дозволяє вхід

У вкладці `Scalper` параметр `Max spread points` задає верхню межу spread.

### 18.7. RL безпека

RL може вчитися:

- timing entry
- timing exit
- scaling
- trailing
- position sizing

Але RL сам по собі небезпечний. Тому в боті використовується принцип:

`RL + rule constraints`

Тобто RL не має права самостійно відкривати що завгодно. Він працює тільки після того, як пройдені regime, liquidity, displacement, FVG, confidence, spread і session фільтри.

### 18.8. Як користуватись

1. Відкрий вкладку `Scalper`.
2. Натисни `Apply AI Scalper scenario`.
3. Перевір, що `Enable AI Scalper layer` увімкнений.
4. За потреби зміни `Confidence threshold`, `Max spread points`, `Session filter`, `Stop ATR`, `Take profit ATR`.
5. Натисни `Save scalper settings`.
6. Натренуй окрему модель.
7. Запусти backtest на тому самому періоді, що й базовий сценарій.
8. Порівняй `Win Rate`, `Net PnL`, `Profit Factor`, `Drawdown`, кількість угод.

### 18.9. Важливо

Після ввімкнення `AI Scalper Layer` потрібно тренувати нову model version. Це вже інший набір features і інша логіка входу, тому стару модель не можна чесно порівнювати як “ту саму”.

## 19. Institutional Feature Engineering Edge

### 19.1. Що додано

Додано окремий сценарій `institutional_feature_edge_lab` і нові feature-групи в `Feature selector`.

Це не замінює старі моделі автоматично. Це research/lab шлях для A/B тестів: вибрати сценарій, натренувати нову версію, прогнати backtest на тому самому періоді й порівняти результат.

1.19.1.1. Додано окрему групу `Institutional Context`. Вона не видаляє старі MA/RSI/Stochastic-фічі, а додає до них більш “фондовий” контекст:

- Hurst regime;
- relative strength проти DXY/US10Y/VIX, якщо такі колонки або feed-и доступні;
- відстань до London open і New York open;
- London/NY overlap;
- bar-proxy volume imbalance;
- buy/sell pressure;
- volume delta acceleration;
- session volatility pressure.

1.19.1.2. Якщо DXY/US10Y/VIX ще не підключені як окремі ряди даних, відповідні relative-strength колонки безпечно заповнюються нулями. Pipeline не падає, а коли ці дані будуть підключені, модель почне бачити міжринковий контекст.

### 19.2. Price Action / Smart Money Concepts

Група `Smart Money Concepts` додає:

- liquidity sweep bull/bear
- BOS up/down
- CHOCH
- FVG bull/bear
- order block bull/bear
- imbalance
- displacement
- inducement
- internal liquidity
- external liquidity
- mitigation
- volume confirmation

### 19.3. Gann + Cycles

Група `Gann + Cycles Advanced` додає:

- Gann angle 1x1
- Gann angle 2x1
- Square of 9 phase sin/cos
- lunar cycle
- planetary resonance proxy
- harmonic resonance
- vibration energy
- Bartels-style cycle score

Це research features. Їх треба оцінювати тільки через backtest, не вважати автоматично “магічним edge”.

### 19.4. Statistical Edge

Група `Statistical Edge` додає:

- Hurst exponent
- entropy
- fractal dimension
- skewness
- kurtosis
- variance regime
- tail risk
- autocorrelation

Ці ознаки допомагають моделі розуміти, чи ринок більше трендовий, шумовий, флетовий або нестабільний.

### 19.4.1. Institutional Context

Група `Institutional Context` додає фічі, які краще відповідають ідеї пошуку ринкового edge, а не просто набору стандартних індикаторів:

- `inst_hurst_64`, `inst_hurst_192` — коротший і довший Hurst-контекст;
- `inst_hurst_trend_mode` — ринок більше схожий на momentum/trend;
- `inst_hurst_mean_reversion_mode` — ринок більше схожий на mean reversion/chop;
- `inst_hurst_regime_balance` — плавний баланс між reversion і trend;
- `inst_minutes_to_london_open`, `inst_london_open_proximity` — наскільки близько London open;
- `inst_minutes_to_ny_open`, `inst_ny_open_proximity` — наскільки близько New York open;
- `inst_london_ny_overlap` — активне overlap-вікно London/NY;
- `inst_relative_strength_dxy_20` — сила символа відносно DXY, якщо DXY feed доступний;
- `inst_relative_strength_us10y_20` — сила символа відносно US10Y/bond yield, якщо feed доступний;
- `inst_relative_strength_vix_20` — сила символа відносно VIX/risk-off контексту, якщо feed доступний;
- `inst_cross_asset_confirmation` — агрегований macro-confirmation proxy;
- `inst_volume_imbalance_20`, `inst_volume_imbalance_50` — buyer/seller pressure proxy з OHLCV;
- `inst_volume_delta_accel` — прискорення volume delta;
- `inst_buy_pressure_20`, `inst_sell_pressure_20` — rolling buy/sell pressure proxy;
- `inst_session_volatility_pressure` — чи зросла волатильність саме в активну сесію;
- `inst_atr_session_pressure` — ATR pressure відносно останнього режиму.

Це корисно для XAUUSD, BTCUSD, індексів і валютних пар, де напрямок часто залежить не тільки від графіка, а й від сесії, долара, ставок, risk-on/risk-off і volume pressure.

### 19.5. Advanced Microstructure

Група `Microstructure Advanced` додає:

- order-flow imbalance proxy
- bid pressure
- ask pressure
- volume delta
- tick acceleration
- spread pressure

Якщо немає справжньої tick/book історії, бот будує bar-proxy ознаки з OHLCV/spread.

### 19.6. Alternative Data Context

Група `Alternative Data Context` готова приймати:

- FinBERT/news sentiment
- Twitter/X sentiment
- Reddit sentiment
- macro calendar risk
- central bank speech risk
- VIX
- bonds / US10Y
- DXY
- cross-asset correlations

Якщо ці feed-и ще не підключені, відповідні колонки безпечно дорівнюють нулю і не ламають pipeline.

### 19.7. Як користуватись

1. Відкрий `Layers`.
2. Вибери `institutional_feature_edge_lab`.
3. Натисни `Apply scenario`.
4. Відкрий `Feature selector`, якщо хочеш вручну вимкнути якусь feature-групу.
5. Натренуй нову model version.
6. Запусти backtest на тому самому періоді, що й базовий сценарій.
7. Порівняй win rate, net pnl, profit factor, drawdown і кількість угод.

1.19.7.1. Якщо ти просто хочеш додати ці фічі до іншого сценарію, відкрий `Calculation Selector` і залиш `Institutional Context` увімкненим. Старі фічі не видалені.

1.19.7.2. Після додавання `Institutional Context` треба тренувати нову модель, бо змінюється список feature columns.

### 19.8. Головне правило

Будь-яка зміна feature set означає: потрібне нове тренування. Інакше порівняння буде нечесне.

## 20. Backtesting Engines: custom event, vectorbt, backtrader

### 20.1. Де вибирати

У лівій панелі `Trade Settings` і в `Controls -> Risk, Period & Entry` є поле `Backtest engine`.

Доступні варіанти:

- `custom_event`
- `vectorbt`
- `backtrader`

### 20.2. custom_event

`custom_event` — це наш основний і найточніший Python backtest engine.

Він враховує:

- frozen-model inference без retrain у backtest
- MT5-parity режим
- spread
- slippage
- commission
- dynamic position sizing
- ATR stop loss
- dynamic take profit
- trailing stop
- AI Exit
- daily trade cap
- max drawdown
- profit-lock
- intrabar pessimistic/optimistic/distance logic

Для практичного порівняння з live це головний engine.

### 20.3. vectorbt

`vectorbt` — швидкий векторний research engine.

Його роль:

- швидко перевіряти напрямок сигналів
- швидко робити A/B research
- швидко бачити equity curve по сигналам

Важливо: `vectorbt` у цій інтеграції легший за `custom_event`. Він не повторює повністю весь intrabar SL/TP/trailing engine, тому його результат треба сприймати як research check, а не як фінальну live-оцінку.

### 20.4. backtrader

`backtrader` — event-driven research engine.

Його роль:

- перевірка логіки через класичний подієвий backtesting framework
- окремий research-погляд на сигнали
- зручна база для майбутніх складніших стратегій і broker-like simulation

Якщо `backtrader` не встановлений, бот не падає. Він автоматично повертається до `custom_event`, а в summary буде видно `resolved_backtest_engine = custom_event_fallback_from_backtrader`.

### 20.5. Як читати результат

У backtest payload і manifest зберігається:

- `backtest_engine` — що ти вибрав
- `resolved_backtest_engine` — що реально використалося

Приклад:

- вибрав `vectorbt`
- якщо пакет доступний, буде `resolved_backtest_engine = vectorbt`
- якщо пакет або runtime недоступний, буде fallback на `custom_event`

### 20.6. `Close on flat signal`

`Close on flat signal` керує тим, що робити з уже відкритою позицією, коли модель дала `final_signal = 0`.

- `ON` — позиція закривається на flat/0 signal. Це ближче до Python signal replay і тепер так само передається в MT5 Strategy Tester через `InpCloseOnFlat=true`. Зазвичай дає більше угод і чесніше порівняння Python ↔ MT5.
- `OFF` — позиція не закривається на `0`, а тримається до протилежного сигналу, SL/TP, AI Exit або кінця тесту. Це може давати значно менше угод, бо MT5 одна позиція може висіти довго.

Коли використовувати:

- для порівняння Python і MT5 став `ON`;
- для trend-holding експериментів можна ставити `OFF`;
- після зміни цього параметра модель перенавчати не треба, бо це execution/backtest-логіка, а не training feature.

### 20.7. Практична рекомендація

Для реальної оцінки прибутку:

1. Спочатку `custom_event`
2. Потім `MT5 Backtest`
3. `vectorbt` використовувати для швидкого research
4. `backtrader` використовувати для event-driven експериментів

Не порівнюй `vectorbt` напряму з `custom_event` як однакову фізику виконання. Це різні engines з різною деталізацією.

## 21. Hybrid AI + Quant + SMC

### 21.1. Що додано

Додано новий сценарій `hybrid_quant_smc_lab`.

Це не просто ще одна нейромережа. Це гібридний стек:

- SMC feature engineering
- статистичні features
- цикли і Gann/cycle context
- AI sequence stack
- order-flow / tick AI
- NLP/news sentiment
- unsupervised regime detection
- RL risk management
- volatility modeling
- portfolio optimization

### 21.2. Для чого цей сценарій

Ідея сценарію: бот не має дивитися тільки на одну модель direction.

Він має бачити:

- де ліквідність
- чи був sweep / grab
- чи є displacement
- чи є imbalance / FVG-style pressure
- який режим ринку
- чи волатильність розширюється
- чи новини можуть ламати сигнал
- чи варто зменшити ризик через RL
- чи портфельний ризик зараз дозволяє нормальний розмір позиції

### 21.3. Що включає сценарій

`hybrid_quant_smc_lab` вмикає:

- `Modular Feature Pipeline`
- `Triple Barrier`
- `Meta-labeling`
- `Sample Weighting`
- `Model Registry`
- `Sequence Models`
- `xLSTM`
- `TCN`
- `PatchTST`
- `TFT`
- `Order Flow / Tick AI`
- `XGBoost Stacker`
- `AI Exit`
- `NLP Sentiment Service`
- `Unsupervised Regime`
- `RL Risk Service`
- `Portfolio Optimization`
- `Ensemble Layer`

### 21.4. Portfolio Optimization

Новий layer `Portfolio Optimization` не вирішує BUY або SELL.

Він керує risk budget.

У поточній версії він робить безпечний volatility-targeting:

- рахує realized volatility
- порівнює її з цільовою волатильністю
- створює `portfolio_risk_multiplier`
- у Python backtest цей multiplier впливає на position sizing

Якщо ринок стає занадто волатильний, multiplier зменшує розмір позиції.

Якщо ринок спокійніший, multiplier може дозволити нормальний risk budget.

### 21.5. Як запустити

1. Відкрий вкладку `Layers`.
2. У полі `Scenario` вибери `hybrid_quant_smc_lab`.
3. Натисни `Apply scenario`.
4. Перевір, що `Stack family = xlstm_chronos_lab`.
5. Натренуй нову модель.
6. Запусти `Python Backtest`.
7. Для фінальної перевірки запусти `MT5 Backtest`.

### 21.6. Чи треба тренувати заново

Так.

Цей сценарій змінює дуже багато:

- feature set
- sequence architecture
- order-flow контекст
- sentiment/regime/RL контекст
- ensemble behavior
- risk-budget layer

Тому стару модель під цей scenario використовувати не треба. Для чесного порівняння тренуй окрему model version.

### 21.7. Як порівнювати

Для A/B тесту зроби однаковий період, символ і ризик.

Порівнюй:

- win rate
- net pnl
- profit factor
- drawdown
- кількість угод
- mean portfolio risk multiplier
- final signal counts
- AI Exit blocked counts
- regime distribution

Якщо прибуток більший, але drawdown різко виріс, це не обов'язково кращий сценарій. Для live важливі стабільність і контроль ризику.

## 22. Рейтинг сценаріїв

### 22.1. Як тепер працює Scenario

У вкладці `Layers` список `Scenario` тепер відсортований за рейтингом.

При виборі сценарію програма автоматично змінює:

- `Stack family`
- `Layer preset`
- `Sequence backend`
- `Foundation mode`
- `Advanced router`
- `Strict risk gate`
- AI layer галочки
- RL/regime/runtime параметри
- scalper/order-flow/portfolio параметри, якщо вони належать сценарію

Тобто тепер `Scenario` — головний вибір. Після нього можна вручну тонко підкрутити окремі опції, але базовий рецепт застосовується одразу.

### 22.2. Top рейтинг

1. `mamba2_nexus_tick_intelligence` — 99/100. Найвищий технологічний рівень у боті: tick/order-flow features -> real Mamba-2 SSD -> xLSTM memory -> PatchTST/TFT/attention reasoning -> XGBoost director -> RL/Risk/Regime/AI Exit. Це research flagship, а не перший blind-live сценарій.
2. `mamba2_ssd_hybrid_systems` — 99/100. Найчистіша Mamba-2 архітектура для реальної перевірки: Market Data -> Feature Extraction -> Mamba-2 SSD -> xLSTM memory -> Attention reasoning -> RL execution -> MT5.
3. `adaptive_ai_scalping_2026` — 98/100. Найкраща концепція 2026 для скальпінгу: regime AI, setup AI, RL execution, Risk AI, ensemble voting, microstructure, liquidity/FVG, volatility і scanner workflow.
4. `renaissance_lab` — 97/100. Найкраща anomaly/inefficiency лабораторія: HMM/GMM-style hidden regimes, robust statistics, meta-labeling, ensemble confirmation і strict risk/execution.
5. `hybrid_quant_smc_lab` — 96/100. Найкращий practical quant/SMC live candidate: SMC, статистика, цикли, AI, RL, order-flow, volatility і portfolio optimization.
6. `chronos_balanced` — 93/100. Найкращий practical live-safe benchmark xLSTM + Chronos для стабільного порівняння складних сценаріїв.
7. `chronos2_balanced` — 92/100. Найкращий Chronos-2 benchmark для A/B тесту нового foundation context.
8. `ai_scalper_lab` — 91/100. Окремий скальпер з tick/order-flow/RL constraints.
9. `orderflow_tick_ai_lab` — 90/100. Найкращий microstructure сценарій.
10. `chronos_safe` — 86/100. Обережний modern scenario.

### 22.2.1. Експертний висновок

1. Найбільш високотехнологічний сценарій — `mamba2_nexus_tick_intelligence`. Він має найбільше AI-шарів і найглибшу архітектуру, але саме тому потребує найсуворішого тестування.
2. Найкращий Mamba-2 кандидат для реальної перевірки — `mamba2_ssd_hybrid_systems`. Він простіший і чистіший за Nexus, тому легше зрозуміти, що саме дає edge.
3. Найкращий practical quant/SMC кандидат — `hybrid_quant_smc_lab`. Його треба порівнювати напряму з `mamba2_ssd_hybrid_systems` на тих самих датах, символі, ризику і backtest engine.
4. Найкраща лабораторія пошуку неефективностей — `renaissance_lab`. Вона корисна для ідей, anomaly/regime-фільтрів і edge hunting, але не повинна йти в live без walk-forward.
5. Найкращий контрольний benchmark — `chronos_balanced` або `chronos2_balanced`. Якщо Mamba-2 або Hybrid SMC не перемагає цей benchmark по profit factor, drawdown, win rate і кількості угод, складніший сценарій не має сенсу для live.

Практичний порядок перевірки:

1. Натренуй `mamba2_nexus_tick_intelligence` як high-tech research flagship.
2. Натренуй `mamba2_ssd_hybrid_systems` як чистіший Mamba-2 live-candidate.
3. Натренуй `hybrid_quant_smc_lab` як practical quant/SMC challenger.
4. Порівняй усі три проти `chronos_balanced` або `chronos2_balanced` на однакових датах.
5. У live переходь тільки той сценарій, який має стабільний win rate, контрольований drawdown, достатню кількість угод і profit factor без надмірного overfit.

### 22.3. Повний список

Повний рейтинг усіх сценаріїв показується прямо внизу блоку `Current Stack Summary` у вкладці `Layers`.

Символ `>` біля рядка означає поточний вибраний сценарій.

1. `mamba2_nexus_tick_intelligence` — 99/100. Найвищий технологічний рівень: tick/order-flow -> real Mamba-2 SSD -> xLSTM memory -> PatchTST/TFT/attention -> XGBoost director -> RL/Risk/Regime/AI Exit. Ризик: very high.
2. `mamba2_ssd_hybrid_systems` — 99/100. Найчистіша Mamba-2 архітектура для реальної перевірки: Market Data -> Feature Extraction -> real Mamba-2 SSD -> xLSTM memory -> Attention reasoning -> RL execution -> MT5. Ризик: high.
3. `adaptive_ai_scalping_2026` — 98/100. Adaptive AI Scalping System: regime AI, setup AI, RL execution, Risk AI, ensemble voting, microstructure, liquidity/FVG, volatility і scanner workflow. Ризик: high.
4. `renaissance_lab` — 97/100. Найкраща anomaly/inefficiency лабораторія: HMM/GMM-style hidden regimes, robust statistics, meta-labeling, ensemble confirmation і strict risk/execution. Ризик: medium-high.
5. `hybrid_quant_smc_lab` — 96/100. Найкращий practical quant/SMC live candidate і головний конкурент Mamba-2 Hybrid у A/B тестах. Ризик: medium-high.
6. `chronos_balanced` — 93/100. Найкращий practical live-safe benchmark xLSTM + Chronos для стабільного тестування і live-підготовки. Ризик: medium.
7. `chronos2_balanced` — 92/100. Найкращий Chronos-2 benchmark для чесного A/B тесту нового foundation context. Ризик: medium.
8. `ai_scalper_lab` — 91/100. Окремий скальпер: tick speed, liquidity grab, displacement, FVG, order-flow і rule-constrained RL. Ризик: high.
9. `orderflow_tick_ai_lab` — 90/100. CNN + Transformer для order-flow, тикового тиску, delta, imbalance і microstructure. Ризик: medium-high.
10. `microservice_alpha` — 88/100. Просунутий alpha-сценарій з router/foundation логікою для сильних A/B тестів. Ризик: medium-high.
11. `patchtst_tft_live` — 87/100. Практичний PatchTST + TFT сценарій із safer live-напрямком. Ризик: medium.
12. `chronos_safe` — 86/100. Обережний xLSTM + Chronos старт, коли треба менше експериментального ризику. Ризик: low-medium.
13. `institutional_feature_edge_lab` — 85/100. SMC, Gann/cycles, статистика, microstructure і alternative-data feature research. Ризик: medium.
14. `tcn_live` — 84/100. Швидкий TCN live-сценарій для temporal pattern detection без надмірної складності. Ризик: medium.
15. `transformer_timeseries_lab` — 82/100. PatchTST/TFT research-напрямок для time-series Transformer порівнянь. Ризик: medium-high.
16. `balanced` — 79/100. Класичний збалансований сценарій для порівняння зі старішою стабільною логікою. Ризик: medium.
17. `news_sentiment_alpha` — 78/100. Сценарій для перевірки FinBERT/news sentiment як додаткового alpha-контексту. Ризик: medium-high.
18. `tcn_benchmark` — 76/100. TCN benchmark для чесного порівняння temporal layer-ів. Ризик: medium.
19. `rl_sac_sb3_lab` — 74/100. SAC через Stable-Baselines3 для adaptive risk sizing research. Ризик: high.
20. `rl_ppo_sb3_lab` — 73/100. PPO через Stable-Baselines3 як найбільш стабільний RL baseline. Ризик: medium-high.
21. `regime_gmm_lab` — 72/100. GMM regime detection для trend/mean-reversion/volatility/manipulation/news states. Ризик: medium.
22. `regime_bayesian_switching_lab` — 71/100. Bayesian switching для м'якших переходів між ринковими режимами. Ризик: medium.
23. `fincast_finance_lab` — 70/100. Finance TSFM proxy lab з conservative AI Exit і xLSTM + Chronos core. Ризик: medium-high.
24. `chronosx_covariate_lab` — 69/100. ChronosX-style covariate research з news/regime/RL контекстом. Ризик: medium-high.
25. `tirex_xlstm_lab` — 68/100. TiRex/xLSTM research-місток для експериментальних foundation моделей. Ризик: high.
26. `kronos_finance_lab` — 67/100. Kronos finance proxy lab, корисний тільки якщо runtime реально налаштований. Ризик: high.
27. `moirai_moe_prob_lab` — 66/100. Moirai-MoE probabilistic research-напрямок для distribution-aware тестів. Ризик: high.
28. `sundial_prob_lab` — 65/100. Sundial probabilistic lab для окремих foundation-runtime експериментів. Ризик: high.
29. `timemoe_scale_lab` — 64/100. Time-MoE scale lab; корисний для research, не як перший live-кандидат. Ризик: high.
30. `regime_hmm_lab` — 63/100. HMM regime detection, потребує `hmmlearn`, інакше fallback. Ризик: medium-high.
31. `regime_hdbscan_lab` — 62/100. HDBSCAN density regime detection, потребує `hdbscan`, інакше fallback. Ризик: medium-high.
32. `rl_td3_sb3_lab` — 61/100. TD3 continuous-control research для порівняння з PPO/SAC. Ризик: high.
33. `current_safe` — 59/100. Старий безпечний current baseline для контрольних перевірок. Ризик: low.
34. `safe` — 58/100. Простий safe baseline, корисний як контрольна точка. Ризик: low.
35. `research` — 55/100. Ширший research baseline, але поступається новим xLSTM/Chronos сценаріям. Ризик: medium-high.
36. `rl_dreamerv3_rllib_lab` — 50/100. DreamerV3/RLlib service bridge; потрібен окремий важкий service, не перший вибір для live. Ризик: very high.

### 22.4. Практичне правило

Для реальної роботи починай з:

- `chronos_balanced` або `chronos2_balanced`, якщо потрібен контрольний live-safe benchmark
- `hybrid_quant_smc_lab`, якщо хочеш найкращий practical quant/SMC кандидат
- `mamba2_ssd_hybrid_systems`, якщо тестуєш чисту Mamba-2 архітектуру для реальної перевірки
- `mamba2_nexus_tick_intelligence`, якщо тестуєш найсильніший high-tech Mamba-2 SSD research flagship
- `adaptive_ai_scalping_2026`, якщо тестуєш найкращу концепцію скальпера 2026
- `chronos_safe`, якщо хочеш максимально обережний старт
- `ai_scalper_lab`, якщо тестуєш саме скальпінг
- `orderflow_tick_ai_lab`, якщо перевіряєш order-flow edge

Після зміни `Scenario` краще тренувати окрему model version і порівнювати через backtest.

## 22.5. Nexus Tick Intelligence

`mamba2_nexus_tick_intelligence` — новий окремий сценарій і стек для найсильнішої Mamba-2 SSD tick/cross-market архітектури.

Архітектура:

- Tick forecasting: `Mamba-2 SSD`
- Regime memory: `xLSTM / TiRex-style memory`
- Cross-market reasoning: `Transformer-style attention`, `PatchTST`, `TFT`
- Execution: `RL Agent`, стартово `PPO`, додатково `SAC` через FinRL/SB3-напрямок
- Risk: `Bayesian Risk AI`, Monte Carlo risk simulation, Kelly + volatility sizing, dynamic leverage
- Anomaly detection: `Temporal CNN / VAE-style anomaly detector`
- Multi-timeframe intelligence: `H4=context`, `H1=bias`, `M15=setup`, `M5=execution`, `tick=micro-timing`

Що сценарій вмикає:

- `Mamba-2 SSD WSL runtime`
- `xLSTM`
- `TCN`
- `PatchTST`
- `TFT`
- `Order Flow / Tick AI`
- `AI Scalper`
- `Regime ML`
- `Unsupervised Regime`
- `RL Risk Service`
- `FinRL Layer`
- `Portfolio Optimization`
- `NLP Sentiment`
- `Ensemble`
- `AI Exit`

Як користуватись:

1. Відкрий `Layers`.
2. У `Group` вибери `Mamba-2 SSD`.
3. У `Scenario` вибери `mamba2_nexus_tick_intelligence`.
4. Натисни `Apply scenario`.
5. У блоці `Mamba-2 SSD WSL Bridge` натисни `One-click launch`.
6. Для першого тренування залиш `Blend = 0.00`.
7. Тренуй окрему model version.
8. Після тренування порівняй backtest з `Blend = 0.00`, `0.05`, `0.10`, `0.15`.

Коли застосовувати:

- XAUUSD, BTCUSD, indices, активні FX majors
- коли є M1/tick replay для реалістичного execution
- коли потрібна не одна нейромережа, а повний AI-контур: microstructure, regime, cross-market, execution, risk

Коли не застосовувати:

- якщо ще не перевірений WSL bridge
- якщо немає достатньо tick/M1 даних
- якщо програма підвисає на важких стеках
- якщо backtest дає дуже мало угод або нестабільний drawdown

Це не перший live-сценарій. Це high-end research/live-candidate: спочатку train, потім frozen-model backtest, потім walk-forward, і тільки після цього маленький `Blend`.

## 23. Adaptive AI Scalping System 2026

### 23.1. Концепція

`adaptive_ai_scalping_2026` — це окремий сценарій для потужного скальпера.

Його логіка:

- AI визначає market regime
- AI оцінює setup
- RL керує execution/risk fraction
- Risk AI контролює слабкі умови і просадку через strict risk, AI Exit і portfolio budget
- Ensemble моделі голосують
- Order-flow і tick/microstructure дають короткостроковий контекст

### 23.2. MVP склад

MVP сценарій вже налаштований під:

- MT5 + Python
- tick/order-flow collector path
- LightGBM-capable tree ensemble
- Liquidity/FVG logic
- Regime filter
- ATR dynamic SL/TP/trailing
- Multi-symbol scanner
- Walk-forward optimization

### 23.3. Adaptive score всередині scalper layer

У scalper layer додано внутрішні колонки:

- `adaptive_scalper_regime_score`
- `adaptive_scalper_setup_score`
- `adaptive_scalper_execution_score`
- `adaptive_scalper_risk_score`
- `adaptive_scalper_ensemble_vote`
- `adaptive_scalper_score`

Це дає не просто один confidence, а розкладку:

- чи правильний режим
- чи є setup
- чи execution умови нормальні
- чи risk не занадто агресивний
- чи моделі голосують в один бік

### 23.4. Як користуватись

1. Відкрий `Layers`.
2. У `Scenario` вибери `adaptive_ai_scalping_2026`.
3. Натисни `Apply scenario` або просто вибери його в dropdown.
4. Перейди у вкладку `Scalper`.
5. Перевір `Adaptive AI scoring 2026`.
6. Натренуй окрему модель.
7. Запусти Python backtest.
8. Після цього перевір MT5 backtest.

### 23.5. Що додавати пізніше

Наступні кроки для повної версії:

- Transformer AI як сильніший setup evaluator
- RL execution service для slicing/scaling
- online learning тільки після стабільного walk-forward
- Order Flow CNN на реальній tick/book історії
- Portfolio AI для multi-symbol allocation
- self-retraining system тільки з ручним approve і rollback

## 24. Повна карта AI Quant Platform після нових інструментів

### 24.1. Що зараз є всередині бота

Поточна програма вже не є просто CatBoost-ботом.

Це `AI Quant Platform` для MT5, де є кілька рівнів прийняття рішення:

1.1.1. `Market Data Layer` — бере історію, live-бари, тики, spread, symbol metadata і готує дані для моделей.

1.1.2. `Feature Pipeline` — створює технічні, статистичні, SMC, volatility, session, liquidity, order-flow і microstructure features.

1.1.3. `Labeling Layer` — `Triple Barrier`, `Meta-labeling`, `Sample Weighting`, щоб модель не просто вгадувала напрямок, а вчилась на якісних прикладах.

1.1.4. `Model Layer` — CatBoost, XGBoost/Tree stacker, sequence models, xLSTM, TCN, PatchTST, TFT, GRU, Mamba-style legacy block, ONNX runtime.

1.1.5. `Foundation Context Layer` — TimesFM, Chronos/Bolt, Moirai та зовнішні runtime-и з папки external model env.

1.1.6. `Market Intelligence Layer` — FinBERT/news sentiment, unsupervised regime detector, RL risk service, AI Exit, portfolio optimization.

1.1.7. `Execution Layer` — MT5 connector, Python backtest, MT5 Strategy Tester replay, live trading, reconnect/resume logic.

1.1.8. `Control/UI Layer` — `Controls`, `Layers`, `Scalper`, `Training`, `Backtest`, `Leaderboard`, `Scanner`, `Model Health`, `Positions`, `Log`.

Головна ідея: один сигнал більше не вирішує все. Рішення формується через комбінацію прогнозу, режиму ринку, ризику, execution-умов, волатильності, spread, session logic і voting моделей.

### 24.2. Найважливіше правило користування

Порядок важливості такий:

1.2.1. Спочатку вибирай `Scenario`.

1.2.2. Потім перевіряй `Stack family`.

1.2.3. Потім перевіряй `Layer preset`.

1.2.4. Потім міняй точні параметри у `Controls`, `Scalper`, `Training`, `Layers`.

1.2.5. Після зміни scenario або foundation mode краще тренувати окрему model version.

Чому так:

- `Scenario` — це готовий рецепт усієї архітектури.
- `Stack family` — це сімейство моделей і папка, де живуть артефакти.
- `Layer preset` — це набір увімкнених layer-ів.
- Ручні галочки — це точне налаштування після вибору основної ідеї.

Якщо просто наклацати галочки без scenario, можна отримати несумісний набір, який формально запуститься, але буде давати слабкий backtest.

### 24.3. Рейтинг сценаріїв для практичного використання

#### 24.3.1. Топ-10 для реальної роботи

1.3.1. `adaptive_ai_scalping_2026` — 98/100. Найсильніша концепція скальпера 2026: regime AI, setup AI, RL execution, Risk AI, ensemble voting, order-flow, liquidity/FVG, volatility.

1.3.2. `hybrid_quant_smc_lab` — 96/100. Найповніший research/live candidate: SMC, статистика, цикли, AI, RL, order-flow, volatility, portfolio optimization.

1.3.3. `chronos_balanced` — 93/100. Найкращий баланс для регулярних тестів і підготовки до live.

1.3.4. `ai_scalper_lab` — 91/100. Окремий скальпер без надто широкого hybrid research-навантаження.

1.3.5. `orderflow_tick_ai_lab` — 90/100. Найкращий сценарій для microstructure, delta, tick pressure, imbalance.

1.3.6. `microservice_alpha` — 88/100. Advanced alpha-сценарій для перевірки router/foundation/intelligence layer-ів.

1.3.7. `patchtst_tft_live` — 87/100. Практичний Transformer time-series candidate.

1.3.8. `chronos_safe` — 86/100. Обережний старт, коли важливі стабільність і менше експериментального ризику.

1.3.9. `institutional_feature_edge_lab` — 85/100. Feature research: SMC, Gann/cycles, entropy, Hurst, fractals, microstructure, alternative data.

1.3.10. `tcn_live` — 84/100. Швидкий temporal-сценарій для live-кандидатів без надмірної складності.

#### 24.3.2. Як вибирати сценарій

1.4.1. Якщо хочеш тестувати найсучаснішу скальпер-концепцію — вибирай `adaptive_ai_scalping_2026`.

1.4.2. Якщо хочеш загальний сильний research/live scenario — вибирай `hybrid_quant_smc_lab`.

1.4.3. Якщо хочеш стабільніше і простіше — вибирай `chronos_balanced`.

1.4.4. Якщо хочеш мінімум ризику після великих змін — вибирай `chronos_safe`.

1.4.5. Якщо перевіряєш саме тики, order-flow і стакан — вибирай `orderflow_tick_ai_lab`.

1.4.6. Якщо тестуєш новини та sentiment — вибирай `news_sentiment_alpha`.

1.4.7. Якщо тестуєш regime detection — вибирай `regime_gmm_lab`, `regime_hmm_lab`, `regime_hdbscan_lab` або `regime_bayesian_switching_lab`.

1.4.8. Якщо тестуєш RL — вибирай `rl_ppo_sb3_lab`, `rl_sac_sb3_lab`, `rl_td3_sb3_lab`; `rl_dreamerv3_rllib_lab` залишай як важкий research bridge.

### 24.4. Нові інструменти та що вони роблять

#### 24.4.1. `Adaptive AI Scalping 2026`

Це головний новий скальпер-сценарій.

Він оцінює:

- regime score
- setup score
- execution score
- risk score
- ensemble vote
- final adaptive score

Важливі параметри:

- `Adaptive AI scoring 2026` — вмикає нову adaptive-оцінку.
- `Adaptive min score` — мінімальний сумарний score для дозволу входу.
- `Scalper confidence` — базова впевненість скальпера.
- `Max spread` — не торгувати, якщо spread занадто широкий.
- `Session filter` — London/NY або інші сесійні умови.
- `SL ATR`, `TP ATR`, `Trailing ATR` — адаптивні стопи й тейки від волатильності.

Де знайти:

- Вкладка `Layers` -> `Scenario = adaptive_ai_scalping_2026`.
- Вкладка `Scalper` -> детальні параметри скальпера.

#### 24.4.2. `Hybrid AI + Quant + SMC`

Це широкий institutional-style scenario.

Він об'єднує:

- Smart Money Concepts
- liquidity sweep
- BOS/CHOCH/FVG/order blocks
- statistical features
- Gann/cycles research
- order-flow/microstructure
- sentiment/regime/RL
- portfolio optimization

Використовуй його для глибокого research і A/B тестів, але не запускай live без окремого forward/MT5 backtest.

#### 24.4.3. `Order Flow / Tick AI`

Цей layer дивиться на короткострокову структуру руху:

- tick pressure
- delta
- imbalance
- bid/ask pressure
- tick acceleration
- spread pressure
- market book path, якщо доступний

Він особливо корисний для скальпера, але потребує якісних tick/book даних.

#### 24.4.4. `TCN Layer`

TCN — Temporal Convolutional Network.

Він швидко бачить локальні temporal patterns без важкої recurrent-логіки.

Добре підходить для:

- швидкого live inference
- short-term momentum/reversal
- порівняння проти xLSTM/GRU/PatchTST

#### 24.4.5. `PatchTST + TFT`

Це Transformer-style time-series напрямок.

PatchTST добре працює з патчами часових рядів.

TFT корисний там, де є багато context/covariate features.

Використовуй:

- `patchtst_tft_live` для практичного тесту
- `transformer_timeseries_lab` для research-порівняння

#### 24.4.6. `FinBERT / NLP Sentiment`

Sentiment service читає новинний feed і формує вектор:

- напрямок sentiment
- confidence
- volatility impact

Це не самостійна стратегія, а додатковий контекст для сигналу.

Добре працює як фільтр:

- не входити проти сильної новини
- зменшити ризик перед high-impact подією
- посилити сигнал, якщо price action і sentiment збігаються

#### 24.4.7. `Unsupervised Regime`

Цей модуль визначає фазу ринку без ручних міток.

Підтримувані напрями:

- GMM
- HMM
- HDBSCAN
- Bayesian switching style
- clustering regimes

Типові режими:

- trend
- mean reversion
- volatility expansion
- accumulation
- manipulation-like phase
- news regime

#### 24.4.8. `RL Risk Service`

RL не повинен самостійно відкривати угоди без обмежень.

У цій платформі він використовується безпечніше:

- пропонує risk fraction
- може впливати на execution style
- працює під rule constraints
- не скасовує базовий risk engine

Підтримані research-напрями:

- PPO
- SAC
- TD3
- DreamerV3/RLlib bridge
- Stable-Baselines3 runtime

#### 24.4.9. `AI Exit`

AI Exit не шукає новий вхід.

Він допомагає:

- не входити в слабкий сигнал
- раніше закривати слабку позицію
- фільтрувати setup, якщо прогноз на утримання поганий

Важливо: якщо AI Exit надто строгий, backtest може показати нуль угод. Тоді треба перевірити thresholds або тимчасово вимкнути layer для порівняння.

У GUI AI Exit керується у двох місцях:

- `Trade Settings` зліва: `AI Exit Layer` + `AI Exit preset`.
- `Trading Dashboard -> Control -> AI Exit Controls`: повний контроль preset-ів, entry gate, close management і числових порогів.

Основні режими:

- `OFF / Compare`: AI Exit повністю вимкнений. Використовуй для чистого порівняння сигналів.
- `Exit only`: AI Exit не блокує нові входи, але може закривати слабкі відкриті позиції. Це найкращий перший live-режим, якщо раніше AI Exit давав нуль угод.
- `Soft BTC / Crypto`: м'який режим для BTC/crypto, де ринок 24/7 і потрібно не вбити кількість входів.
- `Balanced`: стандартний баланс між захистом і кількістю угод.
- `Strict Capital Protection`: жорсткий режим для збереження капіталу; може сильно зменшити кількість угод.

Параметри:

- `Horizon bars`: скільки свічок вперед модель вчиться оцінювати утримання позиції.
- `Entry hold`: якщо шанс утримання нижче цього порогу, entry gate може заблокувати новий вхід.
- `Close`: якщо відкрита позиція має hold probability нижче цього порогу, AI Exit розглядає ранній вихід.
- `Force close`: дуже низький hold probability, який дозволяє закривати позицію агресивніше.
- `Min profit ATR`: мінімальний прибуток в ATR для м'якого раннього виходу; force close може спрацювати і без нього.

`Entry hold`, `Close`, `Force close`, `Min profit ATR`, `Entry gate` і `Close management` можна міняти без нового тренування: це runtime-пороги. `Horizon bars` змінює те, як AI Exit вчиться дивитись у майбутнє, тому для чесного нового horizon треба натренувати нову версію моделі.

Практичне правило: для BTC починай з `Exit only` або `Soft BTC / Crypto`, потім запускай backtest `OFF / Compare` vs вибраний preset. Якщо trades різко падають до 0-2 за місяць, першим перевіряй `Entry gate` і `Entry hold`.

#### 24.4.10. `Mamba-2 SSD WSL Bridge`

Це окремий автономний місток до реальної Linux/WSL2 Mamba-2 SSD реалізації через `mamba-ssm`.

Головна ідея:

- Windows-програма бота лишається стабільною.
- Mamba-2 працює окремим локальним HTTP-сервісом у `Ubuntu-24.04`.
- GUI тільки запускає, зупиняє і перевіряє місток.
- Live/backtest не використовують місток, доки не увімкнути спеціальну галочку.

Де керувати:

- Вкладка `Layers`.
- Блок `Mamba-2 SSD WSL Bridge`.
- `Enable bridge use` — дозволяє програмі вважати місток активним.
- `Auto-start bridge` — пробує запускати місток при старті GUI, але тільки якщо `Enable bridge use` теж увімкнений.
- `Distro` — зазвичай `Ubuntu-24.04`.
- `Venv` — зазвичай `~/.venvs/mamba2_bot`.
- `Port` — зазвичай `8765`.
- `Train sidecar on stack training` — під час навчання основного stack бот додатково експортує training CSV і тренує окремий реальний Mamba-2 `.pt` артефакт у WSL.
- `Blend 0..1` — наскільки сильно Mamba-2 sidecar впливає на sequence probability у backtest/live. `0.00` означає: місток може бути встановлений і натренований, але не змінює торгові рішення. Починай з `0.05-0.15`, а не з `1.00`.
- `One-click launch` — автоматично вмикає `Enable bridge use`, зберігає налаштування, запускає Ubuntu/WSL bridge, перевіряє health/CUDA і робить smoke predict.
- `Check bridge` — перевіряє, чи сервіс відповідає.
- `Start bridge` — запускає WSL-сервіс.
- `Stop bridge` — зупиняє WSL-сервіс.
- `Smoke predict` — робить тестовий Mamba-2 inference на синтетичному масиві, щоб перевірити CUDA/runtime.

Новий scenario:

- `mamba2_ssd_wsl_lab`
- runtime: `mamba2_ssd_wsl`
- stack family: `mamba2_ssd_lab`
- bridge за замовчуванням вимкнений

Важливо:

- Поточний місток підтверджує, що реальна Mamba-2 SSD модель може запускатись у WSL на GPU.
- Торгова Mamba-2 модель тепер тренується в окремому стеку `mamba2_ssd_lab` і зберігається sidecar-артефактом: `models/families/mamba2_ssd_lab/sequence/<SYMBOL>_<TF>_mamba2_ssd_wsl.pt`.
- `Smoke predict` залишається тільки технічним тестом runtime. Trading-вплив дає саме sidecar `.pt` після навчання.
- Якщо `Blend = 0.00`, sidecar не змінює backtest/live навіть якщо він натренований.
- Якщо `Blend > 0`, бот бере базовий sequence score і м'яко домішує buy-probability з WSL Mamba-2. Якщо WSL/артефакт недоступний, бот безпечно повертається до базового score.
- `mamba2_ssd_lab` не замінює `xlstm_chronos_lab`: це паралельна family-гілка з власними статусами, model versions і артефактами. Так легше чесно порівнювати xLSTM/Chronos проти реальної Mamba-2 SSD.

Файли містка:

- `serving/mamba2_wsl/server.py` — WSL HTTP-сервер.
- `serving/mamba2_wsl/client.py` — Windows-клієнт для GUI.
- `models/sequence/wsl_mamba2_sidecar.py` — wrapper, який безпечно домішує Mamba-2 probability в існуючий sequence model.
- `serving/mamba2_wsl/README.md` — коротка технічна інструкція.

Рекомендований порядок:

1. Вибери `Scenario = mamba2_ssd_wsl_lab`.
2. Натисни `Apply scenario`.
3. Натисни `One-click launch`.
4. Дочекайся статусу `READY ... smoke=OK`.
5. Якщо one-click не спрацював, тоді перевір вручну `Distro`, `Venv`, `Port` і спробуй `Start bridge` + `Check bridge` + `Smoke predict`.
7. Залиши `Train sidecar on stack training` увімкненим.
8. Для першого тесту залиш `Blend = 0.00`, щоб не змінити поведінку бота.
9. Натисни `Train dedicated stack`.
10. Після тренування перевір у Training Workspace, що з'явився компонент `wsl_mamba2_sidecar` і шлях до `.pt`.
11. Запусти backtest з `Blend = 0.00`, потім `0.05`, `0.10`, `0.15` на тому самому періоді.
12. В live використовуй sidecar тільки після того, як backtest/walk-forward показав поліпшення без різкого падіння кількості угод.

Коли треба перевчати:

- Змінив `symbol`, `timeframe`, `scenario`, `Stack family`, `Layer preset`, важливі feature groups або `sequence_length` — тренуй новий sidecar.
- Змінив тільки `Blend`, `Enable bridge use`, `Auto-start bridge`, `Port`, `Distro`, `Venv` — перевчати не треба.
- Переніс модель на інший ПК — перенеси також `.pt` sidecar або натренуй його заново.

#### 24.4.10.1. Нові Mamba-2 SSD scenario-групи

Щоб сценарії не перетворювались на довгий хаотичний список, у `Layers` тепер є `Scenario Group`.

Основний список приховує старі `current`-сценарії. Вони не видалені: старі моделі й baseline-и лишаються доступними через trained model/status, але не засмічують головний dropdown.

Нові групи:

- `Mamba-2 SSD` — практичні сценарії для реального WSL sidecar.
- `State Space + RL` — Mamba + PPO/SAC/DreamerV3 напрямок для execution/risk research.
- `World Models` — latent market simulation, DeepMind-style/Renaissance-style research.
- `Multi-Agent` — окремі агенти volatility/liquidity/execution/macro/news/sentiment.
- `Scalping / Microstructure` — скальпер, order-flow, tick AI, liquidity/FVG.
- `Chronos / Foundation` — Chronos/Chronos-2/xLSTM foundation-сценарії.
- `Hybrid Quant / SMC` — SMC, cycles, statistics, portfolio/risk hybrid.
- `Renaissance / Anomaly` — anomaly/regime/inefficiency research у стилі статистичного alpha lab.
- `Regime Detection` — GMM, HMM, HDBSCAN, Bayesian switching.
- `RL Research` — PPO/SAC/TD3/DreamerV3 research-сценарії.
- `External Runtime Labs` — Kronos, ChronosX, TiRex, Moirai, Sundial, Time-MoE, FinCast runtime/proxy labs.
- `Transformer / TCN` — PatchTST, TFT, TCN comparison scenarios.
- `News / Sentiment` — NLP/FinBERT/news-driven сценарії.
- `Legacy / Baseline` — старі `current`, `safe`, `balanced`, `research` контрольні сценарії.

У `All` старі `current` сценарії не показуються. Якщо потрібен старий baseline, вибери групу `Legacy / Baseline`.

Нові сценарії:

- `mamba2_ssd_ccd_lab` — Mamba-2 SSD Control Deck. Найкращий перший сценарій для тренування sidecar. `Blend=0.00` за замовчуванням.
- `mamba2_ssd_hybrid_systems` — головна 2026 Mamba-2 hybrid архітектура: Market Data -> Feature Extraction -> Mamba-2 SSD -> xLSTM memory -> Attention reasoning -> RL execution -> MT5.
- `mamba2_ssd_state_space_rl` — State Space + RL systems: Mamba + PPO, Mamba + SAC, DreamerV3 + Mamba.
- `mamba2_ssd_world_models` — world-model research, де AI будує latent simulation market.
- `mamba2_ssd_multi_agent` — multi-agent trading AI: volatility, liquidity, execution, macro, news, sentiment agents.

Нові layer presets:

- `mamba2_ssd_control_deck` — безпечний старт для sidecar train.
- `mamba2_hybrid_reasoning_stack` — Mamba speed + xLSTM memory + attention-style reasoning + RL risk.
- `mamba2_state_space_rl_stack` — state-space core + RL execution/risk.
- `mamba2_world_model_stack` — latent simulation / world-model research preset.

Практичний порядок:

1. Для першого запуску вибери групу `Mamba-2 SSD`.
2. Вибери `mamba2_ssd_ccd_lab`.
3. Натисни `Apply scenario`.
4. Натисни `One-click launch`.
5. Тренуй stack.
6. Перевір, що `wsl_mamba2_sidecar = trained`.
7. Порівняй backtest `Blend=0.00`, `0.05`, `0.10`, `0.15`.
8. Тільки якщо метрики кращі, переходь до `mamba2_ssd_hybrid_systems`.

Роль шарів у `mamba2_ssd_hybrid_systems`:

- Mamba-2 SSD: speed, long sequence efficiency, low latency.
- xLSTM: regime memory, state persistence.
- Attention-style reasoning через PatchTST/TFT/sequence context: relationships, cross-market logic, reasoning.
- RL execution agent: position sizing, execution style, risk fraction.
- MT5: фінальне виконання ордерів.

#### 24.4.11. `Portfolio Optimization`

Цей layer керує risk budget.

Він може зменшувати розмір позиції, якщо:

- волатильність виросла
- ризик портфеля занадто високий
- кореляції між символами небезпечні

У backtest дивись метрику `mean_portfolio_risk_multiplier`.

#### 24.4.12. `External Model Env Root`

У програмі є шлях до зовнішніх моделей:

`D:\MT5_robot\00__Forecasting Plus\.model_envs`

Якщо перенесеш моделі в іншу папку, вкажи нову папку в налаштуваннях програми, щоб foundation/runtime модулі знали, де шукати середовище.

### 24.5. Як запускати програму

#### 24.5.1. Найпростіший запуск

1.5.1. Відкрий папку:

`D:\MT5_robot\017_CatBoost`

1.5.2. Запусти:

`run_app.bat`

Це рекомендований спосіб для звичайного запуску.

#### 24.5.2. Запуск через Python

1.6.1. Відкрий PowerShell у папці:

`D:\MT5_robot\017_CatBoost`

1.6.2. Запусти:

`python main.py`

Якщо Python запускається в ізольованому режимі і не бачить модулі, використовуй `run_app.bat`, бо він підготовлений під цей проєкт.

#### 24.5.3. Запуск після перенесення на інший комп'ютер

1.7.1. Встанови Python і залежності згідно `INSTALL_ON_ANOTHER_PC.md`.

1.7.2. Перевір шлях до MT5 terminal у `config.json`.

1.7.3. Перевір шлях до зовнішніх моделей.

1.7.4. Запусти `run_app.bat`.

1.7.5. У Training Workspace імпортуй model bundle, якщо переносиш готову модель.

### 24.6. Найкращий порядок роботи

#### 24.6.1. Перший запуск

1.8.1. Натисни `Load symbols`.

1.8.2. Вибери символ, наприклад `XAUUSD` або `XAUUSD.r`, залежно від брокера.

1.8.3. Вибери timeframe.

1.8.4. Відкрий `Layers`.

1.8.5. Вибери scenario.

1.8.6. Натисни `Apply scenario`.

1.8.7. Натисни `Save layer settings`.

#### 24.6.2. Навчання моделі

1.9.1. Відкрий `Training`.

1.9.2. Перевір setup: stack family, scenario, foundation mode, device, batch, epochs.

1.9.3. Вкажи training period.

1.9.4. Натисни train для dedicated stack.

1.9.5. Після завершення перевір `Training History`.

1.9.6. Якщо модель треба перенести — використовуй `Export selected model`.

#### 24.6.3. Python Backtest

1.10.1. Вкажи test period.

1.10.2. Вкажи deposit.

1.10.3. Вкажи risk per trade.

1.10.4. Перевір `Daily trade cap`, `Max DD`, `Profit-lock`.

1.10.5. Натисни `Run Python Backtest`.

Python backtest швидший і зручний для A/B тестів.

#### 24.6.4. MT5 Backtest

1.11.1. Після Python backtest натисни `Run MT5 Backtest`.

1.11.2. MT5 backtest потрібен як ближча перевірка до реального виконання.

1.11.3. Якщо Python і MT5 дають різні результати, дивись spread, slippage, symbol suffix, trading hours, min lot, contract size.

#### 24.6.5. Live

1.12.1. Спочатку увімкни `Dry run orders`.

1.12.2. Запусти live на одному символі.

1.12.3. Подивись `Log`, `Positions`, `Model Health`.

1.12.4. Якщо сигнали логічні, можна перейти до малого реального ризику.

1.12.5. Для нічної роботи краще залишати MT5 відкритим, Windows sleep вимкненим, інтернет стабільним.

### 24.7. Коли треба тренувати модель заново

Тренувати заново треба, якщо змінив:

- `Scenario`
- `Stack family`
- `Foundation mode`
- `Sequence backend`
- major layer-и: TCN, PatchTST, TFT, Order Flow, AI Scalper, Sentiment, Regime, RL, Portfolio
- feature pipeline або labeling logic
- symbol або timeframe
- training period

Можна не тренувати заново для швидкого тесту, якщо змінив тільки:

- risk per trade
- initial deposit
- daily trade cap
- max drawdown
- profit-lock
- fixed/auto lot
- backtest date range

Але для чесного порівняння scenario краще мати окремі model versions.

### 24.8. Як порівнювати сценарії

Для чесного A/B тесту:

1.13.1. Один і той самий symbol.

1.13.2. Один і той самий timeframe.

1.13.3. Один і той самий training period.

1.13.4. Один і той самий test period.

1.13.5. Один і той самий deposit.

1.13.6. Один і той самий risk per trade.

1.13.7. Окрема model version для кожного scenario/foundation mode.

Дивись не тільки прибуток.

Головні метрики:

- Net PnL
- Profit %
- Win Rate
- Profit Factor
- Drawdown
- Trades
- Average trade
- Max losing streak
- Final balance
- AI Exit blocked count
- Regime distribution
- Portfolio risk multiplier

Кращий scenario — не той, де найбільший прибуток в одному тесті, а той, де є баланс прибутку, drawdown, кількості угод і стабільності на різних періодах.

### 24.9. Які вкладки для чого

1.14.1. `Signals` — головний dashboard, поточний стан, останні сигнали, загальний контроль.

1.14.2. `Controls` — найважливіші параметри: scenario, stack, model, risk, backtest engine, live/resume, winrate-фільтри.

1.14.3. `MT5` — стан підключення, terminal/account info.

1.14.4. `Scanner` — ручне сканування символів і рейтинг, який символ зараз найцікавіший.

1.14.5. `Scalper` — окремий інструмент скальпера: spread, session, FVG/liquidity, adaptive score, RL constraints.

1.14.6. `HUD` — додаткове візуальне зведення і контекст.

1.14.7. `Model Health` — стан моделей і компонентів.

1.14.8. `Positions` — відкриті позиції та ордери.

1.14.9. `Backtest` — результати Python/MT5 backtest.

1.14.10. `Leaderboard` — таблиця експериментів, найкращі запуски, порівняння моделей.

1.14.11. `Training` — навчання, model registry, import/export моделей.

1.14.12. `Layers` — архітектура, scenario rating, layer toggles, stack summary.

1.14.13. `Log` — технічні деталі, помилки, причини відмови від угод.

### 24.10. Backtest engines

1.15.1. `custom_event` — основний і найбільш точний для поточної логіки SL/TP/trailing/risk.

1.15.2. `vectorbt` — швидкий research engine, корисний для масового перебору.

1.15.3. `backtrader` — event-driven research engine, якщо пакет встановлений.

Для фінальної перевірки перед live використовуй:

1.15.4. Python backtest як швидкий фільтр.

1.15.5. MT5 Strategy Tester як ближчу перевірку до брокерського виконання.

### 24.11. Безпечний live checklist

Перед реальним live:

1.16.1. Модель trained і selected.

1.16.2. Scenario відповідає моделі.

1.16.3. Symbol suffix правильний для брокера.

1.16.4. Spread нормальний.

1.16.5. `Daily trade cap` не блокує торгівлю, якщо ти не хочеш cap.

1.16.6. `Max DD` і `Profit-lock` або вимкнені через `0`, або налаштовані свідомо.

1.16.7. `Dry run` спочатку ON.

1.16.8. Backtest не має нуль угод без зрозумілої причини.

1.16.9. MT5 підключений до правильного рахунку.

1.16.10. Windows sleep вимкнений, MT5 і Python не закриваються.

### 24.12. Якщо backtest показує нуль угод

Перевір по черзі:

1.17.1. Чи є модель для цього symbol/timeframe/stack family.

1.17.2. Чи scenario збігається з trained model.

1.17.3. Чи test period після training period, якщо strict forward mode ON.

1.17.4. Чи не занадто високий `Entry confidence`.

1.17.5. Чи не блокує `AI Exit`.

1.17.6. Чи не блокує `Strict risk gate`.

1.17.7. Чи не занадто малий `Adaptive min score`.

1.17.8. Чи spread не перевищує max spread.

1.17.9. Чи session filter дозволяє торгівлю в цей час.

1.17.10. Чи `Daily trade cap` не дорівнює вже досягнутому ліміту.

### 24.13. Якщо програма підвисає

Найчастіші причини:

- увімкнено багато важких AI layer-ів одночасно
- foundation runtime підвантажує великі моделі
- TensorFlow/PyTorch пише службові повідомлення при старті
- Training/Backtest/Scanner запущені одночасно
- зовнішня папка моделей на повільному диску
- MT5 terminal відповідає повільно

Практичне рішення:

1.18.1. Для live використовуй `chronos_safe`, `chronos_balanced`, `tcn_live` або вже перевірений `adaptive_ai_scalping_2026`.

1.18.2. Не запускай training під час live.

1.18.3. Не вмикай усі research layer-и одночасно для реального live.

1.18.4. Якщо треба швидко — foundation runtime постав `disabled` або легший mode.

1.18.5. Для research запускай важкі сценарії окремо, не під час торгівлі.

### 24.14. Рекомендовані робочі профілі

#### 24.14.1. Обережний профіль

- Scenario: `chronos_safe`
- Risk: 0.5% - 1%
- Daily trade cap: 0 або 1-3
- AI Exit: ON
- Strict risk gate: ON
- Мета: стабільна перевірка без агресії

#### 24.14.2. Збалансований профіль

- Scenario: `chronos_balanced`
- Risk: 1%
- Backtest engine: `custom_event`
- Python + MT5 backtest обов'язково
- Мета: базовий live candidate

#### 24.14.3. Скальпер 2026

- Scenario: `adaptive_ai_scalping_2026`
- Risk: 0.5% - 1% на старті
- Adaptive scoring: ON
- Order Flow/Tick AI: ON
- RL Risk: ON
- Portfolio Optimization: ON
- Мета: короткі входи тільки коли regime/setup/execution/risk сходяться

#### 24.14.4. Research institutional

- Scenario: `hybrid_quant_smc_lab`
- Risk: для backtest 1%, для live тільки після forward
- Sentiment/Regime/RL/Portfolio: ON
- Мета: знайти edge, а не одразу live

#### 24.14.5. Microstructure

- Scenario: `orderflow_tick_ai_lab`
- Tick/order-flow features: ON
- Spread filter: строгий
- Мета: перевірити короткостроковий edge на тиках/стакані

### 24.15. Головна логіка платформи простими словами

Бот не повинен відкривати угоду тільки тому, що одна модель сказала BUY.

Сильний сигнал у цій платформі виглядає так:

1.19.1. Ринок у правильному режимі.

1.19.2. Є setup: liquidity sweep, FVG, displacement, trend/volatility context.

1.19.3. Моделі голосують в один бік.

1.19.4. Spread і session нормальні.

1.19.5. Risk AI не бачить небезпечної просадки або волатильності.

1.19.6. AI Exit не блокує вхід.

1.19.7. Portfolio layer дозволяє risk budget.

1.19.8. Backtest і MT5 tester підтвердили, що така логіка працює хоча б на forward-періоді.

Якщо хоча б кілька пунктів не виконуються, краще пропустити угоду. У трейдингу пропущена угода дешевша, ніж поганий вхід.

## 25. AI Research Supervisor

### 25.1. Що це таке

`AI Research Supervisor` — це окремий наглядач-дослідник для бота.

Він не відкриває угоди.

Він не змінює live-налаштування автоматично.

Його задача — збирати інформацію з усієї платформи, вчитись на результатах, формувати гіпотези і давати Codex/користувачу готовий research context.

Ідея схожа на AI scientist підхід:

- система читає спостереження
- формує гіпотези
- пропонує експерименти
- аналізує результати
- оновлює пам'ять
- пропонує наступний крок

Для трейдингу це означає:

- не просто “ввімкнути ще один layer”
- а вести дослідницький цикл: backtest -> аналіз -> гіпотеза -> A/B test -> leaderboard -> нова гіпотеза

### 25.2. Де він знаходиться

У програмі є окрема вкладка:

`Researcher`

Там є:

- `Enable supervisor`
- `Auto on startup`
- `Dialogue bridge`
- `Auto message to Codex`
- `Objective`
- `Run research cycle`
- `Create Codex request`
- `Open request`
- `Open latest response`
- `Save settings`
- `Open context`
- `Open folder`

### 25.3. Які дані він збирає

Research Supervisor читає:

1.20.1. `config.json` — поточний scenario, stack family, backend, risk, active layers.

1.20.2. `layer_presets.py` — рейтинг сценаріїв і системну карту scenario.

1.20.3. `research/leaderboards/experiment_leaderboard.csv` — результати backtest/MT5/research запусків.

1.20.4. `research/leaderboards/experiment_leaderboard_summary.json` — summary найкращих запусків.

1.20.5. `research/experiments/experiment_registry.json` — історію експериментів.

1.20.6. `training/registry/model_registry.json` — registry моделей.

1.20.7. `models/versions/.../version_status.json` — доступні версії моделей.

1.20.8. `research/reports/*.json` — тренувальні та research-звіти.

1.20.9. `logs/*.log` — останні технічні підказки і помилки.

### 25.4. Що він створює

Після запуску `Run research cycle` створюються файли:

1.21.1. `research/supervisor/assistant_context.md`

Це головний файл для Codex. У ньому коротко написано, що зараз відбувається в боті, які є спостереження, warnings і які гіпотези треба тестувати.

1.21.2. `research/supervisor/latest_report.json`

Повний структурований JSON-звіт з snapshot платформи.

1.21.3. `research/supervisor/hypotheses_queue.json`

Черга гіпотез: title, rationale, experiment, expected metric, priority, risk, source.

1.21.4. `research/supervisor/research_supervisor_memory.json`

Пам'ять дослідника. Тут зберігаються попередні цикли і повторювані ідеї.

1.21.5. `research/supervisor/latest_codex_request.md`

Останнє повідомлення, яке Research Supervisor написав Codex. Це його “лист” до Codex: що він бачить, які гіпотези вважає найважливішими, що просить перевірити.

1.21.6. `research/supervisor/codex_requests.jsonl`

Черга всіх повідомлень дослідника до Codex.

1.21.7. `research/supervisor/latest_codex_response.md`

Остання відповідь Codex, яку можна зберегти для наступного research cycle.

1.21.8. `research/supervisor/codex_responses.jsonl`

Черга відповідей Codex, яку Research Supervisor читає як додатковий доказ у наступному циклі.

1.21.9. `research/supervisor/backtest_quality_gate.json`

Окремий quality gate для backtest. Він показує, чи можна взагалі довіряти останнім результатам:

- чи були угоди
- чи достатньо угод для висновку
- чи відомий trade count
- чи не треба спочатку Python/MT5 parity
- який один наступний безпечний тест треба зробити

### 25.5. Як запускати

1.22.1. Відкрий вкладку `Researcher`.

1.22.2. Залиши `Enable supervisor` увімкненим.

1.22.3. У `Objective` напиши, що саме хочеш дослідити.

Приклад:

`Find safer scalper settings for XAUUSD M15 with lower drawdown`

1.22.4. Натисни `Run research cycle`.

1.22.5. Подивись результат у великому текстовому полі.

1.22.6. Якщо `Auto message to Codex` увімкнений, дослідник сам створить `latest_codex_request.md`.

1.22.7. Натисни `Open request`, щоб побачити, що саме дослідник написав Codex.

1.22.8. Натисни `Open context`, якщо хочеш відкрити повний markdown-файл.

1.22.9. Потім можна попросити Codex:

`Проаналізуй research/supervisor/assistant_context.md і вибери 1-2 найкращі гіпотези для A/B backtest.`

### 25.5.1. Як працює автономний діалог Researcher <-> Codex

Цикл такий:

1.22.10. Research Supervisor збирає дані з бота.

1.22.11. Research Supervisor створює `assistant_context.md`.

1.22.12. Research Supervisor пише Codex повідомлення у `latest_codex_request.md`.

1.22.13. Codex читає це повідомлення і відповідає планом або кодовими змінами.

1.22.14. Відповідь Codex зберігається у `latest_codex_response.md` або `codex_responses.jsonl`.

1.22.15. Наступний research cycle читає відповідь Codex і враховує її як новий доказ.

1.22.16. Так формується loop:

`Researcher -> Codex -> bot changes/backtest -> Researcher -> new hypothesis`

Важливо: у поточній безпечній реалізації Research Supervisor сам не редагує код і не запускає live. Він може автономно думати, писати Codex і вести пам'ять, але застосування змін проходить через Codex/user review.

### 25.6. Як він “вчиться”

У поточній версії це безпечне локальне навчання через memory loop.

Він:

- читає нові результати
- порівнює їх з попередніми
- зберігає research cycles
- рахує, які ідеї повторюються
- піднімає пріоритети гіпотез, які мають більше доказів
- читає останні відповіді Codex
- формує наступний запит до Codex
- готує наступні експерименти

Це не online learning, який сам змінює модель у live.

Це research learning: він допомагає вирішити, що тестувати далі.

### 25.7. Приклади гіпотез, які він може запропонувати

1.23.1. `No-trade blocker audit`

Якщо backtest дає нуль угод, supervisor запропонує A/B перевірку:

- baseline
- AI Exit OFF
- adaptive score lower
- strict risk OFF

Мета — знайти, хто саме блокує угоди.

1.23.2. `Adaptive scalper lab-in-the-loop cycle`

Для `adaptive_ai_scalping_2026` він може запропонувати sweep:

- adaptive min score
- max spread
- SL ATR
- TP ATR
- trailing ATR

Мета — знайти баланс між trades, PF і drawdown.

1.23.3. `Regime-conditioned scenario routing`

Якщо один scenario краще в trend, а інший у mean reversion, supervisor запропонує зробити router:

- trend -> scenario A
- volatility expansion -> scenario B
- flat -> scenario C

1.23.4. `Portfolio risk budget ablation`

Перевіряє, чи Portfolio Optimization реально зменшує drawdown, чи просто душить PnL.

### 25.8. Чому це безпечно

Supervisor працює read-only.

Він не:

- відкриває ордери
- закриває позиції
- міняє live symbol
- змінює risk per trade самостійно
- запускає retrain без команди
- переписує моделі

Він тільки створює research files і пропонує план.

Рішення про запуск backtest, retrain або live залишається за тобою.

### 25.9. Як використовувати з Codex

Найкращий цикл роботи:

1.24.1. Запусти кілька backtest.

1.24.2. Відкрий `Researcher`.

1.24.3. Натисни `Run research cycle`.

1.24.4. Попроси Codex:

`Прочитай assistant_context.md і скажи, які 2 експерименти дадуть найбільше користі.`

1.24.5. Codex запускає або готує A/B backtest.

1.24.6. Після нових результатів знову запускаєш `Run research cycle`.

1.24.7. Supervisor оновлює пам'ять і пропонує наступний крок.

Так формується research loop:

`дані -> гіпотеза -> експеримент -> результат -> пам'ять -> краща гіпотеза`

### 25.10. Практичне правило

Для live він не потрібен щосекунди.

Використовуй його:

- після серії backtest
- після тренування нової моделі
- коли backtest дав нуль угод
- коли прибуток впав
- коли хочеш вибрати, що тестувати наступним
- перед великими змінами у scenario/layers

Це як дослідницький штурман: він не тримає кермо замість трейдера, але показує, куди краще копати далі.

### 25.11. Новий Research Supervisor 2.0

Research Supervisor тепер робить не тільки текстовий звіт, а повний research-cycle.

Після `Run research cycle` він додатково створює:

- `research/supervisor/experiment_queue.json`
- `research/supervisor/result_judgement.json`
- `research/supervisor/no_trade_audit.json`
- `research/supervisor/model_lineage_audit.json`

### 25.12. Experiment Planner

Experiment Planner перетворює ідеї на конкретні тести.

Кожен experiment має:

- `experiment_id`
- назву
- гіпотезу
- priority
- symbol/timeframe
- engine
- setup
- control changes
- success metric
- failure metric
- safety rule

Приклад:

1.25.1. `No-trade blocker isolation`

Планує A/B тести:

- baseline
- AI Exit OFF
- strict risk OFF
- confidence lower by 0.05

Мета: знайти, який саме фільтр прибирає всі угоди.

1.25.2. `LOV/Gann cycle feature A/B`

Планує чесне порівняння:

- модель без `Gann + Cycles Advanced`
- модель з `Gann + Cycles Advanced`

Важливо: для другого варіанту потрібен retrain як нова модель, не поверх старої.

### 25.13. Backtest Result Judge

Result Judge оцінює backtest суворіше, ніж просто `Net PnL`.

Він дивиться на:

- trades
- net PnL
- win rate
- profit factor
- drawdown
- чи не занадто мало угод
- чи не виглядає результат як overfit

Можливі verdict:

- `promising`
- `weak_evidence`
- `blocked`
- `overfit_or_risk_too_high`
- `rejected`

Практичне правило:

якщо PnL великий, але trades мало або drawdown високий, Supervisor не дає зелене світло. Він позначає результат як ризиковий.

### 25.14. No-Trade Debugger

No-Trade Debugger шукає причину, чому backtest не відкрив жодної угоди.

Він перевіряє:

- AI Exit Layer
- RL Risk Service
- entry confidence threshold
- strict risk gate
- логи з ключовими словами `confidence`, `spread`, `skip`, `blocked`, `rates`, `invalid params`

Якщо знайдено zero-trade runs, він пропонує протокол:

1.25.3. Повтори baseline.

1.25.4. Вимкни тільки AI Exit.

1.25.5. Вимкни тільки strict risk.

1.25.6. Знизь confidence тільки на 0.03-0.05.

1.25.7. Порівняй PF/DD, а не тільки кількість угод.

### 25.14.1. Backtest Quality Gate

Backtest Quality Gate — це додатковий строгий фільтр доказів.

Він не змінює стратегію і не торгує. Він тільки каже:

- `blocked_results_need_audit` — є zero-trade або заблоковані результати, спочатку треба аудит
- `weak_evidence_needs_more_trades` — угод занадто мало, результат може бути випадковістю
- `promising_candidates_need_forward_mt5` — кандидат перспективний, але потрібен forward і MT5 parity
- `no_promotable_candidate` — немає моделі, яку варто розглядати для live
- `insufficient_recent_evidence` — мало свіжих даних

Правило:

якщо Quality Gate не дає статус `promising_candidates_need_forward_mt5`, не варто переносити модель у live без додаткового тесту.

Найважливіше поле:

`next_action`

Воно каже один конкретний наступний крок. Це спеціально зроблено, щоб не змінювати одразу 5 параметрів і не заплутатись, що саме допомогло.

### 25.15. Model Lineage Auditor

Model Lineage Auditor перевіряє, чи поточна програма реально відповідає моделі.

Він дивиться:

- active symbol
- timeframe
- stack family
- scenario
- layer preset
- foundation mode
- active feature count
- model registry
- чи існує artifact моделі
- чи не відрізняється feature count у training report від поточного pipeline

Це важливо після:

- переносу програми на інший комп'ютер
- зміни scenario
- зміни foundation mode
- додавання нових фіч
- імпорту/експорту моделі

Якщо є mismatch, Supervisor скаже:

`Retrain as a new model version; never overwrite the old model blindly.`

### 25.16. Як користуватись Research Supervisor 2.0

1.25.8. Запусти кілька backtest.

1.25.9. Відкрий вкладку `Researcher`.

1.25.10. Натисни `Run research cycle`.

1.25.11. Спочатку прочитай `assistant_context.md`.

1.25.12. Потім відкрий `experiment_queue.json`.

1.25.13. Виконуй тільки top-priority експерименти.

1.25.14. Після нових backtest знову натисни `Run research cycle`.

Так Supervisor починає працювати як дослідницький цикл:

`backtests -> judge -> hypothesis -> experiment_queue -> new backtests -> memory -> better hypothesis`

### 25.17. Research Supervisor 3.0 — AutoScientists режим

Research Supervisor тепер має додатковий AutoScientists-style шар.

Ідея взята з підходу `AutoScientists`: не один центральний “мозок”, а кілька дослідницьких ролей читають спільний стан, критикують ідеї, ведуть журнал dead-end і пропонують наступні експерименти.

Джерела концепції:

- `https://autoscientists.openscientist.ai/`
- `https://github.com/mims-harvard/AutoScientists`

У нашому боті це працює безпечно:

- Researcher не редагує код сам
- Researcher не запускає live сам
- Researcher не перезаписує моделі
- Researcher формує patch-proposals для Codex і користувача
- Codex/користувач вирішують, що реально застосовувати

### 25.18. Ролі внутрішніх агентів

1.25.15. `Analyst`

Дивиться на leaderboard, model registry, backtest history і шукає найсильніші докази.

Його задача: не повірити “красивому PnL” без trades, PF, DD і MT5-підтвердження.

1.25.16. `Experimenter`

Перетворює гіпотези на контрольовані A/B тести.

Його правило: міняти тільки одну важливу опцію за раз, інакше незрозуміло, що саме дало результат.

1.25.17. `Skeptic`

Шукає ризики:

- overfit
- zero-trade backtest
- feature mismatch
- занадто мало угод
- Python-result без MT5 confirmation

1.25.18. `Code Steward`

Формує задачі для Codex у стилі “ось файл, ось функція, ось тест, ось safety gate”.

Це важливо, щоб покращення програми були контрольованими, а не хаотичними.

1.25.19. `Memory Keeper`

Веде пам'ять:

- які ідеї повторювались
- які дали результат
- які були dead-end
- що не треба знову ганяти всю ніч

### 25.19. Нові файли AutoScientists режиму

Після `Run research cycle` додатково створюються:

1.25.20. `research/supervisor/autoscientist_cycle.json`

Повний спільний стан дослідника: champion, hypotheses, experiment queue, dead-end registry, novelty scores, правила безпеки.

1.25.21. `research/supervisor/agent_forum.json`

Думки внутрішніх ролей: Analyst, Experimenter, Skeptic, Code Steward, Memory Keeper.

1.25.22. `research/supervisor/improvement_proposals.json`

Список конкретних покращень програми, які можна передати Codex.

Кожне покращення має:

- `proposal_id`
- title
- category
- priority
- expected gain
- risk
- rationale
- affected files
- validation
- safety gate

1.25.23. `research/supervisor/learning_journal.jsonl`

Журнал навчання Researcher. Кожен цикл додає новий запис.

1.25.24. `research/supervisor/self_improvement_plan.md`

Людинозрозумілий план: що саме дослідник пропонує покращити, чому, які файли зачіпати і як перевіряти.

1.25.24.1. `research/supervisor/codex_research_brief.md`

Коротка записка агента для людини і Codex.

У ній видно:

- поточний scenario / stack family / runtime
- стан backtest quality gate
- стан model lineage audit
- найсильніші історичні кандидати
- що робити далі
- що категорично не робити автоматично
- де лежать всі повні JSON-звіти

Це найзручніший файл для швидкого читання, коли не хочеться відкривати великий `assistant_context.md`.

1.25.24.2. `research/supervisor/next_best_actions.json`

Машинний список наступних дій.

Кожен пункт має:

- `action_id`
- priority
- reason
- recommended_action
- files_to_check
- validation
- safety_gate
- source

Цей файл потрібен, щоб Codex міг брати не загальну ідею, а конкретний безпечний наступний крок.

### 25.20. Як користуватись AutoScientists режимом

1.25.25. Запусти backtest або серію тренувань.

1.25.26. Відкрий вкладку `Researcher`.

1.25.27. Натисни `Run research cycle`.

1.25.28. Натисни `Open AI cycle`, щоб побачити повний AutoScientists snapshot.

1.25.29. Натисни `Open proposals`, щоб побачити список покращень програми.

1.25.30. Натисни `Open learning`, щоб побачити журнал навчання.

1.25.30.1. Натисни `Open agent brief`, щоб відкрити коротку записку агента.

1.25.30.2. Натисни `Open next actions`, щоб відкрити машинний список наступних кроків.

1.25.31. Натисни `Create Codex request`, якщо хочеш, щоб Researcher сформував запит до Codex.

1.25.32. Потім можна написати Codex:

`Прочитай research/supervisor/improvement_proposals.json і виконай тільки proposal_id patch_... з найнижчим ризиком. Live не чіпай.`

### 25.21. Як Researcher тепер “сам удосконалює” програму

Він не сам переписує код. Це було б небезпечно для торгового бота.

Він робить розумніший цикл:

1.25.33. Збирає факти з програми.

1.25.34. Визначає champion і проблемні dead-end.

1.25.35. Агентські ролі критикують стан.

1.25.36. Формуються patch-proposals.

1.25.37. Codex отримує конкретний план.

1.25.38. Codex робить зміни і тести.

1.25.39. Нові backtest/results потрапляють у leaderboard.

1.25.40. Researcher читає нові результати і оновлює пам'ять.

Це найбезпечніший варіант “самонавчання” для торгової системи: дослідник вчиться і пропонує, але не має права самостійно ризикувати реальними коштами.

## 26. Law of Vibration / Gann Cycle Features

### 26.1. Що було взято з індикатора

Індикатор `Law of Vibration v11.2` містить багато візуальних і прогнозних частин. У бота перенесено тільки те, що можна перетворити на нормальні числові ML-ознаки.

1.26.1. `Hurst regime`

Визначає, чи ринок більше схожий на циклічний режим або трендовий режим.

Практичний сенс:

- якщо Hurst ближче до 0.5 або нижче, ринок частіше поводиться циклічно/шумово
- якщо Hurst вище, ринок частіше поводиться трендово
- модель отримує це як контекст, а не як самостійний сигнал

1.26.2. `Bartels-style cycle stability`

Перевіряє, чи повторюваний цикл стабільний, а не випадково намальований на одному шматку графіка.

Додані періоди:

- 20 барів
- 40 барів
- 72 бари
- 144 бари

Практичний сенс:

- високий score означає, що цикл поводився більш стабільно
- низький score означає, що цикл нестійкий і йому не варто сильно довіряти

1.26.3. `Dominant cycle`

Показує, який із перевірених циклів зараз найсильніший.

Це не наказ купувати або продавати. Це контекст для AI.

1.26.4. `Phase sync`

Оцінює, наскільки різні цикли зараз узгоджені між собою.

Практичний сенс:

- високий phase sync може означати, що рух має кращу структурну підтримку
- низький phase sync означає хаос або слабку узгодженість

1.26.5. `Vibration energy`

Оцінює короткострокову енергію руху відносно довшого фону і ATR.

Практичний сенс:

- висока енергія може означати імпульс або нестабільність
- модель має сама навчитися, коли це плюс, а коли ризик

1.26.6. `Cycle consensus`

Зважене узагальнення:

- Bartels stability
- phase sync
- Hurst cycle mode
- Hurst balance
- vibration energy

Це компактний score, який показує, чи циклічна структура ринку достатньо чиста.

### 26.2. Що було спеціально не взято

Я свідомо не переніс усе підряд.

1.26.7. Не перенесено MT5-панелі, кнопки і логіку видимості ліній.

Причина: це корисно для ручного графіка, але не дає edge моделі.

1.26.8. Не перенесено прямі forecast-лінії як торговий сигнал.

Причина: такі лінії легко створюють ілюзію прогнозу та можуть давати overfit у backtest.

1.26.9. Не перенесено SSA/EMD/Wavelet як live-прогноз.

Причина: це важкі й чутливі методи. Без окремого walk-forward тесту вони можуть красиво виглядати на графіку, але погіршити реальну торгівлю.

1.26.10. Не перенесено ручні vertical lines як джерело навчання.

Причина: ручний вибір початку/кінця вектора може підглянути в майбутнє і зіпсувати чесність тесту.

1.26.11. Не використано “planetary cycles” як окреме рішення для входу.

Причина: це може бути тільки слабкий контекст, а не головний торговий критерій.

### 26.3. Нові фічі в боті

У `Gann + Cycles Advanced` додані такі ознаки:

- `gann_lov_hurst`
- `gann_lov_cycle_mode`
- `gann_lov_bartels_20`
- `gann_lov_bartels_40`
- `gann_lov_bartels_72`
- `gann_lov_bartels_144`
- `gann_lov_bartels_best`
- `gann_lov_dominant_cycle`
- `gann_lov_phase_sync`
- `gann_lov_vibration_energy`
- `gann_lov_cycle_consensus`
- `gann_lov_damping_pressure`

### 26.4. Як користуватись

1.26.12. Якщо хочеш протестувати LOV/Gann cycle-фічі, увімкни сценарій або preset, де активний `Gann + Cycles Advanced`.

1.26.13. Після цього натренуй нову модель.

Це важливо: якщо модель була натренована без цих фіч, вона не знає, як ними користуватись.

1.26.14. Зроби backtest A/B:

- модель без `Gann + Cycles Advanced`
- модель з `Gann + Cycles Advanced`

1.26.15. Дивись не тільки на Net PnL.

Обов'язково порівнюй:

- Win Rate
- Profit Factor
- Max Drawdown
- кількість угод
- чи не стало занадто мало сигналів
- чи не з'явився overfit на одному місяці

### 26.5. Суворе правило

LOV/Gann cycle-фічі не є “чарівною кнопкою”.

Вони корисні тільки якщо backtest і walk-forward покажуть, що:

- прибуток виріс
- просадка не стала небезпечною
- кількість угод не впала до нуля
- результат повторюється на різних періодах

Якщо ці умови не виконані, ці фічі треба вимикати або залишати тільки для research.

## 27. Повний паспорт AI Quant Platform

Цей розділ — стислий, але вичерпний паспорт усієї програми після останніх змін.

Його мета:

- швидко пояснити, що є всередині бота
- показати, де що знаходиться
- пояснити, як правильно запускати train/backtest/live
- пояснити, які сценарії і layer-и за що відповідають
- допомогти не зламати модель неправильним вибором preset/features
- дати Codex/AI зрозумілу карту системи для подальших покращень

### 27.1. Що це за програма

AI Quant Platform — це desktop-платформа для алгоритмічного трейдингу через MT5.

Вона поєднує:

- MT5 connection
- Python backtest
- MT5 Strategy Tester replay
- CatBoost meta-model
- modular feature pipeline
- deep sequence stack
- xLSTM / TCN / GRU / Mamba-style / PatchTST / TFT research hooks
- Chronos / TimesFM / external foundation runtime context
- AI Exit
- regime detection
- RL risk service
- Smart Money Concepts
- order-flow / tick AI proxies
- adaptive scalper workspace
- model import/export
- experiment leaderboard
- Research Supervisor 2.0

Головна ідея:

`дані ринку -> ознаки -> модель -> AI/layer filters -> risk manager -> backtest/live execution -> research memory`

### 27.2. Головні файли програми

1.27.1. `ui.py`

Головне GUI.

Тут знаходяться:

- вікно програми
- вкладки
- кнопки
- Controls
- Layers
- Training Workspace
- Backtest
- Leaderboard
- Researcher
- Calculation Selector
- Info center

Якщо треба змінити дизайн, розміри блоків, назви кнопок або поведінку вкладок — зазвичай це `ui.py`.

1.27.2. `main.py`

Головний application layer.

Тут знаходяться:

- запуск train/backtest/live
- підготовка dataset/manifests
- export/import моделей
- реєстрація backtest у leaderboard
- MT5 / Python parity
- робота з model stack versions
- зв'язок між GUI, моделями, ризиком і MT5

1.27.3. `config.py`

Опис усіх налаштувань.

Тут знаходяться:

- `AppConfig`
- `LayerToggleConfig`
- `FeatureSelectionConfig`
- `GannResearchConfig`
- читання/збереження `config.json`
- нормалізація stack family, foundation mode, runtime, Gann modules

1.27.4. `config.json`

Поточні збережені налаштування програми.

Важливо:

- зміни в GUI часто зберігаються саме сюди
- при перенесенні на інший комп'ютер цей файл показує, як була налаштована програма
- якщо програма поводиться неочікувано, перевіряй `config.json`

1.27.5. `layer_presets.py`

Усі готові stack scenarios і layer presets.

Тут знаходяться:

- рейтинг сценаріїв
- `apply_stack_scenario`
- `apply_layer_preset`
- готові профілі типу `adaptive_ai_scalping_2026`, `hybrid_quant_smc_lab`, `chronos_balanced`

1.27.6. `backtester.py`

Python backtest engine.

Тут знаходяться:

- custom event backtest
- vectorbt/backtrader bridges
- розрахунок trades, equity, PnL, drawdown, profit factor
- симуляція SL/TP/trailing/exit logic

1.27.7. `signal_engine.py`

Фінальна логіка сигналу.

Тут формується:

- directional score
- model confidence
- final signal
- director profile
- AI/layer confluence
- фільтрація входів

1.27.8. `risk_manager.py`

Керування ризиком.

Тут знаходяться:

- risk per trade
- lot sizing
- SL/TP distance
- max drawdown
- profit-lock
- daily trade cap
- volume normalization

1.27.9. `trade_manager.py`

Робота з відкритими позиціями.

Тут знаходяться:

- відкриття ордерів
- закриття ордерів
- супровід позицій
- trailing stop
- intra-bar management

1.27.10. `mt5_connector.py`

З'єднання з MetaTrader 5.

Тут знаходяться:

- connect/disconnect
- account info
- symbol info
- positions
- order send
- rates/ticks

1.27.11. `mt5_tester.py`

Підготовка і запуск MT5 Strategy Tester.

Тут знаходяться:

- створення signal replay
- запуск tester terminal
- читання MT5 report
- parity compare

1.27.12. `ml_model.py`

CatBoost model wrapper.

Тут знаходяться:

- train CatBoost
- predict probabilities
- model load/save
- feature columns для meta-model

### 27.3. Головні папки

1.27.13. `features/`

Усі ознаки для моделей.

Важливі частини:

- `feature_pipeline.py` — головний pipeline
- `builders/registry.py` — групи modular features
- `scalper.py` — adaptive scalper features
- `orderflow_tick_ai.py` — order-flow/tick proxies
- `gann/` — Gann/LOV features
- `store/` — versioned feature sets

1.27.14. `training/`

Навчання і registry.

Важливі частини:

- `experiment_leaderboard.py`
- `model_registry.py`
- `pipelines/`
- `registry/model_registry.json`

1.27.15. `research/`

Research, reports, leaderboard, supervisor.

Важливі частини:

- `research/supervisor.py`
- `research/experiments/experiment_registry.json`
- `research/leaderboards/experiment_leaderboard.csv`
- `research/leaderboards/experiment_leaderboard_summary.json`
- `research/reports/`
- `research/supervisor/`

1.27.16. `models/`

Навчені моделі.

Важливі частини:

- `models/families/`
- `models/versions/`
- `models/catalog/`
- `models/exits/`
- `models/regime/`
- `models/rl/`
- `models/sequence/`
- `models/tabular/`

1.27.17. `datasets/`

Датасети і manifests.

Важливі частини:

- `datasets/raw/`
- `datasets/processed/`
- `datasets/manifests/`
- `datasets/splits/`

1.27.18. `outputs/`

Результати backtest і parity.

Важливі частини:

- `outputs/*_trades.csv`
- `outputs/*_equity.csv`
- `outputs/parity/*.json`
- `outputs/gann/`
- `outputs/scenario_sweeps/`
- `outputs/winrate_sweep/`

1.27.19. `mql5/`

MQL5-side файли.

Головний файл:

- `CatBoostSignalReplayEA.mq5`

1.27.20. `tools/`

Допоміжні scripts.

Приклади:

- `launch_or_focus_app.ps1`
- `run_top_scenarios_sweep.py`
- `sync_external_model_envs.ps1`
- `winrate_sweep.py`

### 27.4. Головні вкладки GUI

1.27.21. `Signals`

Показує сигнали і live decision context.

Використовуй для:

- швидкої перевірки поточного сигналу
- перегляду confidence
- контролю final signal

1.27.22. `Controls`

Головна панель швидкого керування.

Використовуй для:

- головних параметрів ризику
- control presets
- швидкої зміни важливих налаштувань

1.27.23. `MT5`

Підключення до MetaTrader 5.

Використовуй для:

- connect/disconnect
- account info
- terminal info
- symbol/account diagnostics

1.27.24. `Scanner`

Symbol Trend Scanner.

Використовуй для:

- ручного сканування символів
- пошуку сильніших ринків
- вибору символу для backtest/live

1.27.25. `Scalper`

Окремий AI Scalper Workspace.

Використовуй для:

- adaptive scalper
- tick speed
- liquidity/FVG logic
- spread/session filter
- RL-constrained execution research

1.27.26. `HUD`

Огляд стану trading dashboard.

Використовуй для:

- швидкого контролю active model
- mode/status/progress
- live/backtest context

1.27.27. `Model Health`

Стан моделей.

Використовуй для:

- перевірки trained/ready status
- model metadata
- feature/model compatibility

1.27.28. `Positions`

Поточні позиції.

Використовуй для:

- перегляду відкритих угод
- контролю SL/TP
- перевірки live position management

1.27.29. `Backtest`

Python/MT5 backtests.

Використовуй для:

- Python Backtest
- MT5 Backtest
- перегляду Backtest Help
- перевірки депозиту, ризику, dates, forward mode

1.27.30. `Leaderboard`

Таблиця експериментів.

Використовуй для:

- порівняння scenario
- пошуку найкращого PF/win/PnL/DD
- open leaderboard CSV
- open registry/summary

1.27.31. `Researcher`

AI Research Supervisor.

Використовуй для:

- запуску research cycle
- створення Codex request
- перегляду experiment queue
- no-trade audit
- model lineage audit

1.27.32. `Training`

Training Workspace.

Використовуй для:

- train dedicated stack
- вибору device
- foundation mode
- scenario/family/preset training setup
- export/import моделей

1.27.33. `Layers`

Керування архітектурою.

Використовуй для:

- вибору Scenario
- Stack family
- Layer preset
- Foundation mode
- Sequence backend
- Advanced router
- External runtime
- Calculation Selector

1.27.34. `Log`

Логи програми.

Використовуй для:

- діагностики помилок
- перевірки live/backtest/train процесу
- пошуку причин зависань або no-trade

### 27.5. Поточний порядок важливості налаштувань

1.27.35. Спочатку вибирай `Scenario`.

Scenario — це головний “рецепт”.

Він може автоматично виставити:

- stack family
- layer preset
- AI layers
- router
- foundation mode
- RL/regime/runtime parameters

1.27.36. Потім перевіряй `Stack family`.

Stack family — це сімейство моделей.

Основні значення:

- `current`
- `next_gen`
- `mamba_style`
- `xlstm_chronos_lab`

1.27.37. Потім перевіряй `Layer preset`.

Layer preset — це набір активних layer-ів.

1.27.38. Потім перевіряй `Foundation mode`.

Foundation mode визначає, які forecasting/context джерела використовуються.

1.27.39. Потім перевіряй `Sequence backend`.

Sequence backend визначає temporal/deep route.

1.27.40. Лише після цього змінюй дрібні layer toggles і calculation inputs.

### 27.6. Рейтинг сценаріїв

1.27.41. Найкращі practical/research сценарії зараз:

- `adaptive_ai_scalping_2026` — рейтинг 98/100, risk high
- `hybrid_quant_smc_lab` — рейтинг 96/100, risk medium-high
- `chronos_balanced` — рейтинг 93/100, risk medium
- `ai_scalper_lab` — рейтинг 91/100, risk high
- `orderflow_tick_ai_lab` — рейтинг 90/100, risk medium-high
- `microservice_alpha` — рейтинг 88/100, risk medium-high
- `patchtst_tft_live` — рейтинг 87/100, risk medium
- `chronos_safe` — рейтинг 86/100, risk low-medium
- `institutional_feature_edge_lab` — рейтинг 85/100, risk medium
- `tcn_live` — рейтинг 84/100, risk medium

1.27.42. Для початку найздоровіший вибір:

- `chronos_safe`, якщо потрібна обережність
- `chronos_balanced`, якщо потрібен баланс
- `hybrid_quant_smc_lab`, якщо потрібен research
- `adaptive_ai_scalping_2026`, якщо тестуєш скальпер

1.27.43. Для live не починай з найагресивніших сценаріїв.

Сценарії з `risk high` спочатку повинні пройти:

- Python backtest
- MT5 backtest
- parity compare
- forward replay
- Research Supervisor review

### 27.7. Layer presets

1.27.44. Найважливіші presets:

- `legacy_safe` — старий safe baseline
- `gold_trend_balanced` — balanced trend для gold/FX
- `deep_hud_stack` — multi-timeframe deep stack
- `xlstm_chronos_safe` — обережний Windows-first xLSTM + Chronos
- `xlstm_chronos_core` — core xLSTM + Chronos research
- `xlstm_chronos_balanced` — balanced xLSTM + Chronos
- `xlstm_tcn_xgb` — xLSTM + TCN + XGBoost benchmark
- `xlstm_tcn_live` — live-oriented TCN
- `finbert_event_alpha` — news-aware FinBERT context
- `patchtst_tft_xgb` — PatchTST/TFT research
- `patchtst_tft_live` — safer Transformer live comparison
- `orderflow_cnn_transformer_lab` — order-flow/tick AI
- `institutional_feature_edge_lab` — SMC/Gann/stat/microstructure/alt-data
- `ai_scalper_lab` — non-LSTM scalper workspace
- `adaptive_ai_scalping_2026` — adaptive scalping MVP
- `hybrid_quant_smc_lab` — institutional hybrid quant scenario

### 27.8. Calculation Selector і modular features

1.27.45. Calculation Selector керує тим, які групи фіч входять у modular feature pipeline.

Поточна кількість modular features: `206`.

1.27.46. Групи фіч:

- `Core Market State` — 10 фіч
- `Return Stack` — 7 фіч
- `EMA Trend Stack` — 8 фіч
- `SMA Context` — 4 фічі
- `Volatility and ATR` — 6 фіч
- `Oscillators` — 11 фіч
- `Range and Breakout` — 5 фіч
- `Candle and Volume` — 5 фіч
- `Distribution Shape` — 2 фічі
- `Trend Indicators` — 7 фіч
- `Bands and Channels` — 4 фічі
- `Money Flow` — 4 фічі
- `Calendar and Sessions` — 16 фіч
- `Microstructure` — 4 фічі
- `Smart Money Concepts` — 16 фіч
- `Gann + Cycles Advanced` — 22 фічі
- `Statistical Edge` — 8 фіч
- `Microstructure Advanced` — 6 фіч
- `AI Scalper Edge` — 14 фіч
- `Alternative Data Context` — 12 фіч
- `Institutional Context` — 21 фіча
- `Strategy State` — 6 фіч

1.27.47. Важливе правило.

Якщо ти змінив Calculation Selector, активні layer-и або feature groups, модель треба тренувати заново.

Причина:

модель була навчена на одному списку колонок, а після зміни features отримує інший список.

### 27.9. Research Supervisor 2.0

1.27.48. Research Supervisor знаходиться у вкладці `Researcher`.

Він створює:

- `assistant_context.md`
- `latest_report.json`
- `hypotheses_queue.json`
- `experiment_queue.json`
- `result_judgement.json`
- `no_trade_audit.json`
- `model_lineage_audit.json`
- `latest_codex_request.md`
- `latest_codex_response.md`

1.27.49. Що він робить:

- читає leaderboard
- читає registry моделей
- читає reports
- читає logs
- перевіряє feature/model mismatch
- перевіряє no-trade ситуації
- оцінює backtest строго
- формує experiment queue
- пише Codex запит

1.27.50. Після останнього оновлення leaderboard зберігає:

- `trades`
- `profit_trades`
- `loss_trades`

Це важливо, бо Supervisor тепер не плутає “невідомо скільки угод” із “0 угод”.

1.27.51. Якщо Supervisor пише `feature count mismatch`, це серйозно.

Приклад:

модель була натренована на 97 фічах, а поточний pipeline очікує 175.

Що робити:

- або повернути той самий preset/layers, з якими модель тренувалась
- або тренувати нову модель
- не запускати live, поки mismatch не зрозумілий

### 27.10. Model import/export

1.27.52. Export моделі має переносити не тільки `.cbm`.

Правильний bundle повинен містити:

- CatBoost model
- tabular ensemble
- sequence/deep artifacts
- model registry metadata
- feature set metadata
- training report
- manifests
- stack family
- scenario
- layer preset
- foundation mode
- feature columns

1.27.53. Після import на іншому комп'ютері перевір:

- модель показується як trained
- artifact існує
- symbol/timeframe збігаються
- stack family збігається
- feature count збігається
- backtest відкриває угоди

1.27.54. Якщо import зроблено, але backtest дає 0 угод:

- запусти Research Supervisor
- перевір `model_lineage_audit.json`
- перевір `no_trade_audit.json`
- перевір активний Scenario і Feature Selection

### 27.11. Backtest

1.27.55. Є три backtest routes:

- `custom_event`
- `vectorbt`
- `backtrader`

1.27.56. Practical default:

`custom_event`

Причина:

він найкраще відповідає нашій логіці SL/TP/trailing/risk/layer filters.

1.27.57. MT5 Strategy Tester потрібен після Python backtest.

Правильний порядок:

1.27.58. Python Backtest.

1.27.59. MT5 Backtest.

1.27.60. Parity compare.

1.27.61. Research Supervisor.

1.27.62. Тільки після цього думати про live.

### 27.12. Як читати backtest

1.27.63. Не дивись тільки на `Net PnL`.

Дивись разом:

- `trades`
- `win rate`
- `profit factor`
- `max drawdown`
- `ending equity`
- `parity delta`
- чи не один випадковий місяць дав весь прибуток

1.27.64. Погані ознаки:

- trades менше 20
- drawdown більше 20-30% для малого депозиту
- PF високий, але trades 3-8
- MT5 не підтверджує Python
- результат є тільки в одному місяці
- feature/model mismatch

1.27.65. Хороші ознаки:

- trades достатньо
- PF вище 1.25
- drawdown контрольований
- Python і MT5 схожі
- результат повторюється на кількох періодах
- Supervisor verdict не `weak_evidence`

### 27.13. Training

1.27.66. Модель треба тренувати заново після:

- зміни Scenario
- зміни Stack family
- зміни Layer preset
- зміни Feature Selection
- ввімкнення Gann + Cycles Advanced
- ввімкнення Order Flow / Tick AI
- ввімкнення AI Scalper Edge
- ввімкнення PatchTST/TFT/TCN layer
- зміни Foundation mode
- зміни символу
- зміни timeframe

1.27.67. Модель можна не тренувати заново після:

- зміни backtest start/end date
- зміни initial deposit
- зміни risk per trade
- зміни max drawdown
- зміни profit-lock
- зміни daily trade cap

Але після зміни risk/backtest параметрів треба перезапустити backtest.

### 27.14. Live

1.27.68. Live — це останній крок, не перший.

Перед live:

- є trained model
- є Python backtest
- є MT5 backtest
- є parity compare
- є нормальна кількість trades
- немає feature mismatch
- Research Supervisor не показує критичних warning
- risk per trade прийнятний
- max DD/profit-lock зрозумілі

1.27.69. `Dry run orders`

Якщо dry run увімкнений, бот не відкриває реальні угоди.

Якщо dry run вимкнений, бот може відправляти реальні ордери.

Перед нічним live обов'язково перевір:

- account
- symbol
- lot mode
- risk
- max DD
- profit-lock
- daily trade cap
- live automation
- MT5 connection

### 27.15. Stop Loss, Take Profit і позиції

1.27.70. SL розраховується через ринкову волатильність і ATR logic.

1.27.71. TP розраховується від entry/ATR/TP multiple.

1.27.72. Trailing може підтягувати Stop Loss, якщо позиція йде у правильному напрямку.

1.27.73. Dynamic take profit може адаптувати TP залежно від тренду/волатильності.

1.27.74. AI Exit може закривати слабкі позиції раніше.

1.27.75. RL Risk Service може впливати на risk fraction/execution style, якщо увімкнений.

### 27.16. AI Scalper

1.27.76. AI Scalper — це окремий інструмент, не просто звичайний LSTM.

Він використовує:

- tick speed
- delta acceleration
- liquidity grab
- volatility compression
- session logic
- displacement
- FVG retest
- spread pressure
- adaptive score
- rule-constrained RL

1.27.77. Найкращий сценарій для нього:

`adaptive_ai_scalping_2026`

1.27.78. Скальпер не треба одразу запускати live.

Спочатку:

- M15/M5 backtest
- spread filter test
- session filter test
- adaptive score sweep
- Supervisor review

### 27.17. Order Flow / Tick AI

1.27.79. Order Flow / Tick AI — це research layer для microstructure.

Він дивиться на:

- order-flow imbalance proxy
- bid pressure
- ask pressure
- volume delta
- tick acceleration
- spread pressure

1.27.80. Це не справжній стакан біржі, якщо MT5 не дає повний DOM.

Це proxy-рівень на основі доступних барів/тиків.

### 27.18. Regime Detection

1.27.81. Regime detection визначає стан ринку.

Можливі режими:

- trend
- mean reversion
- volatility expansion
- accumulation
- manipulation
- news regime

1.27.82. Методи:

- GMM
- HMM
- Bayesian switching
- HDBSCAN
- KMeans
- fallback heuristic

1.27.83. Режим ринку не відкриває угоду сам.

Він дає контекст для:

- router
- AI Exit
- risk
- scenario choice

### 27.19. RL Risk

1.27.84. RL Risk Service — це research layer для risk sizing/execution style.

Алгоритми:

- PPO
- SAC
- TD3
- DreamerV3 bridge

Runtimes:

- Stable-Baselines3
- Ray RLlib bridge

1.27.85. RL не повинен мати абсолютну свободу.

Правильний підхід:

`RL + rule constraints`

### 27.20. Foundation models

1.27.86. Підключені/передбачені напрями:

- Chronos
- TimesFM
- ChronosX-style
- FinCast TSFM
- Kronos
- MOIRAI-MoE
- Sundial
- Time-MoE
- TiRex/xLSTM bridge

1.27.87. Важливо.

External runtime має бути реально налаштований у `External runtime` і `Runtime env root`.

Якщо runtime не налаштований, сценарій може працювати у fallback/proxy режимі.

### 27.21. Gann / Law of Vibration

1.27.88. У бот взято тільки корисні ML-фічі:

- Hurst regime
- Bartels-style cycle stability
- dominant cycle
- phase sync
- vibration energy
- cycle consensus

1.27.89. Не взято як торговий сигнал:

- красиві forecast lines
- ручні vertical lines
- MT5 panel logic
- SSA/EMD/Wavelet live forecast без walk-forward доказу

### 27.22. Leaderboard і experiment registry

1.27.90. `experiment_registry.json`

Повна історія експериментів.

1.27.91. `experiment_leaderboard.csv`

Табличний leaderboard.

Після останнього оновлення містить:

- run type
- symbol
- timeframe
- stack family
- stack variant
- train/test dates
- net pnl
- win rate
- profit factor
- max drawdown
- ending equity
- trades
- profit trades
- loss trades
- parity paths
- research layer
- gann mode

1.27.92. `experiment_leaderboard_summary.json`

Summary найкращих запусків:

- overall
- by family
- by symbol
- by run type
- by research layer

### 27.23. Типові проблеми і що робити

1.27.93. Backtest дає 0 угод.

Що робити:

- перевір dates
- перевір model status
- перевір feature mismatch
- перевір AI Exit
- перевір Strict risk
- перевір confidence threshold
- перевір spread/session filters
- запусти Research Supervisor

1.27.94. Backtest дуже прибутковий, але мало угод.

Що робити:

- не довіряти одразу
- розширити період
- зробити forward replay
- перевірити MT5 parity
- дивитись `trades >= 20` як мінімальний грубий фільтр

1.27.95. Програма підвисає.

Що робити:

- вимкнути heavy external runtime
- перевірити Experimental runtime
- зменшити Bars
- не запускати багато deep сценаріїв одночасно
- перевірити logs

1.27.96. Модель trained, але на іншому комп'ютері не працює.

Що робити:

- export/import model bundle
- перевірити artifact paths
- перевірити feature count
- перевірити scenario/family/preset
- перевірити model lineage audit

1.27.97. Python і MT5 різні.

Що робити:

- перевірити spread
- перевірити slippage
- перевірити history quality
- перевірити signal replay
- перевірити parity compare
- не переносити результат у live без пояснення різниці

### 27.24. Рекомендований щоденний workflow

1.27.98. Відкрий програму.

1.27.99. Перевір MT5 connection.

1.27.100. Вибери symbol/timeframe.

1.27.101. Вибери Scenario.

1.27.102. Натисни `Apply scenario`.

1.27.103. Перевір Stack family / Layer preset / Foundation mode.

1.27.104. Перевір model status.

1.27.105. Якщо model mismatch — train/import правильну модель.

1.27.106. Запусти Python Backtest.

1.27.107. Запусти MT5 Backtest.

1.27.108. Відкрий Leaderboard.

1.27.109. Запусти Research Supervisor.

1.27.110. Якщо Supervisor дає green-ish verdict — роби forward replay.

1.27.111. Тільки після цього думай про live.

### 27.25. Поточна конфігурація на момент оновлення довідки

На момент останнього оновлення в `config.json` було:

- symbol: `XAUUSD`
- timeframe: `M15`
- stack family: `mamba_style`
- scenario: `research`
- layer preset: `deep_hud_stack`
- sequence backend: `multi_arch_stack`
- foundation mode: `timesfm_chronos`
- experimental runtime: `fincast_tsfm`
- backtest engine: `custom_event`
- initial deposit: `500.0`
- risk per trade: `1%`
- entry confidence threshold: `0.20`
- daily trade cap: `0`
- dry run: `False`

Важливе попередження:

`dry_run=False` означає, що за правильних умов програма може відправляти реальні ордери. Перед live завжди перевіряй account, risk, lot mode, MT5 connection і model lineage.

### 27.26. Найважливіші правила безпеки

1.27.112. Не запускай live одразу після train.

1.27.113. Не довіряй одному прибутковому місяцю.

1.27.114. Не довіряй результату з малою кількістю угод.

1.27.115. Не змішуй модель, натреновану на одному feature set, з іншим active pipeline.

1.27.116. Не підвищуй risk, щоб “врятувати” погану стратегію.

1.27.117. Не вмикай heavy research runtime на live без тесту швидкості.

1.27.118. Завжди порівнюй Python і MT5.

1.27.119. Завжди запускай Research Supervisor після серії backtest.

1.27.120. Якщо є сумнів — спочатку backtest, потім forward, потім live.

## 28. Premium Layer Help

У вкладці `Layers` кожен layer тепер має компактний паспорт. Натисни назву layer-а або кнопку `i`, і відкриється структуроване вікно українською мовою.

### 28.1. Що показує паспорт layer-а

1.28.1. `Загальний рейтинг` — практична оцінка корисності layer-а для нашого бота, не гарантія прибутку.

1.28.2. `Ризик` — наскільки легко layer може ускладнити систему, переадаптувати модель або сповільнити live.

1.28.3. `Retrain` — чи треба тренувати нову модель після зміни layer-а.

1.28.4. `Де застосовувати` — для яких сценаріїв, інструментів або режимів layer найкраще підходить.

1.28.5. `Де краще НЕ застосовувати` — коли layer краще залишити вимкненим.

1.28.6. `З чим суміщати` — які інші layer-и або опції найкраще працюють поруч.

1.28.7. `На що впливає` — які частини програми змінюються: features, labels, model stack, risk, exits, lot sizing, runtime.

1.28.8. `Що впливає на layer` — які налаштування можуть змінити його результат: scenario, feature selector, bars, timeframe, device, spread, news feed, risk settings.

### 28.2. Головне правило retrain

1.28.9. Якщо layer змінює `features`, `labels`, `sequence model`, `stacker`, `entry/exit model` або `AI risk`, для чесного порівняння потрібна нова trained model version.

1.28.10. Якщо layer змінює тільки deployment/runtime, наприклад `ONNX Inference`, retrain може бути не потрібен, але потрібна parity-перевірка: чи ONNX дає той самий score, що Python-модель.

### 28.3. Практичний порядок використання

1.28.11. Спочатку вибери `Scenario`.

1.28.12. Натисни `Apply scenario`.

1.28.13. Перевір `Stack family`, `Layer preset`, `Foundation mode`, `Sequence backend`.

1.28.14. Якщо вручну вмикаєш новий layer, натисни `i` і прочитай паспорт.

1.28.15. Якщо паспорт каже `Retrain: Так`, тренуй нову модель і не порівнюй її зі старою як ту саму модель.

1.28.16. Після train запускай Python Backtest, MT5 Backtest, Leaderboard і Research Supervisor.

### 28.4. Найважливіші джерела, на яких базується довідка

1.28.17. `TCN` — Bai, Kolter, Koltun, `An Empirical Evaluation of Generic Convolutional and Recurrent Networks for Sequence Modeling`.

1.28.18. `PatchTST` — `A Time Series is Worth 64 Words`.

1.28.19. `TFT` — `Temporal Fusion Transformers for Interpretable Multi-horizon Time Series Forecasting`.

1.28.20. `xLSTM` — `xLSTM: Extended Long Short-Term Memory`.

1.28.21. `Mamba` — `Mamba: Linear-Time Sequence Modeling with Selective State Spaces`.

1.28.22. `XGBoost` — `XGBoost: A Scalable Tree Boosting System`.

1.28.23. `FinBERT` — `Financial Sentiment Analysis with Pre-trained Language Models`.

1.28.24. `RL Risk` — PPO, SAC, TD3, DreamerV3 research papers and Stable-Baselines3 documentation.

1.28.25. `Regime Detection` — HDBSCAN, scikit-learn Gaussian Mixture, hmmlearn documentation.

1.28.26. `ONNX Inference` — ONNX Runtime official documentation.

## 29. M1 Execution Replay Backtest

Загальний Python backtest тепер працює точніше: сигнал моделі рахується на вибраному timeframe бота, але виконання угоди програється через M1 execution replay.

### 29.1. Що змінилося

1.29.1. Якщо бот працює на `M15`, модель і далі оцінює `M15`-контекст.

1.29.2. Але SL/TP/trailing/signal flip/AI Exit перевіряються всередині M15-свічки через M1 бари.

1.29.3. Це ближче до live, ніж стара схема, де вся внутрішня фізика виконання оцінювалась тільки по high/low однієї M15-свічки.

### 29.2. Нові параметри

1.29.4. `backtest_execution_mode = m1_replay`

Це дефолтний режим. Він означає: signal timeframe окремо, execution timeframe окремо.

1.29.5. `backtest_execution_timeframe = M1`

Це нижній timeframe, через який програється виконання.

1.29.5.1. У GUI ці параметри є в `Control` -> `2. Risk, Period & Entry`: `Execution replay` та `Execution TF`.

1.29.5.2. Для звичайної роботи залишай `Execution replay = m1_replay` і `Execution TF = M1`.

1.29.6. Якщо обрати `primary_tf`, backtest повернеться до старої логіки виконання на основному timeframe.

1.29.7. `tick_replay` пробує завантажити реальні MT5 ticks за вибраний період і програти виконання по bid/ask ticks. Якщо ticks недоступні або період без start/end, програма безпечно падає назад на M1 replay.

### 29.3. Як читати результат

1.29.8. У backtest summary тепер дивись `resolved_backtest_engine`.

Якщо все працює правильно, буде щось на зразок:

`custom_event_m1_replay`

1.29.9. Це означає: модель не змінилась, але виконання стало точніше.

1.29.10. Через M1 replay старі результати можуть змінитися. Це нормально, бо SL/TP всередині бару тепер перевіряються детальніше.

### 29.4. Чому це важливо

1.29.11. M1 replay зменшує ризик “красивих” M15 backtest-ів, які не повторюються в live.

1.29.12. Особливо це важливо для:

- XAUUSD
- скальпера
- високої волатильності
- trailing stop
- AI Exit
- signal flip
- spread-sensitive входів

1.29.13. Для дуже точного скальпера наступний рівень — справжній tick replay, але M1 replay вже значно чесніший за просту M15 proxy-фізику.

## 30. Rated Control Presets

У вкладці `Controls` -> `0. Best Control Presets` є 5 готових пресетів з рейтингом. Рейтинг враховує не тільки прибуток, а й правдивість execution-моделі.

### 30.1. Рейтинг після audit `XAUUSD M15 2026-04-26..2026-05-27`

1.30.1. `Truth Tick Replay | 100/100`

Найправдивіший контрольний режим: `custom_event + tick_replay`. Проганяє виконання по реальних MT5 ticks. У тесті було `8 915 508` ticks, `188` угод, `65.43%` winrate, `1625.97` net PnL, `PF 4.49`, `DD 5.05%`.

1.30.2. `Recommended M1 Replay | 94/100`

Рекомендований default для щоденної роботи: `custom_event + m1_replay + M1`. У тесті: `238` угод, `69.75%` winrate, `2099.81` net PnL, `PF 5.39`, `DD 2.73%`.

1.30.3. `Fast Primary Proxy | 78/100`

Швидкий, але менш правдивий режим: `custom_event + primary_tf`. Підходить для чернеткового порівняння, але не для фінального рішення. У тесті: `202` угоди, `70.79%` winrate, `1977.92` net PnL, `PF 4.26`, `DD 6.82%`.

1.30.4. `Backtrader Research | 62/100`

Research-only engine. Корисний для грубого event-driven порівняння сигналів, але не моделює повну нашу live-логіку SL/TP/tick execution. У тесті: `345` угод, `67.83%` winrate, `711.02` net PnL, `PF 4.70`, `DD 1.63%`.

1.30.5. `VectorBT Fast Research | 55/100`

Найшвидший research-screening engine. Не використовувати як фінальну оцінку прибутку. У тесті: `310` угод, `67.42%` winrate, `367.44` net PnL, `PF 3.18`, `DD 2.62%`.

### 30.2. Як користуватись

1.30.6. Якщо хочеш найчесніший контроль перед live-рішенням, вибери `Truth Tick Replay`.

1.30.7. Якщо хочеш швидко й достатньо правдиво тестувати кожен день, вибери `Recommended M1 Replay`.

1.30.8. Якщо хочеш швидко перевірити ідею без очікування M1/ticks, вибери `Fast Primary Proxy`.

1.30.9. `Backtrader` і `VectorBT` використовуй тільки для research-порівняння сигналів, а не як відповідь “скільки бот реально заробить”.

1.30.10. Після вибору пресета натисни `Apply control preset`. Якщо хочеш зберегти його як поточні налаштування програми, натисни `Save controls`.

## 31. Model Version Registry

У `Training Workspace -> Trained Models` бот зберігає активні моделі та архівні model versions.

### 31.1. Що зберігається

1.31.1. Після кожного `Train dedicated stack` створюється окрема папка:

`models/versions/<family>/<symbol>_<timeframe>/<version_id>/`

1.31.2. Усередині версії є:

- `version_status.json`
- `artifacts/` з CatBoost, director, tree ensemble, sequence/RL/exit моделями, якщо вони були натреновані
- `metadata/` з report/manifest файлами, якщо вони доступні

1.31.3. Якщо нова версія має такий самий `version_id`, програма додає суфікс `_2`, `_3` і не перезаписує стару версію.

### 31.2. Як дивитись деталі

1.31.4. Натисни на модель у списку `Trained Models`.

1.31.5. Нижче відкриється детальна картка:

- symbol/timeframe/family
- version id
- scenario
- layer preset
- active layers
- foundation mode
- router mode
- strict risk
- training period
- artifacts
- status/report/manifest paths
- усі component metrics, які збережені у `version_status.json`

1.31.6. Для повного вікна натисни `Show full details`.

### 31.3. Як видаляти

1.31.7. Видаляти можна тільки archived version.

1.31.8. Active model stack захищений від видалення, щоб випадково не зламати live/backtest.

1.31.9. Для видалення вибери archived version і натисни `Delete selected version`.

1.31.10. Видаляється тільки папка цієї версії в `models/versions`. Активна копія моделі не видаляється.

## 32. Offline training після завантаження даних з MT5

### 32.1. Для чого це потрібно

1.32.1. Цей режим потрібен, якщо ти хочеш запустити тренування, дочекатися завантаження всіх потрібних даних з MT5, а потім відключити інтернет на кілька годин.

### 32.2. Як це працює

1.32.2. Бот підключається до MT5.

1.32.3. Завантажує primary timeframe, наприклад `M15`.

1.32.4. Завантажує всі context timeframes зі стеку, наприклад `M15`, `M30`, `H1`, `H4`, `D1`.

1.32.5. Зберігає ці дані локально в `data/lake/...` як parquet snapshots.

1.32.6. Створює source manifest у `datasets/manifests/stack_training_source/...`.

1.32.7. Відключає MT5.

1.32.8. Вмикає локальний offline-режим для Hugging Face / Transformers.

1.32.9. Далі тренування працює тільки з локальних parquet/model файлів.

### 32.3. Коли можна відключати інтернет

1.32.10. Інтернет можна відключати після повідомлення:

`Offline training snapshot ready ... You can disconnect the internet now`

1.32.11. Після цього етапу MT5 уже не потрібний для самого тренування. Якщо всі foundation/NLP моделі вже є локально, тренування може продовжуватися без інтернету.

### 32.4. Налаштування

1.32.12. `training_offline_after_data_download = true` означає, що після збору даних MT5 відключається, а тренування переходить на локальні файли.

1.32.13. `training_force_local_model_files = true` забороняє пізні online-download спроби для Hugging Face/Transformers та вимикає news ingest під час цього тренування.

### 32.5. Важливо

1.32.14. Якщо якась foundation/NLP модель ще не завантажена локально, offline-тренування може показати помилку саме на цьому компоненті. Це правильно: бот не буде приховано докачувати модель з інтернету після того, як ти вже відключив мережу.

## 33. Renaissance Lab: пошук неефективностей і прихованих режимів

### 33.1. Що це

`renaissance_lab` — це research-сценарій у стилі статистичної лабораторії: він не намагається вгадувати ринок однією великою моделлю, а шукає багато малих неефективностей через anomaly detection, robust z-score, приховані режими HMM/GMM, meta-labeling, ensemble confirmation і суворий risk/execution control.

Це не копія Renaissance Technologies і не гарантія прибутку. Це практична архітектура для нашого бота: спочатку знайти статистичний edge, потім перевірити його в backtest, потім лише обережно думати про live.

### 33.2. Який стек вмикається

1.33.2.1. `Scenario`: `renaissance_lab`

1.33.2.2. `Stack family`: `xlstm_chronos_lab`

1.33.2.3. `Layer preset`: `renaissance_lab`

1.33.2.4. `Sequence backend`: `multi_arch_stack`

1.33.2.5. `Foundation mode`: `chronos_only`

1.33.2.6. `Router`: `volatility_balance`

1.33.2.7. `Strict risk gate`: `ON`

1.33.2.8. Основні layers: Feature Pipeline, Triple Barrier, Meta-labeling, Sample Weighting, Regime ML, Unsupervised Regime, xLSTM, TCN, PatchTST, Order Flow / Tick AI, XGBoost Stacker, AI Exit, RL Risk, Portfolio Optimization, Ensemble.

### 33.3. Які ідеї він перевіряє

1.33.3.1. `Anomaly detection`: незвичні відхилення ціни, волатильності, spread, tick/volume pressure, liquidity sweep.

1.33.3.2. `Hidden regimes`: trend, mean reversion, volatility expansion, panic, accumulation/manipulation через HMM/GMM-style режимний шар.

1.33.3.3. `Inefficiency engine`: сигнал береться не тому, що модель сказала BUY/SELL, а тому що є статистична неефективність плюс підтвердження від ML.

1.33.3.4. `Meta-labeling`: вирішує, чи взагалі варто торгувати первинний сигнал.

1.33.3.5. `RL Risk`: не визначає напрямок, а коригує risk fraction і execution style.

### 33.4. Як запускати

1.33.4.1. Відкрий `Layers`.

1.33.4.2. У полі `Scenario` вибери `renaissance_lab`.

1.33.4.3. Натисни `Apply scenario`.

1.33.4.4. Перевір, що `Stack family` став `xlstm_chronos_lab`, а `Layer preset` став `renaissance_lab`.

1.33.4.5. Перейди в `Training`.

1.33.4.6. Тренуй нову model version. Не перезаписуй стару модель.

1.33.4.7. Після тренування запускай Python Backtest, потім MT5 Backtest/parity.

### 33.5. Як тренувати найкраще

1.33.5.1. Для XAUUSD/FX/indices: primary TF `M15`, context `M30/H1/H4/D1`.

1.33.5.2. Для BTCUSD: primary TF `M15`, context `M1/M5/M15/M30/H1/H4/D1`, а backtest бажано через `M1/tick replay`.

1.33.5.3. Період тренування: бажано 1-3 роки.

1.33.5.4. Для чесного порівняння тестуй однакові дати проти `hybrid_quant_smc_lab`, `chronos_balanced`, `regime_gmm_lab`, `regime_hmm_lab`.

1.33.5.5. Оцінюй не тільки прибуток, а й profit factor, drawdown, кількість угод, стабільність по режимах, zero-trade ризик і MT5 parity.

### 33.6. Коли не використовувати

1.33.6.1. Не став одразу в live без walk-forward.

1.33.6.2. Не використовуй на дуже короткій історії: anomaly/HMM може переадаптуватися.

1.33.6.3. Не змішуй модель від `renaissance_lab` з іншим `Scenario` або іншим `Stack family`.

1.33.6.4. Якщо backtest дає нуль угод, перевір AI Exit, strict risk, confidence threshold, spread/session filters і model lineage.

## 34. Renaissance Mamba-1 Lab

### 34.1. Що це

`renaissance_mamba1_lab` — це окрема Mamba-1 версія Renaissance-підходу. Вона залишає ідею пошуку малих статистичних неефективностей, але головним sequence-блоком робить `Mamba Layer`.

Mamba-1 тут не замінює весь бот. Вона читає часову послідовність ознак: anomaly score, direction bias, volatility/regime context, order-flow proxy, liquidity sweep, spread/volume pressure. Після цього рішення проходить через XGBoost/meta-labeling, AI Exit і risk-фільтри.

### 34.2. Чим відрізняється від Renaissance Lab

1.34.2.1. `renaissance_lab` використовує більш збалансований Windows-friendly research stack: xLSTM, TCN, PatchTST, anomaly/regime, XGBoost.

1.34.2.2. `renaissance_mamba1_lab` вимикає xLSTM/PatchTST і робить акцент на `Mamba Layer + TCN + XGBoost`.

1.34.2.3. Mamba-1 краще підходить для перевірки довших залежностей у послідовності аномалій і режимів.

1.34.2.4. TCN лишається як швидкий локальний блок для коротких імпульсів, displacement і volatility bursts.

### 34.3. Який стек вмикається

1.34.3.1. `Scenario`: `renaissance_mamba1_lab`

1.34.3.2. `Stack family`: `xlstm_chronos_lab`

1.34.3.3. `Layer preset`: `renaissance_mamba1_lab`

1.34.3.4. `Sequence backend`: `multi_arch_stack`

1.34.3.5. `Foundation mode`: `chronos_only`

1.34.3.6. `Router`: `volatility_balance`

1.34.3.7. `Mamba Layer`: `ON`

1.34.3.8. `TCN Layer`: `ON`

1.34.3.9. `xLSTM / GRU / PatchTST / TFT`: `OFF`

1.34.3.10. `Strict risk gate`: `ON`

### 34.4. Як тренувати

1.34.4.1. Відкрий `Layers`.

1.34.4.2. У `Scenario` вибери `renaissance_mamba1_lab`.

1.34.4.3. Натисни `Apply scenario`.

1.34.4.4. Перейди в `Training`.

1.34.4.5. Тренуй тільки нову model version, не поверх старої.

1.34.4.6. Рекомендовано: primary TF `M15`, context `M30/H1/H4/D1`; для BTC або скальп-оцінки додай M1/M5 replay.

1.34.4.7. Найкраще порівнювати проти `renaissance_lab` на тих самих датах, депозиті, ризику, spread/slippage і backtest engine.

### 34.5. Коли використовувати

1.34.5.1. Коли хочеш перевірити, чи Mamba-1 краще читає послідовність аномалій, ніж xLSTM/PatchTST.

1.34.5.2. Коли є достатньо історії: бажано 1-3 роки.

1.34.5.3. Коли є потреба в research-порівнянні, а не в негайному live.

### 34.6. Коли не використовувати

1.34.6.1. Не плутай з Mamba-2 SSD. Це не Linux-only Mamba-2 SSD, а Windows-friendly Mamba-style/Mamba-1 layer у нашому `multi_arch_stack`.

1.34.6.2. Не став одразу в live без walk-forward.

1.34.6.3. Не використовуй, якщо backtest має мало угод або нестабільний результат між місяцями.

1.34.6.4. Якщо результат гірший за `renaissance_lab`, лишай Mamba-1 тільки як research-гілку.

## 35. Chronos-2

### 35.1. Що додано

1.35.1.1. У програму додано окремий foundation source `chronos2`.

1.35.1.2. Локальна модель знаходиться тут: `D:\MT5_robot\017_CatBoost\external_models\chronos-2`.

1.35.1.3. Старий Chronos-Bolt не замінений. Він і далі знаходиться тут: `D:\MT5_robot\017_CatBoost\external_models\chronos-bolt-tiny`.

### 35.2. Як вибрати Chronos-2 у GUI

1.35.2.1. Відкрий `Layers` або `Training`.

1.35.2.2. У полі `Foundation mode` вибери `chronos2_only`.

1.35.2.3. Натисни `Apply scenario` або збережи/застосуй налаштування.

1.35.2.4. Для комбінацій також доступні `timesfm_chronos2` і `chronos2_moirai`.

### 35.3. Готовий сценарій

1.35.3.1. Додано сценарій `chronos2_balanced`.

1.35.3.2. Він використовує `Stack family = xlstm_chronos_lab`.

1.35.3.3. Він використовує `Layer preset = xlstm_chronos_balanced`.

1.35.3.4. Головна різниця: `Foundation mode = chronos2_only`.

### 35.4. Чи треба перетреновувати

1.35.4.1. Так, для чесного використання Chronos-2 треба тренувати окрему model version.

1.35.4.2. Причина: `chronos2_only` створює інші foundation features: `foundation_chronos2_signal` і `foundation_chronos2_spread`.

1.35.4.3. Стара модель, натренована на `chronos_only`, не є чесною моделлю для `chronos2_only`.

### 35.5. Як правильно порівнювати

1.35.5.1. Натренуй модель `chronos_balanced`.

1.35.5.2. Натренуй модель `chronos2_balanced` на тих самих датах.

1.35.5.3. Запусти backtest на однаковому періоді, депозиті, ризику, spread/slippage і engine.

1.35.5.4. Порівняй trades, winrate, net PnL, profit factor, drawdown і zero-trade ризик.

### 35.6. Важливо

1.35.6.1. Chronos-2 важчий за Chronos-Bolt Tiny.

1.35.6.2. На CPU він може бути повільнішим.

1.35.6.3. Якщо в логах буде `chronos2 error` або fallback, результат такого тесту не можна вважати чистим Chronos-2 тестом.

### 35.7. Нові сценарії Chronos-2

1.35.7.1. `chronos2_safe` — найобережніший старт. Використовуй першим, якщо хочеш перевірити Chronos-2 без RL/news агресії. Порівнюй з `chronos_safe`.

1.35.7.2. `chronos2_balanced` — базовий balanced A/B сценарій. Це головний кандидат для чесного порівняння `Chronos-Bolt` проти `Chronos-2`.

1.35.7.3. `chronos2_research` — дослідницький сценарій із TCN, sentiment, unsupervised regime, RL risk і ensemble. Використовуй тільки після safe/balanced тестів.

1.35.7.4. `chronos2_btc_lab` — BTC-орієнтований сценарій із довшим sequence context, order-flow proxy і м'якшим входом, щоб не отримувати 1-2 угоди за місяць.

1.35.7.5. `chronos2_scalper_context` — Chronos-2 як контекст для скальпера. Він не замінює tick/order-flow логіку, а додає вищий foundation-фільтр.

### 35.8. Рекомендований порядок тестування

1.35.8.1. Спочатку `chronos2_safe`.

1.35.8.2. Потім `chronos2_balanced`.

1.35.8.3. Для BTC окремо `chronos2_btc_lab`.

1.35.8.4. Для агресивного research — `chronos2_research`.

1.35.8.5. Для скальпера — `chronos2_scalper_context`, але тільки з M1/tick replay.

### 35.9. Головне правило

1.35.9.1. Кожен Chronos-2 сценарій треба тренувати як окрему model version.

1.35.9.2. Не порівнюй Chronos-2 зі старою моделлю, якщо дата тренування, symbol, timeframe, risk і backtest engine різні.

## 36. Повний огляд доданих функцій, опцій і сценаріїв

Цей розділ є коротким, але повним паспортом того, що зараз додано в AI Quant Platform понад базовий CatBoost-бот.

Його задача: швидко зрозуміти, де що знаходиться, що воно робить, коли треба тренувати заново, і які опції можна міняти без нового train.

### 36.1. Головна логіка програми після всіх оновлень

1.36.1.1. Програма тепер не є просто CatBoost-ботом.

1.36.1.2. Поточна архітектура — це multi-model trading platform:

- MT5 data connector
- feature engineering
- CatBoost / tree stack
- sequence models
- xLSTM / TCN / PatchTST / TFT / Mamba-style blocks
- real Mamba-2 SSD WSL sidecar
- AI Exit
- regime detection
- RL risk
- portfolio optimization
- order-flow / tick AI
- scalper workspace
- Research Supervisor
- model registry
- Python / MT5 / M1 replay backtests

1.36.1.3. Головний принцип роботи: спочатку вибирай `Scenario`, а не окремі галочки.

1.36.1.4. `Scenario` автоматично виставляє:

- `Stack family`
- `Layer preset`
- активні AI layers
- `Sequence backend`
- `Foundation mode`
- `External runtime`
- router
- risk gate
- RL/regime/portfolio/order-flow/scalper параметри

### 36.2. Stack family

1.36.2.1. `current`

Старий простий baseline. Потрібен для контролю, чи нові AI справді додають edge.

1.36.2.2. `next_gen`

Старіший advanced stack з deep HUD, Mamba-style/GRU/xLSTM і XGBoost. Корисний як контрольний comparison.

1.36.2.3. `mamba_style`

Windows-friendly Mamba-style/Mamba-1 research-гілка. Це не real Mamba-2 SSD через WSL.

1.36.2.4. `xlstm_chronos_lab`

Головна практична Windows-friendly гілка: xLSTM, Chronos/Chronos-2, TCN, PatchTST, TFT, sentiment, regime, RL, portfolio, scalper.

1.36.2.5. `mamba2_ssd_lab`

Окрема гілка для реальної Mamba-2 SSD через WSL2/Linux. Має власні model versions, власні artifacts і не змішується з `xlstm_chronos_lab`.

### 36.3. Найважливіші сценарії

1.36.3.0. Експертний підсумок

Найвищий технологічний рівень має `mamba2_nexus_tick_intelligence`, але він є research flagship і потребує найжорсткішої перевірки. Найчистіший Mamba-2 кандидат для реальної перевірки — `mamba2_ssd_hybrid_systems`. Найкращий practical quant/SMC кандидат — `hybrid_quant_smc_lab`. Найкраща лабораторія пошуку неефективностей — `renaissance_lab`. Найкращий контрольний live-safe benchmark — `chronos_balanced` або `chronos2_balanced`.

Практично це означає: спочатку натренуй і протестуй `chronos_balanced` як контроль, потім `hybrid_quant_smc_lab`, потім `mamba2_ssd_hybrid_systems`, і лише після цього важкий `mamba2_nexus_tick_intelligence`. У live має йти не найскладніший сценарій, а той, який реально переміг на однакових датах по profit factor, drawdown, win rate і кількості угод.

1.36.3.1. `mamba2_nexus_tick_intelligence`

Найсильніший і найтехнологічніший Mamba-2 SSD tick/cross-market сценарій. Це флагман для research: tick/order-flow features -> Mamba-2 SSD -> xLSTM memory -> PatchTST/TFT/attention -> XGBoost director -> RL/Risk/Regime/AI Exit.

Склад:

- Tick forecasting: Mamba-2 SSD
- Regime memory: xLSTM / TiRex-style memory
- Cross-market reasoning: Transformer-style PatchTST/TFT
- Execution: RL Agent
- Risk: Bayesian Risk AI, Monte Carlo, Kelly + volatility sizing
- Anomaly: TCN/VAE-style temporal detector
- Multi-timeframe: H4 context, H1 bias, M15 setup, M5 execution, tick micro-timing

Використовувати тільки після перевірки WSL bridge і тільки з `Blend = 0.00` на першому train.

1.36.3.2. `mamba2_ssd_hybrid_systems`

Найчистіша Mamba-2 SSD hybrid архітектура для реальної перевірки:

Market Data -> Feature Extraction -> Mamba-2 SSD -> xLSTM memory -> Attention reasoning -> RL execution -> MT5.

1.36.3.3. `mamba2_ssd_ccd_lab`

Перший практичний Mamba-2 SSD сценарій для перевірки bridge і sidecar train. Найкращий старт, якщо не хочеш одразу важкий Nexus.

1.36.3.4. `mamba2_ssd_wsl_lab`

Базова автономна лабораторія для real Mamba-2 SSD через WSL.

1.36.3.5. `adaptive_ai_scalping_2026`

Сценарій скальпера: regime AI, setup AI, liquidity/FVG, tick speed, delta acceleration, spread/session filters, RL constraints.

1.36.3.6. `hybrid_quant_smc_lab`

Найкращий practical quant/SMC live candidate: SMC, статистика, цикли, order-flow, AI, RL, volatility modeling, portfolio optimization. Його треба напряму порівнювати з `mamba2_ssd_hybrid_systems`.

1.36.3.7. `renaissance_lab`

Найкраща anomaly/inefficiency лабораторія: пошук неефективностей і прихованих режимів через anomaly detection, robust statistics, HMM/GMM-style regimes, meta-labeling, ensemble confirmation.

1.36.3.8. `renaissance_mamba1_lab`

Renaissance-style сценарій з Mamba-style/Mamba-1 temporal layer.

1.36.3.9. `chronos_balanced`

Найкращий practical live-safe benchmark xLSTM + Chronos. Використовуй його як контрольну точку для Mamba-2 і Hybrid SMC.

1.36.3.10. `chronos2_balanced`

Найкращий Chronos-2 benchmark для чесного A/B тесту Chronos-2 проти Chronos-Bolt, Mamba-2 і Hybrid SMC.

1.36.3.11. `ai_scalper_lab`

Окремий AI Scalper Lab.

1.36.3.12. `orderflow_tick_ai_lab`

Order Flow / Tick AI для tick pressure, delta, imbalance, microstructure.

### 36.4. Layer-и, які тепер доступні

1.36.4.1. `Legacy Signal Pipeline`

Старий стабільний шлях сигналу. Корисний як fallback і контроль.

1.36.4.2. `Modular Feature Pipeline`

Новий feature-engineering конвеєр. Дає 50+ ознак і підтримує Calculation Selector.

1.36.4.3. `Triple Barrier`

Розмітка майбутнього руху через take-profit / stop-loss / time barrier.

1.36.4.4. `Meta-labeling`

Другий рівень, який вчиться відсіювати слабкі входи.

1.36.4.5. `Sample Weighting`

Вага прикладів у train. Допомагає не вчити модель однаково на всіх барах.

1.36.4.6. `Model Registry`

Зберігає статуси, метадані, artifacts, model versions і lineage.

1.36.4.7. `Sequence Models`

Головний перемикач temporal/deep частини.

1.36.4.8. `xLSTM Layer`

Пам'ять режиму, довші залежності, прихований стан ринку.

1.36.4.9. `TCN Layer`

Швидкий temporal block для локальних патернів, імпульсів, compression/expansion.

1.36.4.10. `PatchTST Layer`

Transformer-style layer для довших time-series patterns.

1.36.4.11. `TFT Layer`

Temporal Fusion Transformer-style layer для attention/variable-selection логіки.

1.36.4.12. `Order Flow / Tick AI`

Tick streams, delta, imbalance, tick acceleration, market book proxy.

1.36.4.13. `AI Scalper Layer`

Окремий scalper scoring: regime, setup, execution, risk, ensemble vote.

1.36.4.14. `GRU Layer`

Класичний recurrent layer. Зараз не головний, але корисний для comparison.

1.36.4.15. `Mamba Layer`

Windows-friendly Mamba-style layer. Не плутати з real Mamba-2 SSD WSL.

1.36.4.16. `XGBoost Stacker`

Stacker, який збирає outputs deep-моделей у сильніший фінальний score.

1.36.4.17. `Regime ML`

Навчений classifier режиму ринку.

1.36.4.18. `AI Exit`

Модель/шар, який блокує слабкі входи або допомагає вийти з позиції раніше.

1.36.4.19. `NLP Sentiment Service`

FinBERT/news sentiment. Додає sentiment direction, confidence і volatility impact.

1.36.4.20. `Unsupervised Regime`

GMM, HMM, Bayesian Switching, KMeans/HDBSCAN-style regime detection.

1.36.4.21. `RL Risk Service`

PPO/SAC/TD3/DreamerV3-style risk/execution directives. У practical режимі використовувати обережно.

1.36.4.22. `Portfolio Optimization`

Volatility parity / volatility target risk budgeting для multi-symbol або high-volatility control.

1.36.4.23. `Ensemble Layer`

CatBoost + XGBoost + RandomForest / tree ensemble blending.

1.36.4.24. `FinRL Layer`

RL policy score для research-порівнянь.

1.36.4.25. `ONNX Inference`

Reserve layer для швидкого portable inference.

### 36.5. Mamba-2 SSD WSL Bridge

1.36.5.1. Де знаходиться:

`Layers` -> `Mamba-2 SSD WSL Bridge`.

1.36.5.2. Основні поля:

- `Enable bridge` — дозволяє боту використовувати WSL Mamba-2 sidecar
- `Auto-start bridge` — може запускати bridge автоматично
- `Train sidecar` — під час train додатково тренує реальну Mamba-2 `.pt` модель
- `Blend` — вага Mamba-2 у фінальному sequence score
- `Distro` — наприклад `Ubuntu-24.04`
- `Venv` — наприклад `~/.venvs/mamba2_bot`
- `Port` — стандартно `8765`
- `One-click launch` — запускає Linux/bridge, перевіряє CUDA і робить smoke predict

1.36.5.3. `Blend = 0.00`

Mamba-2 sidecar може бути натренований, але не впливає на торговий сигнал.

1.36.5.4. `Blend = 0.05 / 0.10 / 0.15`

Mamba-2 починає м'яко впливати на signal score.

1.36.5.5. Зміна `Blend` не потребує нового train.

1.36.5.6. Новий train потрібен, якщо змінено symbol, timeframe, scenario, stack family, layer preset, sequence length або важливі feature/layer-и.

### 36.6. Training Workspace

1.36.6.1. Training тепер має:

- train start / end
- stack family
- device
- advanced router
- foundation mode
- external runtime
- strict risk gate
- epochs
- batch / GPU batch / CPU batch
- sequence length
- hidden size
- min samples
- deep timeframes
- AMP
- RL self-learning lab
- regime detection settings
- trained model registry
- model import/export

1.36.6.2. Offline training після data download:

Бот спочатку качає потрібні дані з MT5, а потім може працювати з локальним dataset/cache. Це потрібно, якщо ти хочеш після старту train відключити інтернет.

1.36.6.3. Training Monitor:

Показує етапи train, data download, компоненти, статуси, epochs і помилки.

1.36.6.4. Model Registry:

Зберігає всі trained/retrained versions, показує layers, scenario, metrics, artifacts, paths, status і дозволяє видаляти старі версії.

### 36.7. Model import/export

1.36.7.1. Export має переносити не один файл, а повний bundle:

- CatBoost
- sequence/deep artifacts
- Mamba-2 sidecar artifact
- tree ensemble
- AI Exit
- Regime/RL artifacts
- status JSON
- metadata
- training period
- layers/scenario/family

1.36.7.2. Import читає bundle і підставляє модель у `Training Workspace -> Trained Models`.

1.36.7.3. Після import треба зробити backtest на новому комп'ютері перед live.

### 36.8. Backtest engines

1.36.8.1. `custom_event`

Основний швидкий Python engine.

1.36.8.2. `vectorbt`

Швидкий vectorized research engine для грубого порівняння.

1.36.8.3. `backtrader`

Event-driven engine для альтернативного тесту.

1.36.8.4. `M1 replay`

Найважливіше оновлення execution: навіть якщо сигнал на M15, SL/TP/trailing/exit можуть перевірятися всередині свічки через M1.

1.36.8.5. `tick_replay`

Найреалістичніший напрямок, якщо є tick history.

1.36.8.6. Для серйозного рішення використовуй:

1. Python backtest
2. M1/tick replay
3. MT5 Strategy Tester
4. leaderboard comparison
5. Research Supervisor

### 36.9. Live automation

1.36.9.1. Додано автоматичне відновлення після короткого disconnect.

1.36.9.2. Додано Windows Startup launcher:

Програма може запускатись після старту Windows і відновлювати останній live session.

1.36.9.3. Важливо:

Перевіряй `last_live_symbols`, бо якщо там старий символ, автозапуск може відновити не той інструмент.

### 36.10. AI Exit Controls

1.36.10.1. AI Exit тепер має presets і runtime-пороги.

1.36.10.2. Що можна міняти без retrain:

- entry gate ON/OFF
- close management ON/OFF
- entry hold threshold
- close threshold
- force close threshold
- min profit ATR
- preset для порівняння

1.36.10.3. Що краще тренувати заново:

- horizon bars
- сценарій
- features
- layer preset
- AI Exit як окремий train artifact

1.36.10.4. Якщо backtest дає нуль угод, перше що перевіряти:

- AI Exit entry gate
- strict risk gate
- confidence threshold
- spread/session filters
- model lineage

### 36.11. Scalper Workspace

1.36.11.1. Scalper — це окремий інструмент, не просто LSTM.

1.36.11.2. Він аналізує:

- tick speed
- delta acceleration
- liquidity grab
- volatility compression
- session logic
- spread
- displacement
- FVG retest
- AI confidence
- RL constraints

1.36.11.3. Найкраще тестувати на:

- XAUUSD
- BTCUSD
- NAS100 / US100
- US500
- M1/M5 execution
- M15 context
- London/NY sessions

### 36.12. Regime Detection

1.36.12.1. Додано окремі regime scenarios:

- `regime_gmm_lab`
- `regime_bayesian_switching_lab`
- `regime_hmm_lab`
- `regime_hdbscan_lab`

1.36.12.2. Режими, які шукає система:

- trend
- mean reversion
- volatility expansion
- accumulation
- manipulation
- panic/news-like regime

1.36.12.3. Regime не відкриває угоди сам. Він дає context для signal/risk/AI Exit.

### 36.13. RL / FinRL

1.36.13.1. Підтримані напрямки:

- PPO
- SAC
- TD3
- DreamerV3-style research
- Stable-Baselines3
- Ray RLlib as future/service mode

1.36.13.2. RL може впливати на:

- risk fraction
- execution style
- skip trade
- reduce size
- partial close
- trailing / management decision

1.36.13.3. RL не треба ставити одразу в live без simulator, costs, slippage і walk-forward.

### 36.14. News / Sentiment

1.36.14.1. Додано FinBERT/news sentiment.

1.36.14.2. News ingest може читати recent finance/news feed і створювати:

- sentiment direction
- confidence
- volatility impact

1.36.14.3. Найкорисніше для:

- XAUUSD
- USDJPY
- indices
- BTCUSD
- macro/news-sensitive windows

### 36.15. Foundation models

1.36.15.1. Доступні foundation/runtime напрямки:

- TimesFM
- Chronos-Bolt
- Chronos-2
- Moirai
- Kronos
- TiRex/xLSTM
- FinCast/TSFM
- Sundial
- Time-MoE

1.36.15.2. `Foundation mode` вибирає, які foundation features потрапляють у stack.

1.36.15.3. Зміна foundation mode потребує нового train для чесного порівняння.

### 36.16. Calculation Selector

1.36.16.1. Це вікно вибору feature groups і окремих calculation inputs.

1.36.16.2. Там можна вмикати/вимикати групи:

- core market state
- returns
- volatility
- trend
- SMC / liquidity
- Gann/cycles
- microstructure
- AI scalper edge

1.36.16.3. Якщо змінюєш feature groups, для чесного результату тренуй нову model version.

### 36.17. Gann / Law of Vibration

1.36.17.1. Додано не весь MT5-індикатор, а тільки корисні feature-ідеї.

1.36.17.2. Використовуються:

- Gann/cycle-inspired features
- harmonic/cycle context
- Hurst / regime-like context
- optional research features

1.36.17.3. Не використано важкий chart-panel UI індикатора, бо це не дає edge для бота і може гальмувати.

### 36.18. Research Supervisor

1.36.18.1. Research Supervisor — окремий дослідник-наглядач.

1.36.18.2. Він збирає:

- leaderboard
- experiment registry
- model metadata
- backtest reports
- logs
- config
- scenarios
- hypotheses

1.36.18.3. Він створює:

- `assistant_context.md`
- `latest_report.json`
- `latest_codex_request.md`
- `latest_codex_response.md`
- experiment queue
- memory JSON

1.36.18.4. Він не змінює live автоматично. Він пропонує ідеї, а зміни проходять через user/Codex review.

### 36.19. Copyable text

1.36.19.1. Додано можливість копіювати тексти/заголовки/поля через виділення або Ctrl+C, де це можливо у Tkinter GUI.

1.36.19.2. Це корисно для передачі логів, параметрів і помилок у Codex.

### 36.20. GUI / UX

1.36.20.1. Додано:

- нову назву `AI Quant Platform`
- логотип
- desktop shortcut
- taskbar icon
- вкладку `Controls`
- вкладку `Scalper`
- вкладку `Researcher`
- scenario grouping
- scenario rating
- premium layer help
- Ukrainian Info structure
- ширші dropdowns
- auto-resizing panels
- lighter UI для меншого підвисання

### 36.21. Що можна міняти без нового train

1.36.21.1. Зазвичай можна міняти без retrain:

- `Blend`
- risk percent
- fixed/auto lot
- max daily trades
- max drawdown
- profit-lock trigger/giveback
- live market hours ON/OFF
- AI Exit runtime thresholds
- backtest deposit
- backtest dates для test period
- spread/slippage для симуляції
- bridge ON/OFF

### 36.22. Що потребує нового train

1.36.22.1. Новий train потрібен після зміни:

- symbol
- timeframe
- scenario
- stack family
- layer preset
- foundation mode
- sequence backend
- sequence length
- major AI layers
- feature groups
- train period
- AI Exit horizon
- real Mamba-2 sidecar architecture

### 36.23. Найбезпечніший порядок роботи

1.36.23.1. Вибери symbol.

1.36.23.2. Вибери timeframe.

1.36.23.3. Вибери `Scenario`.

1.36.23.4. Натисни `Apply scenario`.

1.36.23.5. Перевір `Stack family`, `Layer preset`, `Foundation mode`, `External runtime`.

1.36.23.6. Натренуй окрему model version.

1.36.23.7. Запусти Python backtest.

1.36.23.8. Запусти M1/tick replay або MT5 Strategy Tester.

1.36.23.9. Перевір leaderboard.

1.36.23.10. Запусти Research Supervisor.

1.36.23.11. Тільки після цього думай про live.

### 36.24. Рекомендовані перші маршрути

1.36.24.1. Якщо хочеш Mamba-2 SSD без зайвого ризику:

`mamba2_ssd_ccd_lab` -> train -> backtest -> Blend 0.00/0.05/0.10.

1.36.24.2. Якщо хочеш найсильнішу Mamba-2 архітектуру:

`mamba2_nexus_tick_intelligence` -> короткий train -> backtest -> walk-forward -> тільки потім small Blend.

1.36.24.3. Якщо хочеш practical live candidate:

`chronos_balanced` або `chronos_safe`.

1.36.24.4. Якщо хочеш scalping:

`adaptive_ai_scalping_2026` або `ai_scalper_lab`.

1.36.24.5. Якщо хочеш інституційний research:

`hybrid_quant_smc_lab` або `renaissance_lab`.

### 36.25. Поточне головне правило

1.36.25.1. Не змішуй model artifact від одного сценарію з іншим сценарієм без нового train.

1.36.25.2. Не вмикай важкі research-сценарії в live тільки тому, що вони мають високий рейтинг.

1.36.25.3. Рейтинг означає потенціал архітектури, а не гарантію прибутку.

1.36.25.4. Для live важливіше:

- стабільність по місяцях
- достатня кількість угод
- контроль drawdown
- реалістичний M1/tick/MT5 backtest
- правильний model lineage
- зрозуміла причина прибутку
## AI Top 5 Models у Training Workspace

### 1. Що це таке

`AI Top 5 Trained Models` — це окреме внутрішнє вікно на сторінці моделей, яке автоматично аналізує вже натреновані моделі та всі доступні backtest/MT5/backtrader/custom-event результати з `research/leaderboards/experiment_leaderboard.csv`.

Це не змінює live-торгівлю саме по собі. Вікно тільки показує рейтинг і дозволяє вручну застосувати вибрану модель через кнопку `Use selected Top model`.

### 2. Як AI-рейтинг вибирає топ

Рейтинг не дивиться тільки на максимальний прибуток. Він враховує:

- median win rate — головний показник якості входів;
- normalized monthly profit — прибуток, перерахований на один місяць, щоб чесно порівнювати тести різної довжини;
- median drawdown — наскільки боляче модель просідала;
- median profit factor — допоміжний фільтр якості, але не головний критерій;
- кількість угод — щоб не піднімати модель у топ через 1-2 випадкові трейди;
- частку позитивних і негативних прогонів;
- чи існує відповідна натренована модель у `models/catalog` або `models/versions`;
- чи готові основні артефакти моделі.

Поточна формула рейтингу: `win rate 34%`, `monthly profit 28%`, `drawdown 24%`, `profit factor 8%`, `trade depth 4%`, `artifact readiness 2%`. Тому модель із найбільшим PnL може не бути першою, якщо вона мала високу просадку, мало угод або слабкий win rate.

### 2.1. Нові дефолти безпечності

`AI Exit Layer` за замовчуванням вимкнений. Його треба вмикати тільки для окремого порівняльного backtest, бо він може різко зменшити кількість угод або повністю відфільтрувати входи, якщо exit-модель не підходить до поточної моделі.

`Apply scenario` і `Apply preset` також не вмикають `AI Exit Layer` автоматично. Якщо треба перевірити AI Exit, спочатку застосуй сценарій, потім вручну постав галочку `AI Exit Layer`, після цього зроби окремий backtest і порівняй з таким самим тестом без AI Exit.

`Mamba-2 Blend` за замовчуванням встановлений на `0.25`. Це помірний режим: Mamba-2 SSD вже впливає на сигнал, але не забирає повний контроль у CatBoost/ансамблю. Для експериментів можна тестувати `0.10`, `0.25`, `0.50`, але після зміни Blend треба натискати `Apply Blend` і повторювати backtest на однаковому періоді.

### 3. Поточний висновок за наявними тестами

На момент останньої перевірки найсильніші кандидати були такими:

1. `mamba_style / XAUUSD / M15 / mamba2` — головний фаворит для золота. Найбільше перевірок, багато позитивних прогонів, сильний median PF. Агресивні прогони з великим PnL треба використовувати тільки з risk cap.
2. `next_gen / BTCUSD / M15 / hybrid_quant_smc_lab` — найкращий BTC-кандидат. Високий win rate і profit factor на M1/backtrader replay, але потрібна додаткова forward-перевірка.
3. `mamba2_ssd_lab / XAUUSD / M15 / mamba2_ssd_wsl` — перспективна Mamba-2 SSD гілка. Усі наявні прогони позитивні, але історії поки менше, ніж у старої `mamba_style`.
4. `mamba_style / EURUSD / M15 / mamba2` — робоча EURUSD модель, але неоднорідна. Краще використовувати тільки з `risk 1%`, strict risk і MT5-перевіркою.
5. `xlstm_chronos_lab / XAUUSD / M15 / microservice_alpha` — корисний backup/benchmark, але не основний прибутковий кандидат.

`USDJPY` не піднятий у топ для live, бо хоча має один сильний MT5-прогін, інші тести показували великі мінуси.

### 4. Як користуватись

1. Відкрий вкладку `Training`.
2. У блоці `AI Top 5 Trained Models` натисни `Refresh AI Top 5`.
3. Подивись `AI score`, `best PnL`, `monthly`, `win`, `PF`, `DD`, `trades`, `risk` і текст `verdict`.
4. Натисни `Show selected Top explanation`, щоб побачити детальне пояснення.
5. Якщо хочеш застосувати модель до Backtest/Live controls, натисни `Use selected Top model`.
6. Після цього обов'язково зроби Python backtest, MT5 tester і dry-run перед реальним live.

### 5. Важливе правило

AI Top 5 — це помічник для вибору, а не автопілот. Він не гарантує прибуток і не має самостійно включати live. Найбезпечніша послідовність така:

`AI Top 5 -> Apply model -> Python backtest -> MT5 tester -> dry-run -> тільки потім live`.

## 1.37. TimesNet, DreamerV3 і MuZero-style roadmap

### 1.37.1. TimesNet Market AI

1.37.1.1. `TimesNet Layer` — це новий selectable layer у вкладці `Layers`.

1.37.1.2. Його задача — шукати multi-period patterns: повторювані цикли, імпульси, volatility compression/expansion і regime shifts.

1.37.1.3. У боті він працює як легкий `TorchTimesNetClassifier` усередині `multi_arch_stack`.

1.37.1.4. Після тренування в `HUD` з'являється окрема колонка `timesnet`, де видно його поточний probability-внесок.

1.37.1.5. Найкращий сценарій для перевірки: `timesnet_market_ai_lab`.

1.37.1.6. Рекомендований стек:

- `Stack family`: `xlstm_chronos_lab`
- `Scenario`: `timesnet_market_ai_lab`
- `Layer preset`: `timesnet_market_ai`
- `Sequence backend`: `multi_arch_stack`
- `Sequence architectures`: `slstm`, `timesnet`, `patchtst`, `tft`
- `Foundation mode`: `chronos_only`
- `Risk gate`: `Strict ON`

1.37.1.7. Якщо вмикаєш або вимикаєш `TimesNet Layer`, треба тренувати нову model version. Це змінює deep-stack архітектуру і feature/probability простір.

### 1.37.2. DreamerV3 World Model Lab

1.37.2.1. `dreamerv3_world_model_lab` доданий як research-only сценарій.

1.37.2.2. Ідея DreamerV3 — агент будує latent world model, тобто внутрішню симуляцію ринку, і вчиться приймати рішення не тільки на історії, а й на уявних сценаріях.

1.37.2.3. У поточній desktop-збірці це не production live executor. Без окремого Ray RLlib/Dreamer service bridge він має вважатися guarded/fallback research.

1.37.2.4. Використовувати тільки для backtest/research:

- довгі datasets;
- реалістичні commission/slippage;
- strict risk;
- M1/tick replay;
- порівняння через leaderboard.

### 1.37.3. MuZero Roadmap Lab

1.37.3.1. `muzero_roadmap_lab` доданий як roadmap-disabled scenario.

1.37.3.2. MuZero-style підхід потребує трьох окремих систем: dynamics model, reward model і policy/planning loop.

1.37.3.3. У боті цей сценарій поки не робить реальний MuZero planning. Він чесно залишений як майбутній напрямок, щоб не створити фальшиве відчуття готового SOTA-модуля.

1.37.3.4. Для реального MuZero-style trading у майбутньому треба:

- окремий market simulator;
- planner service;
- offline RL dataset;
- жорсткі risk constraints;
- walk-forward proof;
- повна заборона live без human approval.

### 1.37.4. Практичний порядок тестування

1.37.4.1. Спочатку перевір `timesnet_market_ai_lab`.

1.37.4.2. Порівняй його проти `patchtst_tft_live`, `chronos_balanced` і `hybrid_quant_smc_lab` на тих самих датах.

1.37.4.3. DreamerV3 і MuZero не став у live, доки вони не мають окремого сервісу, simulator proof і стабільних walk-forward результатів.

## 1.38. Scenario як головний механізм

1.38.1. У новій логіці `Scenario` є головним перемикачем бота. Це не просто назва стратегії, а повний рецепт системи.

1.38.2. Коли ти вибираєш Scenario у вкладці `Layers` або `Controls`, програма автоматично виставляє:

- `Stack family`;
- `Layer preset`;
- усі основні layer toggles;
- `Foundation mode`;
- `Sequence backend`;
- `Advanced router`;
- `External runtime`;
- Mamba-2 WSL bridge, якщо сценарій належить до `mamba2_ssd_lab`;
- RL/FinRL runtime і алгоритми;
- Regime detection method/states;
- Scalper/AI Exit/Portfolio/Ensemble-related параметри, якщо вони входять у сценарій.

1.38.3. Якщо після вибору Scenario ти вручну змінюєш `Stack family`, `Layer preset`, `Foundation mode`, `Sequence backend`, `Router` або `Runtime`, це вже manual override. Такий override дозволений для експериментів, але для чесного порівняння краще натиснути `Re-apply scenario` і повернути чистий рецепт.

1.38.4. При старті програми Scenario також має пріоритет. Якщо у `config.json` залишилися старі ручні значення, але вибраний валідний Scenario, програма нормалізує config під цей Scenario.

1.38.5. Якщо Scenario не належить до `mamba2_ssd_lab`, програма вимикає Mamba-2 WSL bridge/sidecar, щоб старий Mamba-стан не “прилипав” до Chronos, Hybrid Quant, Scalper або інших не-WSL сценаріїв.

1.38.6. Найпростіший порядок роботи:

- вибери символ;
- вибери Scenario;
- дочекайся, поки автоматично зміняться stack/preset/foundation/backend/router/runtime;
- тренуй окрему model version;
- роби backtest;
- тільки після цього dry-run/live.

## 1.39. Оновлення останніх днів: нові функції, опції і правила роботи

Цей розділ фіксує найсвіжіші зміни, щоб після кількох днів доробок було зрозуміло, що саме додалось і як цим користуватись.

### 1.39.1. Scenario тепер є головним механізмом

1.39.1.1. Головне правило: спочатку вибирай `Scenario`, а вже потім дивись на `Stack family`, `Layer preset`, `Foundation mode`, `Sequence backend`, `Advanced router`, `External runtime` і окремі layer-и.

1.39.1.2. Scenario тепер має виставляти весь рецепт системи:

- сімейство стеку;
- preset шарів;
- foundation/runtime;
- sequence backend;
- router;
- Mamba-2 WSL bridge, якщо scenario належить до Mamba-2 SSD;
- RL/regime/scalper/portfolio/AI Exit параметри, якщо вони входять у сценарій.

1.39.1.3. Якщо після вибору Scenario вручну змінити stack, preset, backend або runtime, це вже manual override. Для експериментів це дозволено, але для чесного backtest краще знову натиснути `Apply scenario`, щоб повернути чистий рецепт.

### 1.39.2. Вибір trained model тепер має завантажувати модель для live/backtest

1.39.2.1. У `Training -> Trained Models` вибір моделі тепер має застосовувати не тільки назву family, а й практичні параметри моделі:

- symbol;
- timeframe;
- stack family;
- scenario;
- foundation mode;
- router;
- runtime;
- layer/preset state;
- model status і шлях до артефактів.

1.39.2.2. Якщо вибраний рядок є archived `model version`, програма має активувати саме цю версію через `version_status.json`, а не просто взяти останню активну модель з тієї самої family.

1.39.2.3. Перед live/backtest перевіряй у правому блоці `Trained Model`:

- `Status`;
- `Stack ready`;
- `CatBoost: present`;
- `Deep/director: present` або `trained@cuda`;
- `Scenario`;
- `Foundation mode`;
- `Status file`.

1.39.2.4. Якщо `CatBoost` або основний director/artifact відсутній, модель не можна вважати готовою для реальної торгівлі, навіть якщо вона показується у списку.

### 1.39.3. AI Top 5 тепер застосовує модель точніше

1.39.3.1. `AI Top 5 Trained Models` тепер не просто показує красивий рейтинг. Кнопка `Use selected Top model` спочатку шукає найкращий backtest-manifest для цієї моделі.

1.39.3.2. Якщо manifest має повний snapshot, програма відновлює саме ті налаштування, з якими був отриманий результат:

- модель;
- scenario;
- stack family;
- layer preset;
- layer toggles;
- feature selection;
- risk/deposit/lot/confidence;
- dates;
- Mamba-2 bridge/blend;
- AI Exit/scalper/RL/regime параметри.

1.39.3.3. Якщо старий backtest не має snapshot, програма робить fallback: застосовує trained model record і доступні параметри з leaderboard/registry. Старі результати можуть відновлюватися не на 100%, бо тоді ще не зберігався повний config snapshot.

### 1.39.4. Leaderboard: повне відновлення backtest run

1.39.4.1. У `Leaderboard` кнопка `Load full selected run` призначена для того, щоб завантажити всі налаштування вибраного backtest.

1.39.4.2. Для нових backtest-ів програма зберігає:

- `config_snapshot`;
- `model_status_snapshot`;
- selected scenario/preset/stack/layers;
- feature selection;
- risk/deposit/lot/confidence;
- active model version;
- шлях до `version_status.json`, якщо backtest робився на конкретній archived model version.

1.39.4.3. Це потрібно для чесного порівняння: можна вибрати старий результат у leaderboard, натиснути `Load full selected run`, і програма має повернутися максимально близько до стану, в якому був зроблений той backtest.

1.39.4.4. Важливо: для старих backtest-ів, які були зроблені до появи `config_snapshot`, відновлення буде частковим. Для повної відтворюваності треба робити нові backtest-и після цього оновлення.

### 1.39.5. Leaderboard тепер ховає нульові backtest-и

1.39.5.1. У головній таблиці `Leaderboard` нульові прогони більше не мають засмічувати список.

1.39.5.2. Приховуються backtest-и, якщо:

- `Win Rate = 0`;
- або кількість угод дорівнює `0`;
- або результат очевидно не є корисним для рейтингу.

1.39.5.3. Приховані нульові прогони не видаляються. Вони доступні через окрему кнопку `Hidden zero tests`.

1.39.5.4. Це зроблено, щоб рейтинг і leaderboard не плутали робочі моделі з тестами, де модель не мала жодного реального входу.

### 1.39.6. Backtest manifest тепер зберігає lineage моделі

1.39.6.1. Кожен новий backtest manifest тепер має зберігати не тільки цифри результату, а й контекст:

- яка модель була активна;
- з якої model version вона взята;
- який scenario був застосований;
- які layers і feature groups були активні;
- які risk/backtest параметри стояли.

1.39.6.2. Це вирішує проблему “який саме робот дав цей результат?”. Тепер нові результати мають бути прив'язані до конкретної конфігурації.

1.39.6.3. Якщо backtest показує хороший результат, правильна дія така:

1. Вибери цей рядок у `Leaderboard`.
2. Натисни `Load full selected run`.
3. Перевір, що модель і scenario підставились.
4. Повтори Python backtest.
5. Повтори MT5 backtest.
6. Тільки після цього думай про dry-run/live.

### 1.39.7. Mamba-2 SSD: що означає bridge/blend/runtime

1.39.7.1. Для сценаріїв `mamba2_ssd_lab`, `mamba2_ssd_wsl_lab`, `mamba2_ssd_ccd_lab`, `mamba2_ssd_hybrid_systems`, `mamba2_nexus_tick_intelligence` і подібних реальна Mamba-2 SSD має працювати через WSL2/Linux bridge.

1.39.7.2. У `Layers -> Mamba-2 SSD WSL Bridge` важливі поля:

- `Enable bridge use` — дозволяє використовувати Mamba-2 bridge;
- `Auto-start bridge` — програма сама пробує запустити Ubuntu/bridge;
- `Train sidecar on stack training` — під час навчання тренується Mamba-2 sidecar artifact;
- `Runtime: Mamba-2 WSL (ON)` — bridge активний і доступний;
- `Smoke predict` — швидка перевірка, що bridge реально відповідає;
- `Blend` — скільки Mamba-2 SSD впливає на фінальний signal score;
- `Apply Blend` — застосовує нове значення Blend.

1.39.7.3. `Blend = 0.00` означає, що sidecar може бути натренований, але не впливає на сигнал.

1.39.7.4. `Blend = 0.25` — безпечний дефолт: Mamba-2 вже допомагає, але не забирає повний контроль у CatBoost/ансамблю.

1.39.7.5. `Blend = 0.80` — агресивний режим. Його треба тестувати тільки окремо, бо Mamba-2 дуже сильно впливатиме на сигнал. Після зміни Blend не треба перенавчати модель, але треба натиснути `Apply Blend` і повторити backtest.

### 1.39.8. Auto Trainer і offline data

1.39.8.1. `Auto Trainer` створений для автоматичної черги навчання: Training 1, Training 2, Training 3 і так далі. Його можна запускати і вночі, і вдень, коли тебе немає біля комп'ютера.

1.39.8.2. Правильна логіка така: перший етап завантажує історію з MT5 і створює offline snapshot/source manifest. Наступні тренування в цій черзі мають брати ті самі дані з manifest, навіть якщо інтернет тимчасово відключений.

1.39.8.3. Це потрібно, щоб залишити комп'ютер без нагляду: бот один раз підтягнув історію, а потім тренував кілька моделей без постійного доступу до MT5/інтернету.

1.39.8.4. Історичні OHLCV-діапазони тепер використовують локальний Parquet-cache за замовчуванням. Якщо перший backtest або train вже завантажив потрібний період, повторний backtest/train по цьому самому або меншому діапазону має брати дані локально, без повторного запиту до MT5.

1.39.8.5. Якщо `Auto Trainer failed: Cannot fetch rates`, це означає, що на старті черги програма не отримала історію від MT5 і ще не мала локального cache/manifest для цього періоду. Треба:

- перевірити, що MT5 підключений;
- вибрати правильний symbol з Market Watch;
- переконатися, що історія по цьому symbol/timeframe доступна;
- запустити чергу ще раз, щоб був створений offline source manifest.

### 1.39.9. Training Monitor: stop/resume/continue

1.39.9.1. `Training Monitor` показує поточний train-stage: dataset, CatBoost, Tree Ensemble, Deep Director, Mamba-2 sidecar та інші компоненти.

1.39.9.2. Кнопка `Stop training` має зупиняти поточний процес без ручного пошуку процесів у Windows.

1.39.9.3. `Resume / continue` запускає продовження з manifest/checkpoint, якщо такий checkpoint доступний. Якщо checkpoint для конкретного deep-компонента не збережений, програма може повторити цей stage, але не повинна заново качати всю історію, якщо є offline manifest.

1.39.9.4. Після аварійної зупинки завжди перевіряй:

- чи є `source manifest`;
- чи є `training report`;
- чи модель має `status = trained` або `trained_with_warnings`;
- чи присутні артефакти `CatBoost`, `Tree Ensemble`, `Deep/director`, `Mamba-2 sidecar`.

### 1.39.10. Верхній інформаційний блок

1.39.10.1. Верхній status/process блок показує, чим зараз зайнята програма.

1.39.10.2. Там має бути видно:

- активний процес;
- активна модель;
- symbol/timeframe;
- scenario/family;
- чи йде training/backtest/live;
- чи програма зайнята і чому backtest може бути заблокований.

1.39.10.3. Якщо backtest не запускається з повідомленням, що програма зайнята, спочатку перевір цей блок і `Training Monitor`. Можливо, висить train/resume/MT5 tester process.

### 1.39.11. Backtest і валюта депозиту

1.39.11.1. Поле `Initial deposit` у програмі задає число депозиту для backtest.

1.39.11.2. Валюта депозиту для MT5 Strategy Tester береться з налаштувань MT5/рахунку. Якщо в MT5 рахунок у EUR, то `500` означає `500 EUR`; якщо рахунок у USD, то `500` означає `500 USD`.

1.39.11.3. Програма не повинна жорстко прив'язувати backtest до EUR. Вона має використовувати валюту, яку бачить MT5.

### 1.39.12. Історія MT5 і помилка empty OHLC dataset

1.39.12.1. Якщо backtest показує `Received empty OHLC dataset`, це означає, що Python/MT5 API не отримав бари за вибраний період.

1.39.12.2. Найчастіші причини:

- symbol у програмі не точно збігається з broker symbol у MT5;
- symbol не вибраний у MT5 Market Watch;
- історія ще не підвантажена для цього timeframe;
- період у програмі виходить за межі доступної історії;
- MT5 відкритий, але API ще не віддав дані.

1.39.12.3. Бажаний процес: програма має сама робити запит до MT5 і підтягувати історію. Якщо брокер віддає історію тільки після ручного відкриття History Center/Chart, треба один раз ініціалізувати symbol/timeframe у MT5, після чого бот зможе працювати з кешем.

### 1.39.13. Коли треба тренувати нову модель

1.39.13.1. Нову model version треба тренувати, якщо змінилось:

- Scenario;
- Stack family;
- Layer preset;
- Foundation mode;
- Sequence backend;
- feature groups у Calculation/Feature Selector;
- основні deep layers: xLSTM, TCN, PatchTST, TFT, TimesNet, Mamba, Mamba-2 SSD sidecar;
- AI Exit як train artifact;
- regime/RL/scalper/order-flow layers.

1.39.13.2. Не обов'язково тренувати нову модель, якщо ти змінив тільки runtime-параметр, який не міняє training dataset:

- `Blend`;
- risk percent;
- initial deposit;
- max drawdown/profit-lock;
- live market hours;
- daily trade cap;
- backtest dates.

1.39.13.3. Але після таких змін все одно треба повторити backtest, бо результат може змінитися.

### 1.39.14. Практичний порядок після будь-якої зміни

1.39.14.1. Якщо змінив Scenario або модель:

1. Натисни `Apply scenario`.
2. Перевір `Trained Model`.
3. Якщо моделі під цей scenario немає — натренуй нову version.
4. Запусти Python backtest.
5. Запусти MT5 backtest.
6. Подивись `Leaderboard`.
7. Якщо результат хороший — збережи/застосуй через `Load full selected run`.
8. Тільки потім переходь до dry-run/live.

1.39.14.2. Якщо змінив тільки risk/deposit/blend:

1. Натисни відповідну кнопку застосування, наприклад `Apply Blend`.
2. Повтори backtest на тому самому періоді.
3. Порівняй win rate, monthly profit, drawdown, trades і profit factor.
4. Не роби висновок по одному прогону.

### 1.39.15. Новий сценарій: `renaissance_mamba_style`

1.39.15.1. `renaissance_mamba_style` — це Renaissance-style лабораторія пошуку неефективностей, але з реальною Mamba-2 SSD через WSL bridge.

1.39.15.2. Основна ідея:

1. Hidden regimes/anomaly detection шукають моменти, де ринок поводиться нетипово.
2. Robust z-score/HMM-style логіка відсікає шум і фази без edge.
3. Order-flow context додає microstructure-підказки.
4. TCN ловить короткі локальні імпульси.
5. Реальна Mamba-2 SSD читає довші послідовності станів як швидкий state-space brain.
6. XGBoost/meta-labeling підтверджують, чи варто пропускати сигнал.
7. Strict risk і portfolio-aware control обмежують агресивність.

1.39.15.3. Що сценарій виставляє автоматично:

1. `Stack family`: `mamba2_ssd_lab`.
2. `Layer preset`: `renaissance_mamba_style`.
3. `External runtime`: `mamba2_ssd_wsl`.
4. `Sequence backend`: `multi_arch_stack`.
5. `Router`: `volatility_balance`.
6. `Foundation mode`: `disabled`, щоб не змішувати перший тест із Chronos/TimesFM.
7. `xLSTM`, `TCN`, `Mamba-style`, `Order Flow / Tick AI`, `Regime ML`, `Unsupervised Regime`, `RL Risk`, `Portfolio Optimization`, `Ensemble`, `XGBoost Stacker`, `Model Registry`.
8. `AI Exit`: OFF за замовчуванням, щоб не різати всі угоди на першому тесті.
9. `Mamba-2 WSL bridge`: auto-start/train sidecar ON.

1.39.15.4. Як тренувати:

1. У вкладці `Layers` вибери групу `Renaissance / Anomaly`.
2. Вибери `renaissance_mamba_style`.
3. Натисни `Apply scenario`.
4. Перевір, що в badge/summary видно `Family: Mamba-2 SSD` і `Runtime: Mamba-2 WSL`.
5. У Mamba-2 bridge натисни `One-click launch` або `Check bridge`.
6. У `Training` тренуй тільки нову model version.
7. Після тренування порівняй з `renaissance_lab`, `renaissance_mamba1_lab` і `mamba2_ssd_hybrid_systems` на однакових датах.

1.39.15.5. Коли не використовувати:

1. Якщо WSL bridge не READY.
2. Якщо model status не показує реальну sidecar/deep модель.
3. Якщо потрібен найпростіший live-safe benchmark — тоді краще `chronos_balanced`.
4. Якщо backtest має мало угод, високий drawdown або нестабільність по місяцях.

### 1.39.16. Annualized Sharpe Ratio у Backtest

1.39.16.1. `Sharpe` показує, скільки прибутку стратегія дає відносно своєї волатильності. Це не заміна `Net PnL`, `Win rate` або `Drawdown`, а додатковий фільтр якості equity curve.

1.39.16.2. У вкладці `Backtest` є колонка `Sharpe`:

1. Зелений фон — `Sharpe >= 1.00`, нормальна/сильна якість risk-adjusted return.
2. Жовтий фон — `0.50 <= Sharpe < 1.00`, середня якість, треба дивитися drawdown і кількість угод.
3. Червоний фон — `Sharpe < 0.50`, замало даних або нульова волатильність; для live такий результат небезпечний.

1.39.16.3. Метод рахує `Annualized Sharpe`, тобто приводить результат до року. Якщо equity curve має timestamps, програма бере реальний median interval між точками. Якщо timestamps немає, використовується timeframe: наприклад `M15`, `H1`, `D1`.

1.39.16.4. У деталях рядка показується фінальний `Sharpe` разом із `total return`, щоб було видно не тільки якість ризику, але й загальний прибуток за тест.

### 1.39.17. Сценарій `meta_label_guardian_lab`: De Prado Meta-Label Guardian

1.39.17.1. `De Prado Meta-Label Guardian` — це сценарій, названий на честь Marcos Lopez de Prado. Його ідея: не змушувати одну модель одразу вгадувати все, а розділити систему на два рівні.

1.39.17.2. `Trader A` — це primary strategy. Вона відповідає тільки за напрямок:

1. `BUY`, якщо базова стратегія бачить перевагу вгору.
2. `SELL`, якщо базова стратегія бачить перевагу вниз.
3. `NO TRADE`, якщо первинного edge немає.

1.39.17.3. `Trader B` — це meta-label model. Вона не питає “куди піде ціна?”. Вона питає: “чи варто фінансувати цей конкретний сигнал Trader A зараз?”.

1.39.17.4. Як бот навчає Trader B:

1. `primary_signal` створює кандидат BUY/SELL.
2. `Triple Barrier` перевіряє історично, що сталося після сигналу: TP, SL або time-limit.
3. Якщо сигнал досяг позитивного результату — `meta_label = 1`.
4. Якщо сигнал був слабкий, вдарив SL або не дав edge — `meta_label = 0`.
5. CatBoost/XGBoost/sequence context вчаться передбачати саме `meta_label`.
6. У live/backtest угода проходить тільки якщо probability Trader B вище порога.

1.39.17.5. Що автоматично вмикає `meta_label_guardian_lab`:

1. `Triple Barrier Labeling = ON`.
2. `Meta-labeling = ON`.
3. `Sample Weighting = ON`.
4. `Feature Pipeline = ON`.
5. `calendar/session/volatility/order-flow/regime context`.
6. `xLSTM + TCN` як контекстні sequence layers.
7. `XGBoost Stacker` і `Ensemble` для підтвердження.
8. `AI Exit = OFF` за замовчуванням, бо Trader B вже є головним фільтром входу.

1.39.17.6. Практичні налаштування:

1. `ml_probability_threshold = 0.64` — обережний стартовий поріг Trader B.
2. Якщо угод занадто мало, тестуй `0.60-0.62`.
3. Якщо угод багато, але drawdown високий, тестуй `0.66-0.70`.
4. `entry_confidence_threshold = 0.22` — додатковий фільтр сили моделі.
5. `ATR SL = 1.40`, `TP = 2.05` — збалансований triple-barrier/risk профіль.

1.39.17.7. Як користуватись:

1. Відкрий `Layers`.
2. У групі сценаріїв вибери `Meta-Labeling / Risk`.
3. Вибери `meta_label_guardian_lab`.
4. Натисни `Apply scenario`.
5. Натренуй нову model version. Старі моделі не підходять, якщо вони не були треновані з цим scenario/layers.
6. Запусти Python backtest на одному періоді.
7. Запусти MT5 backtest на тому самому періоді.
8. Порівняй `trades`, `win rate`, `net pnl`, `drawdown`, `profit factor`, `Sharpe`.

1.39.17.8. Коли сценарій особливо корисний:

1. Коли primary strategy дає багато сигналів, але частина з них шумова.
2. Коли треба відсікти п'ятницю/вечір/низьку волатильність/поганий режим/широкий spread.
3. Коли хочеш підняти якість угод, а не просто кількість входів.
4. Коли AI Exit ріже занадто багато, і потрібен чистіший фільтр саме перед входом.

1.39.17.9. Коли не використовувати:

1. Якщо primary strategy майже не дає сигналів.
2. Якщо training dataset дуже малий.
3. Якщо backtest показує 0-2 угоди за місяць — це означає, що поріг завеликий або даних/сигналів мало.
4. Якщо змінив feature groups, scenario або foundation mode — тренуй нову модель, інакше порівняння буде нечистим.

### 1.39.18. Номери моделей і Auto Trainer Batch 1/2

1.39.18.1. Кожна trained model version тепер має власний стабільний номер:

1. `M####` і так далі.
2. Номер зберігається у `version_status.json` або active `*_stack_status.json`.
3. У `Training Workspace -> Trained Models` є окрема колонка `Model Id`.
4. Старі моделі автоматично отримують номер при відкритті каталогу.
5. Нова модель, яка зараз тренується, отримає номер у момент збереження model version.
6. Active-модель, створена з archived version, отримує той самий номер, щоб було зрозуміло, яку саме версію ти активував.

1.39.18.2. Для чого це потрібно:

2. Легше переносити модель на інший комп'ютер.
3. Легше розуміти, яку модель ти вибрав для live/backtest.
4. Легше не переплутати активну модель і archived model version.

1.39.18.3. Auto Trainer розділений на два блоки:

1. `Global Training Parameters` — те, що спільне для всієї автоматичної черги: symbol, timeframe, training dates, bars, epochs, batch, GPU batch, sequence length, device.
2. `Per-Training Variable Steps` — те, що змінюється від тренування до тренування: scenario і додаткові layers.
3. При виборі batch preset програма сама виставляє рекомендовані `timeframe`, `bars`, `training dates`, `epochs`, `batch`, `GPU/CPU batch`, `sequence length`, `min samples`, `device`, `AMP` і `deep timeframes`.
4. Тобі не треба вручну підбирати ці параметри перед кожним batch. Обери тільки один символ і натисни `Start auto queue`.

1.39.18.4. Символ не зашитий у batch. Перед запуском обери один символ:

1. `BTCUSD`.
2. `XAUUSD`.
3. `EURUSD`.

Після цього один і той самий batch можна запускати на будь-якому з цих символів.

1.39.18.5. Два базові пресети, які вже додані:

1. `Batch 1: Top 5 auto`.
2. `Batch 2: next Top 5`.

1.39.18.6. `Batch 1: Top 5 auto`:

1. `mamba2_nexus_tick_intelligence` — highest-tech Mamba-2/tick/order-flow intelligence.
2. `mamba2_ssd_hybrid_systems` — Mamba-2 SSD + xLSTM memory + attention/RL concept.
3. `renaissance_mamba_style` — Renaissance-style anomaly/regime/cycle research з Mamba-2 SSD.
4. `mamba2_ssd_ccd_lab` — control candidate для Mamba-2 SSD dedicated branch.
5. `meta_label_guardian_lab` — De Prado Meta-Label Guardian, тобто фільтр “Trader B”.

1.39.18.7. `Batch 2: next Top 5`:

1. `hybrid_quant_smc_lab` — SMC + quant + AI + regime/order-flow логіка.
2. `adaptive_ai_scalping_2026` — AI scalper concept: regime, liquidity, volatility, RL-risk.
3. `chronos_balanced` — стабільний Chronos/xLSTM benchmark.
4. `timesnet_market_ai_lab` — TimesNet/PatchTST/TFT market AI branch.
5. `patchtst_tft_live` — Transformer time-series comparison branch.

1.39.18.8. Додаткові 5 пресетів для наступних автоматичних проходів:

1. `Batch 3: De Prado + Renaissance Pro` — `meta_label_guardian_lab`, `renaissance_lab`, `renaissance_mamba_style`, `hybrid_quant_smc_lab`, `mamba2_ssd_hybrid_systems`. Це підсилений набір для meta-labeling, anomaly search, Renaissance-style edge, SMC/quant логіки і реальної Mamba-2 SSD hybrid перевірки. Старі `regime_bayesian_switching_lab` та `institutional_feature_edge_lab` залишаються доступними окремо, але більше не займають місце в Batch 3.
2. `Batch 4: Mamba-2 SSD frontier` — `mamba2_ssd_state_space_rl`, `mamba2_ssd_world_models`, `mamba2_ssd_multi_agent`, `mamba2_ssd_wsl_lab`, `mamba2_ssd_ccd_lab`. Це набір для реальної Mamba-2 SSD, state-space/RL/world-model і multi-agent гіпотез.
3. `Batch 5: Scalper + Order Flow` — `adaptive_ai_scalping_2026`, `ai_scalper_lab`, `orderflow_tick_ai_lab`, `chronos2_scalper_context`, `hybrid_quant_smc_lab`. Це набір для tick/order-flow/scalping/SMC перевірок.
4. `Batch 6: RL + Regime lab` — `rl_ppo_sb3_lab`, `rl_sac_sb3_lab`, `rl_td3_sb3_lab`, `dreamerv3_world_model_lab`, `regime_hmm_lab`. Це набір для reinforcement learning і визначення режимів.
5. `Batch 7: Foundation spectrum` — `chronos2_balanced`, `chronosx_covariate_lab`, `fincast_finance_lab`, `moirai_moe_prob_lab`, `tirex_xlstm_lab`. Це фінальний coverage-набір, щоб мати ширший спектр foundation/time-series моделей.

1.39.18.9. Як тренувати 10 основних моделей на 3 символах:

1. Вибери `BTCUSD`.
2. У `Auto Trainer` натисни `Batch 1: Top 5 auto`, потім `Start auto queue`.
3. Наступного разу для `BTCUSD` натисни `Batch 2: next Top 5`, потім `Start auto queue`.
4. Повтори ті самі два проходи для `XAUUSD`.
5. Повтори ті самі два проходи для `EURUSD`.
6. Після кожного проходу відкрий `Trained Models` і перевір нові `Model Id`.
7. Потім порівнюй їх через однакові backtest dates, risk, deposit, spread/session filters і Sharpe.

1.39.18.10. Як добрати весь спектр моделей:

1. Після перших 10 моделей для символу запускай `Batch 3`.
2. Якщо хочеш глибше перевіряти Mamba-2 SSD — запускай `Batch 4`.
3. Якщо хочеш скальпінг/мікроструктуру — запускай `Batch 5`.
4. Якщо хочеш RL/regime експерименти — запускай `Batch 6`.
5. Якщо хочеш повне покриття foundation/time-series моделей — запускай `Batch 7`.
6. Не запускай усі batch-и на live без backtest. Спочатку train -> frozen backtest -> comparison -> тільки тоді live small risk.

1.39.18.11. Важливо для автоматичного тренування:

1. Перший крок завантажує MT5-дані і створює offline snapshot/manifest.
2. Наступні кроки переюзять той самий локальний snapshot.
3. Якщо після `Offline Snapshot Ready` ненадовго зникне інтернет, наступні тренування не повинні зупинитися через відсутність MT5-даних.
4. Якщо один крок batch дає помилку, Auto Trainer більше не зупиняє всю чергу. Він позначає конкретне `Training N` як `error`, записує причину і переходить до наступного кроку.
5. Якщо треба зупинити безпечно — використовуй `Stop after current`.
6. Якщо процес завис — використовуй `Force stop current training`, але потім краще перевірити Training Monitor і status JSON.
7. У фінальному status-повідомленні Auto Trainer показує `completed`, `failed` і `planned`, щоб було видно, скільки кроків реально пройшло.
8. У status JSON моделей з Auto Trainer є маркери `offline_manifest_locked`, `offline_manifest_reused`, `night_trainer_shared_source_manifest_path` і `data_fetch_policy`. Назва поля `night_trainer_shared_source_manifest_path` залишена для сумісності зі старими версіями.
9. Якщо `offline_manifest_reused = true`, ця модель тренувалась з першого локального snapshot і не робила повторний fetch історії з MT5.
1.40. Precision / Sniper сценарії для Win rate 80-92%

1.40.1. Навіщо вони додані

Precision / Sniper сценарії створені не для того, щоб гнати максимальну кількість угод, а щоб перевіряти high-conviction режим:

- `precision_balanced_80_lab` — перший практичний режим. Ціль: Win rate 80%+, Profit Factor > 1.8, позитивний monthly PnL, MaxDD бажано до 8%.
- `precision_sniper_85_lab` — суворіший режим. Ціль: Win rate 85%+, менше угод, MaxDD бажано до 6%.
- `precision_ultra_92_lab` — research-only режим. Ціль: 90-92% win rate, але приймати його можна тільки якщо не зникли угоди, прибуток і expectancy.

1.40.2. Що вони автоматично вмикають

При виборі Scenario програма автоматично виставляє:

- `Stack family`: `mamba2_ssd_lab`
- `External runtime`: `mamba2_ssd_wsl`
- Mamba-2 WSL bridge auto-start
- xLSTM + TCN + XGBoost director
- regime filter
- order-flow/tick proxy
- strict risk gate
- AI Exit preset відповідного рівня
- M1 replay як рекомендований backtest mode через Control Preset

1.40.3. Як включити

Варіант А, найпростіший:

1. Відкрий вкладку `Controls`.
2. У полі `Best Control Presets` вибери `precision_balanced_80`, `precision_sniper_85` або `precision_ultra_92`.
3. Натисни `Apply control preset`.
4. Перевір зверху або в `Layers`, що показує `Family: Mamba-2 SSD`, `Runtime: Mamba-2 WSL (ON)`.

Варіант Б, через сценарії:

1. Відкрий вкладку `Layers`.
2. У `Group` вибери `Precision / Sniper`.
3. Вибери сценарій.
4. Натисни `Apply scenario`.

1.40.4. Як перевірити на бектесті

Рекомендований порядок:

1. Спочатку тренуй окрему model version під вибраний Precision сценарій.
2. У `Backtest` постав однаковий символ, період, депозит і risk.
3. Почни з `precision_balanced_80_lab`.
4. Запусти Python Backtest з M1 replay.
5. Після цього порівняй `precision_sniper_85_lab` на тих самих датах.
6. `precision_ultra_92_lab` тестуй тільки як research.

Модель можна вважати корисною тільки якщо одночасно:

- Win rate >= 80%
- Profit Factor > 1.8
- MaxDD низький
- Net PnL позитивний
- Expectancy позитивний
- Trades не занадто мало: бажано мінімум 20-30 угод на місяць для Balanced і хоча б 15-20 для Sniper

1.40.5. Важливе попередження

Win rate 90-92% сам по собі не означає, що модель краща. Якщо фільтр відкрив 1-3 угоди за місяць, або прибуток став малий, або Profit Factor впав, це не покращення. У такому випадку повернись до `precision_balanced_80_lab` або основних сценаріїв `mamba2_ssd_ccd_lab`, `mamba2_ssd_hybrid_systems`, `hybrid_quant_smc_lab`.

## 1.41. Blend у бектестах

`Blend` показує, з якою вагою Mamba-2 SSD sidecar змішується з основним сигналом бота.

- `0.00` — Mamba-2 SSD не впливає на фінальний сигнал.
- `0.20` — Mamba-2 SSD дає 20% ваги, основний стек дає 80%.
- `0.80` — Mamba-2 SSD сильно домінує у фінальному сигналі, тому це треба тестувати дуже обережно.
- `-` — бектест не використовував Mamba-2 SSD або старий запис не має збереженого Blend.

Де дивитися:

- У вкладці `Backtest` в таблиці `Backtest Runs` є колонка `Blend`.
- У вкладці `Leaderboard` є колонка `Blend`.
- У `Show run details` також показується `Mamba-2 Blend`.

Після зміни Blend у вкладці `Layers` натискай `Apply Blend`, і тільки після цього запускай новий бектест. Для чесного порівняння змінюй тільки Blend, а символ, дату, risk, deposit, scenario і модель залишай однаковими.

## 1.42. Автобектест

`Автобектест` знаходиться у вкладці `Backtest` біля кнопки `Help`. Це режим для серійного тестування: ти один раз задаєш кілька варіантів параметрів, натискаєш `Старт`, і програма сама почергово проганяє кожен рядок.

Що бере з поточної програми:

- символ: той, який зараз вибраний у програмі;
- таймфрейм, період, депозит, модель, scenario, stack, layers, backtest engine;
- для MT5 tester потрібен рівно один вибраний символ.

Що задається окремо для кожного рядка:

- `Confidence` — мінімальна впевненість входу;
- `Risk %` — ризик на одну угоду;
- `Lot mode` — `Auto` або `Fixed`;
- `Lot size` — фіксований лот, якщо `Lot mode = Fixed`;
- `Blend` — вага Mamba-2 SSD sidecar у фінальному сигналі.

Як користуватись:

1. Вибери один символ у програмі.
2. Перевір дату, депозит, модель і сценарій у звичайних налаштуваннях.
3. Відкрий `Backtest` -> `Автобектест`.
4. Додай потрібну кількість рядків кнопкою `Додати ще бектест`.
5. Натисни `Старт`.

Для кожного рядка програма запускає спочатку Python backtest, потім MT5 backtest. Після завершення всієї черги буде короткий звуковий сигнал. Результати з'являються у `Backtest Runs` і `Leaderboard`.

## 1.43. Scenario Feature Profiles

Сценарій тепер є головним механізмом не тільки для вибору stack family, layer preset, router, foundation/runtime і risk-параметрів, а й для вибору правильного набору фіч.

Це зроблено для того, щоб бот не тренував кожну модель на “всьому одразу”. Надмірна кількість фіч може давати красивий backtest на шумі, але гіршу стабільність у live. Тому кожен сценарій отримує власний feature budget.

Основні профілі:

- `live_safe` — для `chronos_balanced`, `chronos2_balanced`, `chronos_safe`, `tcn_live`. Core market state, returns, volatility/ATR, trend/range, candle, sessions, Hurst/statistical context і базовий SMC.
- `quant_smc` — для `hybrid_quant_smc_lab` і `institutional_feature_edge_lab`. SMC, статистика, institutional context, Hurst, liquidity/FVG, displacement і optional Gann/cycles.
- `scalper` — для `adaptive_ai_scalping_2026`, `ai_scalper_lab`, `orderflow_tick_ai_lab`, `chronos2_scalper_context`. Tick speed, delta, spread pressure, liquidity grab, FVG retest, volatility compression і London/NY session.
- `mamba2_sequence` — для чистіших Mamba-2 SSD сценаріїв типу `mamba2_ssd_ccd_lab` і `mamba2_ssd_hybrid_systems`. Якісний sequence-набір без зайвого класичного шуму.
- `mamba2_frontier` — для важких research-сценаріїв `mamba2_nexus_tick_intelligence`, `mamba2_ssd_world_models`, `mamba2_ssd_multi_agent`, `mamba2_ssd_state_space_rl`. Ширший набір, але без частини повільних дублюючих фіч.
- `renaissance` — для `renaissance_lab`, `renaissance_mamba1_lab`, `renaissance_mamba_style`. Anomaly/inefficiency, Hurst, entropy, fractal dimension, hidden regimes, robust statistics і meta-labeling.
- `meta_label` — для `meta_label_guardian_lab`. Компактний De Prado Trader B профіль: primary signal, signal strength, volatility/regime, sessions, risk context і triple-barrier quality labels.
- `precision` — для `precision_balanced_80_lab`, `precision_sniper_85_lab`, `precision_ultra_92_lab`. Менше фіч, суворіший відбір, щоб не ловити шум заради високого win rate.

1.43.1. Як розподілені нові фічі після quant-аудиту

Після додавання `Kalman Filter`, `Smart Money Flow Cloud`, `FRAMA Channel` і `Swing Anchored VWAP` вони розподілені не “всюди”, а за роллю сценарію:

- `Kalman Filter` — майже універсальний. Дає очищений trend/noise state, тому лишається в усіх профілях.
- `FRAMA Channel` — для `live_safe`, `balanced`, `quant_smc`, `mamba2_sequence`, `mamba2_frontier`, `precision`. У `scalper`, `meta_label` і `renaissance` вимкнений, бо там важливіша швидка структура/аномалії, а FRAMA може додати лаг.
- `Smart Money Flow Cloud` — для `balanced`, `quant_smc`, `scalper`, `mamba2_sequence`, `mamba2_frontier`, `renaissance`, `meta_label`, `precision`. У `live_safe` вимкнений, щоб контрольні сценарії були простішими.
- `Swing Anchored VWAP` — для `balanced`, `quant_smc`, `scalper`, `mamba2_sequence`, `mamba2_frontier`, `renaissance`, `meta_label`, `precision`. У `live_safe` вимкнений, бо це активніший fair-value/execution контекст.

Практична логіка:

- Для `live_safe`: менше складності, більше стабільності. Kalman + FRAMA достатньо для чистого trend/noise context.
- Для `quant_smc`: потрібні SMC + fair value + adaptive trend, тому працюють Smart Money Flow, Swing VWAP, FRAMA і Kalman.
- Для `scalper`: потрібні швидкі flow/VWAP/microstructure фічі. FRAMA вимкнений як повільніший фільтр.
- Для `Mamba-2 SSD`: sequence-модель отримує повний якісний набір, бо Mamba/xLSTM/TCN краще працюють із багатим temporal context.
- Для `renaissance`: акцент на anomalies, hidden regimes, robust statistics, VWAP/fair-value dislocation і Kalman noise. FRAMA вимкнений, щоб не дублювати трендовий лаг.
- Для `meta_label`: Trader B має вирішувати “брати чи не брати сигнал”, тому йому потрібні flow, VWAP distance, regime, risk/noise, але не надто багато повільних trend-indicator фіч.
- Для `precision`: лишається широкий, але структурований набір, бо high win-rate фільтри мають перевіряти quality-of-entry з кількох незалежних сторін.

Коли треба перенавчати модель:

- Якщо ти просто міняєш risk %, lot size, confidence, max drawdown, profit-lock або Mamba Blend — повне перенавчання зазвичай не потрібне.
- Якщо ти змінив `Scenario`, `Stack family`, `Layer preset`, `Foundation mode`, `External runtime`, `Sequence backend` або feature groups у `Calculation Selector` — тренуй нову model version.
- Старі моделі не ламаються, але для чесного backtest/live краще використовувати модель, натреновану на тому самому сценарії й feature profile, який зараз активний.

Практичне правило: спочатку тренуй і тестуй `chronos_balanced` як контроль. Потім порівнюй `hybrid_quant_smc_lab`, `mamba2_ssd_hybrid_systems`, `meta_label_guardian_lab`, `renaissance_lab` або scalper-сценарії на тих самих датах, символі, risk і backtest engine.

## 1.44. Smart Money Flow Cloud і Kalman Filter Features

Додано дві нові feature-групи в `Feature selector`.

1.44.1. `Smart Money Flow Cloud`

Це не копія візуального індикатора TradingView, а акуратно витягнута числова логіка з коду `Smart Money Flow Cloud [BOSWaves]`.

Що бот бере з індикатора:

- volume-weighted money flow через CLV: де ціна закрилась усередині свічки і який був обсяг;
- згладжений flow, який показує, чи є тиск покупців або продавців;
- adaptive ATR cloud: ширина каналу збільшується, коли flow сильний, і звужується, коли ринок спокійний;
- regime state: умовно bullish або bearish режим;
- switch up / switch down: момент зміни режиму;
- retest bull / retest bear: pullback до baseline після руху;
- trend strength: сила поточного напрямку від -1 до +1.

Для чого це корисно:

- допомагає моделі бачити не тільки ціну, а й “якість” руху;
- добре підходить для `hybrid_quant_smc_lab`, `mamba2_ssd_hybrid_systems`, `mamba2_nexus_tick_intelligence`, `renaissance_mamba_style`, `meta_label_guardian_lab`;
- може покращити фільтрацію слабких входів, бо модель бачить, чи є flow-підтримка.

Коли не варто переоцінювати:

- це bar-proxy, а не справжній стакан ордерів;
- якщо у брокера слабкі tick volume, flow-фічі можуть бути менш надійні;
- не треба використовувати як єдиний сигнал BUY/SELL.

1.44.2. `Kalman Filter`

Kalman Filter — це адаптивний фільтр шуму. Простими словами: він намагається відділити “реальний стан ціни” від випадкових ривків.

Що додається в модель:

- `kalman_price_atr` — наскільки очищена Kalman-ціна відхиляється від поточної ціни;
- `kalman_slope` і `kalman_slope_atr` — напрямок і сила очищеного тренду;
- `kalman_residual` і `kalman_residual_atr` — шум/відхилення ціни від очищеного стану;
- `kalman_gain` — наскільки фільтр зараз довіряє новій ціні;
- `kalman_noise_ratio` — чи ринок шумний;
- `kalman_smoothness` — наскільки чистий рух;
- `kalman_trend_state` — -1, 0 або +1;
- `kalman_trend_confidence` — сила очищеного тренду з урахуванням шуму.

Для чого це корисно:

- трендові сценарії краще бачать чистий напрямок;
- meta-labeling може відсікати входи, коли ціна шумить навколо baseline;
- scalper-сценарії можуть уникати входу в хаотичні мікрорухи;
- Mamba/xLSTM/TCN отримують більш стабільний temporal signal.

1.44.3. Чи треба перенавчати модель

Так, щоб модель реально використала ці нові фічі, потрібно натренувати нову model version.

Старі моделі можуть залишатися в списку і відкриватися, але вони були навчені без цих колонок. Для чесного порівняння зроби так:

1. Вибери сценарій.
2. Натисни `Apply scenario`.
3. Перевір, що `Modular Feature Pipeline = ON`.
4. Натренуй нову модель.
5. Запусти backtest на тих самих датах, що і стара модель.
6. Порівняй win rate, profit factor, drawdown, Sharpe, trades/month і net profit.

1.44.4. Практичний висновок

`Smart Money Flow Cloud` дає контекст flow/regime/retest. `Kalman Filter` дає очищений тренд і шум. Разом вони не замінюють AI, але дають AI кращу “мову ринку”, на якій модель може вчитися.

## 1.45. FRAMA Channel Features

З коду `FRAMA Channel [BigBeluga]` взято тільки корисну для ML частину. Візуальні елементи TradingView — кольори, labels, plot/fill, candle coloring — не переносяться, бо вони не дають моделі нової інформації.

1.45.1. Що таке FRAMA

`FRAMA` — Fractal Adaptive Moving Average. Це адаптивна середня, яка змінює швидкість реакції залежно від fractal dimension ринку.

Простими словами:

- якщо ринок більш трендовий і чистий — FRAMA реагує швидше;
- якщо ринок шумний і рваний — FRAMA згладжує сильніше;
- channel навколо FRAMA показує, чи ціна в нормальному діапазоні, чи вже зробила breakout.

1.45.2. Які фічі додані

Група `FRAMA Channel` додає:

- `frama_price_atr` — де FRAMA відносно поточної ціни в ATR;
- `frama_slope_atr` — нахил адаптивного тренду;
- `frama_alpha` — швидкість реакції FRAMA;
- `frama_dimension` — fractal dimension, тобто наскільки ринок трендовий або шумний;
- `frama_channel_width_atr` — ширина каналу в ATR;
- `frama_upper_distance_atr` і `frama_lower_distance_atr` — відстань до верхньої/нижньої межі;
- `frama_channel_position` — позиція ціни всередині каналу;
- `frama_breakout_up` і `frama_breakout_down` — breakout через межу каналу;
- `frama_regime` — -1 або +1 режим після breakout;
- `frama_volume_signal` — proxy сили обсягу відносно свого середнього.

1.45.3. Де це найбільш корисно

Найбільше підходить для:

- `hybrid_quant_smc_lab` — як адаптивний trend/channel контекст;
- `mamba2_ssd_hybrid_systems` і `mamba2_nexus_tick_intelligence` — як чистіший sequence signal;
- `renaissance_mamba_style` — як частина anomaly/regime дослідження;
- `meta_label_guardian_lab` — як фільтр “чи варто брати сигнал”;
- `precision_balanced_80_lab` і `precision_sniper_85_lab` — як додатковий фільтр якості входу.

1.45.4. Коли не переоцінювати

FRAMA не є самостійною гарантією прибутку. Це не “індикатор купити/продати”, а feature-блок для AI. Якщо використовувати його окремо, він може ловити красиві breakout-и, але в боковику давати шум.

1.45.5. Чи треба перенавчати

Так. Щоб модель реально використала `FRAMA Channel`, треба натренувати нову model version після застосування сценарію. Старі моделі не були навчені на цих колонках.

## 1.46. Swing Anchored VWAP Features

З коду `Dynamic Swing Anchored VWAP [Zeiierman]` взято тільки розрахункову логіку. Polylines, labels, кольори і товщина ліній не переносяться, бо це візуал для графіка, а не корисна ML-інформація.

1.46.1. Що таке Swing Anchored VWAP

Звичайний VWAP показує середню ціну з урахуванням обсягу. `Swing Anchored VWAP` робить це розумніше: він прив'язує VWAP до останнього важливого swing high або swing low.

Аналогія:

- swing high/low — це точка, де ринок ніби сказав: “тут був важливий розворот”;
- anchored VWAP — це “справедлива середня ціна” від цієї точки;
- якщо ціна далеко вище/нижче anchored VWAP, модель бачить перекіс;
- якщо ціна повертається до VWAP, модель бачить retest або mean-reversion контекст.

1.46.2. Які фічі додані

Група `Swing Anchored VWAP` додає:

- `swing_vwap_distance_atr` — відстань ціни від anchored VWAP у ATR;
- `swing_vwap_slope_atr` — нахил anchored VWAP;
- `swing_vwap_residual_z_50` — статистичне відхилення ціни від VWAP;
- `swing_vwap_dir` — актуальний swing-напрямок;
- `swing_vwap_flip` — момент зміни swing-напрямку;
- `swing_vwap_anchor_age` — скільки барів пройшло від swing anchor;
- `swing_vwap_anchor_distance_atr` — наскільки ціна далеко від swing anchor;
- `swing_vwap_alpha` — швидкість реакції adaptive VWAP;
- `swing_vwap_apt` — adaptive tracking period;
- `swing_vwap_vol_ratio` — поточна волатильність відносно середньої;
- `swing_vwap_above` — ціна вище anchored VWAP;
- `swing_vwap_pressure` — напрямлений pressure score з урахуванням відстані й волатильності.

1.46.3. Де це найбільш корисно

Найкраще підходить для:

- `hybrid_quant_smc_lab` — fair-value / liquidity context;
- `meta_label_guardian_lab` — фільтр “чи не занадто пізно входити”;
- `mamba2_nexus_tick_intelligence` — sequence context від останнього swing;
- `renaissance_mamba_style` — anomaly/inefficiency відносно anchored fair value;
- `precision_balanced_80_lab` і `precision_sniper_85_lab` — додатковий контроль якості входу.

1.46.4. Коли не переоцінювати

Anchored VWAP не повинен сам відкривати угоди. Це feature для AI. На сильних трендах ціна може довго бути далеко від VWAP і не повертатися. Тому цей блок корисний саме в комбінації з regime, SMC, volatility і risk gate.

1.46.5. Чи треба перенавчати

Так. Щоб модель реально використала `Swing Anchored VWAP`, треба натренувати нову model version. Старі моделі можуть працювати, але вони не навчались на цих колонках.

## 1.47. Backtest Evidence Quality Gate

1.47.1. Що додано

У Python, MT5 і Gann-бектестах додано окрему оцінку якості доказів: `quality_status`.

Це не нова стратегія і не фільтр входу. Це “контролер здорового глузду”, який дивиться на результат бектесту і попереджає, чи можна йому довіряти.

1.47.2. Можливі статуси

- `healthy` — угод достатньо, просадка не небезпечна, profit factor і expectancy виглядають прийнятно.
- `weak_evidence` — угод замало. Наприклад, 5-10 угод можуть випадково виглядати красиво, але це ще не доказ.
- `zero_trades` — угод не було. Такий тест не можна оцінювати по win rate або PnL.
- `danger_drawdown` — просадка занадто висока для серйозного live-кандидата.
- `unprofitable` — результат не прибутковий і PF нижче 1.0.
- `negative_expectancy` — середнє очікування на одну угоду від'ємне.
- `low_profit_factor` — PF надто слабкий, навіть якщо PnL випадково позитивний.

1.47.3. Чому це важливо

Бектест на 2-5 угодах може показати великий прибуток або високий win rate, але це не означає, що модель стабільна. Quality gate допомагає не переплутати випадковість з edge.

1.47.4. Як користуватись

1. Відкрий вкладку `Backtest`.
2. Запусти Python або MT5 backtest.
3. Натисни `Деталі`.
4. У блоці `Evidence quality gate` подивись:

- `Quality`;
- `Reason`;
- `Recommended next step`.

Якщо статус `weak_evidence`, краще не робити висновок по цій моделі. Треба або збільшити період тесту, або повторити той самий сценарій на іншому символі, або зробити MT5-підтвердження.

1.47.5. Чи треба перенавчати

Ні. Quality gate не змінює features, модель, scenario або layer-и. Це тільки аналітика результату бектесту.

## 1.48. Model Compatibility Gate

1.48.1. Що додано

У деталях кожної тренованої моделі додано блок `MODEL COMPATIBILITY GATE`.

Це перевірка, яка порівнює:

- на якому `Stack family` модель була натренована;
- який `Scenario` був збережений у моделі;
- який `Layer preset` був активний;
- який `Sequence backend` використовувався;
- який `Foundation mode` і `Advanced router` були під час тренування;
- які AI-layer-и були увімкнені в моделі;
- які layer-и зараз увімкнені в GUI.

1.48.2. Для чого це потрібно

Якщо модель була натренована, наприклад, на одному сценарії, а в GUI зараз обраний інший сценарій або інший набір layer-ів, бектест може виглядати дивно: мало угод, інший win rate, інший PnL або повна відсутність сигналів.

Compatibility Gate не блокує роботу. Він лише попереджає: “ця модель і поточні налаштування не повністю однакові”.

1.48.3. Статуси

- `compatible` — модель і поточний GUI-набір збігаються достатньо добре.
- `warning` — є відмінності. Бектест можна робити, але це вже не ідеальне порівняння.
- `mismatch` — важлива невідповідність, наприклад інший stack family або відсутні ключові артефакти.
- `unknown` — метаданих недостатньо, щоб довести сумісність.

1.48.4. Як користуватись

1. Відкрий `Training`.
2. У списку `Trained Models` вибери модель.
3. Натисни `Show full details`.
4. Знайди блок `MODEL COMPATIBILITY GATE`.
5. Якщо статус не `compatible`, краще натиснути `Use selected model`, щоб програма завантажила збережені налаштування цієї моделі, і тільки після цього запускати backtest або live.

1.48.5. Чи треба перенавчати

Не завжди.

Якщо різниця тільки у runtime-фільтрі, наприклад `AI Exit Layer`, можна порівняти бектести з ON/OFF на однаковому періоді.

Якщо різниця у stack family, scenario, sequence backend, foundation mode або основних sequence-layer-ах, краще натренувати нову версію моделі. Інакше модель може оцінюватись не в тих умовах, у яких вона навчалась.

## 1.49. Feature Contract / паспорт фіч моделі

1.49.1. Що це таке

`Feature Contract` — це короткий технічний паспорт того, з яких саме фіч була зібрана модель під час тренування.

Він зберігає:

- `feature_profile_hash` — контрольний hash набору фіч, layer-ів і feature-фільтрів;
- `feature_count` — кількість фіч;
- `pipeline_mode` — legacy або modular;
- `feature_set_version_id` — версію feature-set у внутрішньому реєстрі;
- disabled groups/features — що було вимкнено при тренуванні.

1.49.2. Для чого це потрібно

Якщо модель навчалась на 190 фічах, а зараз у GUI активовано 199 або 150 фіч, це вже інша математична задача. Навіть якщо назва сценарію схожа, backtest може різко змінитись: менше угод, нижчий PnL, інший win rate або помилка сумісності.

Тому `MODEL COMPATIBILITY GATE` тепер перевіряє не тільки scenario/layers, а й `feature_profile_hash`.

1.49.3. Як читати

У `Training -> Trained Models -> Show full details` дивись блок `FEATURE CONTRACT`.

- Якщо hash збігається — модель і поточний GUI працюють на однаковому наборі фіч.
- Якщо hash різний — краще натиснути `Use selected model` або натренувати нову модель.
- Якщо contract відсутній — це стара модель. Її можна тестувати, але для важливої торгівлі краще перетренувати, щоб зберегти повний паспорт.

1.49.4. Коли треба перенавчати

Перенавчання бажане після зміни:

- feature groups або calculation inputs;
- Gann / SMC / orderflow / anomaly feature blocks;
- основних scenario/layer preset;
- stack family або sequence backend;
- foundation mode, якщо він реально додає інші дані.

Runtime-фільтри типу AI Exit можна тестувати окремо, але якщо вони входять у тренувальний набір або міняють label/target — краще створити окрему модель.

## 1.50. Python vs MT5 Parity Referee

1.50.1. Що перевіряє

Коли для одного символа/періоду є і Python backtest, і MT5 backtest/export, програма створює parity-звіт у `outputs/parity`.

Тепер він порівнює не тільки кількість рядків і середню ML probability, а й ключові торгові метрики:

- trades;
- win rate;
- net PnL;
- profit factor;
- drawdown;
- final/director signal count.

1.50.2. Як користуватись

1. Запусти Python backtest.
2. Запусти MT5 backtest на тому самому символі, датах, моделі, ризику і confidence.
3. Відкрий деталі бектесту або parity-файл у `outputs/parity`.
4. Якщо delta по trades/PnL/win rate велика, довіряй MT5 більше, а Python результат вважай research-only.

1.50.3. Навіщо це потрібно

Python швидший для досліджень, але MT5 ближчий до реального виконання ордерів брокера. Parity Referee показує, чи Python-тест не “малює красу”, яка не підтверджується в MT5.

## 1.51. Master Roadmap Implementation Stages

1.51.1. Що це таке

`AI_QUANT_PLATFORM_MASTER_ROADMAP` тепер не просто текстова ідея, а робоча карта етапів для Researcher.

Researcher генерує файл:

`D:\MT5_robot\017_CatBoost\research\supervisor\implementation_stages.json`

У цьому файлі є:

- активна фаза розвитку платформи;
- список фаз `Phase 0..5`;
- задачі всередині кожної фази;
- статус кожної задачі: `done`, `partial`, `todo`, `planned`, `research_only`;
- безпечний наступний крок для кожної задачі;
- топ-10 найважливіших покращень.

1.51.2. Фази розвитку

`Phase 0: Stabilize and explain`

Головна задача — зробити кожне рішення бота зрозумілим. Сюди входять Decision Chain, Skipped Signals Report, Feature Contract, Model Compatibility Gate, Python/MT5 parity і пояснення early stopping.

`Phase 1: Stronger metrics`

Головна задача — оцінювати моделі не тільки по прибутку. Сюди входять Sharpe, Sortino, Calmar, expectancy, regime PnL, drawdown, profit factor і monthly score.

`Phase 2: Research discipline`

Головна задача — не довіряти складній моделі, якщо вона не перемогла прості baseline. Сюди входять baseline comparison pack, feature-noise audit, ablation tests і Bayesian AutoBacktest optimizer.

`Phase 3: Scenario intelligence`

Головна задача — зробити scenario головним механізмом. При виборі scenario мають автоматично підбиратись stack family, layer preset, runtime, foundation mode, router, risk gate і feature profile.

`Phase 4: Advanced research`

Головна задача — додати research-grade методи без ризику для live. Сюди входять CPCV, Deflated Sharpe, cross-asset graph features, constrained RL, world models і multi-agent labs.

`Phase 5: Production hardening`

Головна задача — зробити live-роботу стабільною. Сюди входять frozen-model checklist, live decision logging, reconnect/crash guard, WSL bridge guard, export/import verification і VPS checklist.

1.51.3. Що вже закрито або частково закрито

- `Feature Contract` вже зберігає паспорт фіч моделі.
- `Model Compatibility Gate` вже попереджає, якщо модель запускається не з тими налаштуваннями.
- `Python vs MT5 Parity Referee` вже порівнює trades, win rate, PnL, profit factor і drawdown.
- `Decision Reports` вже створюються для Python backtest і показують decision chain, skipped signals та головні blockers.
- `Sortino, Calmar, Expectancy` вже рахуються в risk metrics і показуються у деталях бектесту.
- `Researcher` вже формує `implementation_stages.json`, щоб Codex бачив не тільки ідеї, а й етапи реалізації.

1.51.4. Найбезпечніші наступні задачі

Першими варто робити ті покращення, які нічого не змінюють у live-торгівлі, а тільки додають прозорість:

- `Backtest/Live Decision Chain` — показати, чому бот дав BUY/SELL/HOLD.
- `Skipped Signals Report` — показати, чому бот не відкрив угоду.
- `Sortino + Calmar + Expectancy` — додати якісніші метрики ризику.
- `Regime PnL` — показати, в яких режимах ринку модель заробляє або втрачає.
- `Feature-noise audit` — визначити, які фічі допомагають, а які створюють шум.
- `Mamba-2 SSD contribution proof` — показати, чи справжній WSL sidecar реально вплинув на рішення.

1.51.5. Як користуватись

1. Відкрий вкладку `Researcher`.
2. Запусти або онови Research Supervisor.
3. Перевір `latest_codex_request.md` або `assistant_context.md`.
4. Якщо потрібно ручно подивитись план, відкрий `research\supervisor\implementation_stages.json`.
5. Для безпечного розвитку обирай задачі зі статусом `todo` або `partial`, але з низьким ризиком і без автоматичних змін live.

1.51.6. Що вже зроблено, а що ще треба зробити

Статуси:

- `done` — вже реалізовано і можна використовувати.
- `partial` — частково реалізовано, але треба доробити UI, live-логіку або агрегацію.
- `todo` — ще треба зробити.
- `planned` — заплановано, але краще робити після попередніх етапів.
- `research_only` — тільки для досліджень, не для live без додаткової перевірки.

Phase 0 — Stabilize and explain:

- `0.1 Backtest/Live Decision Chain` — `partial`. Для Python backtest вже пишеться decision chain; ще треба додати такий самий live-cycle decision log.
- `0.2 Skipped Signals Report` — `partial`. Python backtest вже створює `outputs\decision_reports`; ще треба зробити агрегатор по model/scenario/symbol/timeframe.
- `0.3 Feature Contract in every model` — `done`. Паспорт фіч і compatibility gate вже працюють.
- `0.4 Python/MT5 parity score` — `partial`. Parity-файли і deltas вже пишуться; ще треба сильніше винести parity score в Leaderboard UI.
- `0.5 Training early-stop explanation` — `todo`. Треба зберігати target epochs, completed epochs і причину зупинки.

Phase 1 — Stronger metrics:

- `1.1 Sortino, Calmar and expectancy` — `done`. Метрики вже рахуються і показуються в деталях бектесту.
- `1.2 Regime PnL report` — `todo`. Треба групувати PnL по HMM/GMM/Hurst режимах.
- `1.3 Risk-adjusted monthly score` — `partial`. AI Top вже враховує win rate, drawdown, profit factor і monthly profit; ще треба зробити формулу прозорішою.
- `1.4 VaR/CVaR pressure meter` — `todo`. Спочатку як read-only risk meter у деталях бектесту.

Phase 2 — Research discipline:

- `2.1 Baseline comparison pack` — `todo`. Кожна модель має порівнюватись з простими baseline.
- `2.2 Feature-noise audit` — `todo`. Треба ablation-тести фіч: full profile, scenario profile, minimal returns, remove-one-group.
- `2.3 Active learning experiment queue` — `partial`. Черга ідей вже є, але треба додати штраф для застарілих/повторних ідей.
- `2.4 Bayesian AutoBacktest optimizer` — `todo`. Спочатку як safe suggestions, без автоматичної зміни live.

Phase 3 — Scenario intelligence:

- `3.1 Scenario-first control contract` — `partial`. Scenario вже керує частиною stack/layers/runtime; треба довести до повного contract.
- `3.2 Scenario-specific feature profiles` — `partial`. Частково є feature profiles; треба жорстко прив'язати їх до scenario IDs.
- `3.3 Mamba-2 SSD contribution proof` — `todo`. Треба логувати bridge status, device, latency, blend і sidecar score per decision.
- `3.4 Precision 80-92 presets validation` — `partial`. Пресети є; треба AutoBacktest grids і маркування over-filtered presets.

Phase 4 — Advanced research:

- `4.1 CPCV and Deflated Sharpe` — `todo`. Потрібно для захисту від overfitting і data mining.
- `4.2 Cross-asset graph features` — `todo`. Опційні фічі DXY/yields/BTC/indices/correlations.
- `4.3 Constrained RL execution lab` — `partial`. PPO/SAC/Dreamer існують як research напрям; live тільки після MT5 replay proof.
- `4.4 World model and multi-agent labs` — `research_only`. Не для live, доки немає baseline і MT5 parity.

Phase 5 — Production hardening:

- `5.1 Frozen-model live checklist` — `partial`. Треба сильніше блокувати live при critical compatibility mismatch.
- `5.2 Live decision logging` — `partial`. Частина live logs вже є; треба compact JSONL per cycle з gates/spread/action.
- `5.3 Crash/reconnect/resource guard` — `partial`. Є частина захистів; треба довести один WSL bridge per port і resource guard.
- `5.4 Server/VPS deployment checklist` — `partial`. Документація і export/import є; треба CPU-only/live обмеження зробити більш явними.

Найкращий наступний порядок:

1. `Live Decision Chain`
2. `Skipped Signals Aggregator`
3. `Regime PnL report`
4. `Feature-noise audit`
5. `Baseline comparison pack`
6. `Training early-stop explanation`
7. `Python/MT5 parity score in Leaderboard`
8. `Bayesian AutoBacktest optimizer`
9. `Mamba-2 SSD contribution proof`

## 1.52. Decision Reports для фаз Roadmap

1.52.1. Що додано

Кожен новий Python backtest тепер створює окремий файл `Decision Report` у:

`D:\MT5_robot\017_CatBoost\outputs\decision_reports`

Це звіт не про “красивий результат”, а про те, як саме бот дійшов до угоди або чому її пропустив.

1.52.2. Що є всередині

- `decision_chain` — скільки сигналів пройшли primary signal, probability gate, confidence gate, strict risk gate і дійшли до executed trades.
- `skipped_signals` — які фільтри найчастіше заблокували сигнал.
- `direction_counts` — скільки було BUY/SELL/HOLD на різних рівнях.
- `thresholds` — які пороги confidence, probability, strict risk і AI Exit були використані.
- `stats` — PnL, win rate, profit factor, drawdown, Sharpe, Sortino, Calmar, expectancy і quality gate.
- `artifacts` — шляхи до trades/equity/parity/manifest файлів.

1.52.3. Як це використовувати

1. Запусти Python backtest.
2. Відкрий `Backtest -> Деталі` або файл у `outputs\decision_reports`.
3. Якщо trades мало або нуль, дивись `biggest blocker`/`skipped_signals`.
4. Якщо blocker — `low_confidence`, тестуй нижчий confidence.
5. Якщо blocker — `strict_risk_gate`, перевір strict risk, regime filter і drawdown/risk settings.
6. Якщо blocker — `ai_exit_entry_gate`, протестуй AI Exit OFF або м'якші AI Exit thresholds.

1.52.4. Навіщо це для Researcher

Research Supervisor тепер читає останні decision reports і бачить не тільки leaderboard, а й причини поведінки бота. Це перший практичний крок до автономного дослідника: він може пропонувати гіпотези не навмання, а на основі того, який фільтр реально ріже угоди.

