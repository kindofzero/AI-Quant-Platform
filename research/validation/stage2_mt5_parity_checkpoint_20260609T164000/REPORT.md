# Stage 2 MT5 Parity Checkpoint

- Status: mt5_launch_fixed_execution_parity_blocked
- Decision: Do not run/promote full 18-job MT5 batch until execution semantics are aligned. Signal parity is not enough; MT5 execution still overtrades and flips PnL sign.

## Implemented
- closed stale duplicate/config MT5 processes and restored clean preflight
- added real mt5_ipc_probe to runtime/mt5_preflight.py and tools/mt5_preflight.py
- job_worker now uses IPC probe before MT5 jobs
- output audit now scans outputs recursively, including outputs/parity
- added tools/triage_parity_report.py
- patched and compiled CatBoostSignalReplayEA.mq5 with model_confidence and InpEntryConfidenceThreshold
- mt5_tester.py now exports model_confidence and writes InpEntryConfidenceThreshold to tester inputs

## Evidence
- mt5_smoke_before_ea_patch: finished; Python trades=221 PnL=1643.89 PF=1.439; MT5 trades=316 PnL=-1148.17 PF=0.67 DD=63.97
- mt5_smoke_after_ea_patch: process returncode=0; worker failed only because expected-output audit flagged deployable_m1_history_warmup_20260609.json; MT5 trades=307 PnL=-1210.75 PF=0.64 DD=64.79
- compile: MetaEditor Result: 0 errors, 0 warnings
- latest_triage: research/validation/parity_triage_20260609T163917_5519da/REPORT.md
