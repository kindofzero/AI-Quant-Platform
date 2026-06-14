# Clean OOS Python vs MT5 Parity Matrix

- Plan: `D:\MT5_robot\017_CatBoost\research\validation\clean_oos_20260609T193144_c2b9c964.json`
- Clean-room verdict: `blocked`
- Active mutating processes: `1`

## Model Summary

| Model | Windows | Clean finished | MT5 positive | Execution blocked | Integrity blocked | Main reasons |
|---|---:|---:|---:|---:|---:|---|
| M0039:EURUSD:M15:mamba2_ssd_lab | 3 | 1 | 0 | 2 | 2 | job_status_failed:1, job_status_running:1, missing_compare_artifact:1, mt5_drawdown_above_25pct:1, mt5_non_positive_pnl:2, mt5_profit_factor_below_1:2, pnl_sign_flip:1, trade_count_gap_gt_15pct:2 |
| M0041:XAUUSD:M15:mamba2_ssd_lab | 3 | 1 | 2 | 2 | 2 | job_status_failed:1, job_status_queued:1, missing_compare_artifact:1, trade_count_gap_gt_15pct:2, unexpected_outputs_changed:1 |
| M0043:EURUSD:M15:next_gen | 3 | 0 | 0 | 1 | 3 | job_status_failed:3, missing_compare_artifact:2, mt5_drawdown_above_25pct:1, mt5_non_positive_pnl:1, mt5_profit_factor_below_1:1, pnl_sign_flip:1, trade_count_gap_gt_15pct:1, unexpected_outputs_changed:1 |

## Window Matrix

| Model | Window | Job | Integrity | Execution | Py PnL | MT5 PnL | Py PF | MT5 PF | MT5 DD | Reasons |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| M0039 EURUSD | 2026-03-01..2026-04-01 | running | blocked | blocked | -1056.86 | -258.66 | 0.744 | 0.620 | 21.14 | job_status_running, trade_count_gap_gt_15pct, mt5_profit_factor_below_1, mt5_non_positive_pnl |
| M0039 EURUSD | 2026-04-01..2026-05-01 | failed | blocked | - | 0.00 | 0.00 | 0.000 | 0.000 | 0.00 | missing_compare_artifact, job_status_failed |
| M0039 EURUSD | 2026-05-01..2026-06-01 | finished | passed | blocked | 1802.32 | -139.03 | 1.696 | 0.940 | 40.58 | pnl_sign_flip, trade_count_gap_gt_15pct, mt5_profit_factor_below_1, mt5_drawdown_above_25pct, mt5_non_positive_pnl |
| M0041 XAUUSD | 2026-03-01..2026-04-01 | failed | blocked | blocked | 1843.05 | 4058.59 | 1.556 | 2.040 | 22.83 | unexpected_outputs_changed, job_status_failed, trade_count_gap_gt_15pct |
| M0041 XAUUSD | 2026-04-01..2026-05-01 | finished | passed | blocked | 328.98 | 492.30 | 1.079 | 1.200 | 21.16 | trade_count_gap_gt_15pct |
| M0041 XAUUSD | 2026-05-01..2026-06-01 | queued | blocked | - | 0.00 | 0.00 | 0.000 | 0.000 | 0.00 | missing_compare_artifact, job_status_queued |
| M0043 EURUSD | 2026-03-01..2026-04-01 | failed | blocked | - | 0.00 | 0.00 | 0.000 | 0.000 | 0.00 | missing_compare_artifact, job_status_failed |
| M0043 EURUSD | 2026-04-01..2026-05-01 | failed | blocked | - | 0.00 | 0.00 | 0.000 | 0.000 | 0.00 | missing_compare_artifact, job_status_failed |
| M0043 EURUSD | 2026-05-01..2026-06-01 | failed | blocked | blocked | 912.01 | -465.96 | 1.275 | 0.810 | 38.31 | unexpected_outputs_changed, job_status_failed, pnl_sign_flip, trade_count_gap_gt_15pct, mt5_profit_factor_below_1, mt5_drawdown_above_25pct, mt5_non_positive_pnl |

## Active Mutating Processes

- PID `26796` `python.exe`: `C:\Users\kindo\AppData\Local\Programs\Python\Python311\python.exe main.py --mode train-stack --manifest-path D:\MT5_robot\017_CatBoost\models\versions\mamba2_ssd_lab\EURUSD_M15\20260604092053_mamba2_ssd_state_space_rl_disabled\metadata\source_manifest_path.json --symbols EURUSD --timeframe M15 --config D:\MT5_robot\017_CatBoost\.runtime\replay_training_configs\M0039_EURUSD_replay_config.json`
