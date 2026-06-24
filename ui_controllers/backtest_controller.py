from __future__ import annotations

import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from layer_presets import apply_stack_scenario
from performance_score import calculate_backtest_score
from runtime.job_client import LocalJobClient
from runtime.job_worker import JobWorker
from stack_aliases import LEGACY_MAMBA_STYLE_SETTINGS_KEY, MAMBA_STYLE_SETTINGS_KEY, canonical_stack_family
from ui_table_schemas import (
    BACKTEST_DEFAULT_DESC_COLUMNS,
    BACKTEST_NUMERIC_SORT_COLUMNS,
)


class BacktestController:
    """Backtest launch, auto-backtest queue, and backtest result rendering."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _open_auto_backtest_dialog(self) -> None:
            if self.auto_backtest_window is not None and self.auto_backtest_window.winfo_exists():
                self.auto_backtest_window.lift()
                self.auto_backtest_window.focus_force()
                return

            window = tk.Toplevel(self.root)
            self.auto_backtest_window = window
            window.title("Автобектест")
            self._mark_auxiliary_window(window)
            window.geometry("1240x700")
            window.minsize(1040, 600)
            window.configure(bg="#f3f6fb")
            window.protocol("WM_DELETE_WINDOW", self._close_auto_backtest_dialog)

            container = ttk.Frame(window, style="Root.TFrame", padding=14)
            container.pack(fill="both", expand=True)
            container.grid_columnconfigure(0, weight=1)
            container.grid_rowconfigure(3, weight=1)

            ttk.Label(container, text="Автобектест", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
            ttk.Label(
                container,
                text=(
                    "Додай скільки завгодно тестів. Для кожного рядка можна вибрати конкретний model artifact "
                    "або залишити поточну активну модель. Дати, confidence, risk, lot, blend і engine задаються окремо."
                ),
                style="SubHeading.TLabel",
                wraplength=880,
                justify="left",
            ).grid(row=1, column=0, sticky="ew", pady=(4, 12))

            form = ttk.Frame(container, style="Card.TFrame", padding=12)
            form.grid(row=2, column=0, sticky="ew", pady=(0, 10))
            for column in range(10):
                form.grid_columnconfigure(column, weight=1 if column % 2 == 1 else 0)

            self.auto_bt_confidence_var = tk.StringVar(value=self.entry_confidence_threshold_var.get())
            self.auto_bt_risk_var = tk.StringVar(value=self.risk_percent_var.get())
            self.auto_bt_lot_mode_var = tk.StringVar(value=self.lot_mode_var.get())
            self.auto_bt_lot_size_var = tk.StringVar(value=self.fixed_lot_var.get())
            self.auto_bt_blend_var = tk.StringVar(value=self.mamba3_blend_weight_var.get() if self._is_mamba3_runtime_context() else self.wsl_mamba2_blend_weight_var.get())
            self.auto_bt_start_date_var = tk.StringVar(value=self.start_date_var.get())
            self.auto_bt_end_date_var = tk.StringVar(value=self.end_date_var.get())
            self.auto_bt_run_python_var = tk.BooleanVar(value=True)
            self.auto_bt_run_mt5_var = tk.BooleanVar(value=True)
            self.auto_bt_model_var = tk.StringVar(value=self._auto_backtest_current_model_label())
            model_options = self._refresh_auto_backtest_model_options()

            ttk.Label(form, text="Confidence", style="Body.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
            ttk.Entry(form, textvariable=self.auto_bt_confidence_var, width=10).grid(row=0, column=1, sticky="ew", pady=(0, 8))
            ttk.Label(form, text="Risk %", style="Body.TLabel").grid(row=0, column=2, sticky="w", padx=(10, 0), pady=(0, 8))
            ttk.Entry(form, textvariable=self.auto_bt_risk_var, width=10).grid(row=0, column=3, sticky="ew", pady=(0, 8))
            ttk.Label(form, text="Lot mode", style="Body.TLabel").grid(row=0, column=4, sticky="w", padx=(10, 0), pady=(0, 8))
            ttk.Combobox(form, textvariable=self.auto_bt_lot_mode_var, values=("Auto", "Fixed"), state="readonly", width=10).grid(row=0, column=5, sticky="ew", pady=(0, 8))
            ttk.Label(form, text="Lot size", style="Body.TLabel").grid(row=0, column=6, sticky="w", padx=(10, 0), pady=(0, 8))
            ttk.Entry(form, textvariable=self.auto_bt_lot_size_var, width=10).grid(row=0, column=7, sticky="ew", pady=(0, 8))
            ttk.Label(form, text="Blend", style="Body.TLabel").grid(row=0, column=8, sticky="w", padx=(10, 0), pady=(0, 8))
            ttk.Entry(form, textvariable=self.auto_bt_blend_var, width=10).grid(row=0, column=9, sticky="ew", pady=(0, 8))

            ttk.Label(form, text="Start date", style="Body.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 0))
            start_frame = ttk.Frame(form, style="CardInner.TFrame")
            start_frame.grid(row=1, column=1, columnspan=2, sticky="ew", pady=(2, 0))
            start_frame.grid_columnconfigure(0, weight=1)
            ttk.Entry(start_frame, textvariable=self.auto_bt_start_date_var, width=12).grid(row=0, column=0, sticky="ew")
            ttk.Button(
                start_frame,
                text="…",
                style="TinyNeutral.TButton",
                width=2,
                command=lambda: self._open_date_picker(self.auto_bt_start_date_var, "Auto Backtest start date"),
            ).grid(row=0, column=1, padx=(4, 2))

            ttk.Label(form, text="End date", style="Body.TLabel").grid(row=1, column=3, sticky="w", padx=(10, 0), pady=(2, 0))
            end_frame = ttk.Frame(form, style="CardInner.TFrame")
            end_frame.grid(row=1, column=4, columnspan=2, sticky="ew", pady=(2, 0))
            end_frame.grid_columnconfigure(0, weight=1)
            ttk.Entry(end_frame, textvariable=self.auto_bt_end_date_var, width=12).grid(row=0, column=0, sticky="ew")
            ttk.Button(
                end_frame,
                text="…",
                style="TinyNeutral.TButton",
                width=2,
                command=lambda: self._open_date_picker(self.auto_bt_end_date_var, "Auto Backtest end date"),
            ).grid(row=0, column=1, padx=(4, 2))

            engine_frame = ttk.Frame(form, style="CardInner.TFrame")
            engine_frame.grid(row=1, column=6, columnspan=4, sticky="w", padx=(10, 0), pady=(2, 0))
            ttk.Label(engine_frame, text="Run:", style="Body.TLabel").pack(side="left", padx=(0, 8))
            ttk.Checkbutton(engine_frame, text="Python", variable=self.auto_bt_run_python_var).pack(side="left", padx=(0, 8))
            ttk.Checkbutton(engine_frame, text="MT5", variable=self.auto_bt_run_mt5_var).pack(side="left", padx=(0, 8))

            ttk.Label(form, text="Model artifact", style="Body.TLabel").grid(row=2, column=0, sticky="w", pady=(8, 0))
            self.auto_bt_model_combo = ttk.Combobox(
                form,
                textvariable=self.auto_bt_model_var,
                values=model_options,
                state="readonly",
            )
            self.auto_bt_model_combo.grid(row=2, column=1, columnspan=7, sticky="ew", pady=(8, 0))
            ttk.Button(
                form,
                text=self._with_icon("↻", "Models"),
                style="Neutral.TButton",
                command=self._refresh_auto_backtest_model_options,
            ).grid(row=2, column=8, columnspan=2, sticky="ew", padx=(10, 0), pady=(8, 0))

            ttk.Button(form, text=self._with_icon("+", "Додати"), style="Accent.TButton", command=self._add_auto_backtest_step_from_dialog).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
            ttk.Button(form, text=self._with_icon("↻", "Оновити вибраний"), style="Neutral.TButton", command=self._update_selected_auto_backtest_step_from_dialog).grid(row=3, column=2, columnspan=2, sticky="ew", padx=(10, 0), pady=(8, 0))
            ttk.Button(form, text=self._with_icon("✕", "Видалити"), style="Neutral.TButton", command=self._delete_selected_auto_backtest_steps).grid(row=3, column=4, columnspan=2, sticky="ew", padx=(10, 0), pady=(8, 0))
            ttk.Button(form, text=self._with_icon("▶", "Старт"), style="Accent.TButton", command=self._start_auto_backtest_queue).grid(row=3, column=6, columnspan=2, sticky="ew", padx=(10, 0), pady=(8, 0))
            ttk.Button(form, text=self._with_icon("×", "Закрити"), style="Quiet.TButton", command=self._close_auto_backtest_dialog).grid(row=3, column=8, columnspan=2, sticky="ew", padx=(10, 0), pady=(8, 0))

            table_card = ttk.Frame(container, style="Card.TFrame", padding=12)
            table_card.grid(row=3, column=0, sticky="nsew")
            table_card.grid_columnconfigure(0, weight=1)
            table_card.grid_rowconfigure(1, weight=1)
            ttk.Label(table_card, text="Черга автобектестів", style="CardSubHeading.TLabel").grid(row=0, column=0, sticky="w")
            self.auto_backtest_tree = self._build_tree(
                table_card,
                ["test", "model", "start", "end", "confidence", "risk", "lot_mode", "lot_size", "blend", "runs"],
                {
                    "test": 70,
                    "model": 150,
                    "start": 110,
                    "end": 110,
                    "confidence": 120,
                    "risk": 100,
                    "lot_mode": 110,
                    "lot_size": 110,
                    "blend": 100,
                    "runs": 240,
                },
                use_grid=True,
                grid_row=1,
            )
            self.auto_backtest_tree.bind("<<TreeviewSelect>>", lambda _event: self._load_selected_auto_backtest_step_to_form())

            if not self.auto_backtest_steps:
                self._add_auto_backtest_step(
                    confidence=self.entry_confidence_threshold_var.get(),
                    risk_percent=self.risk_percent_var.get(),
                    lot_mode=self.lot_mode_var.get(),
                    lot_size=self.fixed_lot_var.get(),
                    blend=self.mamba3_blend_weight_var.get() if self._is_mamba3_runtime_context() else self.wsl_mamba2_blend_weight_var.get(),
                    start_date=self.start_date_var.get(),
                    end_date=self.end_date_var.get(),
                    model_label=self.auto_bt_model_var.get(),
                    run_python=True,
                    run_mt5=True,
                    show_errors=False,
                )
            self._refresh_auto_backtest_tree()

    def _close_auto_backtest_dialog(self) -> None:
            if self.auto_backtest_window is not None and self.auto_backtest_window.winfo_exists():
                self.auto_backtest_window.destroy()
            self.auto_backtest_window = None
            self.auto_backtest_tree = None
            self.auto_bt_model_combo = None

    def _add_auto_backtest_step_from_dialog(self) -> None:
            self._add_auto_backtest_step(
                confidence=self.auto_bt_confidence_var.get(),
                risk_percent=self.auto_bt_risk_var.get(),
                lot_mode=self.auto_bt_lot_mode_var.get(),
                lot_size=self.auto_bt_lot_size_var.get(),
                blend=self.auto_bt_blend_var.get(),
                start_date=self.auto_bt_start_date_var.get(),
                end_date=self.auto_bt_end_date_var.get(),
                model_label=self.auto_bt_model_var.get(),
                run_python=self.auto_bt_run_python_var.get(),
                run_mt5=self.auto_bt_run_mt5_var.get(),
                show_errors=True,
            )

    def _load_selected_auto_backtest_step_to_form(self) -> None:
            tree = self.auto_backtest_tree
            if tree is None:
                return
            selection = tree.selection()
            if not selection:
                return
            try:
                index = int(tree.item(selection[0], "values")[0]) - 1
            except (IndexError, TypeError, ValueError):
                return
            if not (0 <= index < len(self.auto_backtest_steps)):
                return
            step = self.auto_backtest_steps[index]
            self.auto_bt_confidence_var.set(f"{float(step.get('confidence', 0.0)):.2f}")
            self.auto_bt_risk_var.set(f"{float(step.get('risk_percent', 0.0)):.2f}")
            self.auto_bt_lot_mode_var.set(str(step.get("lot_mode", "auto")).capitalize())
            self.auto_bt_lot_size_var.set(f"{float(step.get('lot_size', 0.0)):.2f}")
            self.auto_bt_blend_var.set(f"{float(step.get('blend', 0.0)):.2f}")
            self.auto_bt_start_date_var.set(str(step.get("start_date", "") or ""))
            self.auto_bt_end_date_var.set(str(step.get("end_date", "") or ""))
            model_label = str(step.get("model_label", "") or self._auto_backtest_current_model_label())
            if model_label not in [self._auto_backtest_current_model_label(), *self.auto_backtest_model_records.keys()]:
                self._refresh_auto_backtest_model_options()
            self.auto_bt_model_var.set(model_label if model_label in [self._auto_backtest_current_model_label(), *self.auto_backtest_model_records.keys()] else self._auto_backtest_current_model_label())
            self.auto_bt_run_python_var.set(bool(step.get("run_python", True)))
            self.auto_bt_run_mt5_var.set(bool(step.get("run_mt5", True)))

    def _update_selected_auto_backtest_step_from_dialog(self) -> None:
            tree = self.auto_backtest_tree
            if tree is None:
                return
            selection = tree.selection()
            if len(selection) != 1:
                messagebox.showwarning("Автобектест", "Вибери рівно один тест у черзі, який треба оновити.")
                return
            try:
                index = int(tree.item(selection[0], "values")[0]) - 1
            except (IndexError, TypeError, ValueError):
                messagebox.showwarning("Автобектест", "Не вдалося визначити вибраний тест.")
                return
            if not (0 <= index < len(self.auto_backtest_steps)):
                return
            if not self._add_auto_backtest_step(
                confidence=self.auto_bt_confidence_var.get(),
                risk_percent=self.auto_bt_risk_var.get(),
                lot_mode=self.auto_bt_lot_mode_var.get(),
                lot_size=self.auto_bt_lot_size_var.get(),
                blend=self.auto_bt_blend_var.get(),
                start_date=self.auto_bt_start_date_var.get(),
                end_date=self.auto_bt_end_date_var.get(),
                model_label=self.auto_bt_model_var.get(),
                run_python=self.auto_bt_run_python_var.get(),
                run_mt5=self.auto_bt_run_mt5_var.get(),
                show_errors=True,
            ):
                return
            updated_step = self.auto_backtest_steps.pop()
            self.auto_backtest_steps[index] = updated_step
            self._refresh_auto_backtest_tree()
            children = tree.get_children()
            if 0 <= index < len(children):
                tree.selection_set(children[index])
                tree.focus(children[index])

    def _add_auto_backtest_step(
            self,
            *,
            confidence: object,
            risk_percent: object,
            lot_mode: object,
            lot_size: object,
            blend: object,
            start_date: object = "",
            end_date: object = "",
            model_label: object = "",
            run_python: object = True,
            run_mt5: object = True,
            show_errors: bool,
        ) -> bool:
            try:
                confidence_value = float(str(confidence).strip().replace(",", "."))
                risk_value = float(str(risk_percent).strip().replace(",", "."))
                lot_size_value = float(str(lot_size).strip().replace(",", "."))
                blend_value = float(str(blend).strip().replace(",", "."))
            except (TypeError, ValueError):
                if show_errors:
                    messagebox.showerror("Автобектест", "Confidence, Risk, Lot size і Blend мають бути числами.")
                return False
            lot_mode_value = str(lot_mode or "Auto").strip().lower()
            if lot_mode_value not in {"auto", "fixed"}:
                if show_errors:
                    messagebox.showerror("Автобектест", "Lot mode має бути Auto або Fixed.")
                return False
            if not (0.0 <= confidence_value <= 1.0):
                if show_errors:
                    messagebox.showerror("Автобектест", "Confidence має бути від 0.00 до 1.00.")
                return False
            if not (0.0 < risk_value <= 100.0):
                if show_errors:
                    messagebox.showerror("Автобектест", "Risk % має бути більше 0 і не більше 100.")
                return False
            if lot_size_value <= 0:
                if show_errors:
                    messagebox.showerror("Автобектест", "Lot size має бути більше 0.")
                return False
            if not (0.0 <= blend_value <= 1.0):
                if show_errors:
                    messagebox.showerror("Автобектест", "Blend має бути від 0.00 до 1.00.")
                return False
            start_date_value = str(start_date or "").strip()
            end_date_value = str(end_date or "").strip()
            if bool(start_date_value) != bool(end_date_value):
                if show_errors:
                    messagebox.showerror("Автобектест", "Заповни Start date і End date разом або залиш обидва порожніми.")
                return False
            if start_date_value and end_date_value:
                try:
                    start_value = date.fromisoformat(start_date_value)
                    end_value = date.fromisoformat(end_date_value)
                except ValueError:
                    if show_errors:
                        messagebox.showerror("Автобектест", "Дати мають бути у форматі YYYY-MM-DD.")
                    return False
                if end_value < start_value:
                    if show_errors:
                        messagebox.showerror("Автобектест", "End date має бути не раніше Start date.")
                    return False
            run_python_value = bool(run_python)
            run_mt5_value = bool(run_mt5)
            if not run_python_value and not run_mt5_value:
                if show_errors:
                    messagebox.showerror("Автобектест", "Вибери хоча б один engine: Python або MT5.")
                return False
            run_label = "Python + MT5" if run_python_value and run_mt5_value else ("Python" if run_python_value else "MT5")
            model_snapshot = self._auto_backtest_model_snapshot(model_label)

            self.auto_backtest_steps.append(
                {
                    "confidence": confidence_value,
                    "risk_percent": risk_value,
                    "lot_mode": lot_mode_value,
                    "lot_size": lot_size_value,
                    "blend": blend_value,
                    "start_date": start_date_value,
                    "end_date": end_date_value,
                    **model_snapshot,
                    "run_python": run_python_value,
                    "run_mt5": run_mt5_value,
                    "runs": run_label,
                }
            )
            self._refresh_auto_backtest_tree()
            return True

    def _refresh_auto_backtest_tree(self) -> None:
            tree = self.auto_backtest_tree
            if tree is None:
                return
            for item_id in tree.get_children():
                tree.delete(item_id)
            for index, step in enumerate(self.auto_backtest_steps, start=1):
                model_id = str(step.get("model_id", "") or "-")
                model_symbol = str(step.get("model_symbol", "") or "").strip()
                model_family = str(step.get("model_family", "") or "").strip()
                model_text = "Current" if not str(step.get("model_status_file", "") or "").strip() else f"{model_id} {model_symbol} {model_family}".strip()
                tree.insert(
                    "",
                    tk.END,
                    values=(
                        index,
                        model_text,
                        str(step.get("start_date", "") or "-"),
                        str(step.get("end_date", "") or "-"),
                        f"{float(step.get('confidence', 0.0)):.2f}",
                        f"{float(step.get('risk_percent', 0.0)):.2f}%",
                        str(step.get("lot_mode", "auto")).capitalize(),
                        f"{float(step.get('lot_size', 0.0)):.2f}",
                        f"{float(step.get('blend', 0.0)):.2f}",
                        str(step.get("runs", "Python + MT5")),
                    ),
                )

    def _delete_selected_auto_backtest_steps(self) -> None:
            tree = self.auto_backtest_tree
            if tree is None:
                return
            selected_indices: list[int] = []
            for item_id in tree.selection():
                values = tree.item(item_id, "values")
                if not values:
                    continue
                try:
                    selected_indices.append(int(values[0]) - 1)
                except (TypeError, ValueError):
                    continue
            if not selected_indices:
                messagebox.showwarning("Автобектест", "Вибери один або кілька тестів для видалення.")
                return
            for index in sorted(set(selected_indices), reverse=True):
                if 0 <= index < len(self.auto_backtest_steps):
                    del self.auto_backtest_steps[index]
            self._refresh_auto_backtest_tree()

    def _apply_auto_backtest_step_runtime_settings(self, step: dict[str, object]) -> None:
            risk_fraction = max(0.0, float(step.get("risk_percent", 0.0) or 0.0) / 100.0)
            confidence = max(0.0, min(float(step.get("confidence", 0.0) or 0.0), 1.0))
            lot_mode = str(step.get("lot_mode", "auto") or "auto").lower()
            lot_size = max(0.01, float(step.get("lot_size", 0.01) or 0.01))
            blend = max(0.0, min(float(step.get("blend", 0.0) or 0.0), 1.0))

            self.config.risk_per_trade = risk_fraction
            self.app.config.risk_per_trade = risk_fraction
            self.app.risk_manager.risk_per_trade = risk_fraction
            self.app.mt5_tester.risk_manager.risk_per_trade = risk_fraction
            self.config.entry_confidence_threshold = confidence
            self.app.config.entry_confidence_threshold = confidence
            self.app.risk_manager.entry_confidence_threshold = confidence
            self.app.mt5_tester.risk_manager.entry_confidence_threshold = confidence
            self.config.backtest_lot_mode = lot_mode
            self.app.config.backtest_lot_mode = lot_mode
            self.config.backtest_fixed_lot = lot_size
            self.app.config.backtest_fixed_lot = lot_size
            if self._is_mamba3_runtime_context():
                self.config.mamba3_blend_weight = blend
                self.app.config.mamba3_blend_weight = blend
                self.config.backtest_mamba3_blend_weight = blend
                self.app.config.backtest_mamba3_blend_weight = blend
                self.mamba3_blend_weight_var.set(f"{blend:.2f}")
                self._refresh_mamba3_blend_applied_label()
            else:
                self.config.wsl_mamba2_blend_weight = blend
                self.app.config.wsl_mamba2_blend_weight = blend
                self.wsl_mamba2_blend_weight_var.set(f"{blend:.2f}")
                self._refresh_mamba2_blend_applied_label()

    def _start_auto_backtest_queue(self) -> None:
            self._sync_layer_toggles_to_config()
            symbols = self._selected_symbols()
            if len(symbols) != 1:
                messagebox.showwarning("Автобектест", "Для Автобектесту вибери рівно один символ, бо MT5 tester працює з одним символом за раз.")
                return
            settings = self._validated_settings()
            if settings is None or self._is_worker_busy():
                return
            if not self.auto_backtest_steps:
                messagebox.showwarning("Автобектест", "Додай хоча б один тест у чергу.")
                return
            self._persist_session_settings(show_message=False)
            self._auto_prepare_selected_sequence_runtime("auto backtest")

            symbol = symbols[0]
            steps = [dict(step) for step in self.auto_backtest_steps]
            bars = int(settings["bars"])
            timeframe = self.timeframe_var.get()
            start_date = str(settings["start_date"])
            end_date = str(settings["end_date"])
            initial_deposit = float(settings["initial_deposit"])

            def job() -> None:
                total_jobs = max(
                    sum((1 if bool(step.get("run_python", True)) else 0) + (1 if bool(step.get("run_mt5", True)) else 0) for step in steps),
                    1,
                )
                completed_jobs = 0
                try:
                    for index, step in enumerate(steps, start=1):
                        run_python = bool(step.get("run_python", True))
                        run_mt5 = bool(step.get("run_mt5", True))
                        step_job_count = (1 if run_python else 0) + (1 if run_mt5 else 0)
                        try:
                            applied_model = self._apply_trained_model_record_for_auto_backtest(step)
                        except Exception as exc:
                            model_text = str(step.get("model_id", "") or "-")
                            self.event_queue.put(
                                {
                                    "type": "error",
                                    "message": f"Автобектест skipped model artifact {model_text}: {exc}",
                                    "silent": True,
                                }
                            )
                            completed_jobs += step_job_count
                            self.event_queue.put(
                                {
                                    "type": "progress",
                                    "mode": "auto_backtest",
                                    "percent": completed_jobs / total_jobs * 100.0,
                                    "message": f"Автобектест progress: {completed_jobs}/{total_jobs}",
                                }
                            )
                            continue
                        self._apply_auto_backtest_step_runtime_settings(step)
                        step_symbol = str((applied_model or {}).get("symbol", "") or step.get("model_symbol", "") or symbol).strip()
                        step_timeframe = str((applied_model or {}).get("timeframe", "") or step.get("model_timeframe", "") or timeframe).strip().upper()
                        step_start_date = str(step.get("start_date", "") or start_date).strip()
                        step_end_date = str(step.get("end_date", "") or end_date).strip()
                        model_text = str(step.get("model_id", "") or "-")
                        step_label = (
                            f"test {index}/{len(steps)} | model={model_text} | symbol={step_symbol} {step_timeframe} | "
                            f"conf={float(step['confidence']):.2f} | "
                            f"risk={float(step['risk_percent']):.2f}% | lot={step['lot_mode']}/{float(step['lot_size']):.2f} | "
                            f"blend={float(step['blend']):.2f} | period={step_start_date or '-'}..{step_end_date or '-'}"
                        )
                        if applied_model is not None:
                            self.event_queue.put(
                                {
                                    "type": "status",
                                    "message": (
                                        "Автобектест model artifact applied: "
                                        f"{model_text} | {step_symbol} {step_timeframe} | "
                                        f"{applied_model.get('stack_family', '-')}/{self._suggest_scenario_for_model(applied_model)}"
                                    ),
                                }
                            )
                        if run_python:
                            self.event_queue.put({"type": "status", "message": f"Автобектест Python started: {step_label}"})
                            try:
                                self.app.run_backtest(
                                    [step_symbol],
                                    step_timeframe,
                                    bars,
                                    start_date=step_start_date,
                                    end_date=step_end_date,
                                    initial_deposit=initial_deposit,
                                    lot_mode=str(step["lot_mode"]),
                                    fixed_lot=float(step["lot_size"]),
                                    entry_confidence_threshold=float(step["confidence"]),
                                    progress_callback=self.event_queue.put,
                                )
                            except Exception as exc:
                                self.event_queue.put({"type": "error", "message": f"Автобектест Python failed ({step_label}): {exc}", "silent": True})
                            completed_jobs += 1
                            self.event_queue.put(
                                {
                                    "type": "progress",
                                    "mode": "auto_backtest",
                                    "percent": completed_jobs / total_jobs * 100.0,
                                    "message": f"Автобектест progress: {completed_jobs}/{total_jobs}",
                                }
                            )

                        if run_mt5:
                            self.event_queue.put({"type": "status", "message": f"Автобектест MT5 started: {step_label}"})
                            try:
                                self.app.run_mt5_backtest(
                                    symbol=step_symbol,
                                    timeframe=step_timeframe,
                                    bars=bars,
                                    start_date=step_start_date,
                                    end_date=step_end_date,
                                    initial_deposit=initial_deposit,
                                    lot_mode=str(step["lot_mode"]),
                                    fixed_lot=float(step["lot_size"]),
                                    visual=False,
                                    shutdown_terminal=False,
                                    entry_confidence_threshold=float(step["confidence"]),
                                    progress_callback=self.event_queue.put,
                                )
                            except Exception as exc:
                                self.event_queue.put({"type": "error", "message": f"Автобектест MT5 failed ({step_label}): {exc}", "silent": True})
                            completed_jobs += 1
                            self.event_queue.put(
                                {
                                    "type": "progress",
                                    "mode": "auto_backtest",
                                    "percent": completed_jobs / total_jobs * 100.0,
                                    "message": f"Автобектест progress: {completed_jobs}/{total_jobs}",
                                }
                            )
                    engines = sorted({str(step.get("runs", "Python + MT5")) for step in steps})
                    self.event_queue.put({"type": "status", "message": f"Автобектест finished: {len(steps)} tests | engines={', '.join(engines)} | symbol={symbol}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "auto_backtest"})

            self._launch_worker(job, mode="auto_backtest")
            self.mode_var.set("Auto Backtest")
            self.status_var.set(f"Автобектест started for {symbol}: {len(steps)} tests")
            self._append_log(
                f"Автобектест queued | symbol={symbol} | tf={timeframe} | tests={len(steps)} | "
                f"period={start_date or '-'}..{end_date or '-'} | deposit={initial_deposit:.2f}"
            )

    def _run_dual_backtest(self) -> None:
            self._sync_layer_toggles_to_config()
            symbols = self._selected_symbols()
            if len(symbols) != 1:
                messagebox.showwarning("Python + MT5 Backtest", "Select exactly one symbol for the combined Python + MT5 test.")
                return
            settings = self._validated_settings()
            if settings is None or self._is_worker_busy():
                return
            self._persist_session_settings(show_message=False)
            self._auto_prepare_selected_sequence_runtime("dual backtest")

            symbol = symbols[0]
            timeframe = self.timeframe_var.get()
            bars = int(settings["bars"])
            start_date = str(settings["start_date"])
            end_date = str(settings["end_date"])
            initial_deposit = float(settings["initial_deposit"])
            lot_mode = str(settings["lot_mode"])
            fixed_lot = float(settings["fixed_lot"])

            def job() -> dict[str, object]:
                failures: list[str] = []
                python_result: object = None
                mt5_result: object = None
                try:
                    self.event_queue.put(
                        {
                            "type": "progress",
                            "mode": "dual_backtest",
                            "percent": 5.0,
                            "message": f"Dual backtest: preparing Python replay for {symbol}",
                        }
                    )
                    try:
                        python_result = self.app.run_backtest(
                            [symbol],
                            timeframe,
                            bars,
                            start_date=start_date,
                            end_date=end_date,
                            initial_deposit=initial_deposit,
                            lot_mode=lot_mode,
                            fixed_lot=fixed_lot,
                            progress_callback=self.event_queue.put,
                        )
                        self.event_queue.put({"type": "status", "message": f"Dual backtest: Python finished for {symbol}"})
                    except Exception as exc:
                        failures.append(f"Python: {exc}")
                        self.event_queue.put({"type": "error", "message": f"Dual backtest Python failed: {exc}", "silent": True})

                    python_failure_text = " | ".join(failures)
                    block_mt5_after_python_failure = any(
                        marker in python_failure_text
                        for marker in (
                            "Backtest signal integrity failed",
                            "feature_contract_hash_mismatch",
                            "feature_contract_schema_failed",
                            "Missing CatBoost inference features",
                        )
                    )
                    if block_mt5_after_python_failure:
                        self.event_queue.put(
                            {
                                "type": "progress",
                                "mode": "dual_backtest",
                                "percent": 100.0,
                                "message": f"Dual backtest: MT5 skipped because Python signal integrity failed for {symbol}",
                            }
                        )
                    else:
                        self.event_queue.put(
                            {
                                "type": "progress",
                                "mode": "dual_backtest",
                                "percent": 55.0,
                                "message": f"Dual backtest: preparing MT5 tester for {symbol}",
                            }
                        )
                        try:
                            mt5_result = self.app.run_mt5_backtest(
                                symbol=symbol,
                                timeframe=timeframe,
                                bars=bars,
                                start_date=start_date,
                                end_date=end_date,
                                initial_deposit=initial_deposit,
                                lot_mode=lot_mode,
                                fixed_lot=fixed_lot,
                                visual=False,
                                shutdown_terminal=False,
                                progress_callback=self.event_queue.put,
                            )
                            self.event_queue.put({"type": "status", "message": f"Dual backtest: MT5 finished for {symbol}"})
                        except Exception as exc:
                            failures.append(f"MT5: {exc}")
                            self.event_queue.put({"type": "error", "message": f"Dual backtest MT5 failed: {exc}", "silent": True})

                    final_message = (
                        f"Dual backtest finished for {symbol}"
                        if not failures
                        else f"Dual backtest finished with issues for {symbol}: {' | '.join(failures)}"
                    )
                    self.event_queue.put(
                        {
                            "type": "progress",
                            "mode": "dual_backtest",
                            "percent": 100.0,
                            "message": final_message,
                        }
                    )
                    self.event_queue.put({"type": "status", "message": final_message})
                    label = (
                        f"{self.app.config.normalized_stack_family()}_{symbol}_{timeframe}_"
                        f"{start_date.replace('-', '')}_{end_date.replace('-', '')}"
                    )
                    parity_dir = Path(self.app.root) / "outputs" / "parity"
                    decision_dir = Path(self.app.root) / "outputs" / "decision_reports"
                    latest_decision = sorted(
                        decision_dir.glob(f"decision_{label}_*.json"),
                        key=lambda path: path.stat().st_mtime,
                        reverse=True,
                    )
                    return {
                        "status": "finished_with_issues" if failures else "finished",
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "stack_family": self.app.config.normalized_stack_family(),
                        "scenario": str(getattr(self.app.config, "selected_stack_scenario", "") or ""),
                        "start_date": start_date,
                        "end_date": end_date,
                        "failures": failures,
                        "python_result": python_result,
                        "mt5_result": mt5_result,
                        "python_parity_path": str((parity_dir / f"python_backtest_{label}.json").resolve()),
                        "mt5_export_path": str((parity_dir / f"mt5_export_{label}.json").resolve()),
                        "parity_compare_path": str((parity_dir / f"compare_{label}.json").resolve()),
                        "decision_report_path": str(latest_decision[0].resolve()) if latest_decision else "",
                    }
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "dual_backtest", "job_id": self.current_job_id or ""})

            self._launch_worker(job, mode="dual_backtest")
            self.mode_var.set("Dual Backtest")
            self.status_var.set(f"Python + MT5 backtest started for {symbol}")
            self._append_log(
                f"Dual backtest queued for {symbol} | tf={timeframe} | bars={bars} | "
                f"period={start_date or '-'}..{end_date or '-'} | deposit={initial_deposit:.2f} | "
                f"lot_mode={lot_mode} | fixed_lot={fixed_lot:.2f} | MT5 visual=OFF"
            )

    def _run_backtest(self) -> None:
            self._append_log("DIAG: _run_backtest called")
            self._sync_layer_toggles_to_config()
            symbols = self._selected_symbols()
            if not symbols:
                messagebox.showwarning("Backtest", "Select at least one symbol.")
                return
            settings = self._validated_settings()
            if settings is None or self._is_worker_busy():
                return
            self._persist_session_settings(show_message=False)
            self._auto_prepare_selected_sequence_runtime("python backtest")

            bars = int(settings["bars"])
            refresh_seconds = int(settings["refresh_seconds"])

            def job() -> None:
                try:
                    self.app.run_backtest(
                        symbols,
                        self.timeframe_var.get(),
                        bars,
                        start_date=str(settings["start_date"]),
                        end_date=str(settings["end_date"]),
                        initial_deposit=float(settings["initial_deposit"]),
                        lot_mode=str(settings["lot_mode"]),
                        fixed_lot=float(settings["fixed_lot"]),
                        progress_callback=self.event_queue.put,
                    )
                    self.event_queue.put({"type": "status", "message": "Backtest finished"})
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Backtest failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "backtest"})

            self._launch_worker(job, mode="backtest")
            self.mode_var.set("Backtest")
            self.status_var.set(f"Backtest started for {', '.join(symbols)}")
            self._append_log(
                f"Backtest queued for {', '.join(symbols)} | tf={self.timeframe_var.get()} | "
                f"bars={bars} | period={settings['start_date'] or '-'}..{settings['end_date'] or '-'} | "
                f"engine={self.backtest_engine_var.get().strip() or 'custom_event'} | "
                f"execution={self.backtest_execution_mode_var.get().strip() or 'm1_replay'}/"
                f"{self.backtest_execution_timeframe_var.get().strip() or 'M1'} | "
                f"close_on_flat={'ON' if settings.get('backtest_close_on_flat_signal') else 'OFF'} | "
                f"deposit={float(settings['initial_deposit']):.2f} | lot_mode={settings['lot_mode']} | "
                f"fixed_lot={float(settings['fixed_lot']):.2f}"
            )
            _ = refresh_seconds

    def _run_backtest_primary(self) -> None:
            if not bool(self.job_queue_primary_mode_var.get()):
                self._run_backtest()
                return
            job_id = self._queue_python_backtest()
            if job_id:
                self._process_local_job_queue_until_idle(reason="python_backtest")

    def _queue_python_backtest(self) -> str | None:
            self._sync_layer_toggles_to_config()
            symbols = self._selected_symbols()
            if not symbols:
                messagebox.showwarning("Backtest Queue", "Select at least one symbol.")
                return None
            settings = self._validated_settings()
            if settings is None:
                return None
            self._persist_session_settings(show_message=False)
            payload = {
                "symbols": symbols,
                "timeframe": self.timeframe_var.get(),
                "bars": int(settings["bars"]),
                "start_date": str(settings["start_date"]),
                "end_date": str(settings["end_date"]),
                "initial_deposit": float(settings["initial_deposit"]),
                "backtest_engine": self.backtest_engine_var.get().strip() or "custom_event",
                "backtest_execution_mode": self.backtest_execution_mode_var.get().strip() or "m1_replay",
                "backtest_execution_timeframe": self.backtest_execution_timeframe_var.get().strip() or "M1",
                "lot_mode": str(settings["lot_mode"]),
                "fixed_lot": float(settings["fixed_lot"]),
            }
            try:
                root_path = Path(getattr(self.app, "root", Path.cwd()))
                queued = LocalJobClient.from_root(root_path).enqueue_backtest(payload)
            except Exception as exc:
                messagebox.showerror("Backtest Queue", f"Cannot queue Python backtest:\n{exc}")
                return None
            job_id = str(queued.get("job_id", "") or "-")
            self.status_var.set(f"Python backtest queued: {job_id}")
            self.mode_var.set("Queued Backtest")
            self._append_log(
                f"Python backtest queued via LocalJobClient | job={job_id} | symbols={', '.join(symbols)} | "
                f"tf={payload['timeframe']} | period={payload['start_date'] or '-'}..{payload['end_date'] or '-'} | "
                f"engine={payload['backtest_engine']} | worker=run_job_worker.bat"
            )
            self._refresh_task_monitor()
            return job_id

    def _process_local_job_queue_once(self) -> None:
            if self._is_worker_busy():
                return

            def job() -> None:
                processed_kind = ""
                processed_status = ""
                try:
                    root_path = Path(getattr(self.app, "root", Path.cwd()))
                    result = JobWorker.from_root(root_path).process_once(limit=1)
                    processed = list(result.get("processed", []) or [])
                    if processed:
                        first = dict(processed[0])
                        processed_kind = str(first.get("kind", "") or "")
                        processed_status = str(first.get("status", "") or "")
                        self.event_queue.put(
                            {
                                "type": "status",
                                "message": (
                                    f"Local queue processed: {first.get('kind', '-')} "
                                    f"{first.get('job_id', '-')} -> {first.get('status', '-')}"
                                ),
                            }
                        )
                    else:
                        self.event_queue.put({"type": "status", "message": "Local queue is idle: no queued jobs found."})
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Local queue worker failed: {exc}"})
                finally:
                    self.event_queue.put(
                        {
                            "type": "job_done",
                            "mode": "local_job_queue",
                            "processed_kind": processed_kind,
                            "processed_status": processed_status,
                        }
                    )

            self._launch_worker(job, mode="local_job_queue")
            self.mode_var.set("Job Queue")
            self.status_var.set("Processing one queued local job...")
            self._append_log("Local job queue processing started | limit=1")

    def _sync_post_job_artifacts(self, *, processed_kinds: set[str], source: str) -> None:
            """Refresh only the UI artifacts affected by completed local jobs."""
            normalized = {str(kind or "").strip() for kind in processed_kinds if str(kind or "").strip()}
            if not normalized:
                return
            if "backtest" in normalized:
                try:
                    appended = self._append_recent_history_to_backtest_tree(limit=24)
                    if appended:
                        self._append_log(f"{source}: imported {appended} recent backtest row(s).")
                    else:
                        self._append_log(f"{source}: no new backtest rows were found in history yet.")
                except Exception as exc:
                    self._append_log(f"{source}: backtest history refresh skipped: {exc}")
                try:
                    self._schedule_leaderboard_refresh(silent=True, delay_ms=1200)
                except Exception:
                    pass
            if "training_run" in normalized:
                try:
                    self._refresh_trained_models_catalog_if_visible()
                except Exception as exc:
                    self._append_log(f"{source}: queued training model refresh skipped: {exc}")
                try:
                    self._schedule_task_monitor_refresh(delay_ms=1200)
                except Exception:
                    pass
                try:
                    self._refresh_symbol_model_status()
                except Exception:
                    pass

    def _process_local_job_queue_until_idle(self, *, reason: str = "manual") -> None:
            if self._is_worker_busy():
                return
            self.stop_event.clear()
            self.training_stop_event.clear()
            self.night_queue_stop_after_current.clear()

            def job() -> None:
                processed_summary: list[dict[str, str]] = []
                try:
                    root_path = Path(getattr(self.app, "root", Path.cwd()))
                    worker = JobWorker.from_root(root_path)
                    while not self.stop_event.is_set() and not self.training_stop_event.is_set():
                        result = worker.process_once(limit=1)
                        processed = list(result.get("processed", []) or [])
                        if not processed:
                            if not processed_summary:
                                self.event_queue.put({"type": "status", "message": "Local queue is idle: no queued jobs found."})
                            break
                        first = dict(processed[0])
                        row = {
                            "job_id": str(first.get("job_id", "") or ""),
                            "kind": str(first.get("kind", "") or ""),
                            "status": str(first.get("status", "") or ""),
                        }
                        processed_summary.append(row)
                        self.event_queue.put(
                            {
                                "type": "status",
                                "message": (
                                    f"Local queue processed {len(processed_summary)}: "
                                    f"{row['kind'] or '-'} {row['job_id'] or '-'} -> {row['status'] or '-'}"
                                ),
                            }
                        )
                        if self.night_queue_stop_after_current.is_set():
                            self.event_queue.put(
                                {
                                    "type": "status",
                                    "message": f"Local queue loop stopped after current job ({len(processed_summary)} processed).",
                                }
                            )
                            break
                    if self.stop_event.is_set() or self.training_stop_event.is_set():
                        self.event_queue.put(
                            {
                                "type": "status",
                                "message": f"Local queue loop received stop request after {len(processed_summary)} job(s).",
                            }
                        )
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Local queue loop failed: {exc}"})
                finally:
                    self.event_queue.put(
                        {
                            "type": "job_done",
                            "mode": "local_job_queue_loop",
                            "processed_summary": processed_summary,
                        }
                    )

            self._launch_worker(job, mode="local_job_queue_loop")
            self.mode_var.set("Job Queue")
            self.status_var.set("Processing queued local jobs...")
            self._append_log(f"Local job queue loop started | reason={reason}")

    def _run_mt5_backtest(self) -> None:
            import logging as _rmlog
            _rmlog.getLogger("DIAG").error("DIAG: _run_mt5_backtest called")
            self._sync_layer_toggles_to_config()
            symbols = self._selected_symbols()
            if len(symbols) != 1:
                messagebox.showwarning("MT5 Tester", "For MT5 Strategy Tester select exactly one symbol.")
                return
            settings = self._validated_settings()
            if settings is None or self._is_worker_busy():
                return
            self._persist_session_settings(show_message=False)
            self._auto_prepare_selected_sequence_runtime("mt5 backtest")

            bars = int(settings["bars"])
            symbol = symbols[0]

            def job() -> None:
                try:
                    payload = self.app.run_mt5_backtest(
                        symbol=symbol,
                        timeframe=self.timeframe_var.get(),
                        bars=bars,
                        start_date=str(settings["start_date"]),
                        end_date=str(settings["end_date"]),
                        initial_deposit=float(settings["initial_deposit"]),
                        lot_mode=str(settings["lot_mode"]),
                        fixed_lot=float(settings["fixed_lot"]),
                        visual=True,
                        shutdown_terminal=False,
                        progress_callback=self.event_queue.put,
                    )
                    self.event_queue.put(
                        {
                            "type": "status",
                            "message": f"MT5 tester finished for {symbol}"
                            if dict(payload.get("stats", {}) or {})
                            else f"MT5 tester launched for {symbol}",
                        }
                    )
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"MT5 tester launch failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "mt5_backtest"})

            self._launch_worker(job, mode="mt5_backtest")
            self.mode_var.set("MT5 Tester")
            self.status_var.set(f"Preparing MT5 tester for {symbol}")
            self._append_log(
                f"MT5 tester queued for {symbol} | tf={self.timeframe_var.get()} | "
                f"bars={bars} | period={settings['start_date'] or '-'}..{settings['end_date'] or '-'} | "
                f"close_on_flat={'ON' if settings.get('backtest_close_on_flat_signal') else 'OFF'} | "
                f"deposit={float(settings['initial_deposit']):.2f} | lot_mode={settings['lot_mode']} | "
                f"fixed_lot={float(settings['fixed_lot']):.2f}"
            )

    def _run_gann_backtest(self) -> None:
            self._sync_layer_toggles_to_config()
            if not bool(self.layer_toggle_vars["enable_gann_layer"].get()):
                messagebox.showwarning("Gann Standalone", "Enable the Gann Research Layer in Layers first.")
                return
            symbols = self._selected_symbols()
            if len(symbols) != 1:
                messagebox.showwarning("Gann Standalone", "For Gann standalone test select exactly one symbol.")
                return
            settings = self._validated_settings()
            if settings is None or self._is_worker_busy():
                return
            self.gann_mode_var.set("standalone")
            self._persist_session_settings(show_message=False)

            bars = int(settings["bars"])
            symbol = symbols[0]

            def job() -> None:
                try:
                    self.app.run_gann_backtest(
                        symbol=symbol,
                        timeframe=self.timeframe_var.get(),
                        bars=bars,
                        start_date=str(settings["start_date"]),
                        end_date=str(settings["end_date"]),
                        initial_deposit=float(settings["initial_deposit"]),
                        lot_mode=str(settings["lot_mode"]),
                        fixed_lot=float(settings["fixed_lot"]),
                        progress_callback=self.event_queue.put,
                    )
                    self.event_queue.put({"type": "status", "message": f"Gann standalone backtest finished for {symbol}"})
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Gann standalone backtest failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "gann_backtest"})

            self._launch_worker(job, mode="gann_backtest")
            self.mode_var.set("Gann Backtest")
            self.status_var.set(f"Gann standalone backtest started for {symbol}")
            self._append_log(
                f"Gann standalone backtest queued for {symbol} | tf={self.timeframe_var.get()} | "
                f"bars={bars} | period={settings['start_date'] or '-'}..{settings['end_date'] or '-'} | "
                f"deposit={float(settings['initial_deposit']):.2f} | lot_mode={settings['lot_mode']} | "
                f"fixed_lot={float(settings['fixed_lot']):.2f} | modules={self.gann_modules_var.get().strip() or '-'}"
            )

    def _run_trend_scan(self) -> None:
            if self._is_worker_busy():
                return
            try:
                bars = int(self.scanner_bars_var.get().strip())
                top_n = int(self.scanner_top_n_var.get().strip())
            except ValueError:
                messagebox.showerror("Scanner", "Scanner bars and Top N must be integers.")
                return
            if bars < 220:
                messagebox.showerror("Scanner", "Use at least 220 bars so long-trend filters have enough history.")
                return
            if top_n <= 0:
                messagebox.showerror("Scanner", "Top N must be positive.")
                return
            timeframe = self.scanner_timeframe_var.get().strip() or self.config.timeframe
            search = self.scanner_filter_var.get().strip() or None

            def job() -> None:
                try:
                    rows = self.app.scan_symbol_trends(
                        timeframe=timeframe,
                        bars=bars,
                        search=search,
                        top_n=top_n,
                        progress_callback=self.event_queue.put,
                    )
                    self.event_queue.put(
                        {
                            "type": "trend_scan",
                            "rows": rows,
                            "timeframe": timeframe,
                            "bars": bars,
                            "search": search or "",
                        }
                    )
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Trend scan failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "scanner"})

            self._launch_worker(job, mode="scanner")
            self.mode_var.set("Scanner")
            self.status_var.set(f"Trend scan started on {timeframe}")
            self.scanner_status_var.set(f"Scanning MT5 symbols on {timeframe} using {bars} bars...")
            self._append_log(
                f"Trend scan queued | tf={timeframe} | bars={bars} | filter={search or '-'} | top_n={top_n}"
            )

    def _next_backtest_run_id(self) -> str:
            self.backtest_run_counter += 1
            return str(self.backtest_run_counter)

    def _session_timestamp(self) -> str:
            return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _backtest_sharpe_status(self, stats: dict[str, object]) -> str:
            status = str(stats.get("sharpe_status", "") or "").strip().lower()
            if status in {"good", "medium", "danger"}:
                return status
            try:
                sharpe = float(stats.get("sharpe_ratio", 0.0))
            except (TypeError, ValueError):
                return "danger"
            if sharpe >= 1.0:
                return "good"
            if sharpe >= 0.5:
                return "medium"
            return "danger"

    def _backtest_sharpe_text(self, stats: dict[str, object]) -> str:
            raw_value = stats.get("sharpe_ratio")
            try:
                if raw_value is None or str(raw_value).strip() == "":
                    return "-"
                return f"{float(raw_value):.2f}"
            except (TypeError, ValueError):
                return "-"

    def _backtest_metric_text(self, stats: dict[str, object], key: str) -> str:
            raw_value = stats.get(key)
            try:
                if raw_value is None or str(raw_value).strip() == "":
                    return "-"
                value = float(raw_value)
                import math
                if not math.isfinite(value):
                    return "-"
                return f"{value:.2f}"
            except (TypeError, ValueError):
                return "-"

    def _backtest_sharpe_tag(self, stats: dict[str, object]) -> str:
            return f"sharpe_{self._backtest_sharpe_status(stats)}"

    def _backtest_blend_text(self, *sources: object, fallback_for_mamba2: bool = True) -> str:
            for source in sources:
                if not isinstance(source, dict):
                    continue
                for key in ("mamba3_blend_weight", "backtest_mamba3_blend_weight", "wsl_mamba2_blend_weight", "mamba2_blend", "mamba2_ssd_blend_weight"):
                    if key not in source:
                        continue
                    try:
                        value = float(source.get(key) or 0.0)
                        import math
                        if not math.isfinite(value):
                            continue
                        return f"{max(0.0, min(value, 1.0)):.2f}"
                    except (TypeError, ValueError):
                        continue
                snapshot = source.get("config_snapshot")
                if isinstance(snapshot, dict) and ("mamba3_blend_weight" in snapshot or "wsl_mamba2_blend_weight" in snapshot):
                    try:
                        value = float(snapshot.get("mamba3_blend_weight", snapshot.get("wsl_mamba2_blend_weight")) or 0.0)
                        if not math.isfinite(value):
                            continue
                        return f"{max(0.0, min(value, 1.0)):.2f}"
                    except (TypeError, ValueError):
                        pass

            if fallback_for_mamba2:
                context = " ".join(
                    str(value or "")
                    for source in sources
                    if isinstance(source, dict)
                    for value in (
                        source.get("stack_family"),
                        source.get("scenario"),
                        source.get("selected_stack_scenario"),
                        source.get("experimental_foundation_runtime"),
                        source.get("stack_variant"),
                    )
                ).lower()
                if "mamba3" in context or "mamba-3" in context:
                    try:
                        return f"{max(0.0, min(float(getattr(self.config, 'mamba3_blend_weight', 0.30) or 0.30), 1.0)):.2f}"
                    except (TypeError, ValueError):
                        return "0.30"
                if "mamba2_ssd" in context or "mamba-2 ssd" in context:
                    try:
                        return f"{max(0.0, min(float(getattr(self.config, 'wsl_mamba2_blend_weight', 0.0) or 0.0), 1.0)):.2f}"
                    except (TypeError, ValueError):
                        return "0.00"
            return "-"

    def _apply_backtest(self, payload: dict[str, object]) -> None:
            symbol = str(payload.get("symbol", ""))
            timeframe = str(payload.get("timeframe", ""))
            preset_title = str(payload.get("preset_title", self.layer_preset_lookup.get(self.layer_preset_var.get().strip(), None).title if self.layer_preset_var.get().strip() in self.layer_preset_lookup else "Current"))
            scenario = str(payload.get("scenario", self.stack_scenario_var.get().strip() or getattr(self.config, "selected_stack_scenario", "")) or "-")
            bars = int(payload.get("bars", self.config.history_bars))
            stats = dict(payload.get("stats", {}))
            trades_path = str(payload.get("trades_path", ""))
            equity_path = str(payload.get("equity_path", ""))
            manifest_path = str(payload.get("manifest_path", ""))
            start_date = str(payload.get("start_date", ""))
            end_date = str(payload.get("end_date", ""))
            initial_deposit = float(payload.get("initial_deposit", 0.0))
            risk_per_trade = float(payload.get("risk_per_trade", self.config.risk_per_trade))
            entry_confidence_threshold = float(payload.get("entry_confidence_threshold", self.config.entry_confidence_threshold))
            _forward_mode = bool(payload.get("forward_mode", self.config.backtest_forward_mode))
            lot_mode = str(payload.get("lot_mode", "auto"))
            fixed_lot = float(payload.get("fixed_lot", 0.0))
            requested_engine = str(payload.get("backtest_engine", getattr(self.config, "backtest_engine", "custom_event")) or "custom_event")
            resolved_engine = str(payload.get("resolved_backtest_engine", requested_engine) or requested_engine)
            execution_mode = str(payload.get("backtest_execution_mode", getattr(self.config, "backtest_execution_mode", "m1_replay")) or "m1_replay")
            execution_timeframe = str(payload.get("backtest_execution_timeframe", getattr(self.config, "backtest_execution_timeframe", "M1")) or "M1")
            active_layers = list(payload.get("active_layers", []))
            model_status = dict(payload.get("model_status", {}))
            period_text = (
                f"{start_date}..{end_date}"
                if start_date and end_date
                else f"last {bars} bars"
            )
            lot_text = f"{lot_mode}/{fixed_lot:.2f}"
            net_pnl = float(stats.get("net_pnl", 0.0))
            ending_equity = float(stats.get("ending_equity", 0.0))
            drawdown = self._leaderboard_drawdown_fraction(stats.get("max_drawdown"))
            drawdown_amount = self._leaderboard_drawdown_amount(
                {"max_drawdown": drawdown, "initial_deposit": initial_deposit},
                stats=stats,
            )
            win_rate = float(stats.get("win_rate", 0.0))
            profit_pct = (net_pnl / initial_deposit * 100.0) if initial_deposit > 0 else 0.0
            total_return_pct = float(stats.get("total_return_pct", profit_pct) or 0.0)
            sharpe_text = self._backtest_sharpe_text(stats)
            sharpe_status = self._backtest_sharpe_status(stats)
            sortino_text = self._backtest_metric_text(stats, "sortino_ratio")
            calmar_text = self._backtest_metric_text(stats, "calmar_ratio")
            expectancy_text = self._backtest_metric_text(stats, "expectancy")
            quality_text = str(stats.get("quality_status", "-") or "-")
            blend_text = self._backtest_blend_text(payload, stats)
            score = self._leaderboard_float(stats.get("score"), default=-1.0)
            if score < 0.0:
                score = calculate_backtest_score(stats, initial_deposit=initial_deposit)
            model_id = self._model_display_id_from_sources(model_status, payload)
            _director_snapshot = self._extract_director_snapshot(payload)
            _details_text = (
                f"profit={net_pnl:.2f} | "
                f"total_return={total_return_pct:.2f}% | "
                f"sharpe={sharpe_text} ({sharpe_status}) | "
                f"sortino={sortino_text} | calmar={calmar_text} | expectancy={expectancy_text} | "
                f"quality={quality_text} | "
                f"mamba2_blend={blend_text} | "
                f"score={score:.2f}/100 | "
                f"model_id={model_id} | "
                f"engine={resolved_engine} | "
                f"execution={execution_mode}/{execution_timeframe} | "
                f"model={model_status.get('summary_status', 'missing')} | "
                f"layers={', '.join(active_layers) if active_layers else 'none'} | "
                f"trades_file={trades_path} | equity_file={equity_path} | manifest={manifest_path}"
            )
            row_values = (
                self._next_backtest_run_id(),
                self._session_timestamp(),
                "Python",
                preset_title,
                model_id,
                scenario,
                symbol,
                timeframe,
                period_text,
                f"{initial_deposit:.2f}",
                f"{risk_per_trade * 100:.2f}%",
                f"{entry_confidence_threshold:.2f}",
                blend_text,
                lot_text,
                f"{score:.2f}",
                int(float(stats.get("trades", 0.0))),
                f"{win_rate:.2%}",
                f"{net_pnl:.2f}",
                f"{profit_pct:.2f}%",
                sharpe_text,
                sortino_text,
                calmar_text,
                expectancy_text,
                f"{ending_equity:.2f}",
                f"{drawdown_amount:.2f}",
                f"{drawdown:.2%}",
            )
            _item_id = self._append_backtest_row(row_values, dict(payload), (self._backtest_sharpe_tag(stats),))
            self._apply_hud_rows(list(payload.get("hud_rows", [])))
            self._apply_model_health_rows(list(payload.get("model_health_rows", [])))

            self.mode_var.set("Backtest")
            self.signal_var.set(f"{symbol}: {int(float(stats.get('trades', 0.0)))} trades")
            self._append_log(
                f"Backtest {preset_title} | {symbol} {timeframe} | period={start_date or '-'}..{end_date or '-'} | "
                f"bars={bars} | deposit={initial_deposit:.2f} | risk={risk_per_trade * 100:.2f}% | "
                f"blend={blend_text} | "
                f"score={score:.2f}/100 | "
                f"engine={requested_engine}->{resolved_engine} | execution={execution_mode}/{execution_timeframe} | "
                f"lot_mode={lot_mode} | fixed_lot={fixed_lot:.2f} | "
                f"model={model_status.get('summary_status', 'missing')} | "
                f"trades={stats.get('trades')} | win_rate={win_rate:.2%} | "
                f"net_pnl={net_pnl:.2f} | profit_pct={profit_pct:.2f}% | ending_balance={ending_equity:.2f} | "
                f"max_dd_amount={drawdown_amount:.2f} | relative_dd={drawdown:.2%}"
            )
            self._refresh_symbol_model_status()
            self._schedule_leaderboard_refresh(silent=True)
            self._refresh_health_snapshot()

    def _apply_mt5_backtest(self, payload: dict[str, object]) -> None:
            symbol = str(payload.get("symbol", ""))
            timeframe = str(payload.get("timeframe", ""))
            preset_title = str(payload.get("preset_title", self.layer_preset_lookup.get(self.layer_preset_var.get().strip(), None).title if self.layer_preset_var.get().strip() in self.layer_preset_lookup else "Current"))
            scenario = str(payload.get("scenario", self.stack_scenario_var.get().strip() or getattr(self.config, "selected_stack_scenario", "")) or "-")
            bars = int(payload.get("bars", self.config.history_bars))
            terminal_path = str(payload.get("terminal_path", ""))
            ini_file = str(payload.get("ini_file", ""))
            set_file = str(payload.get("set_file", ""))
            signal_file = str(payload.get("signal_file", ""))
            report_file = str(payload.get("report_file", ""))
            manifest_path = str(payload.get("manifest_path", ""))
            process_id = payload.get("process_id", "-")
            start_date = str(payload.get("start_date", ""))
            end_date = str(payload.get("end_date", ""))
            initial_deposit = float(payload.get("initial_deposit", 0.0))
            risk_per_trade = float(payload.get("risk_per_trade", self.config.risk_per_trade))
            entry_confidence_threshold = float(payload.get("entry_confidence_threshold", self.config.entry_confidence_threshold))
            _forward_mode = bool(payload.get("forward_mode", self.config.backtest_forward_mode))
            lot_mode = str(payload.get("lot_mode", "auto"))
            fixed_lot = float(payload.get("fixed_lot", 0.0))
            active_layers = list(payload.get("active_layers", []))
            model_status = dict(payload.get("model_status", {}))
            stats = dict(payload.get("stats", {}) or {})
            _director_snapshot = self._extract_director_snapshot(payload)
            period_text = (
                f"{start_date}..{end_date}"
                if start_date and end_date
                else f"last {bars} bars"
            )
            lot_text = f"{lot_mode}/{fixed_lot:.2f}"
            trades_value = stats.get("trades")
            win_rate_value = stats.get("win_rate")
            net_pnl_value = stats.get("net_pnl")
            profit_pct_value = stats.get("profit_pct")
            end_balance_value = stats.get("ending_equity")
            drawdown_value = stats.get("max_drawdown")
            drawdown = self._leaderboard_drawdown_fraction(drawdown_value)
            drawdown_amount = self._leaderboard_drawdown_amount(
                {"max_drawdown": drawdown_value, "initial_deposit": initial_deposit},
                stats=stats,
            )
            profit_factor_value = stats.get("profit_factor")
            sharpe_text = self._backtest_sharpe_text(stats)
            sharpe_status = self._backtest_sharpe_status(stats)
            sortino_text = self._backtest_metric_text(stats, "sortino_ratio")
            calmar_text = self._backtest_metric_text(stats, "calmar_ratio")
            expectancy_text = self._backtest_metric_text(stats, "expected_payoff")
            quality_text = str(stats.get("quality_status", "-") or "-")
            blend_text = self._backtest_blend_text(payload, stats)
            score = self._leaderboard_float(stats.get("score"), default=-1.0)
            if score < 0.0:
                score = calculate_backtest_score(stats, initial_deposit=initial_deposit)
            model_id = self._model_display_id_from_sources(model_status, payload)
            details_text = (
                f"pid={process_id} | layers={', '.join(active_layers) if active_layers else 'none'} | "
                f"model={model_status.get('summary_status', 'missing')} | "
                f"model_id={model_id} | "
                f"mamba2_blend={blend_text} | "
                f"score={score:.2f}/100 | "
                f"report={report_file} | signal={signal_file} | ini={ini_file} | manifest={manifest_path}"
            )
            if stats:
                details_text += (
                    f" | pf={float(profit_factor_value or 0.0):.2f}"
                    f" | sharpe={sharpe_text} ({sharpe_status})"
                    f" | sortino={sortino_text} | calmar={calmar_text} | expectancy={expectancy_text}"
                    f" | quality={quality_text}"
                    f" | history={stats.get('history_quality', '-')}"
                )

            row_values = (
                self._next_backtest_run_id(),
                self._session_timestamp(),
                "MT5",
                preset_title,
                model_id,
                scenario,
                symbol,
                timeframe,
                period_text,
                f"{initial_deposit:.2f}",
                f"{risk_per_trade * 100:.2f}%",
                f"{entry_confidence_threshold:.2f}",
                blend_text,
                lot_text,
                f"{score:.2f}" if stats else "-",
                str(trades_value) if trades_value is not None else "MT5",
                f"{float(win_rate_value):.2f}%" if win_rate_value is not None else "-",
                f"{float(net_pnl_value):.2f}" if net_pnl_value is not None else "-",
                f"{float(profit_pct_value):.2f}%" if profit_pct_value is not None else "-",
                sharpe_text,
                sortino_text,
                calmar_text,
                expectancy_text,
                f"{float(end_balance_value):.2f}" if end_balance_value is not None else "-",
                f"{drawdown_amount:.2f}" if stats else "-",
                f"{drawdown:.2%}" if drawdown_value is not None else "-",
            )
            _item_id = self._append_backtest_row(row_values, dict(payload), (self._backtest_sharpe_tag(stats),))
            self._apply_hud_rows(list(payload.get("hud_rows", [])))
            self._apply_model_health_rows(list(payload.get("model_health_rows", [])))

            self.mode_var.set("MT5 Tester")
            self.signal_var.set(f"{symbol}: MT5 finished" if stats else f"{symbol}: MT5 launched")
            self._append_log(
                f"MT5 tester {'finished' if stats else 'launched'} for {preset_title} | {symbol} {timeframe} | pid={process_id}\n"
                f"period={start_date or '-'}..{end_date or '-'} | bars={bars} | deposit={initial_deposit:.2f} | "
                f"risk={risk_per_trade * 100:.2f}% | "
                f"blend={blend_text} | "
                f"score={score:.2f}/100 | "
                f"lot_mode={lot_mode} | fixed_lot={fixed_lot:.2f}\n"
                f"model_status={model_status.get('summary_status', 'missing')}\n"
                f"tester_terminal={terminal_path}\n"
                f"signal={signal_file}\nset={set_file}\nini={ini_file}\nreport={report_file}"
            )
            if stats:
                self._append_log(
                    f"MT5 stats | trades={stats.get('trades', '-')} | "
                    f"win_rate={float(stats.get('win_rate', 0.0)):.2f}% | "
                    f"net_pnl={float(stats.get('net_pnl', 0.0)):.2f} | "
                    f"profit_pct={float(stats.get('profit_pct', 0.0)):.2f}% | "
                    f"ending_balance={float(stats.get('ending_equity', 0.0)):.2f} | "
                    f"max_dd_amount={drawdown_amount:.2f} | relative_dd={drawdown:.2%} | "
                    f"profit_factor={float(stats.get('profit_factor', 0.0)):.2f}"
                )
            self._refresh_symbol_model_status()
            self._schedule_leaderboard_refresh(silent=True)
            self._refresh_health_snapshot()

    def _apply_gann_backtest(self, payload: dict[str, object]) -> None:
            symbol = str(payload.get("symbol", ""))
            timeframe = str(payload.get("timeframe", ""))
            scenario = str(payload.get("scenario", "gann_standalone") or "gann_standalone")
            bars = int(payload.get("bars", self.config.history_bars))
            stats = dict(payload.get("stats", {}))
            trades_path = str(payload.get("trades_path", ""))
            equity_path = str(payload.get("equity_path", ""))
            report_path = str(payload.get("report_path", ""))
            manifest_path = str(payload.get("manifest_path", ""))
            signals_path = str(payload.get("signals_path", ""))
            start_date = str(payload.get("start_date", ""))
            end_date = str(payload.get("end_date", ""))
            initial_deposit = float(payload.get("initial_deposit", 0.0))
            risk_per_trade = float(payload.get("risk_per_trade", self.config.risk_per_trade))
            lot_mode = str(payload.get("lot_mode", "auto"))
            fixed_lot = float(payload.get("fixed_lot", 0.0))
            gann_modules = list(payload.get("gann_modules", []))
            period_text = f"{start_date}..{end_date}" if start_date and end_date else f"last {bars} bars"
            lot_text = f"{lot_mode}/{fixed_lot:.2f}"
            net_pnl = float(stats.get("net_pnl", 0.0))
            ending_equity = float(stats.get("ending_equity", 0.0))
            drawdown = self._leaderboard_drawdown_fraction(stats.get("max_drawdown"))
            drawdown_amount = self._leaderboard_drawdown_amount(
                {"max_drawdown": drawdown, "initial_deposit": initial_deposit},
                stats=stats,
            )
            win_rate = float(stats.get("win_rate", 0.0))
            profit_pct = (net_pnl / initial_deposit * 100.0) if initial_deposit > 0 else 0.0
            total_return_pct = float(stats.get("total_return_pct", profit_pct) or 0.0)
            sharpe_text = self._backtest_sharpe_text(stats)
            sharpe_status = self._backtest_sharpe_status(stats)
            sortino_text = self._backtest_metric_text(stats, "sortino_ratio")
            calmar_text = self._backtest_metric_text(stats, "calmar_ratio")
            expectancy_text = self._backtest_metric_text(stats, "expectancy")
            quality_text = str(stats.get("quality_status", "-") or "-")
            score = self._leaderboard_float(stats.get("score"), default=-1.0)
            if score < 0.0:
                score = calculate_backtest_score(stats, initial_deposit=initial_deposit)
            _details_text = (
                f"research=gann_standalone | modules={', '.join(gann_modules) if gann_modules else 'none'} | "
                f"total_return={total_return_pct:.2f}% | sharpe={sharpe_text} ({sharpe_status}) | "
                f"sortino={sortino_text} | calmar={calmar_text} | expectancy={expectancy_text} | "
                f"quality={quality_text} | "
                f"score={score:.2f}/100 | "
                f"trades_file={trades_path} | equity_file={equity_path} | signals={signals_path} | "
                f"report={report_path} | manifest={manifest_path}"
            )
            row_values = (
                self._next_backtest_run_id(),
                self._session_timestamp(),
                "Gann",
                "Gann Standalone",
                "-",
                scenario,
                symbol,
                timeframe,
                period_text,
                f"{initial_deposit:.2f}",
                f"{risk_per_trade * 100:.2f}%",
                f"{float(payload.get('entry_confidence_threshold', self.config.entry_confidence_threshold)):.2f}",
                "-",
                lot_text,
                f"{score:.2f}",
                int(float(stats.get("trades", 0.0))),
                f"{win_rate:.2%}",
                f"{net_pnl:.2f}",
                f"{profit_pct:.2f}%",
                sharpe_text,
                sortino_text,
                calmar_text,
                expectancy_text,
                f"{ending_equity:.2f}",
                f"{drawdown_amount:.2f}",
                f"{drawdown:.2%}",
            )
            _item_id = self._append_backtest_row(row_values, dict(payload), (self._backtest_sharpe_tag(stats),))
            self.mode_var.set("Gann Backtest")
            self.signal_var.set(f"{symbol}: {int(float(stats.get('trades', 0.0)))} Gann trades")
            self._append_log(
                f"Gann standalone backtest | {symbol} {timeframe} | period={start_date or '-'}..{end_date or '-'} | "
                f"bars={bars} | deposit={initial_deposit:.2f} | risk={risk_per_trade * 100:.2f}% | "
                f"lot_mode={lot_mode} | fixed_lot={fixed_lot:.2f} | modules={', '.join(gann_modules) if gann_modules else 'none'} | "
                f"trades={stats.get('trades')} | win_rate={win_rate:.2%} | net_pnl={net_pnl:.2f} | "
                f"profit_pct={profit_pct:.2f}% | sharpe={sharpe_text} ({sharpe_status}) | "
                f"ending_balance={ending_equity:.2f} | max_dd_amount={drawdown_amount:.2f} | relative_dd={drawdown:.2%}"
            )
            self._schedule_leaderboard_refresh(silent=True)

    def _format_latest_backtest_snapshot(self) -> str:
            if not self.backtest_all_rows:
                return "Last backtest: -"
            record = dict(self.backtest_all_rows[-1])
            values = tuple(record.get("values", ()))
            columns = list(self.backtest_tree["columns"]) if hasattr(self, "backtest_tree") else []

            def value_for(column: str, fallback: str = "-") -> str:
                try:
                    index = columns.index(column)
                except ValueError:
                    return fallback
                if index >= len(values):
                    return fallback
                text = str(values[index]).strip()
                return text or fallback

            mode = value_for("mode")
            symbol = value_for("symbol")
            timeframe = value_for("tf")
            scenario = value_for("scenario")
            trades = value_for("trades")
            win_rate = value_for("win_rate")
            net_pnl = value_for("net_pnl")
            model_id = value_for("model_id")
            return (
                f"Last backtest: {mode} | {symbol} {timeframe} | model={model_id} | "
                f"scenario={scenario} | trades={trades} | win={win_rate} | pnl={net_pnl}"
            )

    def _backtest_mode_visible(self, mode: object) -> bool:
            show_python = bool(self.backtest_show_python_var.get())
            show_mt5 = bool(self.backtest_show_mt5_var.get())
            if not show_python and not show_mt5:
                return True
            normalized = str(mode or "").strip().lower()
            if normalized == "python":
                return show_python
            if normalized == "mt5":
                return show_mt5
            return False

    def _apply_backtest_metric_columns_visibility(self) -> None:
            if not hasattr(self, "backtest_tree"):
                return
            columns = list(self.backtest_tree["columns"])
            hidden_metrics = set(getattr(self, "backtest_metric_columns", ()))
            if bool(self.backtest_show_metrics_var.get()):
                display_columns = columns
            else:
                display_columns = [column for column in columns if column not in hidden_metrics]
            try:
                self.backtest_tree.configure(displaycolumns=display_columns)
            except tk.TclError:
                return
            if not bool(getattr(self, "_session_restore_in_progress", False)):
                self._schedule_session_autosave()

    def _append_backtest_row(self, values: tuple[object, ...], payload: dict[str, object], tags: tuple[str, ...]) -> str | None:
            self.backtest_all_rows.append({"values": values, "payload": dict(payload), "tags": tags})
            return self._refresh_backtest_tree()

    def _refresh_backtest_tree(self) -> str | None:
            if not hasattr(self, "backtest_tree"):
                return None
            selected_run = ""
            selection = self.backtest_tree.selection()
            if selection:
                columns = list(self.backtest_tree["columns"])
                try:
                    run_index = columns.index("run")
                    values = self.backtest_tree.item(selection[0], "values")
                    selected_run = str(values[run_index]) if run_index < len(values) else ""
                except ValueError:
                    selected_run = ""

            for item_id in self.backtest_tree.get_children(""):
                self.backtest_tree.delete(item_id)
            self.backtest_rows.clear()
            self.backtest_row_payloads.clear()

            last_item_id: str | None = None
            columns = list(self.backtest_tree["columns"])
            try:
                mode_index = columns.index("mode")
                run_index = columns.index("run")
            except ValueError:
                mode_index = 2
                run_index = 0
            for record in self.backtest_all_rows:
                values = tuple(record.get("values", ()))
                if mode_index < len(values) and not self._backtest_mode_visible(values[mode_index]):
                    continue
                tags = tuple(record.get("tags", ()))
                payload = dict(record.get("payload", {}) or {})
                item_id = self.backtest_tree.insert("", tk.END, values=values, tags=tags)
                last_item_id = item_id
                run_key = str(values[run_index]) if run_index < len(values) else item_id
                self.backtest_rows[run_key] = item_id
                self.backtest_row_payloads[item_id] = payload
                if selected_run and run_key == selected_run:
                    self.backtest_tree.selection_set((item_id,))
                    self.backtest_tree.focus(item_id)

            if self.backtest_sort_column:
                self._apply_backtest_tree_sort(update_status=False)
            self._configure_backtest_tree_sorting()
            return last_item_id

    def _backtest_history_row_key(self, row: dict[str, object]) -> tuple[str, str, str, str, str]:
            return (
                self._leaderboard_text(row.get("run_type"), default="-"),
                self._leaderboard_text(row.get("created_at"), default="-"),
                self._leaderboard_text(row.get("symbol"), default="-"),
                self._leaderboard_text(row.get("report_path"), row.get("manifest_path"), default="-"),
                f"{self._leaderboard_float(row.get('net_pnl')):.8f}",
            )

    def _existing_backtest_history_keys(self) -> set[tuple[str, str, str, str, str]]:
            keys: set[tuple[str, str, str, str, str]] = set()
            for record in self.backtest_all_rows:
                payload = dict(record.get("payload", {}) or {})
                if payload:
                    keys.add(self._backtest_history_row_key(payload))
            return keys

    def _append_recent_history_to_backtest_tree(self, *, limit: int = 12) -> int:
            if not hasattr(self, "backtest_tree"):
                return 0
            rows = self._load_backtest_history_rows()
            if not rows:
                return 0
            existing = self._existing_backtest_history_keys()
            appended = 0
            for row in rows[: max(1, int(limit))]:
                key = self._backtest_history_row_key(row)
                if key in existing:
                    continue
                run_type = self._leaderboard_text(row.get("run_type"), default="-").lower()
                if "mt5" in run_type:
                    mode = "MT5"
                elif "python" in run_type:
                    mode = "Python"
                else:
                    mode = self._leaderboard_text(row.get("run_type"), default="-")
                start_date = self._leaderboard_text(row.get("test_start_date"), default="")
                end_date = self._leaderboard_text(row.get("test_end_date"), default="")
                period_text = f"{start_date}..{end_date}" if start_date and end_date else "-"
                net_pnl = self._leaderboard_float(row.get("net_pnl"))
                deposit = self._leaderboard_float(row.get("initial_deposit"))
                profit_pct = (net_pnl / deposit * 100.0) if deposit > 0 else 0.0
                drawdown = self._leaderboard_drawdown_fraction(row.get("max_drawdown"))
                drawdown_amount = self._leaderboard_drawdown_amount(row)
                score = self._leaderboard_float(row.get("score"), default=-1.0)
                if score < 0.0:
                    score = calculate_backtest_score(dict(row), initial_deposit=deposit)
                stats = {
                    "sharpe_ratio": row.get("sharpe_ratio"),
                    "sharpe_status": row.get("sharpe_status"),
                    "sortino_ratio": row.get("sortino_ratio"),
                    "calmar_ratio": row.get("calmar_ratio"),
                    "expectancy": row.get("expectancy"),
                }
                scenario = self._leaderboard_text(
                    row.get("selected_scenario"),
                    row.get("stack_variant"),
                    row.get("scenario"),
                    default="-",
                )
                fixed_lot = self._leaderboard_float(row.get("fixed_lot"))
                lot_mode = self._leaderboard_text(row.get("lot_mode"), default="-")
                lot_text = f"{lot_mode}/{fixed_lot:.2f}" if lot_mode and lot_mode != "-" else "-"
                values = (
                    self._next_backtest_run_id(),
                    self._leaderboard_text(row.get("created_at"), default=self._session_timestamp()),
                    mode,
                    self._leaderboard_text(row.get("selected_preset"), row.get("preset"), default="-"),
                    self._leaderboard_model_display_id(row),
                    scenario,
                    self._leaderboard_text(row.get("symbol"), default="-"),
                    self._leaderboard_text(row.get("timeframe"), default="-"),
                    period_text,
                    f"{deposit:.2f}",
                    f"{self._leaderboard_float(row.get('risk_per_trade')) * 100:.2f}%",
                    f"{self._leaderboard_float(row.get('entry_confidence_threshold')):.2f}",
                    self._backtest_blend_text(row, fallback_for_mamba2=False),
                    lot_text,
                    f"{score:.2f}",
                    f"{self._leaderboard_float(row.get('trades')):.0f}",
                    f"{self._leaderboard_float(row.get('win_rate')):.2%}",
                    f"{net_pnl:.2f}",
                    f"{profit_pct:.2f}%",
                    self._backtest_sharpe_text(stats),
                    self._backtest_metric_text(stats, "sortino_ratio"),
                    self._backtest_metric_text(stats, "calmar_ratio"),
                    self._backtest_metric_text(stats, "expectancy"),
                    f"{self._leaderboard_float(row.get('ending_equity')):.2f}",
                    f"{drawdown_amount:.2f}",
                    f"{drawdown:.2%}",
                )
                self.backtest_all_rows.append({"values": values, "payload": dict(row), "tags": (self._backtest_sharpe_tag(stats),)})
                existing.add(key)
                appended += 1
            if appended:
                self._refresh_backtest_tree()
            return appended

    def _configure_backtest_tree_sorting(self) -> None:
            if not hasattr(self, "backtest_tree"):
                return
            for column in self.backtest_tree["columns"]:
                self.backtest_tree.heading(
                    column,
                    text=self._backtest_heading_text(str(column)),
                    command=lambda col=str(column): self._sort_backtest_tree_by(col),
                )

    def _backtest_heading_text(self, column: str) -> str:
            label = self._tree_heading_label(column)
            if column != self.backtest_sort_column:
                return label
            arrow = "↓" if self.backtest_sort_descending else "↑"
            return f"{label} {arrow}"

    def _backtest_sort_key(self, column: str, value: object) -> object:
            if column in BACKTEST_NUMERIC_SORT_COLUMNS:
                return self._parse_tree_number(value)
            return str(value or "").strip().lower()

    def _sort_backtest_tree_by(self, column: str) -> None:
            if not hasattr(self, "backtest_tree"):
                return
            if self.backtest_sort_column == column:
                self.backtest_sort_descending = not self.backtest_sort_descending
            else:
                self.backtest_sort_column = column
                self.backtest_sort_descending = column in BACKTEST_DEFAULT_DESC_COLUMNS
            self._apply_backtest_tree_sort(update_status=True)

    def _apply_backtest_tree_sort(self, *, update_status: bool) -> None:
            if not hasattr(self, "backtest_tree") or not self.backtest_sort_column:
                return
            columns = list(self.backtest_tree["columns"])
            if self.backtest_sort_column not in columns:
                return
            column_index = columns.index(self.backtest_sort_column)
            rows: list[tuple[object, str]] = []
            for item_id in self.backtest_tree.get_children(""):
                values = self.backtest_tree.item(item_id, "values")
                raw_value = values[column_index] if column_index < len(values) else ""
                rows.append((self._backtest_sort_key(self.backtest_sort_column, raw_value), item_id))
            rows.sort(key=lambda item: item[0], reverse=self.backtest_sort_descending)
            for new_index, (_key, item_id) in enumerate(rows):
                self.backtest_tree.move(item_id, "", new_index)
            self._configure_backtest_tree_sorting()
            if update_status:
                direction = "desc" if self.backtest_sort_descending else "asc"
                self.status_var.set(f"Backtests sorted by {self.backtest_sort_column.replace('_', ' ')} ({direction})")

    def _refresh_backtest_help(self) -> None:
            start_date = self.start_date_var.get().strip()
            end_date = self.end_date_var.get().strip()
            timeframe = self.timeframe_var.get().strip() or "M15"
            bars = self.bars_var.get().strip() or "5000"
            lot_mode = self.lot_mode_var.get().strip().lower() or "auto"
            fixed_lot = self.fixed_lot_var.get().strip() or "0.10"
            deposit = self.initial_deposit_var.get().strip() or "10000"
            engine = self.backtest_engine_var.get().strip() or str(getattr(self.config, "backtest_engine", "custom_event") or "custom_event")
            execution_mode = self.backtest_execution_mode_var.get().strip() or str(getattr(self.config, "backtest_execution_mode", "m1_replay") or "m1_replay")
            execution_timeframe = self.backtest_execution_timeframe_var.get().strip() or str(getattr(self.config, "backtest_execution_timeframe", "M1") or "M1")
            close_on_flat = bool(self.backtest_close_on_flat_var.get())
            risk_percent = self.risk_percent_var.get().strip() or f"{self.config.risk_per_trade * 100:.2f}"
            max_trades = self.max_trades_per_day_var.get().strip() or str(self.config.max_trades_per_day)
            feature_count = len(self._active_feature_columns())
            feature_mode = "modular" if self.config.layer_toggles.enable_feature_pipeline else "legacy"
            training_device = self.config.sequence_device or self.config.training_device
            ai_layer_status_lines = self._current_ai_layer_status_lines(timeframe)

            if start_date and end_date:
                period_text = f"Period: {start_date} .. {end_date}"
            elif start_date or end_date:
                period_text = "Period: fill both start and end date"
            else:
                period_text = f"Period: last {bars} bars on {timeframe}"

            if lot_mode == "fixed":
                lot_text = f"Lot: fixed {fixed_lot} lot"
            else:
                lot_text = "Lot: auto from risk and stop distance"

            help_text = (
                f"{period_text}\n"
                f"Stack family: {self.config.stack_family}\n"
                f"Backtest engine: {engine}\n"
                f"Execution replay: {execution_mode} / {execution_timeframe}\n"
                f"Close on flat signal: {'ON' if close_on_flat else 'OFF'}\n"
                f"Start balance: {deposit}\n"
                f"Risk per trade: {risk_percent}%\n"
                f"Daily trade cap: {'OFF' if max_trades == '0' else max_trades}\n"
                f"{lot_text}\n"
                f"Forward mode: {'ON' if self.config.backtest_forward_mode else 'OFF'}\n"
                f"Forward rule: {'test period must start after Training end' if self.config.backtest_forward_mode else 'manual mode, overlap allowed'}\n"
                f"Live entry: {'new closed bar only' if self.config.live_entry_on_new_bar_only else 'every refresh cycle'}\n"
                f"Live market hours filter: {'ON' if self.config.live_market_hours_enforced else 'OFF'}\n"
                f"Live management: {'intra-bar updates ON' if self.config.live_manage_positions_intrabar else 'bar-close only'}\n"
                f"AI Exit: {'ON' if self.config.layer_toggles.enable_ai_exit_layer else 'OFF'} | preset={self.config.ai_exit_preset} | entry gate {'ON' if self.config.ai_exit_entry_gate_enabled else 'OFF'} | close {'ON' if self.config.ai_exit_close_management_enabled else 'OFF'}\n"
                f"Features: {feature_count} ({feature_mode})\n"
                f"Sequence layer: {'ON' if self.config.layer_toggles.enable_sequence_models else 'OFF'} ({self.config.sequence_backend})\n"
                f"Deep models: {', '.join(self.config.active_deep_sequence_architectures())}\n"
                f"Deep stacker: {'XGBoost' if self.config.layer_toggles.enable_xgboost_stacker else 'mean stack'}\n"
                f"Advanced router: {self.config.next_gen_router_mode} | strict risk {'ON' if self.config.next_gen_use_strict_risk_layer else 'OFF'}\n"
                f"Foundation mode: {self.config.normalized_next_gen_foundation_mode()} | models: {', '.join(self.config.next_gen_foundation_sources) if self.config.next_gen_foundation_sources else 'disabled'}\n"
                f"External runtime lab: {self.config.normalized_experimental_foundation_runtime()}\n"
                f"External env root: {self.config.external_model_env_root or '-'}\n"
                f"Training runtime: {training_device} | AMP {'ON' if self.config.sequence_use_amp else 'OFF'}\n"
                f"Regime ML: {'ON' if self.config.layer_toggles.enable_regime_ml else 'OFF'} | AI Exit: {'ON' if getattr(self.config.layer_toggles, 'enable_ai_exit_layer', False) else 'OFF'}\n"
                f"Ensemble layer: {'ON' if self.config.layer_toggles.enable_ensemble_layer else 'OFF'} | FinRL: {'ON' if self.config.layer_toggles.enable_finrl_layer else 'OFF'}\n"
                f"Sentiment: {'ON' if self.config.layer_toggles.enable_sentiment_service else 'OFF'} | "
                f"Unsupervised regime: {'ON' if self.config.layer_toggles.enable_unsupervised_regime_service else 'OFF'} | "
                f"RL risk: {'ON' if self.config.layer_toggles.enable_rl_risk_service else 'OFF'}\n"
                f"Portfolio optimization: {'ON' if getattr(self.config.layer_toggles, 'enable_portfolio_optimization_layer', False) else 'OFF'} | "
                f"method={getattr(self.config, 'portfolio_optimization_method', 'volatility_parity')} | "
                f"target vol={float(getattr(self.config, 'portfolio_volatility_target', 0.12) or 0.12):.2f}\n"
                f"{ai_layer_status_lines}\n"
                f"HUD deep stack timeframes: {', '.join(self.config.sequence_timeframes[:4])}{'...' if len(self.config.sequence_timeframes) > 4 else ''}\n"
                "SL: entry +/- ATR x stop multiple\n"
                "TP: entry +/- ATR x TP multiple\n"
                "Trend -> TP wider, high volatility -> SL wider\n"
                "Train dedicated stack lives in Training Workspace. Python/MT5 backtests stay in the left control rail.\n"
                "Open Info for full step-by-step guide."
            )
            self.backtest_help_var.set(help_text)

    def _show_backtest_help_dialog(self) -> None:
            self._refresh_backtest_help()
            window = tk.Toplevel(self.root)
            window.title("Backtest Help")
            self._mark_auxiliary_window(window)
            window.geometry("900x680")
            window.minsize(720, 520)
            window.configure(bg="#f6f8fb")

            shell = ttk.Frame(window, style="Root.TFrame", padding=16)
            shell.pack(fill="both", expand=True)
            shell.grid_columnconfigure(0, weight=1)
            shell.grid_rowconfigure(2, weight=1)

            ttk.Label(shell, text="Довідка по бектесту", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
            ttk.Label(
                shell,
                text="Тут показані поточні налаштування Backtest/MT5 tester, risk, lot, replay engine, AI layers і правила виконання. Текст можна виділити та скопіювати.",
                style="SubHeading.TLabel",
                wraplength=820,
                justify="left",
            ).grid(row=1, column=0, sticky="w", pady=(4, 12))

            text = tk.Text(shell, wrap="word", bg="#ffffff", fg="#0b1f3a", relief="flat", padx=14, pady=12)
            scrollbar = ttk.Scrollbar(shell, orient="vertical", command=text.yview)
            text.configure(yscrollcommand=scrollbar.set)
            text.grid(row=2, column=0, sticky="nsew")
            scrollbar.grid(row=2, column=1, sticky="ns")
            text.insert("1.0", self.backtest_help_var.get())
            text.focus_set()
            self._bind_text_actions(text, "backtest help")

            actions = ttk.Frame(shell, style="Root.TFrame")
            actions.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(12, 0))
            actions.grid_columnconfigure(0, weight=1)
            ttk.Button(
                actions,
                text=self._with_icon("⧉", "Copy help"),
                style="Neutral.TButton",
                command=lambda: self._copy_text_widget(text, all_text=True, label="backtest help"),
            ).grid(row=0, column=1, sticky="e", padx=(0, 8))
            ttk.Button(actions, text="Close", style="Quiet.TButton", command=window.destroy).grid(row=0, column=2, sticky="e")

    def _auto_backtest_current_model_label(self) -> str:
            return "Current active model / current controls"

    def _auto_backtest_model_display_label(self, record: dict[str, object]) -> str:
            model_id = str(record.get("model_display_id", "") or "").strip()
            if not model_id:
                try:
                    model_number = int(record.get("model_number", 0) or 0)
                except (TypeError, ValueError):
                    model_number = 0
                model_id = f"M{model_number:04d}" if model_number > 0 else "-"
            symbol = str(record.get("symbol", "-") or "-").strip()
            timeframe = str(record.get("timeframe", "-") or "-").strip().upper()
            family = canonical_stack_family(record.get("stack_family", "-") or "-")
            scenario = self._suggest_scenario_for_model(record)
            trained_at = str(record.get("trained_at", "-") or "-").strip()
            status = str(record.get("summary_status", "-") or "-").strip()
            return f"{model_id} | {symbol} {timeframe} | {family} | {scenario} | {status} | {trained_at}"

    def _refresh_auto_backtest_model_options(self) -> list[str]:
            current_label = self._auto_backtest_current_model_label()
            previous = ""
            if hasattr(self, "auto_bt_model_var"):
                try:
                    previous = str(self.auto_bt_model_var.get() or "")
                except Exception:
                    previous = ""

            self.auto_backtest_model_records.clear()
            labels = [current_label]
            try:
                records = list(self.trained_model_catalog or self.app.list_trained_model_stacks())
                if records:
                    self.trained_model_catalog = records
            except Exception as exc:
                self._append_log(f"Auto Backtest model artifact list skipped: {exc}")
                records = []

            seen: set[str] = set(labels)
            for record in records:
                label = self._auto_backtest_model_display_label(record)
                if label in seen:
                    suffix = str(record.get("status_file", "") or "").strip()
                    label = f"{label} | {Path(suffix).parent.name if suffix else len(seen)}"
                seen.add(label)
                labels.append(label)
                self.auto_backtest_model_records[label] = dict(record)

            if hasattr(self, "auto_bt_model_var"):
                self.auto_bt_model_var.set(previous if previous in labels else current_label)
            if self.auto_bt_model_combo is not None:
                self.auto_bt_model_combo.configure(values=labels)
            return labels

    def _auto_backtest_model_snapshot(self, model_label: object) -> dict[str, object]:
            label = str(model_label or "").strip() or self._auto_backtest_current_model_label()
            record = self.auto_backtest_model_records.get(label)
            if record is None:
                return {
                    "model_label": self._auto_backtest_current_model_label(),
                    "model_id": "-",
                    "model_status_file": "",
                    "model_symbol": "",
                    "model_timeframe": "",
                    "model_family": "",
                    "model_scenario": "",
                }
            full_record = self._load_full_trained_model_status(record)
            return {
                "model_label": label,
                "model_id": str(full_record.get("model_display_id", "") or full_record.get("model_version_id", "") or "-"),
                "model_status_file": str(full_record.get("status_file", "") or ""),
                "model_symbol": str(full_record.get("symbol", "") or "").strip(),
                "model_timeframe": str(full_record.get("timeframe", "") or "").strip().upper(),
                "model_family": canonical_stack_family(full_record.get("stack_family", "") or ""),
                "model_scenario": self._suggest_scenario_for_model(full_record),
            }

    def _apply_trained_model_record_for_auto_backtest(self, step: dict[str, object]) -> dict[str, object] | None:
            status_file = str(step.get("model_status_file", "") or "").strip()
            if not status_file:
                return None
            path = Path(status_file)
            if not path.exists() or not path.is_file():
                raise FileNotFoundError(f"Selected model artifact status file is missing: {status_file}")

            record = self._load_full_trained_model_status({"status_file": str(path)})
            artifacts = dict(record.get("artifacts", {}) or {})
            artifact_exists = dict(record.get("artifact_exists", {}) or {})
            if artifacts:
                artifact_exists = {
                    key: bool(value) and Path(str(artifacts.get(key, ""))).exists()
                    for key, value in artifact_exists.items()
                } | {
                    key: Path(str(artifact_path)).exists()
                    for key, artifact_path in artifacts.items()
                    if key not in artifact_exists and str(artifact_path or "").strip()
                }
            if artifacts and artifact_exists.get("catboost") is False:
                raise FileNotFoundError(f"Selected model artifact has no CatBoost file: {status_file}")

            if bool(record.get("is_model_version", False)):
                activation = self.app.activate_model_stack_version(path)
                activated_status = str(activation.get("status_file", "") or "").strip()
                if activated_status:
                    record = self._load_full_trained_model_status({"status_file": activated_status})

            symbol = str(record.get("symbol", "") or "").strip()
            timeframe = str(record.get("timeframe", "") or "").strip().upper()
            stack_family = canonical_stack_family(record.get("stack_family", "") or "")
            scenario_key = self._suggest_scenario_for_model(record)
            if scenario_key in self.stack_scenario_lookup:
                apply_stack_scenario(self.config, scenario_key)
                apply_stack_scenario(self.app.config, scenario_key)
            else:
                self.config.selected_stack_scenario = scenario_key or self.config.selected_stack_scenario
                self.app.config.selected_stack_scenario = self.config.selected_stack_scenario

            if symbol:
                self.config.symbols = [symbol]
                self.app.config.symbols = [symbol]
            if timeframe:
                self.config.timeframe = timeframe
                self.app.config.timeframe = timeframe
            if stack_family:
                self.config.stack_family = stack_family
                self.app.config.stack_family = stack_family

            preset_key = str(record.get("selected_layer_preset", "") or "").strip()
            if preset_key:
                self.config.selected_layer_preset = preset_key
                self.app.config.selected_layer_preset = preset_key
            sequence_backend = str(record.get("sequence_backend", "") or "").strip()
            if sequence_backend:
                self.config.sequence_backend = sequence_backend
                self.app.config.sequence_backend = sequence_backend

            advanced_settings = dict(
                record.get("next_gen_settings", {})
                or record.get(MAMBA_STYLE_SETTINGS_KEY, {})
                or record.get(LEGACY_MAMBA_STYLE_SETTINGS_KEY, {})
                or record.get("xlstm_chronos_lab_settings", {})
                or record.get("mamba3_lab_settings", {})
                or record.get("mamba2_ssd_lab_settings", {})
                or {}
            )
            router_mode = str(advanced_settings.get("router_mode", "") or "").strip().lower()
            foundation_mode = str(advanced_settings.get("foundation_mode", "") or "").strip().lower()
            external_runtime = str(advanced_settings.get("experimental_foundation_runtime", "") or "").strip().lower()
            if router_mode:
                self.config.next_gen_router_mode = router_mode
                self.app.config.next_gen_router_mode = router_mode
                self.config.next_gen_use_regime_router = router_mode != "disabled"
                self.app.config.next_gen_use_regime_router = router_mode != "disabled"
            if foundation_mode:
                self.config.next_gen_foundation_mode = foundation_mode
                self.app.config.next_gen_foundation_mode = foundation_mode
                self.config.next_gen_use_foundation_features = foundation_mode != "disabled"
                self.app.config.next_gen_use_foundation_features = foundation_mode != "disabled"
            if external_runtime:
                self.config.experimental_foundation_runtime = external_runtime
                self.app.config.experimental_foundation_runtime = external_runtime
            if "wsl_mamba2_blend_weight" in advanced_settings:
                try:
                    blend = max(0.0, min(float(advanced_settings.get("wsl_mamba2_blend_weight", 0.0) or 0.0), 1.0))
                    self.config.wsl_mamba2_blend_weight = blend
                    self.app.config.wsl_mamba2_blend_weight = blend
                except (TypeError, ValueError):
                    pass
            if "mamba3_blend_weight" in advanced_settings:
                try:
                    blend = max(0.0, min(float(advanced_settings.get("mamba3_blend_weight", 0.30) or 0.30), 1.0))
                    self.config.mamba3_blend_weight = blend
                    self.app.config.mamba3_blend_weight = blend
                    self.config.backtest_mamba3_blend_weight = blend
                    self.app.config.backtest_mamba3_blend_weight = blend
                    self.mamba3_blend_weight_var.set(f"{blend:.2f}")
                except (TypeError, ValueError):
                    pass
            if "use_strict_risk_layer" in advanced_settings:
                strict_risk = bool(advanced_settings.get("use_strict_risk_layer", False))
                self.config.next_gen_use_strict_risk_layer = strict_risk
                self.app.config.next_gen_use_strict_risk_layer = strict_risk

            self._apply_model_record_layer_toggles_to_config(record)
            return record

    def _backtest_tree_values_to_text(self, values: dict[str, object]) -> str:
            lines = ["Backtest row details", ""]
            for key in (
                "run",
                "time",
                "mode",
                "preset",
                "model_id",
                "scenario",
                "symbol",
                "tf",
                "period",
                "deposit",
                "risk",
                "confidence",
                "blend",
                "lot",
                "score",
                "trades",
                "win_rate",
                "net_pnl",
                "profit_pct",
                "sharpe",
                "end_balance",
                "dd_amount",
                "dd_pct",
            ):
                lines.append(f"{key}: {values.get(key, '-')}")
            return "\n".join(lines)
