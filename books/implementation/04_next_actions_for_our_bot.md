# Next Actions For Our Bot

## Immediate Next Step

Re-run clean OOS after the School Risk Multiplier feature-mapping fix. The previous OOS sweep showed a constant EV score, so it is not valid evidence for a regime-aware risk overlay.

Operational guide:

- `05_codex_self_guide_ua.md` - how Codex should reason before changing this platform.
- `06_program_fix_backlog_ua.md` - prioritized fix backlog for validation, Mamba-2 contracts, EV lower-bound, and execution risk.
- `07_master_execution_plan_ua.md` - staged execution plan from evidence gates to Mamba-2 latent state and portfolio governance.

## Research Upgrades

## 1. Mamba-2 Latent State Prototype

Build a small prototype that produces:

- `mamba2_state_0..N`
- `mamba2_trend_prob`
- `mamba2_chop_prob`
- `mamba2_vol_expansion_prob`
- `mamba2_regime_embedding_norm`

Then feed these into CatBoost/XGBoost meta and EV models.

## 2. School Factors As Testable Signals

Keep Gann/Cowan factors, but treat them as falsifiable features:

- factor attribution
- bucket spread
- monotonicity check
- per-regime effect
- decay audit

## 3. EV Lower-Bound Instead Of Profit Optimization

Use:

```text
ev_lcb = predicted_ev_atr - residual_penalty_by_regime
```

Risk multiplier:

```text
if ev_lcb <= 0: reduce or block
if ev_lcb > 0 and regime stable: normal risk
if ev_lcb strongly positive and drawdown low: higher but capped risk
```

## 4. Model Ensemble

Candidate ensemble:

- CatBoost for tabular school/regime factors
- Mamba-2 for sequence state
- PatchTST/iTransformer as sequence baselines
- conformal model for uncertainty
- rule-based risk governor as final safety layer

## 5. Production Gate

No new model goes live until:

- Python OOS passes
- MT5 OOS matches
- score dispersion is non-constant
- multiplier distribution is non-degenerate
- drawdown improves or tail loss improves
- model survives at least one adverse month
