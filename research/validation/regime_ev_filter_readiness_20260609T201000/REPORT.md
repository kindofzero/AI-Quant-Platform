# Regime-Aware EV Filter Readiness

- Matrix: `D:\MT5_robot\017_CatBoost\research\validation\clean_oos_parity_matrix_20260609T195500\summary.json`
- Verdict: `blocked`
- Clean rows: `2`
- Dirty rows: `7`

## Reasons

- `clean_room_verdict_not_passed`
- `active_mutating_processes_present`
- `dirty_or_incomplete_rows:7`
- `insufficient_model_coverage:5`

## Model Coverage

| Model | Windows | Clean | MT5 positive | PF>=1 | Sign flips | Max MT5 DD |
|---|---:|---:|---:|---:|---:|---:|
| M0039:EURUSD:M15:mamba2_ssd_lab | 3 | 1 | 0 | 0 | 1 | 40.58 |
| M0041:XAUUSD:M15:mamba2_ssd_lab | 3 | 1 | 2 | 2 | 0 | 22.83 |
| M0043:EURUSD:M15:next_gen | 3 | 0 | 0 | 0 | 1 | 38.31 |

## Filter Contract

- Target: `MT5 EV lower bound after costs, slippage, broker rejection, and drawdown stress`
- Accept rule: `accept_signal only if EV_LCB_MT5 > 0 and regime drift/portfolio heat gates pass`
