from __future__ import annotations

import atexit
import calendar
import copy
from datetime import date, datetime
import gc
import json
import math
import os
import queue
import re
import subprocess
import threading
import time
import tkinter as tk
import traceback
import sys
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Iterable

import pandas as pd

from performance_score import calculate_backtest_score
from ui_table_schemas import (
    BACKTEST_COLUMNS,
    BACKTEST_COLUMN_WIDTHS,
    BACKTEST_DEFAULT_DESC_COLUMNS,
    BACKTEST_METRIC_COLUMNS,
    BACKTEST_NUMERIC_SORT_COLUMNS,
    LEADERBOARD_COLUMNS,
    LEADERBOARD_COLUMN_WIDTHS,
    LEADERBOARD_DEFAULT_DESC_COLUMNS,
    LEADERBOARD_NUMERIC_SORT_COLUMNS,
    LEADERBOARD_PERCENT_SORT_COLUMNS,
    TREE_HEADING_LABELS,
)
from ui_leaderboard_formatting import (
    format_compact_number,
    format_leaderboard_best,
    leaderboard_drawdown_amount,
    leaderboard_drawdown_fraction,
    leaderboard_float,
    leaderboard_is_missing,
    leaderboard_text,
    leaderboard_zero_filter_reason,
)
from ui_leaderboard_details import format_leaderboard_run_details
from ui_leaderboard_delete import (
    delete_leaderboard_backtests,
    is_deletable_leaderboard_backtest,
    leaderboard_delete_key,
    split_deletable_rows,
)
from ui_leaderboard_run_loader import build_leaderboard_run_restore_plan
from ui_leaderboard_hidden import (
    HIDDEN_LEADERBOARD_COLUMNS,
    HIDDEN_LEADERBOARD_COLUMN_WIDTHS,
    build_hidden_leaderboard_values,
)
from ui_leaderboard_panel import build_leaderboard_panel
from ui_leaderboard_renderer import apply_leaderboard_payload
from ui_leaderboard_controller import (
    handle_leaderboard_error,
    load_leaderboard_payload_for_ui,
    refresh_leaderboard,
    run_scheduled_leaderboard_refresh,
    schedule_leaderboard_refresh,
)
from ui_panels import BacktestPanel, LivePanel, TrainingPanel, WinrateFiltersPanel
from ui_controllers import BacktestController, ComputeDeviceController, DiagnosticsController, InfoController, LayerHelpController, LayersPanelController, LazyTabController, LeaderboardController, LiveController, MainLayoutController, Mt5Controller, ProcessStatusController, ResearchSupervisorController, ScalperController, SequenceRuntimeController, SessionStateController, SettingsScenarioController, StartupController, SymbolScannerController, TaskMonitorController, TrainingController, UiCommonController, UiStyleController, WidgetHelpersController, WindowController

try:
    from PIL import Image, ImageDraw, ImageFont, ImageTk
except Exception:  # pragma: no cover - Pillow is optional for the GUI loader.
    Image = ImageDraw = ImageFont = ImageTk = None  # type: ignore[assignment]

from config import save_config
from resource_profiles import get_resource_profile, log_max_lines
from feature_contract import feature_contract_summary
from features.feature_pipeline import LEGACY_FEATURE_COLUMNS, all_modular_feature_columns, available_feature_groups
from models.foundation.external_runtime_registry import external_runtime_choices
from model_compatibility import evaluate_model_compatibility
from runtime.quality_guard import (
    InlineJobRunner,
    JobRequest,
    LocalJobStore,
    RefreshGate,
    build_scenario_contract,
    read_mamba2_evidence,
    validate_scenario_contract,
)
from runtime.job_client import LocalJobClient
from runtime.job_worker import JobWorker
from runtime.diagnostics import DiagnosticsStore
from runtime.startup_timing import StartupTimer
from serving.mamba2_wsl.client import Mamba2BridgeClient, wsl_executable
from layer_presets import (
    apply_layer_preset,
    apply_stack_scenario,
    get_layer_presets,
    get_stack_scenarios,
    layer_preset_map,
    scenario_rating,
    stack_scenario_map,
)
from research.supervisor import TradingResearchSupervisor
from stack_aliases import (
    ADVANCED_STACK_FAMILIES,
    LEGACY_MAMBA_STYLE_FAMILY,
    LEGACY_MAMBA_STYLE_SETTINGS_KEY,
    MAMBA_STYLE_FAMILY,
    MAMBA_STYLE_SETTINGS_KEY,
    STACK_FAMILY_CHOICES,
    canonical_stack_family,
    is_mamba_style_family,
)
from training.experiment_leaderboard import ExperimentLeaderboard


TRAINING_QUALITY_PRESETS = ("fast", "standard", "full_quality", "top_replay")



class CircularProgressIndicator(tk.Canvas):
    """Lightweight website-style circular progress indicator for Tkinter."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        size: int = 36,
        thickness: int = 4,
        background: str = "#f4f7fb",
        track: str = "#d8e1ec",
        accent: str = "#1769e0",
        text: str = "#162334",
        show_percent: bool = True,
    ) -> None:
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=background,
            highlightthickness=0,
            bd=0,
            relief="flat",
        )
        self.size = int(size)
        self.thickness = int(thickness)
        self.track = track
        self.accent = accent
        self.text = text
        self.show_percent = show_percent
        self._job: str | None = None
        self._angle = 90
        self._percent = 0.0
        self._draw_determinate(0.0)

    def set_progress(self, percent: float) -> None:
        self.stop()
        self._percent = max(0.0, min(float(percent), 100.0))
        self._draw_determinate(self._percent)

    def start(self, interval_ms: int = 70) -> None:
        if self._job is not None:
            return
        self._spin(interval_ms)

    def stop(self) -> None:
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def reset(self) -> None:
        self.stop()
        self._percent = 0.0
        self._draw_determinate(0.0)

    def _bounds(self) -> tuple[int, int, int, int]:
        pad = max(3, self.thickness)
        return (pad, pad, self.size - pad, self.size - pad)

    def _draw_base(self) -> None:
        self.delete("all")
        self.create_oval(*self._bounds(), outline=self.track, width=self.thickness)

    def _draw_determinate(self, percent: float) -> None:
        self._draw_base()
        if percent > 0:
            self.create_arc(
                *self._bounds(),
                start=90,
                extent=-3.6 * percent,
                style="arc",
                outline=self.accent,
                width=self.thickness,
            )
        if self.show_percent:
            self.create_text(
                self.size / 2,
                self.size / 2,
                text=f"{int(round(percent))}",
                fill=self.text,
                font=("Segoe UI Semibold", max(7, self.size // 5)),
            )

    def _draw_indeterminate(self) -> None:
        self._draw_base()
        self.create_arc(
            *self._bounds(),
            start=self._angle,
            extent=-95,
            style="arc",
            outline=self.accent,
            width=self.thickness,
        )

    def _spin(self, interval_ms: int) -> None:
        self._angle = (self._angle - 18) % 360
        self._draw_indeterminate()
        self._job = self.after(interval_ms, lambda: self._spin(interval_ms))


class SpiralVortexLoader(tk.Canvas):
    """Minimal premium orbital loader for long-running jobs."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        size: int = 156,
        background: str = "#ffffff",
        accent: str = "#1769e0",
        secondary: str = "#0f9f6e",
        text: str = "#162334",
    ) -> None:
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=background,
            highlightthickness=0,
            bd=0,
            relief="flat",
        )
        self.size = int(size)
        self.background = background
        self.accent = accent
        self.secondary = secondary
        self.text = text
        self._photo: object | None = None
        self._job: str | None = None
        self._angle = 0.0
        self._percent = 0.0
        self._indeterminate = True
        self._draw()

    def start(self) -> None:
        if self._job is not None:
            return
        self._spin()

    def stop(self) -> None:
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def set_progress(self, percent: float, *, indeterminate: bool = False) -> None:
        self._percent = max(0.0, min(float(percent), 100.0))
        self._indeterminate = bool(indeterminate)
        self._draw()
        self.start()

    def _spin(self) -> None:
        self._angle = (self._angle + 10.0) % 360.0
        self._draw()
        self._job = self.after(55, self._spin)

    def _draw(self) -> None:
        self.delete("all")
        if Image is not None and ImageDraw is not None and ImageTk is not None:
            try:
                self._draw_antialiased()
                return
            except Exception:
                self.delete("all")

        center = self.size / 2
        pad = max(10, int(self.size * 0.08))
        bounds = (pad, pad, self.size - pad, self.size - pad)
        ring_width = max(5, self.size // 24)
        accent = "#1769e0"
        warm = "#ff9f62"
        green = "#91a86f"

        self.create_oval(*bounds, outline="#e7eef7", width=ring_width)
        if self._indeterminate:
            for offset, color, extent, width_scale in (
                (0, accent, 86, 1.0),
                (138, warm, 44, 0.74),
                (252, green, 34, 0.62),
            ):
                self.create_arc(
                    *bounds,
                    start=self._angle + offset,
                    extent=extent,
                    style="arc",
                    outline=color,
                    width=max(3, int(ring_width * width_scale)),
                )
        else:
            percent = max(0.0, min(self._percent, 100.0))
            self.create_arc(
                *bounds,
                start=90,
                extent=-3.6 * percent,
                style="arc",
                outline=accent,
                width=ring_width,
            )

        orbit_radius = (self.size - 2 * pad) / 2
        dot_angle = math.radians(self._angle - 90)
        dot_x = center + math.cos(dot_angle) * orbit_radius
        dot_y = center + math.sin(dot_angle) * orbit_radius
        dot_size = max(5, self.size // 24)
        self.create_oval(
            dot_x - dot_size,
            dot_y - dot_size,
            dot_x + dot_size,
            dot_y + dot_size,
            fill=accent,
            outline="#ffffff",
            width=2,
        )

        inner_glow = self.size * 0.22
        pulse = 0.5 + 0.5 * math.sin(math.radians(self._angle * 1.6))
        glow_color = "#f5f9ff" if pulse > 0.45 else "#f8fbff"
        self.create_oval(
            center - inner_glow,
            center - inner_glow,
            center + inner_glow,
            center + inner_glow,
            fill=glow_color,
            outline="",
        )

        label = "..." if self._indeterminate else f"{int(round(self._percent))}%"
        self.create_text(
            center,
            center,
            text=label,
            fill="#173a63",
            font=("Segoe UI Semibold", max(12, self.size // 8)),
        )

    def _draw_antialiased(self) -> None:
        scale = 4
        size = self.size * scale
        center = size / 2
        pad = max(10, int(self.size * 0.08)) * scale
        ring_width = max(5, self.size // 24) * scale
        bounds = (pad, pad, size - pad, size - pad)
        accent = "#1769e0"
        warm = "#ff9f62"
        green = "#91a86f"
        image = Image.new("RGBA", (size, size), self.background)
        draw = ImageDraw.Draw(image)

        draw.ellipse(bounds, outline="#e7eef7", width=ring_width)
        if self._indeterminate:
            for offset, color, extent, width_scale in (
                (0, accent, 86, 1.0),
                (138, warm, 44, 0.74),
                (252, green, 34, 0.62),
            ):
                draw.arc(
                    bounds,
                    start=self._angle + offset,
                    end=self._angle + offset + extent,
                    fill=color,
                    width=max(3 * scale, int(ring_width * width_scale)),
                )
        else:
            percent = max(0.0, min(self._percent, 100.0))
            draw.arc(bounds, start=-90, end=-90 + (3.6 * percent), fill=accent, width=ring_width)

        inner_glow = self.size * 0.22 * scale
        pulse = 0.5 + 0.5 * math.sin(math.radians(self._angle * 1.6))
        glow_color = "#f5f9ff" if pulse > 0.45 else "#f8fbff"
        draw.ellipse(
            (center - inner_glow, center - inner_glow, center + inner_glow, center + inner_glow),
            fill=glow_color,
        )

        orbit_radius = (size - 2 * pad) / 2
        dot_angle = math.radians(self._angle - 90)
        dot_x = center + math.cos(dot_angle) * orbit_radius
        dot_y = center + math.sin(dot_angle) * orbit_radius
        dot_size = max(5, self.size // 24) * scale
        draw.ellipse(
            (dot_x - dot_size, dot_y - dot_size, dot_x + dot_size, dot_y + dot_size),
            fill=accent,
            outline="#ffffff",
            width=max(2, scale * 2),
        )

        label = "..." if self._indeterminate else f"{int(round(self._percent))}%"
        font_size = max(12, self.size // 8) * scale
        try:
            font = ImageFont.truetype("segoeuib.ttf", font_size) if ImageFont is not None else None
        except Exception:
            font = ImageFont.load_default() if ImageFont is not None else None
        if font is not None:
            text_bbox = draw.textbbox((0, 0), label, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            draw.text(
                (center - text_width / 2, center - text_height / 2 - font_size * 0.05),
                label,
                fill="#173a63",
                font=font,
            )

        image = image.resize((self.size, self.size), Image.Resampling.LANCZOS)
        self._photo = ImageTk.PhotoImage(image)
        self.create_image(0, 0, image=self._photo, anchor="nw")


def _native_tk_toplevel_hwnd(window: tk.Misc) -> int:
    """Return the real Windows top-level HWND for Tk windows.

    Tk can expose a child/client HWND through winfo_id(); taskbar styles need
    to be applied to the native wrapper window instead.
    """
    if not sys.platform.startswith("win"):
        return 0
    try:
        import ctypes

        hwnd = int(window.winfo_id())
        parent = int(ctypes.windll.user32.GetParent(hwnd) or 0)
        return parent or hwnd
    except Exception:
        return 0


class DatePickerDialog:
    def __init__(self, parent: tk.Misc, title: str, initial_value: str, on_select: object) -> None:
        self.parent = parent
        self.on_select = on_select
        self.top = tk.Toplevel(parent)
        self.top.title(title)
        self.top.transient(parent)
        self._mark_as_tool_window()
        self.top.resizable(False, False)
        self.top.minsize(380, 340)
        self.top.configure(bg="#efe8dc")
        self.top.grab_set()

        initial_date = self._parse_date(initial_value) or date.today()
        self.current_year = initial_date.year
        self.current_month = initial_date.month
        self.month_var = tk.StringVar()

        container = ttk.Frame(self.top, style="Panel.TFrame", padding=14)
        container.pack(fill="both", expand=True)

        header = ttk.Frame(container, style="Panel.TFrame")
        header.pack(fill="x")
        ttk.Button(header, text="<", style="Neutral.TButton", command=lambda: self._shift_month(-1)).pack(side="left")
        ttk.Label(header, textvariable=self.month_var, style="SubHeading.TLabel").pack(side="left", padx=12)
        ttk.Button(header, text=">", style="Neutral.TButton", command=lambda: self._shift_month(1)).pack(side="left")

        self.calendar_frame = ttk.Frame(container, style="Card.TFrame", padding=10)
        self.calendar_frame.pack(fill="both", expand=True, pady=(10, 10))

        footer = ttk.Frame(container, style="Panel.TFrame")
        footer.pack(fill="x")
        ttk.Button(footer, text="Today", style="Neutral.TButton", command=self._select_today).pack(side="left")
        ttk.Button(footer, text="Clear", style="Neutral.TButton", command=self._clear).pack(side="left", padx=(8, 0))
        ttk.Button(footer, text="Cancel", style="Accent.TButton", command=self.top.destroy).pack(side="right")

        self._render_calendar()
        self.top.update_idletasks()
        self._center_on_parent()

    def _mark_as_tool_window(self) -> None:
        if not sys.platform.startswith("win"):
            return

        def apply_style() -> None:
            try:
                import ctypes
                import uuid
                from ctypes import wintypes

                hwnd = _native_tk_toplevel_hwnd(self.top)
                if not hwnd:
                    return
                gwl_exstyle = -20
                ws_ex_appwindow = 0x00040000
                ws_ex_toolwindow = 0x00000080
                ws_ex_noactivate = 0x08000000
                swp_nosize = 0x0001
                swp_nomove = 0x0002
                swp_nozorder = 0x0004
                swp_noactivate = 0x0010
                swp_framechanged = 0x0020
                get_window_long = ctypes.windll.user32.GetWindowLongW
                set_window_long = ctypes.windll.user32.SetWindowLongW
                set_window_pos = ctypes.windll.user32.SetWindowPos
                current = int(get_window_long(hwnd, gwl_exstyle))
                desired = (current | ws_ex_toolwindow | ws_ex_noactivate) & ~ws_ex_appwindow
                if desired != current:
                    set_window_long(hwnd, gwl_exstyle, desired)
                    set_window_pos(
                        hwnd,
                        0,
                        0,
                        0,
                        0,
                        0,
                        swp_nosize | swp_nomove | swp_nozorder | swp_noactivate | swp_framechanged,
                    )
            except Exception:
                pass

        try:
            self.top.after(80, apply_style)
        except tk.TclError:
            pass

    def _parse_date(self, value: str) -> date | None:
        raw = value.strip()
        if not raw:
            return None
        try:
            return date.fromisoformat(raw)
        except ValueError:
            return None

    def _center_on_parent(self) -> None:
        parent_x = self.parent.winfo_rootx()
        parent_y = self.parent.winfo_rooty()
        parent_w = self.parent.winfo_width()
        parent_h = self.parent.winfo_height()
        width = self.top.winfo_width()
        height = self.top.winfo_height()
        pos_x = parent_x + max((parent_w - width) // 2, 20)
        pos_y = parent_y + max((parent_h - height) // 2, 20)
        self.top.geometry(f"+{pos_x}+{pos_y}")

    def _shift_month(self, delta: int) -> None:
        month = self.current_month + delta
        year = self.current_year
        if month < 1:
            month = 12
            year -= 1
        elif month > 12:
            month = 1
            year += 1
        self.current_year = year
        self.current_month = month
        self._render_calendar()

    def _render_calendar(self) -> None:
        for child in self.calendar_frame.winfo_children():
            child.destroy()

        self.month_var.set(f"{calendar.month_name[self.current_month]} {self.current_year}")
        weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for column, weekday in enumerate(weekdays):
            ttk.Label(self.calendar_frame, text=weekday, style="CardTitle.TLabel").grid(row=0, column=column, padx=2, pady=(0, 6))

        month_calendar = calendar.Calendar(firstweekday=0).monthdayscalendar(self.current_year, self.current_month)
        for row_index, week in enumerate(month_calendar, start=1):
            for col_index, day_number in enumerate(week):
                if day_number == 0:
                    ttk.Label(self.calendar_frame, text=" ", style="Body.TLabel").grid(row=row_index, column=col_index, padx=2, pady=2)
                    continue
                day_value = date(self.current_year, self.current_month, day_number)
                button = ttk.Button(
                    self.calendar_frame,
                    text=str(day_number),
                    style="Neutral.TButton",
                    width=4,
                    command=lambda value=day_value: self._select(value),
                )
                button.grid(row=row_index, column=col_index, padx=2, pady=2, sticky="nsew")

    def _select(self, selected_date: date) -> None:
        self.on_select(selected_date.isoformat())
        self.top.destroy()

    def _select_today(self) -> None:
        self._select(date.today())

    def _clear(self) -> None:
        self.on_select("")
        self.top.destroy()


class TradingCLI:
    def choose_symbols(self, available: Iterable[str], default: list[str]) -> list[str]:
        shortlist = list(available)
        print("\nAvailable symbols sample:", ", ".join(shortlist[:25]))
        raw = input(f"Symbols [{', '.join(default)}]: ").strip()
        if not raw:
            return default
        return [symbol.strip() for symbol in raw.split(",") if symbol.strip()]

    def choose_timeframe(self, default: str) -> str:
        raw = input(f"Timeframe [{default}] (M1/M2/M3/M4/M5/M6/M10/M12/M15/M20/M30/H1/H2/H3/H4/H6/H8/H12/D1/W1/MN1): ").strip().upper()
        return raw or default

    def choose_mode(self) -> str:
        raw = input("Mode [live/backtest] (default backtest): ").strip().lower()
        return raw or "backtest"

    def print_signal(self, decision: object) -> None:
        print(
            f"{decision.timestamp} | {decision.symbol} | {decision.action} | "
            f"strategy={decision.strategy_name} regime={decision.market_regime} "
            f"ml_prob={decision.ml_probability:.3f} atr={decision.atr:.5f}"
        )

    def print_positions(self, positions: list[dict[str, object]]) -> None:
        if not positions:
            print("Open positions: none")
            return
        print("Open positions:")
        for position in positions:
            print(
                f"  ticket={position['ticket']} {position['symbol']} {position['side']} "
                f"vol={position['volume']} pnl={position['profit']:.2f} "
                f"sl={position['sl']:.5f} tp={position['tp']:.5f}"
            )

    def print_actions(self, actions: list[object]) -> None:
        if not actions:
            return
        for action in actions:
            print(
                f"  {action.action}: success={action.success} msg={action.message} "
                f"price={action.price:.5f} vol={action.volume}"
            )

    def print_backtest(self, stats: dict[str, float], walk_forward_metrics: list[dict[str, float]]) -> None:
        print("\nBacktest stats:")
        for key, value in stats.items():
            print(f"  {key}: {value}")
        if walk_forward_metrics:
            print("Walk-forward metrics:")
            for metric in walk_forward_metrics:
                print(
                    f"  split={int(metric['split'])} accuracy={metric['accuracy']:.3f} "
                    f"samples={int(metric['samples'])}"
                )


class TradingGUI:
    _CONTROLLER_METHOD_MAP: dict[str, str] = {
        "_add_auto_backtest_step": "backtest_controller",
        "_add_auto_backtest_step_from_dialog": "backtest_controller",
        "_ai_exit_preset_choices": "settings_scenario_controller",
        "_ai_exit_presets": "settings_scenario_controller",
        "_append_log": "common_controller",
        "_apply_cycle": "common_controller",
        "_build_training_setup_label": "layer_help_controller",
        "_format_layer_help_text": "layer_help_controller",
        "_layer_help_catalog": "layer_help_controller",
        "_layer_help_texts": "layer_help_controller",
        "_active_feature_columns": "layers_panel_controller",
        "_apply_gann_block_state": "layers_panel_controller",
        "_build_layer_card": "layers_panel_controller",
        "_build_layers_panel": "layers_panel_controller",
        "_current_ai_layer_status_lines": "layers_panel_controller",
        "_initialize_feature_selection_vars": "layers_panel_controller",
        "_on_feature_group_toggle": "layers_panel_controller",
        "_on_feature_toggle_change": "layers_panel_controller",
        "_open_feature_selector": "layers_panel_controller",
        "_refresh_feature_summary": "layers_panel_controller",
        "_refresh_layer_summary": "layers_panel_controller",
        "_reset_feature_selection": "layers_panel_controller",
        "_acquire_single_instance_lock": "window_controller",
        "_append_mt5_log": "mt5_controller",
        "_auto_connect_mt5": "mt5_controller",
        "_build_mt5_panel": "mt5_controller",
        "_disconnect_mt5": "mt5_controller",
        "_has_saved_mt5_credentials": "mt5_controller",
        "_run_mt5_connection": "mt5_controller",
        "_save_mt5_credentials": "mt5_controller",
        "_set_mt5_runtime_state": "mt5_controller",
        "_mark_auxiliary_window": "window_controller",
        "_mark_tk_service_windows_as_auxiliary": "window_controller",
        "_maximize_root_window": "window_controller",
        "_raise_auxiliary_window": "window_controller",
        "_release_single_instance_lock": "window_controller",
        "_schedule_root_maximize": "window_controller",
        "_schedule_taskbar_auxiliary_sweep": "window_controller",
        "_set_main_window_taskbar_style": "window_controller",
        "_set_windows_app_id": "window_controller",
        "_set_root_to_work_area_geometry": "window_controller",
        "_detect_work_area_geometry": "window_controller",
        "_focus_main_tab": "window_controller",
        "_on_root_resized": "window_controller",
        "_finalize_responsive_layout": "window_controller",
        "_refresh_responsive_layout": "window_controller",
        "_preferred_sidebar_width": "window_controller",
        "_show_layer_help": "layer_help_controller",
        "_show_training_setup_help": "layer_help_controller",
        "_training_setup_help_texts": "layer_help_controller",
        "_append_text_line": "common_controller",
        "_append_training_log": "common_controller",
        "_append_training_monitor_log": "training_controller",
        "_apply_ai_exit_preset": "settings_scenario_controller",
        "_apply_auto_backtest_step_runtime_settings": "backtest_controller",
        "_apply_auto_trainer_safe_runtime": "training_controller",
        "_apply_backtest": "backtest_controller",
        "_apply_control_center_preset": "settings_scenario_controller",
        "_apply_gann_backtest": "backtest_controller",
        "_apply_hud_rows": "live_controller",
        "_apply_layer_additions_to_config": "training_controller",
        "_apply_layer_toggles_from_model_record": "training_controller",
        "_apply_leaderboard_config_snapshot": "leaderboard_controller",
        "_apply_leaderboard_payload": "leaderboard_controller",
        "_apply_leaderboard_run_payload": "leaderboard_controller",
        "_apply_mamba2_bridge_health_event": "task_monitor_controller",
        "_apply_model_health_rows": "live_controller",
        "_apply_model_record_layer_toggles_to_config": "settings_scenario_controller",
        "_apply_mt5_backtest": "backtest_controller",
        "_apply_mt5_disconnected": "live_controller",
        "_apply_mt5_snapshot": "live_controller",
        "_apply_night_batch_preset": "settings_scenario_controller",
        "_apply_night_batch_settings": "settings_scenario_controller",
        "_apply_night_queue_status": "training_controller",
        "_apply_night_training_layers": "training_controller",
        "_apply_scalper_scenario": "settings_scenario_controller",
        "_apply_scanner_group_filter": "symbol_scanner_controller",
        "_apply_scenario_from_help": "settings_scenario_controller",
        "_apply_scenario_key": "settings_scenario_controller",
        "_apply_selected_preset": "settings_scenario_controller",
        "_apply_selected_scenario": "settings_scenario_controller",
        "_apply_symbol_catalog": "symbol_scanner_controller",
        "_apply_symbol_catalog_chunk": "symbol_scanner_controller",
        "_apply_symbol_stack_selection": "symbol_scanner_controller",
        "_apply_trained_model_details_error": "training_controller",
        "_apply_trained_model_details_result": "training_controller",
        "_apply_trained_models_catalog_records": "training_controller",
        "_apply_trained_models_tree_sort": "training_controller",
        "_apply_training_epoch_event": "training_controller",
        "_apply_training_stage_event": "training_controller",
        "_apply_train_stack_result": "training_controller",
        "_available_night_batch_rows": "training_controller",
        "_build_night_trainer_panel": "training_controller",
        "_initialize_night_trainer_vars": "training_controller",
        "_night_layer_options": "training_controller",
        "_night_training_batch_labels": "training_controller",
        "_night_training_batches": "training_controller",
        "_on_night_queue_setting_change": "training_controller",
        "_refresh_night_queue_global_summary": "training_controller",
        "_apply_trend_scan_result": "symbol_scanner_controller",
        "_auto_load_symbols_if_empty": "symbol_scanner_controller",
        "_auto_open_training_monitor_for_active_training": "training_controller",
        "_backtest_blend_text": "backtest_controller",
        "_backtest_metric_text": "backtest_controller",
        "_backtest_payload_to_leaderboard_row": "leaderboard_controller",
        "_backtest_sharpe_status": "backtest_controller",
        "_backtest_sharpe_tag": "backtest_controller",
        "_backtest_sharpe_text": "backtest_controller",
        "_bind_all_entry_widgets": "common_controller",
        "_bind_entry_actions": "common_controller",
        "_bind_text_actions": "common_controller",
        "_build_leaderboard_panel": "leaderboard_controller",
        "_build_scanner_panel": "symbol_scanner_controller",
        "_build_task_monitor_panel": "task_monitor_controller",
        "_cancel_selected_queued_task": "task_monitor_controller",
        "_clear_symbol_selection": "symbol_scanner_controller",
        "_close_auto_backtest_dialog": "backtest_controller",
        "_close_training_monitor_window": "training_controller",
        "_collect_night_training_queue": "training_controller",
        "_compact_mamba2_bridge_health_text": "task_monitor_controller",
        "_completed_auto_trainer_scenarios": "training_controller",
        "_configure_leaderboard_tree_sorting": "leaderboard_controller",
        "_configure_scanner_tree_sorting": "symbol_scanner_controller",
        "_configure_scenario_ranking_text_widget": "settings_scenario_controller",
        "_configure_trained_models_tree_sorting": "training_controller",
        "_control_center_presets": "settings_scenario_controller",
        "_control_preset_choices": "settings_scenario_controller",
        "_copy_copyable_widget": "common_controller",
        "_copy_last_copyable_text": "common_controller",
        "_copy_last_training_manifest_path": "training_controller",
        "_copy_plain_text": "common_controller",
        "_copy_selected_task_log_path": "task_monitor_controller",
        "_copy_text_widget": "common_controller",
        "_current_trained_model_identity": "training_controller",
        "_current_trained_model_tree_item_id": "training_controller",
        "_delete_selected_auto_backtest_steps": "backtest_controller",
        "_delete_selected_leaderboard_backtests": "leaderboard_controller",
        "_delete_selected_leaderboard_backtests_event": "leaderboard_controller",
        "_delete_selected_model_version": "training_controller",
        "_enable_global_copyable_text": "common_controller",
        "_enable_mamba2_ssd_runtime_settings": "settings_scenario_controller",
        "_enable_mamba3_runtime_settings": "settings_scenario_controller",
        "_export_selected_trained_model_bundle": "training_controller",
        "_extract_director_snapshot": "live_controller",
        "_extract_manifest_path_from_task_log": "task_monitor_controller",
        "_finalize_night_manifest_training_summary": "training_controller",
        "_finalize_training_monitor_stage_rows": "training_controller",
        "_focus_trained_model_record": "training_controller",
        "_force_stop_night_training": "training_controller",
        "_format_decision_diagnostics": "leaderboard_controller",
        "_format_eta_seconds": "training_controller",
        "_format_leaderboard_best": "leaderboard_controller",
        "_format_trained_model_details": "training_controller",
        "_handle_event": "common_controller",
        "_handle_leaderboard_error": "leaderboard_controller",
        "_handle_trained_models_error": "training_controller",
        "_import_model_bundle": "training_controller",
        "_is_current_top_model_candidate": "training_controller",
        "_is_current_trained_model_record": "training_controller",
        "_is_deletable_leaderboard_backtest": "leaderboard_controller",
        "_is_worker_busy": "common_controller",
        "_job_store_root": "task_monitor_controller",
        "_latest_auto_trainer_source_manifest_path": "training_controller",
        "_latest_training_source_manifest_path": "training_controller",
        "_launch_worker": "common_controller",
        "_leaderboard_config_snapshot": "leaderboard_controller",
        "_leaderboard_delete_key": "leaderboard_controller",
        "_leaderboard_drawdown_amount": "leaderboard_controller",
        "_leaderboard_drawdown_fraction": "leaderboard_controller",
        "_leaderboard_float": "leaderboard_controller",
        "_leaderboard_heading_text": "leaderboard_controller",
        "_leaderboard_is_missing": "leaderboard_controller",
        "_leaderboard_manifest_blocks": "leaderboard_controller",
        "_leaderboard_manifest_payload": "leaderboard_controller",
        "_leaderboard_model_display_id": "leaderboard_controller",
        "_leaderboard_model_status_snapshot": "leaderboard_controller",
        "_leaderboard_monthly_profit_label": "leaderboard_controller",
        "_leaderboard_monthly_profit_score": "leaderboard_controller",
        "_leaderboard_monthly_return": "leaderboard_controller",
        "_leaderboard_percent_text": "leaderboard_controller",
        "_leaderboard_run_details_text": "leaderboard_controller",
        "_leaderboard_signal_summary": "leaderboard_controller",
        "_leaderboard_sort_key": "leaderboard_controller",
        "_leaderboard_test_months": "leaderboard_controller",
        "_leaderboard_text": "leaderboard_controller",
        "_leaderboard_zero_filter_reason": "leaderboard_controller",
        "_load_backtest_history_rows": "leaderboard_controller",
        "_load_cached_symbol_catalog_if_available": "symbol_scanner_controller",
        "_load_full_trained_model_status": "training_controller",
        "_load_latest_preset_benchmark_summary": "settings_scenario_controller",
        "_load_leaderboard_payload": "leaderboard_controller",
        "_load_selected_auto_backtest_step_to_form": "backtest_controller",
        "_load_symbols": "symbol_scanner_controller",
        "_local_job_status_counts": "task_monitor_controller",
        "_mamba2_bridge_health_expected": "task_monitor_controller",
        "_mamba2_bridge_health_payload": "task_monitor_controller",
        "_manifest_path_from_trained_model_status": "training_controller",
        "_maybe_auto_recover_training_after_crash": "training_controller",
        "_maybe_restore_live_session_after_connect": "live_controller",
        "_model_status_needs_resume_or_repair": "training_controller",
        "_next_backtest_run_id": "backtest_controller",
        "_next_training_run_id": "common_controller",
        "_night_queue_mamba2_context": "training_controller",
        "_night_training_batch_settings": "settings_scenario_controller",
        "_normalize_startup_scenario_master": "settings_scenario_controller",
        "_normalize_training_quality_preset": "settings_scenario_controller",
        "_on_close": "common_controller",
        "_on_layer_toggle_change": "settings_scenario_controller",
        "_on_scenario_group_selected": "settings_scenario_controller",
        "_on_scenario_rating_click": "settings_scenario_controller",
        "_on_scenario_rating_motion": "settings_scenario_controller",
        "_on_scenario_selected": "settings_scenario_controller",
        "_on_symbol_tree_double_click": "symbol_scanner_controller",
        "_on_symbol_tree_select": "symbol_scanner_controller",
        "_on_trained_model_tree_select": "training_controller",
        "_open_auto_backtest_dialog": "backtest_controller",
        "_open_backtest_details_text_window": "leaderboard_controller",
        "_open_local_path": "common_controller",
        "_open_selectable_text_popup": "common_controller",
        "_open_selected_task_log": "task_monitor_controller",
        "_open_selected_trained_model_report": "training_controller",
        "_open_selected_trained_model_status": "training_controller",
        "_open_training_monitor_window": "training_controller",
        "_persist_selected_symbols_quietly": "symbol_scanner_controller",
        "_persist_session_settings": "settings_scenario_controller",
        "_build_styles": "style_controller",
        "_build_heavy_loader_overlay": "style_controller",
        "_build_layout": "main_layout_controller",
        "_build_dashboard_controls_tab": "main_layout_controller",
        "_build_dashboard_controls_tab_legacy": "main_layout_controller",
        "_build_training_panel": "main_layout_controller",
        "_build_training_panel_legacy": "main_layout_controller",
        "_mark_startup": "startup_controller",
        "_apply_app_icon": "startup_controller",
        "_run_startup_phase_one": "startup_controller",
        "_run_startup_phase_two": "startup_controller",
        "_run_startup_phase_three": "startup_controller",
        "_register_lazy_main_tab": "lazy_tab_controller",
        "_ensure_main_tab_built": "lazy_tab_controller",
        "_build_lazy_main_tab_now": "lazy_tab_controller",
        "_schedule_lazy_tab_refresh": "lazy_tab_controller",
        "_lazy_tab_loader_message": "lazy_tab_controller",
        "_set_tab_loader": "lazy_tab_controller",
        "_start_small_loader": "lazy_tab_controller",
        "_stop_small_loader": "lazy_tab_controller",
        "_trained_models_source_signature": "lazy_tab_controller",
        "_leaderboard_source_mtime": "lazy_tab_controller",
        "_leaderboard_filter_signature": "lazy_tab_controller",
        "_canonical_main_tab_name": "lazy_tab_controller",
        "_run_lazy_tab_refresh": "lazy_tab_controller",
        "_on_main_tab_changed": "lazy_tab_controller",
        "_handle_main_tab_changed": "lazy_tab_controller",
        "_refresh_trained_models_catalog_if_visible": "training_controller",
        "_component_status_summary": "training_controller",
        "_is_advanced_stack_family": "training_controller",
        "_display_stack_family_name": "training_controller",
        "_play_training_finished_sound": "training_controller",
        "_normalize_device_choice": "compute_device_controller",
        "_preferred_compute_device": "compute_device_controller",
        "_on_compute_device_var_changed": "compute_device_controller",
        "_on_training_device_var_changed": "compute_device_controller",
        "_ensure_cuda_status_probe": "compute_device_controller",
        "_refresh_compute_device_status": "compute_device_controller",
        "_bind_dynamic_hints": "session_state_controller",
        "_build_card": "widget_helpers_controller",
        "_build_compact_card": "widget_helpers_controller",
        "_build_logo_mark": "widget_helpers_controller",
        "_build_date_field": "widget_helpers_controller",
        "_build_tree": "widget_helpers_controller",
        "_build_health_snapshot_card": "widget_helpers_controller",
        "_format_last_training_snapshot": "widget_helpers_controller",
        "_refresh_health_snapshot": "widget_helpers_controller",
        "_tree_heading_label": "widget_helpers_controller",
        "_parse_tree_number": "widget_helpers_controller",
        "_build_scrollable_panel": "widget_helpers_controller",
        "_with_icon": "widget_helpers_controller",
        "_format_compact_number": "widget_helpers_controller",
        "_open_date_picker": "widget_helpers_controller",
        "_set_text_var_if_present": "widget_helpers_controller",
        "_reset_progress": "process_status_controller",
        "_progress_runtime_text": "process_status_controller",
        "_heavy_loader_modes": "process_status_controller",
        "_should_show_heavy_loader": "process_status_controller",
        "_update_heavy_loader": "process_status_controller",
        "_hide_heavy_loader": "process_status_controller",
        "_human_process_title": "process_status_controller",
        "_format_worker_elapsed": "process_status_controller",
        "_run_last_process_again": "process_status_controller",
        "_stop_active_process": "process_status_controller",
        "_active_training_component_labels": "process_status_controller",
        "_refresh_training_summary": "process_status_controller",
        "_manual_refresh_training_workspace": "process_status_controller",
        "_schedule_light_status_refresh": "process_status_controller",
        "_run_light_status_refresh": "process_status_controller",
        "_canonical_stack_variant_key": "sequence_runtime_controller",
        "_display_stack_variant_name": "sequence_runtime_controller",
        "_refresh_stack_badges": "sequence_runtime_controller",
        "_refresh_mamba2_blend_applied_label": "sequence_runtime_controller",
        "_refresh_mamba3_blend_applied_label": "sequence_runtime_controller",
        "_is_mamba2_ssd_runtime_context": "sequence_runtime_controller",
        "_is_mamba3_runtime_context": "sequence_runtime_controller",
        "_auto_prepare_mamba3_runtime": "sequence_runtime_controller",
        "_auto_prepare_mamba2_ssd_runtime": "sequence_runtime_controller",
        "_auto_prepare_selected_sequence_runtime": "sequence_runtime_controller",
        "_finish_mamba2_auto_prepare": "sequence_runtime_controller",
        "_parse_mamba2_blend_weight_entry": "sequence_runtime_controller",
        "_parse_mamba3_blend_weight_entry": "sequence_runtime_controller",
        "_apply_mamba2_blend_weight": "sequence_runtime_controller",
        "_apply_mamba3_blend_weight": "sequence_runtime_controller",
        "_browse_external_model_env_root": "sequence_runtime_controller",
        "_mamba2_bridge_client": "sequence_runtime_controller",
        "_safe_bridge_cleanup_log": "sequence_runtime_controller",
        "_shutdown_mamba2_bridge_on_exit": "sequence_runtime_controller",
        "_kill_mamba2_bridge_processes_on_exit": "sequence_runtime_controller",
        "_ensure_mamba2_bridge_exit_watchdog": "sequence_runtime_controller",
        "_set_mamba2_bridge_status": "sequence_runtime_controller",
        "_run_mamba2_bridge_task": "sequence_runtime_controller",
        "_handle_mamba2_bridge_result": "sequence_runtime_controller",
        "_probe_mamba2_bridge": "sequence_runtime_controller",
        "_start_mamba2_bridge": "sequence_runtime_controller",
        "_one_click_launch_mamba2_bridge": "sequence_runtime_controller",
        "_stop_mamba2_bridge": "sequence_runtime_controller",
        "_smoke_predict_mamba2_bridge": "sequence_runtime_controller",
        "_startup_launch_command": "sequence_runtime_controller",
        "_ui_session_variable_names": "session_state_controller",
        "_collect_ui_session_state": "session_state_controller",
        "_startup_safe_tab_name": "session_state_controller",
        "_persist_ui_session_state": "session_state_controller",
        "_config_is_newer_than_ui_session_state": "session_state_controller",
        "_config_protected_session_variable_names": "session_state_controller",
        "_restore_ui_session_state": "session_state_controller",
        "_apply_restored_layout_state": "session_state_controller",
        "_restore_main_tab_after_startup": "session_state_controller",
        "_on_restored_main_tab_ready": "session_state_controller",
        "_coalesced_background_delay_ms": "session_state_controller",
        "_schedule_session_autosave": "session_state_controller",
        "_perform_session_autosave": "session_state_controller",
        "_on_hint_change": "session_state_controller",
        "_on_session_setting_change": "session_state_controller",
        "_play_backtest_finished_sound": "leaderboard_controller",
        "_poll_events": "common_controller",
        "_prepare_auto_trainer_queue_items": "training_controller",
        "_prepare_mamba2_bridge_for_night_worker": "training_controller",
        "_prepare_trained_model_record_for_training": "training_controller",
        "_process_local_job_queue_once": "backtest_controller",
        "_process_local_job_queue_until_idle": "backtest_controller",
        "_queue_and_run_resume_training_job": "training_controller",
        "_queue_night_training_steps": "training_controller",
        "_queue_python_backtest": "backtest_controller",
        "_queue_resume_training_job": "training_controller",
        "_raise_training_monitor_window": "training_controller",
        "_read_job_summary": "task_monitor_controller",
        "_refresh_auto_backtest_tree": "backtest_controller",
        "_refresh_leaderboard": "leaderboard_controller",
        "_refresh_live_automation_status": "live_controller",
        "_refresh_mamba2_bridge_health_async": "task_monitor_controller",
        "_refresh_positions": "live_controller",
        "_refresh_preset_summary": "settings_scenario_controller",
        "_refresh_queue_status_badge": "task_monitor_controller",
        "_refresh_scenario_contract_report": "settings_scenario_controller",
        "_refresh_scenario_rating_window": "settings_scenario_controller",
        "_refresh_symbol_model_status": "symbol_scanner_controller",
        "_refresh_task_monitor": "task_monitor_controller",
        "_refresh_trained_models_catalog": "training_controller",
        "_release_auto_trainer_memory": "training_controller",
        "_remember_copyable_widget": "common_controller",
        "_render_scenario_ranking_text": "settings_scenario_controller",
        "_render_scenario_ranking_text_if_needed": "settings_scenario_controller",
        "_repair_failed_components": "training_controller",
        "_reset_night_queue_tree": "training_controller",
        "_reset_training_monitor_state": "training_controller",
        "_resolved_training_resume_manifest_path": "training_controller",
        "_restore_leaderboard_model_version": "leaderboard_controller",
        "_resume_failed_night_training_queue": "training_controller",
        "_resume_or_repair_selected_trained_model": "training_controller",
        "_resume_selected_task": "task_monitor_controller",
        "_resume_training_from_last_checkpoint": "training_controller",
        "_retag_current_top_model_row": "training_controller",
        "_retag_current_trained_model_row": "training_controller",
        "_run_backtest": "backtest_controller",
        "_run_backtest_primary": "backtest_controller",
        "_run_dual_backtest": "backtest_controller",
        "_build_diagnostics_panel": "diagnostics_controller",
        "_build_model_health_snapshot_panel": "diagnostics_controller",
        "_classify_diagnostic_message": "diagnostics_controller",
        "_clear_diagnostics": "diagnostics_controller",
        "_copy_selected_diagnostic": "diagnostics_controller",
        "_load_recent_diagnostics_from_store": "diagnostics_controller",
        "_persist_diagnostic_record": "diagnostics_controller",
        "_record_diagnostic": "diagnostics_controller",
        "_refresh_diagnostics_tree": "diagnostics_controller",
        "_build_research_supervisor_panel": "research_supervisor_controller",
        "_create_research_supervisor_codex_request": "research_supervisor_controller",
        "_finish_research_supervisor_cycle": "research_supervisor_controller",
        "_open_research_supervisor_autoscientist_cycle": "research_supervisor_controller",
        "_open_research_supervisor_brief": "research_supervisor_controller",
        "_open_research_supervisor_codex_request": "research_supervisor_controller",
        "_open_research_supervisor_codex_response": "research_supervisor_controller",
        "_open_research_supervisor_context": "research_supervisor_controller",
        "_open_research_supervisor_folder": "research_supervisor_controller",
        "_open_research_supervisor_improvement_proposals": "research_supervisor_controller",
        "_open_research_supervisor_learning_journal": "research_supervisor_controller",
        "_open_research_supervisor_next_actions": "research_supervisor_controller",
        "_refresh_research_supervisor_preview": "research_supervisor_controller",
        "_research_supervisor_dir": "research_supervisor_controller",
        "_run_research_supervisor_cycle": "research_supervisor_controller",
        "_save_research_supervisor_settings": "research_supervisor_controller",
        "_show_system_snapshot_dialog": "diagnostics_controller",
        "_status_message_is_diagnostic": "diagnostics_controller",
        "_build_scalper_panel": "scalper_controller",
        "_on_scalper_toggle": "scalper_controller",
        "_refresh_scalper_status": "scalper_controller",
        "_run_gann_backtest": "backtest_controller",
        "_run_mt5_backtest": "backtest_controller",
        "_run_preset_benchmarks": "settings_scenario_controller",
        "_run_scheduled_leaderboard_refresh": "leaderboard_controller",
        "_run_scheduled_mamba2_bridge_health_refresh": "task_monitor_controller",
        "_run_scheduled_queue_status_badge_refresh": "task_monitor_controller",
        "_run_scheduled_task_monitor_refresh": "task_monitor_controller",
        "_run_selected_task_again": "task_monitor_controller",
        "_run_trend_scan": "backtest_controller",
        "_save_control_center_settings": "settings_scenario_controller",
        "_save_feature_settings": "settings_scenario_controller",
        "_save_layer_settings": "settings_scenario_controller",
        "_save_scalper_settings": "settings_scenario_controller",
        "_save_training_settings": "settings_scenario_controller",
        "_scanner_heading_text": "symbol_scanner_controller",
        "_scanner_sort_key": "symbol_scanner_controller",
        "_scenario_combo_values": "settings_scenario_controller",
        "_scenario_compact_description": "settings_scenario_controller",
        "_scenario_compare_rows": "settings_scenario_controller",
        "_scenario_comparison_copy_text": "settings_scenario_controller",
        "_scenario_description_text": "settings_scenario_controller",
        "_scenario_detail_overrides": "settings_scenario_controller",
        "_scenario_detail_text": "settings_scenario_controller",
        "_scenario_group": "settings_scenario_controller",
        "_scenario_group_explanation": "settings_scenario_controller",
        "_scenario_key_at_text_index": "settings_scenario_controller",
        "_scenario_layer_labels": "settings_scenario_controller",
        "_scenario_ranking_lines": "settings_scenario_controller",
        "_scenario_score_tag": "settings_scenario_controller",
        "_schedule_leaderboard_refresh": "leaderboard_controller",
        "_schedule_mamba2_bridge_health_refresh": "task_monitor_controller",
        "_schedule_queue_status_badge_refresh": "task_monitor_controller",
        "_schedule_task_monitor_refresh": "task_monitor_controller",
        "_schedule_trained_model_details_update": "training_controller",
        "_select_all_entry": "common_controller",
        "_select_all_visible_leaderboard_rows": "leaderboard_controller",
        "_select_group": "symbol_scanner_controller",
        "_selected_ai_exit_preset_key": "settings_scenario_controller",
        "_selected_backtest_details_text": "leaderboard_controller",
        "_selected_control_preset_key": "settings_scenario_controller",
        "_selected_leaderboard_payload": "leaderboard_controller",
        "_selected_leaderboard_payloads": "leaderboard_controller",
        "_selected_symbols": "symbol_scanner_controller",
        "_selected_symbols_from_tree": "symbol_scanner_controller",
        "_selected_task_best_log_path": "task_monitor_controller",
        "_selected_task_monitor_row": "task_monitor_controller",
        "_selected_trained_model_record": "training_controller",
        "_selected_training_quality_preset": "settings_scenario_controller",
        "_session_timestamp": "backtest_controller",
        "_set_config_layer_enabled": "training_controller",
        "_set_config_layer_toggle": "settings_scenario_controller",
        "_set_mamba2_bridge_health_text": "task_monitor_controller",
        "_set_process_state": "common_controller",
        "_set_progress": "common_controller",
        "_set_trained_model_details_text": "training_controller",
        "_show_backtest_details": "leaderboard_controller",
        "_show_backtest_history_dialog": "leaderboard_controller",
        "_show_copyable_widget_context_menu": "common_controller",
        "_show_entry_context_menu": "common_controller",
        "_show_hidden_zero_leaderboard_runs": "leaderboard_controller",
        "_build_info_menus_tab": "info_controller",
        "_build_info_question_item": "info_controller",
        "_build_info_questions_tab": "info_controller",
        "_build_info_section_tab": "info_controller",
        "_build_root_menu": "info_controller",
        "_format_info_nav_title": "info_controller",
        "_load_guide_sections": "info_controller",
        "_load_guide_text": "info_controller",
        "_open_guide_file": "info_controller",
        "_set_info_section": "info_controller",
        "_show_info": "info_controller",
        "_show_scenario_comparison_dialog": "settings_scenario_controller",
        "_show_scenario_help": "settings_scenario_controller",
        "_show_scenario_rating_window": "settings_scenario_controller",
        "_show_selected_leaderboard_details": "leaderboard_controller",
        "_show_selected_trained_model_details": "training_controller",
        "_show_text_context_menu": "common_controller",
        "_show_training_data_snapshot_ready": "training_controller",
        "_sort_leaderboard_tree_by": "leaderboard_controller",
        "_sort_scanner_tree_by": "symbol_scanner_controller",
        "_sort_trained_models_tree_by": "training_controller",
        "_start_auto_backtest_queue": "backtest_controller",
        "_start_live": "live_controller",
        "_start_night_training_queue": "training_controller",
        "_stop_live": "live_controller",
        "_stop_night_queue_after_current": "training_controller",
        "_stop_training_forcefully": "training_controller",
        "_store_last_live_session": "live_controller",
        "_suggest_scenario_for_model": "training_controller",
        "_sync_ai_exit_settings_to_config": "settings_scenario_controller",
        "_sync_ai_exit_vars_from_config": "settings_scenario_controller",
        "_sync_device_var_pair": "settings_scenario_controller",
        "_sync_feature_selection_to_config": "settings_scenario_controller",
        "_sync_feature_vars_from_config": "settings_scenario_controller",
        "_sync_layer_toggles_to_config": "settings_scenario_controller",
        "_sync_post_job_artifacts": "backtest_controller",
        "_sync_process_controls": "common_controller",
        "_sync_scalper_vars_from_config": "settings_scenario_controller",
        "_sync_scenario_master_vars_from_config": "settings_scenario_controller",
        "_sync_selected_symbols_to_config": "symbol_scanner_controller",
        "_sync_session_settings_to_config": "settings_scenario_controller",
        "_sync_threshold_controls_from_config": "settings_scenario_controller",
        "_sync_windows_startup_registration": "settings_scenario_controller",
        "_task_monitor_allowed_status_groups": "task_monitor_controller",
        "_task_monitor_kind": "task_monitor_controller",
        "_task_monitor_status_group": "task_monitor_controller",
        "_toggle_live_automation_settings": "live_controller",
        "_train_model_stack": "training_controller",
        "_trained_model_record_from_item": "training_controller",
        "_trained_models_heading_text": "training_controller",
        "_trained_models_sort_key": "training_controller",
        "_training_status_tag": "training_controller",
        "_trim_text_widget": "common_controller",
        "_update_hidden_zero_leaderboard_button": "leaderboard_controller",
        "_update_preset_benchmark_scoreboard": "settings_scenario_controller",
        "_update_scanner_group_leaders": "symbol_scanner_controller",
        "_update_selected_auto_backtest_step_from_dialog": "backtest_controller",
        "_update_selected_symbols_label": "symbol_scanner_controller",
        "_update_training_eta": "training_controller",
        "_use_leaderboard_winner": "leaderboard_controller",
        "_use_selected_leaderboard_run": "leaderboard_controller",
        "_use_selected_scanner_symbol": "symbol_scanner_controller",
        "_use_selected_trained_model": "training_controller",
        "_validated_settings": "settings_scenario_controller",
        "_validated_training_dates": "training_controller",
        "_visible_stack_scenarios": "settings_scenario_controller",
        "_widget_display_text": "common_controller",
        "_write_auto_trainer_step_config": "training_controller",
        "_write_current_job_event": "common_controller",
        "_write_symbol_catalog_cache": "symbol_scanner_controller",
        "_schedule_top_models_refresh": "training_controller",
        "_run_scheduled_top_models_refresh": "training_controller",
        "_top_models_source_signature": "training_controller",
        "_configure_top_models_tree_sorting": "training_controller",
        "_top_models_heading_text": "training_controller",
        "_top_models_sort_key": "training_controller",
        "_sort_top_models_tree_by": "training_controller",
        "_top_model_static_verdict": "training_controller",
        "_top_model_candidate_details": "training_controller",
        "_top_model_scenario_label": "training_controller",
        "_top_model_risk_label": "training_controller",
        "_rank_top_trained_models": "training_controller",
        "_refresh_top_models_panel": "training_controller",
        "_apply_top_models_panel": "training_controller",
        "_handle_top_models_error": "training_controller",
        "_selected_top_model_candidate": "training_controller",
        "_on_top_model_tree_select": "training_controller",
        "_show_selected_top_model_details": "training_controller",
        "_use_selected_top_model": "training_controller",
        "_model_display_id_from_sources": "training_controller",
        "_format_latest_backtest_snapshot": "backtest_controller",
        "_backtest_mode_visible": "backtest_controller",
        "_apply_backtest_metric_columns_visibility": "backtest_controller",
        "_append_backtest_row": "backtest_controller",
        "_refresh_backtest_tree": "backtest_controller",
        "_backtest_history_row_key": "backtest_controller",
        "_existing_backtest_history_keys": "backtest_controller",
        "_append_recent_history_to_backtest_tree": "backtest_controller",
        "_configure_backtest_tree_sorting": "backtest_controller",
        "_backtest_heading_text": "backtest_controller",
        "_backtest_sort_key": "backtest_controller",
        "_sort_backtest_tree_by": "backtest_controller",
        "_apply_backtest_tree_sort": "backtest_controller",
        "_refresh_backtest_help": "backtest_controller",
        "_show_backtest_help_dialog": "backtest_controller",
        "_auto_backtest_current_model_label": "backtest_controller",
        "_auto_backtest_model_display_label": "backtest_controller",
        "_refresh_auto_backtest_model_options": "backtest_controller",
        "_auto_backtest_model_snapshot": "backtest_controller",
        "_apply_trained_model_record_for_auto_backtest": "backtest_controller",
        "_backtest_tree_values_to_text": "backtest_controller",
    }

    @staticmethod
    def _controller_class_attribute(controller: object, name: str) -> object:
        for controller_class in type(controller).__mro__:
            if name in controller_class.__dict__:
                attribute = controller_class.__dict__[name]
                return attribute.__get__(controller, type(controller)) if hasattr(attribute, "__get__") else attribute
        raise AttributeError(name)

    def __getattr__(self, name: str) -> object:
        controller_name = self._CONTROLLER_METHOD_MAP.get(name)
        if controller_name:
            controller = self.__dict__.get(controller_name)
            if controller is not None:
                return self._controller_class_attribute(controller, name)
        raise AttributeError(f"{type(self).__name__!s} object has no attribute {name!r}")

    def __init__(self, app: object, config: object) -> None:
        self.app = app
        self.config = config
        self.guide_path = Path(__file__).resolve().with_name("BOT_GUIDE.md")
        self._startup_timer = StartupTimer.from_root(Path(getattr(self.app, "root", Path.cwd())))
        self.startup_controller = StartupController(self)
        self._mark_startup("gui_init_begin")
        self.window_controller = WindowController(self)
        self._single_instance_mutex_handle: int | None = None
        if not self._acquire_single_instance_lock():
            self._mark_startup("single_instance_lock_blocked", "Another GUI instance is already running.")
            self._startup_timer.finish(status="blocked", detail="Another GUI instance is already running.")
            raise SystemExit(0)
        self._mark_startup("single_instance_lock_acquired")
        self._set_windows_app_id()
        self._mark_startup("windows_app_id_ready")
        self.root = tk.Tk()
        self.root.withdraw()  # Stay hidden during heavy initialization
        self.root.title("AI Quant Platform")
        self._logo_image_refs: list[tk.PhotoImage] = []
        self._apply_app_icon(self.root)
        self._set_root_to_work_area_geometry()
        self.root.minsize(1220, 760)
        self.root.configure(bg="#f4f7fb")
        self._set_main_window_taskbar_style()
        self.common_controller = UiCommonController(self)
        self.compute_device_controller = ComputeDeviceController(self)
        self.lazy_tab_controller = LazyTabController(self)
        self.widget_helpers_controller = WidgetHelpersController(self)
        self.info_controller = InfoController(self)
        self.process_status_controller = ProcessStatusController(self)
        self.style_controller = UiStyleController(self)
        self.main_layout_controller = MainLayoutController(self)
        self.sequence_runtime_controller = SequenceRuntimeController(self)
        self.session_state_controller = SessionStateController(self)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._mark_startup("root_window_ready")

        self.event_queue: queue.Queue[dict[str, object]] = queue.Queue()
        self.worker_thread: threading.Thread | None = None
        self.worker_started_at: float | None = None
        self.current_job_id: str | None = None
        self._job_event_last_write: dict[str, float] = {}
        self.task_monitor_rows: dict[str, dict[str, object]] = {}
        self.task_monitor_filter_queued_var = tk.BooleanVar(value=True)
        self.task_monitor_filter_running_var = tk.BooleanVar(value=True)
        self.task_monitor_filter_failed_var = tk.BooleanVar(value=True)
        self.task_monitor_filter_finished_var = tk.BooleanVar(value=True)
        self.job_queue_primary_mode_var = tk.BooleanVar(value=True)
        self._task_monitor_refresh_job: str | None = None
        self._queue_status_refresh_job: str | None = None
        self._progress_started_at: float | None = None
        self.last_process_mode: str | None = None
        self.last_process_action_key: str | None = None
        self._pending_process_action_key: str | None = None
        self.stop_event = threading.Event()
        self.training_stop_event = threading.Event()
        self.running_mode: str | None = None
        self.available_symbols: list[str] = []
        self.symbol_catalog: list[dict[str, str]] = []
        self.symbol_tree_nodes: dict[str, str] = {}
        self.symbol_node_meta: dict[str, dict[str, str]] = {}
        self.trained_model_catalog: list[dict[str, object]] = []
        self.trained_model_records: dict[str, dict[str, object]] = {}
        self._trained_models_refresh_running = False
        self._trained_models_render_token: object | None = None
        self._trained_models_last_refresh_signature: tuple[float, int] | None = None
        self._trained_model_full_status_cache: dict[str, tuple[float, dict[str, object]]] = {}
        self._trained_model_details_job: str | None = None
        self._trained_model_details_token: object | None = None
        self._leaderboard_refresh_running = False
        self._leaderboard_refresh_thread: threading.Thread | None = None
        self._leaderboard_refresh_started_at = 0.0
        self._leaderboard_render_token: object | None = None
        self._leaderboard_refresh_job: str | None = None
        self._leaderboard_last_refresh_signature: tuple[float, tuple[object, ...]] | None = None
        self._leaderboard_max_visible_rows = 800
        self._lazy_tab_refresh_done: set[str] = set()
        self._lazy_tab_refresh_running: set[str] = set()
        self._small_loader_active: dict[str, str] = {}
        self.positions_by_symbol: dict[str, list[dict[str, object]]] = {}
        self.signal_rows: dict[str, str] = {}
        self.hud_rows: dict[str, str] = {}
        self.model_health_rows: dict[str, str] = {}
        self.backtest_rows: dict[str, str] = {}
        self.backtest_all_rows: list[dict[str, object]] = []
        self.backtest_row_payloads: dict[str, dict[str, object]] = {}
        self.backtest_run_counter = 0
        self.auto_backtest_steps: list[dict[str, object]] = []
        self.auto_backtest_window: tk.Toplevel | None = None
        self.auto_backtest_tree: ttk.Treeview | None = None
        self.auto_backtest_model_records: dict[str, dict[str, object]] = {}
        self.auto_bt_model_combo: ttk.Combobox | None = None
        self.config_path = Path(getattr(self.app, "root", Path.cwd())) / "config.json"
        self.ui_session_state_path = Path(getattr(self.app, "root", Path.cwd())) / "ui_session_state.json"
        self._session_autosave_job: str | None = None
        self._light_status_refresh_job: str | None = None
        self._autosave_refresh_interval_ms = 60_000
        self._background_refresh_interval_ms = 60_000
        self._refresh_gate = RefreshGate(ttl_seconds=60.0)
        runtime_root = Path(getattr(self.app, "root", Path.cwd())) / ".runtime" / "jobs"
        self._job_runner = InlineJobRunner(LocalJobStore(runtime_root))
        self._last_scenario_contract_report: dict[str, object] = {}
        self._session_autosave_in_progress = False
        self._session_restore_in_progress = False
        self._session_sync_in_progress = False
        self._top_models_refresh_job: str | None = None
        self._top_models_refresh_running = False
        self._top_models_cache_signature: tuple[float, float] | None = None
        self._top_models_cache_ranked: list[dict[str, object]] = []
        self._scenario_ranking_render_signature: tuple[str, str] | None = None
        self._restored_main_tab_name = ""
        self._restored_root_sash_position: object | None = None
        startup_dir = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        self._startup_launcher_path = startup_dir / "AI Quant Platform.cmd"
        self._legacy_startup_launcher_paths = [startup_dir / "Adaptive Trading Workstation.cmd"]
        self._live_restore_pending = False
        self._live_stop_requested = False
        self._mamba2_auto_prepare_running = False
        self._mamba2_bridge_health_refresh_job: str | None = None
        self._mamba2_bridge_health_running = False
        self._mamba2_bridge_exit_cleanup_done = False
        self._mamba2_bridge_watchdog_started = False
        atexit.register(self._shutdown_mamba2_bridge_on_exit)

        if bool(getattr(self.config, "auto_launch_and_resume_live_on_windows_startup", False)) and bool(getattr(self.config, "last_live_session_armed", False)):
            saved_symbols = [str(symbol).strip() for symbol in getattr(self.config, "last_live_symbols", []) if str(symbol).strip()]
            if saved_symbols:
                self.config.symbols = list(saved_symbols)
                self.app.config.symbols = list(saved_symbols)
            saved_timeframe = str(getattr(self.config, "last_live_timeframe", "") or "").strip().upper()
            if saved_timeframe:
                self.config.timeframe = saved_timeframe
                self.app.config.timeframe = saved_timeframe
            saved_bars = int(getattr(self.config, "last_live_bars", 0) or 0)
            if saved_bars > 0:
                self.config.history_bars = saved_bars
                self.app.config.history_bars = saved_bars
            saved_refresh = int(getattr(self.config, "last_live_refresh_seconds", 0) or 0)
            if saved_refresh > 0:
                self.config.refresh_seconds = saved_refresh
                self.app.config.refresh_seconds = saved_refresh
            saved_dry_run = bool(getattr(self.config, "last_live_dry_run", self.config.dry_run))
            self.config.dry_run = saved_dry_run
            self.app.config.dry_run = saved_dry_run
            self._live_restore_pending = True

        self.search_var = tk.StringVar(value=self.config.symbol_search_filter)
        self.status_var = tk.StringVar(value="Ready")
        self.process_state_var = tk.StringVar(value="IDLE")
        self.process_title_var = tk.StringVar(value="No active process")
        self.process_detail_var = tk.StringVar(value="Program is ready for the next task.")
        self.queue_status_var = tk.StringVar(value="Queue: idle")
        self.mamba2_bridge_health_var = tk.StringVar(value="Mamba-2: unchecked")
        self.active_model_topbar_var = tk.StringVar(value="Active model: select one symbol and scenario to inspect the currently used model.")
        self.mode_var = tk.StringVar(value="Idle")
        self.account_var = tk.StringVar(value="Balance: -")
        self.equity_var = tk.StringVar(value="Equity: -")
        self.profit_var = tk.StringVar(value="PnL: -")
        self.signal_var = tk.StringVar(value="Last signal: -")
        self.timeframe_var = tk.StringVar(value=self.config.timeframe)
        self.stack_family_var = tk.StringVar(value=self.config.normalized_stack_family())
        self.stack_scenario_var = tk.StringVar(value=getattr(self.config, "selected_stack_scenario", "safe"))
        self.next_gen_router_var = tk.StringVar(value=self.config.next_gen_router_mode)
        self.next_gen_foundation_mode_var = tk.StringVar(value=self.config.normalized_next_gen_foundation_mode())
        self.experimental_foundation_runtime_choices = external_runtime_choices()
        self.experimental_foundation_runtime_var = tk.StringVar(value=self.config.normalized_experimental_foundation_runtime())
        self.external_model_env_root_var = tk.StringVar(value=str(getattr(self.config, "external_model_env_root", "") or ""))
        self.wsl_mamba2_bridge_enabled_var = tk.BooleanVar(value=bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False)))
        self.wsl_mamba2_bridge_auto_start_var = tk.BooleanVar(value=bool(getattr(self.config, "wsl_mamba2_bridge_auto_start", False)))
        self.wsl_mamba2_bridge_distro_var = tk.StringVar(value=str(getattr(self.config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"))
        self.wsl_mamba2_bridge_venv_var = tk.StringVar(value=str(getattr(self.config, "wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"))
        self.wsl_mamba2_bridge_port_var = tk.StringVar(value=str(int(getattr(self.config, "wsl_mamba2_bridge_port", 8765) or 8765)))
        self.wsl_mamba2_blend_weight_var = tk.StringVar(value=f"{float(getattr(self.config, 'wsl_mamba2_blend_weight', 0.0) or 0.0):.2f}")
        self.wsl_mamba2_blend_applied_var = tk.StringVar(value="")
        self.mamba3_blend_weight_var = tk.StringVar(value=f"{float(getattr(self.config, 'mamba3_blend_weight', 0.30) or 0.30):.2f}")
        self.mamba3_blend_applied_var = tk.StringVar(value="")
        self.wsl_mamba2_train_sidecar_var = tk.BooleanVar(value=bool(getattr(self.config, "wsl_mamba2_train_sidecar", True)))
        self.wsl_mamba2_bridge_status_var = tk.StringVar(value="Mamba-2 WSL bridge: OFF")
        self.next_gen_strict_risk_var = tk.BooleanVar(value=self.config.next_gen_use_strict_risk_layer)
        self.bars_var = tk.StringVar(value=str(self.config.history_bars))
        self.start_date_var = tk.StringVar(value=self.config.backtest_start_date)
        self.end_date_var = tk.StringVar(value=self.config.backtest_end_date)
        self.training_start_date_var = tk.StringVar(value=self.config.training_start_date or self.config.backtest_start_date)
        self.training_end_date_var = tk.StringVar(value=self.config.training_end_date or self.config.backtest_end_date)
        self.initial_deposit_var = tk.StringVar(value=str(self.config.backtest_initial_deposit))
        self.backtest_engine_var = tk.StringVar(value=str(getattr(self.config, "backtest_engine", "custom_event") or "custom_event"))
        self.backtest_execution_mode_var = tk.StringVar(value=str(getattr(self.config, "backtest_execution_mode", "m1_replay") or "m1_replay"))
        self.backtest_execution_timeframe_var = tk.StringVar(value=str(getattr(self.config, "backtest_execution_timeframe", "M1") or "M1"))
        self.backtest_close_on_flat_var = tk.BooleanVar(value=bool(getattr(self.config, "backtest_close_on_flat_signal", True)))
        self.risk_percent_var = tk.StringVar(value=f"{self.config.risk_per_trade * 100:.2f}")
        self.entry_confidence_threshold_var = tk.StringVar(value=f"{self.config.entry_confidence_threshold:.2f}")
        self.ml_probability_threshold_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'ml_probability_threshold', 0.57) or 0.57):.2f}"
        )
        self.top_down_gate_enabled_var = tk.BooleanVar(value=bool(getattr(self.config, "top_down_gate_enabled", False)))
        self.top_down_gate_mode_var = tk.StringVar(value=str(getattr(self.config, "top_down_gate_mode", "soft") or "soft"))
        self.top_down_gate_timeframes_var = tk.StringVar(
            value=", ".join(str(item).upper() for item in list(getattr(self.config, "top_down_gate_timeframes", ["D1", "H4", "H1"]) or []))
        )
        self.top_down_gate_min_agreement_var = tk.StringVar(
            value=str(int(getattr(self.config, "top_down_gate_min_agreement", 2) or 2))
        )
        self.control_preset_var = tk.StringVar(value="recommended_m1_replay")
        self.max_trades_per_day_var = tk.StringVar(value=str(self.config.max_trades_per_day))
        self.max_drawdown_percent_var = tk.StringVar(value=f"{self.config.max_drawdown * 100:.2f}")
        self.profit_lock_trigger_percent_var = tk.StringVar(value=f"{self.config.profit_lock_trigger * 100:.2f}")
        self.profit_lock_giveback_percent_var = tk.StringVar(value=f"{self.config.profit_lock_giveback * 100:.2f}")
        self.countertrend_buy_filter_enabled_var = tk.BooleanVar(
            value=bool(getattr(self.config, "countertrend_buy_filter_enabled", True))
        )
        self.countertrend_buy_confidence_ceiling_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'countertrend_buy_confidence_ceiling', 0.35) or 0.35):.2f}"
        )
        self.countertrend_buy_m15_drop_atr_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'countertrend_buy_m15_drop_atr', 0.65) or 0.65):.2f}"
        )
        self.countertrend_buy_h1_drop_atr_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'countertrend_buy_h1_drop_atr', 0.35) or 0.35):.2f}"
        )
        self.countertrend_buy_atr_expansion_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'countertrend_buy_atr_expansion', 1.10) or 1.10):.2f}"
        )
        self.ai_exit_preset_var = tk.StringVar(value=str(getattr(self.config, "ai_exit_preset", "balanced") or "balanced"))
        self.ai_exit_entry_gate_var = tk.BooleanVar(value=bool(getattr(self.config, "ai_exit_entry_gate_enabled", True)))
        self.ai_exit_close_management_var = tk.BooleanVar(value=bool(getattr(self.config, "ai_exit_close_management_enabled", True)))
        self.ai_exit_horizon_bars_var = tk.StringVar(value=str(int(getattr(self.config, "ai_exit_horizon_bars", 6) or 6)))
        self.ai_exit_entry_hold_threshold_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'ai_exit_entry_hold_threshold', 0.52) or 0.52):.2f}"
        )
        self.ai_exit_close_threshold_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'ai_exit_close_threshold', 0.42) or 0.42):.2f}"
        )
        self.ai_exit_force_close_threshold_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'ai_exit_force_close_threshold', 0.25) or 0.25):.2f}"
        )
        self.ai_exit_min_profit_atr_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'ai_exit_min_profit_atr', 0.25) or 0.25):.2f}"
        )
        self.bearish_reversal_sell_enabled_var = tk.BooleanVar(
            value=bool(getattr(self.config, "bearish_reversal_sell_enabled", True))
        )
        self.bearish_reversal_sell_min_score_var = tk.StringVar(
            value=str(int(getattr(self.config, "bearish_reversal_sell_min_score", 4) or 4))
        )
        self.bearish_reversal_sell_m15_drop_atr_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'bearish_reversal_sell_m15_drop_atr', 0.85) or 0.85):.2f}"
        )
        self.bearish_reversal_sell_h1_drop_atr_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'bearish_reversal_sell_h1_drop_atr', 0.50) or 0.50):.2f}"
        )
        self.bearish_reversal_sell_atr_expansion_var = tk.StringVar(
            value=f"{float(getattr(self.config, 'bearish_reversal_sell_atr_expansion', 1.05) or 1.05):.2f}"
        )
        self.lot_mode_var = tk.StringVar(value=self.config.backtest_lot_mode.capitalize())
        self.fixed_lot_var = tk.StringVar(value=str(self.config.backtest_fixed_lot))
        self.refresh_var = tk.StringVar(value=str(self.config.refresh_seconds))
        self.dry_run_var = tk.BooleanVar(value=self.config.dry_run)
        self.strict_forward_mode_var = tk.BooleanVar(value=self.config.backtest_forward_mode)
        self.live_entry_on_new_bar_var = tk.BooleanVar(value=self.config.live_entry_on_new_bar_only)
        self.live_market_hours_enforced_var = tk.BooleanVar(
            value=bool(getattr(self.config, "live_market_hours_enforced", True))
        )
        self.live_manage_intrabar_var = tk.BooleanVar(value=self.config.live_manage_positions_intrabar)
        self.auto_resume_live_after_disconnect_var = tk.BooleanVar(value=bool(getattr(self.config, "auto_resume_live_after_disconnect", False)))
        self.auto_launch_and_resume_live_on_windows_startup_var = tk.BooleanVar(value=bool(getattr(self.config, "auto_launch_and_resume_live_on_windows_startup", False)))
        self.gann_enabled_var = tk.BooleanVar(value=self.config.gann.enabled)
        self.gann_mode_var = tk.StringVar(value=self.config.normalized_gann_mode())
        self.gann_modules_var = tk.StringVar(value=", ".join(self.config.resolved_gann_modules()))
        self.gann_weight_var = tk.StringVar(value=str(self.config.gann.weight))
        self.selected_symbols_var = tk.StringVar(value="Selected: none")
        cache_root = Path(getattr(self.app, "root", Path(__file__).resolve().parent)) / str(getattr(self.config, "cache_dir", "cache") or "cache")
        self.symbol_catalog_cache_path = cache_root / "symbol_catalog.json"
        self._symbol_catalog_fetching = False
        self._symbol_catalog_apply_job = None
        self._symbol_catalog_apply_state: dict[str, object] | None = None
        self.backtest_panel = BacktestPanel(self)
        self.training_panel = TrainingPanel(self)
        self.training_controller = TrainingController(self)
        self.task_monitor_controller = TaskMonitorController(self)
        self.live_controller = LiveController(self)
        self.mt5_controller = Mt5Controller(self)
        self.backtest_controller = BacktestController(self)
        self.leaderboard_controller = LeaderboardController(self)
        self.symbol_scanner_controller = SymbolScannerController(self)
        self.scalper_controller = ScalperController(self)
        self.diagnostics_controller = DiagnosticsController(self)
        self.research_supervisor_controller = ResearchSupervisorController(self)
        self.settings_scenario_controller = SettingsScenarioController(self)
        self.layer_help_controller = LayerHelpController(self)
        self.layers_panel_controller = LayersPanelController(self)
        self.live_panel = LivePanel(self)
        self.winrate_filters_panel = WinrateFiltersPanel(self)
        self.symbol_model_status_var = tk.StringVar(value="Model: select exactly one symbol to inspect dedicated model status")
        self.training_model_info_var = tk.StringVar(value="Select exactly one symbol to inspect dedicated model details.")
        self.training_model_badge_primary_var = tk.StringVar(value="Family: -")
        self.training_model_badge_secondary_var = tk.StringVar(value="Status: -")
        self.backtest_help_var = tk.StringVar(value="")
        self.scanner_timeframe_var = tk.StringVar(value=self.config.timeframe)
        self.scanner_bars_var = tk.StringVar(value="320")
        self.scanner_filter_var = tk.StringVar(value="")
        self.scanner_top_n_var = tk.StringVar(value="100")
        self.scanner_status_var = tk.StringVar(value="Scanner is idle. Run it manually when you want a ranking.")
        self.scanner_best_forex_var = tk.StringVar(value="Best in Forex: -")
        self.scanner_best_metals_var = tk.StringVar(value="Best in Metals: -")
        self.scanner_best_indices_var = tk.StringVar(value="Best in Indices: -")
        self.scanner_best_crypto_var = tk.StringVar(value="Best in Crypto: -")
        self.scanner_best_energies_var = tk.StringVar(value="Best in Energies: -")
        self.scanner_sort_column = "rank"
        self.scanner_sort_descending = False
        self.layer_summary_var = tk.StringVar(value="")
        self.feature_summary_var = tk.StringVar(value="")
        self.preset_benchmark_var = tk.StringVar(value="No preset benchmark summary yet.")
        self.stack_family_badge_var = tk.StringVar(value="Family: -")
        self.stack_runtime_badge_var = tk.StringVar(value="Runtime: -")
        self.stack_risk_badge_var = tk.StringVar(value="Risk: -")
        self.progress_label_var = tk.StringVar(value="Progress: idle")
        self.tab_loader_var = tk.StringVar(value="")
        self.sequence_backend_var = tk.StringVar(value=self.config.sequence_backend)
        self.layer_preset_var = tk.StringVar(value=self.config.selected_layer_preset)
        self.layer_preset_desc_var = tk.StringVar(value="")
        self.stack_scenario_desc_var = tk.StringVar(value="")
        self.training_quality_preset_var = tk.StringVar(
            value=self._normalize_training_quality_preset(getattr(self.config, "training_quality_preset", "full_quality"))
        )
        self.clean_retrain_var = tk.BooleanVar(value=bool(getattr(self.config, "clean_retrain_enabled", False)))
        self.training_epochs_var = tk.StringVar(value=str(self.config.sequence_epochs))
        self.training_batch_var = tk.StringVar(value=str(self.config.sequence_batch_size))
        self.training_gpu_batch_var = tk.StringVar(value=str(self.config.sequence_gpu_batch_size))
        self.training_cpu_batch_var = tk.StringVar(value=str(self.config.sequence_cpu_batch_size))
        self.training_sequence_length_var = tk.StringVar(value=str(self.config.sequence_length))
        self.training_min_samples_var = tk.StringVar(value=str(self.config.sequence_min_samples))
        self.training_hidden_size_var = tk.StringVar(value=str(self.config.sequence_hidden_size))
        self.foundation_max_windows_var = tk.StringVar(value=str(self.config.next_gen_foundation_max_windows))
        initial_compute_device = self._preferred_compute_device()
        self.compute_device_var = tk.StringVar(value=initial_compute_device)
        self.compute_device_status_var = tk.StringVar(value="")
        self.live_automation_status_var = tk.StringVar(value="")
        self.training_device_var = tk.StringVar(value=initial_compute_device)
        self._device_var_sync_in_progress = False
        self.training_amp_var = tk.BooleanVar(value=self.config.sequence_use_amp)
        self.training_timeframes_var = tk.StringVar(value=", ".join(self.config.sequence_timeframes))
        self.rl_risk_algorithm_var = tk.StringVar(value=str(getattr(self.config, "rl_risk_algorithm", "ppo") or "ppo"))
        self.rl_risk_runtime_var = tk.StringVar(value=str(getattr(self.config, "rl_risk_runtime", "stable_baselines3") or "stable_baselines3"))
        self.finrl_algorithm_var = tk.StringVar(value=str(getattr(self.config, "finrl_algorithm", "ppo") or "ppo"))
        self.finrl_runtime_var = tk.StringVar(value=str(getattr(self.config, "finrl_runtime", "stable_baselines3") or "stable_baselines3"))
        self.regime_detection_method_var = tk.StringVar(value=str(getattr(self.config, "unsupervised_regime_method", "gmm") or "gmm"))
        self.regime_detection_states_var = tk.StringVar(value=str(getattr(self.config, "unsupervised_regime_states", 6) or 6))
        self.scalper_enabled_var = tk.BooleanVar(value=bool(getattr(self.config.layer_toggles, "enable_ai_scalper_layer", False)))
        self.scalper_confidence_threshold_var = tk.StringVar(value=f"{float(getattr(self.config, 'scalper_confidence_threshold', 0.78) or 0.78):.2f}")
        self.scalper_max_spread_points_var = tk.StringVar(value=f"{float(getattr(self.config, 'scalper_max_spread_points', 35.0) or 35.0):.1f}")
        self.scalper_min_displacement_atr_var = tk.StringVar(value=f"{float(getattr(self.config, 'scalper_min_displacement_atr', 0.65) or 0.65):.2f}")
        self.scalper_min_volatility_compression_var = tk.StringVar(value=f"{float(getattr(self.config, 'scalper_min_volatility_compression', 0.18) or 0.18):.2f}")
        self.scalper_session_filter_var = tk.StringVar(value=str(getattr(self.config, "scalper_session_filter", "london_ny") or "london_ny"))
        self.scalper_allow_signal_override_var = tk.BooleanVar(value=bool(getattr(self.config, "scalper_allow_signal_override", False)))
        self.scalper_use_rl_constraints_var = tk.BooleanVar(value=bool(getattr(self.config, "scalper_use_rl_constraints", True)))
        self.adaptive_scalper_enabled_var = tk.BooleanVar(value=bool(getattr(self.config, "adaptive_scalper_enabled", False)))
        self.adaptive_scalper_min_score_var = tk.StringVar(value=f"{float(getattr(self.config, 'adaptive_scalper_min_score', 0.72) or 0.72):.2f}")
        self.scalper_stop_atr_multiple_var = tk.StringVar(value=f"{float(getattr(self.config, 'scalper_stop_atr_multiple', 0.8) or 0.8):.2f}")
        self.scalper_take_profit_atr_multiple_var = tk.StringVar(value=f"{float(getattr(self.config, 'scalper_take_profit_atr_multiple', 1.2) or 1.2):.2f}")
        self.scalper_trailing_atr_multiple_var = tk.StringVar(value=f"{float(getattr(self.config, 'scalper_trailing_atr_multiple', 0.55) or 0.55):.2f}")
        self.scalper_status_var = tk.StringVar(value="AI Scalper: OFF")
        self.training_summary_var = tk.StringVar(value="")
        self.training_status_var = tk.StringVar(value="Training workspace is idle")
        self.training_progress_var = tk.StringVar(value="Training progress: idle")
        self.training_last_report_var = tk.StringVar(value="Last report: -")
        self.training_last_status_file_var = tk.StringVar(value="Status file: -")
        self.health_last_backtest_var = tk.StringVar(value="Last backtest: -")
        self.health_last_training_var = tk.StringVar(value="Last training: -")
        self.health_snapshot_updated_var = tk.StringVar(value="Snapshot: waiting for activity")
        self.diagnostics_status_var = tk.StringVar(value="Diagnostics: no recent issues")
        self.diagnostic_records: list[dict[str, str]] = []
        self._last_diagnostic_signature: tuple[str, str, float] = ("", "", 0.0)
        self._diagnostics_store = DiagnosticsStore.from_root(Path(getattr(self.app, "root", Path.cwd())))
        self.trained_models_status_var = tk.StringVar(value="Trained models: loading...")
        self.trained_model_selection_var = tk.StringVar(value="Select one trained model to apply it to live/backtest controls.")
        self.top_models_status_var = tk.StringVar(value="AI Top 10 Models: waiting for leaderboard and model catalog...")
        self.top_models_summary_var = tk.StringVar(
            value=(
                "Внутрішній AI-рейтинг показує метрики найкращого валідного backtest-прогону для кожної моделі, "
                "а не суму всіх тестів. Найкращий прогін вибирається за win rate, monthly profit, drawdown, "
                "profit factor і достатньою кількістю угод."
            )
        )
        self.trained_model_details_text: tk.Text | None = None
        self.training_monitor_run_var = tk.StringVar(value="Run: idle")
        self.training_monitor_stage_var = tk.StringVar(value="Stage: idle")
        self.training_monitor_component_var = tk.StringVar(value="Component: -")
        self.training_monitor_epoch_var = tk.StringVar(value="Epoch: -")
        self.training_monitor_detail_var = tk.StringVar(value="Details: -")
        self.training_monitor_eta_var = tk.StringVar(value="ETA: -")
        self.leaderboard_status_var = tk.StringVar(value="Leaderboard is idle. Run training or backtests to populate experiments.")
        self.leaderboard_best_overall_var = tk.StringVar(value="Best Overall: -")
        self.leaderboard_best_current_var = tk.StringVar(value="Best Current: -")
        self.leaderboard_best_next_gen_var = tk.StringVar(value="Best Next Gen: -")
        self.leaderboard_best_mamba_style_var = tk.StringVar(value="Best Mamba Style: -")
        self.leaderboard_best_xlstm_chronos_var = tk.StringVar(value="Best xLSTM + Chronos: -")
        self.leaderboard_family_filter_var = tk.StringVar(value="all")
        self.leaderboard_run_type_filter_var = tk.StringVar(value="all")
        self.leaderboard_symbol_filter_var = tk.StringVar(value="")
        self.backtest_show_python_var = tk.BooleanVar(value=True)
        self.backtest_show_mt5_var = tk.BooleanVar(value=True)
        self.backtest_show_metrics_var = tk.BooleanVar(value=False)
        self.backtest_metric_columns = BACKTEST_METRIC_COLUMNS
        self.leaderboard_show_python_var = tk.BooleanVar(value=True)
        self.leaderboard_show_mt5_var = tk.BooleanVar(value=True)
        self.backtest_sort_column = ""
        self.backtest_sort_descending = False
        self.leaderboard_sort_column = "time"
        self.leaderboard_sort_descending = True
        self.top_models_sort_column = "rank"
        self.top_models_sort_descending = False
        self.trained_models_sort_column = "trained"
        self.trained_models_sort_descending = True
        self.leaderboard_summary_path = Path("research") / "leaderboards" / "experiment_leaderboard_summary.json"
        self.leaderboard_csv_path = Path("research") / "leaderboards" / "experiment_leaderboard.csv"
        self.leaderboard_registry_path = Path("research") / "experiments" / "experiment_registry.json"
        self.research_supervisor_enabled_var = tk.BooleanVar(value=bool(getattr(self.config, "research_supervisor_enabled", True)))
        self.research_supervisor_auto_var = tk.BooleanVar(value=bool(getattr(self.config, "research_supervisor_auto_on_startup", False)))
        self.research_supervisor_dialogue_var = tk.BooleanVar(value=bool(getattr(self.config, "research_supervisor_dialogue_enabled", True)))
        self.research_supervisor_auto_request_var = tk.BooleanVar(value=bool(getattr(self.config, "research_supervisor_auto_codex_request", True)))
        self.research_supervisor_objective_var = tk.StringVar(value="Improve trading scenarios safely")
        self.research_supervisor_status_var = tk.StringVar(value="Research Supervisor: idle")
        self.research_supervisor_context_path_var = tk.StringVar(value=str((Path(getattr(self.config, "research_supervisor_output_dir", "research/supervisor")) / "assistant_context.md")))
        self.research_supervisor_report_path_var = tk.StringVar(value=str((Path(getattr(self.config, "research_supervisor_output_dir", "research/supervisor")) / "latest_report.json")))
        self.research_supervisor_text: tk.Text | None = None
        self.mt5_terminal_path_var = tk.StringVar(value=self.config.terminal_path)
        self.mt5_tester_terminal_path_var = tk.StringVar(value=self.config.tester_terminal_path or "")
        self.mt5_server_var = tk.StringVar(value=str(getattr(self.config, "mt5_server", "") or ""))
        self.mt5_login_var = tk.StringVar(value=str(getattr(self.config, "mt5_login", "") or ""))
        self.mt5_password_var = tk.StringVar(value=str(getattr(self.config, "mt5_password", "") or ""))
        self.mt5_connection_status_var = tk.StringVar(value="Disconnected")
        self.mt5_runtime_state_var = tk.StringVar(value="MT5 Disconnected")
        self.mt5_terminal_summary_var = tk.StringVar(value="Terminal: -")
        self.mt5_account_summary_var = tk.StringVar(value="Account: -")
        self.mt5_exposure_summary_var = tk.StringVar(value="Exposure: -")
        self.mt5_symbol_summary_var = tk.StringVar(value="Selected symbol: -")
        self.info_window: tk.Toplevel | None = None
        self.info_sections_listbox: tk.Listbox | None = None
        self.info_section_text: tk.Text | None = None
        self.info_section_lookup: dict[str, str] = {}
        self.info_section_display_lookup: dict[str, str] = {}
        self.feature_window: tk.Toplevel | None = None
        self.training_log_text: tk.Text | None = None
        self.training_monitor_text: tk.Text | None = None
        self.training_monitor_window: tk.Toplevel | None = None
        self.trained_models_tree: ttk.Treeview | None = None
        self.top_models_tree: ttk.Treeview | None = None
        self.training_stage_tree: ttk.Treeview | None = None
        self.training_epoch_progress_bar: ttk.Progressbar | None = None
        self.training_monitor_progress_bar: ttk.Progressbar | None = None
        self.mt5_log_text: tk.Text | None = None
        self.training_history_rows: dict[str, str] = {}
        self.training_stage_rows: dict[str, str] = {}
        self.training_monitor_started_at: float | None = None
        self._training_monitor_auto_job_id = ""
        self._training_monitor_finalized = False
        self._training_snapshot_manifest_path = ""
        self._last_training_resume_manifest_path = ""
        self.training_run_counter = 0
        self.root_split: ttk.Panedwindow | None = None
        self.sidebar_host: ttk.Frame | None = None
        self.main_host: ttk.Frame | None = None
        self.main_notebook: ttk.Notebook | None = None
        self.main_tab_map: dict[str, ttk.Frame] = {}
        self._built_main_tabs: set[str] = set()
        self._building_main_tabs: set[str] = set()
        self._lazy_main_tab_builders: dict[str, object] = {}
        self._main_tab_change_job: str | None = None
        self.stack_family_badge_label: ttk.Label | None = None
        self.stack_runtime_badge_label: ttk.Label | None = None
        self.stack_risk_badge_label: ttk.Label | None = None
        self.scenario_ranking_text: tk.Text | None = None
        self.scenario_rating_window: tk.Toplevel | None = None
        self.scenario_info_window: tk.Toplevel | None = None
        self._scenario_rating_ranges: list[tuple[str, str, str]] = []
        self._layout_ready = False
        self._sidebar_min_width = 410
        self._sidebar_max_width = 500
        self._responsive_layout_job: str | None = None
        self._last_copyable_text = ""
        self._last_copyable_widget: tk.Misc | None = None
        self.scanner_rows: dict[str, str] = {}
        self.mt5_position_rows: dict[str, str] = {}
        self.mt5_order_rows: dict[str, str] = {}
        self.leaderboard_rows: dict[str, str] = {}
        self.leaderboard_row_payloads: dict[str, dict[str, object]] = {}
        self.hidden_zero_leaderboard_rows: list[dict[str, object]] = []
        self.hidden_zero_leaderboard_button: ttk.Button | None = None
        self.top_model_records: dict[str, dict[str, object]] = {}
        self.night_queue_rows: dict[str, str] = {}
        self.layer_toggle_vars: dict[str, tk.BooleanVar] = {
            "use_legacy_signal_pipeline": tk.BooleanVar(value=self.config.layer_toggles.use_legacy_signal_pipeline),
            "enable_feature_pipeline": tk.BooleanVar(value=self.config.layer_toggles.enable_feature_pipeline),
            "enable_gann_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_gann_layer", False)),
            "enable_triple_barrier_labeling": tk.BooleanVar(value=self.config.layer_toggles.enable_triple_barrier_labeling),
            "enable_meta_labeling": tk.BooleanVar(value=self.config.layer_toggles.enable_meta_labeling),
            "enable_sample_weighting": tk.BooleanVar(value=self.config.layer_toggles.enable_sample_weighting),
            "enable_model_registry": tk.BooleanVar(value=self.config.layer_toggles.enable_model_registry),
            "enable_sequence_models": tk.BooleanVar(value=self.config.layer_toggles.enable_sequence_models),
            "enable_xlstm_layer": tk.BooleanVar(value=self.config.layer_toggles.enable_xlstm_layer),
            "enable_tcn_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_tcn_layer", False)),
            "enable_patchtst_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_patchtst_layer", False)),
            "enable_tft_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_tft_layer", False)),
            "enable_timesnet_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_timesnet_layer", False)),
            "enable_orderflow_tick_ai_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_orderflow_tick_ai_layer", False)),
            "enable_ai_scalper_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_ai_scalper_layer", False)),
            "enable_gru_layer": tk.BooleanVar(value=self.config.layer_toggles.enable_gru_layer),
            "enable_mamba_layer": tk.BooleanVar(value=self.config.layer_toggles.enable_mamba_layer),
            "enable_xgboost_stacker": tk.BooleanVar(value=self.config.layer_toggles.enable_xgboost_stacker),
            "enable_regime_ml": tk.BooleanVar(value=self.config.layer_toggles.enable_regime_ml),
            "enable_ai_exit_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_ai_exit_layer", False)),
            "enable_sentiment_service": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_sentiment_service", False)),
            "enable_unsupervised_regime_service": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_unsupervised_regime_service", False)),
            "enable_rl_risk_service": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_rl_risk_service", False)),
            "enable_portfolio_optimization_layer": tk.BooleanVar(value=getattr(self.config.layer_toggles, "enable_portfolio_optimization_layer", False)),
            "enable_ensemble_layer": tk.BooleanVar(value=self.config.layer_toggles.enable_ensemble_layer),
            "enable_finrl_layer": tk.BooleanVar(value=self.config.layer_toggles.enable_finrl_layer),
            "enable_onnx_inference": tk.BooleanVar(value=self.config.layer_toggles.enable_onnx_inference),
        }
        self.layer_presets = get_layer_presets()
        self.layer_preset_lookup = layer_preset_map()
        self.stack_scenarios = get_stack_scenarios()
        self.stack_scenario_lookup = stack_scenario_map()
        self._mark_startup("state_variables_ready")
        preferred_groups = [
            "Mamba-3",
            "Mamba-2 SSD",
            "State Space + RL",
            "World Models",
            "Multi-Agent",
            "Scalping / Microstructure",
            "Chronos / Foundation",
            "Hybrid Quant / SMC",
            "Renaissance / Anomaly",
            "Regime Detection",
            "RL Research",
            "External Runtime Labs",
            "Transformer / TCN",
            "News / Sentiment",
            "Legacy / Baseline",
        ]
        discovered_groups = {self._scenario_group(scenario) for scenario in self.stack_scenarios}
        visible_groups = [group for group in preferred_groups if group in discovered_groups]
        visible_groups.extend(sorted(group for group in discovered_groups if group not in set(visible_groups)))
        self.stack_scenario_group_var = tk.StringVar(value="All")
        self.stack_scenario_groups = ["All", *visible_groups]
        self.stack_scenario_combo: ttk.Combobox | None = None
        self.night_queue_status_var = tk.StringVar(
            value="Auto Trainer: idle. Select a batch and let the computer train while you are away."
        )
        self.night_queue_batch_status_var = tk.StringVar(value="Batch preset: super mamba2 is loaded.")
        self.night_queue_global_summary_var = tk.StringVar(value="Global training parameters will be taken from Training Workspace.")
        self.night_queue_cumulative_var = tk.BooleanVar(value=True)
        self.night_queue_rows_config: list[dict[str, object]] = []
        self.night_queue_stop_after_current = threading.Event()
        self.night_queue_tree: ttk.Treeview | None = None
        self._initialize_night_trainer_vars()
        self.compute_device_var.trace_add("write", self._on_compute_device_var_changed)
        self.training_device_var.trace_add("write", self._on_training_device_var_changed)
        self._sync_device_var_pair("compute")
        self._refresh_compute_device_status()
        self._refresh_live_automation_status()
        self.feature_group_catalog = available_feature_groups()
        self.feature_group_titles = {group["key"]: str(group["title"]) for group in self.feature_group_catalog}
        self.feature_group_vars: dict[str, tk.BooleanVar] = {}
        self.feature_vars: dict[str, tk.BooleanVar] = {}
        self.feature_widgets: dict[str, list[ttk.Checkbutton]] = {}
        self._initialize_feature_selection_vars()
        self._mark_startup("feature_selection_ready")
        self._normalize_startup_scenario_master()
        self._restore_ui_session_state()
        self._mark_startup("session_state_restored")

        self._build_styles()
        self._mark_startup("styles_built")
        self._build_layout()
        self._mark_startup("layout_built")
        self._apply_restored_layout_state()
        self.root.deiconify()  # Ready to show
        self.root.after_idle(self._maximize_root_window)
        self._schedule_root_maximize()
        self._build_root_menu()
        self._mark_startup("root_menu_built")
        self._bind_all_entry_widgets()
        self._enable_global_copyable_text()
        self._bind_dynamic_hints()
        self._sync_windows_startup_registration(log_change=False)
        self._sync_layer_toggles_to_config()
        self.root.bind("<Configure>", self._on_root_resized)
        self.root.after(150, self._finalize_responsive_layout)
        self.root.after(0, self._schedule_taskbar_auxiliary_sweep)
        self.status_var.set("Initializing workspace...")
        self.root.after(60, self._run_startup_phase_one)
        self.root.after(320, self._run_startup_phase_two)
        self.root.after(900, self._run_startup_phase_three)
        # Training recovery must be explicit. Auto-starting resume jobs on GUI
        # launch can recreate stopped/deleted experiments and surprise the user.
        self.root.after(200, self._poll_events)
        self._mark_startup("startup_callbacks_scheduled")
        self._startup_timer.flush(status="scheduled")

    def run(self) -> None:
        self.root.mainloop()
























