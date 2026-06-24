# NATIVE INSTITUTIONAL ARCHITECTURE PROTOCOL

**Date:** 2026-06-16  
**Owner:** gpt-5.5-thinking, Zero Master workspace  
**Runtime Boundary:** MT5 + native MQL5 ONNX inference + pure Python training/deployment tools  
**Rejected Paths:** ZMQ, sockets, Docker sidecars, external realtime inference servers  
**Target:** Backtest Score 80+, lower drawdown, stable execution, deterministic feature contract, zero crash deployment

---

## 0. Prime Directive For Future AI Sessions

Do not reintroduce ZMQ, sockets, Docker, web services, or any external realtime inference bridge. The terminal must trade from a local ONNX model using native MQL5 functions only: `OnnxCreate()`, `OnnxSetInputShape()`, `OnnxSetOutputShape()`, `OnnxRun()`, and `OnnxRelease()`.

Python is allowed only for offline or scheduled work: data fetching through the official `MetaTrader5` pip package, training, validation, ONNX export, model promotion, manifest generation, and risk-state file generation.

`config.json` is the source of execution thresholds. The safe minimum is `ml_probability_threshold >= 0.68`. Lower values are forbidden unless a walk-forward validation report proves that the lower threshold reduces drawdown and improves risk-adjusted score.

---

## 1. Current Mission

We are converting the project into a native institutional MT5 architecture. The first implementation target is a deterministic Phase 1 skeleton that can be compiled, smoke-tested, and extended without external infrastructure.

The execution path is:

```text
Python training or exporter
        -> ONNX candidate model
        -> Python validation and manifest
        -> promoted ONNX current model
        -> MQL5 Expert Advisor
        -> native MT5 inference
        -> conservative trade gate
```

---

## 2. Non-Negotiable Engineering Rules

1. **No external realtime bridge.** No ZMQ, sockets, Docker, local HTTP, named pipe, or subprocess inference loop.
2. **No direct overwrite of active models.** Export to candidate, validate, then promote to current. Keep previous for rollback.
3. **No feature ambiguity.** Python and MQL5 must use the same feature order, feature count, normalization policy, and model input shape.
4. **No blind trading.** If model, manifest, feature shape, threshold, spread, risk state, or daily limits fail, the EA must block new entries.
5. **No aggressive defaults.** Missing risk information must reduce risk or block trades, never increase risk.
6. **No score chasing by overtrading.** Quality-over-quantity is mandatory. Default trade cap is 3 trades per day.

---

## 3. Phase 0: Validation Contract

Before any ONNX model is allowed into MT5 execution:

1. Validate the ONNX file with `onnx.checker` when available.
2. Validate inference with `onnxruntime` when available.
3. Compare exported ONNX output against the source model on a fixed smoke input when the source model is available.
4. Save `feature_contract_native.json` with exact feature order and count.
5. Save `model_manifest.json` with model version, symbol, timeframe, threshold, input shape, output shape, and hashes.
6. Reject deployment if output shape is not `[1, 3]` or probabilities are not finite.
7. Promote candidate to current only after validation passes.

---

## 4. Phase 1: Native AI Execution Through ONNX

MT5 owns realtime inference. The EA loads `mt5_trading_model_current.onnx` from the common files folder and runs inference directly in terminal memory.

Required files:

```text
institutional_engine/export_to_onnx.py
institutional_engine/NativeOnnxBot.mq5
institutional_engine/feature_contract_native.json
institutional_engine/model_manifest.json
institutional_engine/risk_state.json
```

Phase 1 implementation scope:

1. Build a deterministic ONNX smoke model with 10 native features.
2. Generate the native feature contract.
3. Generate a model manifest.
4. Validate and promote candidate ONNX to current ONNX.
5. Update MQL5 EA to use fail-safe model loading, threshold inputs, risk multiplier guard, and daily trade cap.

---

## 5. Native Feature Contract

The native Phase 1 feature vector has 10 inputs. This is a stable smoke contract, not the final alpha contract.

```text
0  close_0
1  close_1
2  close_2
3  close_3
4  close_4
5  return_1
6  range_0
7  body_0
8  spread_points
9  atr_proxy_5
```

Rules:

1. Feature order is frozen in `feature_contract_native.json`.
2. MQL5 must fill every feature on every inference call.
3. Model input shape must be `[1, 10]`.
4. Model output shape must be `[1, 3]`, interpreted as `[Buy, Hold, Sell]`.
5. Any future feature expansion must bump `schema_version` and `model_version`.

---

## 6. Phase 2: Sniper Score Optimization

The score target is achieved by reducing weak trades and drawdown, not by forcing more entries.

Default execution gates:

```json
{
  "ml_probability_threshold": 0.68,
  "entry_confidence_threshold": 0.35,
  "max_trades_per_day": 3,
  "profit_lock_trigger": 0.10,
  "profit_lock_giveback": 0.04
}
```

The EA may open a new trade only if:

1. ONNX inference succeeded.
2. Best class is Buy or Sell, not Hold.
3. Best probability is at least threshold.
4. Directional edge over Hold is at least `entry_confidence_threshold`.
5. Spread is below configured max.
6. Daily trade cap is not reached.
7. Risk multiplier is valid and above zero.

---

## 7. Phase 3: Continuous Learning

Weekly update flow:

```text
weekend_trainer.py
        -> MetaTrader5 data fetch
        -> incremental training or fine-tuning
        -> candidate ONNX export
        -> validation
        -> paper/backtest smoke check
        -> promotion or rollback
```

For tree models, use incremental continuation only when the library supports it safely, such as `xgb_model` for XGBoost or `init_model` for CatBoost. If calibration changes, thresholds must be revalidated.

---

## 8. Phase 4: Dynamic Risk Management

Python may write `risk_state.json`. MQL5 may only read it as a local file and apply a multiplier.

Required risk-state schema:

```json
{
  "timestamp_utc": "2026-06-16T17:00:00Z",
  "risk_multiplier": 0.25,
  "mode": "bootstrap_safe"
}
```

Fail-safe behavior:

1. Missing file: use conservative fallback or block trades.
2. Malformed file: block trades.
3. Stale timestamp: block trades.
4. Multiplier outside `[0.0, 1.0]`: block trades.
5. Multiplier equal to `0.0`: explicitly means no new entries.

---

## 9. Deployment And Rollback

The model deployment directory must contain:

```text
mt5_trading_model_candidate.onnx
mt5_trading_model_current.onnx
mt5_trading_model_previous.onnx
model_manifest.json
feature_contract_native.json
```

Promotion rule:

```text
candidate validated -> current copied to previous -> candidate copied to current -> manifest updated
```

Rollback rule:

```text
if EA cannot load current -> stop trading -> operator restores previous -> rerun smoke validation
```

---

## 10. Immediate Implementation Checklist

- [x] Rewrite protocol with feature, validation, fail-safe, deployment, and rollback contracts.
- [x] Inject sniper-safe config defaults.
- [x] Replace dummy exporter with deterministic candidate/current ONNX deployment flow.
- [x] Generate native feature contract and model manifest.
- [x] Replace EA skeleton with safer native ONNX gate.
- [x] Run Python smoke export.
- [x] Run targeted smoke checks: exporter compiles, ONNX checker passed, onnxruntime passed, legacy tier script printed ALL TESTS PASSED although pytest returned exit 5 because no pytest tests were collected.
- [x] Compile `NativeOnnxBot.mq5` with `MetaEditor64.exe`: 0 errors, 0 warnings. Output: `D:\MT5_robot\FPMarketsPortable\MQL5\Experts\NativeOnnxBot.ex5`.

---

## 11. Definition Of Done For Phase 1

Phase 1 is complete when:

1. `python institutional_engine/export_to_onnx.py --smoke` creates candidate/current ONNX artifacts.
2. `feature_contract_native.json` and `model_manifest.json` are generated.
3. `NativeOnnxBot.mq5` contains no ZMQ/socket/Docker dependencies.
4. Thresholds in `config.json` respect sniper defaults.
5. EA blocks trading when the model cannot be loaded or inference fails.
6. The project passes available smoke tests.

---

## 12. Implementation Log

### 2026-06-16 17:42 UTC, Phase 1 Native ONNX Skeleton

Implemented by: gpt-5.5-thinking

Completed:

1. Rewrote this protocol into a native MT5 + ONNX institutional protocol.
2. Enforced the architecture boundary: no ZMQ, no sockets, no Docker, no realtime sidecar inference.
3. Updated sniper-safe defaults in `config.json`:
   - `ml_probability_threshold = 0.68`;
   - `entry_confidence_threshold = 0.35`;
   - `max_trades_per_day = 3`;
   - `profit_lock_trigger = 0.10`;
   - `profit_lock_giveback = 0.04`.
4. Replaced the dummy exporter with candidate/current ONNX deployment flow.
5. Generated `feature_contract_native.json`, `model_manifest.json`, `risk_state.json`, candidate ONNX, and current ONNX.
6. Mirrored deployable artifacts into `mql5/Files`.

Validation:

1. `python institutional_engine/export_to_onnx.py --smoke` completed successfully.
2. `onnx.checker` passed.
3. `onnxruntime` inference passed.
4. Output shape was `[1, 3]` and probabilities were finite.

### 2026-06-16 18:00 UTC, MetaEditor Compatibility And Broker-Safe Execution Gate

Implemented by: gpt-5.5-thinking

Completed:

1. Copied `NativeOnnxBot.mq5` into `D:\MT5_robot\FPMarketsPortable\MQL5\Experts`.
2. Copied ONNX and support artifacts into `D:\MT5_robot\FPMarketsPortable\MQL5\Files`.
3. Fixed native ONNX loading to use terminal-local `MQL5/Files` by default.
4. Added `CTrade` execution gate with magic number, volume normalization, max position gate, ATR-proxy SL/TP, spread gate, risk multiplier gate, and dry-run default.
5. Compiled with `MetaEditor64.exe`.

Validation:

1. Compile result: 0 errors, 0 warnings.
2. Output: `D:\MT5_robot\FPMarketsPortable\MQL5\Experts\NativeOnnxBot.ex5`.
3. Live trading remains intentionally disabled by default through `InpDryRun = true`.

### 2026-06-16 18:12 UTC, Phase 2, Phase 3, And Phase 4 Bootstrap

Implemented by: gpt-5.5-thinking

Completed:

1. Added Phase 2 entry discipline:
   - `InpEntryOnNewBarOnly`;
   - one entry evaluation per bar by default;
   - daily trade cap remains active.
2. Added Phase 2 AI Exit Gate:
   - profit-lock SL adjustment;
   - giveback protection;
   - close-on-model-reversal option;
   - emergency spread close and new-entry block.
3. Created `institutional_engine/risk_state_updater.py` for Phase 4:
   - reads MT5 rates and tick data;
   - classifies spread and volatility regime;
   - writes `risk_state.json` atomically;
   - supports `normal`, `reduced_risk`, `high_volatility`, `spread_stress`, `blocked`, and `bootstrap_safe` modes.
4. Created `institutional_engine/weekend_trainer.py` for Phase 3:
   - fetches MT5 data snapshot;
   - reuses ONNX validation and promotion contract;
   - writes native weekend update reports;
   - syncs artifacts to terminal files.
5. Updated terminal artifacts after risk-state refresh.

Validation:

1. Python compile passed for `export_to_onnx.py`, `risk_state_updater.py`, and `weekend_trainer.py`.
2. `risk_state_updater.py --dry-run` passed and detected `spread_stress` for XAUEUR M15.
3. `risk_state_updater.py` wrote current risk state successfully.
4. `weekend_trainer.py --bars 300 --no-promote` passed, fetched 300 MT5 bars, validated ONNX, and wrote a report.
5. `NativeOnnxBot.mq5` compiled with MetaEditor: 0 errors, 0 warnings.

### 2026-06-16 18:32 UTC, Strategy Tester Dry-Run And Diagnostics

Implemented by: gpt-5.5-thinking

Completed:

1. Created Strategy Tester dry-run config and set files:
   - `D:\MT5_robot\FPMarketsPortable\MQL5\Profiles\Tester\NativeOnnxBot.XAUEUR.M15.dryrun.ini`;
   - `D:\MT5_robot\FPMarketsPortable\MQL5\Profiles\Tester\NativeOnnxBot.XAUEUR.M15.dryrun.set`.
2. Fixed MT5 string input issue in tester config:
   - string inputs must use plain values, not optimization-style `value||value||...` format.
3. Fixed Strategy Tester ONNX model loading by embedding the ONNX model as an MQL5 resource:
   - `#resource "\\Files\\mt5_trading_model_current.onnx" as uchar ExtModel[]`;
   - `OnnxCreateFromBuffer(ExtModel, ONNX_DEFAULT)`.
4. Recompiled `NativeOnnxBot.mq5` after embedded-model patch.
5. Created `institutional_engine/tester_diagnostics.py`.
6. Created `run_native_tester_diagnostics.bat`.

Validation:

1. Embedded ONNX compile passed: 0 errors, 0 warnings.
2. Strategy Tester dry-run passed with native ONNX initialization:
   - ONNX API initialized;
   - CUDA selected by MT5 ONNX runtime;
   - `Native ONNX Engine initialized` confirmed.
3. Diagnostics report passed:
   - `onnx_engine_initialized = true`;
   - `onnx_load_failed = false`;
   - `oninit_failed = false`;
   - `inference_failed_count = 0`;
   - `tester_finished = true`;
   - `history_quality_100 = true`;
   - `bars = 276`.
4. Current smoke model produced no sniper signals under strict thresholds, which is acceptable because this is a Phase 1 path-validation model, not a trained alpha model.
5. Tester risk-state file was not visible inside the agent sandbox, so EA used conservative fallback `risk_multiplier = 0.25`. This is safe for dry-run. Production terminal mode still reads `MQL5/Files/risk_state.json`.

### 2026-06-16 19:04 UTC, Phase 2 Alpha Momentum Candidate

Implemented by: gpt-5.5-thinking

Completed:

1. Added `NativeAlphaMomentumModel` to `institutional_engine/export_to_onnx.py`.
2. Added exporter CLI flag:
   - `python institutional_engine/export_to_onnx.py --alpha-momentum`.
3. Exported and promoted `phase2_alpha_momentum_20260616` to current ONNX.
4. Copied updated ONNX into terminal and MetaEditor resource folders.
5. Recompiled `NativeOnnxBot.mq5` with embedded alpha ONNX.
6. Re-ran Strategy Tester dry-run with `InpDryRun = true`.

Validation:

1. Export passed and generated `model_kind = alpha_momentum`.
2. Embedded ONNX compile passed: 0 errors, 0 warnings.
3. Strategy Tester diagnostics passed:
   - `onnx_api_initialized = true`;
   - `onnx_engine_initialized = true`;
   - `onnx_load_failed = false`;
   - `oninit_failed = false`;
   - `inference_failed_count = 0`;
   - `sniper_buy_count = 5`;
   - `sniper_sell_count = 7`;
   - `tester_finished = true`;
   - `history_quality_100 = true`;
   - `bars = 276`.
4. This confirms the native MT5 ONNX path is no longer only a smoke test. The EA now receives real Buy/Sell sniper signals from the alpha candidate while live trading remains blocked by `InpDryRun = true`.

### 2026-06-16 19:13 UTC, Risk-Noise Reduction And Threshold Sweep Bootstrap

Implemented by: gpt-5.5-thinking

Completed:

1. Added EA input `InpLogRiskFallbackOnce = true`.
2. Added tester-aware risk fallback logging suppression:
   - in Strategy Tester, missing `risk_state.json` is logged once instead of once per entry evaluation;
   - conservative fallback `risk_multiplier = 0.25` remains active.
3. Recompiled `NativeOnnxBot.mq5` after risk-noise patch.
4. Created `institutional_engine/threshold_sweep.py`.
5. Created `run_native_threshold_sweep.bat`.
6. Ran threshold sweep baseline for `ml_probability_threshold = 0.68`.

Validation:

1. Compile passed: 0 errors, 0 warnings.
2. Threshold 0.68 sweep report created:
   - `D:\MT5_robot\017_CatBoost\research\reports\native_threshold_sweep_20260616T191331Z.json`.
3. Threshold 0.68 diagnostics passed:
   - `onnx_engine_initialized = true`;
   - `inference_failed_count = 0`;
   - `sniper_buy_count = 6`;
   - `sniper_sell_count = 10`;
   - `spread_gate_blocks = 24`;
   - `risk_state_missing_count = 2`;
   - `tester_finished = true`;
   - `history_quality_100 = true`;
   - `status = passed`.
4. Attempted longer 0.72/0.76 sweep, but MT5 tester subprocesses outlived the MCP command timeout. Orphan tester processes were stopped manually. These thresholds remain pending for a controlled sequential run.

### 2026-06-16 19:36 UTC, Controlled Threshold Sweep And Tester-Only Order Execution

Implemented by: gpt-5.5-thinking

Completed:

1. Ran controlled one-day threshold sweeps for `0.68`, `0.72`, and `0.76` on XAUEUR M15 from `2026.01.20` to `2026.01.21`.
2. Extended `institutional_engine/threshold_sweep.py` with `--execute-orders-in-tester`.
3. Ran first tester-only non-dry-run execution with:
   - `InpDryRun = false`;
   - `threshold = 0.76`;
   - `InpBaseLot = 0.01`;
   - fallback `risk_multiplier = 0.25`;
   - Strategy Tester only, no live chart execution.
4. Fixed `tester_diagnostics.py` to count EA events from the latest agent segment only, avoiding duplicate counts from combined terminal and agent logs.

Validation:

1. Controlled dry-run threshold results:
   - `0.68`: 0 Buy, 4 Sell, 0 inference failures, passed;
   - `0.72`: 0 Buy, 4 Sell, 0 inference failures, passed;
   - `0.76`: 0 Buy, 2 Sell, 0 inference failures, passed.
2. Tester-only non-dry-run result at threshold `0.76`:
   - `onnx_engine_initialized = true`;
   - `inference_failed_count = 0`;
   - `sniper_sell_count = 1`;
   - `orders_sent = 1`;
   - `model_reversal_closes = 1`;
   - `order_send_failures = 0`;
   - `tester_finished = true`;
   - `history_quality_100 = true`;
   - final tester balance from agent log: `499.13 EUR` from initial `500.00 EUR`.
3. This confirms the native EA can progress from signal-only dry-run to actual Strategy Tester order placement and AI reversal exit. Live trading remains disabled by default through `InpDryRun = true` in the EA source and normal tester configs.

### 2026-06-16 19:43 UTC, Daily Loss Guard And Minimum Hold Gate

Implemented by: gpt-5.5-thinking

Completed:

1. Added EA input `InpMaxDailyRealizedLoss = 5.00`.
2. Added EA input `InpMinHoldMinutesBeforeReversalExit = 30`.
3. Added `GetTodayRealizedPnl()` and `DailyLossGateAllowed()` to block new entries after daily realized loss exceeds the configured limit.
4. Modified AI Exit reversal logic so model reversal close is delayed until the position has been held for at least the configured minimum hold time.
5. Updated `institutional_engine/threshold_sweep.py` so tester configs include the new safety inputs.
6. Recompiled `NativeOnnxBot.mq5` after the loss/hold gate patch.
7. Re-ran tester-only non-dry-run execution at threshold `0.76`.

Validation:

1. Compile passed: 0 errors, 0 warnings.
2. Tester-only non-dry-run result at threshold `0.76` after the patch:
   - `onnx_engine_initialized = true`;
   - `inference_failed_count = 0`;
   - `sniper_sell_count = 1`;
   - `orders_sent = 1`;
   - `model_reversal_closes = 0`;
   - `profit_lock_updates = 6`;
   - `order_send_failures = 0`;
   - `tester_finished = true`;
   - `history_quality_100 = true`.
3. Agent log confirmed one SELL order and multiple profit-lock SL updates.
4. Final tester balance improved from the previous immediate-reversal test:
   - before hold gate: `499.13 EUR`;
   - after hold gate and profit lock: `500.51 EUR`.
5. This confirms the minimum hold gate prevented the premature reversal exit and allowed the AI Exit profit-lock mechanism to function.

---

## 13. Next Phase Execution Plan

### Phase 2 Next Steps

1. Run a broader tester-only non-dry-run campaign across multiple days after the daily loss guard and minimum hold gate patch.
2. Add structured extraction of final balance, drawdown, trade count, and profit factor from Strategy Tester reports.
3. Tune the production alpha model using tester order outcomes, not only signal counts.
4. Tune `InpMaxSpreadPoints`, `InpProfitLockTrigger`, `InpProfitLockGiveback`, and `InpMinHoldMinutesBeforeReversalExit` from tester evidence.
5. Make `risk_state.json` visible inside the tester agent sandbox if exact risk-state testing is required. Conservative fallback is acceptable for dry-run and early tester-only execution validation.

### Phase 3 Next Steps

1. Replace the Phase 3 smoke model export with real CatBoost/XGBoost/PyTorch fine-tuning.
2. Add source-model-to-ONNX parity comparison before promotion.
3. Add walk-forward threshold report before allowing threshold changes.

### Phase 4 Next Steps

1. Schedule `risk_state_updater.py` during active market hours.
2. Copy risk-state updates directly into terminal `MQL5/Files` after every update.
3. Add stale timestamp detection in MQL5 before live trading is enabled.

---

End of protocol. Proceed with native implementation only.

