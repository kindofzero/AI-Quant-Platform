# Score Distribution Gate Report

- Created: `2026-06-09T13:00:14+00:00`
- Verdict: `review`
- Files checked: `1`

## File Verdicts

| File | Rows | Verdict | Expected Dynamic | Errors | Warnings |
|---|---:|---|---:|---|---|
| backtest_M0043_evoff_c10_schoolrisk_on_next_gen_EURUSD_M15_20260501_20260601_trades.csv | 221 | review | 3 |  | advisory_score_constant:entry_regime_ml_confidence, advisory_score_constant:entry_ai_exit_buy_hold_probability, advisory_score_constant:entry_ai_exit_sell_hold_probability, advisory_score_constant:entry_finrl_probability |

## Dynamic Column Stats

### backtest_M0043_evoff_c10_schoolrisk_on_next_gen_EURUSD_M15_20260501_20260601_trades.csv

| Column | Count | Std | Min | P50 | Max | Unique |
|---|---:|---:|---:|---:|---:|---:|
| entry_school_ev_score_atr | 221 | 0.4358166112 | -0.776342 | 0.055535 | 2.855956 | 221 |
| entry_school_ev_lcb_atr | 221 | 0.4358166112 | -1.659401 | -0.827524 | 1.972896 | 221 |
| entry_school_risk_multiplier | 221 | 0.2418593306 | 0.500000 | 0.750000 | 1.250000 | 4 |

