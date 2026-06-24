from __future__ import annotations

import threading
import time
import tkinter as tk
from typing import Any

from ui_controllers.leaderboard.ui_leaderboard_payload import load_leaderboard_payload


def refresh_leaderboard(ui: Any, *, silent: bool = False, force: bool = False) -> None:
    if not hasattr(ui, "leaderboard_tree"):
        return
    manual_refresh = bool(force or not silent)
    filters = {
        "family": ui.leaderboard_family_filter_var.get().strip().lower() or "all",
        "run_type": ui.leaderboard_run_type_filter_var.get().strip().lower() or "all",
        "symbol": ui.leaderboard_symbol_filter_var.get().strip().upper(),
        "show_python": bool(ui.leaderboard_show_python_var.get()),
        "show_mt5": bool(ui.leaderboard_show_mt5_var.get()),
        "silent": bool(silent and not manual_refresh),
    }
    refresh_signature = (ui._leaderboard_source_mtime(), ui._leaderboard_filter_signature(filters))
    if not manual_refresh and silent and ui._leaderboard_last_refresh_signature == refresh_signature and ui.leaderboard_tree.get_children():
        ui.leaderboard_status_var.set("Leaderboard is already up to date.")
        return
    if not manual_refresh and silent and ui.leaderboard_tree.get_children() and not ui._refresh_gate.should_run("leaderboard", refresh_signature):
        remaining = ui._refresh_gate.remaining("leaderboard")
        ui.leaderboard_status_var.set(f"Leaderboard cache is fresh ({remaining:.0f}s). Use Refresh leaderboard to force.")
        return

    if ui._leaderboard_refresh_running:
        running_thread = getattr(ui, "_leaderboard_refresh_thread", None)
        started_at = float(getattr(ui, "_leaderboard_refresh_started_at", 0.0) or 0.0)
        is_alive = bool(getattr(running_thread, "is_alive", lambda: False)())
        is_stale = bool(manual_refresh and (not is_alive or (time.monotonic() - started_at) > 90.0))
        if not is_stale:
            ui.leaderboard_status_var.set("Leaderboard is already loading in the background...")
            if hasattr(ui, "_start_small_loader"):
                ui._start_small_loader("leaderboard", "Leaderboard вже підвантажується...")
            return
        ui._leaderboard_refresh_running = False
        ui._leaderboard_refresh_thread = None
        if hasattr(ui, "_append_log"):
            ui._append_log("Leaderboard refresh state was stale; restarting manual refresh.")

    ui._leaderboard_refresh_running = True
    ui._leaderboard_refresh_started_at = time.monotonic()
    if hasattr(ui, "_start_small_loader"):
        ui._start_small_loader("leaderboard", "Оновлюю Leaderboard і backtest-метрики...")
    loading_bar = getattr(ui, "leaderboard_loading_bar", None)
    if loading_bar is not None:
        try:
            loading_bar.start(10)
        except Exception:
            pass
    ui.leaderboard_status_var.set("Refreshing leaderboard in background...")
    if hasattr(ui, "status_var"):
        ui.status_var.set("Leaderboard: оновлення запущено...")
    if manual_refresh and hasattr(ui, "_append_log"):
        ui._append_log("Leaderboard manual refresh started.")

    def worker() -> None:
        try:
            payload = load_leaderboard_payload_for_ui(ui, filters)
            payload["refresh_signature"] = refresh_signature
            payload["silent"] = bool(filters.get("silent", False))
            ui.event_queue.put({"type": "leaderboard_loaded", "payload": payload})
        except Exception as exc:
            ui.event_queue.put({"type": "leaderboard_error", "message": str(exc), "silent": bool(filters.get("silent", False))})

    thread = threading.Thread(target=worker, daemon=True, name="leaderboard-refresh")
    ui._leaderboard_refresh_thread = thread
    thread.start()


def schedule_leaderboard_refresh(ui: Any, *, silent: bool = True, delay_ms: int | None = None) -> None:
    if not hasattr(ui, "leaderboard_tree"):
        return
    delay_ms = ui._coalesced_background_delay_ms(delay_ms, "_background_refresh_interval_ms")
    existing_job = getattr(ui, "_leaderboard_refresh_job", None)
    if existing_job:
        try:
            ui.root.after_cancel(existing_job)
        except tk.TclError:
            pass
    ui._leaderboard_refresh_job = ui.root.after(
        delay_ms,
        lambda: run_scheduled_leaderboard_refresh(ui, silent=silent),
    )


def run_scheduled_leaderboard_refresh(ui: Any, *, silent: bool = True) -> None:
    ui._leaderboard_refresh_job = None
    refresh_leaderboard(ui, silent=silent, force=False)


def load_leaderboard_payload_for_ui(ui: Any, filters: dict[str, object]) -> dict[str, object]:
    return load_leaderboard_payload(
        summary_path=ui.leaderboard_summary_path,
        table_path=ui.leaderboard_csv_path,
        filters=filters,
        max_visible_rows=int(getattr(ui, "_leaderboard_max_visible_rows", 800) or 800),
        model_display_id=ui._leaderboard_model_display_id,
        variant_display_name=ui._display_stack_variant_name,
        blend_text=lambda row: ui._backtest_blend_text(row, fallback_for_mamba2=False),
    )


def handle_leaderboard_error(ui: Any, message: str, *, silent: bool = False) -> None:
    ui._leaderboard_refresh_running = False
    ui._leaderboard_refresh_thread = None
    ui._leaderboard_refresh_started_at = 0.0
    loading_bar = getattr(ui, "leaderboard_loading_bar", None)
    if loading_bar is not None:
        try:
            loading_bar.stop()
        except Exception:
            pass
    if hasattr(ui, "_stop_small_loader"):
        ui._stop_small_loader("leaderboard", "Leaderboard: помилка завантаження.")
    ui.leaderboard_status_var.set(f"Cannot load leaderboard CSV: {message}")
    ui._record_diagnostic(message, source="Leaderboard")
    if not silent:
        ui._append_log(f"Leaderboard load failed: {message}")
