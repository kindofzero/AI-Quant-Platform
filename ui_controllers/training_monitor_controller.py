from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any
import tkinter as tk


class TrainingMonitorController:
    """Training progress monitor window and event rendering helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _open_training_monitor_window(self) -> None:
            if self.training_monitor_window is not None and self.training_monitor_window.winfo_exists():
                self._raise_training_monitor_window()
                return

            window = tk.Toplevel(self.root)
            window.title("Training Monitor")
            try:
                screen_width = max(int(window.winfo_screenwidth()), 1024)
                screen_height = max(int(window.winfo_screenheight()), 720)
            except Exception:
                screen_width, screen_height = 1280, 820
            monitor_width = min(1280, max(980, int(screen_width * 0.94)))
            monitor_height = min(820, max(620, int(screen_height * 0.86)))
            monitor_x = max(0, (screen_width - monitor_width) // 2)
            monitor_y = max(0, min(32, (screen_height - monitor_height) // 3))
            window.geometry(f"{monitor_width}x{monitor_height}+{monitor_x}+{monitor_y}")
            window.minsize(min(980, monitor_width), min(620, monitor_height))
            window.resizable(True, True)
            window.configure(bg="#f4f7fb")
            window.protocol("WM_DELETE_WINDOW", self._close_training_monitor_window)
            self.training_monitor_window = window

            shell = ttk.Frame(window, style="Root.TFrame", padding=14)
            shell.pack(fill="both", expand=True)
            shell.grid_columnconfigure(0, weight=1)
            shell.grid_rowconfigure(2, weight=0)
            shell.grid_rowconfigure(3, weight=3)
            shell.grid_rowconfigure(4, weight=4)

            header_bar = ttk.Frame(shell, style="Root.TFrame")
            header_bar.grid(row=0, column=0, sticky="ew")
            header_bar.grid_columnconfigure(0, weight=1)
            ttk.Label(header_bar, text="Training Monitor", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
            ttk.Button(
                header_bar,
                text=self._with_icon("■", "Stop now"),
                style="Danger.TButton",
                command=self._stop_training_forcefully,
            ).grid(row=0, column=1, sticky="e", padx=(12, 0))
            ttk.Label(
                shell,
                text="Standalone training window with live stages, epoch progress, diagnostics, and an always-visible stop control.",
                style="SubHeading.TLabel",
                wraplength=max(760, monitor_width - 180),
                justify="left",
            ).grid(row=1, column=0, sticky="w", pady=(4, 12))

            summary = ttk.Frame(shell, style="Card.TFrame", padding=(12, 10))
            summary.grid(row=2, column=0, sticky="ew", pady=(0, 10))
            summary.grid_columnconfigure(0, weight=3, uniform="training_monitor_summary")
            summary.grid_columnconfigure(1, weight=2, uniform="training_monitor_summary")
            ttk.Label(summary, textvariable=self.training_monitor_run_var, style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
            ttk.Label(summary, textvariable=self.training_monitor_stage_var, style="Body.TLabel", wraplength=max(420, int(monitor_width * 0.42)), justify="left").grid(row=1, column=0, sticky="w", pady=(8, 0))
            ttk.Label(summary, textvariable=self.training_monitor_component_var, style="Body.TLabel", wraplength=max(420, int(monitor_width * 0.42)), justify="left").grid(row=2, column=0, sticky="w", pady=(6, 0))
            ttk.Label(summary, textvariable=self.training_monitor_detail_var, style="Body.TLabel", wraplength=max(420, int(monitor_width * 0.42)), justify="left").grid(row=3, column=0, sticky="w", pady=(6, 0))
            ttk.Label(summary, textvariable=self.training_monitor_epoch_var, style="Body.TLabel", wraplength=max(320, int(monitor_width * 0.33)), justify="left").grid(row=0, column=1, sticky="w")
            ttk.Label(summary, textvariable=self.training_monitor_eta_var, style="Body.TLabel", wraplength=max(320, int(monitor_width * 0.33)), justify="left").grid(row=3, column=1, sticky="w", pady=(6, 0))
            self.training_monitor_progress_bar = ttk.Progressbar(summary, orient="horizontal", mode="determinate", maximum=100, value=0)
            self.training_monitor_progress_bar.grid(row=1, column=1, sticky="ew", pady=(8, 0))
            self.training_epoch_progress_bar = ttk.Progressbar(summary, orient="horizontal", mode="determinate", maximum=100, value=0)
            self.training_epoch_progress_bar.grid(row=2, column=1, sticky="ew", pady=(8, 0))
            action_bar = ttk.Frame(summary, style="CardInner.TFrame")
            action_bar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(12, 0))
            for column in range(3):
                action_bar.grid_columnconfigure(column, weight=1)
            ttk.Button(
                action_bar,
                text=self._with_icon("■", "Stop training"),
                style="Danger.TButton",
                command=self._stop_training_forcefully,
            ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
            ttk.Button(
                action_bar,
                text=self._with_icon("▶", "Resume / continue"),
                style="Accent.TButton",
                command=self._resume_training_from_last_checkpoint,
            ).grid(row=0, column=1, sticky="ew", padx=(0, 8))
            ttk.Button(
                action_bar,
                text=self._with_icon("⧉", "Copy manifest path"),
                style="Neutral.TButton",
                command=self._copy_last_training_manifest_path,
            ).grid(row=0, column=2, sticky="ew")

            stages_card = ttk.Frame(shell, style="Card.TFrame", padding=12)
            stages_card.grid(row=3, column=0, sticky="nsew", pady=(0, 10))
            stages_card.grid_columnconfigure(0, weight=1)
            stages_card.grid_rowconfigure(1, weight=1)
            ttk.Label(stages_card, text="Stage Timeline", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
            stages_host = ttk.Frame(stages_card, style="Card.TFrame")
            stages_host.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
            self.training_stage_tree = self._build_tree(
                stages_host,
                ["stage", "status", "progress", "detail"],
                {"stage": 220, "status": 100, "progress": 90, "detail": 600},
            )
            self.training_stage_tree.tag_configure("status_running", foreground="#1769e0")
            self.training_stage_tree.tag_configure("status_done", foreground="#0f9f6e")
            self.training_stage_tree.tag_configure("status_warning", foreground="#d98e04")
            self.training_stage_tree.tag_configure("status_error", foreground="#d5475f")
            self.training_stage_tree.tag_configure("status_idle", foreground="#64748b")

            log_card = ttk.Frame(shell, style="Card.TFrame", padding=12)
            log_card.grid(row=4, column=0, sticky="nsew")
            log_card.grid_columnconfigure(0, weight=1)
            log_card.grid_rowconfigure(1, weight=1)
            header = ttk.Frame(log_card, style="CardInner.TFrame")
            header.grid(row=0, column=0, sticky="ew")
            header.grid_columnconfigure(0, weight=1)
            ttk.Label(header, text="Detailed Events", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
            ttk.Button(
                header,
                text=self._with_icon("⧉", "Copy monitor log"),
                style="Neutral.TButton",
                command=lambda: self._copy_text_widget(self.training_monitor_text, all_text=True, label="training monitor log"),
            ).grid(row=0, column=1, sticky="e")
            log_host = ttk.Frame(log_card, style="Card.TFrame")
            log_host.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
            self.training_monitor_text = tk.Text(
                log_host,
                wrap="word",
                bg="#fffdf9",
                fg="#203040",
                relief="flat",
                font=("Consolas", 10),
                padx=12,
                pady=12,
                height=14,
            )
            monitor_scroll = ttk.Scrollbar(log_host, orient="vertical", command=self.training_monitor_text.yview)
            self.training_monitor_text.configure(yscrollcommand=monitor_scroll.set)
            self.training_monitor_text.pack(side="left", fill="both", expand=True)
            monitor_scroll.pack(side="right", fill="y")
            self._bind_text_actions(self.training_monitor_text, "training monitor log")
            self._raise_training_monitor_window()
    def _raise_training_monitor_window(self) -> None:
            window = self.training_monitor_window
            if window is None or not window.winfo_exists():
                return
            try:
                self.root.update_idletasks()
                root_x = int(self.root.winfo_rootx())
                root_y = int(self.root.winfo_rooty())
                screen_width = int(self.root.winfo_screenwidth())
                screen_height = int(self.root.winfo_screenheight())
                width = min(1280, max(980, int(screen_width * 0.94)))
                height = min(820, max(620, int(screen_height * 0.86)))
                x = min(max(root_x + 48, 0), max(screen_width - width - 8, 0))
                y = max(root_y + 32, 0)
                y = min(y, max(screen_height - height - 32, 0))
                window.geometry(f"{width}x{height}+{x}+{y}")
            except Exception:
                pass
            try:
                window.deiconify()
                window.lift()
                window.focus_force()
                window.attributes("-topmost", True)
                window.after(1600, lambda: window.winfo_exists() and window.attributes("-topmost", False))
            except Exception:
                pass
    def _close_training_monitor_window(self) -> None:
            if self.training_monitor_window is not None and self.training_monitor_window.winfo_exists():
                self.training_monitor_window.destroy()
            self.training_monitor_window = None
            self.training_stage_tree = None
            self.training_monitor_text = None
            self.training_epoch_progress_bar = None
            self.training_monitor_progress_bar = None
    def _reset_training_monitor_state(self, *, symbol: str, timeframe: str) -> None:
            self.training_stage_rows.clear()
            self._training_monitor_finalized = False
            self._training_snapshot_manifest_path = ""
            self._last_training_resume_manifest_path = ""
            self.training_monitor_started_at = time.time()
            self.training_monitor_run_var.set(
                f"Run: {symbol} {timeframe} | family={self.stack_family_var.get().strip() or self.config.stack_family}"
            )
            self.training_monitor_stage_var.set("Stage: queued | MT5 data download will run first")
            self.training_monitor_component_var.set("Component: waiting for MT5 dataset snapshot")
            self.training_monitor_epoch_var.set("Epoch: -")
            self.training_monitor_detail_var.set("Details: first step downloads MT5 OHLCV/context data, then training can continue offline")
            self.training_monitor_eta_var.set("ETA: estimating...")
            if self.training_monitor_progress_bar is not None:
                self.training_monitor_progress_bar.configure(mode="determinate")
                self.training_monitor_progress_bar["value"] = 0
            if self.training_epoch_progress_bar is not None:
                self.training_epoch_progress_bar.configure(mode="determinate")
                self.training_epoch_progress_bar["value"] = 0
            if self.training_stage_tree is not None:
                for row_id in self.training_stage_tree.get_children():
                    self.training_stage_tree.delete(row_id)
            if self.training_monitor_text is not None:
                self.training_monitor_text.delete("1.0", tk.END)
            self._append_training_monitor_log(
                f"Queued training monitor for {symbol} {timeframe} | family={self.stack_family_var.get().strip() or self.config.stack_family}"
            )
            self._append_training_monitor_log(
                "[data] Waiting for MT5 data download: primary timeframe + multi-timeframe context will be saved to local parquet files before model training starts."
            )
    def _append_training_monitor_log(self, message: str) -> None:
            if self.training_monitor_text is None:
                return
            self._append_text_line(self.training_monitor_text, message)
    def _finalize_training_monitor_stage_rows(self, final_status: str = "done") -> None:
            self._training_monitor_finalized = True
            if self.training_stage_tree is None:
                return
            normalized_final = str(final_status or "done").strip().lower()
            display_status = "done" if normalized_final in {"trained", "done", "completed", "finished", "success"} else final_status
            row_tags = (self._training_status_tag(display_status),)
            for row_id in list(self.training_stage_tree.get_children()):
                values = list(self.training_stage_tree.item(row_id, "values") or ())
                if len(values) < 2:
                    continue
                status = str(values[1] or "").strip().lower()
                if status in {"running", "started", "active", "in_progress", "progress"}:
                    values[1] = display_status
                    self.training_stage_tree.item(row_id, values=values, tags=row_tags)
    def _update_training_eta(self, percent: float, status: str) -> None:
            normalized = status.strip().lower()
            if normalized in {"done", "completed", "success", "finished"}:
                self.training_monitor_eta_var.set("ETA: done")
                return
            if normalized in {"error", "failed"}:
                self.training_monitor_eta_var.set("ETA: stopped")
                return
            if self.training_monitor_started_at is None or percent <= 0.0:
                self.training_monitor_eta_var.set("ETA: estimating...")
                return
            elapsed = max(time.time() - self.training_monitor_started_at, 0.0)
            if elapsed <= 0.0:
                self.training_monitor_eta_var.set("ETA: estimating...")
                return
            total_estimated = elapsed / (percent / 100.0)
            remaining = max(total_estimated - elapsed, 0.0)
            self.training_monitor_eta_var.set(f"ETA: {self._format_eta_seconds(remaining)}")
    def _apply_training_stage_event(self, payload: dict[str, object]) -> None:
            stage_key = str(payload.get("stage_key", "") or "")
            title = str(payload.get("title", stage_key or "stage"))
            status = str(payload.get("status", "-") or "-")
            percent = max(0.0, min(float(payload.get("percent", 0.0) or 0.0), 100.0))
            message = str(payload.get("message", "") or "")
            detail = str(payload.get("detail", "") or "")
            component = str(payload.get("component", stage_key or "-") or "-")
            if (
                bool(getattr(self, "_training_monitor_finalized", False))
                and status.strip().lower() in {"running", "started", "active", "in_progress", "progress"}
            ):
                self._append_training_monitor_log(f"[stage:ignored-after-finish] {title} | {status} | {percent:.1f}% | {message} | {detail}")
                return
            self._auto_open_training_monitor_for_active_training(reason="training stage event")

            self.training_monitor_stage_var.set(f"Stage: {title} | {status}")
            self.training_monitor_component_var.set(f"Component: {component}")
            self.training_monitor_detail_var.set(f"Details: {detail or message or '-'}")
            self._update_training_eta(percent, status)
            if self.running_mode in {"train_stack", "repair_stack", "night_train"}:
                self._set_progress(percent, f"{title}: {status} - {message or detail or component}")
            if self.training_monitor_progress_bar is not None:
                self.training_monitor_progress_bar.configure(mode="determinate")
                self.training_monitor_progress_bar["value"] = percent

            if self.training_stage_tree is not None:
                values = (title, status, f"{percent:.1f}%", detail or message)
                existing = self.training_stage_rows.get(stage_key)
                row_tags = (self._training_status_tag(status),)
                if existing:
                    self.training_stage_tree.item(existing, values=values, tags=row_tags)
                else:
                    self.training_stage_rows[stage_key] = self.training_stage_tree.insert("", tk.END, values=values, tags=row_tags)

            self._append_training_monitor_log(f"[stage] {title} | {status} | {percent:.1f}% | {message} | {detail}")
            if stage_key in {"save_manifest", "offline_snapshot_ready"} and status.strip().lower() in {"done", "completed", "success", "finished"}:
                if detail:
                    self._last_training_resume_manifest_path = detail
                self._show_training_data_snapshot_ready(detail, percent=percent)
    def _show_training_data_snapshot_ready(self, manifest_path: str, *, percent: float) -> None:
            manifest_path = str(manifest_path or "").strip()
            if not manifest_path or manifest_path == self._training_snapshot_manifest_path:
                return
            path = Path(manifest_path)
            if not path.exists():
                return
            try:
                manifest = json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:
                self._append_training_monitor_log(f"[data-ready] Cannot read source manifest: {path} | {exc}")
                return

            self._training_snapshot_manifest_path = manifest_path
            self._last_training_resume_manifest_path = manifest_path
            symbol = str(manifest.get("symbol", "-") or "-")
            timeframe = str(manifest.get("timeframe", "-") or "-")
            start_date = str(manifest.get("start_date", "-") or "-")
            end_date = str(manifest.get("end_date", "-") or "-")
            records = list(manifest.get("snapshot_records", []) or [])

            def sort_key(record: object) -> tuple[int, str]:
                payload = dict(record or {})
                role = str(payload.get("role", "") or "").lower()
                tf = str(payload.get("timeframe", "") or "")
                return (0 if role == "primary" else 1, tf)

            rows_by_tf: list[str] = []
            total_rows = 0
            for record in sorted(records, key=sort_key):
                payload = dict(record or {})
                tf = str(payload.get("timeframe", "-") or "-")
                role = str(payload.get("role", "-") or "-")
                row_count = int(payload.get("row_count", 0) or 0)
                total_rows += row_count
                rows_by_tf.append(f"{tf}={row_count:,} ({role})")

            summary = ", ".join(rows_by_tf) if rows_by_tf else "no snapshot records"
            self.training_monitor_detail_var.set(
                f"Details: MT5 data downloaded locally | {symbol} {timeframe} | {start_date}..{end_date} | {summary}"
            )
            if self.training_stage_tree is not None:
                values = (
                    "MT5 Data Download",
                    "done",
                    f"{percent:.1f}%",
                    f"{symbol} {timeframe} | total_rows={total_rows:,} | {summary}",
                )
                existing = self.training_stage_rows.get("mt5_data_downloaded")
                if existing:
                    self.training_stage_tree.item(existing, values=values, tags=("status_done",))
                else:
                    self.training_stage_rows["mt5_data_downloaded"] = self.training_stage_tree.insert(
                        "", tk.END, values=values, tags=("status_done",)
                    )

            self._append_training_monitor_log("[data-ready] MT5 data downloaded and saved locally. Internet can be disconnected after this line if local model files are already available.")
            self._append_training_monitor_log(
                f"[data-ready] {symbol} {timeframe} | period={start_date}..{end_date} | total_rows={total_rows:,}"
            )
            self._append_training_monitor_log(f"[data-ready] timeframes: {summary}")
            self._append_training_monitor_log(f"[data-ready] manifest: {path}")
    def _apply_training_epoch_event(self, payload: dict[str, object]) -> None:
            self._auto_open_training_monitor_for_active_training(reason="training epoch event")
            timeframe = str(payload.get("timeframe", "") or "-")
            architecture = str(payload.get("architecture", "") or "-").upper()
            epoch = int(payload.get("epoch", 0) or 0)
            epochs = max(int(payload.get("epochs", 0) or 0), 1)
            detail = str(payload.get("detail", "") or "")
            percent = max(0.0, min((epoch / epochs) * 100.0, 100.0))
            self.training_monitor_epoch_var.set(f"Epoch: {epoch}/{epochs} | {timeframe} {architecture}")
            if self.running_mode in {"train_stack", "repair_stack", "night_train"}:
                self._set_progress(percent, f"Epoch {epoch}/{epochs}: {timeframe} {architecture} {detail}".strip())
            if self.training_epoch_progress_bar is not None:
                self.training_epoch_progress_bar.configure(mode="determinate")
                self.training_epoch_progress_bar["value"] = percent
            self._append_training_monitor_log(f"[epoch] {timeframe} {architecture} | {epoch}/{epochs} | {detail}")
