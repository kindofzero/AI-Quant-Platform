from __future__ import annotations

import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from runtime.job_client import LocalJobClient


class DiagnosticsController:
    """Model health snapshot and UI diagnostics helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _build_model_health_snapshot_panel(self, parent: ttk.Frame) -> None:
        panel = ttk.Frame(parent, style="Card.TFrame", padding=(14, 10))
        panel.pack(fill="x", pady=(0, 10))
        for column in range(3):
            panel.grid_columnconfigure(column, weight=1, uniform="health_snapshot")

        header = ttk.Frame(panel, style="Card.TFrame")
        header.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        header.grid_columnconfigure(0, weight=1)
        ttk.Label(header, text="Health Snapshot", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(
            header,
            text=self._with_icon("↻", "Refresh health"),
            style="Neutral.TButton",
            command=lambda: self._refresh_health_snapshot(ping_bridge=True),
        ).grid(row=0, column=1, sticky="e")
        ttk.Button(
            header,
            text=self._with_icon("◷", "System snapshot"),
            style="Quiet.TButton",
            command=self._show_system_snapshot_dialog,
        ).grid(row=0, column=2, sticky="e", padx=(8, 0))

        cards = [
            ("MT5 Runtime", self.mt5_runtime_state_var, "Connection state from the terminal connector."),
            ("Mamba-2 Bridge", self.mamba2_bridge_health_var, "Passive WSL bridge pulse; no heavy startup unless needed."),
            ("Queue", self.queue_status_var, "Current process queue and active workload."),
            ("Active Model", self.active_model_topbar_var, "Model currently applied to live/backtest controls."),
            ("Last Backtest", self.health_last_backtest_var, "Most recent backtest already loaded in this session."),
            ("Last Training", self.health_last_training_var, "Most recent training or resume result."),
        ]
        for index, (title, text_var, hint) in enumerate(cards):
            self._build_health_snapshot_card(panel, index + 1, title, text_var, hint)

        ttk.Label(
            panel,
            textvariable=self.health_snapshot_updated_var,
            style="Muted.TLabel",
            wraplength=1200,
            justify="left",
        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self._refresh_health_snapshot()

    def _show_system_snapshot_dialog(self) -> None:
        try:
            snapshot = LocalJobClient.from_root(Path(getattr(self.app, "root", Path.cwd()))).system_snapshot(
                bridge_host="127.0.0.1",
                bridge_port=int(str(self.wsl_mamba2_bridge_port_var.get() if hasattr(self, "wsl_mamba2_bridge_port_var") else "8765") or "8765"),
            )
        except Exception as exc:
            self._record_diagnostic(f"System snapshot failed: {exc}", source="Model Health")
            messagebox.showerror("System snapshot", f"System snapshot failed:\n{exc}")
            return
        model = snapshot.get("active_model", {}) if isinstance(snapshot.get("active_model"), dict) else {}
        processes = snapshot.get("processes", {}) if isinstance(snapshot.get("processes"), dict) else {}
        python_processes = processes.get("python", {}) if isinstance(processes.get("python"), dict) else {}
        wsl_processes = processes.get("wsl", {}) if isinstance(processes.get("wsl"), dict) else {}
        bridge = snapshot.get("mamba2_bridge", {}) if isinstance(snapshot.get("mamba2_bridge"), dict) else {}
        bridge_launchers = bridge.get("launchers", {}) if isinstance(bridge.get("launchers"), dict) else {}
        wsl = snapshot.get("wsl", {}) if isinstance(snapshot.get("wsl"), dict) else {}
        gpu = snapshot.get("gpu", {}) if isinstance(snapshot.get("gpu"), dict) else {}
        gpu_lines: list[str] = []
        if gpu.get("available"):
            for gpu_item in gpu.get("gpus", []):
                if isinstance(gpu_item, dict):
                    gpu_lines.append(
                        f"{gpu_item.get('name', '-')} | util {gpu_item.get('utilization_pct', '-')}% | "
                        f"mem {gpu_item.get('memory_used_mb', '-')}/{gpu_item.get('memory_total_mb', '-')} MB "
                        f"({gpu_item.get('memory_used_pct', '-')}%)"
                    )
        else:
            gpu_lines.append(f"unavailable: {gpu.get('error', '-')}")
        running_wsl = wsl.get("running", []) if isinstance(wsl.get("running"), list) else []
        lines = [
            f"Time: {snapshot.get('time', '-')}",
            f"Active model: {model.get('symbol', '-')}/{model.get('timeframe', '-')} | family={model.get('family', '-')} | scenario={model.get('scenario', '-')} | status={model.get('status', '-') or '-'} | id={model.get('model_id', '-') or '-'}",
            f"Python processes: {python_processes.get('count', 0)} | memory={python_processes.get('memory_mb', 0)} MB",
            f"WSL processes: {wsl_processes.get('count', 0)} | memory={wsl_processes.get('memory_mb', 0)} MB",
            f"WSL running: {', '.join(str(item.get('name', '-')) for item in running_wsl if isinstance(item, dict)) or '-'}",
            f"Mamba-2 bridge: port_open={'yes' if bridge.get('port_open') else 'no'} | ready={'yes' if bridge.get('ready') else 'no'} | {bridge.get('host', '127.0.0.1')}:{bridge.get('port', '-')} | launchers={bridge_launchers.get('count', 0)}",
            "GPU: " + " ; ".join(gpu_lines),
        ]
        latest_job = snapshot.get("latest_job", {}) if isinstance(snapshot.get("latest_job"), dict) else {}
        if latest_job:
            event = latest_job.get("last_event", {}) if isinstance(latest_job.get("last_event"), dict) else {}
            lines.append(f"Latest job: {latest_job.get('job_id', '-')} | event={event.get('event', event.get('status', '-'))}")
        message = "\n".join(lines)
        if bool(bridge.get("port_open")) and not bool(bridge.get("ready")):
            self._record_diagnostic("Mamba-2 bridge port is open but health is not ready.", source="System snapshot")
        messagebox.showinfo("System snapshot", message)

    def _build_diagnostics_panel(self, parent: ttk.Frame) -> None:
        panel = ttk.Frame(parent, style="Card.TFrame", padding=(14, 10))
        panel.pack(fill="x", pady=(0, 10))
        panel.grid_columnconfigure(0, weight=1)
        header = ttk.Frame(panel, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        header.grid_columnconfigure(1, weight=1)
        ttk.Label(header, text="Diagnostics", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, textvariable=self.diagnostics_status_var, style="Muted.TLabel").grid(row=0, column=1, sticky="w", padx=(12, 0))
        ttk.Button(header, text=self._with_icon("⧉", "Copy selected"), style="Quiet.TButton", command=self._copy_selected_diagnostic).grid(row=0, column=2, sticky="e", padx=(8, 0))
        ttk.Button(header, text=self._with_icon("×", "Clear"), style="Quiet.TButton", command=self._clear_diagnostics).grid(row=0, column=3, sticky="e", padx=(8, 0))

        columns = ("time", "category", "severity", "message", "next_step")
        self.diagnostics_tree = ttk.Treeview(panel, columns=columns, show="headings", height=5)
        widths = {
            "time": 145,
            "category": 130,
            "severity": 85,
            "message": 520,
            "next_step": 520,
        }
        for column in columns:
            self.diagnostics_tree.heading(column, text=column.replace("_", " ").title())
            self.diagnostics_tree.column(column, width=widths.get(column, 120), anchor="w", stretch=(column in {"message", "next_step"}))
        self.diagnostics_tree.tag_configure("danger", background="#FDECEC")
        self.diagnostics_tree.tag_configure("warning", background="#FFF6D8")
        self.diagnostics_tree.tag_configure("info", background="#EAF2FF")
        scroll_y = ttk.Scrollbar(panel, orient="vertical", command=self.diagnostics_tree.yview)
        self.diagnostics_tree.configure(yscrollcommand=scroll_y.set)
        self.diagnostics_tree.grid(row=1, column=0, sticky="ew")
        scroll_y.grid(row=1, column=1, sticky="ns")
        self._load_recent_diagnostics_from_store()
        self._refresh_diagnostics_tree()

    def _status_message_is_diagnostic(self, message: str) -> bool:
        text = str(message or "").strip().lower()
        if not text:
            return False
        markers = (
            "failed",
            "error",
            "cannot ",
            "invalid params",
            "empty ohlcv",
            "missing feature",
            "out of memory",
            "cuda",
            "ipc",
            "disconnected",
            "compatibility",
        )
        return any(marker in text for marker in markers)

    def _classify_diagnostic_message(self, message: str) -> tuple[str, str, str]:
        text = str(message or "")
        lowered = text.lower()
        if any(marker in lowered for marker in ("cannot fetch rates", "invalid params", "empty ohlcv", "rates range", "history")):
            return (
                "MT5 history",
                "danger",
                "Open/select the symbol in MT5, request bars/history for the needed dates, restart MT5 if needed, then rerun.",
            )
        if any(marker in lowered for marker in ("mt5", "ipc", "initialize failed", "disconnected", "pipe server")):
            return (
                "MT5 terminal",
                "danger",
                "Reconnect MT5, wait until account is connected, close duplicate testers, then launch the task again.",
            )
        if any(marker in lowered for marker in ("missing feature", "feature with name", "compatibility", "model_dataset_compatibility")):
            return (
                "Model compatibility",
                "danger",
                "Use the model trained with the same feature set/scenario or retrain the selected model after feature changes.",
            )
        if any(marker in lowered for marker in ("out of memory", "cuda", "create dibsection", "resources of memory", "insufficient memory")):
            return (
                "Memory/GPU",
                "danger",
                "Lower GPU batch/sequence length, close duplicate app/bridge processes, then use resume/repair instead of starting from zero.",
            )
        if any(marker in lowered for marker in ("mamba-2", "mamba2", "wsl", "ubuntu", "bridge")):
            return (
                "Mamba-2 bridge",
                "warning",
                "Use Check bridge. If stale, start bridge once; if duplicate, stop bridge/Ubuntu and relaunch cleanly.",
            )
        if any(marker in lowered for marker in ("ai exit", "strict risk", "no trades", "waiting_for_new_closed_bar", "risk gate")):
            return (
                "Signal/Risk",
                "warning",
                "Check AI Exit, Strict Risk, confidence, market-hours and closed-bar settings; compare with a relaxed preset in backtest.",
            )
        if any(marker in lowered for marker in ("leaderboard", "trained model catalog", "top 10", "ranking")):
            return (
                "Registry/UI data",
                "warning",
                "Refresh the panel manually. If it repeats, inspect registry/report paths and avoid auto-refresh during heavy training.",
            )
        return (
            "General",
            "info",
            "Open Log/Task Monitor details. If the same issue repeats, use repair/resume and keep the original report path.",
        )

    def _record_diagnostic(self, message: str, *, source: str = "GUI") -> None:
        clean_message = " ".join(str(message or "").strip().split())
        if not clean_message:
            return
        category, severity, next_step = self._classify_diagnostic_message(clean_message)
        now = time.monotonic()
        last_category, last_message, last_time = self._last_diagnostic_signature
        if category == last_category and clean_message == last_message and now - last_time < 8.0:
            return
        self._last_diagnostic_signature = (category, clean_message, now)
        record = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "category": category,
            "severity": severity,
            "message": f"{source}: {clean_message}",
            "next_step": next_step,
        }
        self.diagnostic_records.insert(0, record)
        if len(self.diagnostic_records) > 80:
            self.diagnostic_records = self.diagnostic_records[:80]
        self._persist_diagnostic_record(
            {
                "category": category,
                "severity": severity,
                "source": source,
                "message": clean_message,
                "next_step": next_step,
                "job_id": self.current_job_id or "",
                "context": {
                    "running_mode": self.running_mode or "",
                    "last_process_mode": self.last_process_mode or "",
                    "last_process_action_key": self.last_process_action_key or "",
                    "selected_symbol": self.selected_symbol_var.get() if hasattr(self, "selected_symbol_var") else "",
                },
            }
        )
        self.diagnostics_status_var.set(f"Diagnostics: latest {category} / {severity}")
        self._refresh_diagnostics_tree()

    def _persist_diagnostic_record(self, record: dict[str, object]) -> None:
        try:
            self._diagnostics_store.append(record)
        except Exception:
            # Diagnostics must never be allowed to make the trading UI unstable.
            return

    def _load_recent_diagnostics_from_store(self, *, limit: int = 30) -> None:
        if self.diagnostic_records:
            return
        try:
            payload = self._diagnostics_store.list(limit=limit)
        except Exception:
            return
        items = payload.get("items", []) if isinstance(payload, dict) else []
        if not isinstance(items, list):
            return
        records: list[dict[str, str]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            source = str(item.get("source", "") or "").strip()
            message = str(item.get("message", "") or "").strip()
            records.append(
                {
                    "time": str(item.get("ts", "") or "-").replace("T", " ")[:19],
                    "category": str(item.get("category", "") or "General"),
                    "severity": str(item.get("severity", "") or "info"),
                    "message": f"{source}: {message}" if source else message,
                    "next_step": str(item.get("next_step", "") or "-"),
                }
            )
        self.diagnostic_records = records[:80]

    def _refresh_diagnostics_tree(self) -> None:
        tree = getattr(self, "diagnostics_tree", None)
        if tree is None:
            return
        for item_id in tree.get_children(""):
            tree.delete(item_id)
        for record in self.diagnostic_records[:30]:
            severity = str(record.get("severity", "info") or "info")
            tree.insert(
                "",
                tk.END,
                values=(
                    record.get("time", "-"),
                    record.get("category", "-"),
                    severity,
                    record.get("message", "-"),
                    record.get("next_step", "-"),
                ),
                tags=(severity,),
            )
        if not self.diagnostic_records:
            self.diagnostics_status_var.set("Diagnostics: no recent issues")

    def _copy_selected_diagnostic(self) -> None:
        tree = getattr(self, "diagnostics_tree", None)
        if tree is None:
            return
        selection = tree.selection()
        if not selection:
            self._copy_plain_text("\n".join(str(record) for record in self.diagnostic_records[:5]), "diagnostics")
            return
        values = tree.item(selection[0], "values")
        self._copy_plain_text(" | ".join(str(value) for value in values), "diagnostic row")

    def _clear_diagnostics(self) -> None:
        self.diagnostic_records.clear()
        self._last_diagnostic_signature = ("", "", 0.0)
        try:
            self._diagnostics_store.clear()
        except Exception:
            pass
        self._refresh_diagnostics_tree()
