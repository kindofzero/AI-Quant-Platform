# Director Decision Contract Audit director_contract_20260609T155641_19056b

- Status: passed
- Pattern: `backtest_M004*_evoff_c10_schoolrisk_*_[mn]*_20260*01_20260*01_trades.csv`
- Errors: 0
- Warnings: 0

## Diagnostics

- rows: 4864
- active_trade_rows: 4048
- final_signal_counts: {'-1.0': 2096, '0.0': 816, '1.0': 1952}
- director_signal_counts: {'-1.0': 1636, '0.0': 281, '1.0': 2947}
- director_final_mismatch_rate: 0.26069078947368424
- mean_model_agreement: 0.7969265161470304
- mean_model_disagreement: 0.20307348385296975
- p90_model_disagreement: 0.3919206694032373
- mean_model_confidence: 0.22554329524583966
- optional_specialist_columns_present: 8

## Director V2 Contract

- Inputs: specialist probabilities, agreement/disagreement, regime, EV LCB, portfolio/school risk.
- Outputs to add next: `trade_allowed`, `risk_profile`, `decision_reason`, `director_uncertainty`.
