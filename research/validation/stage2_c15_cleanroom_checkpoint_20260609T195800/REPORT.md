# Stage 2 C15 Clean-Room Checkpoint

## Verdict

`blocked_for_clean_promotion`.

The platform can now expose the real reason historical metrics looked high and then collapsed: previous Python/MT5 comparisons could be non-paired or contaminated by concurrent project processes. Promotion must remain blocked until a clean room rerun finishes with no active mutating process and no unexpected output writes.

## Evidence

- Current c15 MT5 plan: `research/validation/clean_oos_20260609T193144_c2b9c964.json`
- Matrix report: `research/validation/clean_oos_parity_matrix_20260609T195500/REPORT.md`
- Matrix CSV: `research/validation/clean_oos_parity_matrix_20260609T195500/matrix.csv`
- Clean-room verdict: `blocked`
- Active contaminating process: `main.py --mode train-stack` for M0039 EURUSD replay training.

## Problems Found

1. Threshold mismatch: clean Python OOS generated `c15` artifacts, while earlier MT5 jobs generated `c10` artifacts. Those compare files are not valid paired tests.
2. MT5 IPC preflight race: `ipc_probe` can launch delayed `terminal64.exe` processes after the worker believes the environment is clean.
3. Terminal lifecycle race: history warmup and Strategy Tester can leave delayed portable terminal processes that contaminate the next job.
4. Shared output contamination: an active training process wrote M0033 artifacts during MT5 OOS, causing unexpected outputs in unrelated jobs.
5. Execution realism remains harsh even where artifacts exist: M0039 May c15 flips from Python positive PnL to MT5 negative PnL; M0043 May c15 also flips positive to negative.

## Implemented Safeguards

- `runtime/job_worker.py` now forwards `--entry-confidence-threshold` to Python and MT5 subprocesses.
- `tools/clean_oos_validation.py` now supports `--entry-confidence-threshold` and stores it in job payloads.
- `runtime/job_worker.py` now disables MT5 IPC probe by default for worker jobs to avoid preflight-created terminal races.
- `runtime/job_worker.py` now performs pre-command MT5 cleanup and settle cleanup after jobs.
- `mt5_tester.py` now terminates tester processes via CIM `ExecutablePath` and waits for two quiet checks.
- `runtime/job_worker.py` now blocks new mutating jobs when another project mutating process is active.
- `tools/summarize_clean_oos_parity.py` now builds a per-window Python vs MT5 matrix with integrity and execution verdicts.
- `runtime/job_worker.py` and `mt5_tester.py` now include `metatester64.exe` in path-scoped cleanup, not only `terminal64.exe`.
- `tools/cleanroom_oos_rerun.py` was added to create/enqueue reruns only when no active mutating process and no MT5 portable process are present.

## Current Matrix Highlights

- M0041 XAUUSD c15: one clean finished window so far; MT5 PnL positive in available artifacts, but trade-count parity is still outside tolerance.
- M0043 EURUSD c15: no clean finished windows in this contaminated run; May artifact shows Python +912.01 vs MT5 -465.96, PF 0.81, DD 38.31%.
- M0039 EURUSD c15: May clean finished but execution-blocked; Python +1802.32 vs MT5 -139.03, PF 0.94, DD 40.58%.

## Next Required Step

Wait for or explicitly stop the active M0039 replay training process, then rerun the full c15 MT5 plan from a clean room. Only after a clean matrix exists should the regime-aware EV filter be calibrated. The filter must train on broker-realistic outcomes, not idealized Python PnL.

Clean-room rerun probe:

- Probe report: `research/validation/cleanroom_rerun_probe_20260609T200500/REPORT.md`
- Probe verdict: `clean=false`
- Not enqueued: `9/9` jobs, because clean-room was blocked by active `train-stack` and MT5 tester process.

Regime-aware EV filter readiness:

- Readiness report: `research/validation/regime_ev_filter_readiness_20260609T201000/REPORT.md`
- Readiness verdict: `blocked`
- Reasons: `clean_room_verdict_not_passed`, `active_mutating_processes_present`, `dirty_or_incomplete_rows:7`, `insufficient_model_coverage:5`

Recommended filter target after clean rerun:

- label: MT5 trade/period EV lower bound after costs and drawdown stress;
- features: market regime, volatility, spread/session, model confidence, signal direction, Gann/Cowan factor pack, school EV LCB, portfolio heat, execution acceptance rate;
- gate: accept only if expected MT5 EV LCB is positive and regime drift is below threshold.
