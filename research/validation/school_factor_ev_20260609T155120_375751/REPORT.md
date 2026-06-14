# School Factor EV school_factor_ev_20260609T155120_375751

Rows: 1448
School features: 38
Assessment: `research_only` - edge_not_yet_stable_enough_for_execution_filter

## Aggregate Gates

| Variant | Gate | Coverage | Gated PnL | Baseline PnL | PnL delta | Mean ATR delta | Positive months | Spearman |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `school_only` | `positive` | 61.05% | 6056.02 | 9033.78 | -2977.76 | -0.0248 | 3 | -0.021 |
| `school_model_context` | `positive` | 61.53% | 5814.65 | 9033.78 | -3219.13 | -0.0425 | 3 | -0.017 |
| `school_regime` | `positive` | 61.53% | 5814.65 | 9033.78 | -3219.13 | -0.0425 | 3 | -0.017 |
| `school_only` | `train_top40` | 40.19% | 2950.97 | 9033.78 | -6082.81 | -0.1454 | 3 | -0.021 |
| `school_model_context` | `train_top40` | 39.50% | 2904.21 | 9033.78 | -6129.57 | -0.1389 | 3 | -0.017 |
| `school_regime` | `train_top40` | 39.50% | 2904.21 | 9033.78 | -6129.57 | -0.1389 | 3 | -0.017 |
| `school_only` | `train_top30` | 29.70% | 2510.86 | 9033.78 | -6522.92 | -0.1222 | 3 | -0.021 |
| `school_model_context` | `train_top30` | 30.46% | 2396.44 | 9033.78 | -6637.34 | -0.1650 | 3 | -0.017 |
| `school_regime` | `train_top30` | 30.46% | 2396.44 | 9033.78 | -6637.34 | -0.1650 | 3 | -0.017 |
| `school_model_context` | `train_top20` | 18.44% | 1714.21 | 9033.78 | -7319.57 | -0.1488 | 3 | -0.017 |
| `school_regime` | `train_top20` | 18.44% | 1714.21 | 9033.78 | -7319.57 | -0.1488 | 3 | -0.017 |
| `school_only` | `train_top20` | 19.54% | 1191.97 | 9033.78 | -7841.81 | -0.2344 | 2 | -0.021 |
| `school_only` | `lcb_positive` | 7.25% | 171.69 | 9033.78 | -8862.09 | -0.4056 | 2 | -0.021 |
| `school_model_context` | `lcb_positive` | 6.49% | 323.39 | 9033.78 | -8710.39 | -0.3889 | 1 | -0.017 |
| `school_regime` | `lcb_positive` | 6.49% | 323.39 | 9033.78 | -8710.39 | -0.3889 | 1 | -0.017 |

## Best Candidate

- Variant: `school_only`
- Gate: `positive`
- Coverage: 61.05%
- Gated PnL: 6056.02
- Baseline PnL: 9033.78
- Positive months: 3

## Artifacts

- Dataset: `D:\MT5_robot\017_CatBoost\research\validation\school_factor_ev_20260609T155120_375751\school_factor_ev_dataset.csv`
- Summary: `D:\MT5_robot\017_CatBoost\research\validation\school_factor_ev_20260609T155120_375751\summary.json`
- Model: `D:\MT5_robot\017_CatBoost\research\validation\school_factor_ev_20260609T155120_375751\school_factor_ev_model.joblib`