# Per-Symbol Live Model Router

Date: 2026-06-04
Status: future implementation idea
Priority: high, after current training/backtest work is stable

## Idea

Allow live trading on two or more symbols where every symbol can use its own trained model artifacts.

Current live behavior is symbol-aware, but the stack family is effectively global. That is fine when all symbols use the same family, for example:

- BTCUSD M15 -> mamba2_ssd_lab
- XAUUSD M15 -> mamba2_ssd_lab

The target behavior is true per-symbol routing:

- BTCUSD M15 -> Mamba-2 SSD model, for example `mamba2_ssd_lab / mamba2_ssd_hybrid_systems`
- XAUUSD M15 -> xLSTM + Chronos model, for example `xlstm_chronos_lab / hybrid_quant_smc_lab`
- EURUSD M15 -> another Mamba-2 SSD scenario, for example `mamba2_ssd_state_space_rl`

## Target Architecture

Add a `LiveModelRoute` layer between selected symbols and the live signal engines.

Example route table:

```text
Enabled | Symbol | TF  | Model ID | Family           | Scenario                    | Risk % | Max Pos | Status
yes     | XAUUSD | M15 | M0039    | xlstm_chronos_lab| hybrid_quant_smc_lab        | 0.50   | 1       | ready
```

## Files / Concepts To Add

1. `config/live_model_routes.json`
   Stores per-symbol route assignments.

2. `live_model_router.py`
   Resolves the model route for each symbol/timeframe.

3. `LiveModelRoute` data structure
   Required fields:
   - enabled
   - symbol
   - timeframe
   - model_id
   - stack_family
   - scenario
   - status_file
   - risk_per_trade
   - max_positions
   - require_trained_status
   - require_core_artifacts
   - require_sequence_artifact if Mamba/xLSTM is selected

4. UI section: `Live Model Routing`
   Buttons:
   - Add selected trained model to live route
   - Validate routes
   - Start routed live
   - Dry run routed live
   - Disable route

## Backend Change

Current pattern:

```python
for symbol in symbols:
    meta_model, signal_engine = self._signal_stack(symbol, timeframe)
```

Target pattern:

```python
for symbol in symbols:
    route = live_model_router.resolve(symbol, timeframe)
    meta_model, signal_engine = self._signal_stack(
        symbol,
        timeframe,
        stack_family=route.stack_family,
        model_status_file=route.status_file,
    )
```

This prevents one global `self.config.stack_family` from forcing all live symbols to use the same model family.

## Safety Rules

Before starting routed live, every enabled route must pass validation:

- symbol is selected and available in MT5
- timeframe matches the trained model
- model status is `trained` or explicitly allowed `trained_with_warnings`
- core artifacts exist
- CatBoost artifact exists
- tree/director artifact exists when required
- Mamba-2 WSL artifact exists if the route uses Mamba-2 SSD
- xLSTM/Chronos sequence artifact exists if the route uses xLSTM Chronos
- model was trained on the same symbol, not borrowed from another symbol
- risk is greater than 0 and below configured max
- max positions per symbol is defined

If any route fails, live must not start for that route.

## Portfolio Guard

Add global protection above all routes:

- max total open risk
- max total positions
- max positions per symbol
- daily loss cap
- correlation guard
- emergency stop if MT5 disconnects or model artifacts become unavailable

Example:

```text
max_total_live_risk = 2.0%
max_total_positions = 3
max_positions_per_symbol = 1
daily_loss_cap = 3.0%
```

## Implementation Phases

### Phase 1: Backend Router

Add route config and backend resolver without changing the UI much.

Deliverables:
- `live_model_routes.json`
- route validation
- `_signal_stack(..., stack_family=...)` support
- `run_live()` uses per-symbol route
- logs show selected route per symbol

Expected live log:

```text
Live route resolved | XAUUSD M15 | model=M0039 | family=xlstm_chronos_lab | scenario=hybrid_quant_smc_lab
```

### Phase 2: UI Route Table

Add visible route management in the app.

Deliverables:
- route table
- add selected trained model to route
- validate route button
- dry run routed live button
- status column with artifact health

### Phase 3: Portfolio Risk Guard

Add true portfolio-level risk control.

Deliverables:
- total risk cap
- per-symbol max positions
- daily loss cap
- conflict/correlation warnings
- live route health monitor

## First Safe Test

Use dry-run only:

```text
BTCUSD M15 -> mamba2_ssd_lab
XAUUSD M15 -> xlstm_chronos_lab
risk = 0.25% each
max_positions_per_symbol = 1
dry_run = ON
```

Confirm logs:

- both symbols are processed
- each symbol uses its own route
- no model artifacts are cross-loaded
- no real orders are sent in dry-run

## Notes

This feature should be implemented only after active training is complete and current live/backtest UI behavior is stable.

The most important principle: live must never silently use a model trained for another symbol.

