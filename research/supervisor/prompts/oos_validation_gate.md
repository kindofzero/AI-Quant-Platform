# OOS Validation Gate

Validate model `{model_id}` for `{symbol}` `{timeframe}`.

Run or inspect:
- first month after training end
- at least one independent month from another regime
- Python backtest
- MT5 backtest/export
- spread and slippage sensitivity
- source snapshot drift report

Verdict:
- `reject`: artifact/feature/parity failure or unstable OOS loss
- `research_only`: promising but incomplete evidence
- `backtest_ready`: clean artifacts and repeatable Python/MT5 evidence
- `live_candidate`: passes parity, risk, OOS, and drawdown gates

Win rate alone is not enough. Require profit factor, drawdown, expectancy, and trade count.
