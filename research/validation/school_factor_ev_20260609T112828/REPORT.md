# School Factor EV school_factor_ev_20260609T112828

Rows: 1396
School features: 38
Assessment: `research_only` - edge_not_yet_stable_enough_for_execution_filter

## Aggregate Gates

| Variant | Gate | Coverage | Gated PnL | Baseline PnL | PnL delta | Mean ATR delta | Positive months | Spearman |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `school_regime` | `train_top40` | 42.98% | 4015.94 | 5377.68 | -1361.74 | 0.1101 | 3 | 0.025 |
| `school_model_context` | `train_top40` | 43.05% | 3943.01 | 5377.68 | -1434.66 | 0.1050 | 3 | 0.026 |
| `school_only` | `positive` | 59.17% | 3317.90 | 5377.68 | -2059.78 | 0.0064 | 3 | 0.029 |
| `school_regime` | `positive` | 60.53% | 2974.96 | 5377.68 | -2402.71 | -0.0128 | 3 | 0.025 |
| `school_regime` | `train_top30` | 31.30% | 2962.32 | 5377.68 | -2415.36 | 0.1134 | 3 | 0.025 |
| `school_model_context` | `train_top30` | 31.73% | 2937.39 | 5377.68 | -2440.29 | 0.1077 | 3 | 0.026 |
| `school_model_context` | `positive` | 60.17% | 2843.42 | 5377.68 | -2534.25 | -0.0181 | 3 | 0.026 |
| `school_only` | `train_top20` | 21.20% | 2747.90 | 5377.68 | -2629.77 | 0.2105 | 3 | 0.029 |
| `school_model_context` | `train_top20` | 21.92% | 2703.48 | 5377.68 | -2674.20 | 0.1931 | 3 | 0.026 |
| `school_only` | `train_top40` | 40.69% | 2696.61 | 5377.68 | -2681.06 | 0.0347 | 3 | 0.029 |
| `school_regime` | `train_top20` | 21.92% | 2367.63 | 5377.68 | -3010.04 | 0.1505 | 3 | 0.025 |
| `school_regime` | `lcb_positive` | 9.46% | 416.08 | 5377.68 | -4961.60 | -0.0271 | 3 | 0.025 |
| `school_only` | `train_top30` | 31.16% | 2019.66 | 5377.68 | -3358.01 | 0.0306 | 2 | 0.029 |
| `school_only` | `lcb_positive` | 8.60% | 146.80 | 5377.68 | -5230.87 | -0.1019 | 2 | 0.029 |
| `school_model_context` | `lcb_positive` | 9.53% | 141.13 | 5377.68 | -5236.55 | -0.1082 | 2 | 0.026 |

## Best Candidate

- Variant: `school_regime`
- Gate: `train_top40`
- Coverage: 42.98%
- Gated PnL: 4015.94
- Baseline PnL: 5377.68
- Positive months: 3

## Artifacts

- Dataset: `D:\MT5_robot\017_CatBoost\research\validation\school_factor_ev_20260609T112828\school_factor_ev_dataset.csv`
- Summary: `D:\MT5_robot\017_CatBoost\research\validation\school_factor_ev_20260609T112828\summary.json`
- Model: `D:\MT5_robot\017_CatBoost\research\validation\school_factor_ev_20260609T112828\school_factor_ev_model.joblib`