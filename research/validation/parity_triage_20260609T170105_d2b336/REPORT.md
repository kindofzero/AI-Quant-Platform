# Parity Triage parity_triage_20260609T170105_d2b336

- Status: blocked
- Signal parity ok: True
- Execution parity ok: False
- Diagnosis: signal_parity_passed_execution_parity_failed, pnl_sign_flip

## Execution Deltas

- python_trades: 221.0
- mt5_trades: 180.0
- trade_delta: 41.0
- python_net_pnl: 25.67000000000208
- mt5_net_pnl: -5.91
- python_max_drawdown: 0.009634718498659491
- mt5_max_drawdown: 1.13
- python_profit_factor: 1.3498705192858484
- mt5_profit_factor: 0.9

## Decision

- Do not promote. Investigate MT5 execution model: trade lifecycle, close-on-flat behavior, lot sizing, spread/slippage, EA signal replay semantics.
