# Model Failure Forensics

Analyze model `{model_id}` for `{symbol}` `{timeframe}` from first principles.

Required evidence:
- active model status, version status, model number, catalog entry, report path
- feature contract hash/count and missing/extra feature columns
- artifact health for CatBoost, tree ensemble, deep director/sequence stack, risk artifacts
- training period, source manifest, backtest period, Python/MT5 parity artifacts
- score, win rate, net PnL, profit factor, drawdown, trade count, no-trade diagnostics
- recent code/config changes that could alter feature generation, risk gates, sidecar blend, or execution

Output:
- root cause ranked by likelihood
- exact files/artifacts checked
- minimal safe fix
- validation tests to prove the fix
- rollback path if the fix worsens OOS results
