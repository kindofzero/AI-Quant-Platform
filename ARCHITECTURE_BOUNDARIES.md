# Architecture Boundaries

This project is moving away from implicit GUI-driven side effects toward explicit, testable boundaries. Keep changes small and guarded by smoke tests.

## Core Boundaries

- `main.py`: desktop application facade and backward-compatible CLI entrypoints.
- `training/orchestrator_guard.py`: pre-training guardrail for recovery, fingerprint, and unsafe acceleration settings.
- `training_fingerprint.py`: stable hash for manifest + training parameters. Use this before cache reuse or manual resume.
- `feature_contract.py`: model/runtime feature schema contract. Deployable inference must not silently zero-fill missing features.
- `model_artifact_health.py`: version activation gate. Missing artifacts, fallback statuses, missing model number, and broken feature contracts block activation.
- `.runtime/*_audit.py`: reproducible local audits that can run without opening GUI windows.

## Non-Negotiable Gates

- Frozen deployable backtests must stay separated from research refit backtests.
- Feature causality audit must pass before changing feature builders.
- Feature contract hash, columns, and order must match for deployable inference.
- Artifact health must pass before model activation.
- Training auto-resume stays disabled; resume is manual and must carry a training fingerprint.
- Cache reuse is allowed only when manifest hash and training fingerprint match.

## Deferred Refactors

- Do not split the full GUI/core process until the current backtest/live parity gates are green.
- Do not replace the live loop with asyncio until MT5 connector calls are isolated behind a worker boundary.
- Do not introduce MLflow/W&B as a hard dependency; local JSON/CSV ledgers remain the source of truth until the model registry is stable.
