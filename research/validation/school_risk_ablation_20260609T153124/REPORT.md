# School Risk Ablation Report

- Plan: `D:\MT5_robot\017_CatBoost\research\validation\clean_oos_20260609T151006_549ce497.json`
- Jobs summarized: 12
- Paired comparisons: 6

## Comparisons

| Model | Symbol | Window | dPnL ON-OFF | dPF ON-OFF | dDD ON-OFF | ON score std |
|---|---|---:|---:|---:|---:|---:|
| M0041 | XAUUSD | 2026-03-01..2026-04-01 | 756.388597 | 0.669188 | -0.084883 | 0.464926 |
| M0041 | XAUUSD | 2026-04-01..2026-05-01 | 886.789525 | 0.304090 | -0.034932 | 0.420842 |
| M0041 | XAUUSD | 2026-05-01..2026-06-01 | 466.659706 | 0.252894 | -0.046760 | 0.429393 |
| M0043 | EURUSD | 2026-03-01..2026-04-01 | 841.319277 | 0.239254 | -0.120088 | 0.439572 |
| M0043 | EURUSD | 2026-04-01..2026-05-01 | 350.122775 | 0.188979 | -0.072634 | 0.428485 |
| M0043 | EURUSD | 2026-05-01..2026-06-01 | 252.934655 | 0.306100 | -0.097003 | 0.436806 |

## Notes

- Negative dDD means school-risk ON reduced drawdown.
- This report is Python-only unless MT5 parity is attached separately.
