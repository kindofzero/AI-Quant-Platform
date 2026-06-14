from __future__ import annotations

import os
import queue
import threading
import time
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any
import tkinter as tk

from config import save_config
from resource_profiles import get_resource_profile, log_max_lines
from runtime.quality_guard import JobRequest


class UiCommonController:
    """Shared UI process, event, logging, copy, and lifecycle helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _set_progress(self, percent: float, message: str, indeterminate: bool = False) -> None:
            if self._progress_started_at is None:
                self._progress_started_at = self.worker_started_at or time.time()
            ring = getattr(self, "progress_ring", None)
            bounded_percent = max(0.0, min(float(percent), 100.0))
            if indeterminate:
                if ring is not None:
                    ring.start()
            else:
                if ring is not None:
                    ring.set_progress(bounded_percent)
            runtime_text = self._progress_runtime_text(bounded_percent, indeterminate=indeterminate)
            visible_message = f"{message} | {runtime_text}" if runtime_text else message
            self.progress_label_var.set(f"Progress: {visible_message}")
            self._update_heavy_loader(bounded_percent, message, runtime_text, indeterminate=indeterminate)
            if self.worker_thread is not None and self.worker_thread.is_alive():
                mode = self.running_mode or "process"
                self._set_process_state(
                    "running",
                    f"{mode} is running",
                    visible_message,
                )
            if hasattr(self, "training_progress_bar"):
                if indeterminate:
                    if str(self.training_progress_bar.cget("mode")) != "indeterminate":
                        self.training_progress_bar.configure(mode="indeterminate")
                        self.training_progress_bar.start(12)
                else:
                    if str(self.training_progress_bar.cget("mode")) != "determinate":
                        self.training_progress_bar.stop()
                        self.training_progress_bar.configure(mode="determinate")
                    self.training_progress_bar["value"] = bounded_percent
                self.training_progress_var.set(f"Training progress: {visible_message}")

    def _set_process_state(self, state: str, title: str, detail: str = "") -> None:
            normalized = state.strip().lower() or "idle"
            palette = {
                "idle": ("#eef3f8", "#61748a", "#162334", "IDLE"),
                "running": ("#eaf2ff", "#1769e0", "#0b1f3a", "RUNNING"),
                "stopping": ("#fff3d8", "#d98e04", "#3a2b00", "STOPPING"),
                "stopped": ("#fff3d8", "#d98e04", "#3a2b00", "STOPPED"),
                "error": ("#fdecef", "#d5475f", "#3a1018", "ERROR"),
                "done": ("#e8f7f1", "#0f9f6e", "#073c2b", "DONE"),
            }
            bg, badge_bg, fg, badge_text = palette.get(normalized, palette["idle"])
            self.process_state_var.set(badge_text)
            self.process_title_var.set(title)
            self.process_detail_var.set(detail or "No extra details.")
            if hasattr(self, "process_banner"):
                self.process_banner.configure(bg=bg)
                self.process_state_badge.configure(bg=badge_bg, fg="#ffffff")
                self.process_title_label.configure(bg=bg, fg=fg)
                self.process_detail_label.configure(bg=bg, fg=fg)
            self._sync_process_controls()

    def _sync_process_controls(self) -> None:
            if not hasattr(self, "process_stop_button"):
                return
            busy = self.worker_thread is not None and self.worker_thread.is_alive()
            self.process_stop_button.state(["!disabled"] if busy else ["disabled"])
            self.process_play_button.state(["disabled"] if busy or not self.last_process_action_key else ["!disabled"])
            manifest_path = str(getattr(self, "_last_training_resume_manifest_path", "") or getattr(self, "_training_snapshot_manifest_path", "") or "")
            self.process_resume_button.state(["disabled"] if busy or not manifest_path else ["!disabled"])

    def _launch_worker(self, job: object, mode: str) -> bool:
            self._append_log(f"DIAG: _launch_worker called with mode={mode}")
            self.running_mode = mode
            self.worker_started_at = time.time()
            self.last_process_mode = mode
            self.last_process_action_key = self._pending_process_action_key or mode
            self._pending_process_action_key = None
            if mode in {"train_stack", "repair_stack", "night_train"}:
                self._training_monitor_auto_job_id = ""
            job_id = f"{mode}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{int(self.worker_started_at * 1000) % 1000000:06d}"
            self.current_job_id = job_id
            try:
                setattr(self.app, "current_job_id", job_id)
            except Exception:
                pass
            start_text = datetime.fromtimestamp(self.worker_started_at).strftime("%Y-%m-%d %H:%M:%S")
            self._set_process_state("running", f"{mode} started", f"Job {job_id} | Started at {start_text}")
            self._set_progress(0, f"{mode} started", indeterminate=(mode == "live"))
            request = JobRequest(job_id=job_id, kind=mode, payload={"mode": mode, "started_at": start_text})
            try:
                if mode in {"train_stack", "repair_stack", "night_train"}:
                    symbols = self._selected_symbols()
                    symbol = symbols[0] if symbols else str(self.config.symbols[0] if self.config.symbols else "")
                    self.app._prepare_training_quality_profile(
                        symbol=str(symbol or ""),
                        timeframe=str(getattr(self.config, "timeframe", "") or ""),
                        manifest_path=Path(""),
                        progress_callback=None,
                    )
                contract_report = self._refresh_scenario_contract_report()
                self._job_runner.store.write_event(job_id, {"event": "preflight_contract", "report": contract_report})
            except Exception as exc:
                self._job_runner.store.write_event(job_id, {"event": "preflight_contract_error", "error": str(exc)})

            def guarded_job() -> None:
                try:
                    self._job_runner.run(request, job)  # type: ignore[arg-type]
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"{mode} failed unexpectedly: {exc}"})
                    self.event_queue.put({"type": "job_done", "mode": mode, "job_id": job_id})

            self.worker_thread = threading.Thread(target=guarded_job, daemon=True, name=f"job-{mode}")
            self.worker_thread.start()
            self._sync_process_controls()
            stoppable_modes = {
                "live",
                "local_job_queue_loop",
                "train_stack",
                "repair_stack",
                "night_train",
                "backtest",
                "mt5_backtest",
                "auto_backtest",
                "dual_backtest",
            }
            if mode in stoppable_modes:
                self.stop_button.state(["!disabled"])
            else:
                self.stop_button.state(["disabled"])
            return True

    def _write_current_job_event(
            self,
            event: str,
            payload: dict[str, object] | None = None,
            *,
            min_interval_seconds: float = 0.0,
        ) -> None:
            job_id = self.current_job_id
            if not job_id:
                return
            throttle_key = f"{job_id}:{event}"
            now = time.monotonic()
            if min_interval_seconds > 0.0:
                last_write = float(self._job_event_last_write.get(throttle_key, 0.0) or 0.0)
                if now - last_write < min_interval_seconds:
                    return
                self._job_event_last_write[throttle_key] = now
            try:
                self._job_runner.store.write_event(job_id, {"event": event, **dict(payload or {})})
            except Exception:
                pass

    def _is_worker_busy(self) -> bool:
            if self.worker_thread is not None and self.worker_thread.is_alive():
                mode = self.running_mode or "unknown"
                job_id = self.current_job_id or "-"
                started = "-"
                elapsed = "-"
                if self.worker_started_at:
                    started = datetime.fromtimestamp(self.worker_started_at).strftime("%Y-%m-%d %H:%M:%S")
                    elapsed_seconds = max(0, int(time.time() - self.worker_started_at))
                    elapsed = f"{elapsed_seconds // 3600:02d}:{(elapsed_seconds % 3600) // 60:02d}:{elapsed_seconds % 60:02d}"
                messagebox.showinfo(
                    "Busy",
                    "Another task is already running.\n\n"
                    f"Mode: {mode}\n"
                    f"Job: {job_id}\n"
                    f"Started: {started}\n"
                    f"Elapsed: {elapsed}\n\n"
                    "If this is an old stuck night-training task, restart AI Quant Platform to unlock safely.",
                )
                return True
            return False

    def _poll_events(self) -> None:
            processed = 0
            max_events_per_tick = 40
            deadline = time.monotonic() + get_resource_profile("gui").ui_event_budget_ms / 1000.0
            import logging as _pelog
            while processed < max_events_per_tick:
                try:
                    payload = self.event_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    self._handle_event(payload)
                except Exception as _ex:
                    _pelog.getLogger("DIAG").error(f"_poll_events: _handle_event failed: {_ex}", exc_info=True)
                processed += 1
                if processed >= 5 and time.monotonic() >= deadline:
                    break
            has_backlog = processed >= max_events_per_tick or not self.event_queue.empty()
            self.root.after(15 if has_backlog else 120, self._poll_events)

    def _handle_event(self, payload: dict[str, object]) -> None:
            event_type = payload.get("type")
            if event_type == "symbols":
                self._apply_symbol_catalog(list(payload.get("catalog", [])))
                return
            if event_type == "leaderboard_loaded":
                self._apply_leaderboard_payload(dict(payload.get("payload", {}) or {}))
                return
            if event_type == "leaderboard_error":
                self._handle_leaderboard_error(str(payload.get("message", "")), silent=bool(payload.get("silent", False)))
                return
            if event_type == "trained_models_loaded":
                records = list(payload.get("records", []) or [])
                self._apply_trained_models_catalog_records(records, refresh_top=bool(payload.get("refresh_top", True)))
                return
            if event_type == "trained_models_error":
                self._handle_trained_models_error(str(payload.get("message", "")))
                return
            if event_type == "trained_model_details_loaded":
                self._apply_trained_model_details_result(payload)
                return
            if event_type == "trained_model_details_error":
                self._apply_trained_model_details_error(payload)
                return
            if event_type == "top_models_loaded":
                self._apply_top_models_panel(list(payload.get("ranked", []) or []))
                return
            if event_type == "top_models_error":
                self._handle_top_models_error(str(payload.get("message", "")))
                return
            if event_type == "mamba2_bridge_health":
                self._apply_mamba2_bridge_health_event(payload)
                self._refresh_health_snapshot()
                return
            if event_type == "status":
                message = str(payload.get("message", ""))
                self._write_current_job_event("status", {"message": message}, min_interval_seconds=1.0)
                self.status_var.set(message)
                self._append_log(message)
                if self._status_message_is_diagnostic(message):
                    self._record_diagnostic(message, source="status")
                message_lower = message.lower()
                if "reconnecting" in message_lower or "connection lost" in message_lower:
                    self._set_mt5_runtime_state("reconnecting", "MT5 Reconnecting")
                elif "recovered mt5 connection" in message_lower or "connection recovered" in message_lower:
                    self._set_mt5_runtime_state("recovered", "MT5 Recovered")
                elif "mt5 connected" in message_lower or "live engine connected" in message_lower:
                    self._set_mt5_runtime_state("connected", "MT5 Connected")
                elif "connecting to mt5" in message_lower:
                    self._set_mt5_runtime_state("connecting", "MT5 Connecting")
                if self.running_mode in {"train_stack", "repair_stack", "night_train"}:
                    self.training_status_var.set(message)
                    self._append_training_log(message)
                return
            if event_type == "progress":
                percent = float(payload.get("percent", 0.0))
                message = str(payload.get("message", ""))
                indeterminate = bool(payload.get("indeterminate", False))
                self._write_current_job_event(
                    "progress",
                    {"percent": percent, "message": message, "indeterminate": indeterminate},
                    min_interval_seconds=2.0,
                )
                now = time.monotonic()
                last_percent = getattr(self, "_last_progress_percent", None)
                last_message = getattr(self, "_last_progress_message", "")
                last_time = float(getattr(self, "_last_progress_time", 0.0))
                progress_delta = abs(percent - float(last_percent)) if last_percent is not None else 100.0
                if (
                    not indeterminate
                    and percent < 99.9
                    and message == last_message
                    and progress_delta < 0.25
                    and now - last_time < 0.5
                ):
                    return
                self._last_progress_percent = percent
                self._last_progress_message = message
                self._last_progress_time = now
                self._set_progress(
                    percent,
                    message,
                    indeterminate,
                )
                return
            if event_type == "train_stage":
                self._apply_training_stage_event(payload)
                return
            if event_type == "train_epoch":
                self._apply_training_epoch_event(payload)
                return
            if event_type == "night_queue":
                self._apply_night_queue_status(payload)
                return
            if event_type == "error":
                message = str(payload.get("message", "Unknown error"))
                silent = bool(payload.get("silent", False))
                self._write_current_job_event("error", {"message": message, "silent": silent})
                self.status_var.set(message)
                self._reset_progress("error")
                self._set_process_state("error", "Process failed", message)
                self._append_log(message)
                self._append_mt5_log(message)
                self._record_diagnostic(message, source="error")
                if "mt5" in message.lower() or "connection" in message.lower():
                    self._set_mt5_runtime_state("error", "MT5 Error")
                if self.running_mode in {"train_stack", "repair_stack", "night_train"}:
                    self.training_status_var.set(message)
                    self.training_monitor_stage_var.set("Stage: error")
                    self.training_monitor_component_var.set("Component: failed")
                    self.training_monitor_eta_var.set("ETA: stopped")
                    self._append_training_log(message)
                    self._append_training_monitor_log(f"[error] {message}")
                if not silent:
                    messagebox.showerror("Application", message)
                return
            if event_type == "cycle":
                self._apply_cycle(payload)
                return
            if event_type == "mt5_snapshot":
                self._apply_mt5_snapshot(payload)
                return
            if event_type == "mt5_disconnected":
                self._apply_mt5_disconnected(payload)
                return
            if event_type == "backtest":
                self._apply_backtest(payload)
                return
            if event_type == "gann_backtest":
                self._apply_gann_backtest(payload)
                return
            if event_type == "mt5_backtest":
                self._apply_mt5_backtest(payload)
                return
            if event_type == "trend_scan":
                self._apply_trend_scan_result(payload)
                return
            if event_type == "train_stack_result":
                self._apply_train_stack_result(payload)
                return
            if event_type == "preset_benchmark_summary":
                summary_path = str(payload.get("summary_path", ""))
                self.status_var.set(f"Preset benchmark summary saved: {summary_path}")
                self._append_log(f"Preset benchmark summary: {summary_path}")
                if summary_path:
                    self._update_preset_benchmark_scoreboard(summary_path)
                return
            if event_type == "job_done":
                mode = str(payload.get("mode", ""))
                if self.running_mode == mode:
                    self._write_current_job_event("job_done", {"mode": mode, "job_id": self.current_job_id or ""})
                    self.running_mode = None
                    self.worker_thread = None
                    self.worker_started_at = None
                    self.current_job_id = None
                    self.stop_button.state(["disabled"])
                    self._reset_progress(f"{mode} finished")
                    self._set_process_state("done", f"{mode} finished", "The process released the workspace.")
                    try:
                        if hasattr(self, "task_monitor_tree"):
                            self._refresh_task_monitor()
                    except Exception:
                        pass
                    if mode == "live":
                        self.mode_var.set("Idle")
                        self._live_stop_requested = False
                    if mode == "symbols":
                        self._stop_small_loader("symbols")
                    if mode == "mt5_connection":
                        self.root.after(250, self._maybe_restore_live_session_after_connect)
                    if mode in {"backtest", "mt5_backtest", "auto_backtest", "dual_backtest"}:
                        self._play_backtest_finished_sound()
                    if mode == "local_job_queue":
                        processed_kind = str(payload.get("processed_kind", "") or "")
                        self._sync_post_job_artifacts(
                            processed_kinds={processed_kind} if processed_kind else set(),
                            source="Local queue",
                        )
                    if mode == "local_job_queue_loop":
                        summary = list(payload.get("processed_summary", []) or [])
                        processed_kinds = {
                            str(item.get("kind", "") or "")
                            for item in summary
                            if isinstance(item, dict) and str(item.get("kind", "") or "").strip()
                        }
                        failed = sum(
                            1
                            for item in summary
                            if isinstance(item, dict)
                            and str(item.get("status", "") or "").strip().lower()
                            not in {"", "completed", "finished", "trained", "ok", "success"}
                        )
                        self.status_var.set(f"Local queue finished: {len(summary)} job(s), failed/warnings={failed}")
                        self._append_log(
                            f"Local queue loop finished | processed={len(summary)} | failed_or_warning={failed}"
                        )
                        self._sync_post_job_artifacts(processed_kinds=processed_kinds, source="Local queue loop")
                    if mode == "auto_backtest":
                        self.mode_var.set("Idle")
                        self.status_var.set("Автобектест завершено")
                        try:
                            self.risk_percent_var.set(f"{float(getattr(self.config, 'risk_per_trade', 0.0) or 0.0) * 100:.2f}")
                            self.entry_confidence_threshold_var.set(
                                f"{float(getattr(self.config, 'entry_confidence_threshold', 0.0) or 0.0):.2f}"
                            )
                            self.ml_probability_threshold_var.set(
                                f"{float(getattr(self.config, 'ml_probability_threshold', 0.57) or 0.57):.2f}"
                            )
                            self.lot_mode_var.set(str(getattr(self.config, "backtest_lot_mode", "auto") or "auto").capitalize())
                            self.fixed_lot_var.set(f"{float(getattr(self.config, 'backtest_fixed_lot', 0.0) or 0.0):.2f}")
                            self.wsl_mamba2_blend_weight_var.set(
                                f"{float(getattr(self.config, 'wsl_mamba2_blend_weight', 0.0) or 0.0):.2f}"
                            )
                            self.mamba3_blend_weight_var.set(
                                f"{float(getattr(self.config, 'mamba3_blend_weight', 0.30) or 0.30):.2f}"
                            )
                            self._refresh_mamba2_blend_applied_label()
                            self._refresh_mamba3_blend_applied_label()
                        except Exception:
                            pass
                    if mode in {"train_stack", "repair_stack", "night_train"}:
                        self._play_training_finished_sound()
                        self.training_status_var.set("Training workspace is idle")
                        monitor_stage = self.training_monitor_stage_var.get().lower()
                        if not monitor_stage.startswith("stage: error") and not monitor_stage.startswith("stage: stopped"):
                            self.training_monitor_stage_var.set("Stage: finished")
                            self.training_monitor_component_var.set("Component: completed")
                            self.training_monitor_eta_var.set("ETA: done")
                            self._finalize_training_monitor_stage_rows("done")
                        if mode == "night_train":
                            self.night_queue_status_var.set("Auto Trainer: queue finished or stopped. Check Training History and Trained Models.")
                            self._refresh_trained_models_catalog_if_visible()
                    self.root.after(
                        4000,
                        lambda: self._set_process_state("idle", "No active process", "Program is ready for the next task.")
                        if self.running_mode is None
                        else None,
                    )
                return

    def _append_log(self, message: str) -> None:
            self._append_text_line(self.log_text, message)

    def _append_training_log(self, message: str) -> None:
            if self.training_log_text is None:
                return
            self._append_text_line(self.training_log_text, message)
            self._append_training_monitor_log(message)

    def _append_text_line(self, widget: tk.Text, message: str, max_lines: int | None = None) -> None:
            if max_lines is None:
                max_lines = log_max_lines("gui")
            widget.insert(tk.END, f"{message}\n")
            pending = int(getattr(widget, "_pending_trim_lines", 0)) + 1
            setattr(widget, "_pending_trim_lines", pending)
            if pending >= 25:
                self._trim_text_widget(widget, max_lines=max_lines)
                setattr(widget, "_pending_trim_lines", 0)
            widget.see(tk.END)

    def _trim_text_widget(self, widget: tk.Text, max_lines: int = 1200) -> None:
            try:
                line_count = int(float(widget.index("end-1c").split(".", maxsplit=1)[0]))
                if line_count > max_lines:
                    widget.delete("1.0", f"{line_count - max_lines}.0")
            except tk.TclError:
                return

    def _copy_text_widget(
            self,
            widget: tk.Text | None,
            *,
            all_text: bool = False,
            label: str = "text",
        ) -> None:
            if widget is None:
                return
            try:
                text = widget.get("1.0", "end-1c") if all_text else widget.get("sel.first", "sel.last")
            except tk.TclError:
                if all_text:
                    text = ""
                else:
                    text = widget.get("1.0", "end-1c")
            if not text.strip():
                self._append_log(f"No {label} available to copy.")
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.status_var.set(f"Copied {label} to clipboard")
            self._append_log(f"Copied {label} to clipboard.")

    def _copy_plain_text(self, text: str, label: str = "text") -> None:
            clean_text = str(text or "").strip()
            if not clean_text:
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(clean_text)
            self.status_var.set(f"Copied {label} to clipboard")
            try:
                self._append_log(f"Copied {label} to clipboard.")
            except Exception:
                pass

    def _widget_display_text(self, widget: tk.Misc, event: tk.Event[tk.Misc] | None = None) -> str:
            try:
                widget_class = widget.winfo_class()
            except tk.TclError:
                return ""

            if isinstance(widget, ttk.Treeview):
                if event is not None:
                    region = widget.identify_region(event.x, event.y)
                    column = widget.identify_column(event.x)
                    if region == "heading" and column:
                        try:
                            return str(widget.heading(column, "text") or column)
                        except tk.TclError:
                            return str(column)
                    item_id = widget.identify_row(event.y)
                    if item_id:
                        values = [str(value) for value in widget.item(item_id, "values")]
                        if column and column.startswith("#"):
                            try:
                                index = int(column[1:]) - 1
                                if 0 <= index < len(values):
                                    return values[index]
                            except ValueError:
                                pass
                        return "\t".join(values)
                rows: list[str] = []
                for item_id in widget.selection():
                    values = [str(value) for value in widget.item(item_id, "values")]
                    if values:
                        rows.append("\t".join(values))
                return "\n".join(rows)

            if isinstance(widget, ttk.Notebook) and event is not None:
                try:
                    tab_index = widget.index(f"@{event.x},{event.y}")
                    return str(widget.tab(tab_index, "text") or "")
                except tk.TclError:
                    return ""

            if widget_class in {"Entry", "TEntry", "TCombobox", "Combobox"}:
                try:
                    return str(widget.get())  # type: ignore[attr-defined]
                except Exception:
                    return ""

            if isinstance(widget, tk.Text):
                try:
                    return widget.get("sel.first", "sel.last")
                except tk.TclError:
                    return widget.get("1.0", "end-1c")

            text_parts: list[str] = []
            for option in ("text",):
                try:
                    value = widget.cget(option)  # type: ignore[arg-type]
                    if value:
                        text_parts.append(str(value))
                except tk.TclError:
                    pass
            try:
                variable_name = str(widget.cget("textvariable") or "")  # type: ignore[arg-type]
                if variable_name:
                    variable_value = str(widget.getvar(variable_name) or "")
                    if variable_value and variable_value not in text_parts:
                        text_parts.append(variable_value)
            except tk.TclError:
                pass
            return "\n".join(part for part in text_parts if part).strip()

    def _remember_copyable_widget(self, widget: tk.Misc, event: tk.Event[tk.Misc] | None = None) -> None:
            text = self._widget_display_text(widget, event)
            if not text.strip():
                return
            self._last_copyable_widget = widget
            self._last_copyable_text = text.strip()

    def _copy_copyable_widget(self, widget: tk.Misc | None = None, event: tk.Event[tk.Misc] | None = None) -> str:
            text = self._widget_display_text(widget, event) if widget is not None else ""
            if not text.strip():
                text = self._last_copyable_text
            self._copy_plain_text(text, label="UI text")
            return "break"

    def _show_copyable_widget_context_menu(self, event: tk.Event[tk.Misc]) -> str:
            widget = event.widget
            text = self._widget_display_text(widget, event)
            if text.strip():
                self._last_copyable_widget = widget
                self._last_copyable_text = text.strip()
            menu = tk.Menu(widget, tearoff=0)
            menu.add_command(label="Copy text", command=lambda: self._copy_copyable_widget(widget, event))
            menu.add_command(label="Open selectable text", command=lambda: self._open_selectable_text_popup(self._widget_display_text(widget, event) or self._last_copyable_text))
            menu.tk_popup(event.x_root, event.y_root)
            return "break"

    def _open_selectable_text_popup(self, text: str) -> None:
            clean_text = str(text or "").strip()
            if not clean_text:
                return
            window = tk.Toplevel(self.root)
            window.title("Selectable Text")
            self._mark_auxiliary_window(window)
            window.geometry("620x260")
            window.minsize(420, 180)
            shell = ttk.Frame(window, style="Root.TFrame", padding=14)
            shell.pack(fill="both", expand=True)
            ttk.Label(shell, text="Selectable Text", style="SubHeading.TLabel").pack(anchor="w")
            text_widget = tk.Text(shell, wrap="word", bg="#ffffff", fg="#0b1f3a", relief="flat", padx=12, pady=10)
            text_widget.pack(fill="both", expand=True, pady=(10, 10))
            text_widget.insert("1.0", clean_text)
            text_widget.tag_add("sel", "1.0", "end-1c")
            text_widget.focus_set()
            self._bind_text_actions(text_widget, "selectable UI text")
            actions = ttk.Frame(shell, style="Root.TFrame")
            actions.pack(fill="x")
            ttk.Button(actions, text="Copy", style="Accent.TButton", command=lambda: self._copy_text_widget(text_widget, all_text=False, label="selectable UI text")).pack(side="left")
            ttk.Button(actions, text="Close", style="Neutral.TButton", command=window.destroy).pack(side="right")

    def _copy_last_copyable_text(self, event: tk.Event[tk.Misc]) -> str | None:
            focus = self.root.focus_get()
            focus_class = ""
            try:
                focus_class = focus.winfo_class() if focus is not None else ""
            except tk.TclError:
                focus_class = ""
            if focus_class in {"Entry", "TEntry", "TCombobox", "Combobox", "Text"}:
                return None
            if self._last_copyable_text.strip():
                self._copy_plain_text(self._last_copyable_text, label="UI text")
                return "break"
            return None

    def _enable_global_copyable_text(self) -> None:
            copyable_classes = (
                "TLabel",
                "Label",
                "TButton",
                "Button",
                "TCheckbutton",
                "Checkbutton",
                "TRadiobutton",
                "Radiobutton",
                "TNotebook",
                "Treeview",
            )
            for class_name in copyable_classes:
                self.root.bind_class(
                    class_name,
                    "<Button-1>",
                    lambda event: self._remember_copyable_widget(event.widget, event),
                    add="+",
                )
                self.root.bind_class(
                    class_name,
                    "<Button-3>",
                    self._show_copyable_widget_context_menu,
                    add="+",
                )
            for class_name in ("TLabel", "Label", "TNotebook", "Treeview"):
                self.root.bind_class(
                    class_name,
                    "<Double-Button-1>",
                    lambda event: self._open_selectable_text_popup(self._widget_display_text(event.widget, event)),
                    add="+",
                )
            self.root.bind_all("<Control-c>", self._copy_last_copyable_text, add="+")
            self.root.bind_all("<Control-C>", self._copy_last_copyable_text, add="+")

    def _show_text_context_menu(self, event: tk.Event[tk.Misc], widget: tk.Text, label: str) -> str:
            menu = tk.Menu(widget, tearoff=0)
            menu.add_command(label="Copy selection", command=lambda: self._copy_text_widget(widget, all_text=False, label=f"{label} selection"))
            menu.add_command(label="Copy all", command=lambda: self._copy_text_widget(widget, all_text=True, label=label))
            menu.tk_popup(event.x_root, event.y_root)
            return "break"

    def _show_entry_context_menu(self, event: tk.Event[tk.Misc], widget: tk.Entry) -> str:
            menu = tk.Menu(widget, tearoff=0)
            menu.add_command(label="Cut", command=lambda: widget.event_generate("<<Cut>>"))
            menu.add_command(label="Copy", command=lambda: widget.event_generate("<<Copy>>"))
            menu.add_command(label="Paste", command=lambda: widget.event_generate("<<Paste>>"))
            menu.add_separator()
            menu.add_command(label="Select all", command=lambda: self._select_all_entry(widget))
            menu.tk_popup(event.x_root, event.y_root)
            return "break"

    def _select_all_entry(self, widget: tk.Entry) -> str:
            try:
                widget.focus_force()
                widget.selection_range(0, tk.END)
                widget.icursor(tk.END)
            except tk.TclError:
                return "break"
            return "break"

    def _bind_entry_actions(self, widget: tk.Entry) -> None:
            widget.bind("<Button-3>", lambda event: self._show_entry_context_menu(event, widget))
            widget.bind("<Control-a>", lambda _event: self._select_all_entry(widget))
            widget.bind("<Control-A>", lambda _event: self._select_all_entry(widget))
            widget.bind("<Control-v>", lambda _event: (widget.event_generate("<<Paste>>"), "break")[1])
            widget.bind("<Control-V>", lambda _event: (widget.event_generate("<<Paste>>"), "break")[1])
            widget.bind("<Shift-Insert>", lambda _event: (widget.event_generate("<<Paste>>"), "break")[1])
            widget.bind("<Control-c>", lambda _event: (widget.event_generate("<<Copy>>"), "break")[1])
            widget.bind("<Control-C>", lambda _event: (widget.event_generate("<<Copy>>"), "break")[1])
            widget.bind("<Control-x>", lambda _event: (widget.event_generate("<<Cut>>"), "break")[1])
            widget.bind("<Control-X>", lambda _event: (widget.event_generate("<<Cut>>"), "break")[1])

    def _bind_all_entry_widgets(self) -> None:
            def walk(widget: tk.Misc) -> None:
                widget_class = widget.winfo_class()
                if widget_class in {"Entry", "TEntry", "TCombobox", "Combobox"}:
                    try:
                        self._bind_entry_actions(widget)  # type: ignore[arg-type]
                    except Exception:
                        pass
                for child in widget.winfo_children():
                    walk(child)

            walk(self.root)

    def _bind_text_actions(self, widget: tk.Text | None, label: str) -> None:
            if widget is None:
                return
            widget.bind("<Button-3>", lambda event: self._show_text_context_menu(event, widget, label))
            widget.bind("<Control-a>", lambda _event: (widget.tag_add("sel", "1.0", "end-1c"), "break")[1])
            widget.bind("<Control-A>", lambda _event: (widget.tag_add("sel", "1.0", "end-1c"), "break")[1])
            widget.bind("<Control-c>", lambda _event: (self._copy_text_widget(widget, all_text=False, label=f"{label} selection"), "break")[1])
            widget.bind("<Control-C>", lambda _event: (self._copy_text_widget(widget, all_text=False, label=f"{label} selection"), "break")[1])

    def _next_training_run_id(self) -> str:
            self.training_run_counter += 1
            return str(self.training_run_counter)

    def _open_local_path(self, raw_path: str) -> None:
            path_text = str(raw_path or "").strip()
            if not path_text or path_text.endswith(":-") or path_text.endswith(": -"):
                messagebox.showinfo("Open file", "No file is available yet.")
                return
            candidate = path_text.split(":", 1)[-1].strip() if path_text.lower().startswith(("last report", "status file")) else path_text
            try:
                os.startfile(candidate)
            except Exception as exc:
                messagebox.showerror("Open file", f"Cannot open file:\n{candidate}\n\n{exc}")


    def _on_close(self) -> None:
            if self.running_mode == "live" and self.worker_thread is not None and self.worker_thread.is_alive():
                if not messagebox.askyesno("Exit", "Live engine is still running. Stop and close the terminal?"):
                    return
                self.stop_event.set()
            if self._session_autosave_job is not None:
                try:
                    self.root.after_cancel(self._session_autosave_job)
                except tk.TclError:
                    pass
                self._session_autosave_job = None
            if self._task_monitor_refresh_job is not None:
                try:
                    self.root.after_cancel(self._task_monitor_refresh_job)
                except tk.TclError:
                    pass
                self._task_monitor_refresh_job = None
            if self._queue_status_refresh_job is not None:
                try:
                    self.root.after_cancel(self._queue_status_refresh_job)
                except tk.TclError:
                    pass
                self._queue_status_refresh_job = None
            if self._mamba2_bridge_health_refresh_job is not None:
                try:
                    self.root.after_cancel(self._mamba2_bridge_health_refresh_job)
                except tk.TclError:
                    pass
                self._mamba2_bridge_health_refresh_job = None
            self._persist_session_settings(show_message=False)
            self._shutdown_mamba2_bridge_on_exit()
            self._release_single_instance_lock()
            self.root.destroy()

    def _apply_cycle(self, payload: dict[str, object]) -> None:
        decision = dict(payload.get("decision", {}))
        symbol = str(payload.get("symbol", decision.get("symbol", "")))
        actions = list(payload.get("actions", []))
        positions = list(payload.get("positions", []))
        account = dict(payload.get("account", {}))

        self.mode_var.set("Live")
        if self.running_mode == "live":
            self._set_progress(0, f"Live cycle {symbol}: {decision.get('action', '-')}", indeterminate=True)
        self.account_var.set(f"Balance: {account.get('balance', 0.0):,.2f}")
        self.equity_var.set(f"Equity: {account.get('equity', 0.0):,.2f}")
        self.profit_var.set(f"PnL: {account.get('profit', 0.0):,.2f}")
        self.signal_var.set(f"{symbol}: {decision.get('action', '-')}")
        self.positions_by_symbol[symbol] = positions
        self._refresh_positions()

        action_text = " | ".join(
            f"{item.get('action')} {'OK' if item.get('success') else 'FAIL'} {item.get('message')}"
            for item in actions
        )
        score_text = (
            f"ml={float(decision.get('ml_probability', 0.0)):.3f} "
            f"cat={float(decision.get('catboost_probability', decision.get('ml_probability', 0.0))):.3f} "
            f"tree={float(decision.get('tree_probability', 0.5)):.3f} "
            f"seq={float(decision.get('sequence_aligned_probability', 0.5)):.3f} "
            f"rl={float(decision.get('finrl_probability', 0.5)):.3f}"
        )
        row_values = (
            symbol,
            decision.get("timestamp", "-"),
            decision.get("action", "-"),
            decision.get("market_regime", "-"),
            decision.get("strategy_name", "-"),
            f"{float(decision.get('ml_probability', 0.0)):.3f}",
            f"{float(decision.get('close', 0.0)):.5f}",
            f"{float(decision.get('atr', 0.0)):.5f}",
            f"{score_text} | {action_text}" if action_text else score_text,
        )

        existing = self.signal_rows.get(symbol)
        if existing:
            self.signal_tree.item(existing, values=row_values)
        else:
            self.signal_rows[symbol] = self.signal_tree.insert("", tk.END, values=row_values)

        self._apply_hud_rows(list(payload.get("hud_rows", [])))
        self._apply_model_health_rows(list(payload.get("model_health_rows", [])))

        self._append_log(
            f"{symbol} | action={decision.get('action')} | regime={decision.get('market_regime')} | "
            f"{score_text} | actions={action_text or 'none'}"
        )
