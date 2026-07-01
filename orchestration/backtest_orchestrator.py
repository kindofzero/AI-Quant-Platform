from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from backtester import Backtester
from layer_presets import apply_layer_preset, get_layer_presets
from quality_gates import model_readiness_gate, source_snapshot_drift_gate
from research.gann.gann_backtester import GannStandaloneBacktester
from research.gann.gann_report import write_gann_backtest_report
from stack_aliases import MAMBA_STYLE_SETTINGS_KEY, is_mamba_style_family


class BacktestOrchestrator:
    """Owns Python, MT5, Gann, and preset backtest workflows.

    The orchestration still delegates domain services to TradingApplication during
    the transition, but the public workflow bodies live outside main.py.
    """

    def __init__(self, app: Any) -> None:
        object.__setattr__(self, "app", app)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def run_backtest(
        self,
        symbols: list[str],
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float | None = None,
        entry_confidence_threshold: float | None = None,
        expected_model_id: str | None = None,
        progress_callback: object | None = None,
    ) -> list[dict[str, object]]:
        outputs: list[dict[str, object]] = []
        original_wsl_mamba2_blend_weight = float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0)
        original_mamba3_blend_weight = float(getattr(self.config, "mamba3_blend_weight", 0.30) or 0.30)
        start_date, end_date = self._validate_backtest_period(start_date, end_date)
        confidence_threshold = (
            float(self.risk_manager.entry_confidence_threshold)
            if entry_confidence_threshold is None
            else max(0.0, min(float(entry_confidence_threshold), 1.0))
        )
        self.config.entry_confidence_threshold = confidence_threshold
        self.risk_manager.entry_confidence_threshold = confidence_threshold
        self.mt5_tester.risk_manager.entry_confidence_threshold = confidence_threshold
        self._emit_progress(progress_callback, "backtest", 2, "Connecting to MT5 for Python backtest")
        self.connector.connect()
        try:
            total_symbols = max(len(symbols), 1)
            for index, symbol in enumerate(symbols, start=1):
                base = ((index - 1) / total_symbols) * 100.0
                model_status = self.get_symbol_model_status(symbol, timeframe)
                self._enforce_expected_model_id(
                    symbol=symbol,
                    timeframe=timeframe,
                    model_status=model_status,
                    expected_model_id=expected_model_id,
                    mode_label="Python backtest",
                )
                self._enforce_forward_boundary(
                    symbol=symbol,
                    timeframe=timeframe,
                    model_status=model_status,
                    start_date=start_date,
                    end_date=end_date,
                    mode_label="Python backtest",
                )
                feature_contract_check = self._apply_model_feature_contract_for_inference(
                    symbol=symbol,
                    timeframe=timeframe,
                    model_status=model_status,
                )
                artifact_identity_check = self._validate_active_model_artifact_identity(
                    symbol=symbol,
                    timeframe=timeframe,
                    model_status=model_status,
                )
                sidecar_policy_check = self._apply_backtest_sidecar_policy(model_status)
                self._emit(progress_callback, {"type": "status", "message": f"Running backtest for {symbol} {timeframe}"})
                if not model_status.get("has_core_stack", False):
                    self.logger.info("Backtest for %s %s uses dedicated symbol-scoped artifact paths, but no saved dedicated stack metadata exists yet.", symbol, timeframe)
                self._emit_progress(progress_callback, "backtest", base + 5, f"Preparing signal stack for {symbol}")
                meta_model, signal_engine = self._signal_stack(symbol, timeframe)
                history_warmup = self.app.dataset_loader.warm_up_python_backtest_history(
                    symbol=symbol,
                    timeframe=timeframe,
                    start_date=start_date,
                    end_date=end_date,
                    progress_callback=progress_callback,
                )
                self._emit_progress(progress_callback, "backtest", base + 20, f"Loading dataset for {symbol}")
                dataset = self.app.dataset_loader.load_backtest_dataset(symbol, timeframe, bars, start_date, end_date, history_warmup=history_warmup)
                self._validate_backtest_primary_dataset(
                    symbol=symbol,
                    timeframe=timeframe,
                    frame=dataset,
                    start_date=start_date,
                    end_date=end_date,
                )
                requested_backtest_engine = str(getattr(self.config, "backtest_engine", "custom_event") or "custom_event").strip().lower()
                execution_dataset = (
                    self.app.dataset_loader.load_backtest_execution_dataset(symbol, timeframe, bars, start_date, end_date)
                    if requested_backtest_engine in {"custom_event", "custom", "event", "custom_event_engine"}
                    else None
                )
                timeframe_context = self.app.dataset_loader.load_multi_timeframe_datasets(symbol, timeframe, bars, start_date, end_date, primary_dataset=dataset)
                snapshots = self.app.dataset_loader.capture_backtest_snapshots(
                    symbol=symbol,
                    timeframe=timeframe,
                    dataset=dataset,
                    timeframe_context=timeframe_context,
                    source="python_backtest",
                    start_date=start_date,
                    end_date=end_date,
                )
                signal_engine.set_multi_timeframe_context(symbol, timeframe, timeframe_context)
                symbol_info = self.connector.symbol_info(symbol)
                contract_size = float(getattr(symbol_info, "trade_contract_size", 100000.0) or 100000.0)
                requested_fixed_lot = self.config.backtest_fixed_lot if fixed_lot is None else fixed_lot
                normalized_fixed_lot = (
                    self.risk_manager.normalize_volume(symbol_info, requested_fixed_lot)
                    if lot_mode.lower() == "fixed"
                    else requested_fixed_lot
                )
                self._emit_progress(progress_callback, "backtest", base + 40, f"Running simulation for {symbol}")
                backtester = Backtester(
                    signal_engine=signal_engine,
                    meta_model=meta_model,
                    risk_manager=self.risk_manager,
                    spread_points=self.config.spread_points_backtest,
                    slippage_points=self.config.backtest_slippage_points,
                    commission_per_lot=self.config.commission_per_lot,
                    initial_equity=self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                    contract_size=contract_size,
                    lot_mode=lot_mode,
                    fixed_lot=normalized_fixed_lot,
                    point_size=float(getattr(symbol_info, "point", 0.0001) or 0.0001),
                    use_historical_spread=bool(self.config.backtest_use_historical_spread),
                    intrabar_mode=self.config.backtest_intrabar_mode,
                    close_open_positions_at_end=bool(self.config.backtest_close_open_positions_at_end),
                    close_on_flat_signal=bool(getattr(self.config, "backtest_close_on_flat_signal", True)),
                    symbol_info=symbol_info,
                    mt5_parity_mode=bool(self.config.backtest_mt5_parity_mode),
                    allow_walk_forward_refit=bool(getattr(self.config, "backtest_allow_walk_forward_refit", False)),
                    use_model_risk_multiplier=bool(self.config.backtest_use_model_risk_multiplier),
                    engine=str(getattr(self.config, "backtest_engine", "custom_event") or "custom_event"),
                    allow_engine_fallback=bool(getattr(self.config, "backtest_allow_engine_fallback", False)),
                    execution_timeframe=(
                        "TICK"
                        if str(getattr(self.config, "backtest_execution_mode", "m1_replay") or "m1_replay").strip().lower() == "tick_replay"
                        else str(getattr(self.config, "backtest_execution_timeframe", "M1") or "M1")
                    ),
                )
                result = backtester.run(symbol, dataset, execution_df=execution_dataset)
                result.signal_summary["feature_contract_check"] = feature_contract_check
                result.signal_summary["artifact_identity_check"] = artifact_identity_check
                result.signal_summary["backtest_sidecar_policy"] = sidecar_policy_check
                result.signal_summary["model_readiness_gate"] = self._model_readiness_gate_report(model_status)
                if bool(getattr(self.config, "backtest_enforce_signal_integrity", True)):
                    self._validate_backtest_signal_integrity(
                        symbol=symbol,
                        timeframe=timeframe,
                        result=result,
                        feature_contract_check=feature_contract_check,
                    )
                else:
                    self.logger.warning(
                        "Backtest signal integrity enforcement disabled for %s %s; continuing despite contract/runtime drift.",
                        symbol,
                        timeframe,
                    )
                self._emit_progress(progress_callback, "backtest", base + 80, f"Saving outputs for {symbol}")
                parity_label = self._parity_label(
                    symbol=symbol,
                    timeframe=timeframe,
                    start_date=start_date,
                    end_date=end_date,
                    model_status=model_status,
                )
                trades_path = Path("outputs") / f"backtest_{parity_label}_trades.csv"
                equity_path = Path("outputs") / f"backtest_{parity_label}_equity.csv"
                result.trades.to_csv(trades_path, index=False)
                result.equity_curve.to_csv(equity_path, index=True)
                parity_summary_path = self._write_parity_summary(
                    mode="python_backtest",
                    label=parity_label,
                    payload={
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "model_id": str(model_status.get("model_display_id", "") or ""),
                        "stack_family": self.config.stack_family,
                        "stack_variant": model_status.get("stack_variant", ""),
                        "mode": "python_backtest",
                        "mt5_parity_mode": bool(self.config.backtest_mt5_parity_mode),
                        "training_period": {
                            "start_date": str(model_status.get("training_start_date", "") or ""),
                            "end_date": str(model_status.get("training_end_date", "") or ""),
                        },
                        "test_period": {
                            "start_date": start_date or "",
                            "end_date": end_date or "",
                        },
                        "signal_summary": result.signal_summary,
                        "stats": result.stats,
                    },
                )
                parity_compare_path = self._write_parity_compare_if_ready(label=parity_label)
                decision_report_path_obj = (
                    self.root
                    / "outputs"
                    / "decision_reports"
                    / f"decision_{parity_label}_{datetime.now().strftime('%Y%m%dT%H%M%S')}.json"
                )
                manifest_path = self.app.dataset_loader.persist_dataset_manifest(
                    manifest_type="python_backtest",
                    symbol=symbol,
                    timeframe=timeframe,
                    bars=bars,
                    start_date=start_date,
                    end_date=end_date,
                    snapshots=snapshots,
                    parameters={
                        "initial_deposit": self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                        "risk_per_trade": self.risk_manager.risk_per_trade,
                        "max_drawdown": self.risk_manager.max_drawdown,
                        "profit_lock_trigger": self.risk_manager.profit_lock_trigger,
                        "profit_lock_giveback": self.risk_manager.profit_lock_giveback,
                        "entry_confidence_threshold": confidence_threshold,
                        "forward_mode": self.config.backtest_forward_mode,
                        "lot_mode": lot_mode,
                        "fixed_lot": normalized_fixed_lot,
                        "spread_points_backtest": self.config.spread_points_backtest,
                        "backtest_slippage_points": self.config.backtest_slippage_points,
                        "backtest_intrabar_mode": self.config.backtest_intrabar_mode,
                        "backtest_execution_mode": str(getattr(self.config, "backtest_execution_mode", "m1_replay") or "m1_replay"),
                        "backtest_execution_timeframe": str(
                            result.signal_summary.get(
                                "execution_timeframe",
                                str(getattr(self.config, "backtest_execution_timeframe", "M1") or "M1"),
                            )
                        ),
                        "backtest_use_historical_spread": self.config.backtest_use_historical_spread,
                        "backtest_close_on_flat_signal": bool(getattr(self.config, "backtest_close_on_flat_signal", True)),
                        "backtest_mt5_parity_mode": self.config.backtest_mt5_parity_mode,
                        "backtest_allow_walk_forward_refit": bool(getattr(self.config, "backtest_allow_walk_forward_refit", False)),
                        "backtest_validation_mode": str(result.signal_summary.get("backtest_validation_mode", "deployable_frozen") or "deployable_frozen"),
                        "backtest_use_model_risk_multiplier": self.config.backtest_use_model_risk_multiplier,
                        "backtest_engine": str(getattr(self.config, "backtest_engine", "custom_event") or "custom_event"),
                        "resolved_backtest_engine": result.signal_summary.get("resolved_backtest_engine", "custom_event"),
                        "sequence_backend": self.config.sequence_backend,
                        "stack_family": self.config.stack_family,
                        "backtest_sidecar_policy": sidecar_policy_check,
                        "wsl_mamba2_blend_weight": self._mamba2_ssd_effective_blend_weight(),
                        "mamba3_blend_weight": self._mamba3_effective_blend_weight(),
                    },
                    artifacts={
                        "trades_path": str(trades_path.resolve()),
                        "equity_path": str(equity_path.resolve()),
                        "parity_summary_path": parity_summary_path,
                        "parity_compare_path": parity_compare_path,
                        "decision_report_path": str(decision_report_path_obj.resolve()),
                    },
                    notes={
                        "selected_preset": self.config.selected_layer_preset,
                        "stack_family": self.config.stack_family,
                        "walk_forward_metrics": result.walk_forward_metrics,
                        "signal_summary": result.signal_summary,
                        "backtest_stats": result.stats,
                    },
                )
                source_drift_report, source_drift_report_path = self._write_source_snapshot_drift_report(
                    label=parity_label,
                    model_status=model_status,
                    backtest_manifest_path=manifest_path,
                )
                result.signal_summary["source_snapshot_drift_gate"] = source_drift_report
                result.signal_summary["source_snapshot_drift_report_path"] = source_drift_report_path
                if parity_summary_path:
                    try:
                        parity_payload = json.loads(Path(parity_summary_path).read_text(encoding="utf-8"))
                        if isinstance(parity_payload, dict):
                            parity_payload["signal_summary"] = result.signal_summary
                            parity_payload["source_snapshot_drift_gate"] = source_drift_report
                            parity_payload["source_snapshot_drift_report_path"] = source_drift_report_path
                            Path(parity_summary_path).write_text(json.dumps(parity_payload, indent=2, ensure_ascii=False), encoding="utf-8")
                    except Exception as exc:
                        self.logger.warning("Could not attach source drift report to parity summary: %s", exc)
                decision_report_path = self._write_decision_report(
                    target=decision_report_path_obj,
                    symbol=symbol,
                    timeframe=timeframe,
                    start_date=start_date,
                    end_date=end_date,
                    model_status=model_status,
                    stats=result.stats,
                    signal_summary=result.signal_summary,
                    manifest_path=manifest_path,
                    trades_path=trades_path,
                    equity_path=equity_path,
                    parity_summary_path=parity_summary_path,
                    parity_compare_path=parity_compare_path,
                )
                payload = {
                    "type": "backtest",
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "stack_family": self.config.stack_family,
                    "scenario": self.config.selected_stack_scenario,
                    "bars": bars,
                    "stats": result.stats,
                    "walk_forward_metrics": result.walk_forward_metrics,
                    "sample_trade": result.sample_trade,
                    "trades_path": str(trades_path.resolve()),
                    "equity_path": str(equity_path.resolve()),
                    "parity_summary_path": parity_summary_path,
                    "parity_compare_path": parity_compare_path,
                    "decision_report_path": decision_report_path,
                    "manifest_path": str(manifest_path.resolve()),
                    "start_date": start_date or "",
                    "end_date": end_date or "",
                    "initial_deposit": self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                    "risk_per_trade": self.risk_manager.risk_per_trade,
                    "max_drawdown": self.risk_manager.max_drawdown,
                    "profit_lock_trigger": self.risk_manager.profit_lock_trigger,
                    "profit_lock_giveback": self.risk_manager.profit_lock_giveback,
                    "entry_confidence_threshold": confidence_threshold,
                    "forward_mode": self.config.backtest_forward_mode,
                    "lot_mode": lot_mode,
                    "fixed_lot": normalized_fixed_lot,
                    "active_layers": list(self.config.layer_toggles.active_layers()),
                    "hud_rows": list(signal_engine.latest_hud_rows),
                    "sequence_metrics": list(signal_engine.latest_sequence_metrics),
                    "signal_summary": result.signal_summary,
                    "backtest_engine": str(getattr(self.config, "backtest_engine", "custom_event") or "custom_event"),
                    "resolved_backtest_engine": result.signal_summary.get("resolved_backtest_engine", "custom_event"),
                    "backtest_execution_mode": str(getattr(self.config, "backtest_execution_mode", "m1_replay") or "m1_replay"),
                    "backtest_execution_timeframe": str(
                        result.signal_summary.get(
                            "execution_timeframe",
                            str(getattr(self.config, "backtest_execution_timeframe", "M1") or "M1"),
                        )
                    ),
                    "backtest_close_on_flat_signal": bool(getattr(self.config, "backtest_close_on_flat_signal", True)),
                    "backtest_allow_walk_forward_refit": bool(getattr(self.config, "backtest_allow_walk_forward_refit", False)),
                    "backtest_validation_mode": str(result.signal_summary.get("backtest_validation_mode", "deployable_frozen") or "deployable_frozen"),
                    "backtest_sidecar_policy": sidecar_policy_check,
                    "wsl_mamba2_blend_weight": self._mamba2_ssd_effective_blend_weight(),
                    "model_health_rows": self._build_model_health_rows(symbol, timeframe, signal_engine),
                    "model_status": model_status,
                }
                self._register_backtest_experiment(
                    symbol=symbol,
                    timeframe=timeframe,
                    model_status=model_status,
                    payload=payload,
                )
                outputs.append(payload)
                self._emit(progress_callback, payload)
                self._emit_progress(progress_callback, "backtest", (index / total_symbols) * 100.0, f"Finished {symbol}")

                if progress_callback is None:
                    print(f"\n=== {symbol} {timeframe} ===")
                    self.cli.print_backtest(result.stats, result.walk_forward_metrics)
                    if result.sample_trade:
                        print("Sample trade:")
                        for key, value in result.sample_trade.items():
                            print(f"  {key}: {value}")
                    print(f"Saved trades to {trades_path}")
                    print(f"Saved equity curve to {equity_path}")
        finally:
            self.config.wsl_mamba2_blend_weight = original_wsl_mamba2_blend_weight
            self.config.mamba3_blend_weight = original_mamba3_blend_weight
            self.connector.shutdown()
            self._emit_progress(progress_callback, "backtest", 100, "Python backtest finished")
        return outputs

    def run_gann_backtest(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float | None = None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        start_date, end_date = self._validate_backtest_period(start_date, end_date)
        self._emit_progress(progress_callback, "gann_backtest", 2, f"Connecting to MT5 for Gann standalone backtest: {symbol}")
        self.connector.connect()
        try:
            self._emit(progress_callback, {"type": "status", "message": f"Running Gann standalone backtest for {symbol} {timeframe}"})
            self._emit_progress(progress_callback, "gann_backtest", 15, f"Loading dataset for {symbol}")
            dataset = self.app.dataset_loader.load_backtest_dataset(symbol, timeframe, bars, start_date, end_date)
            snapshots = self.app.dataset_loader.capture_backtest_snapshots(
                symbol=symbol,
                timeframe=timeframe,
                dataset=dataset,
                timeframe_context={timeframe.upper(): dataset},
                source="gann_standalone_backtest",
                start_date=start_date,
                end_date=end_date,
            )
            symbol_info = self.connector.symbol_info(symbol)
            contract_size = float(getattr(symbol_info, "trade_contract_size", 100000.0) or 100000.0)
            requested_fixed_lot = self.config.backtest_fixed_lot if fixed_lot is None else fixed_lot
            normalized_fixed_lot = (
                self.risk_manager.normalize_volume(symbol_info, requested_fixed_lot)
                if str(lot_mode).lower() == "fixed"
                else requested_fixed_lot
            )
            self._emit_progress(progress_callback, "gann_backtest", 45, f"Simulating Gann standalone for {symbol}")
            backtester = GannStandaloneBacktester(
                self.config,
                spread_points=self.config.spread_points_backtest,
                commission_per_lot=self.config.commission_per_lot,
                initial_equity=self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                contract_size=contract_size,
                lot_mode=lot_mode,
                fixed_lot=normalized_fixed_lot,
                point_size=float(getattr(symbol_info, "point", 0.0001) or 0.0001),
                slippage_points=self.config.backtest_slippage_points,
                use_historical_spread=bool(self.config.backtest_use_historical_spread),
                intrabar_mode=self.config.backtest_intrabar_mode,
                close_open_positions_at_end=bool(self.config.backtest_close_open_positions_at_end),
                symbol_info=symbol_info,
            )
            result = backtester.run(symbol, dataset)
            self._emit_progress(progress_callback, "gann_backtest", 80, f"Saving Gann outputs for {symbol}")
            report_paths = write_gann_backtest_report(
                result=result,
                symbol=symbol,
                timeframe=timeframe,
                output_root=self.root / "outputs" / "gann",
                test_start_date=start_date or "",
                test_end_date=end_date or "",
                modules=self.config.resolved_gann_modules(),
            )
            manifest_path = self.app.dataset_loader.persist_dataset_manifest(
                manifest_type="gann_standalone_backtest",
                symbol=symbol,
                timeframe=timeframe,
                bars=bars,
                start_date=start_date,
                end_date=end_date,
                snapshots=snapshots,
                parameters={
                        "initial_deposit": self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                        "risk_per_trade": self.risk_manager.risk_per_trade,
                        "max_drawdown": self.risk_manager.max_drawdown,
                        "profit_lock_trigger": self.risk_manager.profit_lock_trigger,
                        "profit_lock_giveback": self.risk_manager.profit_lock_giveback,
                        "entry_confidence_threshold": self.risk_manager.entry_confidence_threshold,
                        "forward_mode": self.config.backtest_forward_mode,
                    "lot_mode": lot_mode,
                    "fixed_lot": normalized_fixed_lot,
                    "spread_points_backtest": self.config.spread_points_backtest,
                    "backtest_slippage_points": self.config.backtest_slippage_points,
                    "backtest_intrabar_mode": self.config.backtest_intrabar_mode,
                    "backtest_use_historical_spread": self.config.backtest_use_historical_spread,
                    "gann_mode": "standalone",
                    "gann_modules": self.config.resolved_gann_modules(),
                    "gann_weight": self.config.gann.weight,
                    "gann_threshold": self.config.gann.standalone_threshold,
                },
                artifacts=report_paths,
                notes={
                    "research_layer": "gann_standalone",
                    "signal_summary": result.signal_summary,
                },
            )
            payload = {
                "type": "gann_backtest",
                "symbol": symbol,
                "timeframe": timeframe,
                "stack_family": "gann",
                "scenario": "gann_standalone",
                "bars": bars,
                "stats": result.stats,
                "sample_trade": result.sample_trade,
                "trades_path": report_paths["trades_path"],
                "equity_path": report_paths["equity_path"],
                "signals_path": report_paths["signals_path"],
                "report_path": report_paths["report_path"],
                "manifest_path": str(manifest_path.resolve()),
                "start_date": start_date or "",
                "end_date": end_date or "",
                "initial_deposit": self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                "risk_per_trade": self.risk_manager.risk_per_trade,
                "max_drawdown": self.risk_manager.max_drawdown,
                "profit_lock_trigger": self.risk_manager.profit_lock_trigger,
                "profit_lock_giveback": self.risk_manager.profit_lock_giveback,
                "entry_confidence_threshold": self.risk_manager.entry_confidence_threshold,
                "forward_mode": self.config.backtest_forward_mode,
                "lot_mode": lot_mode,
                "fixed_lot": normalized_fixed_lot,
                "signal_summary": result.signal_summary,
                "research_layer": "gann_standalone",
                "gann_mode": "standalone",
                "gann_modules": self.config.resolved_gann_modules(),
            }
            self._register_gann_backtest_experiment(symbol=symbol, timeframe=timeframe, payload=payload)
            self._emit(progress_callback, payload)
            self._emit_progress(progress_callback, "gann_backtest", 100, f"Finished Gann standalone {symbol}")
            return payload
        finally:
            self.connector.shutdown()
            self._emit_progress(progress_callback, "gann_backtest", 100, "Gann standalone backtest finished")

    def _live_market_reopen_time(self, *args, **kwargs):
        return self.app.live_orchestrator._live_market_reopen_time(*args, **kwargs)
    def _current_live_market_pause(self, *args, **kwargs):
        return self.app.live_orchestrator._current_live_market_pause(*args, **kwargs)
    def run_live(self, *args, **kwargs):
        return self.app.live_orchestrator.run_live(*args, **kwargs)
    def interactive(self) -> None:
        from ui import TradingGUI

        TradingGUI(self, self.config).run()

    def run_mt5_backtest(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float | None = None,
        visual: bool = True,
        shutdown_terminal: bool = False,
        entry_confidence_threshold: float | None = None,
        expected_model_id: str | None = None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        original_wsl_mamba2_blend_weight = float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0)
        original_mamba3_blend_weight = float(getattr(self.config, "mamba3_blend_weight", 0.30) or 0.30)
        self._emit_progress(progress_callback, "mt5_backtest", 2, f"Connecting for MT5 tester launch: {symbol}")
        self.connector.connect(ipc_recovery=True)
        try:
            start_date, end_date = self._validate_backtest_period(start_date, end_date)
            confidence_threshold = (
                float(self.risk_manager.entry_confidence_threshold)
                if entry_confidence_threshold is None
                else max(0.0, min(float(entry_confidence_threshold), 1.0))
            )
            self.config.entry_confidence_threshold = confidence_threshold
            self.risk_manager.entry_confidence_threshold = confidence_threshold
            self.mt5_tester.risk_manager.entry_confidence_threshold = confidence_threshold
            model_status = self.get_symbol_model_status(symbol, timeframe)
            self._enforce_expected_model_id(
                symbol=symbol,
                timeframe=timeframe,
                model_status=model_status,
                expected_model_id=expected_model_id,
                mode_label="MT5 tester",
            )
            self._enforce_forward_boundary(
                symbol=symbol,
                timeframe=timeframe,
                model_status=model_status,
                start_date=start_date,
                end_date=end_date,
                mode_label="MT5 tester",
            )
            feature_contract_check = self._apply_model_feature_contract_for_inference(
                symbol=symbol,
                timeframe=timeframe,
                model_status=model_status,
            )
            artifact_identity_check = self._validate_active_model_artifact_identity(
                symbol=symbol,
                timeframe=timeframe,
                model_status=model_status,
            )
            sidecar_policy_check = self._apply_backtest_sidecar_policy(model_status)
            if not model_status.get("has_core_stack", False):
                self.logger.info("MT5 tester for %s %s uses dedicated symbol-scoped artifacts, but no saved dedicated stack metadata exists yet.", symbol, timeframe)
            self.mt5_tester.close_on_flat_signal = bool(getattr(self.config, "backtest_close_on_flat_signal", True))
            self._emit(progress_callback, {"type": "status", "message": f"Preparing MT5 Strategy Tester backtest for {symbol} {timeframe}"})
            result = self.mt5_tester.launch_tester(
                symbol=symbol,
                timeframe=timeframe,
                bars=bars,
                start_date=start_date,
                end_date=end_date,
                initial_deposit=self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                lot_mode=lot_mode,
                fixed_lot=self.config.backtest_fixed_lot if fixed_lot is None else fixed_lot,
                visual=visual,
                shutdown_terminal=shutdown_terminal,
                progress_callback=progress_callback,
            )
            model_readiness = self._model_readiness_gate_report(model_status)
            result.signal_summary["model_readiness_gate"] = model_readiness
            mt5_account_currency = str(result.signal_summary.get("account_currency", "") or self.config.backtest_currency)
            parity_label = self._parity_label(
                symbol=symbol,
                timeframe=timeframe,
                start_date=start_date,
                end_date=end_date,
                model_status=model_status,
            )
            parity_summary_path = self._write_parity_summary(
                mode="mt5_export",
                label=parity_label,
                payload={
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "model_id": str(model_status.get("model_display_id", "") or ""),
                    "stack_family": self.config.stack_family,
                    "stack_variant": model_status.get("stack_variant", ""),
                    "mode": "mt5_export",
                    "training_period": {
                        "start_date": str(model_status.get("training_start_date", "") or ""),
                        "end_date": str(model_status.get("training_end_date", "") or ""),
                    },
                    "test_period": {
                        "start_date": start_date or "",
                        "end_date": end_date or "",
                    },
                    "signal_summary": result.signal_summary,
                    "feature_contract_check": feature_contract_check,
                    "artifact_identity_check": artifact_identity_check,
                    "backtest_sidecar_policy": sidecar_policy_check,
                    "model_readiness_gate": model_readiness,
                    "signal_summary_source": result.signal_summary_path,
                    "tester_stats": result.tester_stats,
                },
            )
            parity_compare_path = self._write_parity_compare_if_ready(label=parity_label)
            manifest_path = self.app.dataset_loader.persist_dataset_manifest(
                manifest_type="mt5_backtest_launch",
                symbol=symbol,
                timeframe=timeframe,
                bars=bars,
                start_date=start_date,
                end_date=end_date,
                snapshots=[],
                parameters={
                    "initial_deposit": self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                    "risk_per_trade": self.risk_manager.risk_per_trade,
                    "max_drawdown": self.risk_manager.max_drawdown,
                    "profit_lock_trigger": self.risk_manager.profit_lock_trigger,
                    "profit_lock_giveback": self.risk_manager.profit_lock_giveback,
                    "entry_confidence_threshold": confidence_threshold,
                    "forward_mode": self.config.backtest_forward_mode,
                    "lot_mode": lot_mode,
                    "fixed_lot": self.config.backtest_fixed_lot if fixed_lot is None else fixed_lot,
                    "mt5_tester_model": self.config.mt5_tester_model,
                    "mt5_execution_delay_ms": self.config.mt5_execution_delay_ms,
                    "backtest_close_on_flat_signal": bool(getattr(self.config, "backtest_close_on_flat_signal", True)),
                    "backtest_currency": mt5_account_currency,
                    "backtest_currency_source": "mt5_account",
                    "stack_family": self.config.stack_family,
                    "feature_contract_check": feature_contract_check,
                    "artifact_identity_check": artifact_identity_check,
                    "backtest_sidecar_policy": sidecar_policy_check,
                    "model_readiness_gate": model_readiness,
                    "wsl_mamba2_blend_weight": self._mamba2_ssd_effective_blend_weight(),
                    "mamba3_blend_weight": self._mamba3_effective_blend_weight(),
                },
                artifacts={
                    "signal_file": result.signal_file,
                    "set_file": result.set_file,
                    "ini_file": result.ini_file,
                    "report_file": result.report_file,
                    "compile_log": result.compile_log,
                    "signal_summary_path": result.signal_summary_path,
                    "parity_summary_path": parity_summary_path,
                    "parity_compare_path": parity_compare_path,
                },
                notes={
                    "terminal_path": result.terminal_path,
                    "process_id": result.process_id,
                    "selected_preset": self.config.selected_layer_preset,
                    "stack_family": self.config.stack_family,
                    "signal_summary": result.signal_summary,
                    "tester_stats": result.tester_stats,
                },
            )
            payload = {
                "type": "mt5_backtest",
                "symbol": result.symbol,
                "timeframe": result.timeframe,
                "stack_family": self.config.stack_family,
                "scenario": self.config.selected_stack_scenario,
                "bars": bars,
                "terminal_path": result.terminal_path,
                "signal_file": result.signal_file,
                "set_file": result.set_file,
                "ini_file": result.ini_file,
                "report_file": result.report_file,
                "compile_log": result.compile_log,
                "signal_summary_path": result.signal_summary_path,
                "signal_summary": result.signal_summary,
                "feature_contract_check": feature_contract_check,
                "artifact_identity_check": artifact_identity_check,
                "backtest_sidecar_policy": sidecar_policy_check,
                "parity_summary_path": parity_summary_path,
                "parity_compare_path": parity_compare_path,
                "manifest_path": str(manifest_path.resolve()),
                "process_id": result.process_id,
                "stats": result.tester_stats,
                "start_date": start_date or "",
                "end_date": end_date or "",
                "initial_deposit": self.config.backtest_initial_deposit if initial_deposit is None else initial_deposit,
                "backtest_currency": mt5_account_currency,
                "backtest_currency_source": "mt5_account",
                "risk_per_trade": self.risk_manager.risk_per_trade,
                "max_drawdown": self.risk_manager.max_drawdown,
                "profit_lock_trigger": self.risk_manager.profit_lock_trigger,
                "profit_lock_giveback": self.risk_manager.profit_lock_giveback,
                "entry_confidence_threshold": confidence_threshold,
                "forward_mode": self.config.backtest_forward_mode,
                "lot_mode": lot_mode,
                "fixed_lot": self.config.backtest_fixed_lot if fixed_lot is None else fixed_lot,
                "backtest_close_on_flat_signal": bool(getattr(self.config, "backtest_close_on_flat_signal", True)),
                "wsl_mamba2_blend_weight": self._mamba2_ssd_effective_blend_weight(),
                "mamba3_blend_weight": self._mamba3_effective_blend_weight(),
                "active_layers": list(self.config.layer_toggles.active_layers()),
                "hud_rows": [],
                "model_health_rows": [],
                "model_status": model_status,
            }
            self._register_mt5_experiment(
                symbol=symbol,
                timeframe=timeframe,
                model_status=model_status,
                payload=payload,
            )
            self._emit(progress_callback, payload)
            self._emit_progress(progress_callback, "mt5_backtest", 100, f"MT5 tester finished for {symbol}")
            return payload
        finally:
            self.config.wsl_mamba2_blend_weight = original_wsl_mamba2_blend_weight
            self.config.mamba3_blend_weight = original_mamba3_blend_weight
            self.connector.shutdown()

    def run_preset_backtests(
        self,
        symbols: list[str],
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float | None = None,
        preset_keys: list[str] | None = None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        selected_presets = [preset for preset in get_layer_presets() if preset_keys is None or preset.key in preset_keys]
        if not selected_presets:
            raise ValueError("No presets selected for benchmark")

        benchmark_results: list[dict[str, object]] = []
        total_runs = max(len(selected_presets) * max(len(symbols), 1), 1)
        run_index = 0

        for preset in selected_presets:
            self._emit(progress_callback, {"type": "status", "message": f"Running preset benchmark: {preset.title}"})
            preset_config = deepcopy(self.config)
            apply_layer_preset(preset_config, preset.key)
            preset_app = self.app.__class__(preset_config)
            outputs = preset_app.run_backtest(
                symbols=symbols,
                timeframe=timeframe,
                bars=bars,
                start_date=start_date,
                end_date=end_date,
                initial_deposit=initial_deposit,
                lot_mode=lot_mode,
                fixed_lot=fixed_lot,
                progress_callback=None,
            )
            for output in outputs:
                run_index += 1
                output["preset_key"] = preset.key
                output["preset_title"] = preset.title
                output["preset_description"] = preset.description
                benchmark_results.append(output)
                self._emit(progress_callback, output)
                self._emit_progress(
                    progress_callback,
                    "preset_benchmarks",
                    (run_index / total_runs) * 100.0,
                    f"Preset {preset.title}: {output['symbol']} {output['timeframe']}",
                )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        summary_path = Path("outputs") / f"preset_benchmark_{timeframe}_{timestamp}.csv"
        summary_rows: list[dict[str, object]] = []
        for output in benchmark_results:
            stats = dict(output.get("stats", {}))
            summary_rows.append(
                {
                    "preset_key": output.get("preset_key", ""),
                    "preset_title": output.get("preset_title", ""),
                    "symbol": output.get("symbol", ""),
                    "timeframe": output.get("timeframe", ""),
                    "start_date": output.get("start_date", ""),
                    "end_date": output.get("end_date", ""),
                    "bars": output.get("bars", ""),
                    "initial_deposit": output.get("initial_deposit", ""),
                    "risk_per_trade": output.get("risk_per_trade", ""),
                    "lot_mode": output.get("lot_mode", ""),
                    "fixed_lot": output.get("fixed_lot", ""),
                    "active_layers": ",".join(output.get("active_layers", [])),
                    "trades": stats.get("trades", 0.0),
                    "win_rate": stats.get("win_rate", 0.0),
                    "net_pnl": stats.get("net_pnl", 0.0),
                    "max_drawdown": stats.get("max_drawdown", 0.0),
                    "profit_factor": stats.get("profit_factor", 0.0),
                    "ending_equity": stats.get("ending_equity", 0.0),
                    "trades_path": output.get("trades_path", ""),
                    "equity_path": output.get("equity_path", ""),
                }
            )
        pd.DataFrame(summary_rows).to_csv(summary_path, index=False)
        payload = {
            "type": "preset_benchmark_summary",
            "summary_path": str(summary_path.resolve()),
            "runs": len(summary_rows),
        }
        self._emit(progress_callback, payload)
        self._emit_progress(progress_callback, "preset_benchmarks", 100, "Preset benchmarks finished")
        return payload

    def _enforce_forward_boundary(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
        start_date: str | None,
        end_date: str | None,
        mode_label: str,
    ) -> None:
        if not bool(self.config.backtest_forward_mode):
            return
        if bool(self.config.backtest_forward_require_explicit_dates):
            if not str(start_date or "").strip() or not str(end_date or "").strip():
                raise ValueError(
                    f"{mode_label} forward mode requires explicit start and end dates. "
                    "Use left-side Start date and End date fields."
                )
        test_start = self._parse_iso_date(start_date)
        test_end = self._parse_iso_date(end_date)
        if test_start is None or test_end is None:
            return
        if test_end <= test_start:
            raise ValueError(f"{mode_label} end date must be later than start date.")
        training_start = self._parse_iso_date(str(model_status.get("training_start_date", "") or ""))
        training_end = self._parse_iso_date(str(model_status.get("training_end_date", "") or ""))
        if training_end is None:
            if bool(self.config.backtest_forward_require_training_period):
                raise ValueError(
                    f"No saved training period found for {symbol} {timeframe} [{self.config.stack_family}]. "
                    "Retrain the model from Training Workspace first."
                )
            return
        if training_start is not None and training_end <= training_start:
            raise ValueError(
                f"Saved training period for {symbol} {timeframe} is invalid: "
                f"{training_start.isoformat()}..{training_end.isoformat()}."
            )
        if test_start <= training_end:
            raise ValueError(
                f"{mode_label} forward period overlaps model training data for {symbol} {timeframe}. "
                f"Model trained on {training_start.isoformat() if training_start else '-'}..{training_end.isoformat()}, "
                f"but test starts on {test_start.isoformat()}. Choose a later test window."
            )


    def _model_readiness_gate_report(self, model_status: dict[str, object]) -> dict[str, object]:
        status_file = str(
            model_status.get("activated_from_version", "")
            or model_status.get("status_file", "")
            or ""
        ).strip()
        try:
            return model_readiness_gate(
                dict(model_status or {}),
                status_file=status_file or None,
                require_clean_status=True,
            )
        except Exception as exc:
            return {
                "schema_version": "model_readiness_gate_v1",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "verdict": "blocked",
                "deployable": False,
                "review_required": True,
                "errors": [f"model_readiness_gate_exception:{exc.__class__.__name__}:{exc}"],
                "warnings": [],
            }


    def _write_source_snapshot_drift_report(
        self,
        *,
        label: str,
        model_status: dict[str, object],
        backtest_manifest_path: Path,
    ) -> tuple[dict[str, object], str]:
        source_manifest_path = str(model_status.get("source_manifest_path", "") or "").strip()
        if not source_manifest_path:
            report: dict[str, object] = {
                "schema_version": "source_snapshot_drift_gate_v1",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "verdict": "skipped",
                "deployable": False,
                "review_required": True,
                "errors": [],
                "warnings": ["model_source_manifest_missing"],
            }
        else:
            feature_contract = dict(model_status.get("feature_contract", {}) or {})
            report = source_snapshot_drift_gate(
                training_source_manifest_path=source_manifest_path,
                backtest_manifest_path=backtest_manifest_path,
                feature_columns=[str(column) for column in list(feature_contract.get("feature_columns", []) or [])],
            )
        target = self.root / "outputs" / "drift" / f"source_snapshot_drift_{label}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        return report, str(target.resolve())


    def _validate_backtest_signal_integrity(
        self,
        *,
        symbol: str,
        timeframe: str,
        result,
        feature_contract_check: dict[str, object],
    ) -> None:
        summary = dict(getattr(result, "signal_summary", {}) or {})
        runtime = dict(summary.get("sequence_runtime_info", {}) or {})
        errors: list[str] = []
        warnings: list[str] = []
        if feature_contract_check and feature_contract_check.get("hash_match") is False:
            errors.append(
                "feature_contract_hash_mismatch:"
                f"expected={feature_contract_check.get('expected_feature_profile_hash')},"
                f"runtime={feature_contract_check.get('runtime_feature_profile_hash')}"
            )
        if feature_contract_check and feature_contract_check.get("runtime_semantic_hash_match") is False:
            errors.append(
                "runtime_semantic_hash_mismatch:"
                f"expected={feature_contract_check.get('expected_runtime_semantic_hash')},"
                f"runtime={feature_contract_check.get('runtime_semantic_hash')}"
            )
        if feature_contract_check and str(feature_contract_check.get("schema_status", "") or "") == "failed":
            schema_errors = ",".join(str(error) for error in list(feature_contract_check.get("schema_errors", []) or [])[:4])
            errors.append(f"feature_contract_schema_failed:{schema_errors}")
        if feature_contract_check and bool(feature_contract_check.get("feature_contract_degraded", False)):
            warnings.append(
                "feature_contract_degraded:"
                + str(feature_contract_check.get("feature_contract_degradation_reason", "legacy_optional_runtime_features") or "legacy_optional_runtime_features")
            )
        missing_stack = int(runtime.get("missing_frozen_stack_feature_count", 0) or 0)
        missing_inference = int(runtime.get("missing_inference_feature_count", 0) or 0)
        alignment_events = list(runtime.get("feature_alignment_events", []) or [])
        if missing_stack:
            errors.append(f"missing_frozen_stack_features={missing_stack}")
        if missing_inference:
            errors.append(f"missing_inference_features={missing_inference}")
        normalized_alignment_events = [
            dict(event) for event in alignment_events if isinstance(event, dict)
        ]
        zero_pad_events = [
            event for event in normalized_alignment_events
            if str(event.get("action", "") or "") == "zero_pad_missing_features"
        ]
        if zero_pad_events:
            errors.append(f"zero_padded_deep_input_width_events={len(zero_pad_events)}")
        missing_bundle_column_events = [
            event for event in normalized_alignment_events
            if str(event.get("action", "") or "") == "missing_bundle_feature_columns"
        ]
        trim_events = [
            event for event in normalized_alignment_events
            if str(event.get("action", "") or "") == "trim_trailing_features"
        ]
        unsafe_trim_events = [
            event for event in trim_events
            if not bool(event.get("has_stored_feature_columns", False))
        ]
        legacy_contract_without_feature_columns = (
            feature_contract_check
            and not str(feature_contract_check.get("expected_feature_profile_hash", "") or "")
            and int(feature_contract_check.get("expected_feature_count", 0) or 0) == 0
        )
        allow_legacy_deep_width_trim = bool(
            legacy_contract_without_feature_columns
            and not zero_pad_events
            and not missing_stack
            and not missing_inference
            and missing_bundle_column_events
            and unsafe_trim_events
        )
        allow_missing_bundle_columns = bool(
            missing_bundle_column_events
            and unsafe_trim_events
            and not zero_pad_events
            and not missing_stack
            and not missing_inference
        )
        if missing_bundle_column_events and not allow_legacy_deep_width_trim and not allow_missing_bundle_columns:
            errors.append(f"missing_bundle_feature_columns={len(missing_bundle_column_events)}")
        elif missing_bundle_column_events:
            warnings.append(f"legacy_missing_bundle_feature_columns={len(missing_bundle_column_events)}")
        if unsafe_trim_events and not allow_legacy_deep_width_trim and not allow_missing_bundle_columns:
            errors.append(f"unsafe_trimmed_deep_input_width_events={len(unsafe_trim_events)}")
        elif unsafe_trim_events:
            warnings.append(f"legacy_trimmed_deep_input_width_events={len(unsafe_trim_events)}")
        elif trim_events:
            warnings.append(f"trimmed_deep_input_width_events={len(trim_events)}")
        resolved_engine = str(summary.get("resolved_backtest_engine", "") or "")
        requested_engine = str(summary.get("requested_backtest_engine", getattr(self.config, "backtest_engine", "custom_event")) or "custom_event").strip().lower()
        requested_mode = str(getattr(self.config, "backtest_execution_mode", "m1_replay") or "m1_replay").strip().lower()
        if requested_engine in {"custom_event", "custom"} and requested_mode in {"m1_replay", "tick_replay"} and not resolved_engine.endswith("_replay"):
            errors.append(f"execution_replay_not_used:{resolved_engine or 'unknown'}")
        if errors:
            raise ValueError(
                f"Backtest signal integrity failed for {symbol} {timeframe}: "
                + "; ".join(errors + warnings)
            )
        if warnings:
            self.logger.warning(
                "Backtest signal integrity warnings for %s %s: %s",
                symbol,
                timeframe,
                "; ".join(warnings),
            )


    def _apply_backtest_sidecar_policy(self, model_status: dict[str, object]) -> dict[str, object]:
        family = self._artifact_family(str(model_status.get("stack_family", self.config.stack_family) or self.config.stack_family))
        runtime = str(getattr(self.config, "experimental_foundation_runtime", "") or "").strip().lower()
        contract = dict(model_status.get("feature_contract", {}) or {})
        sidecar_schema = dict(contract.get("sidecar_schema", {}) or {})
        sidecar_schema_name = str(sidecar_schema.get("schema", "") or "").strip().lower()
        is_mamba3_backtest = family == "mamba3_lab" or sidecar_schema_name.startswith("mamba3")
        if is_mamba3_backtest:
            previous_weight = float(getattr(self.config, "mamba3_blend_weight", 0.30) or 0.30)
            freeze_sidecar = bool(getattr(self.config, "backtest_freeze_linux_mamba3_sidecar", True))
            if not freeze_sidecar:
                return {
                    "applied": False,
                    "mode": "live_mamba3_sidecar_allowed",
                    "effective_mamba3_blend_weight": previous_weight,
                }
            saved_settings = dict(model_status.get("mamba3_lab_settings", {}) or {})
            weight_source = "config.backtest_mamba3_blend_weight"
            raw_weight = getattr(self.config, "backtest_mamba3_blend_weight", 0.30)
            if "mamba3_blend_weight" in saved_settings:
                raw_weight = saved_settings.get("mamba3_blend_weight")
                weight_source = "model_status.mamba3_lab_settings.mamba3_blend_weight"
            else:
                if "blend_weight" in sidecar_schema:
                    raw_weight = sidecar_schema.get("blend_weight")
                    weight_source = "model_status.feature_contract.sidecar_schema.blend_weight"
            try:
                backtest_weight = max(0.0, min(float(raw_weight or 0.0), 1.0))
            except (TypeError, ValueError):
                backtest_weight = max(0.0, min(float(getattr(self.config, "backtest_mamba3_blend_weight", 0.30) or 0.30), 1.0))
                weight_source = "config.backtest_mamba3_blend_weight:fallback_after_invalid_saved_weight"
            if previous_weight != backtest_weight:
                self.config.mamba3_blend_weight = backtest_weight
            return {
                "applied": True,
                "mode": "artifact_backtest_mamba3_sidecar",
                "previous_mamba3_blend_weight": previous_weight,
                "effective_mamba3_blend_weight": backtest_weight,
                "mamba3_blend_weight_source": weight_source,
                "reason": "Backtest replays the Mamba-3 sidecar blend weight saved with the model artifact when available.",
            }
        is_mamba2_backtest = (
            family == "mamba2_ssd_lab"
            or sidecar_schema_name.startswith("mamba2")
            or (family != "mamba3_lab" and runtime == "mamba2_ssd_wsl")
        )
        if not is_mamba2_backtest:
            return {
                "applied": False,
                "reason": "not_mamba2_context",
                "artifact_family": family,
                "ignored_ui_runtime": runtime,
                "sidecar_schema": sidecar_schema_name,
            }

        previous_weight = float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0)
        freeze_sidecar = bool(getattr(self.config, "backtest_freeze_wsl_mamba2_sidecar", True))
        if not freeze_sidecar:
            return {
                "applied": False,
                "mode": "live_sidecar_allowed",
                "effective_wsl_mamba2_blend_weight": previous_weight,
            }

        settings_key = ""
        if family == "mamba2_ssd_lab":
            settings_key = "mamba2_ssd_lab_settings"
        elif is_mamba_style_family(family):
            settings_key = MAMBA_STYLE_SETTINGS_KEY
        saved_settings = dict(model_status.get(settings_key, {}) or {}) if settings_key else {}
        weight_source = "config.backtest_wsl_mamba2_blend_weight"
        raw_weight = getattr(self.config, "backtest_wsl_mamba2_blend_weight", 0.0)
        if "wsl_mamba2_blend_weight" in saved_settings:
            raw_weight = saved_settings.get("wsl_mamba2_blend_weight")
            weight_source = f"model_status.{settings_key}.wsl_mamba2_blend_weight"
        else:
            if "blend_weight" in sidecar_schema:
                raw_weight = sidecar_schema.get("blend_weight")
                weight_source = "model_status.feature_contract.sidecar_schema.blend_weight"
        try:
            backtest_weight = max(0.0, min(float(raw_weight or 0.0), 1.0))
        except (TypeError, ValueError):
            backtest_weight = max(0.0, min(float(getattr(self.config, "backtest_wsl_mamba2_blend_weight", 0.0) or 0.0), 1.0))
            weight_source = "config.backtest_wsl_mamba2_blend_weight:fallback_after_invalid_saved_weight"
        if previous_weight != backtest_weight:
            self.config.wsl_mamba2_blend_weight = backtest_weight
        return {
            "applied": True,
            "mode": "artifact_backtest_sidecar",
            "previous_wsl_mamba2_blend_weight": previous_weight,
            "effective_wsl_mamba2_blend_weight": backtest_weight,
            "wsl_mamba2_blend_weight_source": weight_source,
            "artifact_family": family,
            "ignored_ui_runtime": runtime,
            "sidecar_schema": sidecar_schema_name,
            "reason": "Backtest replays the Mamba-2 sidecar blend weight saved with the model artifact when available.",
        }
