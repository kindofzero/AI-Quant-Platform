# AI Quant Platform 2.0: Execution Plan

Цей документ є практичним планом дій для розвитку поточного проєкту `017_CatBoost` у стабільну AI quant platform. Він доповнює `AI_QUANT_PLATFORM_2.0.md`, але фокусується не на ідеальній архітектурі, а на послідовних кроках, які можна безпечно впроваджувати в існуючий код.

## Головний принцип

Не переписувати систему з нуля. Рухатися еволюційно:

1. Спершу стабілізувати поточний локальний workflow.
2. Винести важкі обчислення з GUI.
3. Зробити дані, експерименти і моделі відтворюваними.
4. Лише після цього додавати web UI, розподілене навчання і streaming.

## Що вважається успіхом

Платформа має дозволяти:

- запускати training/backtest без зависання Tkinter;
- бачити статус, прогрес, лог і результат кожної задачі;
- повторити будь-який експеримент за manifest/model/config id;
- тренувати і тестувати моделі на однаковому Data Access Layer;
- порівнювати моделі через єдиний leaderboard;
- поступово перейти до FastAPI/Streamlit без руйнування поточного GUI.

## Phase 0: Стабілізація поточної системи

**Мета:** прибрати хаос перед архітектурними змінами.

### Дії

- Зафіксувати поточні основні сценарії:
  - train model stack;
  - python backtest;
  - MT5 backtest;
  - manifest-based training;
  - leaderboard refresh.
- Описати точки входу в `main.py` і `ui.py`, які запускають важкі задачі.
- Додати мінімальні smoke-check scripts для ключових сценаріїв.
- Перевірити, що всі нові результати пишуться з manifest/model/run id.
- Не додавати Kafka, ClickHouse, Kubeflow або повний web rewrite на цій фазі.

### Done

- Є список основних runtime-сценаріїв.
- Зрозуміло, які методи UI запускають training/backtest.
- Нові зміни можна перевірити без ручного кліканя по всьому GUI.

## Phase 1: Job Runner і відокремлення важких задач

**Мета:** GUI не має виконувати важкі обчислення напряму.

### 2026-06-02 safe 7-step upgrade checkpoint

- Rollback snapshot: `_restore_points/pre_7step_upgrade_20260602_133451`.
- Added `runtime/quality_guard.py` as a low-risk runtime safety layer:
  - TTL gate for heavy UI refreshes;
  - local job journal foundation;
  - scenario contract and validation report;
  - feature compatibility diff helper;
  - Python-vs-MT5 parity referee helper;
  - Mamba-2 WSL audit evidence reader.
- Connected TTL safeguards to heavy UI refreshes:
  - Leaderboard silent refresh;
  - Trained Models catalog refresh;
  - AI Top 10 Models background ranking.
- Connected scenario contract logging after applying a scenario.
- 2026-06-02 follow-up:
  - connected `_launch_worker` to `InlineJobRunner`;
  - every heavy worker task now receives a local `job_id`;
  - job start/finish/error and throttled progress/status events are written to `.runtime/jobs`;
  - busy dialog now shows the active `job_id`;
  - scenario contract preflight is attached to each heavy worker job.
- 2026-06-02 Task Monitor UI:
  - added a lightweight Task Monitor panel inside the Log tab;
  - shows recent local jobs from `.runtime/jobs`;
  - supports Refresh jobs, Open selected log and Copy path;
  - refreshes automatically when opening Log and after a worker task finishes.
- 2026-06-02 Task Monitor actions:
  - added safe `Run again selected` for repeatable task kinds using current UI settings;
  - added `Resume / repair` for training jobs and failed Auto Trainer queues;
- 2026-06-02 Windows taskbar preview fix:
  - removed direct `ITaskbarList.DeleteTab` calls from Tk helper-window cleanup;
  - kept normal `WS_EX_TOOLWINDOW` / owner-based helper window handling;
  - reason: manual COM tab deletion can leave a blank second taskbar thumbnail even when only one `pythonw.exe` app process is running.
- 2026-06-02 Light startup symbol loading:
  - removed the delayed full MT5 symbol-catalog auto-fetch from GUI startup;
  - kept cached symbol catalog loading and the manual `Load symbols` button;
  - reason: full broker symbol scans can stall the UI shortly after startup, especially while models/leaderboards are already loaded in memory.
- 2026-06-02 Trained Models click-lag reduction:
  - added an mtime-based cache for full trained model status JSON payloads;
  - moved full model details/compatibility rendering behind a short debounced background worker;
  - selecting a model now updates the lightweight summary immediately and fills the heavy details panel asynchronously;
  - no trading, backtest, model artifact or training logic was changed.

### 2026-06-02 Tkinter Queue Bridge Checkpoint

- Added a low-risk local queue bridge in the Backtest tab:
  - `Queue Python` stores the current Python backtest request through `LocalJobClient`;
  - `Run Queue` processes one queued local job through `JobWorker`;
  - existing direct `Run Python Backtest` and `Run MT5 Backtest` buttons stay unchanged.
- The queue bridge is intentionally one-job-at-a-time from the GUI, so it does not create hidden infinite workers or duplicate app windows.
- Verification:
  - `py -3 -m compileall -q ui.py runtime\job_client.py runtime\job_worker.py runtime\api_server.py`
  - `import ui` smoke test passed.

### 2026-06-02 Queue-Primary Python Backtest Checkpoint

- Added `Use job queue` in the Backtest action bar.
- When enabled, the main `Run Python Backtest` button now:
  - queues the current Python backtest request through `LocalJobClient`;
  - immediately processes one queued job through the embedded `JobWorker`;
  - keeps the GUI path one-job-at-a-time to avoid hidden duplicate processes.
- When disabled, `Run Python Backtest` falls back to the old direct in-process worker path.
- `Queue only` remains available when the user wants to store a job without starting it immediately.
- Verification:
  - `py -3 -m compileall -q ui.py runtime\job_client.py runtime\job_worker.py runtime\api_server.py`;
  - explicit `sys.path` `import ui` smoke test passed.

### 2026-06-02 Queue Result Import Checkpoint

- Added post-job UI reconciliation for local queue runs:
  - after a `local_job_queue` task finishes, Backtest reads recent leaderboard/registry history and imports newly created result rows;
  - duplicate rows are avoided through a stable history key based on run type, timestamp, symbol, report/manifest path and net PnL;
  - Leaderboard refresh is scheduled lightly after queue completion instead of forcing constant refresh loops.
- This keeps queue-first backtests visible in the same Backtest table without keeping heavy auto-refresh enabled.
- Verification:
  - `py -3 -m compileall -q ui.py`;
  - explicit `sys.path` `import ui` smoke test passed.

### 2026-06-02 Training Queue Resume Checkpoint

- Added `Queue + run resume` in Training Workspace:
  - uses the saved training/source manifest;
  - queues a `training_run` through `LocalJobClient`;
  - immediately processes one queued job through the embedded `JobWorker`.
- `Queue resume manifest` remains available as queue-only mode.
- Local queue completion now reports the processed job kind/status back to Tkinter.
- If the processed queued job is `training_run`, the UI refreshes trained models when that panel is visible and schedules a Task Monitor refresh.
- Verification:
  - `py -3 -m compileall -q ui.py runtime\job_worker.py runtime\job_client.py`;
  - explicit `sys.path` `import ui` smoke test passed.

### 2026-06-02 Task Monitor Queue Controls Checkpoint

- Extended Task Monitor controls:
  - `Run next queued` processes one queued local job;
  - `Cancel queued` safely cancels only queued/pending local jobs;
  - `Open selected log` now prefers subprocess `process_log_path` and falls back to JSONL events.
- Added Training Workspace queue bridge:
  - `Queue resume manifest` stores the latest manifest-based training request through `LocalJobClient`.
- Existing direct training/backtest buttons stay unchanged.
- Verification:
  - `py -3 -m compileall -q ui.py runtime\api_server.py runtime\job_client.py runtime\job_worker.py tools\show_job_log.py`;
  - `import ui` smoke test passed;
  - queued backtest cancel smoke-check passed.

### 2026-06-02 Task Monitor Filters Checkpoint

- Added Task Monitor visibility filters:
  - queued;
  - running;
  - failed;
  - finished.
- Added lightweight scheduled Task Monitor refresh every 60 seconds after the panel is built.
- Refresh is coalesced and cancels the previous timer, so it does not stack repeated background callbacks.
- Added close-time cleanup for the Task Monitor refresh timer.
- Verification:
  - `py -3 -m compileall -q ui.py`;
  - `import ui` smoke test passed.

### 2026-06-02 Mamba-2 Bridge Duplicate Guard Checkpoint

- Found a real resource-risk condition: two `wsl.exe` launcher processes were pointing to the same `serving.mamba2_wsl.server` on port `8765`.
- Added a guarded bridge start path in `serving/mamba2_wsl/client.py`:
  - before starting WSL, the client checks for an existing launcher on the same bridge port;
  - if the bridge health becomes ready, it reuses the existing service;
  - if a launcher exists but health is not ready yet, it waits briefly instead of spawning another WSL process.
- Added bridge launcher visibility to system diagnostics:
  - `runtime/system_snapshot.py` now reports `mamba2_bridge.launchers.count`;
  - `tools/show_system_snapshot.py` prints the launcher count;
  - the GUI `System snapshot` dialog shows the same count.
- Verification:
  - `py -3 -m compileall -q serving\mamba2_wsl\client.py runtime\system_snapshot.py tools\show_system_snapshot.py ui.py`;
  - `py -3 tools\show_system_snapshot.py` reported `launchers=2`, confirming the duplicate is visible;
  - bridge start smoke test kept launcher count stable (`2 -> 2`) and did not create a third launcher.
  - live trading is intentionally not restarted from Task Monitor to avoid accidental real-order restarts;
  - resume tries to recover the training manifest path from the selected job log before launching checkpoint resume.
- No trading signal, order execution, model math, or backtest formula was changed in this checkpoint.
- Verification:
  - `py -3 -m py_compile runtime\quality_guard.py ui.py main.py layer_presets.py`;
  - quality guard smoke-check with current `config.json`.

### Дії

- Створити локальний `jobs/` або `runtime/jobs/` шар:
  - `JobRequest`;
  - `JobStatus`;
  - `JobResult`;
  - `JobRunner`;
  - `JobStore`.
- Першими винести:
  - python backtest;
  - train model stack;
  - manifest training.
- Статус задачі писати у файл або DuckDB:
  - `queued`;
  - `running`;
  - `completed`;
  - `failed`;
  - `cancel_requested`;
  - `cancelled`.
- Логи задач писати окремо від GUI logs.
- UI має тільки створювати job, читати status і відображати progress/result.

### Done

- Training/backtest можна запустити без прямого виклику важкого методу з Tkinter thread.
- Після падіння процесу є job record з помилкою.
- UI залишається responsive під час довгих задач.

## Phase 2: Єдиний Data Access Layer

**Мета:** training, backtest і shadow/live inference мають читати дані однаково.

### 2026-06-02 Data Quality checkpoint

- Added `runtime/data_quality.py`:
  - `audit_market_frame(...)` for OHLCV snapshots;
  - `audit_feature_frame(...)` for generated feature datasets;
  - `audit_parquet(...)` helper for manifest/parquet diagnostics.
- New market snapshots in `LocalDataLake.store_market_frame(...)` now store compact `metadata.data_quality`.
- New training dataset manifests from `TrainingDatasetBuilder` now store:
  - `notes.source_quality` when source OHLCV is rebuilt from manifest;
  - `notes.feature_quality` for cached and newly built feature datasets.
- The audit is advisory and non-blocking: no trading signal, labels, model math, or backtest formula was changed.
- Verification:
  - `py -3 -m py_compile runtime\data_quality.py data_lake.py datasets\builders\training_dataset_builder.py ui.py main.py`;
  - synthetic smoke-check for duplicate timestamps, missing bars, invalid OHLC ranges, null features and constant features.

### Дії

- Розвинути існуючий `LocalDataLake` на базі Parquet + DuckDB.
- Стандартизувати роботу з:
  - raw OHLCV snapshots;
  - processed feature datasets;
  - labels;
  - weights;
  - feature set versions;
  - dataset manifests.
- Додати data quality checks:
  - duplicate timestamps;
  - missing bars;
  - timezone normalization;
  - suspicious spikes;
  - column contract validation.
- Заборонити новим training/backtest сценаріям читати довільні CSV напряму, якщо це не явно legacy/fallback режим.

### Done

- Кожен training/backtest result має посилання на dataset manifest.
- Manifest містить snapshot ids, feature set id і параметри побудови dataset.
- Один і той самий dataset можна повторно використати без перегенерації.

## Phase 3: Experiment Registry і Model Registry

**Мета:** кожна модель і кожен експеримент мають бути відтворюваними.

### 2026-06-02 Experiment Quality checkpoint

- Added an advisory quality gate inside `ExperimentLeaderboard.rebuild()`.
- Existing and new backtest rows that do not already have quality fields now receive:
  - `quality_status`;
  - `quality_severity`;
  - `quality_min_trades`;
  - `quality_reason`;
  - `quality_recommendation`.
- The gate flags obvious risk patterns:
  - too few trades;
  - non-positive PnL;
  - low profit factor;
  - high drawdown;
  - low win rate;
  - negative expectancy.
- This is non-blocking and does not change ranking, trading signals, model math or backtest formulas.
- Verification:
  - `py -3 -m py_compile training\experiment_leaderboard.py runtime\data_quality.py data_lake.py datasets\builders\training_dataset_builder.py ui.py main.py`;
  - isolated smoke-check with one passing and one rejected synthetic backtest row.

### 2026-06-02 Reproducibility Registry checkpoint

- Added reproducibility metadata to every experiment registry row:
  - `run_id`;
  - `job_id`;
  - `config_snapshot_path`;
  - `reproducibility_status`;
  - `reproducibility_reason`.
- New runs receive a stable run id automatically; legacy rows are enriched during `ExperimentLeaderboard.rebuild()`.
- Config snapshots embedded inside dataset/backtest manifests are treated as the reproducible source file.
- GUI job ids are now attached to app-level training/backtest registrations when a run starts from the desktop worker.
- Leaderboard details now show run id, job id, config snapshot and reproducibility status.
- Verification:
  - `py -3 -m py_compile training\experiment_leaderboard.py main.py ui.py`;
  - isolated smoke-check confirmed `reproducibility_status=complete` for a synthetic run with model id, report and manifest config snapshot.

### 2026-06-02 Reproducibility Details checkpoint

- Added user-facing diagnostics for reproducibility:
  - `reproducibility_next_step`;
  - `error_summary`.
- Leaderboard details now show a dedicated "Reproducibility passport" section with:
  - status;
  - reason;
  - next step;
  - error summary if a failed/error run stored one.
- Existing registry rows were rebuilt so legacy `partial/review/complete` rows all have a clear next step.
- Current registry check:
  - 614 rows;
  - 614 rows with `run_id`;
  - 614 rows with `reproducibility_next_step`.
- Verification:
  - `py -3 -m py_compile training\experiment_leaderboard.py ui.py main.py`;
  - registry rebuild completed successfully.

### Дії

- Посилити `ExperimentLeaderboard` як центральний experiment registry.
- Для кожного run зберігати:
  - run id;
  - job id;
  - model id;
  - manifest path/id;
  - feature set id;
  - config snapshot;
  - metrics;
  - quality status;
  - report path;
  - error summary, якщо run failed.
- Уніфікувати запис результатів training/backtest/MT5 backtest.
- Додати quality gates:
  - minimum trades;
  - max drawdown limit;
  - profit factor threshold;
  - out-of-sample degradation warning;
  - parity warning між Python і MT5 backtest.

### Done

- Можна відповісти: "яка модель найкраща для XAUUSD M15 і на яких даних вона тренувалась?"
- Leaderboard не є просто CSV-таблицею, а стає навігацією по експериментах.
- Failed runs також зберігаються і аналізуються.

## Phase 4: FastAPI Backend

**Мета:** дати системі API без повного переписування GUI.

### 2026-06-02 Local API foundation checkpoint

- Added a lightweight local API module:
  - `runtime/api_server.py`;
  - `tools/run_api_server.py`;
  - `run_api_server.bat`.
- Added a read-only `ApiDataService` that can be tested without starting a web server.
- Added local-only FastAPI endpoints:
  - `GET /health`;
  - `GET /status`;
  - `GET /experiments`;
  - `GET /experiments/{run_id}`;
  - `GET /leaderboard/summary`;
  - `GET /manifests`;
  - `GET /models`;
  - `GET /jobs`;
  - `GET /jobs/{job_id}`;
  - `GET /jobs/{job_id}/logs`;
  - `POST /jobs/refresh-registry`;
  - `POST /exports/experiments-csv`.
- Added safe placeholders for heavy actions:
  - `POST /backtests`;
  - `POST /training-runs`.
- Heavy training/backtest execution is intentionally not exposed yet until job isolation is completed.
- Added dependencies:
  - `fastapi`;
  - `uvicorn`.
- Verification:
  - `py -3 -m py_compile runtime\api_server.py tools\run_api_server.py`;
  - FastAPI `TestClient` smoke-check for `/health`, `/status`, `/experiments`, `/models`, `/leaderboard/summary`, `/jobs`.

### 2026-06-02 Job Logs API checkpoint

- Added `ApiDataService.get_job_log(...)`.
- Added `LocalJobClient.get_job_log(...)`.
- Added `GET /jobs/{job_id}/logs`.
- Added `tools/show_job_log.py` for terminal diagnostics.
- The log reader prefers subprocess `process_log_path` and safely falls back to JSONL job events.
- Verification:
  - `py -3 -m compileall -q runtime\api_server.py runtime\job_client.py`;
  - local client smoke-check for events fallback and process log reading;
  - FastAPI `TestClient` smoke-check for `/jobs/{job_id}/logs`;
- CLI smoke-check for `tools/show_job_log.py`.

### 2026-06-02 Manifests API checkpoint

- Added `ApiDataService.list_manifests(...)`.
- Added `LocalJobClient.list_manifests(...)`.
- Added `GET /manifests`.
- The endpoint lists manifest metadata only and does not load market datasets or launch calculations.
- Verification:
  - `py -3 -m compileall -q runtime\api_server.py runtime\job_client.py`;
  - local client smoke-check with a temporary manifest;
  - FastAPI `TestClient` smoke-check for `/manifests`.

### Дії

- Додати легкий FastAPI service:
  - `GET /health`;
  - `POST /jobs`;
  - `GET /jobs/{job_id}`;
  - `GET /jobs/{job_id}/logs` (done);
  - `GET /experiments`;
  - `GET /models`;
  - `GET /manifests` (done);
  - `POST /backtests`;
  - `POST /training-runs`.
- API має використовувати той самий Job Runner і Data Access Layer.
- Tkinter може тимчасово залишитись головним UI, але поступово переходити на API calls.

### Done

- Backtest/training можна стартувати через API.
- Status/result можна отримати через API.
- GUI і майбутній web dashboard використовують однаковий backend contract.

## Phase 5: Research Dashboard

**Мета:** швидко аналізувати моделі, бектести і експерименти.

### Дії

- Додати Streamlit або інший легкий dashboard для read-only/research сценаріїв.
- Перші сторінки:
  - leaderboard;
  - model details;
  - equity curve;
  - drawdown curve;
  - feature importance;
  - manifest explorer;
  - failed jobs/errors.
- Не переносити весь trading control у dashboard на цій фазі.

### Done

- Можна відкрити browser dashboard і порівняти останні моделі без Tkinter.
- Є графіки, фільтри і drill-down до report/manifest/model.

## Phase 6: Local Parallelism і Ray

**Мета:** прискорити research без складного кластеру.

### Дії

- Додати локальну паралельну чергу для batch backtests і hyperparameter sweeps.
- Спершу використати стандартний process pool або локальний Ray.
- Обмежити ресурси:
  - CPU workers;
  - GPU use;
  - memory limit;
  - max concurrent MT5 tasks.
- Всі паралельні runs мають йти через Job Runner і Experiment Registry.

### Done

- Можна запустити N гіпотез у чергу.
- Система не вбиває GUI і не ламає поточні artifacts.
- Кожен run має окремий status/result/report.

## Phase 7: Streaming і зовнішні джерела

**Мета:** підготувати платформу до multi-source live data.

### Дії

- Не починати з Kafka.
- Спочатку зробити internal event abstraction:
  - market bar event;
  - tick event;
  - news event;
  - signal event;
  - order event;
  - risk event.
- Для локального режиму використати простий file/DuckDB/in-memory event log.
- Kafka або Redpanda додавати лише якщо з'явиться реальна потреба:
  - кілька producer services;
  - кілька independent consumers;
  - replay подій;
  - масштабування за межі одного ПК.

### Done

- Є одна модель подій, яку можна підключити до Kafka пізніше.
- Live/shadow pipeline не залежить напряму від MT5 polling коду.

## Phase 8: Production Hardening

**Мета:** зробити систему придатною для стабільного daily workflow.

### Дії

- Додати health checks:
  - MT5 connection;
  - data freshness;
  - model availability;
  - disk space;
  - job queue health.
- Додати kill-switches:
  - max daily loss;
  - max drawdown;
  - max spread;
  - stale data stop;
  - model confidence floor.
- Додати backup/export:
  - model bundle;
  - manifest bundle;
  - experiment report bundle;
  - config snapshot.
- Додати CI/smoke scripts для локальної перевірки.

### Done

- Перед live/shadow запуском система може сама сказати, чи готова вона до роботи.
- Можна перенести модель/експеримент на інший ПК як bundle.

## Відкладені рішення

Ці речі не впроваджувати, поки попередні фази не дадуть стабільний фундамент:

- Kafka/Redpanda;
- ClickHouse migration;
- Kubeflow;
- Kubernetes;
- повний rewrite Tkinter на web;
- складна мікросервісна схема з багатьма контейнерами;
- distributed GPU cluster.

## Поточний пріоритет

## 2026-06-02 Phase 4 API Checkpoint

Зроблено безпечний локальний API-фундамент без зміни основної GUI-логіки:

- `runtime/api_server.py` відкриває FastAPI app з read-only endpoint-ами:
  - `/health`;
  - `/status`;
  - `/experiments`;
  - `/experiments/{run_id}`;
  - `/leaderboard/summary`;
  - `/models`;
  - `/jobs`;
  - `/jobs/{job_id}`.
- Додано queued job contract:
  - `POST /jobs` створює безпечний queued job request у `.runtime/jobs`;
  - `POST /jobs/{job_id}/cancel` скасовує лише queued/pending запити;
  - `POST /backtests` і `POST /training-runs` поки ставлять запит у чергу, але не запускають важке виконання напряму з API.
- Додано запуск:
  - `tools/run_api_server.py`;
  - `run_api_server.bat`.
- Перевірено smoke-тестом через FastAPI TestClient:
  - health/status доступні;
  - job створюється;
  - job details читаються;
  - queued job скасовується;
  - backtest/training-run queue endpoints працюють.

Наступний логічний крок: підключити реальний worker/Job Runner, який буде забирати queued requests і виконувати спочатку один простий Python backtest у фоні.

## 2026-06-02 Job Worker Skeleton Checkpoint

Додано перший окремий worker-шар для queued jobs:

- `runtime/job_worker.py`:
  - читає queued/pending job requests з `.runtime/jobs`;
  - переводить job у `running`;
  - пише `job_start`, `job_finish` або `job_error` у JSONL-журнал;
  - пише `{job_id}_result.json`;
  - виконує безпечні службові jobs: `noop`, `ping`, `refresh_registry`;
  - для `backtest` і `training_run` поки повертає `needs_worker_adapter`, щоб важкі процеси не запускались випадково.
- `tools/run_job_worker.py` і `run_job_worker.bat` запускають worker окремо від GUI.
- Smoke-тест у тимчасовій папці підтвердив:
  - API створює queued job;
  - worker підхоплює job;
  - результат доступний через `/jobs/{job_id}`;
  - backtest request не губиться, а отримує контрольований статус `needs_worker_adapter`.

Наступний крок: підключити перший реальний adapter для Python backtest, бажано через CLI/окремий процес, щоб GUI не зависав.

## 2026-06-02 Python Backtest Worker Adapter Checkpoint

Підключено перший важкий job adapter, але через безпечний subprocess:

- `runtime/job_worker.py` для `kind=backtest` тепер будує команду:
  - `python main.py --mode backtest`;
  - передає `symbol/symbols`, `timeframe`, `bars`, dates, deposit, engine, execution mode, lot mode, fixed lot і config.
- Worker не імпортує `main.py` напряму, тому API/worker не тягнуть важкі ML/MT5 imports у свій процес.
- Для кожного backtest job створюється:
  - `{job_id}.jsonl`;
  - `{job_id}_request.json`;
  - `{job_id}_result.json`;
  - `{job_id}_process.log`.
- Smoke-тест зроблено з mock `subprocess.run`, щоб не запускати важкий MT5/Python backtest під час перевірки:
  - команда сформована правильно;
  - result має `status=finished`;
  - process log створено.

Наступний крок: додати training adapter або підключити GUI/API до worker так, щоб кнопки ставили jobs у чергу, а не виконували довгі процеси прямо в UI thread.

## 2026-06-02 Manifest Training Worker Adapter Checkpoint

Підключено training adapter для manifest-based навчання:

- `kind=training_run` тепер підтримує payload:
  - `manifest_path`;
  - `training_mode`: `train-stack`, `train-manifest` або `build-training-dataset`;
  - `symbol/symbols`;
  - `timeframe`;
  - `config`.
- Якщо `manifest_path` не передано, worker повертає `needs_manifest` і нічого важкого не запускає.
- Якщо `manifest_path` передано, worker запускає subprocess:
  - `python main.py --mode train-stack --manifest-path ...`
  - або інший дозволений training mode.
- Результати пишуться у ті самі job artifacts:
  - `{job_id}.jsonl`;
  - `{job_id}_request.json`;
  - `{job_id}_result.json`;
  - `{job_id}_process.log`.
- Smoke-тест зроблено з mock `subprocess.run`:
  - `needs_manifest` працює;
  - команда `train-stack` формується правильно;
  - result/log створюються.

Наступний крок: зробити lightweight Job API/GUI bridge: кнопки можуть ставити задачі у чергу і показувати status/result без блокування Tkinter.

## 2026-06-02 Local Job Client Checkpoint

Додано легкий локальний bridge для майбутнього GUI-підключення:

- `runtime/job_client.py`:
  - `LocalJobClient.enqueue(...)`;
  - `enqueue_backtest(...)`;
  - `enqueue_training_run(...)`;
  - `list_jobs(...)`;
  - `get_job(...)`;
  - `cancel(...)`.
- `tools/queue_job.py` дозволяє ставити job у чергу з CLI без запуску FastAPI або Tkinter.
- Smoke-тести підтвердили:
  - LocalJobClient створює queued job;
  - CLI `tools/queue_job.py` створює queued job;
  - `tools/run_job_worker.py --once` підхоплює queued job;
  - результат доступний у job result artifacts.

Наступний крок: підключити частину Tkinter-кнопок до `LocalJobClient`, починаючи з опціонального queue mode для Python backtest.

## 2026-06-02 Auto Trainer Queue-First Checkpoint

Додано безпечний queue-first шлях для Auto Trainer, не замінюючи старий прямий `Start auto queue`:

- У вкладці Auto Trainer з'явилась кнопка `Queue batch steps`.
- Для кожного enabled step створюється окремий config snapshot у `.runtime/auto_trainer_configs/`.
- Snapshot config фіксує:
  - symbol/timeframe/bars/training dates;
  - scenario;
  - stack family/layer preset/runtime, які задає scenario;
  - додаткові layer-и поточного step;
  - cumulative layer additions, якщо вони увімкнені.
- Кожен step ставиться в локальну job queue як `kind=training_run`.
- Перший queued job автоматично запускається через `JobWorker.process_once()`.
- Для безпеки цей режим вимагає вже готовий offline snapshot/manifest для вибраного symbol/timeframe/date range. Якщо snapshot ще не створений, треба один раз запустити звичайний `Start auto queue` до етапу `Offline Snapshot Ready`.
- Старий direct Auto Trainer залишився як fallback і не змінений.

Наступний крок: зробити повний queue worker loop для Auto Trainer, щоб `Queue batch steps` міг автоматично обробляти всі queued steps послідовно без ручного `Run next queued`.

## 2026-06-02 Auto Trainer Full Queue Loop Checkpoint

Зроблено наступний крок queue-first архітектури:

- `Queue batch steps` тепер не зупиняється після першого queued job.
- Додано `local_job_queue_loop`, який послідовно викликає `JobWorker.process_once(limit=1)` до порожньої черги або Stop request.
- Після завершення queue loop GUI робить точкову синхронізацію:
  - backtest jobs оновлюють локальну таблицю Backtest і планують легкий Leaderboard refresh;
  - training jobs оновлюють Training Monitor / Trained Models тільки якщо відповідна вкладка вже відкрита.
- Stop-кнопка тепер активна для queue loop та інших довгих задач, які підтримують safe stop.
- Heavy tabs залишені cache-first: Training і Leaderboard не роблять повний filesystem refresh на кожне відкриття, а показують готовий стан і чекають ручний Refresh або пост-job sync.

Наступний крок: поступово переносити більше важких GUI-команд у Local Job Queue, щоб інтерфейс залишався легким навіть під час довгих training/backtest операцій.

## 2026-06-02 Queue Loop GUI Expansion Checkpoint

Додатково розширено застосування `local_job_queue_loop`:

- `Queue + run resume` у Training Monitor тепер запускає повний queue loop, а не тільки один queued training job.
- Queued Python backtest (`Queue mode`) тепер також запускає full queue loop.
- У Task Monitor додано дві окремі дії:
  - `Run queued` — пройти всю локальну чергу до idle/stop;
  - `Run one` — старий контрольований запуск тільки одного queued job.
- Це зменшує потребу вручну натискати запуск після кожного етапу і краще підходить для довгих batch/overnight процесів.

Перевірено:

- `py -3 -m compileall -q ui.py runtime\job_worker.py runtime\job_client.py`
- import smoke для `ui`, `JobWorker`, `LocalJobClient`

Наступний крок: додати легку візуальну індикацію кількості queued/running/failed jobs без повного перечитування важких таблиць.

## 2026-06-02 Lightweight Queue Pulse Checkpoint

Додано легкий індикатор стану локальної черги:

- У верхньому process banner показується `Queue: Q / R / F / Done`.
- Індикатор читає тільки lightweight job artifacts у `.runtime/jobs`, не запускає важкий refresh моделей/лідерборду.
- Task Monitor тепер теж показує сумарні counts: queued, running, failed, finished.
- Кнопка `Run Queue` у вкладці Backtest тепер запускає повний `local_job_queue_loop`, а не один job.
- На закритті програми скасовується queue-status timer, щоб не лишались зайві Tkinter callbacks.

Перевірено:

- `py -3 -m compileall -q ui.py`
- import smoke для `ui`

Наступний крок: зробити lightweight health-check для Mamba-2 bridge/Ubuntu, який показує READY/OFF/STALE без старту важкого bridge, і підключити його до process banner.

## 2026-06-02 Mamba-2 Bridge Health Pulse Checkpoint

Додано пасивний health-check для Mamba-2 SSD WSL bridge:

- У верхньому process banner тепер queue pulse доповнюється компактним станом `Mamba-2: READY / OFF / STALE / ERROR`.
- Health-check виконує тільки короткий `/health` ping через `Mamba2BridgeClient.health(timeout=1.25)`.
- Перевірка не викликає `start()` і не запускає Ubuntu/bridge сама по собі.
- Якщо сценарій або runtime вимагає Mamba-2 SSD, але bridge зараз не відповідає, статус показує `STALE (will start on demand)`.
- Ручні дії `Check bridge`, `Start bridge`, `Stop bridge` синхронізують верхній індикатор.
- Фоновий health thread не читає Tkinter-змінні напряму, а передає результат через `event_queue`, щоб не створювати UI-зависань.
- На закритті програми скасовується bridge-health timer.

Перевірено:

- `py -3 -m compileall -q ui.py serving\mamba2_wsl\client.py`
- import smoke для `ui` і `Mamba2BridgeClient`

Наступний крок: додати один lightweight health snapshot у Task Monitor або Model Health, щоб користувач бачив не тільки bridge READY/OFF, а й останній відомий device/torch/port без ручного `Check bridge`.

## 2026-06-02 Model Health Snapshot Checkpoint

Додано lightweight `Health Snapshot` у вкладку `Model Health`:

- Показує MT5 runtime, Mamba-2 bridge pulse, локальну queue, активну модель, останній backtest і останнє training/resume.
- Snapshot використовує вже завантажені Tk/GUI змінні та останній рядок backtest-таблиці в пам'яті, без важкого перечитування Leaderboard/Models.
- Кнопка `Refresh health` робить ручне оновлення snapshot і короткий bridge health ping.
- Snapshot автоматично оновлюється після Python/MT5 backtest, training result і подій `mamba2_bridge_health`.
- Прямі bridge status updates з `Check/Start/Stop bridge` також синхронізують snapshot.

Перевірено:

- `py -3 -m compileall -q ui.py serving\mamba2_wsl\client.py`
- import smoke для `ui` і `Mamba2BridgeClient`

Наступний крок: додати non-blocking diagnostics panel для останніх помилок MT5/history/model compatibility, щоб користувач бачив причину збою без відкриття логів.

## 2026-06-02 Diagnostics Panel Checkpoint

Додано lightweight `Diagnostics` панель у вкладку `Model Health`:

- Панель показує останні проблеми у форматі: час, категорія, severity, повідомлення, наступний крок.
- Підтримані категорії:
  - `MT5 history`;
  - `MT5 terminal`;
  - `Model compatibility`;
  - `Memory/GPU`;
  - `Mamba-2 bridge`;
  - `Signal/Risk`;
  - `Registry/UI data`;
  - `General`.
- Діагностика ловить:
  - центральні `error` події;
  - статуси з явними failure/error markers;
  - помилки Leaderboard;
  - помилки Trained Models catalog;
  - помилки AI Top 10 ranking.
- Додано dedupe на короткому інтервалі, щоб одна й та сама помилка не засмічувала таблицю.
- Додано кнопки `Copy selected` і `Clear`.
- Панель не читає важкі CSV/JSON і не запускає refresh сама по собі.

Перевірено:

- `py -3 -m compileall -q ui.py serving\mamba2_wsl\client.py`
- import smoke для `ui`

Наступний крок: додати read-only API/CLI endpoint для diagnostics, щоб ті самі причини збою були доступні в майбутньому web/dashboard шарі.

## 2026-06-02 Persistent Diagnostics API/CLI Checkpoint

Додано persistent diagnostics шар:

- Новий lightweight store: `.runtime/diagnostics/events.jsonl`.
- GUI `Diagnostics` у `Model Health` тепер зберігає нові помилки в JSONL і підтягує короткий хвіст після відкриття панелі.
- `Clear` у GUI очищає панель і переносить старий diagnostics-файл у backup.
- Local API:
  - `GET /diagnostics`;
  - `POST /diagnostics/clear`;
  - `/status` тепер показує останню diagnostic-подію;
  - `/health` показує шлях до diagnostics-файлу.
- Local client `LocalJobClient` отримав `list_diagnostics()` і `clear_diagnostics()`.
- CLI: `py -3 tools\show_diagnostics.py --limit 20`, опційно `--category`, `--severity`, `--json`, `--clear`.

Перевірено:

- `py -3 -m compileall -q ui.py runtime\api_server.py runtime\job_client.py runtime\diagnostics.py tools\show_diagnostics.py`
- smoke для `DiagnosticsStore` і `ApiDataService.list_diagnostics()`
- FastAPI TestClient: `GET /health = 200`, `GET /diagnostics` працює
- CLI smoke: `py -3 tools\show_diagnostics.py --limit 3`

Наступний крок: додати read-only `system snapshot` у runtime API/CLI: app process, WSL bridge process, GPU memory, active model, current job. Це дасть швидку відповідь на питання “що зараз відбувається?” без важкого відкриття вкладок.

## 2026-06-02 System Snapshot API/CLI Checkpoint

Додано lightweight `system snapshot`:

- Новий модуль `runtime/system_snapshot.py`.
- Не імпортує ML-бібліотеки і не запускає heavy refresh.
- Збирає короткий стан:
  - Python/py/pythonw processes через `tasklist`;
  - WSL processes і `wsl.exe -l -v`;
  - Mamba-2 bridge port/health;
  - GPU через `nvidia-smi --query-gpu`;
  - active model з `config.json` / `ui_session_state.json` / catalog status;
  - latest local job з `.runtime/jobs`.
- Local API:
  - `GET /system/snapshot`.
- Local client:
  - `LocalJobClient.system_snapshot()`.
- CLI:
  - `py -3 tools\show_system_snapshot.py`;
  - `py -3 tools\show_system_snapshot.py --json`.

Перевірено:

- `py -3 -m compileall -q runtime\system_snapshot.py runtime\api_server.py runtime\job_client.py tools\show_system_snapshot.py`
- CLI smoke показав Python memory, WSL/bridge state, GPU RTX 3090 memory/util і latest job.
- FastAPI TestClient: `GET /system/snapshot = 200`.

Наступний крок: додати цей snapshot у GUI як ручну кнопку `System snapshot` у `Model Health`, без авто-refresh, щоб не провокувати зависання.

## 2026-06-02 Model Health System Snapshot Button Checkpoint

Додано ручну кнопку `System snapshot` у `Model Health`:

- Розташована поруч із `Refresh health`.
- Не запускається автоматично і не навантажує перемикання вкладок.
- По натисканню показує:
  - active model;
  - Python process count/memory;
  - WSL process count/memory;
  - running WSL distros;
  - Mamba-2 bridge port/ready;
  - GPU memory/util/temp;
  - latest local job.
- Якщо bridge port відкритий, але `/health` не ready, подія записується в Diagnostics.

Перевірено:

- `py -3 -m compileall -q ui.py runtime\system_snapshot.py runtime\api_server.py runtime\job_client.py tools\show_system_snapshot.py`
- import smoke для `ui`
- `build_system_snapshot(Path.cwd())["status"] == "ok"`

Наступний крок: додати lightweight `startup timing` файл у `.runtime/startup/`, щоб бачити, який етап старту довгий, не гадаючи по відчуттях.

## 2026-06-02 Startup Timing Checkpoint

Додано lightweight профілювання старту GUI:

- Новий модуль `runtime/startup_timing.py`.
- Пише маленькі JSON-файли у `.runtime/startup/`:
  - `latest_startup.json`;
  - історичний `startup_YYYYMMDD_HHMMSS.json`.
- Не імпортує ML/MT5/WSL важкі модулі і не запускає зовнішні процеси.
- GUI мітки:
  - `gui_init_begin`;
  - `single_instance_lock_acquired`;
  - `windows_app_id_ready`;
  - `root_window_ready`;
  - `state_variables_ready`;
  - `feature_selection_ready`;
  - `session_state_restored`;
  - `styles_built`;
  - `layout_built`;
  - `root_menu_built`;
  - `startup_callbacks_scheduled`;
  - `startup_phase_one/two/three`.
- Local API:
  - `GET /system/startup/latest`.
- Local client:
  - `LocalJobClient.latest_startup_timing()`.
- CLI:
  - `py -3 tools\show_startup_timing.py`;
  - `py -3 tools\show_startup_timing.py --events`;
  - `py -3 tools\show_startup_timing.py --json`.

Перевірено:

- `py -3 -m compileall -q ui.py runtime\startup_timing.py runtime\api_server.py runtime\job_client.py tools\show_startup_timing.py`
- smoke для `StartupTimer`: mark/finish/latest працює.
- FastAPI TestClient: `GET /system/startup/latest = 200`.
- CLI smoke: до нового запуску GUI коректно показує `missing`.

Наступний крок: після одного реального запуску програми подивитись `py -3 tools\show_startup_timing.py --events`, знайти 2-3 найповільніші фази і вже точково оптимізувати їх без зміни торгової логіки.

Перший реальний implementation sprint:

0. Прискорити старт програми:
   - заміряти час `import main`, `import ui`, `TradingApplication init`, `TradingGUI init`;
   - винести важкі imports з верхнього рівня `main.py` у lazy imports всередині training/backtest/live методів;
   - не імпортувати CatBoost/deep sequence/RL/news modules до моменту, коли вони реально потрібні;
   - показувати головне вікно до фонових refresh операцій;
   - не автозавантажувати model catalog/leaderboard/symbol catalog до першого відкриття відповідних вкладок.
1. Створити Job Runner skeleton.
2. Винести один сценарій: python backtest.
3. Зробити job status/result/log artifacts.
4. Підключити Tkinter до цього job flow.
5. Повторити для train model stack.
6. Після цього додати FastAPI поверх Job Runner.

Це найкоротший шлях до відчутного результату: менше зависань, більше контролю, краща відтворюваність і база для майбутнього web/dashboard шару.
