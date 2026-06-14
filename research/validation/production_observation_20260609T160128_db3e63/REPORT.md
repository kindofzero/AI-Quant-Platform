# Production Observation Loop Audit production_observation_20260609T160128_db3e63

- Status: passed
- Warnings: market_regime_distribution_drift

## Drift

- market_regime_l1: 0.380784
- entry_ml_probability_mean_z: -0.152709
- entry_model_confidence_mean_z: -0.104300
- entry_school_ev_score_atr_mean_z: -0.016977

## Pause Rules

- MT5 parity drift unexplained -> pause deployment
- score mean z-score > 2 or score std collapse -> reduce risk/review
- market regime L1 drift > 0.30 -> reduce risk until fresh OOS
- daily loss or consecutive-loss threshold hit -> kill-switch
- unexpected output contamination or artifact health blocked -> no promotion
