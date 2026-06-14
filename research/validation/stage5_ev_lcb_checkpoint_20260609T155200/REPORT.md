# Stage 5 EV LCB Checkpoint

- Status: completed_research_layer_not_promoted
- Decision: Do not promote school EV LCB as hard execution filter yet; keep as research/risk-context until stronger multi-window and MT5 parity evidence.

## Implemented
- tools/audit_ev_lower_bound.py residual-quantile plus cost-stress auditor
- school EV calibrator now stores residual_q50/q65/q80 and by-regime residual quantiles
- backtester LCB policy supports residual quantile and ATR cost stress
- CLI/job payload supports school_ev_residual_quantile and school_ev_cost_stress_atr
- schoolrisk_on output filenames now include EV LCB policy tokens to avoid overwrites

## Evidence
- q50_cost_0p05_gate_coverage: ~4.63%
- q50_cost_0p05_gate_pf: ~10.98 on current OOS predictions
- q80_gate_coverage: ~0.14%, degenerate
- leave_month_out_assessment: research_only; Spearman near zero; gated PnL below baseline
