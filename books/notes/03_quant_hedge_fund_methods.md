# Quant And Hedge-Fund Methods

## Core Problem

Most strategies look good in backtest because they accidentally optimize noise, ignore costs, or fail under regime change. Institutional quant research is mostly about avoiding false discoveries.

## Publicly Known Method Classes

## 1. Factor Research

Examples:

- momentum
- value
- carry
- quality
- volatility
- liquidity
- seasonality
- residual reversal

For our FX/CFD bot:

- volatility-normalized momentum
- session-specific momentum
- liquidity-adjusted mean reversion
- volatility expansion after compression
- spread-sensitive EV

## 2. Statistical Arbitrage

Core ideas:

- residual modeling
- baskets and pairs
- cointegration
- cross-sectional ranking
- mean reversion after factor neutralization

Weakness:

- crowding
- transaction costs
- regime breaks
- hidden beta exposure

## 3. Trend Following / CTA

Public example: Man AHL research on trend following and speed  
URL: https://www.man.com/es/insights/need-for-speed-trend-following

Core ideas:

- multi-horizon trend
- volatility targeting
- crisis alpha
- cost-aware rebalancing speed

For our bot:

- avoid one fixed trend horizon
- estimate regime and adapt horizon
- use speed only when costs and liquidity allow it

## 4. Meta-Labeling

Source: Marcos Lopez de Prado, Advances in Financial Machine Learning.

Core idea:

The primary model proposes a trade. The meta-model decides whether the trade is worth taking.

For our bot:

```text
primary signal -> meta-label tradability -> EV lower-bound -> risk size
```

## 5. Purged And Embargoed Validation

Core idea:

Do not allow overlapping labels or future leakage between train and test.

For our bot:

- month-based OOS
- purged CV for training
- embargo around event labels
- Python vs MT5 parity

## 6. Execution And Microstructure

Source: Larry Harris, Trading and Exchanges.

Core risks:

- spread
- slippage
- liquidity
- queue position
- latency
- broker execution drift

For our bot:

- model edge in ATR is not enough
- EV must be net of costs
- MT5 execution replay must match Python simulation

## 7. Risk Management

Institutional systems usually separate:

- signal risk
- model risk
- execution risk
- portfolio risk
- regime risk
- drawdown risk

For our bot:

- regime-aware exposure caps
- volatility targeting
- conformal EV lower-bound
- drawdown throttle
- symbol/session caps

## What We Should Copy

Copy the discipline, not the mythology:

- many weak signals
- strict validation
- costs-aware modeling
- regime attribution
- automated research reports
- kill-switches for decaying edge

