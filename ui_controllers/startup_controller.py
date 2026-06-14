from __future__ import annotations

from pathlib import Path
import tkinter as tk
from typing import Any


class StartupController:
    """Startup timing, staged initialization callbacks, and app icon helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _mark_startup(self, phase: str, detail: str = "", **extra: object) -> None:
        timer = getattr(self, "_startup_timer", None)
        if timer is None:
            return
        try:
            timer.mark(phase, detail, **extra)
        except Exception:
            return

    def _apply_app_icon(self, window: tk.Misc) -> None:
        icon_path = Path(__file__).resolve().parent.parent / "assets" / "ai_quant_platform.ico"
        png_path = Path(__file__).resolve().parent.parent / "assets" / "ai_quant_platform.png"
        try:
            if icon_path.exists() and hasattr(window, "iconbitmap"):
                window.iconbitmap(default=str(icon_path))
        except Exception:
            pass
        try:
            if png_path.exists() and hasattr(window, "iconphoto"):
                image = tk.PhotoImage(file=str(png_path))
                self._app_icon_image = image
                if hasattr(self, "_logo_image_refs"):
                    self._logo_image_refs.append(image)
                window.iconphoto(True, image)
        except Exception:
            pass

    def _run_startup_phase_one(self) -> None:
        self._mark_startup("startup_phase_one_begin")
        self._refresh_preset_summary()
        self._refresh_training_summary()
        self._sync_session_settings_to_config()
        self.backtest_help_var.set("Довідка бектесту буде підвантажена при відкритті вкладки Backtest.")
        self.status_var.set("Робочий простір готовий. Базові елементи завантажені.")
        self._mark_startup("startup_phase_one_done")
        self._startup_timer.flush(status="phase_one_done")

    def _run_startup_phase_two(self) -> None:
        self._mark_startup("startup_phase_two_begin")
        self.symbol_model_status_var.set(
            "Model: статус моделі буде підвантажений при відкритті Training або Backtest"
        )
        self.training_model_info_var.set(
            "Деталі моделі будуть підвантажені, коли ти відкриєш Training або Backtest."
        )
        self.preset_benchmark_var.set(
            "Зведення preset benchmark буде підвантажене при відкритті Training."
        )
        self.status_var.set("Робочий простір готовий. Важкі каталоги завантажуються тільки за потреби.")
        self.root.after(1800, self._load_cached_symbol_catalog_if_available)
        self._mark_startup("startup_phase_two_done")
        self._startup_timer.flush(status="phase_two_done")

    def _run_startup_phase_three(self) -> None:
        self._mark_startup("startup_phase_three_begin")
        if self._live_restore_pending and self._has_saved_mt5_credentials():
            self.status_var.set("Saved MT5/live session found. Auto-connecting and preparing live restore...")
            self.root.after(3600, self._auto_connect_mt5)
        elif self._has_saved_mt5_credentials():
            self.status_var.set("Saved MT5 session found. Auto-connecting...")
            self.root.after(4200, self._auto_connect_mt5)
        else:
            self.status_var.set("Ready. Connect to MT5 or load symbols manually.")
        if self._is_mamba2_ssd_runtime_context():
            self._set_mamba2_bridge_status("Mamba-2 WSL bridge: ready on demand. It will auto-start before training/backtest/live.")
        elif bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False)) and bool(getattr(self.config, "wsl_mamba2_bridge_auto_start", False)):
            self._set_mamba2_bridge_status("Mamba-2 WSL bridge: auto-start is deferred until training/backtest/live.")
        if bool(getattr(self.config, "research_supervisor_enabled", True)) and bool(getattr(self.config, "research_supervisor_auto_on_startup", False)):
            self.root.after(12000, self._run_research_supervisor_cycle)
        # Keep startup light: cached symbols are loaded earlier, while a full MT5
        # catalog request stays manual through "Load symbols" to avoid UI stalls.
        self._mark_startup("startup_phase_three_done")
        self._startup_timer.finish(status="ready", detail="GUI startup callbacks completed.")
