# XAUUSD M15 M0041 One-Month Forward Grid

Created: 2026-06-18

## Scope

- Model: XAUUSD M15 / mamba2_ssd_lab / M0041
- Period: 2026-03-01..2026-04-01
- Data rule: forward only, after model training end 2026-01-01
- Deposit: 500
- Engine: backtrader
- Execution mode: M1 replay
- Grid:
  - risk_per_trade: 0.01, 0.02, 0.03, 0.04, 0.05
  - entry_confidence_threshold: 0.05, 0.10, 0.15, 0.20
  - wsl_mamba2_blend_weight: 0.00, 0.25, 0.50

## Result Summary

- Tested cases: 60
- Errors: 0
- Cases with PnL > +300: 48
- Cases with PnL > +300 and DD <= 25%: 12
- Best net PnL: +937.10
- Lowest DD among PnL > +300 cases: 24.46%

## Recommended Balanced Case

- risk_per_trade: 0.02
- entry_confidence_threshold: 0.10
- wsl_mamba2_blend_weight: 0.00

Metrics:

- Net PnL: +374.84
- Max drawdown: 24.46%
- Score: 54.07
- Quality status: healthy
- Win rate: 50.75%
- Profit factor: 1.71
- Trades: 134
- Ending equity: 874.84

This is the best practical setting from the grid because it reaches PnL > +300 while staying below 25% drawdown.

## Max PnL Case

- risk_per_trade: 0.05
- entry_confidence_threshold: 0.05
- wsl_mamba2_blend_weight: 0.00

Metrics:

- Net PnL: +937.10
- Max drawdown: 49.13%
- Score: 60.00
- Quality status: danger_drawdown
- Win rate: 50.75%
- Profit factor: 1.71
- Trades: 134
- Ending equity: 1437.10

This case maximizes PnL but is too aggressive for deployment due to drawdown.

## Notes

Entry thresholds in the tested 0.05..0.20 range had little effect for the strongest WSL 0.00 cases because the accepted signal set was effectively unchanged.

Increasing WSL blend to 0.25 or 0.50 did not improve this month. WSL 0.00 had the best max PnL and the same best drawdown among PnL > +300 cases.

Artifacts:

- `grid_results.csv`
- `summary.json`
- `best_trades.csv`
- `best_equity.csv`
