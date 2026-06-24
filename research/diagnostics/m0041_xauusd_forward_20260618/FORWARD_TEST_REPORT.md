# XAUUSD M15 M0041 Forward Test

Created: 2026-06-18

## Scope

- Model: XAUUSD M15 / mamba2_ssd_lab / M0041
- Active version: `models/versions/mamba2_ssd_lab/XAUUSD_M15/20260604211753_hybrid_quant_smc_lab_disabled/version_status.json`
- Training window from status: 2023-01-01..2026-01-01
- Forward months tested: 2026-02, 2026-03, 2026-04, 2026-05
- Engine: Python backtest, backtrader, M1 replay
- Model identity guard: `expected_model_id=M0041`

## Forward Baseline

Preset:

- deposit: 500
- risk_per_trade: 0.02
- lot_mode: auto
- entry_confidence_threshold: 0.10 and 0.15
- wsl_mamba2_blend_weight: 0.0
- regime_ev_filter_enabled: false

Result:

- Total trades: 40 across 4 months
- Valid months with at least 20 trades: 0
- Total net PnL: -337.58
- Average win rate: 54.82%
- Finite average PF: 0.44
- Worst monthly drawdown: 54.38%
- Profitable months: 1/4
- Average score: 4.97

## Exact M0041 Control Profile

Preset from `backtest_validation.settings` in the model status:

- deposit: 2000
- risk_per_trade: 0.04
- lot_mode: auto
- entry_confidence_threshold: 0.10
- wsl_mamba2_blend_weight: 0.25
- regime_ev_filter_enabled: false

Result:

- Total trades: 40 across 4 months
- Valid months with at least 20 trades: 0
- Total net PnL: -2700.62
- Average win rate: 54.82%
- Finite average PF: 0.44
- Worst monthly drawdown: 108.76%
- Profitable months: 1/4
- Average score: 5.91

## Defensive Sweep

Period: 2026-02-01..2026-06-01

Tested 320 combinations across entry confidence, countertrend filters, and bearish reversal overrides.

Result:

- Cases with trades >= 20: 0
- Cases with positive PnL and trades >= 20: 0
- Cases with positive PnL, trades >= 20, and DD <= 10%: 0
- Cases with win rate >= 70%: 0
- Best PnL case: +54.68 on 6 trades, win rate 50.00%, PF 4.57, DD 2.45%

## Runtime Findings

The model runs, but the forward inference log repeatedly shows degraded deep-stack behavior:

- `WSLMamba2SequenceSidecar.predict_probabilities()` rejects `allow_refit_if_missing`.
- TFT inference falls back because saved weights do not match the current `TorchTFTClassifier` shape.
- Feature contract is degraded by exact feature-column hash drift.

These warnings do not crash the test, but they mean the active M0041 stack is not being replayed in a fully clean state.

## Verdict

M0041 does not pass forward validation after 2026-01-01. The old strong results are from pre-2026/control windows and do not transfer to the tested forward months. Increasing risk only scales loss and drawdown; it does not fix signal quality. Defensive filters can reduce drawdown but collapse trade count below statistical usefulness.

Recommended next action: do not promote M0041 for XAUUSD live use from these forward results. First repair the deep-stack inference compatibility and feature-contract drift, then retrain or revalidate on a walk-forward split ending before 2026-02 with Feb-May 2026 held out.

## 2026-06-18 Runtime Compatibility Fix Follow-up

Two inference compatibility issues were fixed and retested:

- Mamba sidecars now accept the common `allow_refit_if_missing` runtime flag.
- Legacy TFT bundles now infer `num_layers` from `temporal.weight_ih_l*` keys, preventing false missing-key fallback.

After this fix, M0041 produced materially more trades on Feb-May 2026. Baseline `deposit=500`, `risk_per_trade=0.02`, `entry_confidence_threshold=0.10`, `wsl_mamba2_blend_weight=0.25`:

- Total trades: 506
- Total net PnL: +126.33
- Average win rate: 47.57%
- Finite average PF: 1.10
- Worst monthly drawdown: 50.28%
- Profitable months: 2/4
- Average score: 25.08

## PnL > +300 Target Preset

The least aggressive tested preset that reached absolute net PnL above +300 was:

- deposit: 4000
- risk_per_trade: 0.008
- lot_mode: auto
- entry_confidence_threshold: 0.10
- wsl_mamba2_blend_weight: 0.25

Forward result on 2026-02-01..2026-06-01:

- Total trades: 506
- Total net PnL: +404.26
- Average win rate: 47.57%
- Finite average PF: 1.10
- Worst monthly drawdown: 20.14%
- Profitable months: 2/4
- Average score: 26.86

Preset file: `settings_preset_m0041_xauusd_pnl300_forward.json`.

This meets the requested absolute PnL target, but it still is not an 80-score or high-win-rate setup. The profit comes from sizing/capital scaling after inference compatibility fixes, while signal quality remains marginal.
