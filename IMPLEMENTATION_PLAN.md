# Optimization & Refactoring Implementation Plan

Цей план базується на аналізі поточної архітектури проекту та бачення платформи (зокрема `OPTIMIZATION_STRATEGY_PROMPT.txt`, `MAIN_REFACTORING_PLAN.md` та `QUANT_PLATFORM_TARGET_ARCHITECTURE.md`). Основна мета — перетворити поточний монолітний торговий бот на швидку, оптимізовану та систематизовану Quant-платформу.

## User Review Required

> [!WARNING]
> Перехід на Parquet/DuckDB змінить формат збереження кешу даних. Старі CSV/JSON кеші можуть стати неактуальними.
> Використання GPU для CatBoost потребує наявності відповідних драйверів (CUDA) у системі.

> [!IMPORTANT]
> Рефакторинг `main.py` та винесення логіки в окремі Runners (`training_runner`, `backtest_runner`, `live_runner`) докорінно змінить точку входу.

## Open Questions

> [!CAUTION]
> 1. Чи підтримує поточне середовище (де буде запускатися платформа) виконання CatBoost на GPU (`task_type="GPU"`)? Якщо ні, ми залишимо `task_type="CPU"`, але з максимальним `thread_count`.
> 2. Чи маємо ми застосовувати паралелізацію (через `joblib`) у `walk_forward_predict` відразу, чи спочатку впровадити оптимізацію математичного ядра?
> 3. Чи можемо ми безпечно видалити всі методи-обгортки (wrappers) з `TradingApplication` прямо зараз, чи існують зовнішні скрипти, що їх використовують?

---

## Proposed Changes

План розділено на 3 основні фази: **Оптимізація Швидкодії**, **Дані**, та **Систематизація (Рефакторинг)**.

### Phase 1: Algorithmic & ML Optimizations

Оптимізація математичного ядра та ML-навчання для прискорення (3x - 20x).

#### [MODIFY] `ml_model.py`
- **Векторизація Fractional Differentiation:** Заміна Python-циклу в `fractional_differentiate` на використання `np.correlate` або `np.convolve` (частково вже є, але потребує аудиту для уникнення будь-яких зайвих циклів).
- **CatBoost Налаштування:** Додавання `task_type="GPU"` (за наявності), `thread_count=-1`, та `early_stopping_rounds` у методи `_new_model` та `walk_forward_predict`.
- **Паралельний Walk-Forward:** Використання `joblib.Parallel` та `delayed` для паралельного тренування сплітів у `walk_forward_predict`.

#### [MODIFY] `labeling/triple_barrier.py` (або відповідний файл)
- **Numba Acceleration:** Додавання декораторів `@numba.njit` для прискорення логіки пошуку бар'єрів.

---

### Phase 2: Data Infrastructure

Перехід на швидкі та оптимізовані формати збереження.

#### [MODIFY] `data_manager.py` (та `data_lake.py`)
- **Parquet-First Strategy:** Переведення всіх методів збереження/читання кешу з CSV/JSON на Parquet (`.parquet`). Це значно зменшить I/O навантаження.
- **DuckDB Інтеграція:** Інтеграція DuckDB для швидких SQL-запитів, агрегацій (OHLCV resampling) та роботи з data lake. Створення каталогу в `data/lake/`.

---

### Phase 3: Systematization & Target Architecture (Phase 2.1)

Очищення `main.py` та розділення архітектури на логічні шари згідно `QUANT_PLATFORM_TARGET_ARCHITECTURE.md`.

#### [MODIFY] `main.py`
- Видалення методів-обгорток з `TradingApplication`.
- Видалення бізнес-логіки тренування, бектестингу та живої торгівлі. Файл має залишитись лише як точка входу (`sys.argv` -> `TradingCLI` / `TradingGUI`).

#### [NEW] `runners/training_runner.py`
- Перенесення логіки `MultiModelTrainingOrchestrator` та запуску навчання.

#### [NEW] `runners/backtest_runner.py`
- Перенесення підготовки даних, виклику `Backtester` та генерації звітів.

#### [NEW] `runners/live_runner.py`
- Перенесення циклу `MT5Connector`, моніторингу позицій та сигналів у реальному часі.

---

## Verification Plan

### Automated Tests
- Запуск існуючих юніт-тестів для перевірки збереження логіки після застосування Numba та векторизації.
- Порівняння результатів `fractional_differentiate` до та після оптимізації (повинні збігатися до 1e-6).
- Запуск `python tools/source_dependency_audit.py` після рефакторингу `main.py`.

### Manual Verification
- Запуск UI та CLI для перевірки правильності ініціалізації (`main.py`).
- Запуск тестового бектесту для перевірки швидкодії `walk_forward_predict` та завантаження `.parquet` даних.
- Запуск тренування для перевірки активізації багатопоточності / GPU у CatBoost.
