from __future__ import annotations

import time
from datetime import datetime, timedelta
from threading import Event
from typing import Any

import pandas as pd

from mt5_connector import MT5ConnectorError
from signal_engine import SignalEngine
from trade_manager import TradeManager


class LiveOrchestrator:
    """Owns live trading loop, live recovery, and live event serialization."""

    def __init__(self, app: Any) -> None:
        object.__setattr__(self, "app", app)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "app":
            object.__setattr__(self, name, value)
        else:
            setattr(self.app, name, value)

    def _trim_live_frame(self, frame: pd.DataFrame, limit: int) -> pd.DataFrame:
        if not isinstance(frame, pd.DataFrame) or frame.empty:
            return frame
        bounded = max(int(limit or 0), max(int(self.config.sequence_length) * 4, 128))
        if len(frame) <= bounded:
            return frame.copy()
        return frame.tail(bounded).copy()

    def _trim_live_context(self, frames: dict[str, pd.DataFrame], limit: int) -> dict[str, pd.DataFrame]:
        trimmed: dict[str, pd.DataFrame] = {}
        for timeframe, frame in frames.items():
            trimmed[timeframe] = self._trim_live_frame(frame, limit)
        return trimmed

    def _recover_live_connection(
        self,
        symbols: list[str],
        timeframe: str,
        event_callback: object | None,
        stop_event: Event,
    ) -> bool:
        attempts = max(int(self.config.live_reconnect_attempts), 1)
        delay_seconds = max(int(self.config.live_reconnect_delay_seconds), 1)
        persistent_recovery = bool(getattr(self.config, "auto_resume_live_after_disconnect", False))
        self.connector.connected = False
        self._emit_progress(event_callback, "live", 8, "Live connection lost. Starting recovery...", indeterminate=True)
        recovery_round = 0
        while not stop_event.is_set():
            recovery_round += 1
            for attempt in range(1, attempts + 1):
                if stop_event.is_set():
                    return False
                try:
                    self.logger.warning(
                        "Live reconnect attempt %s/%s | round=%s | symbols=%s | timeframe=%s",
                        attempt,
                        attempts,
                        recovery_round,
                        ",".join(symbols),
                        timeframe,
                    )
                    suffix = f" (round {recovery_round})" if persistent_recovery else ""
                    self._emit(
                        event_callback,
                        {
                            "type": "status",
                            "message": f"Live connection lost. Reconnecting {attempt}/{attempts}{suffix}...",
                        },
                    )
                    self.connector.connect(ipc_recovery=True)
                    for symbol in symbols:
                        self.connector.ensure_symbol(symbol)
                    self.logger.info(
                        "Live reconnect successful | round=%s | attempt=%s | symbols=%s | timeframe=%s",
                        recovery_round,
                        attempt,
                        ",".join(symbols),
                        timeframe,
                    )
                    self._emit(
                        event_callback,
                        {
                            "type": "status",
                            "message": f"Live connection recovered on attempt {attempt}/{attempts}",
                        },
                    )
                    self._emit_progress(event_callback, "live", 12, "Live connection recovered")
                    return True
                except Exception as exc:
                    self.logger.warning(
                        "Live reconnect attempt failed | round=%s | attempt=%s/%s | error=%s",
                        recovery_round,
                        attempt,
                        attempts,
                        exc,
                    )
                    self._emit(
                        event_callback,
                        {
                            "type": "status",
                            "message": f"Reconnect failed {attempt}/{attempts}: {exc}",
                        },
                    )
                    if attempt < attempts and not stop_event.wait(delay_seconds):
                        continue
                    break
            if not persistent_recovery:
                break
            self.logger.warning(
                "Live reconnect round exhausted | round=%s | symbols=%s | timeframe=%s | waiting=%ss",
                recovery_round,
                ",".join(symbols),
                timeframe,
                delay_seconds,
            )
            self._emit(
                event_callback,
                {
                    "type": "status",
                    "message": f"Recovery attempts exhausted. Waiting {delay_seconds}s and retrying again until MT5/internet returns...",
                },
            )
            if stop_event.wait(delay_seconds):
                return False
        self.logger.error(
            "Live reconnect failed after %s attempts | symbols=%s | timeframe=%s",
            attempts,
            ",".join(symbols),
            timeframe,
        )
        self._emit(
            event_callback,
            {
                "type": "error",
                "message": f"Live connection recovery failed after {attempts} attempts. Stop and restart live after MT5/internet recovers.",
                "silent": True,
            },
        )
        return False

    def _serialize_decision(self, decision: object) -> dict[str, object]:
        return {
            "symbol": decision.symbol,
            "timestamp": str(decision.timestamp),
            "action": decision.action,
            "final_signal": int(decision.final_signal),
            "primary_signal": int(decision.primary_signal),
            "strategy_name": decision.strategy_name,
            "market_regime": decision.market_regime,
            "ml_probability": float(decision.ml_probability),
            "catboost_probability": float(decision.catboost_probability),
            "tree_probability": float(decision.tree_probability),
            "sequence_probability": float(decision.sequence_probability),
            "sequence_aligned_probability": float(decision.sequence_aligned_probability),
            "finrl_probability": float(decision.finrl_probability),
            "director_class": int(decision.director_class),
            "director_signal": int(decision.director_signal),
            "signal_strength": float(decision.signal_strength),
            "model_confidence": float(decision.model_confidence),
            "model_agreement": float(decision.model_agreement),
            "model_profile": str(decision.model_profile),
            "close": float(decision.close),
            "atr": float(decision.atr),
            "volatility": float(decision.volatility),
        }

    def _build_model_health_rows(
        self,
        symbol: str,
        timeframe: str,
        signal_engine: SignalEngine,
    ) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for hud_row in signal_engine.latest_hud_rows:
            tf = str(hud_row.get("timeframe", ""))
            backend = "xgboost_stack" if tf.startswith("STACK/") else self.config.sequence_backend
            rows.append(
                {
                    "component": f"{symbol}:{tf}",
                    "backend": backend,
                    "state": str(hud_row.get("state", "-")),
                    "accuracy": float(hud_row.get("accuracy", 0.0)),
                    "confidence": float(hud_row.get("confidence", 0.0)),
                    "agreement": float(hud_row.get("agreement", 0.0)),
                    "samples": int(float(hud_row.get("samples", 0))),
                    "notes": (
                        f"family={hud_row.get('stack_family', self.config.stack_family)} "
                        f"action={hud_row.get('action', '-')} "
                        f"stack={float(hud_row.get('stack_probability', 0.5)):.3f} "
                        f"router={float(hud_row.get('regime_router_code', 0.0)):.0f}/"
                        f"{float(hud_row.get('regime_router_confidence', 0.0)):.2f} "
                        f"risk={float(hud_row.get('strict_risk_gate', 1.0)):.2f}"
                    ),
                }
            )
        for metric in signal_engine.latest_sequence_metrics:
            rows.append(
                {
                    "component": f"{symbol}:{timeframe}:WF split {int(metric.get('split', 0))}",
                    "backend": "walk_forward_validation",
                    "state": "validation",
                    "accuracy": float(metric.get("accuracy", 0.0)),
                    "confidence": 0.0,
                    "agreement": 0.0,
                    "samples": int(float(metric.get("samples", 0.0))),
                    "notes": "sequence stack validation split",
                }
            )
        return rows

    def _serialize_actions(self, actions: list[object]) -> list[dict[str, object]]:
        serialized: list[dict[str, object]] = []
        for action in actions:
            serialized.append(
                {
                    "action": action.action,
                    "success": bool(action.success),
                    "message": action.message,
                    "volume": float(action.volume),
                    "price": float(action.price),
                    "sl": float(action.sl),
                    "tp": float(action.tp),
                }
            )
        return serialized

    def _live_market_reopen_time(self, now: datetime) -> datetime | None:
        if not bool(getattr(self.config, "live_market_hours_enforced", True)):
            return None

        close_hour = int(getattr(self.config, "live_market_daily_close_hour", 23) or 23)
        reopen_hour = int(getattr(self.config, "live_market_daily_reopen_hour", 1) or 1)
        weekday = now.weekday()  # Mon=0 ... Sun=6
        current_minutes = now.hour * 60 + now.minute
        close_minutes = close_hour * 60
        reopen_minutes = reopen_hour * 60

        if weekday == 5:  # Saturday
            days_until_monday = 7 - weekday
            return now.replace(hour=reopen_hour, minute=0, second=0, microsecond=0) + timedelta(days=days_until_monday)
        if weekday == 6:  # Sunday
            days_until_monday = 7 - weekday
            return now.replace(hour=reopen_hour, minute=0, second=0, microsecond=0) + timedelta(days=days_until_monday)
        if weekday == 4 and current_minutes >= close_minutes:  # Friday after close
            return now.replace(hour=reopen_hour, minute=0, second=0, microsecond=0) + timedelta(days=3)
        if current_minutes < reopen_minutes:
            return now.replace(hour=reopen_hour, minute=0, second=0, microsecond=0)
        if weekday in {0, 1, 2, 3} and current_minutes >= close_minutes:
            return now.replace(hour=reopen_hour, minute=0, second=0, microsecond=0) + timedelta(days=1)
        return None

    def _current_live_market_pause(self) -> tuple[float, str] | None:
        reopen_at = self._live_market_reopen_time(datetime.now())
        if reopen_at is None:
            return None
        wait_seconds = max((reopen_at - datetime.now()).total_seconds(), 1.0)
        return wait_seconds, reopen_at.strftime("%Y-%m-%d %H:%M:%S")

    def run_live(
        self,
        symbols: list[str],
        timeframe: str,
        bars: int,
        refresh_seconds: int,
        dry_run: bool,
        event_callback: object | None = None,
        stop_event: Event | None = None,
    ) -> None:
        stop_event = stop_event or Event()
        self._emit_progress(event_callback, "live", 2, "Connecting live engine to MT5")
        self.connector.connect()
        account_info = self.connector.account_info()
        starting_equity = float(getattr(account_info, "equity", 0.0) or getattr(account_info, "balance", 0.0) or 0.0)
        self.risk_manager.reset_state(starting_equity=starting_equity)
        trader = TradeManager(self.connector, self.risk_manager, dry_run=dry_run)
        engines: dict[str, SignalEngine] = {}
        model_statuses: dict[str, dict[str, object]] = {}
        last_seen_bar_times: dict[str, object] = {}
        last_live_decisions: dict[str, object] = {}
        warmup_pending: dict[str, bool] = {}

        try:
            live_prepare_bars = min(int(self.config.history_bars), max(int(self.config.live_prepare_bars), 128))
            live_analysis_bars = min(int(self.config.history_bars), max(int(self.config.live_analysis_bars), live_prepare_bars))
            live_context_bars = min(int(self.config.history_bars), max(int(self.config.live_context_bars), live_analysis_bars))
            self.logger.info(
                "Live engine connected | dry_run=%s | symbols=%s | timeframe=%s | refresh=%ss | entry_new_bar_only=%s | manage_intrabar=%s | prep_bars=%s | analysis_bars=%s | context_bars=%s",
                dry_run,
                ",".join(symbols),
                timeframe,
                refresh_seconds,
                self.config.live_entry_on_new_bar_only,
                self.config.live_manage_positions_intrabar,
                live_prepare_bars,
                live_analysis_bars,
                live_context_bars,
            )
            self._emit(
                event_callback,
                {
                    "type": "status",
                    "message": f"Live engine connected. Dry run: {'ON' if dry_run else 'OFF'}",
                },
            )
            for prep_index, symbol in enumerate(symbols, start=1):
                prep_progress = 10.0 + (prep_index / max(len(symbols), 1)) * 35.0
                self._emit_progress(event_callback, "live", prep_progress, f"Preparing model for {symbol}")
                self.connector.ensure_symbol(symbol)
                meta_model, signal_engine = self._signal_stack(symbol, timeframe)
                model_statuses[symbol] = self.get_symbol_model_status(symbol, timeframe)
                has_core_stack = bool(model_statuses[symbol].get("has_core_stack", False))
                warmup_pending[symbol] = True
                if not has_core_stack:
                    self.logger.info("Live engine for %s %s uses dedicated symbol-scoped artifacts, but no saved dedicated stack metadata exists yet.", symbol, timeframe)
                dataset = self.data_manager.fetch_ohlcv(symbol, timeframe, bars=live_context_bars, force_refresh=True)
                primary_dataset = self._trim_live_frame(dataset, live_context_bars)
                timeframe_context = self.app.dataset_loader.load_multi_timeframe_datasets(
                    symbol,
                    timeframe,
                    live_context_bars,
                    None,
                    None,
                    primary_dataset=primary_dataset,
                )
                timeframe_context = self._trim_live_context(timeframe_context, live_context_bars)
                signal_engine.set_multi_timeframe_context(symbol, timeframe, timeframe_context)
                engines[symbol] = signal_engine
                if not dataset.empty:
                    last_seen_bar_times[symbol] = dataset.index[-1]
                self.logger.info(
                    "Live model context prepared | symbol=%s | timeframe=%s | rows=%s | used_saved_stack=%s | summary_status=%s | lazy_warmup=%s",
                    symbol,
                    timeframe,
                    len(dataset),
                    has_core_stack,
                    model_statuses[symbol].get("summary_status", "missing"),
                    True,
                )
                self._emit(event_callback, {"type": "status", "message": f"Model context prepared for {symbol}. Warmup starts on first cycle."})
            self._emit_progress(event_callback, "live", 50, "All live models are context-ready")

            while not stop_event.is_set():
                pause_window = self._current_live_market_pause()
                if pause_window is not None:
                    wait_seconds, reopen_at_text = pause_window
                    wait_minutes = max(int(round(wait_seconds / 60.0)), 1)
                    self.logger.info(
                        "Live market-hours pause active | symbols=%s | reopen_at=%s | wait_seconds=%.0f",
                        ",".join(symbols),
                        reopen_at_text,
                        wait_seconds,
                    )
                    self._emit(
                        event_callback,
                        {
                            "type": "status",
                            "message": f"Market closed. Live paused until {reopen_at_text}.",
                        },
                    )
                    self._emit_progress(
                        event_callback,
                        "live",
                        96,
                        f"Market closed. Sleeping ~{wait_minutes}m until reopen",
                        indeterminate=True,
                    )
                    if stop_event.wait(wait_seconds):
                        break
                    self._emit(
                        event_callback,
                        {
                            "type": "status",
                            "message": f"Market reopened at {time.strftime('%H:%M:%S')}. Resuming live cycle.",
                        },
                    )
                    continue
                reconnect_recovered = False
                for symbol_index, symbol in enumerate(symbols, start=1):
                    try:
                        cycle_progress = 50.0 + (symbol_index / max(len(symbols), 1)) * 40.0
                        self._emit_progress(event_callback, "live", cycle_progress, f"Processing live cycle for {symbol}")
                        dataset = self.data_manager.update_realtime(symbol, timeframe, bars=live_context_bars)
                        if dataset.empty:
                            self.logger.warning("Live cycle skipped | symbol=%s | reason=empty_dataset", symbol)
                            continue
                        latest_bar_time = dataset.index[-1]
                        previous_bar_time = last_seen_bar_times.get(symbol)
                        new_bar_detected = previous_bar_time is not None and latest_bar_time != previous_bar_time
                        last_seen_bar_times[symbol] = latest_bar_time
                        allow_entry = True
                        decision_dataset = dataset
                        if self.config.live_entry_on_new_bar_only:
                            allow_entry = new_bar_detected
                            if new_bar_detected and len(dataset) > 1:
                                # On the first tick of a new bar, score the last fully closed bar for entries.
                                decision_dataset = dataset.iloc[:-1].copy()
                            elif not new_bar_detected and len(dataset) > 1:
                                decision_dataset = dataset.iloc[:-1].copy()
                        current_positions = trader.position_snapshot(symbol)
                        current_warmup_pending = bool(warmup_pending.get(symbol, True))
                        if (
                            bool(getattr(self.config, "live_lightweight_intrabar_management", True))
                            and self.config.live_entry_on_new_bar_only
                            and self.config.live_manage_positions_intrabar
                            and not allow_entry
                            and current_positions
                            and not current_warmup_pending
                            and symbol in last_live_decisions
                        ):
                            cached_decision = last_live_decisions[symbol]
                            management_row = dataset.iloc[-1]
                            actions = trader.process_signal(cached_decision, management_row, allow_entry=False)
                            positions = trader.position_snapshot(symbol)
                            account = self.connector.account_info()
                            action_summary = "; ".join(
                                f"{action.action}:{'OK' if action.success else 'NO'}:{action.message}"
                                for action in actions
                            ) or "none"
                            self.logger.info(
                                "Live cycle lightweight management | symbol=%s | bar_time=%s | new_bar=%s | positions=%s | actions=%s | reason=intrabar_cached_decision",
                                symbol,
                                latest_bar_time,
                                bool(new_bar_detected),
                                len(positions),
                                action_summary,
                            )
                            self._emit(
                                event_callback,
                                {
                                    "type": "cycle",
                                    "symbol": symbol,
                                    "stack_family": self.config.stack_family,
                                    "decision": self._serialize_decision(cached_decision),
                                    "actions": self._serialize_actions(actions),
                                    "positions": positions,
                                    "new_bar_detected": bool(new_bar_detected),
                                    "entry_window_open": bool(allow_entry),
                                    "account": {
                                        "balance": float(account.balance),
                                        "equity": float(account.equity),
                                        "profit": float(account.profit),
                                        "margin_free": float(account.margin_free),
                                    },
                                    "hud_rows": list(engines[symbol].latest_hud_rows),
                                    "sequence_metrics": list(engines[symbol].latest_sequence_metrics),
                                    "model_health_rows": self._build_model_health_rows(symbol, timeframe, engines[symbol]),
                                    "model_status": model_statuses.get(symbol) or self.get_symbol_model_status(symbol, timeframe),
                                },
                            )
                            continue
                        if (
                            self.config.live_entry_on_new_bar_only
                            and not allow_entry
                            and not current_positions
                            and not current_warmup_pending
                            and symbol in last_live_decisions
                        ):
                            account = self.connector.account_info()
                            cached_decision = last_live_decisions[symbol]
                            self.logger.info(
                                "Live cycle lightweight wait | symbol=%s | bar_time=%s | new_bar=%s | positions=%s | reason=waiting_for_new_closed_bar",
                                symbol,
                                latest_bar_time,
                                bool(new_bar_detected),
                                len(current_positions),
                            )
                            self._emit(
                                event_callback,
                                {
                                    "type": "cycle",
                                    "symbol": symbol,
                                    "stack_family": self.config.stack_family,
                                    "decision": self._serialize_decision(cached_decision),
                                    "actions": [],
                                    "positions": current_positions,
                                    "new_bar_detected": bool(new_bar_detected),
                                    "entry_window_open": bool(allow_entry),
                                    "account": {
                                        "balance": float(account.balance),
                                        "equity": float(account.equity),
                                        "profit": float(account.profit),
                                        "margin_free": float(account.margin_free),
                                    },
                                    "hud_rows": list(engines[symbol].latest_hud_rows),
                                    "sequence_metrics": list(engines[symbol].latest_sequence_metrics),
                                    "model_health_rows": self._build_model_health_rows(symbol, timeframe, engines[symbol]),
                                    "model_status": model_statuses.get(symbol) or self.get_symbol_model_status(symbol, timeframe),
                                },
                            )
                            continue
                        trimmed_dataset = self._trim_live_frame(dataset, live_context_bars)
                        trimmed_decision_dataset = self._trim_live_frame(decision_dataset, live_analysis_bars)
                        timeframe_context = self.app.dataset_loader.load_multi_timeframe_datasets(
                            symbol,
                            timeframe,
                            live_context_bars,
                            None,
                            None,
                            primary_dataset=trimmed_dataset,
                        )
                        timeframe_context = self._trim_live_context(timeframe_context, live_context_bars)
                        engines[symbol].set_multi_timeframe_context(symbol, timeframe, timeframe_context)
                        self.logger.info(
                            "Live cycle started | symbol=%s | rows=%s | context_rows=%s | warmup_pending=%s | new_bar=%s | entry_open=%s",
                            symbol,
                            len(trimmed_decision_dataset),
                            len(trimmed_dataset),
                            current_warmup_pending,
                            bool(new_bar_detected),
                            bool(allow_entry),
                        )
                        frame, decision = engines[symbol].analyze(
                            symbol,
                            trimmed_decision_dataset,
                            train_meta_model=bool((not model_statuses[symbol].get("has_core_stack", False)) and current_warmup_pending),
                        )
                        last_live_decisions[symbol] = decision
                        if current_warmup_pending:
                            warmup_pending[symbol] = False
                            self.logger.info(
                                "Live model prepared | symbol=%s | timeframe=%s | rows=%s | used_saved_stack=%s | summary_status=%s",
                                symbol,
                                timeframe,
                                len(trimmed_decision_dataset),
                                bool(model_statuses[symbol].get("has_core_stack", False)),
                                model_statuses[symbol].get("summary_status", "missing"),
                            )
                            self._emit(event_callback, {"type": "status", "message": f"Model prepared for {symbol}"})
                        management_row = dataset.iloc[-1] if self.config.live_manage_positions_intrabar else frame.iloc[-1]
                        actions = trader.process_signal(decision, management_row, allow_entry=allow_entry)
                        positions = trader.position_snapshot(symbol)
                        account = self.connector.account_info()
                        action_summary = "; ".join(
                            f"{action.action}:{'OK' if action.success else 'NO'}:{action.message}"
                            for action in actions
                        ) or "none"
                        self.logger.info(
                            "Live cycle | symbol=%s | bar_time=%s | new_bar=%s | entry_open=%s | action=%s | final_signal=%s | ml=%.3f | confidence=%.3f | profile=%s | positions=%s | actions=%s",
                            symbol,
                            latest_bar_time,
                            bool(new_bar_detected),
                            bool(allow_entry),
                            decision.action,
                            decision.final_signal,
                            decision.ml_probability,
                            decision.model_confidence,
                            decision.model_profile,
                            len(positions),
                            action_summary,
                        )

                        payload = {
                            "type": "cycle",
                            "symbol": symbol,
                            "stack_family": self.config.stack_family,
                            "decision": self._serialize_decision(decision),
                            "actions": self._serialize_actions(actions),
                            "positions": positions,
                            "new_bar_detected": bool(new_bar_detected),
                            "entry_window_open": bool(allow_entry),
                            "account": {
                                "balance": float(account.balance),
                                "equity": float(account.equity),
                                "profit": float(account.profit),
                                "margin_free": float(account.margin_free),
                            },
                            "hud_rows": list(engines[symbol].latest_hud_rows),
                            "sequence_metrics": list(engines[symbol].latest_sequence_metrics),
                            "model_health_rows": self._build_model_health_rows(symbol, timeframe, engines[symbol]),
                            "model_status": model_statuses.get(symbol) or self.get_symbol_model_status(symbol, timeframe),
                        }
                        self._emit(event_callback, payload)
                        if event_callback is None:
                            self.cli.print_signal(decision)
                            self.cli.print_actions(actions)
                            self.cli.print_positions(positions)
                    except MT5ConnectorError as exc:
                        self.logger.warning(
                            "Live cycle connection problem | symbol=%s | error=%s",
                            symbol,
                            exc,
                        )
                        recovered = self._recover_live_connection(
                            symbols=symbols,
                            timeframe=timeframe,
                            event_callback=event_callback,
                            stop_event=stop_event,
                        )
                        reconnect_recovered = reconnect_recovered or recovered
                        if recovered:
                            warmup_pending[symbol] = True
                            self._emit(
                                event_callback,
                                {
                                    "type": "status",
                                    "message": f"Recovered MT5 connection for {symbol}. Skipping current cycle and resuming safely.",
                                },
                            )
                            break
                        stop_event.set()
                        break
                    except Exception as exc:
                        self.logger.exception("Live cycle failed | symbol=%s", symbol)
                        self._emit(
                            event_callback,
                            {
                                "type": "error",
                                "message": f"Live cycle failed for {symbol}: {exc}",
                                "silent": True,
                            },
                        )
                        stop_event.set()
                        break

                if stop_event.is_set():
                    break
                if reconnect_recovered:
                    self._emit_progress(event_callback, "live", 60, "Recovered from disconnect. Rebuilding next cycle...")
                    continue
                self._emit(
                    event_callback,
                    {
                        "type": "status",
                        "message": f"Cycle completed at {time.strftime('%H:%M:%S')}. Waiting {refresh_seconds}s",
                    },
                )
                self._emit_progress(event_callback, "live", 95, f"Waiting {refresh_seconds}s until next cycle", indeterminate=True)
                if stop_event.wait(refresh_seconds):
                    break
        except KeyboardInterrupt:
            self.logger.info("Live loop interrupted by user")
        finally:
            self.logger.info("Live engine stopped | symbols=%s | timeframe=%s", ",".join(symbols), timeframe)
            self._emit(event_callback, {"type": "status", "message": "Live engine stopped"})
            self._emit_progress(event_callback, "live", 100, "Live engine stopped")
            self.connector.shutdown()
