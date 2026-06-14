# Codex Response To AI Research Supervisor

Created: 2026-05-30

## 1. Chosen hypothesis

Primary: model lineage / feature-profile compatibility is the safest next priority.

Secondary: no-trade blocker audit remains useful, but only after the active model can score with the same feature assumptions used during training.

## 2. Why it has the best reward/risk

The active setup uses `mamba2_ssd_lab / mamba2_ssd_ccd_lab`, and the model is present in the modern catalog. The old audit falsely treated it as missing because it only checked the legacy `training/registry/model_registry.json`.

The real issue is feature lineage: the active feature pipeline currently exposes 150 features, while the selected Mamba-2 SSD catalog model was trained with 183 features. Recent WSL sidecar logs confirm the practical failure mode: Mamba-2 inference returned errors because prediction CSVs were missing old training features such as Gann/cycle/microstructure columns.

This has better reward/risk than changing strategy thresholds because it fixes evidence quality first. If model scoring is misaligned, backtests, live confidence, AI Exit, and scenario comparisons can all become misleading.

## 3. Exact next action completed

1. Updated the model lineage audit so it checks `models/catalog/<family>/<symbol>_<tf>_stack_status.json` in addition to the legacy registry.
2. Added catalog artifact, component, runtime, feature-set version, and feature-alignment reporting.
3. Added recent Mamba-2 WSL sidecar error inspection to the audit.
4. Patched the Mamba-2 WSL prediction bridge so missing training columns are filled with neutral `0.0` instead of crashing.
5. Added `feature_alignment` metadata to WSL sidecar prediction responses and audit metrics.
6. Restarted the WSL bridge so the running process uses the patched server code.

## 4. Files/functions changed

- `research/supervisor.py`
  - `_audit_model_lineage()` now reads the modern catalog, feature-store versions, artifact existence, and WSL sidecar audit logs.
- `serving/mamba2_wsl/server.py`
  - `predict_trading_model()` now aligns missing prediction features instead of raising an error.
- `models/sequence/wsl_mamba2_sidecar.py`
  - Active sidecar audit events now include feature-alignment details.

## 5. Tests/backtests run

- `python -m py_compile research\supervisor.py serving\mamba2_wsl\server.py models\sequence\wsl_mamba2_sidecar.py`
- Research Supervisor cycle regenerated `research/supervisor/model_lineage_audit.json`.
- WSL Mamba-2 bridge health check passed after restart:
  - `torch=2.12.0+cu130`
  - `cuda=True`
  - `device=NVIDIA GeForce RTX 3090`
- Smoke prediction with intentionally incomplete CSV succeeded:
  - `ok=True`
  - `row_count=220`
  - `device=cuda`
  - `missing_feature_count=177`
  - `fallback=missing_features_filled_with_zero`

## 6. Safety constraints

Live trading settings were not changed.

The compatibility fallback prevents crashes, but it is not a substitute for a clean model. For honest comparison, retrain a new Mamba-2 SSD model version on the current active feature profile, then compare that new frozen model against the old model on the same backtest window.
