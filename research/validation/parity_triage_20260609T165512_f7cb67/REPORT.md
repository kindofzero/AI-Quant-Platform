# Parity Triage parity_triage_20260609T165512_f7cb67

- Status: blocked
- Signal parity ok: True
- Execution parity ok: False
- Diagnosis: signal_parity_passed_execution_parity_failed, pnl_sign_flip, mt5_drawdown_danger

## Execution Deltas

- python_trades: 221.0
- mt5_trades: 180.0
- trade_delta: 41.0
- python_net_pnl: 1643.8903056349975
- mt5_net_pnl: -503.04
- python_max_drawdown: 0.225804860223931
- mt5_max_drawdown: 46.91
- python_profit_factor: 1.4390655499373735
- mt5_profit_factor: 0.85

## Decision

- Do not promote. Investigate MT5 execution model: trade lifecycle, close-on-flat behavior, lot sizing, spread/slippage, EA signal replay semantics.
