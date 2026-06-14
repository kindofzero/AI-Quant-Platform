# Quant AI Trading Library

This folder is the project knowledge base for Mamba-2 SSD, deep learning for trading, quant research methods, and hedge-fund style validation.

## Folder Map

- `papers/` - open research papers that can be downloaded legally.
- `notes/` - project notes and curated reading maps.
- `implementation/` - how to convert the knowledge into our bot architecture.

## Priority Reading Order

1. `notes/01_mamba2_ssd_reading_map.md`
2. `notes/02_deep_learning_for_trading.md`
3. `notes/03_quant_hedge_fund_methods.md`
4. `implementation/01_bot_research_stack.md`
5. `implementation/02_mamba2_ssd_integration_plan.md`
6. `implementation/03_validation_gates.md`
7. `implementation/05_codex_self_guide_ua.md`
8. `implementation/06_program_fix_backlog_ua.md`
9. `implementation/07_master_execution_plan_ua.md`

## What Matters For This Project

We do not want a single "magic predictor". The target architecture is:

```text
market data + regime context + school factors
        -> Mamba-2 / SSM latent state encoder
        -> tree/meta-label models for tradability and EV
        -> regime-aware EV lower-bound
        -> risk sizing and execution layer
        -> Python vs MT5 parity gate
```

The most useful lesson from institutional quant practice is not "use a bigger model". It is: separate alpha, meta-labeling, regime detection, execution, and risk; then validate each layer out-of-sample with costs and drift checks.
