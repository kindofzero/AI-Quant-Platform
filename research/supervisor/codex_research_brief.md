# Codex Research Brief

Created: 2026-06-04T19:07:23+00:00
Objective: Continuously improve AI Quant Platform safely without touching live trading automatically

## Короткий висновок агента

Research Agent працює як read-only дослідник: збирає факти з leaderboard, моделей, сценаріїв, логів і конфігурації, після чого формує гіпотези, пропозиції та безпечні наступні кроки для Codex.

## Поточний стан

- Active scenario: `hybrid_quant_smc_lab`
- Stack family: `mamba2_ssd_lab`
- Runtime: `mamba2_ssd_wsl`
- Backtest quality gate: `promising_candidates_need_forward_mt5`
- Model lineage status: `needs_attention`
- Hypotheses generated: 5
- Improvement proposals: 5

## Найсильніші кандидати з історії

1. `BTCUSD` `M15` `next_gen/mamba2_scaffold` | PnL=27539.2 | PF=1.85 | Win=0.7448 | DD=0.3567
2. `BTCUSD` `M15` `next_gen/mamba2_scaffold` | PnL=3008.46 | PF=7.972 | Win=0.8517 | DD=0.3774
3. `BTCUSD` `M15` `mamba2_ssd_lab/mamba2_ssd_wsl` | PnL=1786.93 | PF=3.996 | Win=0.6942 | DD=0.0313
4. `BTCUSD` `M15` `mamba2_ssd_lab/mamba2_ssd_wsl` | PnL=1785.16 | PF=3.93 | Win=0.6915 | DD=0.0264
5. `BTCUSD` `M15` `mamba2_ssd_lab/mamba2_ssd_wsl` | PnL=1678.52 | PF=4.077 | Win=0.694 | DD=0.0207

## Що робити далі

### next_01. Перевірити сумісність активної моделі зі сценарієм і фічами

- Priority: 1
- Why: Model lineage auditor status: needs_attention. Це може давати фальшиві backtest/live результати.
- Action: Знайти mismatch між active model, feature contract, layers і scenario; підсилити warning перед backtest/live.
- Files: research/supervisor.py, ui.py, main.py, training/
- Validation: Run `python research\supervisor.py`.; Open `research/supervisor/model_lineage_audit.json` and confirm issue count is clear.; Select one compatible model and one old model; warning should differ.
- Safety: Не видаляти і не перетирати старі моделі; тільки попереджати або блокувати live promotion.
- Source: patch_02_20260604T190723Z

### next_02. Зробити parity referee для Python vs MT5 кандидатів

- Priority: 1
- Why: Backtest quality gate: promising_candidates_need_forward_mt5; next=Run adjacent-period forward replay and MT5 parity before live promotion.
- Action: Для топових моделей порівняти Python і MT5 на однакових датах/ризику/model_id/blend; позначити розбіжності як needs_mt5_validation.
- Files: research/supervisor.py, training/experiment_leaderboard.py, ui.py
- Validation: Find paired Python/MT5 rows for same model_id, symbol, timeframe, period.; Compute PnL/trades/win/DD deltas.; Confirm leaderboard keeps MT5-confirmed candidates above Python-only claims for live decisions.
- Safety: Не змінювати торгову логіку; це тільки аудит довіри до результатів.
- Source: patch_05_20260604T190723Z

### next_03. Додати evidence gate для Mamba-2 SSD bridge

- Priority: 2
- Why: Mamba-2 SSD має бути доведена артефактами: bridge READY, CUDA/device, sidecar metrics, blend у leaderboard.
- Action: У train/backtest/live звіти додати короткий доказ: bridge_status, device, sidecar_artifact, blend, fallback_reason.
- Files: mamba2_wsl_bridge.py, main.py, ui.py, research/supervisor.py
- Validation: Run bridge smoke predict.; Run tiny backtest with blend > 0.; Confirm report and leaderboard show Mamba blend/device evidence.
- Safety: Якщо bridge не READY, fallback має бути явним і видимим, а не тихим.
- Source: patch_03_20260604T190723Z

### next_04. A/B перевірка: Model lineage compatibility check

- Priority: 2
- Why: Backtest/live instability may come from model-feature/preset mismatch, not market edge.
- Action: Run from GUI Backtest/Controls using the listed setup; keep live trading unchanged.
- Files: research/supervisor.py, main.py, ui.py, research/leaderboards/experiment_leaderboard.csv
- Validation: Active feature profile matches training report, model artifact exists, frozen retest opens trades.; Feature count mismatch, missing artifact, or frozen retest still has zero trades.
- Safety: If mismatch exists, retrain as a new model version; never overwrite the old model blindly.
- Source: exp_01_20260604T190723Z

### next_05. Не повторювати dead-end ідеї без нової причини

- Priority: 3
- Why: Research memory tracks repeated ideas and zero/tiny-trade dead ends.
- Action: Перед новою нічною чергою порівняти planned scenarios із `dead_end_registry` і понизити повторні слабкі ідеї.
- Files: research/supervisor/autoscientist_cycle.json, research/supervisor/learning_journal.jsonl
- Validation: Run two supervisor cycles and confirm stale repeated hypotheses are not promoted above stronger evidence.; Confirm dead-end records stay visible instead of being silently deleted.
- Safety: Не видаляти історичні експерименти; тільки тегувати і ранжувати нижче.
- Source: autoscientist_memory

## Що не робити автоматично

- Не змінювати live-трейдинг без окремого підтвердження.
- Не перетирати старі моделі: кожне навчання має створювати нову версію.
- Не вірити Python-only backtest без MT5 або явної позначки `research only`.
- Не вважати Mamba-2 SSD використаною, якщо у звіті немає bridge/device/blend evidence.

## AutoScientists memory

- Protocol: AutoScientists-inspired decentralized forum: shared state -> discussion -> proposal queue -> safe Codex review -> experiment evidence -> memory update.
- Dead ends tracked: 20
- Novelty scores: 5

## Files

- Full context: `D:\MT5_robot\017_CatBoost\research\supervisor\assistant_context.md`
- Latest Codex request: `D:\MT5_robot\017_CatBoost\research\supervisor\latest_codex_request.md`
- Next actions JSON: `D:\MT5_robot\017_CatBoost\research\supervisor\next_best_actions.json`
- Latest report JSON: `D:\MT5_robot\017_CatBoost\research\supervisor\latest_report.json`
- Learning journal: `D:\MT5_robot\017_CatBoost\research\supervisor\learning_journal.jsonl`
