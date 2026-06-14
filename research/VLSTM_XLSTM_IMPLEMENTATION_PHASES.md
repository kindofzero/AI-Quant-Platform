# VLSTM / xLSTM Implementation Phases

## Scope

This project now treats xLSTM-family research as a guarded deep-sequence layer, not as a direct live-trading replacement for CatBoost. The implementation keeps CatBoost/LightGBM-style tabular models as baselines and adds sequence candidates for walk-forward, cost-aware comparison.

## Implemented Phases

### Phase 1: Three-class trading target

`models.sequence.multi_arch_stack.MultiArchitectureSequenceStack` now trains deep sequence models on a three-class target:

- `0`: sell
- `1`: hold / neutral
- `2`: buy

The hold class is created from an ATR-scaled neutral band. This keeps the models from being forced into a trade on every bar.

### Phase 2: VLSTM/xLSTM family

`TorchVLSTMClassifier` was added to `models/sequence/multi_arch_stack.py`.

It provides a Windows-safe vLSTM-style memory block:

- vector gated memory;
- input/forget/output gates;
- recurrent refinement;
- three-class probability head.

`enable_xlstm_layer` now activates both:

- `slstm`
- `vlstm`

### Phase 3: LPatchTST + TFT comparison

The existing `patchtst` and `tft` architectures remain available in the same stack. They can be compared against `vlstm` under the same walk-forward and cost assumptions.

Recommended research architecture set:

```text
slstm,vlstm,patchtst,tft
```

### Phase 4: Cost-aware walk-forward runner

Use:

```powershell
python tools\deep_sequence_research_runner.py --manifest datasets\manifests\training_dataset\XAUUSD_M15_20260609T180518_72f9f0a1.json --symbol XAUUSD --timeframe M15 --architectures slstm,vlstm,patchtst,tft --sequence-length 96 --horizon 3 --epochs 8 --max-features 96 --cost-bps 2.5
```

The runner writes reports to:

```text
research/reports/deep_sequence/
```

It records:

- walk-forward accuracy;
- cost-aware net return proxy;
- Sharpe-like score;
- max drawdown;
- trade-count proxy;
- active-bar fraction;
- directional hit rate;
- per-architecture HUD rows.

### Phase 5: TimeGPT / Chronos / TTM role

Chronos/TimesFM/Moirai hooks already exist in `models/foundation/next_gen_foundation_service.py`.
TimeGPT and TTM are now explicit neutral extension points. They report disabled provider status until an external API/runtime is configured.

They should be used as auxiliary features:

- forecast signal;
- uncertainty/spread;
- direction strength;
- horizon consistency.

They should not directly place trades.

### Phase 6: LLM agents

LLM agents remain research-only and should be used for:

- news/sentiment extraction;
- event classification;
- risk explanations;
- anomaly summaries;
- hypothesis generation.

They must not change position size, risk limits, or execution without deterministic model/risk approval.

## Promotion Rule

A sequence stack can only be considered for live/paper promotion if it beats the current CatBoost baseline after:

- spread;
- slippage;
- turnover cost;
- walk-forward split;
- drawdown check;
- no train/test overlap;
- MT5/Python parity validation.

The first live candidate should be an ensemble, not a single deep model.
