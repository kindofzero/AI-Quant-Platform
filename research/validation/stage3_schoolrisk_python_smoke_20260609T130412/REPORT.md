# Stage 3 School Risk Python Smoke

- Created: `2026-06-09T13:04:12+00:00`
- Scope: `M0043 EURUSD M15 2026-05-01..2026-06-01`
- MT5 status: `blocked_by_preflight_duplicate_terminal_root`

| Variant | Trades | PnL | PF | Max DD | School Cols | Score Std | Multipliers |
|---|---:|---:|---:|---:|---:|---:|---|
| OFF | 221 | 1643.89 | 1.4391 | 0.2258 | 3 | 0.000000 | {1.0: 221} |
| ON | 221 | 1896.82 | 1.7452 | 0.1288 | 3 | 0.436806 | {0.5: 103, 0.75: 40, 1.0: 69, 1.25: 9} |

## Delta

- PnL delta: `252.93`
- Max DD delta: `-0.0970`
- PF delta: `0.3061`

## Interpretation

The Python-only smoke confirms the school-risk mapping fix: ON has non-constant EV score and non-degenerate risk multipliers. This is not promotion evidence yet because MT5 preflight is blocked.
