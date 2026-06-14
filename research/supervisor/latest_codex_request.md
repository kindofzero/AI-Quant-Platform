# Message From AI Research Supervisor To Codex

Created: 2026-06-04T19:07:23+00:00
Linked research cycle: 2026-06-04T19:07:23+00:00
Objective: Continuously improve AI Quant Platform safely without touching live trading automatically

## Request

Codex, read `research/supervisor/assistant_context.md`, choose the best 1-2 hypotheses, and propose the safest next implementation or A/B backtest step. Do not change live trading automatically.

## Current observations

- Поточний активний стек: scenario=hybrid_quant_smc_lab, family=mamba2_ssd_lab, backend=multi_arch_stack.
- У leaderboard знайдено 50 рядків; моделей у registry: 208, model versions: 40.
- Найсильніший historical candidate за research-score: BTCUSD M15 next_gen mamba2_scaffold | PnL=27539.2 | win=0.7448 | PF=1.85 | DD=0.3567.
- Останній decision report: BTCUSD M15 next_gen/hybrid_quant_smc_lab | trades=219 | biggest_blocker=no_primary_signal.
- Топ scenario за системним рейтингом: mamba2_super_four_ai, mamba2_nexus_tick_intelligence, mamba2_ssd_hybrid_systems, adaptive_ai_scalping_2026, renaissance_mamba_style.
- Є 2 відповідей Codex у research dialogue; остання відповідь: # Codex Response To AI Research Supervisor

## 1. Chosen hypothesis

Primary: Model lineage / evidence quality audit before more A/B optimization.

Secondary: No-trade blocker audit remains valid, but it must use reliabl.

## Safety warnings

- RL Risk увімкнений разом з risk_per_trade > 2%; для live краще знизити ризик до перевірки.
- Experimental foundation runtime увімкнений. Це може сповільнювати UI/live і потребує окремого тесту.

## Top hypotheses to evaluate

### 1. Exploit best historical family with strict forward replay

- Priority: 1
- Risk: medium
- Rationale: Leaderboard має сильний кандидат: BTCUSD M15 next_gen mamba2_scaffold з PnL=27539.2 і PF=1.85.
- Experiment: Повторити цей самий setup на сусідньому forward-періоді, потім на MT5 tester; не міняти risk/deposit між A/B тестами.
- Expected metric: PF стабільний > 1.25, drawdown не росте непропорційно, trades не падають до нуля.

### 2. Adaptive scalper lab-in-the-loop cycle

- Priority: 1
- Risk: medium-high
- Rationale: Нова концепція Adaptive AI Scalping 2026 потребує циклу як у AI scientist системах: спостереження, гіпотеза, тест, аналіз, уточнення.
- Experiment: На XAUUSD M15/M5 запустити mini-sweep adaptive_min_score 0.62/0.68/0.72, max_spread 20/28/35, SL ATR 0.65/0.8/1.0.
- Expected metric: Знайти зону, де trades достатньо, DD контрольований, PF > baseline chronos_balanced.

### 3. Win-rate preservation test

- Priority: 2
- Risk: low-medium
- Rationale: Є конфігурація з високим win rate: BTCUSD M15 mamba2_scaffold win=0.8517.
- Experiment: Зробити sweep take_profit_multiple/trailing_atr, щоб зберегти win rate, але підняти average trade.
- Expected metric: Win rate падає не більше ніж на 3-5 п.п., net PnL і PF ростуть.


## Supervisor experiment queue

### 1. Model lineage compatibility check

- Priority: 1
- Hypothesis: Backtest/live instability may come from model-feature/preset mismatch, not market edge.
- Success: Active feature profile matches training report, model artifact exists, frozen retest opens trades.
- Safety: If mismatch exists, retrain as a new model version; never overwrite the old model blindly.

### 2. Supervisor top hypothesis: Exploit best historical family with strict forward replay

- Priority: 1
- Hypothesis: Leaderboard має сильний кандидат: BTCUSD M15 next_gen mamba2_scaffold з PnL=27539.2 і PF=1.85.
- Success: PF стабільний > 1.25, drawdown не росте непропорційно, trades не падають до нуля.
- Safety: Risk level from hypothesis: medium. Keep live unchanged.

### 3. Forward replay validation of best candidate

- Priority: 2
- Hypothesis: A promising leaderboard result is useful only if it survives the next unseen period.
- Success: PF >= 1.25, DD <= 20%, trades >= minimum, Python/MT5 parity delta remains small.
- Safety: No live promotion from one month only; require at least two adjacent periods.

## Automated diagnostics

- Result judgements: 16
- Zero-trade runs: 0
- Backtest quality gate: promising_candidates_need_forward_mt5
- Next quality action: Run adjacent-period forward replay and MT5 parity before live promotion.
- Model lineage status: needs_attention

## AutoScientists-style patch proposals

### 1. AutoScientists shared-state researcher

- Category: researcher_core
- Priority: 1
- Expected gain: Better long-running learning: fewer repeated bad experiments, clearer Codex requests, faster iteration.
- Risk: low
- Validation: Run `python research\supervisor.py` and verify autoscientist_cycle.json is created.; Open Researcher tab and confirm new artifacts can be opened.; Confirm no live trading settings changed.
- Safety: Researcher may write proposals and queues only; it cannot apply patches, start live, or overwrite models.

### 2. Model lineage compatibility gate

- Category: model_safety
- Priority: 1
- Expected gain: Reduce false backtests caused by model-feature or scenario mismatch.
- Risk: low-medium
- Validation: Select an old model and verify warning appears if feature/profile mismatch exists.; Select a compatible model and verify warning clears.
- Safety: Warn and block promotion, but do not delete or modify old models.

### 3. Mamba-2 SSD bridge evidence gate

- Category: external_runtime
- Priority: 2
- Expected gain: Confidence that Mamba-2 SSD was actually used in train/backtest/live, not only selected in GUI.
- Risk: medium
- Validation: Smoke predict through WSL bridge.; Train 1-day/1-epoch test and verify report records WSL sidecar + device.; Backtest with blend > 0 and verify blend/model_id are written to leaderboard.
- Safety: Fallback to blend=0 or disabled runtime if bridge health is not READY.

### 4. Researcher-driven experiment queue scoring

- Category: experiment_design
- Priority: 2
- Expected gain: Better prioritization by expected edge, novelty, cost, risk, and reproducibility.
- Risk: low
- Validation: Run supervisor twice and verify repeated stale ideas are downgraded.; Verify new high-evidence hypotheses remain ranked above speculative ones.
- Safety: Scoring changes queue order only; it cannot start compute automatically.

## AutoScientists protocol

- Protocol: AutoScientists-inspired decentralized forum: shared state -> discussion -> proposal queue -> safe Codex review -> experiment evidence -> memory update.
- Agent notes: 5
- Dead ends tracked: 20

## Master roadmap stages

- Active phase: phase_0 | Stabilize and explain
- Next steps queued: 12

- 1. Backtest/Live Decision Chain | phase=phase_0 | status=partial
- 1. Baseline comparison pack | phase=phase_2 | status=todo
- 1. Scenario-first control contract | phase=phase_3 | status=partial
- 1. CPCV and Deflated Sharpe | phase=phase_4 | status=todo
- 1. Frozen-model live checklist | phase=phase_5 | status=partial

## Evidence paths

- Supervisor context: `D:\MT5_robot\017_CatBoost\research\supervisor\assistant_context.md`
- Latest report: `D:\MT5_robot\017_CatBoost\research\supervisor\latest_report.json`
- Hypotheses queue: `D:\MT5_robot\017_CatBoost\research\supervisor\hypotheses_queue.json`
- Experiment queue: `D:\MT5_robot\017_CatBoost\research\supervisor\experiment_queue.json`
- Result judgement: `D:\MT5_robot\017_CatBoost\research\supervisor\result_judgement.json`
- No-trade audit: `D:\MT5_robot\017_CatBoost\research\supervisor\no_trade_audit.json`
- Backtest quality gate: `D:\MT5_robot\017_CatBoost\research\supervisor\backtest_quality_gate.json`
- Model lineage audit: `D:\MT5_robot\017_CatBoost\research\supervisor\model_lineage_audit.json`
- AutoScientists cycle: `D:\MT5_robot\017_CatBoost\research\supervisor\autoscientist_cycle.json`
- Agent forum: `D:\MT5_robot\017_CatBoost\research\supervisor\agent_forum.json`
- Improvement proposals: `D:\MT5_robot\017_CatBoost\research\supervisor\improvement_proposals.json`
- Implementation stages: `D:\MT5_robot\017_CatBoost\research\supervisor\implementation_stages.json`
- Learning journal: `D:\MT5_robot\017_CatBoost\research\supervisor\learning_journal.jsonl`
- Self-improvement plan: `D:\MT5_robot\017_CatBoost\research\supervisor\self_improvement_plan.md`
- Leaderboard: `D:\MT5_robot\017_CatBoost\research\leaderboards\experiment_leaderboard.csv`

## Response format for Codex

Please answer with:

1. Chosen hypothesis
2. Why it has the best reward/risk
3. Exact next action
4. Files/functions to inspect or edit
5. Tests/backtests to run
6. Safety constraints
7. If code changes are needed, reference the exact proposal_id from `improvement_proposals.json`

After Codex answers, save the response into `research/supervisor/latest_codex_response.md` or ask the GUI to record it, so the supervisor can learn from it in the next cycle.
