# Live Promotion Gate

Decide whether model `{model_id}` can be used for live trading.

Hard requirements:
- status is clean `trained`
- all required artifacts exist and are self-contained in the version snapshot
- feature contract is present and matches runtime inference
- Python/MT5 parity gate passes or has documented explainable deltas
- OOS validation is positive on at least two periods
- risk limits and circuit breakers are active
- no fallback, zero-padding, missing deep bundle columns, or unsafe feature trimming

Output:
- `live_candidate`, `backtest_only`, `research_only`, or `blocked`
- exact blocking reasons
- smallest safe action to unblock
