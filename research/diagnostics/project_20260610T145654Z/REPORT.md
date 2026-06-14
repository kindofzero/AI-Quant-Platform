# Project Diagnostics

- Created: `2026-06-10T14:56:54+00:00`
- Python files: `206`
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

## Largest Python Files

| File | Lines | Functions | Broad excepts |
|---|---:|---:|---:|
| `ui.py` | 21776 | 702 | 171 |
| `main.py` | 8710 | 181 | 59 |
| `layer_presets.py` | 6067 | 20 | 0 |
| `research/supervisor.py` | 2753 | 45 | 6 |
| `models/sequence/multi_arch_stack.py` | 2147 | 80 | 13 |
| `mt5_tester.py` | 1634 | 69 | 21 |
| `backtester.py` | 1591 | 35 | 4 |
| `features/builders/registry.py` | 1366 | 50 | 0 |
| `signal_engine.py` | 1326 | 25 | 6 |
| `tools/autonomous_auto_trainer.py` | 1043 | 30 | 10 |
| `training/experiment_leaderboard.py` | 1008 | 27 | 4 |
| `training/pipelines/multi_model_orchestrator.py` | 981 | 12 | 11 |

## Recent Log Signals

| Signal | Count |
|---|---:|
| `empty_data` | 0 |
| `feature_mismatch` | 12 |
| `mt5_disconnect` | 55 |
| `oom` | 0 |
| `traceback` | 7 |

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
