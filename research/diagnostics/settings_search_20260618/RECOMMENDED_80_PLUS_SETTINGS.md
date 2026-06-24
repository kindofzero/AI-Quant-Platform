# 80+ Settings Search Summary

Generated from:

- `research/leaderboards/experiment_leaderboard.csv`
- `research/diagnostics/settings_search_20260618/all_results.csv`
- targeted `tools/winrate_sweep.py` runs for `XAUEUR M15`

## Main Finding

The current active area, `XAUEUR M15 / mamba2_ssd_lab / M0056`, is not an 80-score candidate. Tuning gates can reduce drawdown, but the model either produces too few trades or fails win-rate/PnL targets.

The strongest 80+ evidence clusters are:

1. `XAUUSD M15 / mamba2_ssd_lab / M0041`
2. `EURUSD M15 / next_gen / M0043-M0044`
3. `WTI M15 / mamba2_ssd_lab / M0046-M0049`
4. `EURUSD M15 / mamba2_ssd_lab / M0039` as a conservative validated candidate

Across the leaderboard, 119 finished runs passed:

- `score >= 80`
- `win_rate >= 70%`
- `max_drawdown <= 10%`
- `net_pnl > 0`
- `trades >= 20`

## Recommended Live-Candidate Preset

Use this first for a conservative promotion path because it has validated Python evidence and parity evidence:

```json
{
  "symbol": "EURUSD",
  "timeframe": "M15",
  "stack_family": "mamba2_ssd_lab",
  "model_id": "M0039",
  "risk_per_trade": 0.01,
  "entry_confidence_threshold": 0.10,
  "lot_mode": "fixed",
  "fixed_lot": 0.02,
  "backtest_engine": "custom_event",
  "backtest_execution_mode": "m1_replay",
  "backtest_execution_timeframe": "M1",
  "wsl_mamba2_blend_weight": 0.25,
  "regime_ev_filter_enabled": false,
  "school_risk_multiplier_enabled": false
}
```

Evidence:

- score `82.09`
- win-rate `78.38%`
- profit factor `5.54`
- max drawdown `1.90%`
- net PnL `254.53` on `500` deposit
- trades `185`
- validation status `validated`
- evidence grade `deployable_candidate`

## Best High-Profit Candidate

Use this only after same-period Python/MT5 parity and forward validation:

```json
{
  "symbol": "XAUUSD",
  "timeframe": "M15",
  "stack_family": "mamba2_ssd_lab",
  "model_id": "M0041",
  "risk_per_trade": 0.02,
  "entry_confidence_threshold": 0.10,
  "lot_mode": "auto",
  "fixed_lot": 0.50,
  "backtest_execution_mode": "m1_replay",
  "wsl_mamba2_blend_weight": 0.0,
  "regime_ev_filter_enabled": false
}
```

Evidence cluster:

- score range around `97-99`
- win-rate around `80-88%`
- drawdown often below `5%`
- high PnL in both Python and MT5 reports

This is the strongest profit area, but the PnL scale is aggressive and must be checked for broker realism, lot sizing, and parity.

## High Win-Rate Candidate

```json
{
  "symbol": "WTI",
  "timeframe": "M15",
  "stack_family": "mamba2_ssd_lab",
  "model_id": "M0046",
  "risk_per_trade": 0.02,
  "entry_confidence_threshold": 0.15,
  "lot_mode": "auto",
  "backtest_execution_mode": "m1_replay",
  "wsl_mamba2_blend_weight": 0.0
}
```

Evidence:

- score `99.80`
- win-rate `91.47%`
- profit factor `102.40`
- max drawdown `0.33%`
- trades `211`

This is excellent on paper, but WTI needs careful spread/session/contract validation before live use.

## XAUEUR Salvage Preset

The best targeted sweep for `XAUEUR M15` on `2026-01-01..2026-02-01` was profitable with very low drawdown but not valid evidence because it opened only 2 trades.

```json
{
  "symbol": "XAUEUR",
  "timeframe": "M15",
  "stack_family": "mamba2_ssd_lab",
  "model_id": "M0056",
  "risk_per_trade": 0.002,
  "entry_confidence": 0.25,
  "bearish_min_score": 4,
  "countertrend_confidence_ceiling": 0.30,
  "countertrend_m15_drop_atr": 0.55,
  "countertrend_h1_drop_atr": 0.35,
  "bearish_m15_drop_atr": 0.70,
  "bearish_h1_drop_atr": 0.45
}
```

Observed:

- trades `2`
- win-rate `50%`
- net PnL `41.47`
- max drawdown `0.69%`
- profit factor `12.03`

This is not enough for promotion. Treat it as a defensive filter, not as a deployable strategy.

## Do Not Use For Live

Avoid current `XAUEUR M15 / M0056` in normal backtest mode:

- `entry_confidence_threshold=0.0` produced `-668.14`, drawdown `132%`
- `entry_confidence_threshold=0.50` still produced `-143.80`, drawdown `43.92%`
- `deep_director_stack` validation accuracy is only about `0.38`
- `wsl_mamba2_blend_weight=0.0`, so the Mamba-2 sidecar is not improving the replay signal
- FinRL layer fails to load and falls back to neutral `0.5`

## Search Areas That Matter Most

Tune in this order:

1. Model/symbol pair: this dominates everything. `M0056 XAUEUR` is weak; `M0041 XAUUSD`, `M0043/M0044 EURUSD`, and `M0046/M0049 WTI` are much stronger.
2. Execution realism: use `m1_replay` or MT5 tester parity before trusting score.
3. Lot/risk: use `auto` for high-volatility symbols; use small fixed lots only when parity confirms drawdown.
4. Entry threshold: strong historical bands are usually `0.10-0.15` for proven models, but `XAUEUR M0056` needs defensive filtering and still lacks trade count.
5. Protective filters: countertrend and bearish reversal filters help reduce DD, but cannot rescue a weak model into 80+ evidence.
6. Sidecar blend: only use nonzero `wsl_mamba2_blend_weight` if the artifact replay proves it improves OOS; current `M0056` has it effectively disabled.

## Next Validation Run

Run this first:

```powershell
python main.py --mode backtest --symbols EURUSD --timeframe M15 --start-date 2026-01-01 --end-date 2026-02-01 --initial-deposit 500 --backtest-engine custom_event --backtest-execution-mode m1_replay --lot-mode fixed --fixed-lot 0.02 --entry-confidence-threshold 0.10
```

Then run same-period MT5 parity before considering live dry-run.
