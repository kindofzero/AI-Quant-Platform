# EV Lower-Bound Audit ev_lcb_audit_20260609T154126

- Pattern: `backtest_M004*_evoff_c10_schoolrisk_on_*_20260*01_20260*01_trades.csv`
- Score: `entry_school_ev_score_atr`
- Residual group: `entry_market_regime`
- Residual quantile: 0.80

## Baseline

- Rows: 1448
- Net PnL: 9007.025339
- PF: 1.537302
- Mean return ATR: 0.145923

## LCB Stress Gates

| Cost ATR | Coverage | Rows | Net PnL | PF | Win Rate | Mean Return ATR |
|---:|---:|---:|---:|---:|---:|---:|
| 0.0000 | 0.0014 | 2 | 777.930470 | inf | 1.0000 | 12.057922 |
| 0.0200 | 0.0014 | 2 | 777.930470 | inf | 1.0000 | 12.057922 |
| 0.0500 | 0.0014 | 2 | 777.930470 | inf | 1.0000 | 12.057922 |
| 0.1000 | 0.0014 | 2 | 777.930470 | inf | 1.0000 | 12.057922 |

## Interpretation

- The gate is deployable only if coverage is not degenerate and stressed PF/mean return remain robust across months.
- This is an audit layer; it does not alter live risk until wired into the runtime policy.
