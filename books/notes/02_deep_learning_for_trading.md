# Deep Learning For Trading

## Core Problem

Trading is not regular forecasting. The target is not "predict price"; the target is positive expected value after spread, slippage, latency, risk limits, and regime shifts.

## Modern Model Families

## 1. Mamba-2 / SSM

Best use:

- long-context state encoding
- efficient M1/M15 sequence processing
- regime memory
- latent volatility and liquidity state

Weakness:

- needs careful validation against simpler models
- can overfit subtle time leakage
- hard to interpret unless paired with factor attribution

## 2. PatchTST

Source: A Time Series is Worth 64 Words  
URL: https://arxiv.org/abs/2211.14730

Best use:

- strong forecasting baseline
- patch-based context windows
- channel-independent representation

Weakness:

- forecasting loss may not align with trading EV
- needs meta-labeling and costs-aware objective

## 3. iTransformer

Source: iTransformer: Inverted Transformers Are Effective for Time Series Forecasting  
URL: https://arxiv.org/abs/2310.06625

Best use:

- multivariate relationship modeling
- feature/asset/token interaction
- cross-factor context

Weakness:

- can learn unstable correlations if regimes are not controlled

## 4. Temporal Fusion Transformer

Source: Temporal Fusion Transformers for Interpretable Multi-horizon Time Series Forecasting  
URL: https://arxiv.org/abs/1912.09363

Best use:

- interpretable multi-horizon modeling
- variable selection
- attention diagnostics

Weakness:

- heavier inference path
- explanation is not proof of economic edge

## 5. Time-Series Foundation Models

Examples:

- Chronos: https://arxiv.org/abs/2403.07815
- TimesFM-style decoder-only time-series foundation models
- MOMENT open time-series foundation models

Best use:

- transfer learning
- pretraining
- anomaly and regime representation
- robust feature extraction

Weakness:

- zero-shot forecasting does not imply tradable alpha
- market data distribution differs from public benchmark time series
- fine-tuning can leak future information if not purged

## 6. Reinforcement Learning

Source: FinRL  
URL: https://arxiv.org/abs/2111.09395

Best use:

- position sizing
- execution policy
- risk throttling
- portfolio allocation

Weakness:

- very easy to overfit simulator artifacts
- reward hacking
- fragile under execution drift

## Preferred Architecture

```text
Mamba-2 encoder -> latent state
CatBoost/XGBoost -> tabular factor edge
meta-label model -> should we take the signal?
EV model -> expected value in ATR units
conformal/risk layer -> lower-bound sizing
execution model -> slippage/fill risk
```

The model should optimize robustness, not only profit.

