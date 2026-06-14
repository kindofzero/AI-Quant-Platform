# Stage 8 Portfolio Risk Checkpoint

- Status: completed_heat_audit_governor_needed
- Decision: Portfolio layer is not deployable until total heat, same-side heat, per-symbol concentration, and correlated drawdown throttles are enforced in lot sizing.

## Implemented
- tools/audit_portfolio_heat.py
- event-timeline exposure reconstruction from entry/exit trades
- symbol PnL and monthly correlation scaffold
- peak notional, active symbols, concentration diagnostics

## Evidence
- fresh M0041/M0043 strict audit inspected 3353 trade rows
- symbols: EURUSD, XAUUSD
- peak_active_symbols=2
- peak_symbol_concentration=1.0 -> concentration throttle required
