# Stage 7 Director Contract Checkpoint

- Status: completed_contract_audit_not_retrained
- Decision: Ready to train Director V2 only after MT5 parity and no-contamination OOS are restored; do not replace current director yet.

## Implemented
- tools/audit_director_decision_contract.py
- required input schema for Director V2
- diagnostics for final/director mismatch and model disagreement

## Evidence
- contract passed on 4864 OOS trade rows
- director_final_mismatch_rate ~0.2607
- mean_model_agreement ~0.7969
- optional specialist columns present: 8
