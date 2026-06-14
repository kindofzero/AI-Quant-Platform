# Stage 2 MT5 Execution Realism Checkpoint

- Status: execution_realism_gap_confirmed
- Decision: Do not promote Python-only metrics. Treat MT5 as the source of truth for deployability until Python replay is upgraded to broker-realistic execution.

## What Was Fixed

- MT5 process/preflight instability was fixed with IPC probing.
- `CatBoostSignalReplayEA.mq5` now supports signal-only parity mode.
- MT5 signal export now includes `model_confidence`.
- EA was patched to avoid double confidence/protection gating in signal-only parity mode.
- EA was patched to close and reverse on signal flip without intentionally skipping a bar.
- MetaEditor compile passed with `0 errors, 0 warnings`.

## Evidence

- Signal parity passed: `final_signal`, `director_signal`, `ml_probability`, and `model_confidence` match Python.
- Auto-lot after signal-only patch: Python `221` trades, `+1643.890306` PnL; MT5 `174` trades, `-446.29` PnL.
- Auto-lot after reverse/protection patch: Python `221` trades, `+1643.890306` PnL; MT5 `180` trades, `-503.04` PnL.
- Fixed-lot paired diagnostic: Python `221` trades, `+25.670000` PnL; MT5 `180` trades, `-5.91` PnL.

## Root Cause

Python backtrader parity replay is still an idealized close-price signal replay:

- no real bid/ask spread
- no market-closed rejection
- no MT5 tick timing
- no broker fill constraints
- no realistic position lifecycle under tester execution

MT5 tester log evidence from the fixed-lot run:

- opened trades: `180`
- closed on signal flip: `179`
- failed market orders: `5`
- market closed events: `10`
- fixed-lot volume reductions: `0`

This proves the gap is not only margin sizing. Even at `0.01` fixed lot, Python stays positive while MT5 flips negative.

## New Gate

Added `tools/audit_mt5_execution_realism.py`.

Latest audit:

- path: `research/validation/stage2_diagnostics_20260609T165600/execution_realism_fixed_lot/REPORT.md`
- status: `blocked`
- reasons:
  - `execution_trade_count_gap`
  - `pnl_sign_flip_after_broker_execution`
  - `market_closed_rejected_entries`
  - `mt5_drawdown_danger`

## Required Next Architecture Change

Do not tune TP/SL against this gap. Build a broker-realistic Python execution layer or make MT5 the mandatory scoring source:

- replay on executable ticks or M1 with bid/ask spread
- skip or defer orders during closed market sessions
- model close-and-reverse lifecycle exactly as MT5 executes it
- use broker volume step, min/max lot, margin, and account currency conversion
- write execution-realism diagnostics into every OOS passport

