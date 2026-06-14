# School Risk Multiplier v1 Debug Report

- Run id: `school_risk_multiplier_v1_debug_20260609T100219`
- Generated: `2026-06-09T10:02:20+00:00`
- EV model: `D:\MT5_robot\017_CatBoost\research\validation\school_factor_ev_20260609T112828\school_factor_ev_model.joblib`
- Pair summary CSV: `D:\MT5_robot\017_CatBoost\research\validation\school_risk_multiplier_v1_debug_20260609T100219\paired_schoolrisk_legacy_static_overlay.csv`

## Finding

The first School Risk Multiplier v1 OOS sweep was not a valid EV-aware overlay test. The calibrated model was trained on trade-context columns named `entry_gann_*` / `entry_cowan_*`, while the backtest scoring frame contains post-score context columns named `gann_*` / `cowan_*` before trades are materialized. Missing expected features were imputed, causing a constant EV score and a static `0.75x` risk haircut.

## Patch Validation

- Constant pre-fix ON score observed in saved OOS files: `0.1459` with multiplier `0.75` for every trade.
- Post-fix mapping smoke test rows: `218`
- Post-fix score range: `-0.9436` to `2.8328`
- Post-fix median / p75: `0.0783` / `0.4006`
- Unique rounded scores after mapping: `216`
- All-null features after mapping: `0`

## Legacy Static Overlay Summary

| Model | Symbol | Window | Confidence | OFF PnL | ON PnL | dPnL | OFF DD | ON DD | dDD | OFF Trades | ON Trades | ON Score Std |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0043 | EURUSD | 20260301-20260401 | baseline_context_mismatch | -244.95 | -81.34 | 163.61 | 0.4820 | 0.2441 | -0.2379 | 221 | 235 | 0.000000 |
| M0043 | EURUSD | 20260401-20260501 | baseline_context_mismatch | 1509.96 | 1508.16 | -1.81 | 0.2305 | 0.0929 | -0.1376 | 210 | 201 | 0.000000 |
| M0043 | EURUSD | 20260501-20260601 | paired_context_valid_pre_fix | 797.82 | 598.36 | -199.45 | 0.2849 | 0.2303 | -0.0546 | 218 | 218 | 0.000000 |
| M0041 | XAUUSD | 20260301-20260401 | baseline_context_mismatch | 1944.61 | 1458.46 | -486.15 | 0.2481 | 0.1979 | -0.0502 | 251 | 251 | 0.000000 |
| M0041 | XAUUSD | 20260401-20260501 | baseline_context_mismatch | -450.45 | -337.84 | 112.61 | 0.3588 | 0.2737 | -0.0852 | 247 | 247 | 0.000000 |
| M0041 | XAUUSD | 20260501-20260601 | baseline_context_mismatch | 1388.81 | 1041.61 | -347.20 | 0.1120 | 0.0953 | -0.0167 | 260 | 260 | 0.000000 |

## Interpretation

- The saved ON files mostly show reduced exposure rather than intelligent selection: every trade received `0.75x`, and `entry_school_ev_score_atr` had zero dispersion.
- The apparent drawdown/PnL changes are still useful as a static haircut baseline, but they cannot validate a regime-aware EV filter.
- The fixed feature adapter now allows a real EV distribution, so the next required evidence is a fresh 6-window clean OOS rerun after MT5 IPC is healthy.
- MT5 rerun was attempted after the patch and failed with `IPC initialize failed, Pipe server did not answer in 60 sec`; two portable `terminal64.exe` processes were present.

## Next Gate

Do not promote School Risk Multiplier v1 to production until a fresh paired Python + MT5 OOS run confirms non-constant EV scores, stable trade counts where expected, lower tail risk, and no Python/MT5 execution drift.
