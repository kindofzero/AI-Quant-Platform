from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any

from config import save_config


class LiveController:
    """Live session controls and live MT5 snapshot rendering."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _refresh_live_automation_status(self) -> None:
            reconnect = "ON" if bool(getattr(self.config, "auto_resume_live_after_disconnect", False)) else "OFF"
            startup = "ON" if bool(getattr(self.config, "auto_launch_and_resume_live_on_windows_startup", False)) else "OFF"
            armed = "armed" if bool(getattr(self.config, "last_live_session_armed", False)) else "disarmed"
            saved_symbols = [str(symbol).strip() for symbol in getattr(self.config, "last_live_symbols", []) if str(symbol).strip()]
            symbol_text = ", ".join(saved_symbols[:2]) if saved_symbols else "-"
            if len(saved_symbols) > 2:
                symbol_text = f"{symbol_text}, +{len(saved_symbols) - 2}"
            self.live_automation_status_var.set(
                f"Recovery: {reconnect} | Windows autostart: {startup} | Last live: {armed} | Symbols: {symbol_text}"
            )

    def _store_last_live_session(self, symbols: list[str], bars: int, refresh_seconds: int, dry_run: bool, *, armed: bool) -> None:
            clean_symbols = [str(symbol).strip() for symbol in symbols if str(symbol).strip()]
            self.config.last_live_session_armed = bool(armed)
            self.app.config.last_live_session_armed = bool(armed)
            self.config.last_live_symbols = list(clean_symbols)
            self.app.config.last_live_symbols = list(clean_symbols)
            self.config.last_live_timeframe = self.timeframe_var.get().strip().upper()
            self.app.config.last_live_timeframe = self.config.last_live_timeframe
            self.config.last_live_bars = int(bars)
            self.app.config.last_live_bars = int(bars)
            self.config.last_live_refresh_seconds = int(refresh_seconds)
            self.app.config.last_live_refresh_seconds = int(refresh_seconds)
            self.config.last_live_dry_run = bool(dry_run)
            self.app.config.last_live_dry_run = bool(dry_run)
            self._refresh_live_automation_status()

    def _toggle_live_automation_settings(self) -> None:
            if not self.auto_launch_and_resume_live_on_windows_startup_var.get():
                self._live_restore_pending = False
            self._sync_session_settings_to_config()
            try:
                self._sync_windows_startup_registration(log_change=True)
                save_config(self.config, self.config_path)
            except Exception as exc:
                self._append_log(f"Cannot apply automation settings: {exc}")
                messagebox.showerror("Automation", f"Cannot apply automation settings:\n{exc}")
                return
            self._refresh_live_automation_status()
            reconnect_text = "ON" if self.auto_resume_live_after_disconnect_var.get() else "OFF"
            startup_text = "ON" if self.auto_launch_and_resume_live_on_windows_startup_var.get() else "OFF"
            self.status_var.set(f"Automation updated | reconnect={reconnect_text} | startup={startup_text}")
            self._append_log(f"Automation settings applied | auto_resume_live_after_disconnect={reconnect_text} | windows_autostart_resume={startup_text}")

    def _maybe_restore_live_session_after_connect(self) -> None:
            if not self._live_restore_pending:
                return
            if self.running_mode is not None:
                return
            if self.worker_thread is not None and self.worker_thread.is_alive():
                return
            if self.mt5_connection_status_var.get().strip().lower() != "connected":
                return
            symbols = [str(symbol).strip() for symbol in getattr(self.config, "last_live_symbols", []) if str(symbol).strip()]
            if not symbols:
                self._live_restore_pending = False
                return
            self._live_restore_pending = False
            self._append_log(
                f"Restoring live session after startup | symbols={', '.join(symbols)} | tf={getattr(self.config, 'last_live_timeframe', self.config.timeframe) or self.config.timeframe}"
            )
            self.status_var.set(f"Restoring live session for {', '.join(symbols)}")
            self.root.after(250, self._start_live)

    def _start_live(self) -> None:
            self._sync_layer_toggles_to_config()
            symbols = self._selected_symbols()
            if not symbols:
                messagebox.showwarning("Live", "Select at least one symbol.")
                return
            settings = self._validated_settings()
            if settings is None or self._is_worker_busy():
                return
            self._persist_session_settings(show_message=False)
            self._auto_prepare_selected_sequence_runtime("live")

            bars = int(settings["bars"])
            refresh_seconds = int(settings["refresh_seconds"])
            dry_run = self.dry_run_var.get()
            self._live_stop_requested = False
            self._store_last_live_session(symbols, bars, refresh_seconds, dry_run, armed=True)
            self._persist_session_settings(show_message=False)
            self.stop_event = threading.Event()

            def job() -> None:
                try:
                    self.app.run_live(
                        symbols,
                        self.timeframe_var.get(),
                        bars,
                        refresh_seconds,
                        dry_run,
                        event_callback=self.event_queue.put,
                        stop_event=self.stop_event,
                    )
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Live engine failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "live"})

            self._launch_worker(job, mode="live")
            self.mode_var.set("Live")
            self.status_var.set(f"Live trading started for {', '.join(symbols)}")
            self._set_mt5_runtime_state("connecting", "MT5 Live Connecting")
            self._append_log(
                f"Live engine queued for {', '.join(symbols)} | tf={self.timeframe_var.get()} | "
                f"bars={bars} | refresh={refresh_seconds}s | dry_run={dry_run} | "
                f"entry_new_bar_only={self.live_entry_on_new_bar_var.get()} | "
                f"market_hours={self.live_market_hours_enforced_var.get()} | "
                f"ai_exit={self.layer_toggle_vars['enable_ai_exit_layer'].get()}:{self.ai_exit_preset_var.get()} | "
                f"manage_intrabar={self.live_manage_intrabar_var.get()}"
            )

    def _stop_live(self) -> None:
            if self.running_mode != "live":
                return
            symbols = self._selected_symbols()
            self._live_stop_requested = True
            self._store_last_live_session(
                symbols,
                int(self.config.last_live_bars or self.config.history_bars or 0),
                int(self.config.last_live_refresh_seconds or self.config.refresh_seconds or 0),
                bool(self.config.last_live_dry_run),
                armed=False,
            )
            self._persist_session_settings(show_message=False)
            self.stop_event.set()
            self.status_var.set("Stopping live engine...")
            self._append_log("Stop requested for live engine")

    def _apply_mt5_snapshot(self, payload: dict[str, object]) -> None:
            terminal = dict(payload.get("terminal", {}))
            account = dict(payload.get("account", {}))
            exposure = dict(payload.get("exposure", {}))
            symbol_info = dict(payload.get("symbol_info", {}))
            tick = dict(payload.get("tick", {}))
            selected_symbol = str(payload.get("selected_symbol", "") or "-")
            positions = list(payload.get("positions", []))
            orders = list(payload.get("orders", []))
            self.mt5_connection_status_var.set("Connected")
            self._set_mt5_runtime_state("connected", "MT5 Connected")
            self.mode_var.set("MT5 Connected")
            if account:
                self.account_var.set(f"Balance: {float(account.get('balance', 0.0)):,.2f}")
                self.equity_var.set(f"Equity: {float(account.get('equity', 0.0)):,.2f}")
                self.profit_var.set(f"PnL: {float(account.get('profit', 0.0)):,.2f}")
            self.mt5_terminal_summary_var.set(
                f"Terminal: {terminal.get('name', '-')}\n"
                f"Company: {terminal.get('company', '-')}\n"
                f"Server: {terminal.get('server', '-')}\n"
                f"Connected: {terminal.get('connected', '-')}\n"
                f"Trade allowed: {terminal.get('trade_allowed', '-')}\n"
                f"DLL allowed: {terminal.get('dlls_allowed', '-')}"
            )
            self.mt5_account_summary_var.set(
                f"Account: {account.get('login', '-')}\n"
                f"Name: {account.get('name', '-')}\n"
                f"Server: {account.get('server', '-')}\n"
                f"Currency: {account.get('currency', '-')}\n"
                f"Balance: {float(account.get('balance', 0.0)):,.2f}\n"
                f"Equity: {float(account.get('equity', 0.0)):,.2f}\n"
                f"Free margin: {float(account.get('margin_free', 0.0)):,.2f}\n"
                f"Profit: {float(account.get('profit', 0.0)):,.2f}"
            )
            self.mt5_exposure_summary_var.set(
                f"Positions: {int(exposure.get('positions_count', 0))} | Orders: {int(exposure.get('orders_count', 0))}\n"
                f"Floating PnL: {float(exposure.get('floating_profit', 0.0)):,.2f}\n"
                f"Buy volume: {float(exposure.get('buy_volume', 0.0)):.2f} | Sell volume: {float(exposure.get('sell_volume', 0.0)):.2f}"
            )
            self.mt5_symbol_summary_var.set(
                f"Selected symbol: {selected_symbol}\n"
                f"Bid/Ask: {float(tick.get('bid', 0.0)):.5f} / {float(tick.get('ask', 0.0)):.5f}\n"
                f"Spread: {int(symbol_info.get('spread', 0) or 0)} | Digits: {symbol_info.get('digits', '-')}\n"
                f"Point: {symbol_info.get('point', '-')} | Contract size: {symbol_info.get('trade_contract_size', '-')}\n"
                f"Volume min/max/step: {symbol_info.get('volume_min', '-')} / {symbol_info.get('volume_max', '-')} / {symbol_info.get('volume_step', '-')}"
            )

            for row_id in self.mt5_positions_tree.get_children():
                self.mt5_positions_tree.delete(row_id)
            for position in positions:
                self.mt5_positions_tree.insert(
                    "",
                    "end",
                    values=(
                        position.get("ticket", "-"),
                        position.get("symbol", "-"),
                        position.get("side", "-"),
                        f"{float(position.get('volume', 0.0)):.2f}",
                        f"{float(position.get('price_open', 0.0)):.5f}",
                        f"{float(position.get('sl', 0.0)):.5f}",
                        f"{float(position.get('tp', 0.0)):.5f}",
                        f"{float(position.get('profit', 0.0)):.2f}",
                    ),
                )

            for row_id in self.mt5_orders_tree.get_children():
                self.mt5_orders_tree.delete(row_id)
            for order in orders:
                self.mt5_orders_tree.insert(
                    "",
                    "end",
                    values=(
                        order.get("ticket", "-"),
                        order.get("symbol", "-"),
                        order.get("type", "-"),
                        f"{float(order.get('volume_initial', 0.0)):.2f}",
                        f"{float(order.get('price_open', 0.0)):.5f}",
                        f"{float(order.get('sl', 0.0)):.5f}",
                        f"{float(order.get('tp', 0.0)):.5f}",
                        order.get("state", "-"),
                    ),
                )
            message = str(payload.get("message", "MT5 snapshot updated"))
            self._append_mt5_log(message)
            self._append_log(message)

    def _apply_mt5_disconnected(self, payload: dict[str, object]) -> None:
            self.mt5_connection_status_var.set("Disconnected")
            self._set_mt5_runtime_state("disconnected", "MT5 Disconnected")
            self.mode_var.set("Idle")
            self.account_var.set("Balance: -")
            self.equity_var.set("Equity: -")
            self.profit_var.set("PnL: -")
            self.mt5_terminal_summary_var.set("Terminal: -")
            self.mt5_account_summary_var.set("Account: -")
            self.mt5_exposure_summary_var.set("Exposure: -")
            self.mt5_symbol_summary_var.set("Selected symbol: -")
            for row_id in self.mt5_positions_tree.get_children():
                self.mt5_positions_tree.delete(row_id)
            for row_id in self.mt5_orders_tree.get_children():
                self.mt5_orders_tree.delete(row_id)
            message = str(payload.get("message", "MT5 disconnected"))
            self.status_var.set(message)
            self._append_mt5_log(message)
            self._append_log(message)

    def _apply_hud_rows(self, rows: list[dict[str, object]]) -> None:
            if not rows:
                return
            for row in rows:
                timeframe = str(row.get("timeframe", ""))
                if not timeframe:
                    continue
                director_class = row.get("director_class", "-")
                action = str(row.get("action", "-"))
                if isinstance(director_class, (int, float)):
                    director_text = f"{int(director_class)}:{action}"
                else:
                    director_text = action
                values = (
                    timeframe,
                    action,
                    director_text,
                    f"{float(row.get('sell_probability', 0.25)):.3f}",
                    f"{float(row.get('hold_probability', 0.5)):.3f}",
                    f"{float(row.get('buy_probability', 0.25)):.3f}",
                    f"{float(row.get('stack_probability', 0.5)):.3f}",
                    f"{float(row.get('confidence', 0.0)):.3f}",
                    f"{float(row.get('agreement', 0.0)):.3f}",
                    f"{float(row.get('accuracy', 0.0)):.3f}",
                    int(float(row.get("samples", 0))),
                    f"{float(row.get('slstm_probability', 0.5)):.3f}",
                    f"{float(row.get('tcn_probability', 0.5)):.3f}",
                    f"{float(row.get('patchtst_probability', 0.5)):.3f}",
                    f"{float(row.get('tft_probability', 0.5)):.3f}",
                    f"{float(row.get('timesnet_probability', 0.5)):.3f}",
                    f"{float(row.get('orderflow_probability', 0.5)):.3f}",
                    f"{float(row.get('gru_probability', 0.5)):.3f}",
                    f"{float(row.get('mamba_probability', 0.5)):.3f}",
                    row.get("state", "-"),
                )
                existing = self.hud_rows.get(timeframe)
                if existing:
                    self.hud_tree.item(existing, values=values)
                else:
                    self.hud_rows[timeframe] = self.hud_tree.insert("", tk.END, values=values)

    def _extract_director_snapshot(self, payload: dict[str, object]) -> dict[str, str]:
            rows = list(payload.get("hud_rows", []))
            if not rows:
                return {
                    "action": "-",
                    "director": "-",
                    "sell": "-",
                    "hold": "-",
                    "buy": "-",
                }

            timeframe = str(payload.get("timeframe", "")).upper()
            selected: dict[str, object] | None = None
            preferred_keys = [f"STACK/{timeframe}", timeframe]
            for key in preferred_keys:
                selected = next((row for row in rows if str(row.get("timeframe", "")).upper() == key), None)
                if selected:
                    break
            if selected is None:
                selected = rows[0]

            action = str(selected.get("action", "-"))
            director_class = selected.get("director_class", "-")
            if isinstance(director_class, (int, float)):
                director_text = f"{int(director_class)}:{action}"
            else:
                director_text = action
            return {
                "action": action,
                "director": director_text,
                "sell": f"{float(selected.get('sell_probability', 0.25)):.3f}",
                "hold": f"{float(selected.get('hold_probability', 0.5)):.3f}",
                "buy": f"{float(selected.get('buy_probability', 0.25)):.3f}",
            }

    def _apply_model_health_rows(self, rows: list[dict[str, object]]) -> None:
            if not rows:
                return
            for row in rows:
                component = str(row.get("component", ""))
                if not component:
                    continue
                values = (
                    component,
                    row.get("backend", "-"),
                    row.get("state", "-"),
                    f"{float(row.get('accuracy', 0.0)):.3f}",
                    f"{float(row.get('confidence', 0.0)):.3f}",
                    f"{float(row.get('agreement', 0.0)):.3f}",
                    int(float(row.get("samples", 0))),
                    row.get("notes", "-"),
                )
                existing = self.model_health_rows.get(component)
                if existing:
                    self.model_health_tree.item(existing, values=values)
                else:
                    self.model_health_rows[component] = self.model_health_tree.insert("", tk.END, values=values)

    def _refresh_positions(self) -> None:
            for row_id in self.positions_tree.get_children():
                self.positions_tree.delete(row_id)
            for symbol_positions in self.positions_by_symbol.values():
                for position in symbol_positions:
                    self.positions_tree.insert(
                        "",
                        tk.END,
                        values=(
                            position.get("ticket", "-"),
                            position.get("symbol", "-"),
                            position.get("side", "-"),
                            f"{float(position.get('volume', 0.0)):.2f}",
                            f"{float(position.get('price_open', 0.0)):.5f}",
                            f"{float(position.get('sl', 0.0)):.5f}",
                            f"{float(position.get('tp', 0.0)):.5f}",
                            f"{float(position.get('profit', 0.0)):.2f}",
                        ),
                    )
