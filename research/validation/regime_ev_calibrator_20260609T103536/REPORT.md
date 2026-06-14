# Regime EV Calibrator regime_ev_calibrator_20260609T103536

Rows: 1405
Features: 40
Target: `target_return_atr = pnl / (abs(units) * entry_atr)`

## Leave-Month-Out

| Month | Rows | Spearman | Baseline mean ATR | Gate coverage | Gate mean ATR | All PnL | Gated PnL | Top30 mean ATR | Top30 PnL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-03 | 483 | -0.004 | 0.1473 | 60.66% | 0.0342 | 1836.16 | 258.47 | 0.0585 | 218.97 |
| 2026-04 | 446 | 0.010 | 0.1356 | 80.27% | 0.1263 | 1560.42 | 1166.78 | 0.1794 | 620.41 |
| 2026-05 | 476 | -0.021 | 0.1780 | 54.83% | 0.1819 | 2186.63 | 1225.30 | 0.1444 | 532.82 |

## Top Features

| Feature | Importance |
|---|---:|
| `entry_unsupervised_regime_confidence` | 0.1369 |
| `entry_signal_strength` | 0.1188 |
| `entry_atr` | 0.0945 |
| `entry_price` | 0.0938 |
| `entry_model_agreement` | 0.0882 |
| `entry_catboost_probability` | 0.0816 |
| `entry_tree_probability` | 0.0722 |
| `entry_ml_probability` | 0.0648 |
| `entry_sequence_probability` | 0.0612 |
| `entry_volatility_20` | 0.0573 |
| `entry_strict_risk_bias` | 0.0355 |
| `entry_strict_risk_gate` | 0.0232 |
| `entry_model_confidence` | 0.0164 |
| `entry_sequence_aligned_probability` | 0.0141 |
| `entry_regime_ml_label_mean_reversion` | 0.0079 |
| `side_sign` | 0.0070 |
| `entry_regime_code` | 0.0055 |
| `side_BUY` | 0.0045 |
| `entry_portfolio_risk_multiplier` | 0.0044 |
| `entry_market_regime_mean_reversion` | 0.0041 |

## Notes

- Gann testable factors found: 0.
- Cowan testable factors found: 0.
- This artifact is a research calibrator. Promote to runtime only after paired Python+MT5 clean OOS ablation improves robustness.
