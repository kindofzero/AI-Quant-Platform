# EV Lower-Bound Audit ev_lcb_audit_20260609T154332_2834f8

- Pattern: `backtest_M004*_evoff_c10_schoolrisk_on_*_20260*01_20260*01_trades.csv`
- Score: `entry_school_ev_score_atr`
- Residual group: `entry_market_regime`
- Residual quantile: 0.65

## Baseline

- Rows: 1448
- Net PnL: 9007.025339
- PF: 1.537302
- Mean return ATR: 0.145923

## LCB Stress Gates

| Cost ATR | Coverage | Rows | Net PnL | PF | Win Rate | Mean Return ATR |
|---:|---:|---:|---:|---:|---:|---:|
| 0.0000 | 0.0152 | 22 | 2667.544737 | 16.263091 | 0.8636 | 3.758813 |
| 0.0200 | 0.0152 | 22 | 2667.544737 | 16.263091 | 0.8636 | 3.758813 |
| 0.0500 | 0.0131 | 19 | 2602.941380 | 21.916471 | 0.8947 | 4.246904 |
| 0.1000 | 0.0124 | 18 | 2596.313728 | 21.863214 | 0.8889 | 4.471429 |

## Interpretation

- The gate is deployable only if coverage is not degenerate and stressed PF/mean return remain robust across months.
- This is an audit layer; it does not alter live risk until wired into the runtime policy.
