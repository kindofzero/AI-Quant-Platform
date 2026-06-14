# Final Execution Report - Quant AI MT5 Platform

## Executive Decision

- Work status: completed through stages 0-9 with MT5 validation blocked by environment preflight.
- Promotion decision: no deployable/live promotion yet.
- Main reason: MT5 parity cannot run while duplicate target-root terminal processes are active, and observation audit detected market-regime drift.

## Implemented

- Stage 0: platform truth snapshot.
- Stage 1: score distribution gate, output contamination guard, artifact-health gate.
- Stage 2: MT5 preflight, cleanup plan, Python/MT5 parity parser.
- Stage 3: clean Python OOS school-risk ablation with ON/OFF paired jobs.
- Stage 4: feature_contract_v2 runtime semantic hash and artifact health warning for legacy contracts.
- Stage 5: EV lower-bound auditor, residual quantiles, cost-stress policy, output filename policy suffix.
- Stage 6: Mamba2 latent state contract audit with schema hash.
- Stage 7: Director V2 decision-contract audit.
- Stage 8: portfolio heat audit.
- Stage 9: production observation loop drift/pause policy audit.

## Evidence Highlights

- Fresh Python-only School Risk OOS: 6/6 ON-vs-OFF pairs improved PnL/PF and reduced drawdown in the checkpoint report.
- Score mapping fixed: `entry_school_ev_score_atr` and `entry_school_risk_multiplier` are non-constant in ON files.
- Contamination risk found and fixed: unrelated output changes now fail jobs; school-risk output filenames now include LCB policy tokens.
- EV LCB q80 was degenerate; q50 had useful coverage in audit, but leave-month-out school EV calibration remains research-only.
- Mamba2 sidecar contract audit passed for latest 5 sidecar runs, but schema hashes vary across trainings.
- Portfolio heat shows concentration risk; production observation shows regime distribution drift above threshold.

## Blockers

- MT5 preflight blocked: duplicate `D:\MT5_robot\FPMarketsPortable\terminal64.exe` processes and one running `/config:` process.
- Git status was unavailable because this workspace is not a git repository.
- Existing active model contracts are legacy and will warn until retrained/migrated to feature_contract_v2.

## Report Index

- stage0_truth: `research/validation/platform_truth_snapshot_20260609T123516/REPORT.md`
- stage1_gates: `research/validation/stage1_evidence_gates_20260609T124504/REPORT.md`
- stage3_schoolrisk: `research/validation/stage3_schoolrisk_oos_checkpoint_20260609T153124/REPORT.md`
- stage4_contract: `research/validation/stage4_contract_hardening_checkpoint_20260609T154000/REPORT.md`
- stage5_ev_lcb: `research/validation/stage5_ev_lcb_checkpoint_20260609T155200/REPORT.md`
- stage6_mamba2: `research/validation/stage6_mamba2_latent_checkpoint_20260609T155430/REPORT.md`
- stage7_director: `research/validation/stage7_director_contract_checkpoint_20260609T155641/REPORT.md`
- stage8_portfolio: `research/validation/stage8_portfolio_risk_checkpoint_20260609T155921/REPORT.md`
- stage9_observation: `research/validation/stage9_observation_loop_checkpoint_20260609T160128/REPORT.md`

## Continuation Update 20260609T164000

- MT5 duplicate/config process blocker was cleared and MT5 smoke launch succeeded.
- Added IPC probe to MT5 preflight and enabled it in job_worker.
- Recursive output audit now tracks outputs/parity files.
- Patched CatBoostSignalReplayEA with `model_confidence` and `InpEntryConfidenceThreshold`; compiled with MetaEditor: 0 errors, 0 warnings.
- Latest parity remains blocked at execution layer: Python 221 trades / +1643.89 PnL vs MT5 307 trades / -1210.75 PnL.
- Current blocker is no longer signal generation; it is MT5/Python execution semantics: SL/TP lifecycle, bar/tick replay, trade re-entry, and risk sizing.
- Checkpoint: `research/validation/stage2_mt5_parity_checkpoint_20260609T164000/REPORT.md`

## Continuation Update 20260609T170700

- MT5 launch/preflight is now operational for smoke jobs.
- Patched EA signal-only parity mode to avoid duplicate confidence/protection gating and to support close-and-reverse behavior.
- Added `tools/audit_mt5_execution_realism.py`.
- Fixed-lot diagnostic isolated the gap from margin sizing: Python `221` trades / `+25.67` PnL vs MT5 `180` trades / `-5.91` PnL at `0.01` lot.
- Tester log evidence: `180` opens, `179` signal-flip closes, `5` failed market orders, `10` market-closed events, `0` fixed-lot volume reductions.
- New blocker: Python backtrader replay is still too idealized versus MT5 broker execution. Promotion remains blocked until a broker-realistic Python execution layer is added or MT5 becomes the mandatory scoring source.
- Checkpoint: `research/validation/stage2_mt5_execution_realism_checkpoint_20260609T170700/REPORT.md`

## Continuation Update 20260609T195800

- Clean Python OOS jobs generated `c15` artifacts, while earlier MT5 jobs generated `c10` artifacts; those were not valid paired tests.
- Patched `runtime/job_worker.py` and `tools/clean_oos_validation.py` so `entry_confidence_threshold` is explicit in job payloads and passed to Python/MT5 subprocesses.
- Patched MT5 lifecycle handling: worker MT5 IPC probe is disabled by default, pre-command cleanup was added, tester process termination now uses CIM `ExecutablePath`, and delayed terminal cleanup is stricter.
- Added project isolation guard: new mutating jobs are blocked when another project process is already writing outputs.
- Added `tools/summarize_clean_oos_parity.py` and generated the c15 matrix.
- Current clean-room verdict: `blocked`, because an active `main.py --mode train-stack` process for M0039 EURUSD contaminated the shared output zone during MT5 validation.
- Available c15 evidence still shows execution collapse for some models: M0039 May Python `+1802.32` vs MT5 `-139.03`; M0043 May Python `+912.01` vs MT5 `-465.96`.
- Checkpoint: `research/validation/stage2_c15_cleanroom_checkpoint_20260609T195800/REPORT.md`
- Matrix: `research/validation/clean_oos_parity_matrix_20260609T195500/REPORT.md`

## Continuation Update 20260609T200500

- Added `tools/cleanroom_oos_rerun.py`, which waits for a clean room, optionally cleans MT5 portable processes, and only then enqueues rerun jobs.
- Extended MT5 cleanup to include `metatester64.exe` in the same portable root, not just `terminal64.exe`.
- Dry-run probe selected all 9 c15 MT5 OOS jobs but correctly refused to enqueue them while clean-room was blocked.
- Active blocker at probe time: `api_training_run_20260609_193152_f9496503` / `main.py --mode train-stack` for M0039 EURUSD plus a target-root MT5 tester process.
- Probe: `research/validation/cleanroom_rerun_probe_20260609T200500/REPORT.md`

## Continuation Update 20260609T201000

- Added `tools/audit_regime_ev_filter_readiness.py` to prevent calibrating the regime-aware EV filter on contaminated or incomplete MT5 evidence.
- Current readiness verdict: `blocked`.
- Reasons: `clean_room_verdict_not_passed`, `active_mutating_processes_present`, `dirty_or_incomplete_rows:7`, `insufficient_model_coverage:5`.
- Readiness report: `research/validation/regime_ev_filter_readiness_20260609T201000/REPORT.md`

