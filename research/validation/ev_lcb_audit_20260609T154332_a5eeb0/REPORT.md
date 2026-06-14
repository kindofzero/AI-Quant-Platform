# EV Lower-Bound Audit ev_lcb_audit_20260609T154332_a5eeb0

- Pattern: `backtest_M004*_evoff_c10_schoolrisk_on_*_20260*01_20260*01_trades.csv`
- Score: `entry_school_ev_score_atr`
- Residual group: `entry_market_regime`
- Residual quantile: 0.50

## Baseline

- Rows: 1448
- Net PnL: 9007.025339
- PF: 1.537302
- Mean return ATR: 0.145923

## LCB Stress Gates

| Cost ATR | Coverage | Rows | Net PnL | PF | Win Rate | Mean Return ATR |
|---:|---:|---:|---:|---:|---:|---:|
| 0.0000 | 0.0573 | 83 | 5797.868977 | 7.838025 | 0.8072 | 2.168070 |
| 0.0200 | 0.0518 | 75 | 5734.578852 | 8.221795 | 0.8400 | 2.371371 |
| 0.0500 | 0.0463 | 67 | 5503.614877 | 10.976539 | 0.8358 | 2.545128 |
| 0.1000 | 0.0421 | 61 | 5454.972974 | 15.207902 | 0.8689 | 2.772199 |

## Interpretation

- The gate is deployable only if coverage is not degenerate and stressed PF/mean return remain robust across months.
- This is an audit layer; it does not alter live risk until wired into the runtime policy.
