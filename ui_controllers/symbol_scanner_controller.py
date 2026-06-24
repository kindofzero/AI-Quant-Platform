from __future__ import annotations

import json
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Any

from config import save_config
from stack_aliases import (
    LEGACY_MAMBA_STYLE_SETTINGS_KEY,
    MAMBA_STYLE_SETTINGS_KEY,
    STACK_FAMILY_CHOICES,
    canonical_stack_family,
    is_mamba_style_family,
)


class SymbolScannerController:
    """Symbol catalog, symbol tree selection, scanner, and model-status UI actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _build_scanner_panel(self, parent: ttk.Frame) -> None:
            container = ttk.Frame(parent, style="Root.TFrame")
            container.pack(fill="both", expand=True)
            container.grid_columnconfigure(0, weight=1)
            container.grid_rowconfigure(4, weight=1)
            ttk.Label(container, text="Symbol Trend Scanner", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
            ttk.Label(
                container,
                text="Manual scanner only. It does not change live, backtest or symbol selection until you decide to use the ranking yourself.",
                style="SubHeading.TLabel",
                wraplength=1080,
                justify="left",
            ).grid(row=1, column=0, sticky="w", pady=(4, 12))

            controls = ttk.Frame(container, style="Card.TFrame", padding=12)
            controls.grid(row=2, column=0, sticky="ew", pady=(0, 10))
            for column in range(8):
                controls.grid_columnconfigure(column, weight=1 if column % 2 == 1 else 0)

            ttk.Label(controls, text="Timeframe", style="Body.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
            ttk.Combobox(
                controls,
                textvariable=self.scanner_timeframe_var,
                values=["M5", "M15", "M30", "H1", "H4", "D1"],
                state="readonly",
            ).grid(row=0, column=1, sticky="ew", pady=(0, 8))
            ttk.Label(controls, text="Bars", style="Body.TLabel").grid(row=0, column=2, sticky="w", padx=(10, 0), pady=(0, 8))
            ttk.Entry(controls, textvariable=self.scanner_bars_var).grid(row=0, column=3, sticky="ew", pady=(0, 8))
            ttk.Label(controls, text="Filter", style="Body.TLabel").grid(row=0, column=4, sticky="w", padx=(10, 0), pady=(0, 8))
            ttk.Entry(controls, textvariable=self.scanner_filter_var).grid(row=0, column=5, sticky="ew", pady=(0, 8))
            ttk.Label(controls, text="Top N", style="Body.TLabel").grid(row=0, column=6, sticky="w", padx=(10, 0), pady=(0, 8))
            ttk.Entry(controls, textvariable=self.scanner_top_n_var).grid(row=0, column=7, sticky="ew", pady=(0, 8))

            quick_filters = ttk.Frame(controls, style="Panel.TFrame")
            quick_filters.grid(row=1, column=0, columnspan=8, sticky="ew", pady=(0, 8))
            for idx in range(6):
                quick_filters.grid_columnconfigure(idx, weight=1)
            ttk.Button(quick_filters, text="All", style="Neutral.TButton", command=lambda: self._apply_scanner_group_filter("")).grid(row=0, column=0, sticky="ew", padx=(0, 6))
            ttk.Button(quick_filters, text="Forex", style="Neutral.TButton", command=lambda: self._apply_scanner_group_filter("Forex")).grid(row=0, column=1, sticky="ew", padx=6)
            ttk.Button(quick_filters, text="Metals", style="Neutral.TButton", command=lambda: self._apply_scanner_group_filter("Metals")).grid(row=0, column=2, sticky="ew", padx=6)
            ttk.Button(quick_filters, text="Indices", style="Neutral.TButton", command=lambda: self._apply_scanner_group_filter("Indices")).grid(row=0, column=3, sticky="ew", padx=6)
            ttk.Button(quick_filters, text="Crypto", style="Neutral.TButton", command=lambda: self._apply_scanner_group_filter("Crypto")).grid(row=0, column=4, sticky="ew", padx=6)
            ttk.Button(quick_filters, text="Energies", style="Neutral.TButton", command=lambda: self._apply_scanner_group_filter("Energies")).grid(row=0, column=5, sticky="ew", padx=(6, 0))

            ttk.Button(controls, text="Run trend scan", style="Accent.TButton", command=self._run_trend_scan).grid(row=2, column=0, columnspan=2, sticky="ew")
            ttk.Button(controls, text="Use selected scanner symbol", style="Neutral.TButton", command=self._use_selected_scanner_symbol).grid(row=2, column=2, columnspan=2, sticky="ew", padx=(10, 0))
            ttk.Label(controls, textvariable=self.scanner_status_var, style="Body.TLabel").grid(row=2, column=4, columnspan=4, sticky="w", padx=(12, 0))

            scoreboard = ttk.Frame(container, style="Root.TFrame")
            scoreboard.grid(row=3, column=0, sticky="ew", pady=(0, 10))
            for idx in range(5):
                scoreboard.grid_columnconfigure(idx, weight=1)
            self._build_card(scoreboard, 0, "Best Forex", self.scanner_best_forex_var)
            self._build_card(scoreboard, 1, "Best Metals", self.scanner_best_metals_var)
            self._build_card(scoreboard, 2, "Best Indices", self.scanner_best_indices_var)
            self._build_card(scoreboard, 3, "Best Crypto", self.scanner_best_crypto_var)
            self._build_card(scoreboard, 4, "Best Energies", self.scanner_best_energies_var)

            self.scanner_tree = self._build_tree(
                container,
                ["rank", "symbol", "category", "bias", "trend_score", "adx", "slope_r2", "breakout", "atr_move", "spread_points", "tick_age_sec", "trade_mode", "tradable_now", "price"],
                {
                    "rank": 60,
                    "symbol": 120,
                    "category": 210,
                    "bias": 80,
                    "trend_score": 100,
                    "adx": 80,
                    "slope_r2": 90,
                    "breakout": 80,
                    "atr_move": 90,
                    "spread_points": 100,
                    "tick_age_sec": 90,
                    "trade_mode": 100,
                    "tradable_now": 90,
                    "price": 100,
                },
                use_grid=True,
                grid_row=4,
            )
            self._configure_scanner_tree_sorting()

    def _configure_scanner_tree_sorting(self) -> None:
            if not hasattr(self, "scanner_tree"):
                return
            for column in self.scanner_tree["columns"]:
                self.scanner_tree.heading(
                    column,
                    text=self._scanner_heading_text(str(column)),
                    command=lambda col=str(column): self._sort_scanner_tree_by(col),
                )

    def _scanner_heading_text(self, column: str) -> str:
            label = column.replace("_", " ").title()
            if column != self.scanner_sort_column:
                return label
            arrow = "↓" if self.scanner_sort_descending else "↑"
            return f"{label} {arrow}"

    def _scanner_sort_key(self, column: str, value: object) -> object:
            text = str(value).strip()
            if column in {"rank", "breakout", "tick_age_sec"}:
                try:
                    return int(float(text))
                except (TypeError, ValueError):
                    return -10**9
            if column in {"trend_score", "adx", "slope_r2", "atr_move", "spread_points", "price"}:
                try:
                    return float(text)
                except (TypeError, ValueError):
                    return float("-inf")
            if column == "tradable_now":
                return 1 if text.upper() == "YES" else 0
            return text.lower()

    def _sort_scanner_tree_by(self, column: str) -> None:
            if not hasattr(self, "scanner_tree"):
                return
            if self.scanner_sort_column == column:
                self.scanner_sort_descending = not self.scanner_sort_descending
            else:
                self.scanner_sort_column = column
                self.scanner_sort_descending = column != "rank"

            columns = list(self.scanner_tree["columns"])
            column_index = columns.index(column)
            rows: list[tuple[object, str]] = []
            for item_id in self.scanner_tree.get_children(""):
                values = self.scanner_tree.item(item_id, "values")
                raw_value = values[column_index] if column_index < len(values) else ""
                rows.append((self._scanner_sort_key(column, raw_value), item_id))

            rows.sort(key=lambda item: item[0], reverse=self.scanner_sort_descending)
            for new_index, (_key, item_id) in enumerate(rows):
                self.scanner_tree.move(item_id, "", new_index)

            self._configure_scanner_tree_sorting()
            direction = "desc" if self.scanner_sort_descending else "asc"
            self.scanner_status_var.set(f"Scanner sorted by {column.replace('_', ' ')} ({direction})")

    def _sync_selected_symbols_to_config(self) -> list[str]:
            symbols = self._selected_symbols_from_tree()
            if symbols:
                self.config.symbols = list(symbols)
                self.app.config.symbols = list(symbols)
            return symbols

    def _persist_selected_symbols_quietly(self) -> None:
            symbols = self._sync_selected_symbols_to_config()
            if not symbols:
                return
            try:
                save_config(self.config, self.config_path)
                self._append_log(f"Selected symbols saved: {', '.join(symbols)}")
            except Exception as exc:
                self._append_log(f"Cannot save selected symbols: {exc}")
            self._refresh_symbol_model_status()
            self._refresh_training_summary()

    def _selected_symbols_from_tree(self) -> list[str]:
            symbols: list[str] = []
            if not hasattr(self, "symbol_tree"):
                return symbols
            for node_id in self.symbol_tree.selection():
                meta = self.symbol_node_meta.get(node_id)
                if meta is not None:
                    symbols.append(meta["name"])
            return symbols

    def _load_symbols(self) -> None:
            if self._is_worker_busy() or self._symbol_catalog_fetching:
                return

            search = self.search_var.get().strip() or None
            self._symbol_catalog_fetching = True
            self._start_small_loader("symbols", "Підвантажую каталог символів...")

            def job() -> None:
                try:
                    self.event_queue.put({"type": "progress", "mode": "symbols", "percent": 10, "message": "Loading symbol catalog", "indeterminate": False})
                    catalog = self.app.get_symbol_catalog(search=search)
                    if search is None:
                        self._write_symbol_catalog_cache(catalog)
                    self.event_queue.put({"type": "symbols", "catalog": catalog})
                    self.event_queue.put({"type": "progress", "mode": "symbols", "percent": 100, "message": "Symbol catalog loaded", "indeterminate": False})
                    self.event_queue.put({"type": "status", "message": f"Loaded {len(catalog)} symbols"})
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Cannot load symbols: {exc}"})
                finally:
                    self._symbol_catalog_fetching = False
                    self.event_queue.put({"type": "job_done", "mode": "symbols"})

            self._launch_worker(job, mode="symbols")

    def _auto_load_symbols_if_empty(self, attempts: int = 0) -> None:
            if self.symbol_catalog:
                return
            if self._symbol_catalog_fetching or self._symbol_catalog_apply_job is not None:
                return
            if not self._has_saved_mt5_credentials():
                return
            if self._is_worker_busy():
                if attempts < 12:
                    self.root.after(1000, lambda: self._auto_load_symbols_if_empty(attempts + 1))
                return
            self._symbol_catalog_fetching = True
            self._start_small_loader("symbols", "Автоматично підвантажую каталог символів...")

            def job() -> None:
                try:
                    self.event_queue.put(
                        {
                            "type": "progress",
                            "mode": "symbols",
                            "percent": 10,
                            "message": "Auto-loading full symbol catalog",
                            "indeterminate": False,
                        }
                    )
                    catalog = self.app.get_symbol_catalog(search=None)
                    self._write_symbol_catalog_cache(catalog)
                    self.event_queue.put({"type": "symbols", "catalog": catalog})
                    self.event_queue.put(
                        {
                            "type": "progress",
                            "mode": "symbols",
                            "percent": 100,
                            "message": "Symbol catalog auto-loaded",
                            "indeterminate": False,
                        }
                    )
                    self.event_queue.put({"type": "status", "message": f"Loaded {len(catalog)} symbols"})
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Cannot auto-load symbols: {exc}", "silent": True})
                finally:
                    self._symbol_catalog_fetching = False
                    self.event_queue.put({"type": "job_done", "mode": "symbols"})

            self._launch_worker(job, mode="symbols")

    def _load_cached_symbol_catalog_if_available(self) -> None:
            if self.symbol_catalog:
                return
            try:
                if not self.symbol_catalog_cache_path.exists():
                    return
                payload = json.loads(self.symbol_catalog_cache_path.read_text(encoding="utf-8"))
                catalog = list(payload.get("catalog", [])) if isinstance(payload, dict) else []
                catalog = [dict(item) for item in catalog if isinstance(item, dict) and item.get("name")]
            except Exception as exc:
                self._append_log(f"Symbol catalog cache ignored: {exc}")
                return
            if not catalog:
                return
            self._apply_symbol_catalog(catalog)
            self.status_var.set(f"Loaded {len(catalog)} cached symbols")

    def _write_symbol_catalog_cache(self, catalog: list[dict[str, str]]) -> None:
            try:
                self.symbol_catalog_cache_path.parent.mkdir(parents=True, exist_ok=True)
                payload = {
                    "updated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
                    "count": len(catalog),
                    "catalog": catalog,
                }
                self.symbol_catalog_cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            except Exception as exc:
                self._append_log(f"Cannot write symbol catalog cache: {exc}")

    def _selected_symbols(self, *args, **kwargs):
            return self.training_controller._selected_symbols(*args, **kwargs)

    def _apply_symbol_stack_selection(
            self,
            *,
            symbol: str,
            stack_family: str | None = None,
            timeframe: str | None = None,
            source: str,
        ) -> bool:
            cleaned_symbol = str(symbol).strip()
            if not cleaned_symbol:
                return False
            alias_candidates = []
            if hasattr(self.app, "_symbol_alias_candidates"):
                try:
                    alias_candidates = list(self.app._symbol_alias_candidates(cleaned_symbol))
                except Exception:
                    alias_candidates = []
            if cleaned_symbol not in alias_candidates:
                alias_candidates.insert(0, cleaned_symbol)

            node_id = None
            resolved_symbol = cleaned_symbol
            for candidate_symbol in alias_candidates:
                node_id = next(
                    (
                        candidate_id
                        for candidate_id, meta in self.symbol_node_meta.items()
                        if str(meta.get("name", "")).strip() == candidate_symbol
                    ),
                    None,
                )
                if node_id is not None:
                    resolved_symbol = candidate_symbol
                    break
            if node_id is None:
                messagebox.showwarning(source, f"Symbol {cleaned_symbol} is not present in the Market Watch tree.")
                return False

            parent_id = self.symbol_tree.parent(node_id)
            while parent_id:
                self.symbol_tree.item(parent_id, open=True)
                parent_id = self.symbol_tree.parent(parent_id)
            self.symbol_tree.selection_set((node_id,))
            self.symbol_tree.focus(node_id)
            self.symbol_tree.see(node_id)

            if stack_family:
                normalized_family = canonical_stack_family(stack_family)
                if normalized_family in STACK_FAMILY_CHOICES:
                    self.stack_family_var.set(normalized_family)
            if timeframe:
                cleaned_timeframe = str(timeframe).strip().upper()
                if cleaned_timeframe:
                    self.timeframe_var.set(cleaned_timeframe)

            self._update_selected_symbols_label()
            self._sync_session_settings_to_config()
            if resolved_symbol != cleaned_symbol:
                self._append_log(f"{source} symbol alias applied: requested={cleaned_symbol} -> broker={resolved_symbol}")
            return True

    def _use_selected_scanner_symbol(self) -> None:
            selection = self.scanner_tree.selection()
            if not selection:
                messagebox.showwarning("Scanner", "Select one ranked symbol in Scanner first.")
                return
            values = self.scanner_tree.item(selection[0], "values")
            if not values or len(values) < 2:
                messagebox.showwarning("Scanner", "Cannot read the selected scanner row.")
                return
            symbol = str(values[1]).strip()
            if not symbol:
                messagebox.showwarning("Scanner", "Selected scanner row has no symbol.")
                return
            if not self._apply_symbol_stack_selection(symbol=symbol, source="Scanner"):
                return
            self.scanner_status_var.set(f"Selected {symbol} from scanner. No test or live action was started.")
            self._append_log(f"Scanner selected symbol applied to main selection: {symbol}")

    def _apply_scanner_group_filter(self, filter_value: str) -> None:
            self.scanner_filter_var.set(filter_value)
            label = filter_value or "All"
            self.scanner_status_var.set(f"Scanner filter set to {label}. Running a new scan...")
            if self._is_worker_busy():
                self.scanner_status_var.set(f"Scanner filter set to {label}. Run scan after the current task finishes.")
                return
            self._run_trend_scan()

    def _update_selected_symbols_label(self) -> None:
            symbols = self._selected_symbols()
            if not symbols:
                self.selected_symbols_var.set("Selected: none")
                self.symbol_model_status_var.set("Model: select exactly one symbol to inspect dedicated model status")
                self.active_model_topbar_var.set(
                    f"Active model: scenario={self.stack_scenario_var.get().strip() or '-'} | family={self.stack_family_var.get().strip() or '-'} | select one symbol."
                )
                return
            preview = ", ".join(symbols[:4])
            if len(symbols) > 4:
                preview = f"{preview}, +{len(symbols) - 4}"
            self.selected_symbols_var.set(f"Selected: {preview}")
            self._refresh_symbol_model_status()

    def _refresh_symbol_model_status(self) -> None:
            symbols = self._selected_symbols()
            timeframe = self.timeframe_var.get().strip() or self.config.timeframe
            scenario_key = self.stack_scenario_var.get().strip() or str(getattr(self.config, "selected_stack_scenario", "") or "")
            if len(symbols) != 1:
                self.symbol_model_status_var.set("Model: select exactly one symbol to inspect dedicated model status")
                self.active_model_topbar_var.set(
                    f"Active model: scenario={scenario_key or '-'} | family={self.stack_family_var.get().strip() or '-'} | select exactly one symbol to inspect model."
                )
                self.training_model_info_var.set("Select exactly one symbol to inspect dedicated model details.")
                self.training_model_badge_primary_var.set("Family: -")
                self.training_model_badge_secondary_var.set("Status: -")
                self._retag_current_trained_model_row()
                return
            try:
                status = self.app.get_symbol_model_status(symbols[0], timeframe, self.stack_family_var.get().strip().lower() or "current")
            except Exception as exc:
                self.symbol_model_status_var.set(f"Model: cannot load status ({exc})")
                self.active_model_topbar_var.set(
                    f"Active model: {symbols[0]} {timeframe} | scenario={scenario_key or '-'} | cannot load status ({exc})"
                )
                self.training_model_info_var.set(f"Cannot load model details: {exc}")
                self.training_model_badge_primary_var.set("Family: error")
                self.training_model_badge_secondary_var.set("Status: error")
                self._retag_current_trained_model_row()
                return
            trained_at = str(status.get("trained_at", "") or "")
            summary_status = str(status.get("summary_status", "missing"))
            stack_family = str(status.get("stack_family", self.config.stack_family or "current"))
            stack_variant = str(status.get("stack_variant", status.get("mamba_variant", "")) or "").strip()
            stack_variant_label = self._display_stack_variant_name(stack_variant)
            has_core_stack = bool(status.get("has_core_stack", False))
            artifact_exists = dict(status.get("artifact_exists", {}))
            components = list(status.get("components", []))
            deep_component = next((component for component in components if str(component.get("component", "")) == "deep_director_stack"), {})
            core_text = "ready" if has_core_stack else "missing"
            parts = [
                f"Model: {symbols[0]} {timeframe} [{stack_family}]",
                f"status={summary_status}",
                f"variant={stack_variant_label}",
                f"stack={core_text}",
                f"cat={'Y' if artifact_exists.get('catboost') else 'N'}",
                f"deep={self._component_status_summary(deep_component) if (artifact_exists.get('director') or artifact_exists.get('sequence') or deep_component) else 'N'}",
                f"tree={'Y' if artifact_exists.get('trees') else 'N'}",
            ]
            advanced_settings = dict(
                status.get("next_gen_settings", {})
                or status.get(MAMBA_STYLE_SETTINGS_KEY, {})
                or status.get(LEGACY_MAMBA_STYLE_SETTINGS_KEY, {})
                or status.get("xlstm_chronos_lab_settings", {})
                or status.get("mamba2_ssd_lab_settings", {})
            )
            router_mode = str(advanced_settings.get("router_mode", "") or "").strip()
            if self._is_advanced_stack_family(stack_family) and router_mode:
                parts.append(f"router={router_mode}")
            foundation_mode = str(advanced_settings.get("foundation_mode", "") or "").strip()
            if self._is_advanced_stack_family(stack_family) and foundation_mode:
                parts.append(f"mode={foundation_mode}")
            foundation_sources = list(advanced_settings.get("foundation_sources", []))
            if self._is_advanced_stack_family(stack_family) and foundation_sources:
                parts.append(f"foundation={'+'.join(str(item) for item in foundation_sources)}")
            training_start_date = str(status.get("training_start_date", "") or "").strip()
            training_end_date = str(status.get("training_end_date", "") or "").strip()
            if training_start_date or training_end_date:
                parts.append(f"train={training_start_date or '-'}..{training_end_date or '-'}")
            if trained_at:
                parts.append(f"trained={trained_at}")
            self.symbol_model_status_var.set(" | ".join(parts))
            active_model_parts = [
                f"Active model: {symbols[0]} {timeframe}",
                f"scenario={scenario_key or '-'}",
                f"family={stack_family}",
                f"variant={stack_variant_label}",
                f"status={summary_status}",
                f"trained={trained_at or '-'}",
            ]
            if self._is_advanced_stack_family(stack_family):
                active_model_parts.append(f"router={router_mode or '-'}")
                active_model_parts.append(f"foundation={foundation_mode or '-'}")
            self.active_model_topbar_var.set(" | ".join(active_model_parts))
            self.training_model_badge_primary_var.set(
                f"{self._display_stack_family_name(stack_family)} / {stack_variant_label}"
            )
            deep_summary = self._component_status_summary(deep_component) if (artifact_exists.get('director') or artifact_exists.get('sequence') or deep_component) else 'missing'
            self.training_model_badge_secondary_var.set(
                f"{summary_status} | deep={deep_summary} | {'ready' if has_core_stack else 'missing'}"
            )
            self._retag_current_trained_model_row()

            report_path = str(status.get("report_path", "") or "")
            status_file = str(status.get("status_file", "") or "")
            self.training_last_report_var.set(f"Last report: {report_path or '-'}")
            self.training_last_status_file_var.set(f"Status file: {status_file or '-'}")

            artifact_paths = dict(status.get("artifacts", {}))
            detail_lines = [
                f"Symbol: {symbols[0]}",
                f"Timeframe: {timeframe}",
                f"Family: {stack_family}",
                f"Variant: {stack_variant_label}",
                f"Status: {summary_status}",
                f"Stack ready: {'yes' if has_core_stack else 'no'}",
                f"Trained at: {trained_at or '-'}",
                f"Training period: {(training_start_date or '-')} .. {(training_end_date or '-')}",
                f"CatBoost: {'present' if artifact_exists.get('catboost') else 'missing'}",
                f"Deep: {self._component_status_summary(deep_component) if (artifact_exists.get('director') or artifact_exists.get('sequence') or deep_component) else 'missing'}",
                f"Tree ensemble: {'present' if artifact_exists.get('trees') else 'missing'}",
            ]
            if self._is_advanced_stack_family(stack_family):
                detail_lines.append(f"Router: {router_mode or '-'}")
                detail_lines.append(f"Foundation mode: {foundation_mode or '-'}")
                detail_lines.append(f"Foundation sources: {', '.join(str(item) for item in foundation_sources) if foundation_sources else 'disabled'}")
            detail_lines.extend(
                [
                    f"Status file: {status_file or '-'}",
                    f"Report: {report_path or '-'}",
                    f"CatBoost path: {artifact_paths.get('catboost', '-')}",
                    f"Deep path: {artifact_paths.get('director', artifact_paths.get('sequence', '-'))}",
                    f"Tree path: {artifact_paths.get('trees', '-')}",
                ]
            )
            if is_mamba_style_family(stack_family):
                detail_lines.append(f"Mamba-2 core path: {artifact_paths.get('mamba2_core', '-')}")
            if artifact_paths.get("wsl_mamba2"):
                detail_lines.append(f"WSL Mamba-2 SSD path: {artifact_paths.get('wsl_mamba2', '-')}")
            if stack_family == "xlstm_chronos_lab":
                detail_lines.append(f"Unsupervised regime path: {artifact_paths.get('unsupervised_regime', '-')}")
                detail_lines.append(f"RL risk path: {artifact_paths.get('rl_risk', '-')}")
            self.training_model_info_var.set("\n".join(detail_lines))

    def _on_symbol_tree_select(self, _event: object | None = None) -> None:
            valid_selection = [node_id for node_id in self.symbol_tree.selection() if node_id in self.symbol_node_meta]
            current = set(self.symbol_tree.selection())
            if set(valid_selection) != current:
                self.symbol_tree.selection_set(valid_selection)
            self._update_selected_symbols_label()
            self._sync_session_settings_to_config()
            self._persist_selected_symbols_quietly()

    def _on_symbol_tree_double_click(self, _event: object | None = None) -> None:
            focused = self.symbol_tree.focus()
            if focused in self.symbol_node_meta:
                if focused in self.symbol_tree.selection():
                    self.symbol_tree.selection_remove(focused)
                else:
                    self.symbol_tree.selection_add(focused)
                self._update_selected_symbols_label()
                self._sync_session_settings_to_config()
                self._persist_selected_symbols_quietly()
                return
            if focused:
                is_open = bool(self.symbol_tree.item(focused, "open"))
                self.symbol_tree.item(focused, open=not is_open)

    def _select_group(self) -> None:
            focused = self.symbol_tree.focus()
            if not focused:
                return
            nodes_to_select: list[str] = []

            def collect(node_id: str) -> None:
                if node_id in self.symbol_node_meta:
                    nodes_to_select.append(node_id)
                for child in self.symbol_tree.get_children(node_id):
                    collect(child)

            collect(focused)
            if nodes_to_select:
                self.symbol_tree.selection_add(nodes_to_select)
                self._update_selected_symbols_label()
                self._sync_session_settings_to_config()
                self._persist_selected_symbols_quietly()

    def _clear_symbol_selection(self) -> None:
            self.symbol_tree.selection_remove(self.symbol_tree.selection())
            self._update_selected_symbols_label()
            self._sync_session_settings_to_config()

    def _apply_symbol_catalog(self, catalog: list[dict[str, str]]) -> None:
            self.symbol_catalog = catalog
            self.available_symbols = [item["name"] for item in catalog]
            self.symbol_tree_nodes.clear()
            self.symbol_node_meta.clear()
            pending_job = getattr(self, "_symbol_catalog_apply_job", None)
            if pending_job is not None:
                try:
                    self.root.after_cancel(pending_job)
                except Exception:
                    pass
                self._symbol_catalog_apply_job = None
            for node_id in self.symbol_tree.get_children():
                self.symbol_tree.delete(node_id)

            preferred_symbols = [symbol.strip() for symbol in (self.config.symbols or ["XAUUSD.r"]) if str(symbol).strip()]
            if not preferred_symbols:
                preferred_symbols = ["XAUUSD.r"]
            self._symbol_catalog_apply_state = {
                "pending": list(catalog),
                "defaults": set(preferred_symbols),
                "selected_nodes": [],
                "parent_nodes": {},
                "processed": 0,
            }
            self.status_var.set(f"Preparing symbol catalog: {len(catalog)} instruments")
            self._apply_symbol_catalog_chunk()

    def _apply_symbol_catalog_chunk(self) -> None:
            state = getattr(self, "_symbol_catalog_apply_state", None)
            if not state:
                return
            pending: list[dict[str, str]] = state.get("pending", [])
            defaults: set[str] = state.get("defaults", set())
            selected_nodes: list[str] = state.get("selected_nodes", [])
            parent_nodes: dict[str, str] = state.get("parent_nodes", {})
            chunk_size = 120
            chunk = pending[:chunk_size]
            del pending[:chunk_size]

            for item in chunk:
                path = item.get("path", "") or "Other"
                segments = [segment for segment in path.split("\\") if segment]
                symbol_name = item["name"]
                top_group = segments[0] if segments else "Other"
                group_segments = [top_group]

                parent = ""
                built_path: list[str] = []
                for segment in group_segments:
                    built_path.append(segment)
                    key = "\\".join(built_path)
                    node_id = parent_nodes.get(key)
                    if node_id is None:
                        node_id = self.symbol_tree.insert(parent, tk.END, text=segment, values=("",), open=len(built_path) <= 1)
                        parent_nodes[key] = node_id
                        self.symbol_tree_nodes[key] = node_id
                    parent = node_id

                description = item.get("description", "")
                label = f"{symbol_name}  {description}".strip()
                symbol_node = self.symbol_tree.insert(parent, tk.END, text="", values=(label,))
                self.symbol_node_meta[symbol_node] = item
                if symbol_name in defaults:
                    selected_nodes.append(symbol_node)

            state["processed"] = int(state.get("processed", 0)) + len(chunk)
            if pending:
                total = max(len(self.symbol_catalog), 1)
                self.status_var.set(f"Loading symbols: {int(state['processed'])}/{total}")
                self._symbol_catalog_apply_job = self.root.after(15, self._apply_symbol_catalog_chunk)
                return

            self._symbol_catalog_apply_job = None
            if not selected_nodes:
                fallback_symbol = "XAUUSD.r" if "XAUUSD.r" in self.available_symbols else (self.available_symbols[0] if self.available_symbols else "")
                if fallback_symbol:
                    for node_id, meta in self.symbol_node_meta.items():
                        if meta.get("name") == fallback_symbol:
                            selected_nodes = [node_id]
                            self.config.symbols = [fallback_symbol]
                            self.app.config.symbols = [fallback_symbol]
                            break

            if selected_nodes:
                self.symbol_tree.selection_set(selected_nodes)
                focus_node = selected_nodes[0]
                self.symbol_tree.focus(focus_node)
                self.symbol_tree.see(focus_node)

            self._update_selected_symbols_label()
            self._append_log(f"Loaded symbol catalog with {len(self.symbol_catalog)} instruments")
            self._stop_small_loader("symbols", "Каталог символів оновлено.")
            self.status_var.set(f"Loaded {len(self.symbol_catalog)} symbols")

    def _apply_trend_scan_result(self, payload: dict[str, object]) -> None:
            rows = list(payload.get("rows", []))
            timeframe = str(payload.get("timeframe", self.scanner_timeframe_var.get()))
            search = str(payload.get("search", "") or "")
            for item_id in self.scanner_tree.get_children():
                self.scanner_tree.delete(item_id)
            self.scanner_rows.clear()
            for row in rows:
                values = (
                    row.get("rank", ""),
                    row.get("symbol", ""),
                    row.get("category", ""),
                    row.get("bias", ""),
                    f"{float(row.get('trend_score', 0.0)):.3f}",
                    f"{float(row.get('adx', 0.0)):.2f}",
                    f"{float(row.get('slope_r2', 0.0)):.3f}",
                    row.get("breakout", 0),
                    f"{float(row.get('atr_move', 0.0)):.3f}",
                    f"{float(row.get('spread_points', 0.0)):.1f}",
                    row.get("tick_age_sec", 0),
                    row.get("trade_mode", ""),
                    "YES" if bool(row.get("tradable_now", False)) else "NO",
                    f"{float(row.get('price', 0.0)):.5f}",
                )
                item_id = self.scanner_tree.insert("", tk.END, values=values)
                self.scanner_rows[str(row.get("symbol", item_id))] = item_id
            self.scanner_sort_column = "rank"
            self.scanner_sort_descending = False
            self._configure_scanner_tree_sorting()
            tradable_count = sum(1 for row in rows if bool(row.get("tradable_now", False)))
            best_symbol = rows[0].get("symbol", "-") if rows else "-"
            best_score = float(rows[0].get("trend_score", 0.0)) if rows else 0.0
            self._update_scanner_group_leaders(rows)
            self.scanner_status_var.set(
                f"Scan finished: {len(rows)} ranked | tradable now: {tradable_count} | best: {best_symbol} ({best_score:.2f})"
            )
            self._append_log(
                f"Trend scan finished | tf={timeframe} | filter={search or '-'} | rows={len(rows)} | "
                f"best={best_symbol} score={best_score:.2f}"
            )

    def _update_scanner_group_leaders(self, rows: list[dict[str, object]]) -> None:
            groups = {
                "forex": self.scanner_best_forex_var,
                "metals": self.scanner_best_metals_var,
                "indices": self.scanner_best_indices_var,
                "crypto": self.scanner_best_crypto_var,
                "energies": self.scanner_best_energies_var,
            }
            for key, var in groups.items():
                best = next(
                    (
                        row
                        for row in rows
                        if key in str(row.get("category", "")).strip().lower()
                    ),
                    None,
                )
                title = key.capitalize()
                if best is None:
                    var.set(f"Best in {title}: -")
                    continue
                var.set(
                    f"{best.get('symbol', '-')} | {best.get('trend_score', 0.0):.2f} | "
                    f"{best.get('bias', '-')} | {'YES' if bool(best.get('tradable_now', False)) else 'NO'}"
                )
