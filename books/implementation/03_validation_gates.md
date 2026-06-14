# Validation Gates

## Why

The project already exposed a typical quant failure: a risk overlay looked useful but was actually receiving mismatched features and producing a constant score. The validation layer must catch this automatically.

## Required Gates

## 1. Feature Contract Gate

Check:

- expected features exist
- no all-null columns
- no constant score
- train/inference column names match
- post-score context is not accidentally used as model input unless intended

## 2. Score Distribution Gate

For every model:

- prediction min/max
- standard deviation
- quantiles
- per-month dispersion
- per-regime dispersion

Fail if:

- score std is near zero
- all trades receive same multiplier
- score distribution is shifted compared to calibration

## 3. OOS Gate

Run by month:

- March 2026
- April 2026
- May 2026

Compare:

- baseline
- EV filter
- school risk multiplier
- regime-aware EV lower-bound

## 4. Python vs MT5 Parity Gate

For each window:

- trade count
- entry time drift
- side drift
- entry/exit price drift
- PnL drift
- drawdown drift

Fail if Python and MT5 disagree materially.

## 5. Regime Robustness Gate

Break down performance by:

- trend/chop
- volatility low/high
- session
- spread regime
- symbol
- model family

## 6. Practical Risk Gate

Do not optimize only PnL. Track:

- max drawdown
- profit factor
- tail loss
- monthly hit rate
- turnover
- cost sensitivity
- worst 5 percent trades
- recovery time

## Promotion Rule

A model can move forward only if it improves at least one of:

- lower drawdown
- better downside tail
- higher EV lower-bound
- better month-to-month stability
- reduced execution drift

without destroying:

- coverage
- profit factor
- Python/MT5 parity
- regime diversity

