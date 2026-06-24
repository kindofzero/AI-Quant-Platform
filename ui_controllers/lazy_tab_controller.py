from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Any


class LazyTabController:
    """Lazy main-tab construction, refresh scheduling, and small loader helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _register_lazy_main_tab(self, tab_name: str, tab: ttk.Frame, builder: object) -> None:
        self._lazy_main_tab_builders[tab_name] = builder
        placeholder = ttk.Frame(tab, style="Root.TFrame", padding=28)
        placeholder.pack(fill="both", expand=True)
        placeholder.grid_columnconfigure(0, weight=1)
        placeholder.grid_rowconfigure(2, weight=1)
        ttk.Label(placeholder, text=tab_name, style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            placeholder,
            text="Цей розділ завантажиться при першому відкритті. Так старт програми лишається швидким.",
            style="Body.TLabel",
            wraplength=780,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))

    def _ensure_main_tab_built(self, tab_name: str) -> bool:
        normalized = self._canonical_main_tab_name(tab_name)
        if not normalized or normalized in self._built_main_tabs:
            return True
        if normalized in self._building_main_tabs:
            return False
        builder = self._lazy_main_tab_builders.get(normalized)
        tab = self.main_tab_map.get(normalized)
        if builder is None or tab is None:
            self._built_main_tabs.add(normalized)
            return True
        self._set_tab_loader(normalized, True, f"Створюю розділ {normalized}...")
        self.status_var.set(f"Створюю розділ {normalized}...")
        self._building_main_tabs.add(normalized)
        self.root.after(35, lambda name=normalized: self._build_lazy_main_tab_now(name))
        return False

    def _build_lazy_main_tab_now(self, tab_name: str) -> None:
        normalized = self._canonical_main_tab_name(tab_name)
        builder = self._lazy_main_tab_builders.pop(normalized, None)
        tab = self.main_tab_map.get(normalized)
        if builder is None or tab is None:
            self._built_main_tabs.add(normalized)
            self._building_main_tabs.discard(normalized)
            self._set_tab_loader(normalized, False)
            return
        try:
            for child in tab.winfo_children():
                child.destroy()
            builder(tab)  # type: ignore[misc]
            self._built_main_tabs.add(normalized)
            self.status_var.set(f"{normalized} створено.")
            try:
                current_tab_id = self.main_notebook.select() if self.main_notebook is not None else ""
                current_name = str(self.main_notebook.tab(current_tab_id, "text") or "") if self.main_notebook is not None else ""
            except Exception:
                current_name = ""
            if self._canonical_main_tab_name(current_name) == normalized:
                self.root.after(120, lambda name=normalized: self._schedule_lazy_tab_refresh(name))
        except Exception as exc:
            self._append_log(f"Lazy tab build failed for {normalized}: {exc}")
            self.status_var.set(f"Cannot build {normalized}: {exc}")
        finally:
            self._building_main_tabs.discard(normalized)
            self._set_tab_loader(normalized, False)

    def _schedule_lazy_tab_refresh(self, tab_name: str) -> None:
        normalized = self._canonical_main_tab_name(tab_name)
        if (
            not normalized
            or normalized in self._lazy_tab_refresh_done
            or normalized in self._lazy_tab_refresh_running
        ):
            return
        self._lazy_tab_refresh_running.add(normalized)
        self._set_tab_loader(normalized, True, self._lazy_tab_loader_message(normalized))
        self.root.after(180, lambda name=normalized: self._run_lazy_tab_refresh(name))

    def _lazy_tab_loader_message(self, tab_name: str) -> str:
        messages = {
            "Backtest": "Підвантажую Backtest: довідку, статус моделі та таблиці...",
            "Training": "Підвантажую Training: каталог моделей і статуси...",
            "Leaderboard": "Підвантажую Leaderboard без блокування інтерфейсу...",
            "Researcher": "Підвантажую Research Supervisor...",
            "Layers": "Підвантажую сценарії, пресети та layer stack...",
        }
        return messages.get(tab_name, f"Підвантажую вкладку {tab_name}...")

    def _set_tab_loader(self, tab_name: str, busy: bool, detail: str = "") -> None:
        _shell = getattr(self, "tab_loader_shell", None)
        ring = getattr(self, "tab_loader_ring", None)
        if busy:
            message = detail or f"Підвантажую вкладку {tab_name}..."
            self.tab_loader_var.set(message)
            self.status_var.set(message)
            if ring is not None:
                try:
                    ring.start()
                except tk.TclError:
                    pass
            return
        self.tab_loader_var.set("")
        if ring is not None:
            try:
                ring.stop()
            except tk.TclError:
                pass
            try:
                ring.delete("all")
            except tk.TclError:
                pass

    def _start_small_loader(self, key: str, message: str) -> None:
        active = getattr(self, "_small_loader_active", None)
        if not isinstance(active, dict):
            active = {}
            self._small_loader_active = active
        active[str(key)] = str(message or "Підвантажую дані...")
        self._set_tab_loader(str(key), True, active[str(key)])

    def _stop_small_loader(self, key: str, done_message: str = "") -> None:
        active = getattr(self, "_small_loader_active", None)
        if not isinstance(active, dict):
            active = {}
            self._small_loader_active = active
        active.pop(str(key), None)
        if active:
            last_key, last_message = next(reversed(active.items()))
            self._set_tab_loader(last_key, True, last_message)
            return
        lazy_running = getattr(self, "_lazy_tab_refresh_running", set())
        if lazy_running:
            lazy_tab = next(iter(lazy_running))
            self._set_tab_loader(str(lazy_tab), True, self._lazy_tab_loader_message(str(lazy_tab)))
            return
        self._set_tab_loader(str(key), False)
        if done_message:
            self.status_var.set(done_message)

    def _trained_models_source_signature(self) -> tuple[float, int]:
        try:
            models_root = Path(getattr(self.app, "root", Path.cwd())) / "models"
            candidates = list(models_root.rglob("*_stack_status.json")) if models_root.exists() else []
            latest_mtime = max((float(path.stat().st_mtime) for path in candidates), default=0.0)
            return latest_mtime, len(candidates)
        except Exception:
            return 0.0, 0

    def _leaderboard_source_mtime(self) -> float:
        try:
            return float(self.leaderboard_csv_path.stat().st_mtime)
        except Exception:
            return 0.0

    def _leaderboard_filter_signature(self, filters: dict[str, object]) -> tuple[object, ...]:
        return (
            str(filters.get("family", "all") or "all"),
            str(filters.get("run_type", "all") or "all"),
            str(filters.get("symbol", "") or ""),
            bool(filters.get("show_python", True)),
            bool(filters.get("show_mt5", True)),
        )

    def _canonical_main_tab_name(self, tab_name: str) -> str:
        raw = str(tab_name or "").strip()
        if not raw:
            return ""
        known_tabs = (
            "Signals",
            "Controls",
            "MT5",
            "Scanner",
            "Scalper",
            "HUD",
            "Model Health",
            "Positions",
            "Backtest",
            "Leaderboard",
            "Researcher",
            "Training",
            "Auto Trainer",
            "Layers",
            "Log",
        )
        for name in known_tabs:
            if raw == name or raw.endswith(f" {name}") or name in raw:
                return name
        return raw

    def _run_lazy_tab_refresh(self, tab_name: str) -> None:
        success = False
        try:
            if tab_name == "Backtest":
                self.backtest_help_var.set("Підвантажую довідку та статуси для Backtest...")
                self._refresh_backtest_help()
                self._refresh_symbol_model_status()
                self.status_var.set("Backtest готовий.")
                success = True
                return
            if tab_name == "Training":
                self.trained_models_status_var.set(
                    "Training готовий. Натисни Refresh Training / Refresh trained models, коли потрібно оновити каталог."
                )
                self.status_var.set("Training готовий без важкого автооновлення.")
                success = True
                return
            if tab_name == "Auto Trainer":
                self.status_var.set("Auto Trainer готовий: можна ставити чергу тренувань на день або ніч.")
                success = True
                return
            if tab_name == "Leaderboard":
                self.leaderboard_status_var.set(
                    "Leaderboard завантажується з локального CSV..."
                )
                self.status_var.set("Leaderboard: читаю локальні результати...")
                self._refresh_leaderboard(silent=True)
                success = True
                return
            if tab_name == "Researcher":
                self._refresh_research_supervisor_preview()
                self.status_var.set("Research Supervisor готовий.")
                success = True
                return
            if tab_name == "Layers":
                self._refresh_preset_summary()
                self.status_var.set("Layers ready.")
                success = True
                return
            if tab_name == "Log":
                self._refresh_task_monitor()
                self.status_var.set("Log and Task Monitor ready.")
                success = True
        except Exception as exc:
            self._append_log(f"Lazy tab refresh failed for {tab_name}: {exc}")
        finally:
            if success:
                self._lazy_tab_refresh_done.add(tab_name)
            self._lazy_tab_refresh_running.discard(tab_name)
            self._set_tab_loader(tab_name, False)

    def _on_main_tab_changed(self, _event: object | None = None) -> None:
        existing_job = getattr(self, "_main_tab_change_job", None)
        if existing_job:
            try:
                self.root.after_cancel(existing_job)
            except tk.TclError:
                pass
        self._main_tab_change_job = self.root.after(90, self._handle_main_tab_changed)

    def _handle_main_tab_changed(self) -> None:
        self._main_tab_change_job = None
        if not hasattr(self, "main_notebook"):
            return
        try:
            current_tab_id = self.main_notebook.select()
            tab_name = str(self.main_notebook.tab(current_tab_id, "text") or "").strip()
        except Exception:
            return
        normalized = self._canonical_main_tab_name(tab_name)
        if not self._ensure_main_tab_built(normalized):
            return
        self._schedule_lazy_tab_refresh(normalized)
        self._schedule_session_autosave(delay_ms=1200)
