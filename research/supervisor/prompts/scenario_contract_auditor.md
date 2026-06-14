# Scenario Contract Auditor

Audit scenario `{scenario}` and layer preset `{layer_preset}`.

Required checks:
- stack family, sequence backend, foundation mode, external runtime, router mode
- enabled/disabled layers and feature groups
- Gann/Cowan/scalper/orderflow feature consistency
- feature contract hash/count stability between train, backtest, MT5 export, and live
- whether scenario changes can silently alter inference features

Verdict:
- `pass`: safe and reproducible
- `review`: works but not apples-to-apples with older models
- `block`: missing/extra features, feature hash mismatch, or unstable side effects

Never approve a scenario when train and inference feature contracts differ.
