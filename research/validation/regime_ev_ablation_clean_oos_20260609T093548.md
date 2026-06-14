# Regime EV Ablation Clean OOS - 2026-06-09

Plan: `D:\MT5_robot\017_CatBoost\research\validation\clean_oos_20260609T093548_3f43145b.json`

## Aggregate

| Model | EV | Python PnL | Python avg PF | Python max DD | Python trades | MT5 PnL | MT5 avg PF | MT5 max DD raw | MT5 trades | EV blocked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0041 XAUUSD mamba2_ssd_lab | evon | 813.55 | 1.20 | 0.925 | 382 | 547.47 | 1.09 | 24.42 | 569 | 2397 |
| M0041 XAUUSD mamba2_ssd_lab | evoff | 2882.96 | 1.28 | 0.359 | 758 | 2537.49 | 1.21 | 27.71 | 963 | 0 |
| M0043 EURUSD next_gen | evon | 2833.40 | 1.40 | 0.426 | 391 | -2411.22 | 0.73 | 56.77 | 777 | 1959 |
| M0043 EURUSD next_gen | evoff | 2700.25 | 1.29 | 0.314 | 654 | -2521.63 | 0.77 | 62.74 | 987 | 0 |

## Monthly Rows

| Model | Month | EV | Py PnL | Py PF | Py DD | Py Trades | MT5 PnL | MT5 PF | MT5 DD raw | MT5 Trades | EV blocked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0041 XAUUSD | 2026-03 | evon | 1863.50 | 1.87 | 0.228 | 115 | 576.81 | 1.27 | 18.98 | 201 | 926 |
| M0041 XAUUSD | 2026-04 | evon | 148.48 | 1.05 | 0.333 | 123 | 427.16 | 1.22 | 22.93 | 178 | 752 |
| M0041 XAUUSD | 2026-05 | evon | -1198.43 | 0.69 | 0.925 | 144 | -456.50 | 0.78 | 24.42 | 190 | 719 |
| M0041 XAUUSD | 2026-03 | evoff | 1944.61 | 1.53 | 0.248 | 251 | 1407.65 | 1.35 | 27.71 | 339 | 0 |
| M0041 XAUUSD | 2026-04 | evoff | -450.45 | 0.90 | 0.359 | 247 | 497.26 | 1.12 | 23.34 | 313 | 0 |
| M0041 XAUUSD | 2026-05 | evoff | 1388.81 | 1.42 | 0.112 | 260 | 632.58 | 1.16 | 13.14 | 311 | 0 |
| M0043 EURUSD | 2026-03 | evon | -161.33 | 0.95 | 0.426 | 137 | -331.05 | 0.91 | 26.72 | 250 | 677 |
| M0043 EURUSD | 2026-04 | evon | 1884.17 | 1.83 | 0.270 | 121 | -972.76 | 0.67 | 54.46 | 272 | 649 |
| M0043 EURUSD | 2026-05 | evon | 1110.56 | 1.43 | 0.183 | 133 | -1107.41 | 0.61 | 56.77 | 255 | 633 |
| M0043 EURUSD | 2026-03 | evoff | -108.45 | 0.98 | 0.314 | 235 | -395.34 | 0.92 | 29.38 | 345 | 0 |
| M0043 EURUSD | 2026-04 | evoff | 2010.87 | 1.68 | 0.111 | 201 | -934.00 | 0.75 | 57.40 | 333 | 0 |
| M0043 EURUSD | 2026-05 | evoff | 797.82 | 1.21 | 0.285 | 218 | -1192.29 | 0.64 | 62.74 | 309 | 0 |

## Interpretation

- M0041 EV ON reduces trades strongly but damages May 2026; not promotion-ready as a fixed filter.
- M0043 EV ON improves Python May and slightly improves MT5 total loss, but MT5 remains negative across March-May; root issue is execution/parity/regime mismatch, not only entry filtering.
- Current EV formula should be treated as an auditable factor candidate. Next step is to learn/calibrate EV by regime from clean OOS residuals instead of using static reward/loss factors.
