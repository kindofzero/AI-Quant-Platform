# Project Diagnostics

- Created: `2026-06-11T06:24:18+00:00`
- Python files: `182`
- Test files: `1`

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
| `ui.py` | 21828 | 707 | 175 |
| `main.py` | 7932 | 182 | 58 |
| `layer_presets.py` | 6254 | 20 | 0 |
| `research/supervisor.py` | 2753 | 45 | 6 |
| `models/sequence/multi_arch_stack.py` | 2204 | 80 | 13 |
| `mt5_tester.py` | 1634 | 69 | 21 |
| `backtester.py` | 1591 | 35 | 4 |
| `features/builders/registry.py` | 1366 | 50 | 0 |
| `signal_engine.py` | 1326 | 25 | 6 |
| `orchestration/backtest_orchestrator.py` | 1243 | 11 | 2 |
| `tools/autonomous_auto_trainer.py` | 1043 | 30 | 10 |
| `training/experiment_leaderboard.py` | 1008 | 27 | 4 |

## Recent Log Signals

| Signal | Count |
|---|---:|
| `empty_data` | 0 |
| `feature_mismatch` | 77 |
| `mt5_disconnect` | 22 |
| `oom` | 0 |
| `traceback` | 3 |

### Log Samples

- `traceback`: logs/app.log: Traceback (most recent call last):
- `traceback`: logs/app.log: Traceback (most recent call last):
- `mt5_disconnect`: logs/app.log: 2026-06-09 20:18:57,415 | WARNING | MT5Connector | MT5 terminal disconnected, reconnecting automatically: (-10001, 'IPC send failed')
- `mt5_disconnect`: logs/app.log: 2026-06-09 20:20:49,191 | WARNING | MT5Connector | MT5 terminal disconnected, reconnecting automatically: (-10001, 'IPC send failed')
- `feature_mismatch`: logs/app.log: 2026-06-10 06:42:56,696 | INFO | FinRLPolicyLayer | FinRL feature set mismatch, retraining required
- `feature_mismatch`: logs/app.log: 2026-06-10 06:45:19,898 | INFO | FinRLPolicyLayer | FinRL feature set mismatch, retraining required

## Runtime Processes

| PID | Name | Mode | Symbol | Timeframe | Stack |
|---:|---|---|---|---|---|
| 17068 | `python.exe` | `train-stack` | `XAUUSD` | `M15` | `mamba3_lab` |
| 10772 | `pythonw.exe` | `ui` | `` | `` | `` |
| 18440 | `terminal64.exe` | `` | `` | `` | `` |
| 22736 | `python.exe` | `` | `` | `M15` | `` |
| 24320 | `python.exe` | `` | `` | `` | `` |

## Training Recovery

| Status | Stage | Symbol | TF | Stack | Updated |
|---|---|---|---|---|---|
| `running` | `manifest_components_running` | `XAUUSD` | `M15` | `mamba3_lab` | `2026-06-11T06:22:02` |
| `completed` | `registered` | `EURUSD` | `M15` | `mamba2_ssd_lab` | `2026-06-10T17:07:36` |
| `completed` | `registered` | `XAUUSD` | `M15` | `mamba2_ssd_lab` | `2026-06-10T17:07:36` |
| `completed` | `registered` | `XAUEUR` | `M15` | `mamba2_ssd_lab` | `2026-06-10T01:39:07` |
| `completed` | `registered` | `XAUEUR` | `M15` | `mamba2_ssd_lab` | `2026-06-09T18:47:59` |
| `completed` | `registered` | `BTCUSD` | `M15` | `mamba2_ssd_lab` | `2026-06-08T21:25:31` |
| `completed` | `registered` | `XAUEUR` | `M15` | `mamba2_ssd_lab` | `2026-06-08T18:29:31` |
| `completed` | `registered` | `XAUEUR` | `M15` | `next_gen` | `2026-06-08T16:03:58` |

## Latest Jobs

| Job | Modified | Last event |
|---|---|---|
| `.runtime/jobs/mt5_backtest_20260611_081603_563367.jsonl` | `2026-06-11T08:17:57` | `job_done` |
| `.runtime/jobs/scenario_contract_1781158563429.jsonl` | `2026-06-11T08:16:03` | `scenario_contract` |
| `.runtime/jobs/dual_backtest_20260611_081422_462730.jsonl` | `2026-06-11T08:15:13` | `job_done` |
| `.runtime/jobs/scenario_contract_1781158462744.jsonl` | `2026-06-11T08:14:22` | `scenario_contract` |
| `.runtime/jobs/mt5_connection_20260611_075820_500331.jsonl` | `2026-06-11T07:58:20` | `job_done` |
| `.runtime/jobs/scenario_contract_1781157500336.jsonl` | `2026-06-11T07:58:20` | `scenario_contract` |
| `.runtime/jobs/mt5_backtest_20260611_071545_945449.jsonl` | `2026-06-11T07:17:17` | `job_done` |
| `.runtime/jobs/scenario_contract_1781154945464.jsonl` | `2026-06-11T07:15:45` | `scenario_contract` |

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
