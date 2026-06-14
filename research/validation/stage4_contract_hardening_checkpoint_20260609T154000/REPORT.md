# Stage 4 Contract Hardening Checkpoint

- Status: completed_initial_contract_hardening

## Changes
- feature_contract_v2 adds runtime_semantic_hash
- runtime semantic flags captured for stack_family, sequence_backend, sequence_length, foundation runtime
- post-score context flags captured for regime EV, school factor context, school risk multiplier, portfolio risk overlay
- Mamba2 sidecar schema captured for enabled, sequence_length, d_model, blend_weight, bridge_distro
- backtest integrity fails on runtime_semantic_hash mismatch
- artifact health warns when a feature contract lacks runtime semantic metadata

## Tests
- python -m py_compile feature_contract.py main.py model_artifact_health.py
- semantic mismatch smoke: same feature_profile_hash, different runtime_semantic_hash, validation failed

## Residual Risks
- existing active catalog contracts are legacy v1 and will warn until models are retrained or status files are migrated
- MT5 parity remains blocked by duplicate target terminal root
