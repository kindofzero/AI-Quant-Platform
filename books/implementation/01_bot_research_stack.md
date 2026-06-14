# Bot Research Stack

## Target

Build a robust trading platform that survives regime change. The goal is not maximum backtest profit. The goal is stable expected value, bounded drawdown, and Python/MT5 parity.

## Proposed Stack

```text
Data Layer
  -> OHLCV, M1 replay, spread, sessions, news/sentiment optional

Feature Layer
  -> classical factors
  -> Gann/Cowan formalized school factors
  -> volatility/liquidity factors
  -> sequence tensors

Sequence Layer
  -> Mamba-2 SSD encoder
  -> PatchTST/iTransformer baseline
  -> latent regime state

Tree Layer
  -> CatBoost/XGBoost for tabular edge
  -> feature attribution

Meta Layer
  -> meta-labeling
  -> trade/no-trade decision

EV Layer
  -> expected return in ATR units
  -> residual uncertainty
  -> conformal lower-bound

Risk Layer
  -> risk multiplier
  -> drawdown throttle
  -> volatility targeting
  -> portfolio caps

Execution Layer
  -> MT5 parity
  -> M1 replay
  -> spread/slippage model
```

## SOTA Improvement Over Current Setup

Current useful components:

- CatBoost/deep-stack models
- regime EV filter
- Gann/Cowan factor pack
- school risk multiplier prototype
- clean OOS tooling

Next stronger version:

```text
Mamba-2 latent state + school factors + CatBoost meta-label + conformal EV lower-bound
```

This is better than directly using Mamba-2 for BUY/SELL because it separates representation learning from decision and risk.

