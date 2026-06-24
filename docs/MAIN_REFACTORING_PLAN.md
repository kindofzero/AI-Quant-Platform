# План: Завершення Фази 2.1 (Очищення `main.py`)

Хоча ви вже виконали чудову роботу, винісши `bootstrap`, `app_container`, `version_manager` та `mt5_terminal_config` у зовнішні модулі, файл `main.py` все ще містить понад 7000 рядків коду. 

Причина полягає в тому, що основний клас `TradingApplication` продовжує тримати в собі багато бізнес-логіки. Моя мета — зробити так, щоб `main.py` виконував лише одну функцію: **бути точкою входу в програму (Entrypoint)**. У ньому має залишитися не більше 200 рядків коду.

Ось покроковий план, як я пропоную це зробити:

## 1. Знищення методів-обгорток (Wrappers Elimination)
Зараз у `main.py` залишилося багато методів, які просто делегують виклик новим модулям. Наприклад:
```python
def _read_text_with_detected_encoding(self, path: Path) -> tuple[str, str]:
    return read_text_with_detected_encoding(path)
```
*   **Дія:** Я видалю всі ці методи з класу `TradingApplication`. 
*   **Результат:** Будь-який інший клас, якому потрібні ці утиліти, буде імпортувати їх напряму з `runtime.mt5_terminal_config` або `models.version_manager`. Це прибере сотні рядків зайвого коду.

## 2. Винесення Пайплайнів (Runners / Workflows)
У тих 7000 рядках `main.py` приховані гігантські методи, які керують процесами: збором даних, тренуванням моделей (orchestration), запуском бектестів та режимом живої торгівлі (Live Trading). Це не робота для "головного класу".

*   **Дія:** Я створю нову директорію `runners/` (або `workflows/`, як вам більше подобається) і винесу туди ці процеси:
    *   `runners/training_runner.py` — клас, що відповідає за виклик `MultiModelTrainingOrchestrator` та логіку запуску навчання.
    *   `runners/backtest_runner.py` — клас, який готує дані, викликає `Backtester` та генерує HTML/CSV звіти.
    *   `runners/live_runner.py` — цикл підключення до MT5 (`MT5Connector`), моніторинг позицій та генерація торгових сигналів у реальному часі.

## 3. Винесення логіки звітів та даних (Reporting & Data Prep)
*   **Дія:** Логіка обробки датафреймів, синхронізації таймфреймів (`M15` + `H1`) та збереження звітів (equity curves) буде перенесена до `data_manager.py` (або нового `utils/reporting.py`).

## 4. Остаточна трансформація `main.py`
Після перенесення всієї цієї логіки, файл `main.py` виглядатиме приблизно так:

```python
import sys
from pathlib import Path
from runtime.bootstrap import setup_environment
from runtime.app_container import build_app_dependencies
from ui import TradingCLI, TradingGUI

def main():
    # 1. Налаштування системи (faulthandler, threads)
    setup_environment(Path(__file__).resolve().parent)
    
    # 2. Збірка всіх залежностей (Dependency Injection)
    dependencies = build_app_dependencies(...)
    
    # 3. Запуск інтерфейсу (CLI або GUI)
    if "--cli" in sys.argv:
        cli = TradingCLI(dependencies)
        cli.run()
    else:
        gui = TradingGUI(dependencies)
        gui.start()

if __name__ == "__main__":
    main()
```
