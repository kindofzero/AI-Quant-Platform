# Program Fix Backlog

Це backlog для подальших правок програми після вивчення Mamba-2 SSD, deep learning для трейдингу і quant/hedge-fund validation discipline.

## P0 - Evidence And Safety

### 1. Score Distribution Gate

Проблема: School Risk Multiplier v1 мав constant score, але це стало очевидно тільки після ручного аудиту.

Рішення:

- додати tool/report, який перевіряє prediction columns у outputs;
- fail/review якщо score std майже 0;
- fail/review якщо multiplier має одну константу, коли очікується dynamic overlay.

Цільові файли:

- `quality_gates.py`
- `tools/validate_score_distribution.py`
- `runtime/job_worker.py`

Done when:

- кожен backtest із EV/risk overlay пише score dispersion report.

### 2. Fresh Clean OOS After School Mapping Fix

Проблема: старий School Risk OOS не є валідним EV-aware evidence.

Рішення:

- відновити MT5 IPC;
- перезапустити 6 paired Python jobs;
- потім MT5 jobs;
- порівняти OFF/ON після фіксу.

Команда-орієнтир:

```powershell
python tools\clean_oos_validation.py --models M0043:EURUSD:M15:next_gen,M0041:XAUUSD:M15:mamba2_ssd_lab --months 3 --engines both --enqueue --enable-school-factors --school-risk-multiplier on --school-ev-model-path research\validation\school_factor_ev_20260609T112828\school_factor_ev_model.joblib
```

Done when:

- score non-constant;
- multiplier distribution non-degenerate;
- Python/MT5 parity report exists.

### 3. Artifact Readiness Gate In Promotion Flow

Проблема: `summary_status=trained` може виглядати добре, але `model_artifact_health` блокує readiness.

Поточне спостереження:

- `models/catalog/mamba2_ssd_lab/*_stack_status.json` має `summary_status=trained`;
- health audit показує `readiness=blocked` через artifact containment / metadata findings.

Рішення:

- promotion і clean OOS selection мають враховувати `model_artifact_health`;
- leaderboard не повинен показувати такі моделі як deployable без `review_required`.

Цільові файли:

- `quality_gates.py`
- `tools/clean_oos_validation.py`
- `training/experiment_leaderboard.py`
- `foundation_validation.py`

Done when:

- blocked artifact health не може перейти вище `candidate`.

### 4. Output Contamination Guard

Проблема: failed rerun може залишити старий output, який потім копіюється як новий baseline.

Рішення:

- перед копіюванням output перевіряти process returncode, file mtime і run_id;
- записувати `source_run_status`;
- не копіювати файли після failed subprocess.

Цільові файли:

- `runtime/job_worker.py`
- future `tools/compare_oos_variants.py`

Done when:

- failed MT5/Python run не може створити "valid-looking" OFF/ON artifact.

### 5. MT5 IPC Health Gate

Проблема: MT5 падає з `IPC initialize failed`, а jobs можуть давати неповні докази.

Рішення:

- passive terminal process audit;
- preflight before MT5 backtest;
- report duplicate/conflicting `terminal64.exe`;
- optional user-approved terminal restart workflow.

Цільові файли:

- `mt5_connector.py`
- `mt5_tester.py`
- `runtime/job_worker.py`
- `runtime/system_snapshot.py`

Done when:

- MT5 job fails early with clear health report instead of ambiguous partial run.

## P1 - Mamba-2 And Feature Contracts

### 6. Mamba-2 Sidecar Feature Contract

Проблема: Mamba-2 sidecar can silently tolerate missing features via compatibility fallback.

Рішення:

- store expected feature columns in Mamba-2 artifact metadata;
- validate CSV before prediction;
- allow neutral fill only in explicit research compatibility mode;
- write missing-feature report.

Цільові файли:

- `serving/mamba2_wsl/server.py`
- `models/sequence/wsl_mamba2_sidecar.py`
- `feature_contract.py`

Done when:

- Mamba-2 inference cannot silently use wrong schema in deployable mode.

### 7. Mamba-2 Latent State Feature Pack

Проблема: Mamba-2 should enrich state, not directly replace decision logic.

Рішення:

- create standardized Mamba state outputs;
- append to tabular meta/EV models;
- compare against PatchTST/iTransformer baseline.

Цільові файли:

- `models/sequence/mamba2_core.py`
- `models/sequence/mamba2_head.py`
- `features/builders/registry.py`
- `training/pipelines/mamba2_trainer.py`

Done when:

- `mamba2_state_*` features exist with versioned contract and OOS attribution.

## P2 - Regime-Aware EV

### 8. Conformal EV Lower-Bound

Проблема: predicted EV alone is overconfident.

Рішення:

```text
ev_lcb = predicted_ev_atr - residual_quantile_by_regime
```

Цільові файли:

- `tools/calibrate_school_factor_ev.py`
- `backtester.py`
- `risk_manager.py`

Done when:

- risk multiplier is driven by lower-bound, not raw score.

### 9. Regime Attribution Report

Проблема: average PnL hides regime-specific failures.

Рішення:

- break down by trend/chop, volatility, session, spread, symbol, model family.

Цільові файли:

- `tools/evaluate_school_factors.py`
- future `tools/regime_oos_report.py`

Done when:

- every validation report includes per-regime EV and drawdown.

## P3 - Portfolio And Execution

### 10. Portfolio Heat Guard

Проблема: multi-symbol use can stack correlated risk.

Рішення:

- symbol exposure cap;
- same-side exposure cap;
- correlation guard;
- drawdown-aware heat throttle.

Цільові файли:

- `portfolio/allocator.py`
- `portfolio/correlation_guard.py`
- `risk_manager.py`

Done when:

- 2-5 symbols can run with explicit aggregate risk limits.

### 11. Execution Cost Sensitivity

Проблема: small edge can vanish under spread/slippage drift.

Рішення:

- run stress grid: normal spread, +25%, +50%, +100%;
- slippage sensitivity;
- session-specific cost report.

Цільові файли:

- `backtester.py`
- `mt5_tester.py`
- future `tools/execution_cost_stress.py`

Done when:

- model promotion report includes cost sensitivity.

## Priority Order

1. Score Distribution Gate.
2. Output Contamination Guard.
3. MT5 IPC Health Gate.
4. Fresh School Risk OOS after mapping fix.
5. Artifact Readiness Gate in promotion flow.
6. Mamba-2 Sidecar Feature Contract.
7. Conformal EV Lower-Bound.
8. Mamba-2 Latent State Feature Pack.

