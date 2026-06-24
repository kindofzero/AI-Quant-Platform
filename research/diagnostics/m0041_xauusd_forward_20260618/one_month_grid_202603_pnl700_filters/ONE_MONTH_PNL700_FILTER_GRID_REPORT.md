# XAUUSD M15 M0041 One-Month PnL > +700 Filter Grid

Created: 2026-06-18

## Scope

- Model: XAUUSD M15 / mamba2_ssd_lab / M0041
- Period: 2026-03-01..2026-04-01
- Data rule: forward only, after model training end 2026-01-01
- Deposit: 500
- Engine: backtrader
- Execution mode: M1 replay

Grid:

- risk_per_trade: 0.01..0.10
- entry_confidence_threshold: 0.05, 0.10, 0.15, 0.20, 0.25, 0.30
- wsl_mamba2_blend_weight: 0.00, 0.25, 0.50, 0.75
- filter modes: base, countertrend soft, countertrend strict, bearish score 3, bearish score 4, long only, short only

## Result Summary

- Tested cases: 1680
- Errors: 0
- Cases with PnL > +700: 412
- Cases with PnL > +700 and DD <= 15%: 44
- Cases with PnL > +700 and DD <= 20%: 72
- Cases with PnL > +700 and win rate >= 55%: 36
- Cases with PnL > +700 and win rate >= 60%: 32
- Max score among PnL > +700 cases: 70.21
- Max PnL: +2527.50

After requiring at least 20 trades:

- Cases with PnL > +700 and trades >= 20: 380
- Cases with PnL > +700, trades >= 20, and win rate >= 55%: 4
- Cases with PnL > +700, trades >= 20, win rate >= 55%, and DD <= 25%: 0
- Best win rate with trades >= 20: 55.56%, but with 99.01% drawdown and `danger_drawdown`

## Recommended Best-Score Case

- risk_per_trade: 0.04
- entry_confidence_threshold: 0.30
- wsl_mamba2_blend_weight: 0.00
- filter_mode: bearish_score4

Filter details:

- countertrend confidence ceiling: 0.35
- countertrend M15 drop ATR: 0.65
- countertrend H1 drop ATR: 0.45
- bearish min score: 4
- bearish M15 drop ATR: 0.85
- bearish H1 drop ATR: 0.55

Metrics:

- Net PnL: +871.26
- Max drawdown: 11.48%
- Score: 70.21
- Quality status: healthy
- Win rate: 50.00%
- Profit factor: 1.96
- Trades: 130
- Ending equity: 1371.26
- Countertrend blocks: 31
- Bearish overrides: 257

This is the best practical candidate because it clears PnL > +700 while keeping drawdown low and score high.

## Max PnL Case

The grid found max PnL around +2527.50, but those variants require high risk and are not the best score/drawdown tradeoff. The drawdown and sizing are too aggressive for a balanced preset.

## High Win-Rate Caveat

The only 100% win-rate PnL > +700 variants were `short_only` modes with just 1 trade and `weak_evidence` quality. They are not valid high-confidence settings.

Among statistically useful variants with at least 20 trades, the best win-rate case reached 55.56%, but only with 99.01% drawdown. Among healthy-quality variants, no PnL > +700 case reached win rate >= 55%. The best-score group had win rate around 50.00%. The requested combination of high PnL, high score, high win rate, and minimal drawdown was not available in this one-month grid.

## Artifacts

- `grid_results.csv`
- `summary.json`
- `best_objective_trades.csv`
- `best_objective_equity.csv`
