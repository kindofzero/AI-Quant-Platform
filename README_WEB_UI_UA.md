# AI Quant Platform Web UI

Це окремий веб інтерфейс для AI Quant Platform. Він не замінює і не змінює існуючий desktop інтерфейс.

## Запуск одним кліком

```bat
run_web_ui.bat
```

Скрипт відкриє два окремі вікна:

1. локальний API сервер на `http://127.0.0.1:8787`;
2. веб інтерфейс на `http://127.0.0.1:5173`.

Після запуску браузер має автоматично відкрити веб інтерфейс.

## Ручний запуск

API:

```bat
cd /d D:\MT5_robot\017_CatBoost
run_api_server.bat
```

Web UI:

```bat
cd /d D:\MT5_robot\017_CatBoost\web_ui\frontend
npm run dev
```

Потім відкрити:

```text
http://127.0.0.1:5173
```

## Перевірка

Frontend build:

```bat
cd /d D:\MT5_robot\017_CatBoost\web_ui\frontend
npm run build
```

API health:

```bat
curl http://127.0.0.1:8787/health
```

## Важливо

- Існуючий `run_app.bat` не змінювався.
- Desktop UI можна запускати як раніше.
- Web UI працює паралельно через локальний API.
- Training і backtest кнопки у веб інтерфейсі ставлять задачі в безпечну чергу, а не запускають важкі процеси напряму.
