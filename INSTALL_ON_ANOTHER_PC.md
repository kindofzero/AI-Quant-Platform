# Як розгорнути бота на іншому комп'ютері

Цей файл описує правильний перенос і встановлення проєкту `017_CatBoost` на інший Windows-ПК.

## Що входить у deployment bundle

У переносиму копію включені:

- код програми
- `config.json`
- натреновані моделі з `models`
- зовнішні foundation-моделі з `external_models`
- допоміжні дані з `data` і `datasets`
- батник запуску `run_app.bat`
- lock-файл залежностей `requirements-lock.txt`
- скрипт встановлення `install_dependencies.ps1`

У переносиму копію навмисно не включені тимчасові або зайві для розгортання речі:

- `logs`
- `cache`
- `catboost_info`
- `__pycache__`

## Як створити ZIP-архів для іншого комп'ютера

На основному комп'ютері відкрий PowerShell у папці проєкту:

```powershell
cd D:\MT5_robot\017_CatBoost
```

Запусти:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\create_deploy_bundle.ps1
```

Скрипт створить ZIP у папці:

```text
exports\
```

Типова назва:

```text
AI_Quant_Platform_017_CatBoost_YYYYMMDD_HHMMSS.zip
```

Цей архів можна перенести на інший ПК, розпакувати і запускати встановлення залежностей.

### Додаткові параметри архіву

За замовчуванням архів не включає логи, кеш, `.venv`, `catboost_info`, `.wsl_mamba2_env` і великий MT5 portable.

Якщо треба включити логи:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\create_deploy_bundle.ps1 -IncludeLogs
```

Якщо треба включити кеш:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\create_deploy_bundle.ps1 -IncludeCache
```

Якщо треба включити WSL/Mamba-2 env, використовуй обережно, бо архів може стати великим:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\create_deploy_bundle.ps1 -IncludeWslEnv
```

MT5 portable краще переносити окремо. Якщо все ж треба включити його в архів:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\create_deploy_bundle.ps1 -IncludeMT5
```

## Важливе обмеження по MT5

Повний `FPMarketsPortable` у цю копію **не включено**, бо він займає близько `19.8 GB` і не вміщається разом із ботом на поточний диск `E:`.

Тому на іншому комп'ютері тобі треба зробити **один** з двох варіантів:

1. Встановити або скопіювати свій MT5 окремо.
2. Після першого запуску вказати шлях до `terminal64.exe` у вікні програми або в `config.json`.

## Рекомендоване середовище

- Windows 10/11 x64
- Python `3.11.x`
  Рекомендовано: `Python 3.11.9`
- PowerShell
- Доступ до інтернету під час першого встановлення залежностей
- MT5 terminal окремо

## Куди копіювати

Найзручніше:

- або в ту саму структуру, наприклад `D:\MT5_robot\017_CatBoost`
- або в будь-яку іншу папку без кирилиці і без дуже довгих шляхів

Добрий приклад:

- `D:\MT5_robot\017_CatBoost`
- `E:\Trading\017_CatBoost`

## Покрокове встановлення

### 1. Скопіюй папку з носія

Скопіюй папку `017_CatBoost` з deployment bundle на новий комп'ютер.

### 2. Встанови Python 3.11

Перевір:

```powershell
python --version
```

Потрібно бачити `Python 3.11.x`.

Якщо `python` не знаходиться або стоїть інша major/minor версія, встанови Python 3.11.

### 3. Відкрий PowerShell у папці бота

Наприклад:

```powershell
cd D:\MT5_robot\017_CatBoost
```

### 4. Запусти автоматичне встановлення залежностей

```powershell
powershell -ExecutionPolicy Bypass -File .\install_dependencies.ps1
```

Або просто двічі натисни:

```text
SETUP_ON_NEW_PC.bat
```

Що зробить цей скрипт:

- створить `.venv`
- оновить `pip`
- встановить залежності з `requirements-lock.txt`

### 5. Якщо треба, активуй virtual environment вручну

```powershell
.\.venv\Scripts\Activate.ps1
```

### 6. Перевір MT5-шляхи

Відкрий:

- `config.json`

або саму програму, і перевір:

- `Terminal path`
- `Tester path`
- `Server`
- `Login`

Якщо шлях до MT5 на новому ПК інший, онови його.

## Перший запуск

### Варіант 1. Через батник

```powershell
.\run_app.bat
```

### Варіант 2. Через virtual environment напряму

```powershell
.\.venv\Scripts\Activate.ps1
python main.py --mode ui
```

## Що перевірити після запуску

1. Програма відкрилась без traceback.
2. Підтягуються натреновані моделі в `Trained Models`.
3. MT5 підключається.
4. `Market Watch` заповнюється.
5. Короткий `Python Backtest` проходить.
6. Потім короткий `MT5 Backtest`.
7. Лише після цього запускати `Start live`.

## Якщо щось не ставиться

### Подивитися версію Python

```powershell
python --version
```

### Подивитися pip

```powershell
python -m pip --version
```

### Встановити lock-залежності вручну

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-lock.txt
```

### Якщо lock-файл раптом не підійшов

Fallback:

```powershell
python -m pip install -r requirements.txt
```

Але це менш бажано, ніж `requirements-lock.txt`.

## Що робити з MT5

Якщо хочеш отримати майже ідентичну поведінку:

1. Окремо скопіюй свій portable MT5 на новий комп'ютер.
2. Вкажи новий шлях у `config.json` або в `MT5 Connection`.
3. Переконайся, що рахунок руками логіниться.
4. Тільки тоді запускай тест або live.

## Швидкий чекліст

1. Скопіював папку бота.
2. Встановив Python `3.11.x`.
3. Запустив `install_dependencies.ps1`.
4. Прописав правильний шлях до MT5.
5. Запустив UI.
6. Перевірив `Python Backtest`.
7. Перевірив `MT5 Backtest`.
8. Лише потім `Start live`.
