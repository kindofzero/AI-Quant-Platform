# AI Research Supervisor Context

Generated: 2026-06-04T19:07:23+00:00
Objective: Continuously improve AI Quant Platform safely without touching live trading automatically

## What this supervisor does

It reads bot evidence, tracks local research memory, creates trading hypotheses, and proposes safe experiments. It does not place trades and does not change live settings automatically.

## Observations

- Поточний активний стек: scenario=hybrid_quant_smc_lab, family=mamba2_ssd_lab, backend=multi_arch_stack.
- У leaderboard знайдено 50 рядків; моделей у registry: 208, model versions: 40.
- Найсильніший historical candidate за research-score: BTCUSD M15 next_gen mamba2_scaffold | PnL=27539.2 | win=0.7448 | PF=1.85 | DD=0.3567.
- Останній decision report: BTCUSD M15 next_gen/hybrid_quant_smc_lab | trades=219 | biggest_blocker=no_primary_signal.
- Топ scenario за системним рейтингом: mamba2_super_four_ai, mamba2_nexus_tick_intelligence, mamba2_ssd_hybrid_systems, adaptive_ai_scalping_2026, renaissance_mamba_style.
- Є 2 відповідей Codex у research dialogue; остання відповідь: # Codex Response To AI Research Supervisor

## 1. Chosen hypothesis

Primary: Model lineage / evidence quality audit before more A/B optimization.

Secondary: No-trade blocker audit remains valid, but it must use reliabl.

## Warnings

- RL Risk увімкнений разом з risk_per_trade > 2%; для live краще знизити ризик до перевірки.
- Experimental foundation runtime увімкнений. Це може сповільнювати UI/live і потребує окремого тесту.

## Ranked Hypotheses

### 1. Exploit best historical family with strict forward replay

- Priority: 1
- Risk: medium
- Source: leaderboard
- Rationale: Leaderboard має сильний кандидат: BTCUSD M15 next_gen mamba2_scaffold з PnL=27539.2 і PF=1.85.
- Experiment: Повторити цей самий setup на сусідньому forward-періоді, потім на MT5 tester; не міняти risk/deposit між A/B тестами.
- Expected metric: PF стабільний > 1.25, drawdown не росте непропорційно, trades не падають до нуля.

### 2. Adaptive scalper lab-in-the-loop cycle

- Priority: 1
- Risk: medium-high
- Source: scenario_rating
- Rationale: Нова концепція Adaptive AI Scalping 2026 потребує циклу як у AI scientist системах: спостереження, гіпотеза, тест, аналіз, уточнення.
- Experiment: На XAUUSD M15/M5 запустити mini-sweep adaptive_min_score 0.62/0.68/0.72, max_spread 20/28/35, SL ATR 0.65/0.8/1.0.
- Expected metric: Знайти зону, де trades достатньо, DD контрольований, PF > baseline chronos_balanced.

### 3. Win-rate preservation test

- Priority: 2
- Risk: low-medium
- Source: leaderboard
- Rationale: Є конфігурація з високим win rate: BTCUSD M15 mamba2_scaffold win=0.8517.
- Experiment: Зробити sweep take_profit_multiple/trailing_atr, щоб зберегти win rate, але підняти average trade.
- Expected metric: Win rate падає не більше ніж на 3-5 п.п., net PnL і PF ростуть.

### 4. Regime-conditioned scenario routing

- Priority: 2
- Risk: medium
- Source: research_design
- Rationale: Якщо різні scenarios перемагають у різних режимах, один універсальний scenario може бути гірший за router.
- Experiment: Для top-5 scenarios зберегти regime distribution і порівняти PnL/PF окремо для trend, mean-reversion, volatility expansion.
- Expected metric: Знайти regime->scenario mapping, який покращує PF без збільшення DD.

### 5. Portfolio risk budget ablation

- Priority: 3
- Risk: medium
- Source: portfolio_layer
- Rationale: Portfolio Optimization може зменшувати просадку, але іноді занадто душить PnL.
- Experiment: Порівняти hybrid_quant_smc_lab з portfolio ON/OFF та volatility_target 0.08/0.10/0.12 на однаковому періоді.
- Expected metric: DD нижче мінімум на 10-20% при втраті PnL не більше 5-10%.


## Backtest Result Judge

### 1. Promising candidate: BTCUSD M15 next_gen mamba2_scaffold

- Verdict: promising
- Severity: low
- Evidence: PnL=1295.52, PF=2.58, win=71.81%, DD=13.64%, trades=298.
- Recommended action: Validate on adjacent forward period and compare Python vs MT5 parity before changing live defaults.

### 2. Promising candidate: BTCUSD M15 next_gen mamba2_scaffold

- Verdict: promising
- Severity: low
- Evidence: PnL=1055.15, PF=7.62, win=84.93%, DD=14.17%, trades=219.
- Recommended action: Validate on adjacent forward period and compare Python vs MT5 parity before changing live defaults.

### 3. High drawdown candidate: BTCUSD M15 next_gen mamba2_scaffold

- Verdict: overfit_or_risk_too_high
- Severity: high
- Evidence: PnL is positive but drawdown is 35.67%; this can destroy a small account before edge appears.
- Recommended action: Retest with lower risk, max DD stop, profit-lock and portfolio/risk filters. Do not use as live preset yet.

### 4. High drawdown candidate: BTCUSD M15 next_gen mamba2_scaffold

- Verdict: overfit_or_risk_too_high
- Severity: high
- Evidence: PnL is positive but drawdown is 37.74%; this can destroy a small account before edge appears.
- Recommended action: Retest with lower risk, max DD stop, profit-lock and portfolio/risk filters. Do not use as live preset yet.

### 5. Promising candidate: BTCUSD M15 mamba2_ssd_lab xlstm_chronos_track

- Verdict: promising
- Severity: low
- Evidence: PnL=894.19, PF=3.36, win=69.96%, DD=4.49%, trades=263.
- Recommended action: Validate on adjacent forward period and compare Python vs MT5 parity before changing live defaults.

### 6. Promising candidate: BTCUSD M15 xlstm_chronos_lab mamba2_ssd_wsl

- Verdict: promising
- Severity: low
- Evidence: PnL=1685.03, PF=3.65, win=68.53%, DD=2.90%, trades=394.
- Recommended action: Validate on adjacent forward period and compare Python vs MT5 parity before changing live defaults.

### 7. Promising candidate: EURUSD M15 mamba2_ssd_lab mamba2_ssd_wsl

- Verdict: promising
- Severity: low
- Evidence: PnL=122.68, PF=2.15, win=63.73%, DD=5.33%, trades=193.
- Recommended action: Validate on adjacent forward period and compare Python vs MT5 parity before changing live defaults.

### 8. Promising candidate: EURUSD M15 mamba2_ssd_lab mamba2_ssd_wsl

- Verdict: promising
- Severity: low
- Evidence: PnL=254.53, PF=5.54, win=78.38%, DD=1.90%, trades=185.
- Recommended action: Validate on adjacent forward period and compare Python vs MT5 parity before changing live defaults.


## No-Trade Debugger

- Zero-trade runs found: 0
- Single next test: First fix/refresh MT5 history for the selected symbol/timeframe, then repeat baseline without changing model settings.
- Log keyword counts: `{"confidence": 0, "spread": 4, "ai_exit": 0, "strict": 0, "skip": 0, "blocked": 0, "invalid params": 1, "rates": 1}`

- Possible blocker: RL Risk Service | why: RL risk can reduce position size/execution below practical threshold. | test: Run same backtest with RL Risk OFF and fixed risk.

## Backtest Quality Gate

- Status: promising_candidates_need_forward_mt5
- Minimum trades for claim: 20
- Counts: `{"blocked": 0, "weak_evidence": 0, "rejected_or_high_risk": 2, "promising": 14}`
- Next action: Run adjacent-period forward replay and MT5 parity before live promotion.


## Model Lineage Auditor

- Status: needs_attention
- Matching models: 10
- Active feature count: 208

- medium: Catalog model was trained with 204 features, but active pipeline provides 208; 4 trained features are currently absent. Action: Retrain a new model version on the current feature profile, or re-enable the layers used by the old training profile before comparing results.

## Experiment Queue

### 1. Model lineage compatibility check

- Priority: 1
- Symbol/TF: BTCUSD M15
- Engine: audit_then_retrain_if_needed
- Hypothesis: Backtest/live instability may come from model-feature/preset mismatch, not market edge.
- Changes: current_active_profile: record active layers, feature_count, foundation mode; trained_model_profile: record training report feature_count and model artifact; frozen_retest: backtest without changing layers/features
- Success: Active feature profile matches training report, model artifact exists, frozen retest opens trades.
- Safety: If mismatch exists, retrain as a new model version; never overwrite the old model blindly.

### 2. Supervisor top hypothesis: Exploit best historical family with strict forward replay

- Priority: 1
- Symbol/TF: BTCUSD M15
- Engine: controlled_ab_backtest
- Hypothesis: Leaderboard має сильний кандидат: BTCUSD M15 next_gen mamba2_scaffold з PnL=27539.2 і PF=1.85.
- Changes: planned_test: Повторити цей самий setup на сусідньому forward-періоді, потім на MT5 tester; не міняти risk/deposit між A/B тестами.
- Success: PF стабільний > 1.25, drawdown не росте непропорційно, trades не падають до нуля.
- Safety: Risk level from hypothesis: medium. Keep live unchanged.

### 3. Forward replay validation of best candidate

- Priority: 2
- Symbol/TF: BTCUSD M15
- Engine: python_backtest_then_mt5
- Hypothesis: A promising leaderboard result is useful only if it survives the next unseen period.
- Changes: same_settings_next_period: move test window forward, no parameter changes; mt5_parity: run MT5 tester replay after Python result
- Success: PF >= 1.25, DD <= 20%, trades >= minimum, Python/MT5 parity delta remains small.
- Safety: No live promotion from one month only; require at least two adjacent periods.

### 4. LOV/Gann cycle feature A/B

- Priority: 3
- Symbol/TF: BTCUSD M15
- Engine: train_new_model_then_backtest
- Hypothesis: New LOV-inspired cycle features may improve regime context, but can overfit if trusted blindly.
- Changes: control_without_gann_cycles: Gann + Cycles Advanced OFF; test_with_gann_cycles: Gann + Cycles Advanced ON and retrain as a new model version
- Success: PF/win/PnL improve without reducing trades below threshold or increasing DD.
- Safety: Retrain as a separate model; do not overwrite current stable model.


## AutoScientists-Style Self-Improvement Proposals

### 1. AutoScientists shared-state researcher

- Proposal ID: patch_01_20260604T190723Z
- Category: researcher_core
- Priority: 1
- Expected gain: Better long-running learning: fewer repeated bad experiments, clearer Codex requests, faster iteration.
- Risk: low
- Rationale: AutoScientists emphasizes shared state, agent discussion, cross-agent feedback, and dead-end registries. The bot needs the same loop for trading experiments.
- Affected files: research/supervisor.py, ui.py, BOT_GUIDE.md
- Validation: Run `python research\supervisor.py` and verify autoscientist_cycle.json is created.; Open Researcher tab and confirm new artifacts can be opened.; Confirm no live trading settings changed.
- Safety gate: Researcher may write proposals and queues only; it cannot apply patches, start live, or overwrite models.

### 2. Model lineage compatibility gate

- Proposal ID: patch_02_20260604T190723Z
- Category: model_safety
- Priority: 1
- Expected gain: Reduce false backtests caused by model-feature or scenario mismatch.
- Risk: low-medium
- Rationale: Model lineage audit reports 1 issue(s). Backtest/live should know when selected model and active layers diverge.
- Affected files: research/supervisor.py, ui.py, main.py, training/
- Validation: Select an old model and verify warning appears if feature/profile mismatch exists.; Select a compatible model and verify warning clears.
- Safety gate: Warn and block promotion, but do not delete or modify old models.

### 3. Mamba-2 SSD bridge evidence gate

- Proposal ID: patch_03_20260604T190723Z
- Category: external_runtime
- Priority: 2
- Expected gain: Confidence that Mamba-2 SSD was actually used in train/backtest/live, not only selected in GUI.
- Risk: medium
- Rationale: External WSL runtime requires proof: bridge READY, CUDA/device recorded, sidecar prediction blended, and report contains `trained@cuda` or sidecar metrics.
- Affected files: research/supervisor.py, mamba2_wsl_bridge.py, main.py, ui.py
- Validation: Smoke predict through WSL bridge.; Train 1-day/1-epoch test and verify report records WSL sidecar + device.; Backtest with blend > 0 and verify blend/model_id are written to leaderboard.
- Safety gate: Fallback to blend=0 or disabled runtime if bridge health is not READY.

### 4. Researcher-driven experiment queue scoring

- Proposal ID: patch_04_20260604T190723Z
- Category: experiment_design
- Priority: 2
- Expected gain: Better prioritization by expected edge, novelty, cost, risk, and reproducibility.
- Risk: low
- Rationale: Top hypotheses should not be chosen only by priority; they need novelty and validation-cost scoring.
- Affected files: research/supervisor.py, ui.py
- Validation: Run supervisor twice and verify repeated stale ideas are downgraded.; Verify new high-evidence hypotheses remain ranked above speculative ones.
- Safety gate: Scoring changes queue order only; it cannot start compute automatically.

### 5. Python-vs-MT5 parity referee

- Proposal ID: patch_05_20260604T190723Z
- Category: backtest_quality
- Priority: 2
- Expected gain: Higher trust in leaderboard by separating fast research backtests from realistic MT5 evidence.
- Risk: low
- Rationale: User repeatedly observed Python/MT5 differences; the researcher should flag candidates without MT5 confirmation.
- Affected files: research/supervisor.py, training/experiment_leaderboard.py, ui.py
- Validation: Find same model/period in Python and MT5 rows.; Compute parity delta for PnL, trades, win rate, drawdown.; Mark large mismatch as `needs_mt5_validation`.
- Safety gate: Do not promote Python-only results above MT5-confirmed results for live.


## Research Agent Forum

### Analyst / evidence

- Verdict: prioritize reproducible candidates over raw PnL
- Confidence: 0.82
- Evidence: Best score row: BTCUSD M15 next_gen mamba2_scaffold | PnL=27539.2 PF=1.85 DD=0.3567
- Proposal: Promote only candidates that survive adjacent-period Python+MT5 replay with known trade count.
- Safety: Reject any claim with unknown trades, zero trades, or one-period-only evidence.

### Experimenter / queue

- Verdict: run controlled A/B batches instead of ad-hoc single tests
- Confidence: 0.78
- Evidence: Current experiment queue has 5 hypotheses; promising=14; blocked_or_weak=0.
- Proposal: Convert top hypotheses into small queued A/B experiments with one changed variable per run.
- Safety: Freeze live settings; write every run to leaderboard with model_id, risk, blend, engine, and trade count.

### Skeptic / risk

- Verdict: block self-improvement unless validation is measurable
- Confidence: 0.86
- Evidence: Lineage status=needs_attention; zero_trade_runs=0; warnings=2 log tails inspected.
- Proposal: Require before/after metrics and rollback path for every patch proposal.
- Safety: No automatic code write, live promotion, or model overwrite from the researcher.

### Code Steward / implementation

- Verdict: make the researcher produce patch-ready Codex requests
- Confidence: 0.8
- Evidence: The current system already writes assistant_context.md and latest_codex_request.md.
- Proposal: Add self_improvement_plan.md and improvement_proposals.json so Codex receives concrete files, tests, and safety constraints.
- Safety: Codex/user review remains the approval gate; Researcher is a planner, not a committer.

### Memory Keeper / learning

- Verdict: track dead ends and repeated ideas to avoid wasting compute
- Confidence: 0.74
- Evidence: Prior cycles=29; repeated ideas=Exploit best historical family with strict forward replay(29), Adaptive scalper lab-in-the-loop cycle(29), Win-rate preservation test(29).
- Proposal: Persist a learning journal with accepted, rejected, repeated, and dead-end ideas after every cycle.
- Safety: Dead-end registry should downgrade repeated failed ideas instead of deleting them.


## Master Roadmap Implementation Stages

- Source: research/AI_QUANT_PLATFORM_MASTER_ROADMAP.md
- Active phase: phase_0 | Stabilize and explain
- Next queued implementation steps: 12

- phase_0: Stabilize and explain | status=in_progress | open_tasks=4
- phase_1: Stronger metrics | status=in_progress | open_tasks=3
- phase_2: Research discipline | status=planned | open_tasks=4
- phase_3: Scenario intelligence | status=planned | open_tasks=4
- phase_4: Advanced research | status=planned | open_tasks=3
- phase_5: Production hardening | status=planned | open_tasks=4

Top safe next steps:
- 0.1: Backtest/Live Decision Chain | phase=phase_0 | action=Decision chain is written for Python backtests; next add the same live-cycle decision log.
- 2.1: Baseline comparison pack | phase=phase_2 | action=Generate baseline rows automatically after a model backtest.
- 3.1: Scenario-first control contract | phase=phase_3 | action=Store full scenario presets for family, layers, runtime, router, foundation and risk gate.
- 4.1: CPCV and Deflated Sharpe | phase=phase_4 | action=Implement as Researcher-only report first.
- 5.1: Frozen-model live checklist | phase=phase_5 | action=Block live if compatibility gate is critical unless user explicitly overrides.
- 0.2: Skipped Signals Report | phase=phase_0 | action=Python backtests now write decision_reports; next aggregate skip reasons by model, scenario, symbol and timeframe.

## Current Bot Snapshot

```json
{
  "config": {
    "symbols": [
      "XAUUSD"
    ],
    "timeframe": "M15",
    "stack_family": "mamba2_ssd_lab",
    "scenario": "hybrid_quant_smc_lab",
    "selected_stack_scenario": "hybrid_quant_smc_lab",
    "selected_layer_preset": "hybrid_quant_smc_lab",
    "sequence_backend": "multi_arch_stack",
    "foundation_mode": "disabled",
    "experimental_runtime": "mamba2_ssd_wsl",
    "risk_per_trade": 0.03,
    "entry_confidence_threshold": 0.1,
    "max_trades_per_day": 0,
    "active_layers": [
      "legacy_signal_pipeline",
      "feature_pipeline",
      "triple_barrier_labeling",
      "meta_labeling",
      "sample_weighting",
      "model_registry",
      "sequence_models",
      "xlstm_layer",
      "tcn_layer",
      "patchtst_layer",
      "tft_layer",
      "orderflow_tick_ai_layer",
      "xgboost_stacker",
      "sentiment_service",
      "unsupervised_regime_service",
      "rl_risk_service",
      "portfolio_optimization_layer",
      "ensemble_layer"
    ]
  },
  "leaderboard": {
    "rows": 50,
    "best_by_score": [
      {
        "time": "2026-06-04T17:07:55.911690+00:00",
        "run_type": "mt5_backtest",
        "symbol": "BTCUSD",
        "timeframe": "M15",
        "family": "next_gen",
        "scenario": "mamba2_scaffold",
        "net_pnl": 27539.2,
        "win_rate": 0.7448,
        "profit_factor": 1.85,
        "drawdown": 0.3567,
        "trades": 290,
        "trades_known": true
      },
      {
        "time": "2026-06-04T17:05:03.875394+00:00",
        "run_type": "python_backtest",
        "symbol": "BTCUSD",
        "timeframe": "M15",
        "family": "next_gen",
        "scenario": "mamba2_scaffold",
        "net_pnl": 3008.46,
        "win_rate": 0.8517,
        "profit_factor": 7.972,
        "drawdown": 0.3774,
        "trades": 209,
        "trades_known": true
      },
      {
        "time": "2026-06-04T16:07:04.214931+00:00",
        "run_type": "python_backtest",
        "symbol": "BTCUSD",
        "timeframe": "M15",
        "family": "mamba2_ssd_lab",
        "scenario": "mamba2_ssd_wsl",
        "net_pnl": 1786.93,
        "win_rate": 0.6942,
        "profit_factor": 3.996,
        "drawdown": 0.0313,
        "trades": 399,
        "trades_known": true
      },
      {
        "time": "2026-06-04T16:19:10.362005+00:00",
        "run_type": "python_backtest",
        "symbol": "BTCUSD",
        "timeframe": "M15",
        "family": "mamba2_ssd_lab",
        "scenario": "mamba2_ssd_wsl",
        "net_pnl": 1785.16,
        "win_rate": 0.6915,
        "profit_factor": 3.93,
        "drawdown": 0.0264,
        "trades": 402,
        "trades_known": true
      },
      {
        "time": "2026-06-04T15:36:45.229504+00:00",
        "run_type": "python_backtest",
        "symbol": "BTCUSD",
        "timeframe": "M15",
        "family": "mamba2_ssd_lab",
        "scenario": "mamba2_ssd_wsl",
        "net_pnl": 1678.52,
        "win_rate": 0.694,
        "profit_factor": 4.077,
        "drawdown": 0.0207,
        "trades": 366,
        "trades_known": true
      }
    ],
    "best_by_win_rate": [
      {
        "time": "2026-06-04T17:05:03.875394+00:00",
        "run_type": "python_backtest",
        "symbol": "BTCUSD",
        "timeframe": "M15",
        "family": "next_gen",
        "scenario": "mamba2_scaffold",
        "net_pnl": 3008.46,
        "win_rate": 0.8517,
        "profit_factor": 7.972,
        "drawdown": 0.3774,
        "trades": 209,
        "trades_known": true
      },
      {
        "time": "2026-06-04T17:27:57.961655+00:00",
        "run_type": "python_backtest",
        "symbol": "BTCUSD",
        "timeframe": "M15",
        "family": "next_gen",
        "scenario": "mamba2_scaffold",
        "net_pnl": 1055.15,
        "win_rate": 0.8493,
        "profit_factor": 7.619,
        "drawdown": 0.1417,
        "trades": 219,
        "trades_known": true
      },
      {
        "time": "2026-06-04T16:37:56.729145+00:00",
        "run_type": "python_backtest",
        "symbol": "EURUSD",
        "timeframe": "M15",
        "family": "mamba2_ssd_lab",
        "scenario": "mamba2_ssd_wsl",
        "net_pnl": 254.53,
        "win_rate": 0.7838,
        "profit_factor": 5.536,
        "drawdown": 0.019,
        "trades": 185,
        "trades_known": true
      },
      {
        "time": "2026-06-04T15:41:39.526702+00:00",
        "run_type": "mt5_backtest",
        "symbol": "BTCUSD",
        "timeframe": "M15",
        "family": "mamba2_ssd_lab",
        "scenario": "mamba2_ssd_wsl",
        "net_pnl": 1261.79,
        "win_rate": 0.7751,
        "profit_factor": 4.51,
        "drawdown": 0.0656,
        "trades": 289,
        "trades_known": true
      },
      {
        "time": "2026-06-04T16:29:41.227047+00:00",
        "run_type": "python_backtest",
        "symbol": "EURUSD",
        "timeframe": "M15",
        "family": "mamba2_ssd_lab",
        "scenario": "mamba2_ssd_wsl",
        "net_pnl": 248.69,
        "win_rate": 0.7672,
        "profit_factor": 5.16,
        "drawdown": 0.0189,
        "trades": 189,
        "trades_known": true
      }
    ],
    "zero_trade_like": 0,
    "families": {
      "next_gen": {
        "rows": 7,
        "best_score": 27785.555,
        "best": {
          "time": "2026-06-04T17:07:55.911690+00:00",
          "run_type": "mt5_backtest",
          "symbol": "BTCUSD",
          "timeframe": "M15",
          "family": "next_gen",
          "scenario": "mamba2_scaffold",
          "net_pnl": 27539.2,
          "win_rate": 0.7448,
          "profit_factor": 1.85,
          "drawdown": 0.3567,
          "trades": 290,
          "trades_known": true
        }
      },
      "mamba2_ssd_lab": {
        "rows": 41,
        "best_score": 2349.1047118504025,
        "best": {
          "time": "2026-06-04T16:07:04.214931+00:00",
          "run_type": "python_backtest",
          "symbol": "BTCUSD",
          "timeframe": "M15",
          "family": "mamba2_ssd_lab",
          "scenario": "mamba2_ssd_wsl",
          "net_pnl": 1786.93,
          "win_rate": 0.6942,
          "profit_factor": 3.996,
          "drawdown": 0.0313,
          "trades": 399,
          "trades_known": true
        }
      },
      "xlstm_chronos_lab": {
        "rows": 2,
        "best_score": 2211.6209832407803,
        "best": {
          "time": "2026-06-04T16:56:26.871014+00:00",
          "run_type": "python_backtest",
          "symbol": "BTCUSD",
          "timeframe": "M15",
          "family": "xlstm_chronos_lab",
          "scenario": "mamba2_ssd_wsl",
          "net_pnl": 1685.03,
          "win_rate": 0.6853,
          "profit_factor": 3.654,
          "drawdown": 0.029,
          "trades": 394,
          "trades_known": true
        }
      }
    }
  },
  "top_scenarios": [
    {
      "key": "mamba2_super_four_ai",
      "title": "Mamba-2 Super Four AI",
      "family": "mamba2_ssd_lab",
      "preset": "mamba2_super_four_ai_stack",
      "rank": 1,
      "score": 100,
      "risk": "very high",
      "summary": "Super Four AI wraps real Mamba-2 SSD WSL with the four strongest production-quality non-scalping AI companions in this build: xLSTM regime memory, PatchTST market structure transformer, TimesNet multi-period temporal reasoning and OrderFlow CNN/Transformer microstructure. XGBoost director, regime/RL risk and portfolio guards keep it testable."
    },
    {
      "key": "mamba2_nexus_tick_intelligence",
      "title": "Nexus Tick Intelligence",
      "family": "mamba2_ssd_lab",
      "preset": "nexus_tick_mamba2_stack",
      "rank": 2,
      "score": 99,
      "risk": "very high",
      "summary": "Nexus Tick Intelligence is the highest-tech scenario: tick/order-flow features -> real Mamba-2 SSD -> xLSTM memory -> PatchTST/TFT/attention reasoning -> XGBoost director -> RL/Risk/Regime/AI Exit. Use as research flagship, not first blind live."
    },
    {
      "key": "mamba2_ssd_hybrid_systems",
      "title": "Hybrid Systems Mamba-2 SSD",
      "family": "mamba2_ssd_lab",
      "preset": "mamba2_hybrid_reasoning_stack",
      "rank": 3,
      "score": 99,
      "risk": "high",
      "summary": "Best-designed Mamba-2 path for real trading validation: Market Data -> Feature Extraction -> real Mamba-2 SSD -> xLSTM memory -> Attention reasoning -> RL execution -> MT5."
    },
    {
      "key": "adaptive_ai_scalping_2026",
      "title": "Adaptive AI Scalping 2026",
      "family": "xlstm_chronos_lab",
      "preset": "adaptive_ai_scalping_2026",
      "rank": 4,
      "score": 98,
      "risk": "high",
      "summary": "Adaptive AI Scalping System: regime AI, setup AI, RL execution, Risk AI, ensemble voting, microstructure, liquidity/FVG, volatility and scanner workflow."
    },
    {
      "key": "renaissance_mamba_style",
      "title": "Renaissance Mamba-2 SSD Lab",
      "family": "mamba2_ssd_lab",
      "preset": "renaissance_mamba_style",
      "rank": 5,
      "score": 98,
      "risk": "high",
      "summary": "Renaissance-style anomaly/inefficiency research powered by real WSL Mamba-2 SSD: hidden regimes, robust anomaly statistics, order-flow context, TCN local patterns, XGBoost/meta-labeling confirmation and strict risk."
    },
    {
      "key": "mamba2_ssd_state_space_rl",
      "title": "State Space + RL Systems",
      "family": "mamba2_ssd_lab",
      "preset": "mamba2_state_space_rl_stack",
      "rank": 6,
      "score": 97,
      "risk": "very high",
      "summary": "State Space + RL systems: Mamba + PPO, Mamba + SAC and DreamerV3 + Mamba direction for execution/risk research."
    },
    {
      "key": "renaissance_lab",
      "title": "Renaissance Lab",
      "family": "xlstm_chronos_lab",
      "preset": "renaissance_lab",
      "rank": 7,
      "score": 97,
      "risk": "medium-high",
      "summary": "Renaissance-style lab for inefficiency hunting: HMM/GMM hidden regimes, anomalies, robust statistics, meta-labeling, ensembles and strict risk/execution control."
    },
    {
      "key": "hybrid_quant_smc_lab",
      "title": "Hybrid AI Quant SMC",
      "family": "xlstm_chronos_lab",
      "preset": "hybrid_quant_smc_lab",
      "rank": 8,
      "score": 96,
      "risk": "medium-high",
      "summary": "Найсильніший практичний quant/SMC кандидат: SMC, статистика, цикли, AI, RL, order-flow, volatility і portfolio optimization. Головний конкурент Mamba-2 Hybrid у реальних A/B тестах."
    },
    {
      "key": "mamba2_ssd_wsl_lab",
      "title": "Mamba-2 SSD WSL Lab",
      "family": "mamba2_ssd_lab",
      "preset": "xlstm_chronos_core",
      "rank": 9,
      "score": 95,
      "risk": "high",
      "summary": "Автономний WSL2/Linux Mamba-2 SSD lab: Windows GUI керує bridge, а реальний `mamba-ssm` працює в Ubuntu на RTX GPU. Безпечний лише для research, доки не натреновані окремі Mamba-2 ваги."
    },
    {
      "key": "renaissance_mamba1_lab",
      "title": "Renaissance Mamba-1 Lab",
      "family": "xlstm_chronos_lab",
      "preset": "renaissance_mamba1_lab",
      "rank": 10,
      "score": 94,
      "risk": "high",
      "summary": "Renaissance-style Mamba-1 lab: Mamba selective-state sequence memory over anomaly/regime features, TCN local pattern assist, XGBoost/meta-labeling confirmation and strict risk."
    }
  ],
  "counts": {
    "experiments": 50,
    "model_registry": 208,
    "model_versions": 40,
    "codex_requests": 32,
    "codex_responses": 2,
    "experiment_queue": 4,
    "lineage_issues": 1,
    "zero_trade_runs": 0,
    "backtest_quality_status": "promising_candidates_need_forward_mt5",
    "improvement_proposals": 5,
    "agent_forum_notes": 5
  }
}
```

## Suggested next prompt for Codex

Проаналізуй `research/supervisor/assistant_context.md`, вибери 1-2 гіпотези з найкращим reward/risk, запусти або підготуй A/B backtest без зміни live-режиму.

## Dialogue Bridge

- Latest request to Codex: `D:\MT5_robot\017_CatBoost\research\supervisor\latest_codex_request.md`
- Latest response from Codex: `D:\MT5_robot\017_CatBoost\research\supervisor\latest_codex_response.md`
- Codex research brief: `D:\MT5_robot\017_CatBoost\research\supervisor\codex_research_brief.md`
- Next best actions: `D:\MT5_robot\017_CatBoost\research\supervisor\next_best_actions.json`
- Request queue: `D:\MT5_robot\017_CatBoost\research\supervisor\codex_requests.jsonl`
- Response queue: `D:\MT5_robot\017_CatBoost\research\supervisor\codex_responses.jsonl`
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
