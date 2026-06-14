# MT5 Execution Realism Audit

- Created: `2026-06-09T15:06:47+00:00`
- Status: `blocked`
- Label: `M0043_evoff_c10_schoolrisk_off_next_gen_EURUSD_M15_20260501_20260601`
- Compare: `D:\MT5_robot\017_CatBoost\research\validation\stage2_diagnostics_20260609T165600\compare_fixed_lot_paired.json`
- Tester log: `D:\MT5_robot\017_CatBoost\research\validation\stage2_diagnostics_20260609T165600\tester_log_fixed_lot.log`

## Core Gap

| Metric | Python | MT5 | Gap |
|---|---:|---:|---:|
| Trades | 221 | 180 | 41 |
| Net PnL | 25.670000 | -5.910000 | 31.580000 |
| Profit factor | 1.349871 | 0.900000 | 0.449871 |
| Max drawdown | 0.009635 | 1.130000 | -1.120365 |

## Broker Events

- Opened trades in EA log: `180`
- Closed on flip: `179`
- Volume reductions: `0`
- Failed market orders: `5`
- Market closed events: `10`
- Margin min-lot skips: `0`

## Verdict Reasons

- execution_trade_count_gap
- pnl_sign_flip_after_broker_execution
- market_closed_rejected_entries
- mt5_drawdown_danger

## Failure Samples

- `QL	2	16:58:08.701	Core 01	2026.05.04 00:00:02   failed market buy 0.01 EURUSD [Market closed]`
- `CF	0	16:58:08.701	Core 01	2026.05.04 00:00:02   CTrade::OrderSend: market buy 0.01 EURUSD [market closed]`
- `CS	2	16:58:08.701	Core 01	2026.05.06 00:00:00   failed market sell 0.01 EURUSD [Market closed]`
- `OI	0	16:58:08.701	Core 01	2026.05.06 00:00:00   CTrade::OrderSend: market sell 0.01 EURUSD [market closed]`
- `GJ	2	16:58:08.701	Core 01	2026.05.13 00:00:00   failed market buy 0.01 EURUSD [Market closed]`
- `IH	0	16:58:08.701	Core 01	2026.05.13 00:00:00   CTrade::OrderSend: market buy 0.01 EURUSD [market closed]`
- `PD	2	16:58:08.701	Core 01	2026.05.14 00:00:00   failed market buy 0.01 EURUSD [Market closed]`
- `FN	0	16:58:08.701	Core 01	2026.05.14 00:00:00   CTrade::OrderSend: market buy 0.01 EURUSD [market closed]`
- `LE	2	16:58:08.701	Core 01	2026.05.27 00:00:00   failed market sell 0.01 EURUSD [Market closed]`
- `HG	0	16:58:08.701	Core 01	2026.05.27 00:00:00   CTrade::OrderSend: market sell 0.01 EURUSD [market closed]`
