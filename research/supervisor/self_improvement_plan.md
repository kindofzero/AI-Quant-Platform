# Research Supervisor Self-Improvement Plan

Generated: 2026-06-04T19:07:23+00:00

## Design Principle

This module follows an AutoScientists-inspired loop: shared state, agent discussion, proposal filtering, safe Codex review, experiment evidence, and memory update. It is not allowed to edit live trading or overwrite models by itself.

## Agent Forum

### Analyst / evidence

- Verdict: prioritize reproducible candidates over raw PnL
- Confidence: 0.82
- Evidence: Best score row: BTCUSD M15 next_gen mamba2_scaffold | PnL=27539.2 PF=1.85 DD=0.3567
- Proposal: Promote only candidates that survive adjacent-period Python+MT5 replay with known trade count.
- Safety gate: Reject any claim with unknown trades, zero trades, or one-period-only evidence.

### Experimenter / queue

- Verdict: run controlled A/B batches instead of ad-hoc single tests
- Confidence: 0.78
- Evidence: Current experiment queue has 5 hypotheses; promising=14; blocked_or_weak=0.
- Proposal: Convert top hypotheses into small queued A/B experiments with one changed variable per run.
- Safety gate: Freeze live settings; write every run to leaderboard with model_id, risk, blend, engine, and trade count.

### Skeptic / risk

- Verdict: block self-improvement unless validation is measurable
- Confidence: 0.86
- Evidence: Lineage status=needs_attention; zero_trade_runs=0; warnings=2 log tails inspected.
- Proposal: Require before/after metrics and rollback path for every patch proposal.
- Safety gate: No automatic code write, live promotion, or model overwrite from the researcher.

### Code Steward / implementation

- Verdict: make the researcher produce patch-ready Codex requests
- Confidence: 0.80
- Evidence: The current system already writes assistant_context.md and latest_codex_request.md.
- Proposal: Add self_improvement_plan.md and improvement_proposals.json so Codex receives concrete files, tests, and safety constraints.
- Safety gate: Codex/user review remains the approval gate; Researcher is a planner, not a committer.

### Memory Keeper / learning

- Verdict: track dead ends and repeated ideas to avoid wasting compute
- Confidence: 0.74
- Evidence: Prior cycles=29; repeated ideas=Exploit best historical family with strict forward replay(29), Adaptive scalper lab-in-the-loop cycle(29), Win-rate preservation test(29).
- Proposal: Persist a learning journal with accepted, rejected, repeated, and dead-end ideas after every cycle.
- Safety gate: Dead-end registry should downgrade repeated failed ideas instead of deleting them.

## Patch Proposals

### patch_01_20260604T190723Z: AutoScientists shared-state researcher

- Category: researcher_core
- Priority: 1
- Expected gain: Better long-running learning: fewer repeated bad experiments, clearer Codex requests, faster iteration.
- Risk: low
- Rationale: AutoScientists emphasizes shared state, agent discussion, cross-agent feedback, and dead-end registries. The bot needs the same loop for trading experiments.
- Affected files: research/supervisor.py, ui.py, BOT_GUIDE.md
- Validation: Run `python research\supervisor.py` and verify autoscientist_cycle.json is created.; Open Researcher tab and confirm new artifacts can be opened.; Confirm no live trading settings changed.
- Safety gate: Researcher may write proposals and queues only; it cannot apply patches, start live, or overwrite models.

### patch_02_20260604T190723Z: Model lineage compatibility gate

- Category: model_safety
- Priority: 1
- Expected gain: Reduce false backtests caused by model-feature or scenario mismatch.
- Risk: low-medium
- Rationale: Model lineage audit reports 1 issue(s). Backtest/live should know when selected model and active layers diverge.
- Affected files: research/supervisor.py, ui.py, main.py, training/
- Validation: Select an old model and verify warning appears if feature/profile mismatch exists.; Select a compatible model and verify warning clears.
- Safety gate: Warn and block promotion, but do not delete or modify old models.

### patch_03_20260604T190723Z: Mamba-2 SSD bridge evidence gate

- Category: external_runtime
- Priority: 2
- Expected gain: Confidence that Mamba-2 SSD was actually used in train/backtest/live, not only selected in GUI.
- Risk: medium
- Rationale: External WSL runtime requires proof: bridge READY, CUDA/device recorded, sidecar prediction blended, and report contains `trained@cuda` or sidecar metrics.
- Affected files: research/supervisor.py, mamba2_wsl_bridge.py, main.py, ui.py
- Validation: Smoke predict through WSL bridge.; Train 1-day/1-epoch test and verify report records WSL sidecar + device.; Backtest with blend > 0 and verify blend/model_id are written to leaderboard.
- Safety gate: Fallback to blend=0 or disabled runtime if bridge health is not READY.

### patch_04_20260604T190723Z: Researcher-driven experiment queue scoring

- Category: experiment_design
- Priority: 2
- Expected gain: Better prioritization by expected edge, novelty, cost, risk, and reproducibility.
- Risk: low
- Rationale: Top hypotheses should not be chosen only by priority; they need novelty and validation-cost scoring.
- Affected files: research/supervisor.py, ui.py
- Validation: Run supervisor twice and verify repeated stale ideas are downgraded.; Verify new high-evidence hypotheses remain ranked above speculative ones.
- Safety gate: Scoring changes queue order only; it cannot start compute automatically.

### patch_05_20260604T190723Z: Python-vs-MT5 parity referee

- Category: backtest_quality
- Priority: 2
- Expected gain: Higher trust in leaderboard by separating fast research backtests from realistic MT5 evidence.
- Risk: low
- Rationale: User repeatedly observed Python/MT5 differences; the researcher should flag candidates without MT5 confirmation.
- Affected files: research/supervisor.py, training/experiment_leaderboard.py, ui.py
- Validation: Find same model/period in Python and MT5 rows.; Compute parity delta for PnL, trades, win rate, drawdown.; Mark large mismatch as `needs_mt5_validation`.
- Safety gate: Do not promote Python-only results above MT5-confirmed results for live.

## Shared State Snapshot

```json
{
  "champion": {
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
  "dead_ends": [
    {
      "symbol": "BTCUSD",
      "timeframe": "M15",
      "family": "next_gen",
      "scenario": "mamba2_scaffold",
      "reason": "zero_or_tiny_trade_result"
    },
    {
      "symbol": "BTCUSD",
      "timeframe": "M15",
      "family": "next_gen",
      "scenario": "mamba2_scaffold",
      "reason": "zero_or_tiny_trade_result"
    },
    {
      "symbol": "BTCUSD",
      "timeframe": "M15",
      "family": "next_gen",
      "scenario": "mamba2_scaffold",
      "reason": "zero_or_tiny_trade_result"
    },
    {
      "symbol": "BTCUSD",
      "timeframe": "M15",
      "family": "mamba2_ssd_lab",
      "scenario": "mamba2_ssd_wsl",
      "reason": "zero_or_tiny_trade_result"
    },
    {
      "symbol": "EURUSD",
      "timeframe": "M15",
      "family": "mamba2_ssd_lab",
      "scenario": "mamba2_ssd_wsl",
      "reason": "zero_or_tiny_trade_result"
    },
    {
      "symbol": "EURUSD",
      "timeframe": "M15",
      "family": "mamba2_ssd_lab",
      "scenario": "mamba2_ssd_wsl",
      "reason": "zero_or_tiny_trade_result"
    },
    {
      "symbol": "EURUSD",
      "timeframe": "M15",
      "family": "mamba2_ssd_lab",
      "scenario": "mamba2_ssd_wsl",
      "reason": "zero_or_tiny_trade_result"
    },
    {
      "symbol": "BTCUSD",
      "timeframe": "M15",
      "family": "mamba2_ssd_lab",
      "scenario": "mamba2_ssd_wsl",
      "reason": "zero_or_tiny_trade_result"
    }
  ],
  "novelty_scores": [
    {
      "title": "Exploit best historical family with strict forward replay",
      "priority": 1,
      "seen_before": 29,
      "novelty": 0.2,
      "combined_score": 0.24
    },
    {
      "title": "Adaptive scalper lab-in-the-loop cycle",
      "priority": 1,
      "seen_before": 29,
      "novelty": 0.2,
      "combined_score": 0.24
    },
    {
      "title": "Win-rate preservation test",
      "priority": 2,
      "seen_before": 29,
      "novelty": 0.2,
      "combined_score": 0.12
    },
    {
      "title": "Regime-conditioned scenario routing",
      "priority": 2,
      "seen_before": 29,
      "novelty": 0.2,
      "combined_score": 0.12
    },
    {
      "title": "Portfolio risk budget ablation",
      "priority": 3,
      "seen_before": 29,
      "novelty": 0.2,
      "combined_score": 0.08
    }
  ]
}
```
