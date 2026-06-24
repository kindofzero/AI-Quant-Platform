# Project Diagnostics

- Created: `2026-06-18T04:38:13+00:00`
- Python files: `5360`
- Test files: `116`

## Compile

| File | Status |
|---|---|
| `config.py` | `ok` |
| `signal_engine.py` | `ok` |
| `backtester.py` | `ok` |
| `main.py` | `ok` |
| `ui.py` | `ok` |
| `training/runtime/device.py` | `ok` |
| `tools/audit_top_down_gate_impact.py` | `ok` |
| `tools/project_diagnostics.py` | `ok` |
| `tools/smoke_runtime_guards.py` | `ok` |
| `tools/smoke_training_recovery.py` | `ok` |
| `orchestration/backtest_orchestrator.py` | `ok` |
| `orchestration/dataset_loader.py` | `ok` |
| `orchestration/training_orchestrator.py` | `ok` |
| `ui_panels/backtest_panel.py` | `ok` |
| `ui_panels/training_panel.py` | `ok` |
| `ui_panels/live_panel.py` | `ok` |
| `ui_panels/winrate_filters_panel.py` | `ok` |

## Largest Python Files

| File | Lines | Functions | Broad excepts |
|---|---:|---:|---:|
| `tools/Arbor/.venv/Lib/site-packages/litellm/proxy/proxy_server.py` | 16067 | 101 | 140 |
| `tools/Arbor/.venv/Lib/site-packages/litellm/llms/custom_httpx/llm_http_handler.py` | 12756 | 82 | 147 |
| `tools/Arbor/.venv/Lib/site-packages/litellm/router.py` | 11824 | 167 | 79 |
| `tools/Arbor/.venv/Lib/site-packages/litellm/utils.py` | 9997 | 249 | 54 |
| `tools/Arbor/.venv/Lib/site-packages/pip/_vendor/idna/uts46data.py` | 8841 | 84 | 0 |
| `tools/Arbor/.venv/Lib/site-packages/litellm/main.py` | 8097 | 32 | 33 |
| `layer_presets.py` | 6898 | 20 | 0 |
| `tools/Arbor/.venv/Lib/site-packages/litellm/proxy/utils.py` | 6354 | 95 | 57 |
| `tools/Arbor/.venv/Lib/site-packages/litellm/proxy/management_endpoints/key_management_endpoints.py` | 6252 | 37 | 36 |
| `tools/Arbor/.venv/Lib/site-packages/litellm/litellm_core_utils/litellm_logging.py` | 5976 | 101 | 34 |
| `tools/Arbor/.venv/Lib/site-packages/litellm/litellm_core_utils/prompt_templates/factory.py` | 5806 | 118 | 22 |
| `tools/Arbor/.venv/Lib/site-packages/setuptools/_vendor/more_itertools/more.py` | 5303 | 191 | 0 |

## Recent Log Signals

| Signal | Count |
|---|---:|
| `empty_data` | 0 |
| `feature_mismatch` | 0 |
| `mt5_disconnect` | 44 |
| `oom` | 0 |
| `traceback` | 0 |

### Log Samples

- `mt5_disconnect`: logs/app.log: 2026-06-17 21:22:08,853 | WARNING | MT5Connector | MT5 terminal disconnected, reconnecting automatically: (-10001, 'IPC send failed')
- `mt5_disconnect`: logs/app.log: 2026-06-17 21:22:56,946 | WARNING | MT5Connector | MT5 terminal disconnected, reconnecting automatically: (-10001, 'IPC send failed')

## Runtime Processes

| PID | Name | Mode | Symbol | Timeframe | Stack |
|---:|---|---|---|---|---|
| 3756 | `python.exe` | `` | `` | `` | `` |

## Training Recovery

| Status | Stage | Symbol | TF | Stack | Updated |
|---|---|---|---|---|---|
| `running` | `progress_deep_director_stack` | `EURUSD` | `M15` | `mamba2_ssd_lab` | `2026-06-17T17:57:22` |
| `running` | `progress_deep_director_stack` | `EURUSD` | `M15` | `mamba2_ssd_lab` | `2026-06-17T17:43:52` |
| `completed` | `registered` | `XAUEUR` | `M15` | `mamba2_ssd_lab` | `2026-06-17T16:24:10` |
| `completed` | `not_promoted_previous_restored` | `XAUEUR` | `M15` | `mamba2_ssd_lab` | `2026-06-17T10:51:29` |
| `interrupted` | `train_components_interrupted` | `XAUEUR` | `M15` | `mamba3_lab` | `2026-06-16T22:15:29` |
| `running` | `progress_deep_director_stack` | `XAUEUR` | `M15` | `mamba3_lab` | `2026-06-16T21:37:12` |
| `interrupted` | `train_components_interrupted` | `XAUEUR` | `M15` | `mamba3_lab` | `2026-06-16T18:37:44` |
| `completed` | `registered` | `XAUEUR` | `M15` | `mamba3_lab` | `2026-06-16T17:29:13` |
| `running` | `progress_deep_director_stack` | `XAUEUR` | `M15` | `mamba3_lab` | `2026-06-16T14:30:21` |
| `completed` | `registered` | `XAUEUR` | `M15` | `mamba3_lab` | `2026-06-16T09:49:36` |

## Latest Jobs

| Job | Modified | Last event |
|---|---|---|
| `.runtime/jobs/mt5_connection_20260617_202330_610805.jsonl` | `2026-06-17T20:23:33` | `job_done` |
| `.runtime/jobs/scenario_contract_1781720610811.jsonl` | `2026-06-17T20:23:30` | `scenario_contract` |
| `.runtime/jobs/dual_backtest_20260617_175429_669876.jsonl` | `2026-06-17T17:55:38` | `job_done` |
| `.runtime/jobs/scenario_contract_1781711669888.jsonl` | `2026-06-17T17:54:29` | `scenario_contract` |
| `.runtime/jobs/dual_backtest_20260617_171310_190255.jsonl` | `2026-06-17T17:19:24` | `job_done` |
| `.runtime/jobs/scenario_contract_1781709190267.jsonl` | `2026-06-17T17:13:10` | `scenario_contract` |
| `.runtime/jobs/dual_backtest_20260617_170910_950892.jsonl` | `2026-06-17T17:11:24` | `job_done` |
| `.runtime/jobs/scenario_contract_1781708950903.jsonl` | `2026-06-17T17:09:10` | `scenario_contract` |

## Strengths

- Rich model stack: CatBoost/meta, multi-architecture sequence layer, regime/context services, MT5/Python parity tooling.
- Good operational artifacts: manifests, model catalog, leaderboard, validation reports, data lake snapshots.
- Existing safety gates: feature contract checks, model artifact health, close-on-flat parity, uncertainty/top-down gates are configurable.

## Weak Spots

- Core modules are still too large, especially `ui.py` and `main.py`; this slows review and raises regression risk.
- Main bot test coverage is thin; most protection comes from smoke scripts rather than deterministic unit tests.
- Logs show Windows DataLoader multiprocessing failures and WSL Mamba-2 OOM/retry failures during deep training.
- Feature-contract drift appears in inference logs; neutral default filling is safe, but can silently dilute model edge.
- MT5 data availability is a frequent blocker for older M1 replay periods.

## Recommended Next Moves

- Split UI/backtest/training controls from `ui.py` into panel controllers after each green smoke test.
- Add deterministic tests for config load/save, gate behavior, backtester close-on-flat, and feature-contract compatibility.
- Add a WSL sidecar memory preflight before large Mamba-2 jobs and auto-downgrade rows/windows/batch on low free VRAM.
- Promote feature-contract mismatch counts into backtest/leaderboard output so weak artifacts are visible immediately.
- Maintain a small canonical OOS smoke period with known data availability for every model family.
