# AI Quant Platform Roadmap Status

Файл для швидкого повернення до фаз розвитку. Повний машинний roadmap лежить у `research/supervisor/implementation_stages.json`.

## Status Legend

- `done` — вже реалізовано і можна використовувати.
- `partial` — частково реалізовано, але треба доробити UI, live-логіку або агрегацію.
- `todo` — ще треба зробити.
- `planned` — заплановано, але краще робити після попередніх етапів.
- `research_only` — тільки для досліджень, не для live без додаткової перевірки.

## Done

- `0.3 Feature Contract in every model` — паспорт фіч і compatibility gate вже працюють.
- `1.1 Sortino, Calmar and expectancy` — метрики вже рахуються і показуються в деталях бектесту.

## Partial

- `0.1 Backtest/Live Decision Chain` — Python backtest вже пише decision chain; треба live-cycle decision log.
- `0.2 Skipped Signals Report` — Python backtest вже створює `outputs/decision_reports`; треба агрегатор по model/scenario/symbol/timeframe.
- `0.4 Python/MT5 parity score` — parity deltas вже пишуться; треба сильніше винести parity score в Leaderboard UI.
- `1.3 Risk-adjusted monthly score` — AI Top вже враховує win rate, drawdown, PF і monthly profit; треба прозоріша формула.
- `2.3 Active learning experiment queue` — черга ідей є; треба штраф для повторних/застарілих ідей.
- `3.1 Scenario-first control contract` — scenario керує частиною stack/layers/runtime; треба повний contract.
- `3.2 Scenario-specific feature profiles` — частково є; треба жорстко прив'язати до scenario IDs.
- `3.4 Precision 80-92 presets validation` — пресети є; треба AutoBacktest grids і over-filtered маркування.
- `4.3 Constrained RL execution lab` — research напрям є; live тільки після MT5 replay proof.
- `5.1 Frozen-model live checklist` — частково є; треба strong block при critical mismatch.
- `5.2 Live decision logging` — частково є; треба compact JSONL per cycle.
- `5.3 Crash/reconnect/resource guard` — частково є; треба один WSL bridge per port і resource guard.
- `5.4 Server/VPS deployment checklist` — документація/export/import є; треба явні CPU-only/live обмеження.

## Todo

- `0.5 Training early-stop explanation` — target epochs, completed epochs, stop reason.
- `1.2 Regime PnL report` — PnL по HMM/GMM/Hurst режимах.
- `1.4 VaR/CVaR pressure meter` — read-only risk meter.
- `2.1 Baseline comparison pack` — порівняння кожної моделі з простими baseline.
- `2.2 Feature-noise audit` — ablation-тести фіч.
- `2.4 Bayesian AutoBacktest optimizer` — safe parameter suggestions.
- `3.3 Mamba-2 SSD contribution proof` — bridge status, device, latency, blend, sidecar score per decision.
- `4.1 CPCV and Deflated Sharpe` — захист від overfitting і data mining.
- `4.2 Cross-asset graph features` — DXY/yields/BTC/indices/correlations.

## Research Only

- `4.4 World model and multi-agent labs` — тільки research, не live, доки немає baseline і MT5 parity.

## Recommended Next Order

1. `Live Decision Chain`
2. `Skipped Signals Aggregator`
3. `Regime PnL report`
4. `Feature-noise audit`
5. `Baseline comparison pack`
6. `Training early-stop explanation`
7. `Python/MT5 parity score in Leaderboard`
8. `Bayesian AutoBacktest optimizer`
9. `Mamba-2 SSD contribution proof`
