# Stage 6 Mamba2 Latent Checkpoint

- Status: completed_contract_audit_not_trading_promotion
- Decision: Mamba2 is ready as audited context artifact, not yet promoted as trading utility layer until with/without latent-state OOS ablation and MT5 parity are complete.

## Implemented
- tools/audit_mamba2_latent_state_contract.py
- latent schema hash from feature_columns, target, sequence_length, d_model, max_windows
- required runtime output contract for mamba2_state/probability/uncertainty/embedding_norm
- artifact existence and request/result feature-count consistency checks

## Evidence
- latest 5 sidecar results passed contract audit
- CUDA device confirmed in sidecar results
- feature schema hashes differ across trainings, so ablations must be schema-hash scoped
