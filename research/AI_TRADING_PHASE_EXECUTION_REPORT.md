# AI Trading Phase Execution Report

Created: 2026-06-10

## Scope

This report records the first end-to-end implementation pass for phases 0-9 on the current `XAUUSD M15` research manifest.

Primary manifest:

```text
datasets/manifests/training_dataset/XAUUSD_M15_20260609T180518_72f9f0a1.json
```

## Phase 0: Pipeline Audit

Implemented through:

```text
tools/trading_ai_phase_suite.py
```

Output:

```text
research/reports/phase_suite/XAUUSD_M15_phase_suite_20260610T150152Z.json
```

Result:

- dataset shape: `5150 x 209`;
- labels: `meta_label`;
- weights: `sample_weight`;
- leakage scan: `pass`;
- current available training manifests, symbols and timeframes are recorded in the JSON report;
- CatBoost walk-forward baseline reproduced.

Status: ready for deep benchmark.

## Phase 1: Trading Labels

Generated labels:

- `future_return`;
- `future_log_return`;
- `direction`: sell / hold / buy;
- `realized_volatility`;
- `trade_quality`.

Output:

```text
datasets/processed/research_labels/XAUUSD_M15_h3_labels_20260610T150126Z.parquet
```

Distribution:

- direction sell: `2043`;
- direction hold: `291`;
- direction buy: `2816`;
- trade_quality false: `577`;
- trade_quality true: `4573`.

Status: ready.

## Phase 2: Unified Evaluation

Implemented metrics:

- purged walk-forward split;
- embargo bars;
- transaction cost;
- slippage;
- execution delay;
- net return;
- Sharpe;
- Sortino;
- Calmar;
- max drawdown;
- turnover;
- profit factor;
- hit rate;
- expectancy;
- monthly stability.

Current evaluation settings:

- horizon: `3`;
- walk-forward splits: `5`;
- embargo bars: `12`;
- cost: `2.5 bps`;
- slippage: `1.0 bps`;
- execution delay: `1 bar`.

Status: ready.

## Phase 3: Baseline Package

Baseline leaderboard from the phase suite:

| Model | Sharpe | Net Sum | Profit Factor | Max DD | Turnover |
|---|---:|---:|---:|---:|---:|
| CatBoost | 6.346 | 0.7007 | 1.185 | -0.2965 | 1076 |
| Naive momentum | 5.615 | 0.9965 | 1.092 | -0.4063 | 1599 |
| Ridge | 2.596 | 0.3972 | 1.051 | -0.5114 | 1068 |
| ElasticNet | 2.254 | 0.2991 | 1.050 | -0.4978 | 1014 |
| LightGBM | -3.755 | -0.4982 | 0.921 | -0.6281 | 1798 |
| Naive mean reversion | -11.940 | -2.1158 | 0.830 | -0.9061 | 1599 |

Status: CatBoost is the current baseline to beat.

## Phase 4: VLSTM / xLSTM

Implemented in:

```text
models/sequence/multi_arch_stack.py
```

Key additions:

- `TorchVLSTMClassifier`;
- `enable_xlstm_layer` activates `slstm + vlstm`;
- deep stack uses three-class sell/hold/buy labels.

Status: implemented and smoke-tested.

## Phase 5: LPatchTST + TFT

Existing `patchtst` and `tft` architectures are integrated into the same benchmark runner.

Deep benchmark output:

```text
research/reports/deep_sequence/XAUUSD_M15_deep_sequence_20260610T150447Z.json
```

Deep stack result:

| Stack | Sharpe-like | Net Sum | Max DD | Turnover | Active Bars | Hit Rate |
|---|---:|---:|---:|---:|---:|---:|
| sLSTM + VLSTM + PatchTST + TFT | 18.846 | 4.6819 | -0.3334 | 480 | 0.3388 | 0.7914 |

Caveat:

The deep report is a research benchmark. Promotion still requires a clean out-of-sample/parity run before paper trading.

Status: research-positive, not live-approved.

## Phase 6: TimeGPT / Chronos / TTM

Implemented provider posture:

- Chronos/TimesFM/Moirai remain auxiliary feature providers;
- TimeGPT and TTM are explicit neutral extension points;
- TimeGPT/TTM do not produce active signals until API/runtime is configured.

Status: safe auxiliary layer.

## Phase 7: Ensemble

Recommended research ensemble:

- CatBoost baseline;
- VLSTM temporal state;
- PatchTST/TFT multi-horizon context;
- volatility/regime filter;
- meta-model for trade / no trade / size.

Gate:

Eligible for research ensemble because the deep benchmark beat CatBoost on net and Sharpe-like metrics. Not eligible for live promotion until clean OOS/parity validation.

## Phase 8: LLM Agents

Allowed roles:

- news/sentiment extraction;
- macro/event classification;
- risk explanations;
- anomaly monitoring;
- research hypotheses.

Forbidden roles:

- direct trade execution;
- changing risk limits;
- optimizing backtests without leakage controls.

Status: auxiliary-only.

## Phase 9: Paper Trading

Paper trading is not open yet.

Required before demo/live:

- clean out-of-sample validation;
- Python/MT5 parity;
- latency logging;
- feature drift monitoring;
- signal drift monitoring;
- confidence calibration;
- daily PnL/slippage report;
- kill-switches for max daily loss, max drawdown, spread spike and latency spike.

Status: blocked until clean OOS/parity confirms the deep/ensemble result.

## Next Command

Run a strict clean OOS/parity validation before any paper-trading setup:

```powershell
python tools\clean_oos_validation.py --help
```

Then adapt the validation target to the deep sequence artifact:

```text
models/families/xlstm_chronos_lab/sequence/XAUUSD_M15_deep_sequence_research.pkl
```
