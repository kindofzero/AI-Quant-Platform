# Mamba-2 SSD Reading Map

## Core Problem

Financial sequences are long, noisy, regime-dependent, and expensive to model with vanilla attention. We need a sequence encoder that can preserve long-context state without turning inference into a latency and memory problem.

## Existing Solutions

- RNN/LSTM/GRU: efficient but weak long-context representation.
- Transformers: expressive but expensive for long sequences and often fragile on non-stationary time series.
- Temporal CNN/TCN: fast and stable, but can miss adaptive long-memory structure.
- Mamba / SSM: recurrent-like efficiency with stronger sequence modeling.
- Mamba-2 / SSD: connects structured state space models and attention-like computation through Structured State Space Duality.

## Weak Points

- Mamba-2 does not magically solve market non-stationarity.
- Most public SSM benchmarks are not trading benchmarks.
- Raw price forecasting is usually weaker than modeling latent state, regime, or tradability.
- Implementation quality matters: kernels, chunking, mixed precision, and data layout can dominate theoretical gains.

## Best Sources

1. Transformers are SSMs: Generalized Models and Efficient Algorithms Through Structured State Space Duality  
   URL: https://arxiv.org/abs/2405.21060  
   Why it matters: original Mamba-2 / SSD paper.

2. Official Mamba repository  
   URL: https://github.com/state-spaces/mamba  
   Why it matters: implementation reference, including minimal SSD module.

3. Structured SSM direction to track  
   - sparse / controllable SSMs
   - hybrid Mamba-Transformer blocks
   - compiler-first Mamba-2 kernels
   - non-causal SSD for vision/time-series encoders

## What We Take For The Bot

Use Mamba-2 as a latent market state encoder, not as a direct "price up/down oracle".

Candidate inputs:

- OHLCV and ATR-normalized returns
- multi-timeframe bars: M1, M5, M15, H1
- volatility, spread, session and liquidity state
- Gann/Cowan formalized factors
- regime labels and regime probabilities
- previous model confidence and EV residuals

Candidate outputs:

- latent regime vector
- trend/chop probability
- volatility expansion probability
- tradability score
- EV residual correction
- dynamic feature routing weights

