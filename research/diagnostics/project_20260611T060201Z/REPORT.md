# Project Diagnostics

- Created: `2026-06-11T06:02:01+00:00`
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

## Largest Python Files

| File | Lines | Functions | Broad excepts |
|---|---:|---:|---:|
| `ui.py` | 21918 | 705 | 175 |
| `.runtime/manual_backups/ui_before_ml_probability_threshold_20260611_072720.py` | 21848 | 704 | 172 |
| `main.py` | 8978 | 185 | 60 |
| `layer_presets.py` | 6254 | 20 | 0 |
| `research/supervisor.py` | 2753 | 45 | 6 |
| `models/sequence/multi_arch_stack.py` | 2199 | 80 | 13 |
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
| `mt5_disconnect` | 24 |
| `oom` | 0 |
| `traceback` | 5 |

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
