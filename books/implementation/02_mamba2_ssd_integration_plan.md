# Mamba-2 SSD Integration Plan

## Problem

The current bot has strong tabular and backtest infrastructure, but sequence context is still not fully exploited. Markets have memory, but that memory changes across regimes.

## Plan

## Phase 1 - Baseline Encoder

Create a Mamba-2 encoder that consumes fixed windows:

- M1 bars for execution context
- M15 bars for signal context
- H1 bars for broader regime

Inputs:

- returns normalized by ATR
- range/body/wick features
- volatility compression/expansion
- spread and session features
- Gann/Cowan factors
- prior signal confidence

Outputs:

- latent vector
- regime logits
- volatility expansion probability
- trend/chop probability

## Phase 2 - Ensemble With CatBoost

Do not replace CatBoost. Add Mamba embeddings as new features:

```text
tabular_features + mamba_latent_state -> CatBoost meta/EV model
```

## Phase 3 - EV Lower-Bound

Train EV model to predict:

```text
target_return_atr = pnl / (units * entry_atr)
```

Then compute:

```text
ev_lcb = predicted_ev - uncertainty_penalty
```

Use multiplier only when lower-bound is acceptable.

## Phase 4 - Robustness Tests

Required gates:

- clean OOS by month
- purged CV
- regime attribution
- score dispersion check
- multiplier distribution check
- Python vs MT5 parity
- no constant score bug

## Better Alternative To Watch

If Mamba-2 is unstable on our data, test:

- PatchTST as a forecasting baseline
- iTransformer for multivariate factors
- TFT for interpretable regime/context
- Chronos/MOMENT as frozen feature extractors

Promotion rule: the simplest model that passes OOS and MT5 parity wins.

