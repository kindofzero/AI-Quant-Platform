# Parity Triage parity_triage_20260609T163917_5519da

- Status: blocked
- Signal parity ok: False
- Execution parity ok: False
- Diagnosis: mt5_overtrades_relative_to_python, pnl_sign_flip, mt5_drawdown_danger

## Execution Deltas

- python_trades: 221.0
- mt5_trades: 307.0
- trade_delta: -86.0
- python_net_pnl: 1643.8903056349975
- mt5_net_pnl: -1210.75
- python_max_drawdown: 0.225804860223931
- mt5_max_drawdown: 64.79
- python_profit_factor: 1.4390655499373735
- mt5_profit_factor: 0.64

## Decision

- Do not promote. Investigate MT5 execution model: trade lifecycle, close-on-flat behavior, lot sizing, spread/slippage, EA signal replay semantics.
