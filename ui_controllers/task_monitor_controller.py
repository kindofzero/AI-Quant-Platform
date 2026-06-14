from __future__ import annotations
from stack_aliases import canonical_stack_family

import json
import threading
import time
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any
import tkinter as tk


class TaskMonitorController:
    """Task Monitor, local queue status, and bridge-health UI actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _build_task_monitor_panel(self, parent: ttk.Frame) -> None:
            panel = ttk.Frame(parent, style="Panel.TFrame", padding=10)
            panel.grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=(8, 0))
            panel.grid_columnconfigure(0, weight=1)
            header = ttk.Frame(panel, style="Panel.TFrame")
            header.grid(row=0, column=0, sticky="ew")
            header.grid_columnconfigure(1, weight=1)
            ttk.Label(header, text="Task Monitor", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
            self.task_monitor_status_var = tk.StringVar(value="Jobs: refresh to inspect recent tasks.")
            ttk.Label(header, textvariable=self.task_monitor_status_var, style="CardTitle.TLabel").grid(row=0, column=1, sticky="w", padx=(12, 0))
            ttk.Button(header, text="Refresh jobs", style="Neutral.TButton", command=self._refresh_task_monitor).grid(row=0, column=2, sticky="e", padx=(8, 0))
            ttk.Button(
                header,
                text="Run queued",
                style="Success.TButton",
                command=lambda: self._process_local_job_queue_until_idle(reason="task_monitor"),
            ).grid(row=0, column=3, sticky="e", padx=(8, 0))
            ttk.Button(header, text="Run one", style="Quiet.TButton", command=self._process_local_job_queue_once).grid(row=0, column=4, sticky="e", padx=(8, 0))
            ttk.Button(header, text="Open log", style="Quiet.TButton", command=self._open_selected_task_log).grid(row=0, column=5, sticky="e", padx=(8, 0))
            ttk.Button(header, text="Copy path", style="Quiet.TButton", command=self._copy_selected_task_log_path).grid(row=0, column=6, sticky="e", padx=(8, 0))
            ttk.Button(header, text="Run again", style="Success.TButton", command=self._run_selected_task_again).grid(row=0, column=7, sticky="e", padx=(8, 0))
            ttk.Button(header, text="Resume", style="Neutral.TButton", command=self._resume_selected_task).grid(row=0, column=8, sticky="e", padx=(8, 0))
            ttk.Button(header, text="Cancel queued", style="Danger.TButton", command=self._cancel_selected_queued_task).grid(row=0, column=9, sticky="e", padx=(8, 0))

            filters = ttk.Frame(panel, style="Panel.TFrame")
            filters.grid(row=1, column=0, sticky="ew", pady=(8, 0))
            ttk.Label(filters, text="Show:", style="Muted.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 8))
            filter_items = [
                ("Queued", self.task_monitor_filter_queued_var),
                ("Running", self.task_monitor_filter_running_var),
                ("Failed", self.task_monitor_filter_failed_var),
                ("Finished", self.task_monitor_filter_finished_var),
            ]
            for index, (label, variable) in enumerate(filter_items, start=1):
                ttk.Checkbutton(filters, text=label, variable=variable, command=self._refresh_task_monitor).grid(
                    row=0,
                    column=index,
                    sticky="w",
                    padx=(0, 10),
                )

            table_host = ttk.Frame(panel, style="Panel.TFrame")
            table_host.grid(row=2, column=0, sticky="ew", pady=(8, 0))
            table_host.grid_columnconfigure(0, weight=1)
            columns = ("job_id", "kind", "status", "started", "finished", "events", "path")
            self.task_monitor_tree = ttk.Treeview(table_host, columns=columns, show="headings", height=6)
            widths = {
                "job_id": 230,
                "kind": 110,
                "status": 100,
                "started": 150,
                "finished": 150,
                "events": 70,
                "path": 520,
            }
            for column in columns:
                self.task_monitor_tree.heading(column, text=column.replace("_", " ").title())
                self.task_monitor_tree.column(column, width=widths.get(column, 120), anchor="w", stretch=(column == "path"))
            task_scroll = ttk.Scrollbar(table_host, orient="vertical", command=self.task_monitor_tree.yview)
            self.task_monitor_tree.configure(yscrollcommand=task_scroll.set)
            self.task_monitor_tree.grid(row=0, column=0, sticky="ew")
            task_scroll.grid(row=0, column=1, sticky="ns")

    def _job_store_root(self) -> Path:
            try:
                return Path(getattr(self._job_runner.store, "root", Path(getattr(self.app, "root", Path.cwd())) / ".runtime" / "jobs"))
            except Exception:
                return Path(getattr(self.app, "root", Path.cwd())) / ".runtime" / "jobs"

    def _read_job_summary(self, path: Path) -> dict[str, object]:
            job_id = path.stem
            if job_id.endswith("_result"):
                job_id = job_id[: -len("_result")]
            events = 0
            kind = "-"
            status = "-"
            started = "-"
            finished = "-"
            try:
                if path.suffix.lower() == ".json":
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    kind = str(payload.get("kind", "-") or "-")
                    status = str(payload.get("status", "-") or "-")
                    started = str(payload.get("started_at", "-") or "-")
                    finished = str(payload.get("finished_at", "-") or "-")
                    events = 1
                else:
                    with path.open("r", encoding="utf-8") as handle:
                        for line in handle:
                            line = line.strip()
                            if not line:
                                continue
                            events += 1
                            try:
                                row = json.loads(line)
                            except Exception:
                                continue
                            event_name = str(row.get("event", "") or "")
                            request = dict(row.get("request", {}) or {}) if isinstance(row.get("request", {}), dict) else {}
                            kind = str(request.get("kind", kind) or kind)
                            if event_name == "job_start":
                                status = "running"
                                started = str(row.get("ts", started) or started)
                            elif event_name in {"job_finish", "job_done"}:
                                status = str(row.get("status", "finished") or "finished")
                                finished = str(row.get("ts", finished) or finished)
                            elif event_name in {"job_error", "error"}:
                                status = "failed"
                                finished = str(row.get("ts", finished) or finished)
                            elif event_name == "status" and status == "-":
                                status = "running"
                    result_path = path.with_name(f"{path.stem}_result.json")
                    if result_path.exists():
                        try:
                            result_payload = json.loads(result_path.read_text(encoding="utf-8"))
                            kind = str(result_payload.get("kind", kind) or kind)
                            status = str(result_payload.get("status", status) or status)
                            started = str(result_payload.get("started_at", started) or started)
                            finished = str(result_payload.get("finished_at", finished) or finished)
                        except Exception:
                            pass
            except Exception as exc:
                status = f"error: {exc}"
            return {
                "job_id": job_id,
                "kind": kind,
                "status": status,
                "started": started,
                "finished": finished,
                "events": events,
                "path": str(path),
                "mtime": float(path.stat().st_mtime) if path.exists() else 0.0,
            }

    def _task_monitor_status_group(self, status: object) -> str:
            normalized = str(status or "").strip().lower()
            if normalized in {"queued", "pending"}:
                return "queued"
            if normalized in {"running", "started", "working", "processing"}:
                return "running"
            if normalized in {"failed", "error", "stopped", "cancelled", "canceled", "needs_manifest", "unsupported_kind"}:
                return "failed"
            if normalized in {"finished", "completed", "done", "trained", "success"}:
                return "finished"
            return "running" if normalized and normalized != "-" else "failed"

    def _task_monitor_allowed_status_groups(self) -> set[str]:
            allowed: set[str] = set()
            if bool(self.task_monitor_filter_queued_var.get()):
                allowed.add("queued")
            if bool(self.task_monitor_filter_running_var.get()):
                allowed.add("running")
            if bool(self.task_monitor_filter_failed_var.get()):
                allowed.add("failed")
            if bool(self.task_monitor_filter_finished_var.get()):
                allowed.add("finished")
            return allowed or {"queued", "running", "failed", "finished"}

    def _local_job_status_counts(self, *, limit: int = 240) -> dict[str, int]:
            root = self._job_store_root()
            if not root.exists():
                return {"queued": 0, "running": 0, "failed": 0, "finished": 0, "total": 0}
            try:
                paths = sorted(
                    [path for path in root.glob("*") if path.suffix.lower() in {".jsonl", ".json"}],
                    key=lambda item: item.stat().st_mtime,
                    reverse=True,
                )
            except Exception:
                return {"queued": 0, "running": 0, "failed": 0, "finished": 0, "total": 0}
            seen: set[str] = set()
            counts = {"queued": 0, "running": 0, "failed": 0, "finished": 0, "total": 0}
            for path in paths:
                job_id = path.stem[:-7] if path.stem.endswith("_result") else path.stem
                if job_id in seen:
                    continue
                seen.add(job_id)
                row = self._read_job_summary(path)
                group = self._task_monitor_status_group(row.get("status"))
                if group in counts:
                    counts[group] += 1
                counts["total"] += 1
                if counts["total"] >= limit:
                    break
            return counts

    def _refresh_queue_status_badge(self) -> None:
            try:
                counts = self._local_job_status_counts(limit=240)
                active = " | active" if self.current_job_id else ""
                bridge_text = ""
                try:
                    bridge_text = self.mamba2_bridge_health_var.get().strip()
                except Exception:
                    bridge_text = ""
                bridge_suffix = f" | {bridge_text}" if bridge_text else ""
                self.queue_status_var.set(
                    "Queue: "
                    f"Q {counts['queued']} / R {counts['running']} / F {counts['failed']} / Done {counts['finished']}"
                    f"{active}{bridge_suffix}"
                )
            except Exception as exc:
                self.queue_status_var.set(f"Queue: status unavailable ({exc})")

    def _compact_mamba2_bridge_health_text(self, state: str, detail: str = "") -> str:
            normalized = str(state or "unknown").strip().upper()
            suffix = str(detail or "").strip()
            return f"Mamba-2: {normalized}" + (f" ({suffix})" if suffix else "")

    def _set_mamba2_bridge_health_text(self, state: str, detail: str = "") -> None:
            self.mamba2_bridge_health_var.set(self._compact_mamba2_bridge_health_text(state, detail))
            self._refresh_queue_status_badge()
            if hasattr(self, "health_snapshot_updated_var"):
                self._refresh_health_snapshot()

    def _mamba2_bridge_health_expected(self) -> bool:
            try:
                family = canonical_stack_family(str(getattr(self.config, "stack_family", "current") or "current").strip().lower())
                scenario = str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower()
                runtime = str(getattr(self.config, "experimental_foundation_runtime", "") or "").strip().lower()
                preset = str(getattr(self.config, "selected_layer_preset", "") or "").strip().lower()
                if (
                    family == "mamba2_ssd_lab"
                    or runtime == "mamba2_ssd_wsl"
                    or "mamba2_ssd" in scenario
                    or "mamba2_ssd" in preset
                    or "mamba-2 ssd" in scenario
                ):
                    return True
            except Exception:
                pass
            return bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False)) or bool(
                getattr(self.config, "wsl_mamba2_bridge_auto_start", False)
            )

    def _mamba2_bridge_health_payload(self) -> dict[str, object]:
            enabled = bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False))
            auto_start = bool(getattr(self.config, "wsl_mamba2_bridge_auto_start", False))
            expected = self._mamba2_bridge_health_expected()
            if not expected and not enabled:
                return {"state": "OFF", "detail": "not selected"}
            try:
                client = self._mamba2_bridge_client(sync_session=False)
                original_timeout = float(getattr(client, "timeout_seconds", 1.25) or 1.25)
                client.timeout_seconds = min(max(original_timeout, 0.5), 1.25)
                health = client.health(timeout_seconds=1.25)
                ready = bool(health.get("ready") or health.get("service") == "mamba2_wsl_bridge" or health.get("ok"))
                if ready:
                    device = str(health.get("cuda_device", health.get("device", "")) or "").strip()
                    torch_version = str(health.get("torch_version", "") or "").strip()
                    detail = device or torch_version or f"port {client.port}"
                    return {"state": "READY", "detail": detail, "health": health}
                return {"state": "STALE", "detail": "health partial", "health": health}
            except Exception as exc:
                if enabled or auto_start or expected:
                    return {"state": "STALE", "detail": "will start on demand", "error": str(exc)}
                return {"state": "OFF", "detail": "not running", "error": str(exc)}

    def _apply_mamba2_bridge_health_event(self, payload: dict[str, object]) -> None:
            state = str(payload.get("state", "UNKNOWN") or "UNKNOWN")
            detail = str(payload.get("detail", "") or "")
            self.mamba2_bridge_health_var.set(self._compact_mamba2_bridge_health_text(state, detail))
            if state.upper() == "READY":
                health = payload.get("health") if isinstance(payload.get("health"), dict) else {}
                device = str(health.get("cuda_device", health.get("device", detail)) or detail)
                torch_version = str(health.get("torch_version", "-") or "-")
                self.wsl_mamba2_bridge_status_var.set(
                    f"Mamba-2 WSL bridge: READY | torch={torch_version} | device={device}"
                )
            elif state.upper() == "STALE":
                self.wsl_mamba2_bridge_status_var.set(
                    "Mamba-2 WSL bridge: ready on demand. It will auto-start before training/backtest/live."
                )
            elif state.upper() == "OFF":
                self.wsl_mamba2_bridge_status_var.set("Mamba-2 WSL bridge: OFF")
            self._refresh_queue_status_badge()

    def _refresh_mamba2_bridge_health_async(self) -> None:
            if self._mamba2_bridge_health_running:
                return
            self._mamba2_bridge_health_running = True

            def worker() -> None:
                try:
                    payload = self._mamba2_bridge_health_payload()
                except Exception as exc:
                    payload = {"state": "ERROR", "detail": "health failed", "error": str(exc)}
                finally:
                    self._mamba2_bridge_health_running = False
                self.event_queue.put({"type": "mamba2_bridge_health", **payload})

            threading.Thread(target=worker, daemon=True).start()

    def _schedule_mamba2_bridge_health_refresh(self, *, delay_ms: int | None = None) -> None:
            delay = self._coalesced_background_delay_ms(delay_ms, "_background_refresh_interval_ms")
            if self._mamba2_bridge_health_refresh_job is not None:
                try:
                    self.root.after_cancel(self._mamba2_bridge_health_refresh_job)
                except tk.TclError:
                    pass
            self._mamba2_bridge_health_refresh_job = self.root.after(delay, self._run_scheduled_mamba2_bridge_health_refresh)

    def _run_scheduled_mamba2_bridge_health_refresh(self) -> None:
            self._mamba2_bridge_health_refresh_job = None
            self._refresh_mamba2_bridge_health_async()
            self._schedule_mamba2_bridge_health_refresh()

    def _schedule_queue_status_badge_refresh(self, *, delay_ms: int | None = None) -> None:
            delay = self._coalesced_background_delay_ms(delay_ms, "_background_refresh_interval_ms")
            if self._queue_status_refresh_job is not None:
                try:
                    self.root.after_cancel(self._queue_status_refresh_job)
                except tk.TclError:
                    pass
            self._queue_status_refresh_job = self.root.after(delay, self._run_scheduled_queue_status_badge_refresh)

    def _run_scheduled_queue_status_badge_refresh(self) -> None:
            self._queue_status_refresh_job = None
            self._refresh_queue_status_badge()
            self._schedule_queue_status_badge_refresh()

    def _schedule_task_monitor_refresh(self, delay_ms: int | None = None) -> None:
            if getattr(self, "task_monitor_tree", None) is None:
                return
            delay = self._coalesced_background_delay_ms(delay_ms, "_background_refresh_interval_ms")
            if self._task_monitor_refresh_job is not None:
                try:
                    self.root.after_cancel(self._task_monitor_refresh_job)
                except tk.TclError:
                    pass
            self._task_monitor_refresh_job = self.root.after(delay, self._run_scheduled_task_monitor_refresh)

    def _run_scheduled_task_monitor_refresh(self) -> None:
            self._task_monitor_refresh_job = None
            if getattr(self, "task_monitor_tree", None) is None:
                return
            self._refresh_task_monitor()

    def _refresh_task_monitor(self) -> None:
            tree = getattr(self, "task_monitor_tree", None)
            if tree is None:
                return
            root = self._job_store_root()
            root.mkdir(parents=True, exist_ok=True)
            paths = sorted(
                [path for path in root.glob("*") if path.suffix.lower() in {".jsonl", ".json"}],
                key=lambda item: item.stat().st_mtime,
                reverse=True,
            )
            seen: set[str] = set()
            rows: list[dict[str, object]] = []
            allowed_groups = self._task_monitor_allowed_status_groups()
            for path in paths:
                job_id = path.stem[:-7] if path.stem.endswith("_result") else path.stem
                if job_id in seen:
                    continue
                seen.add(job_id)
                row = self._read_job_summary(path)
                if self._task_monitor_status_group(row.get("status")) not in allowed_groups:
                    continue
                rows.append(row)
                if len(rows) >= 80:
                    break
            for item_id in tree.get_children():
                tree.delete(item_id)
            self.task_monitor_rows.clear()
            for row in rows:
                item_id = tree.insert(
                    "",
                    tk.END,
                    values=(
                        row.get("job_id", "-"),
                        row.get("kind", "-"),
                        row.get("status", "-"),
                        row.get("started", "-"),
                        row.get("finished", "-"),
                        row.get("events", 0),
                        row.get("path", "-"),
                    ),
                )
                self.task_monitor_rows[item_id] = row
            active = f" | active={self.current_job_id}" if self.current_job_id else ""
            counts = self._local_job_status_counts(limit=240)
            self.task_monitor_status_var.set(
                f"Jobs: {len(rows)} shown{active} | Q {counts['queued']} / R {counts['running']} / "
                f"F {counts['failed']} / Done {counts['finished']}"
            )
            self._refresh_queue_status_badge()
            self._schedule_task_monitor_refresh()

    def _selected_task_monitor_row(self) -> dict[str, object] | None:
            tree = getattr(self, "task_monitor_tree", None)
            if tree is None:
                return None
            selection = tree.selection()
            if not selection:
                return None
            return self.task_monitor_rows.get(selection[0])

    def _selected_task_best_log_path(self, row: dict[str, object]) -> Path:
            job_id = str(row.get("job_id", "") or "").strip()
            if job_id and job_id != "-":
                try:
                    root_path = Path(getattr(self.app, "root", Path.cwd()))
                    payload = LocalJobClient.from_root(root_path).get_job_log(job_id, max_chars=1000)
                    path_text = str(payload.get("path", "") or "")
                    if path_text:
                        candidate = Path(path_text)
                        if candidate.exists():
                            return candidate
                except Exception:
                    pass
            return Path(str(row.get("path", "") or ""))

    def _open_selected_task_log(self) -> None:
            row = self._selected_task_monitor_row()
            if not row:
                messagebox.showinfo("Task Monitor", "Select a task row first.")
                return
            path = self._selected_task_best_log_path(row)
            if not path.exists():
                messagebox.showwarning("Task Monitor", f"Job log not found:\n{path}")
                return
            try:
                os.startfile(str(path))  # type: ignore[attr-defined]
            except Exception as exc:
                messagebox.showerror("Task Monitor", f"Cannot open job log:\n{exc}")

    def _copy_selected_task_log_path(self) -> None:
            row = self._selected_task_monitor_row()
            if not row:
                messagebox.showinfo("Task Monitor", "Select a task row first.")
                return
            path = str(self._selected_task_best_log_path(row))
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(path)
                self.task_monitor_status_var.set(f"Copied: {path}")
            except Exception as exc:
                messagebox.showerror("Task Monitor", f"Cannot copy path:\n{exc}")

    def _cancel_selected_queued_task(self) -> None:
            row = self._selected_task_monitor_row()
            if not row:
                messagebox.showinfo("Task Monitor", "Select a task row first.")
                return
            status = str(row.get("status", "") or "").lower()
            job_id = str(row.get("job_id", "") or "").strip()
            if not job_id or job_id == "-":
                messagebox.showinfo("Task Monitor", "Selected task has no job id.")
                return
            if status not in {"queued", "pending"}:
                messagebox.showinfo(
                    "Task Monitor",
                    "Only queued/pending local jobs can be cancelled safely here.\n"
                    "Running training/backtest should be stopped from its own monitor button.",
                )
                return
            try:
                root_path = Path(getattr(self.app, "root", Path.cwd()))
                payload = LocalJobClient.from_root(root_path).cancel(job_id, reason="cancelled_from_task_monitor")
            except Exception as exc:
                messagebox.showerror("Task Monitor", f"Cannot cancel queued job:\n{exc}")
                return
            self._append_log(f"Task Monitor cancel requested | job={job_id} | result={payload.get('status', '-')}")
            self.task_monitor_status_var.set(f"Cancelled queued job: {job_id}")
            self._refresh_task_monitor()

    def _task_monitor_kind(self, row: dict[str, object]) -> str:
            kind = str(row.get("kind", "") or "").strip()
            if kind and kind != "-":
                return kind
            job_id = str(row.get("job_id", "") or "").strip()
            match = re.match(r"^(?P<kind>.+)_\d{8}_\d{6}(?:_|$)", job_id)
            if match:
                return match.group("kind")
            return kind or "-"

    def _run_selected_task_again(self) -> None:
            row = self._selected_task_monitor_row()
            if not row:
                messagebox.showinfo("Task Monitor", "Select a task row first.")
                return
            if self._is_worker_busy():
                return
            kind = self._task_monitor_kind(row)
            action_map = {
                "backtest": self._run_backtest,
                "mt5_backtest": self._run_mt5_backtest,
                "dual_backtest": self._run_dual_backtest,
                "auto_backtest": self._start_auto_backtest_queue,
                "scanner": self._run_trend_scan,
                "train_stack": self._train_model_stack,
                "repair_stack": self._repair_failed_components,
                "night_train": self._start_night_training_queue,
                "symbols": self._load_symbols,
                "mt5_connection": lambda: self._run_mt5_connection(refresh_only=False, silent=False),
                "preset_benchmarks": self._run_preset_benchmarks,
            }
            if kind == "live":
                messagebox.showwarning(
                    "Task Monitor",
                    "Live trading is not restarted from Task Monitor for safety. Start live manually from the main controls.",
                )
                return
            callback = action_map.get(kind)
            if callback is None:
                messagebox.showinfo(
                    "Task Monitor",
                    f"This task type cannot be repeated automatically yet:\n{kind}\n\nOpen the log to inspect details.",
                )
                return
            if kind in {"train_stack", "repair_stack", "night_train", "auto_backtest"}:
                ok = messagebox.askyesno(
                    "Task Monitor",
                    f"Run selected task type again using the current UI settings?\n\nTask type: {kind}",
                )
                if not ok:
                    return
            self.last_process_action_key = kind
            self.status_var.set(f"Task Monitor restarting: {kind}")
            self._append_log(f"Task Monitor run-again requested | kind={kind} | job={row.get('job_id', '-')}")
            callback()

    def _extract_manifest_path_from_task_log(self, row: dict[str, object]) -> str:
            path = Path(str(row.get("path", "") or ""))
            if not path.exists():
                return ""

            candidates: list[str] = []

            def visit(value: object, key_hint: str = "") -> None:
                if isinstance(value, dict):
                    for key, child in value.items():
                        visit(child, str(key))
                    return
                if isinstance(value, (list, tuple)):
                    for child in value:
                        visit(child, key_hint)
                    return
                if not isinstance(value, str):
                    return
                text = value.strip().strip('"')
                key_lower = key_hint.lower()
                text_lower = text.lower()
                if not text_lower.endswith(".json"):
                    return
                if "manifest" not in key_lower and "manifest" not in text_lower and "stack_training_source" not in text_lower:
                    return
                candidates.append(text)

            try:
                if path.suffix.lower() == ".json":
                    visit(json.loads(path.read_text(encoding="utf-8")))
                else:
                    with path.open("r", encoding="utf-8") as handle:
                        for line in handle:
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                visit(json.loads(line))
                            except Exception:
                                continue
            except Exception:
                return ""

            for candidate in reversed(candidates):
                candidate_path = Path(candidate)
                if candidate_path.exists():
                    return str(candidate_path)
            return candidates[-1] if candidates else ""

    def _resume_selected_task(self) -> None:
            row = self._selected_task_monitor_row()
            if not row:
                messagebox.showinfo("Task Monitor", "Select a task row first.")
                return
            if self._is_worker_busy():
                return
            kind = self._task_monitor_kind(row)
            if kind == "night_train":
                ok = messagebox.askyesno(
                    "Task Monitor",
                    "Resume failed Auto Trainer steps using the current queue settings and the latest matching offline snapshot?",
                )
                if not ok:
                    return
                self.status_var.set("Task Monitor resume failed Auto Trainer steps")
                self._append_log(f"Task Monitor resume failed queue requested | job={row.get('job_id', '-')}")
                self._resume_failed_night_training_queue()
                return
            if kind not in {"train_stack", "repair_stack", "resume_training"}:
                messagebox.showinfo(
                    "Task Monitor",
                    f"Resume/repair is available for training tasks only.\nSelected task type: {kind}",
                )
                return
            manifest_path = self._extract_manifest_path_from_task_log(row)
            if manifest_path:
                self._last_training_resume_manifest_path = manifest_path
                self._training_snapshot_manifest_path = manifest_path
                self.training_status_var.set(f"Resume manifest selected from Task Monitor: {Path(manifest_path).name}")
            ok = messagebox.askyesno(
                "Task Monitor",
                "Resume/repair training from the selected task checkpoint using the current UI settings?",
            )
            if not ok:
                return
            self.status_var.set("Task Monitor resume/repair selected training task")
            self._append_log(
                f"Task Monitor resume/repair requested | kind={kind} | job={row.get('job_id', '-')} | manifest={manifest_path or '-'}"
            )
            self._resume_training_from_last_checkpoint()
