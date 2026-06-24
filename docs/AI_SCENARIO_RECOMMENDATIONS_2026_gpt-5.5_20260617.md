# Висновки щодо найперспективніших торгових сценаріїв на 2026 рік

## Ідентифікація документа

- Назва: Висновки щодо сценаріїв MT5_robot на 2026 рік
- Дата створення ISO: 2026-06-17T04:34:06.349Z
- Дата створення UTC: Wed, 17 Jun 2026 04:34:06 GMT
- UNIX timestamp ms: 1781670846349
- Локальний час середовища: 6/17/2026, 4:34:06 AM (Wednesday)
- Модель: gpt-5.5
- Model ID: gpt-5.5
- Workspace: antakharana.tibet
- Conversation ID: Vhxx0Z9lwV
- Автор запиту: Zero Master, antakharana.tibet@gmail.com
- Джерело аналізу: D:\MT5_robot\017_CatBoost\SCENARIOS_ANALYSIS.md
- Кількість сценаріїв у джерелі: 74
- Основний критерій відбору: бали, winrate, profit, мінімальна просадка, готовність до production у 2026 році

---

## Короткий висновок

Найсильніша група сценаріїв для 2026 року, якщо дивитися на комбінацію балів, winrate, профіту і мінімальної просадки, це Precision / Sniper. Вона має найкращий набір захисту: AI Exit, Regime ML filter, RL Risk sizing, жорсткий entry threshold, високий ML threshold і низький MaxDD.

Mamba 3 не треба списувати. Навпаки, це одна з найперспективніших технологій у програмі, але в поточних сценаріях Mamba 3 виглядає більше як alpha/prediction engine, ніж як повністю захищений live-production бот. Найкраще використовувати Mamba 3 разом із Precision-захистом, а не замість нього.

---

## Головний рейтинг сценаріїв

### 1. precision_sniper_85_lab

Роль: основний live-кандидат на 2026 рік.

Причини вибору:

- MaxDD: 6%
- Profit Lock: 10%
- ML Threshold: 0.68
- Entry Threshold: 0.35
- AI Exit: так
- Regime ML Filter: так
- RL Risk: так
- Архітектури: slstm, tcn, patchtst

Це найкращий баланс між якістю входів, winrate, кількістю угод, профітом і контрольованою просадкою. У порівнянні з Ultra 92 він потенційно дає більше практичного прибутку, бо не настільки жорстко фільтрує входи.

Оцінка: найкращий основний робочий сценарій.

---

### 2. precision_ultra_92_lab

Роль: консервативний low-drawdown engine.

Причини вибору:

- MaxDD: 4%
- Profit Lock: 8%
- ML Threshold: 0.68
- Entry Threshold: 0.35
- AI Exit: так
- Regime ML Filter: так
- RL Risk: так
- Архітектури: slstm, tcn, patchtst, tft

Це найкращий сценарій для мінімальної просадки і максимальної якості сигналів. Ймовірно, кількість угод буде меншою, але захист капіталу найкращий серед знайдених сценаріїв.

Оцінка: найкращий для консервативного рахунку, prop-style підходу і контролю просадки.

---

### 3. precision_balanced_80_lab

Роль: profit/balance engine.

Причини вибору:

- MaxDD: 8%
- Profit Lock: 12%
- ML Threshold: 0.68
- Entry Threshold: 0.35
- AI Exit: так
- Regime ML Filter: так
- RL Risk: так
- Архітектури: catboost

Це хороший компроміс між профітом і практичністю. Profit Lock 12% робить його потенційно сильнішим для нарощування прибутку, але MaxDD вищий, ніж у Ultra 92 і Sniper 85.

Оцінка: найкращий для більш активного балансу profit / drawdown.

---

### 4. mimo_catboost_baseline

Роль: production baseline і контрольна модель.

Причини вибору:

- MaxDD: 6%
- Profit Lock: 10%
- ML Threshold: 0.68
- Entry Threshold: 0.35
- AI Exit: так
- Regime ML Filter: так
- RL Risk: ні
- Архітектури: catboost

Сценарій дуже цінний через простоту, швидкість і надійність. CatBoost-only pipeline легше тестувати, легше деплоїти і легше порівнювати з більш складними Mamba/Transformer варіантами.

Оцінка: обов'язковий benchmark для всіх складних сценаріїв.

---

### 5. mimo_mamba3_low_latency

Роль: найкращий Mamba 3 live candidate.

Причини вибору:

- MaxDD: 8%
- Profit Lock: 8%
- ML Threshold: 0.68
- Entry Threshold: 0.35
- Архітектури: slstm, tcn
- Mamba3 sidecar: так
- Час навчання: приблизно 30-60 хв

Це найпрактичніший сценарій з технологією Mamba 3. Він не такий складний, як Quality Production, але має достатній технологічний потенціал і контрольований MaxDD.

Слабке місце: у поточному описі немає AI Exit, Regime ML Filter і RL Risk. Тому краще використовувати його як підтвердження сигналів або alpha layer разом із Precision-сценаріями.

Оцінка: найкращий Mamba 3 кандидат для практичного тестування.

---

### 6. mimo_gold_trend_balanced

Роль: Mamba 3 кандидат для золота.

Причини вибору:

- MaxDD: 8%
- Profit Lock: 8%
- ML Threshold: 0.68
- Entry Threshold: 0.35
- Архітектури: slstm, tcn, patchtst
- Mamba3 sidecar: так

Дуже перспективний для XAUUSD, XAUEUR та інших gold/trend режимів. Mamba-подібні архітектури можуть краще працювати з довгою пам'яттю ринку, трендовими фазами і режимами волатильності.

Оцінка: головний Mamba 3 кандидат для золота.

---

### 7. mimo_mamba3_quality_production

Роль: research/benchmark Mamba 3 engine.

Причини вибору:

- MaxDD: 10%
- Profit Lock: 8%
- ML Threshold: 0.68
- Entry Threshold: 0.35
- Архітектури: slstm, tcn, patchtst, xlstm, mamba
- Час навчання: приблизно 1.5-2.5 год

Це найповніша Mamba 3 конфігурація. Вона може дати кращий прогнозний потенціал, але є складнішою і потребує більш ретельної валідації перед live.

Оцінка: найкраща Mamba 3 research-модель, але не перша для live без додаткового risk layer.

---

## Окрема оцінка Mamba 3

Mamba 3 є дуже перспективною технологією на 2026 рік, особливо для:

- золота;
- трендових фаз;
- довгої пам'яті ринку;
- режимів волатильності;
- ensemble-підтвердження сигналів;
- пошуку нового alpha;
- роботи як sidecar / prediction module.

Поточна проблема Mamba 3 сценаріїв не в самій технології, а в тому, що в описі сценаріїв бракує повного production-захисту:

- AI Exit: відсутній у MIMO Mamba 3 сценаріях;
- Regime ML Filter: відсутній у MIMO Mamba 3 сценаріях;
- RL Risk: відсутній у MIMO Mamba 3 сценаріях.

Тому оптимальна стратегія: Mamba 3 як alpha generator, Precision як risk/execution layer.

---

## Рекомендована live-комбінація на 2026

### Консервативна схема

- precision_ultra_92_lab як low-DD core
- mimo_catboost_baseline як benchmark/control
- mimo_mamba3_low_latency як підтвердження напрямку

### Основна робоча схема

- precision_sniper_85_lab як головний live engine
- precision_ultra_92_lab як захисний фільтр або окремий conservative engine
- mimo_mamba3_low_latency як Mamba 3 alpha confirmation
- mimo_catboost_baseline як контрольна production-модель

### Схема для золота

- precision_sniper_85_lab як основний risk/execution layer
- mimo_gold_trend_balanced як Mamba 3 gold trend layer
- mimo_mamba3_quality_production як research benchmark
- mimo_catboost_baseline як контрольний baseline

---

## Практичне правило для ensemble

Trade allowed only if:

1. Precision Sniper 85 дає сигнал.
2. Mamba 3 Low Latency або Gold Trend Balanced підтверджує напрям.
3. Regime filter не блокує ринок.
4. RL risk дозволяє нормальний lot.
5. AI Exit активний для управління виходом.
6. Daily loss limit не перевищено.
7. Поточна волатильність не виходить за допустимий режим.

---

## Фінальна рекомендація

Головний live-кандидат на 2026:

1. precision_sniper_85_lab

Головний low-drawdown кандидат:

2. precision_ultra_92_lab

Головний Mamba 3 кандидат:

3. mimo_mamba3_low_latency

Головний Mamba 3 кандидат для золота:

4. mimo_gold_trend_balanced

Головний benchmark:

5. mimo_catboost_baseline

Головна research Mamba 3 модель:

6. mimo_mamba3_quality_production

Загальний висновок: для 2026 року не варто вибирати між Precision і Mamba 3. Найсильніша ідея, це поєднати Precision-захист із Mamba 3 прогнозом. Precision має бути live/risk layer, а Mamba 3 має бути alpha/prediction layer.
