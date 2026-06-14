# Project Diagnostics

- Created: `2026-06-11T06:05:46+00:00`
- Python files: `209`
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

## Largest Python Files

| File | Lines | Functions | Broad excepts |
|---|---:|---:|---:|
| `ui.py` | 21918 | 705 | 175 |
| `.runtime/manual_backups/ui_before_ml_probability_threshold_20260611_072720.py` | 21848 | 704 | 172 |
| `main.py` | 9026 | 186 | 60 |
| `layer_presets.py` | 6254 | 20 | 0 |
| `research/supervisor.py` | 2753 | 45 | 6 |
| `models/sequence/multi_arch_stack.py` | 2204 | 80 | 13 |
| `mt5_tester.py` | 1634 | 69 | 21 |
| `backtester.py` | 1591 | 35 | 4 |
| `features/builders/registry.py` | 1366 | 50 | 0 |
| `signal_engine.py` | 1326 | 25 | 6 |
| `tools/autonomous_auto_trainer.py` | 1043 | 30 | 10 |
| `training/experiment_leaderboard.py` | 1008 | 27 | 4 |

## Recent Log Signals

| Signal | Count |
|---|---:|
| `empty_data` | 0 |
| `feature_mismatch` | 44 |
| `mt5_disconnect` | 23 |
| `oom` | 0 |
| `traceback` | 5 |

### Log Samples

- `traceback`: logs/app.log: Traceback (most recent call last):
- `traceback`: logs/app.log: Traceback (most recent call last):
- `mt5_disconnect`: logs/app.log: 2026-06-09 19:52:20,224 | WARNING | MT5Connector | MT5 terminal disconnected, reconnecting automatically: (-10001, 'IPC send failed')
- `mt5_disconnect`: logs/app.log: 2026-06-09 20:17:09,392 | WARNING | MT5Connector | MT5 terminal disconnected, reconnecting automatically: (-10001, 'IPC send failed')
- `feature_mismatch`: logs/app.log: 2026-06-10 06:42:56,696 | INFO | FinRLPolicyLayer | FinRL feature set mismatch, retraining required
- `feature_mismatch`: logs/app.log: 2026-06-10 06:45:19,898 | INFO | FinRLPolicyLayer | FinRL feature set mismatch, retraining required

## Runtime Processes

| PID | Name | Mode | Symbol | Timeframe | Stack |
|---:|---|---|---|---|---|
| 17068 | `python.exe` | `train-stack` | `XAUUSD` | `M15` | `mamba3_lab` |
| 13416 | `terminal64.exe` | `` | `` | `` | `` |
| 10772 | `pythonw.exe` | `ui` | `` | `` | `` |
| 22544 | `python.exe` | `` | `` | `` | `` |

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
| `.runtime/jobs/mt5_connection_20260611_075820_500331.jsonl` | `2026-06-11T07:58:20` | `job_done` |
| `.runtime/jobs/scenario_contract_1781157500336.jsonl` | `2026-06-11T07:58:20` | `scenario_contract` |
| `.runtime/jobs/mt5_backtest_20260611_071545_945449.jsonl` | `2026-06-11T07:17:17` | `job_done` |
| `.runtime/jobs/scenario_contract_1781154945464.jsonl` | `2026-06-11T07:15:45` | `scenario_contract` |
| `.runtime/jobs/dual_backtest_20260611_071447_887356.jsonl` | `2026-06-11T07:15:32` | `job_done` |
| `.runtime/jobs/scenario_contract_1781154887414.jsonl` | `2026-06-11T07:14:47` | `scenario_contract` |
| `.runtime/jobs/mt5_backtest_20260611_070112_072654.jsonl` | `2026-06-11T07:02:58` | `job_done` |
| `.runtime/jobs/scenario_contract_1781154072669.jsonl` | `2026-06-11T07:01:12` | `scenario_contract` |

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
