# Score Distribution Gate Report

- Created: `2026-06-09T12:38:03+00:00`
- Verdict: `blocked`
- Files checked: `6`

## File Verdicts

| File | Rows | Verdict | Expected Dynamic | Errors | Warnings |
|---|---:|---|---:|---|---|
| backtest_M0041_evoff_mamba2_ssd_lab_XAUUSD_M15_20260301_20260401_schoolrisk_on_trades.csv | 251 | blocked | 3 | expected_dynamic_score_constant:entry_school_ev_score_atr, expected_dynamic_score_constant:entry_school_ev_lcb_atr, expected_dynamic_score_constant:entry_school_risk_multiplier | advisory_score_constant:entry_regime_ml_confidence, advisory_score_constant:entry_ai_exit_buy_hold_probability, advisory_score_constant:entry_ai_exit_sell_hold_probability, advisory_score_constant:entry_finrl_probability |
| backtest_M0041_evoff_mamba2_ssd_lab_XAUUSD_M15_20260401_20260501_schoolrisk_on_trades.csv | 247 | blocked | 3 | expected_dynamic_score_constant:entry_school_ev_score_atr, expected_dynamic_score_constant:entry_school_ev_lcb_atr, expected_dynamic_score_constant:entry_school_risk_multiplier | advisory_score_constant:entry_regime_ml_confidence, advisory_score_constant:entry_ai_exit_buy_hold_probability, advisory_score_constant:entry_ai_exit_sell_hold_probability, advisory_score_constant:entry_finrl_probability |
| backtest_M0041_evoff_mamba2_ssd_lab_XAUUSD_M15_20260501_20260601_schoolrisk_on_trades.csv | 260 | blocked | 3 | expected_dynamic_score_constant:entry_school_ev_score_atr, expected_dynamic_score_constant:entry_school_ev_lcb_atr, expected_dynamic_score_constant:entry_school_risk_multiplier | advisory_score_constant:entry_regime_ml_confidence, advisory_score_constant:entry_ai_exit_buy_hold_probability, advisory_score_constant:entry_ai_exit_sell_hold_probability, advisory_score_constant:entry_finrl_probability |
| backtest_M0043_evoff_next_gen_EURUSD_M15_20260301_20260401_schoolrisk_on_trades.csv | 235 | blocked | 3 | expected_dynamic_score_constant:entry_school_ev_score_atr, expected_dynamic_score_constant:entry_school_ev_lcb_atr, expected_dynamic_score_constant:entry_school_risk_multiplier | advisory_score_constant:entry_regime_ml_confidence, advisory_score_constant:entry_ai_exit_buy_hold_probability, advisory_score_constant:entry_ai_exit_sell_hold_probability, advisory_score_constant:entry_finrl_probability |
| backtest_M0043_evoff_next_gen_EURUSD_M15_20260401_20260501_schoolrisk_on_trades.csv | 201 | blocked | 3 | expected_dynamic_score_constant:entry_school_ev_score_atr, expected_dynamic_score_constant:entry_school_ev_lcb_atr, expected_dynamic_score_constant:entry_school_risk_multiplier | advisory_score_constant:entry_regime_ml_confidence, advisory_score_constant:entry_ai_exit_buy_hold_probability, advisory_score_constant:entry_ai_exit_sell_hold_probability, advisory_score_constant:entry_finrl_probability |
| backtest_M0043_evoff_next_gen_EURUSD_M15_20260501_20260601_schoolrisk_on_trades.csv | 218 | blocked | 3 | expected_dynamic_score_constant:entry_school_ev_score_atr, expected_dynamic_score_constant:entry_school_ev_lcb_atr, expected_dynamic_score_constant:entry_school_risk_multiplier | advisory_score_constant:entry_regime_ml_confidence, advisory_score_constant:entry_ai_exit_buy_hold_probability, advisory_score_constant:entry_ai_exit_sell_hold_probability, advisory_score_constant:entry_finrl_probability |

## Dynamic Column Stats

### backtest_M0041_evoff_mamba2_ssd_lab_XAUUSD_M15_20260301_20260401_schoolrisk_on_trades.csv

| Column | Count | Std | Min | P50 | Max | Unique |
|---|---:|---:|---:|---:|---:|---:|
| entry_school_ev_score_atr | 251 | 0.0000000000 | 0.145941 | 0.145941 | 0.145941 | 1 |
| entry_school_ev_lcb_atr | 251 | 0.0000000000 | -0.737118 | -0.737118 | -0.737118 | 1 |
| entry_school_risk_multiplier | 251 | 0.0000000000 | 0.750000 | 0.750000 | 0.750000 | 1 |

### backtest_M0041_evoff_mamba2_ssd_lab_XAUUSD_M15_20260401_20260501_schoolrisk_on_trades.csv

| Column | Count | Std | Min | P50 | Max | Unique |
|---|---:|---:|---:|---:|---:|---:|
| entry_school_ev_score_atr | 247 | 0.0000000000 | 0.145941 | 0.145941 | 0.145941 | 1 |
| entry_school_ev_lcb_atr | 247 | 0.0000000000 | -0.737118 | -0.737118 | -0.737118 | 1 |
| entry_school_risk_multiplier | 247 | 0.0000000000 | 0.750000 | 0.750000 | 0.750000 | 1 |

### backtest_M0041_evoff_mamba2_ssd_lab_XAUUSD_M15_20260501_20260601_schoolrisk_on_trades.csv

| Column | Count | Std | Min | P50 | Max | Unique |
|---|---:|---:|---:|---:|---:|---:|
| entry_school_ev_score_atr | 260 | 0.0000000000 | 0.145941 | 0.145941 | 0.145941 | 1 |
| entry_school_ev_lcb_atr | 260 | 0.0000000000 | -0.737118 | -0.737118 | -0.737118 | 1 |
| entry_school_risk_multiplier | 260 | 0.0000000000 | 0.750000 | 0.750000 | 0.750000 | 1 |

### backtest_M0043_evoff_next_gen_EURUSD_M15_20260301_20260401_schoolrisk_on_trades.csv

| Column | Count | Std | Min | P50 | Max | Unique |
|---|---:|---:|---:|---:|---:|---:|
| entry_school_ev_score_atr | 235 | 0.0000000000 | 0.145941 | 0.145941 | 0.145941 | 1 |
| entry_school_ev_lcb_atr | 235 | 0.0000000000 | -0.737118 | -0.737118 | -0.737118 | 1 |
| entry_school_risk_multiplier | 235 | 0.0000000000 | 0.750000 | 0.750000 | 0.750000 | 1 |

### backtest_M0043_evoff_next_gen_EURUSD_M15_20260401_20260501_schoolrisk_on_trades.csv

| Column | Count | Std | Min | P50 | Max | Unique |
|---|---:|---:|---:|---:|---:|---:|
| entry_school_ev_score_atr | 201 | 0.0000000000 | 0.145941 | 0.145941 | 0.145941 | 1 |
| entry_school_ev_lcb_atr | 201 | 0.0000000000 | -0.737118 | -0.737118 | -0.737118 | 1 |
| entry_school_risk_multiplier | 201 | 0.0000000000 | 0.750000 | 0.750000 | 0.750000 | 1 |

### backtest_M0043_evoff_next_gen_EURUSD_M15_20260501_20260601_schoolrisk_on_trades.csv

| Column | Count | Std | Min | P50 | Max | Unique |
|---|---:|---:|---:|---:|---:|---:|
| entry_school_ev_score_atr | 218 | 0.0000000000 | 0.145941 | 0.145941 | 0.145941 | 1 |
| entry_school_ev_lcb_atr | 218 | 0.0000000000 | -0.737118 | -0.737118 | -0.737118 | 1 |
| entry_school_risk_multiplier | 218 | 0.0000000000 | 0.750000 | 0.750000 | 0.750000 | 1 |

