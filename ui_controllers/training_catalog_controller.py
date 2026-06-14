from __future__ import annotations

import gc
import json
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any
import tkinter as tk

from stack_aliases import LEGACY_MAMBA_STYLE_SETTINGS_KEY, MAMBA_STYLE_SETTINGS_KEY, canonical_stack_family, display_stack_family_name, is_advanced_stack_family


class TrainingCatalogController:
    """Trained-model catalog, selection, export, and apply actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _configure_trained_models_tree_sorting(self) -> None:
            if self.trained_models_tree is None:
                return
            for column in self.trained_models_tree["columns"]:
                self.trained_models_tree.heading(
                    column,
                    text=self._trained_models_heading_text(str(column)),
                    command=lambda col=str(column): self._sort_trained_models_tree_by(col),
                )
    def _trained_models_sort_key(self, column: str, value: object) -> object:
            text = str(value or "").strip()
            if column == "model_id":
                return self._parse_tree_number(text)
            if column == "trained":
                return text if text != "-" else ""
            return text.lower()
    def _sort_trained_models_tree_by(self, column: str) -> None:
            if self.trained_models_tree is None:
                return
            if self.trained_models_sort_column == column:
                self.trained_models_sort_descending = not self.trained_models_sort_descending
            else:
                self.trained_models_sort_column = column
                self.trained_models_sort_descending = column in {"trained", "model_id"}
            self._apply_trained_models_tree_sort()
    def _apply_trained_models_tree_sort(self) -> None:
            if self.trained_models_tree is None:
                return
            column = self.trained_models_sort_column

            columns = list(self.trained_models_tree["columns"])
            if column not in columns:
                return
            column_index = columns.index(column)
            rows: list[tuple[object, str]] = []
            for item_id in self.trained_models_tree.get_children(""):
                values = self.trained_models_tree.item(item_id, "values")
                raw_value = values[column_index] if column_index < len(values) else ""
                rows.append((self._trained_models_sort_key(column, raw_value), item_id))
            rows.sort(key=lambda item: item[0], reverse=self.trained_models_sort_descending)
            for new_index, (_key, item_id) in enumerate(rows):
                self.trained_models_tree.move(item_id, "", new_index)
            self._configure_trained_models_tree_sorting()
            direction = "desc" if self.trained_models_sort_descending else "asc"
            self.trained_models_status_var.set(f"Trained models sorted by {column.replace('_', ' ')} ({direction})")
    def _selected_trained_model_record(self) -> dict[str, object] | None:
            if self.trained_models_tree is None:
                return None
            selection = self.trained_models_tree.selection()
            if not selection:
                return None
            return self._trained_model_record_from_item(selection[0])
    def _load_full_trained_model_status(self, record: dict[str, object]) -> dict[str, object]:
            status_file = str(record.get("status_file", "") or "").strip()
            if status_file:
                path = Path(status_file)
                if path.exists() and path.is_file():
                    try:
                        resolved = path.resolve()
                        cache_key = str(resolved).lower()
                        mtime = float(path.stat().st_mtime)
                        cached = self._trained_model_full_status_cache.get(cache_key)
                        if cached and cached[0] == mtime:
                            merged = dict(record)
                            merged.update(dict(cached[1]))
                            merged["status_file"] = str(resolved)
                            return merged
                        payload = json.loads(path.read_text(encoding="utf-8"))
                        if isinstance(payload, dict):
                            self._trained_model_full_status_cache[cache_key] = (mtime, dict(payload))
                            merged = dict(record)
                            merged.update(payload)
                            merged["status_file"] = str(resolved)
                            return merged
                    except Exception:
                        pass
            return dict(record)
    def _format_trained_model_details(self, record: dict[str, object]) -> str:
            status = self._load_full_trained_model_status(record)
            active_layers = list(status.get("active_layers", []) or [])
            artifacts = dict(status.get("artifacts", {}) or {})
            artifact_exists = dict(status.get("artifact_exists", {}) or {})
            components = list(status.get("components", []) or [])
            settings_payload = (
                dict(status.get("next_gen_settings", {}) or {})
                or dict(status.get(MAMBA_STYLE_SETTINGS_KEY, {}) or {})
                or dict(status.get(LEGACY_MAMBA_STYLE_SETTINGS_KEY, {}) or {})
                or dict(status.get("xlstm_chronos_lab_settings", {}) or {})
                or dict(status.get("mamba2_ssd_lab_settings", {}) or {})
            )

            lines: list[str] = []
            lines.append("MODEL VERSION DETAILS")
            lines.append("=" * 72)
            lines.append(f"Model No: {status.get('model_display_id', '-') or '-'}")
            lines.append(f"Kind: {'archived version' if bool(status.get('is_model_version', False)) else 'active model'}")
            lines.append(f"Version ID: {status.get('model_version_id', '-') or '-'}")
            lines.append(f"Symbol / TF / Family: {status.get('symbol', '-') or '-'} / {status.get('timeframe', '-') or '-'} / {status.get('stack_family', '-') or '-'}")
            lines.append(f"Status: {status.get('summary_status', '-') or '-'}")
            lines.append(f"Message: {status.get('summary_message', '-') or '-'}")
            lines.append(f"Trained at: {status.get('trained_at', '-') or '-'}")
            lines.append(f"Training period: {status.get('training_start_date', '-') or '-'} .. {status.get('training_end_date', '-') or '-'}")
            lines.append(f"Scenario: {status.get('selected_stack_scenario', '-') or self._suggest_scenario_for_model(status)}")
            lines.append(f"Layer preset: {status.get('selected_layer_preset', '-') or '-'}")
            lines.append(f"Stack variant: {self._display_stack_variant_name(status.get('stack_variant', status.get('mamba_variant', '-')))}")
            lines.append(f"Sequence backend: {status.get('sequence_backend', '-') or '-'}")
            lines.append(f"Foundation mode: {status.get('foundation_mode', settings_payload.get('foundation_mode', '-')) or '-'}")
            lines.append(f"Router mode: {status.get('router_mode', settings_payload.get('router_mode', '-')) or '-'}")
            lines.append(f"Strict risk layer: {'ON' if bool(status.get('use_strict_risk_layer', settings_payload.get('use_strict_risk_layer', False))) else 'OFF'}")
            lines.append("")
            lines.append("ACTIVE LAYERS")
            lines.append("-" * 72)
            lines.append(", ".join(str(layer) for layer in active_layers) if active_layers else "-")
            lines.append("")
            feature_contract = dict(status.get("feature_contract", {}) or {})
            lines.append("FEATURE CONTRACT")
            lines.append("-" * 72)
            lines.append(feature_contract_summary(feature_contract))
            if feature_contract:
                lines.append(f"Feature profile hash: {feature_contract.get('feature_profile_hash', '-') or '-'}")
                lines.append(f"Feature count: {feature_contract.get('feature_count', '-') or '-'}")
                lines.append(f"Pipeline mode: {feature_contract.get('pipeline_mode', '-') or '-'}")
                lines.append(f"Feature set version: {feature_contract.get('feature_set_version_id', '-') or '-'}")
                if feature_contract.get("feature_set_manifest_path"):
                    lines.append(f"Feature set manifest: {feature_contract.get('feature_set_manifest_path')}")
                disabled_groups = list(feature_contract.get("disabled_groups", []) or [])
                disabled_features = list(feature_contract.get("disabled_features", []) or [])
                lines.append("Disabled groups: " + (", ".join(str(item) for item in disabled_groups) if disabled_groups else "-"))
                lines.append("Disabled features: " + (", ".join(str(item) for item in disabled_features[:40]) if disabled_features else "-"))
            lines.append("")
            compatibility = evaluate_model_compatibility(status, self.config)
            lines.append("MODEL COMPATIBILITY GATE")
            lines.append("-" * 72)
            lines.append(f"Status: {compatibility.status} | severity={compatibility.severity}")
            lines.append(f"Summary: {compatibility.summary}")
            if compatibility.issues:
                lines.append("Issues:")
                for issue in compatibility.issues:
                    lines.append(f"- {issue}")
            if compatibility.recommendations:
                lines.append("Recommendations:")
                for recommendation in compatibility.recommendations:
                    lines.append(f"- {recommendation}")
            lines.append("")
            lines.append("ARTIFACTS")
            lines.append("-" * 72)
            optional_artifact_layers = {
                "finrl": "finrl_layer",
                "regime_ml": "regime_ml",
                "ai_exit": "ai_exit_layer",
                "wsl_mamba2": "wsl_mamba2_sidecar",
                "mamba2_core": "mamba2_core",
            }
            active_layer_set = {str(layer) for layer in active_layers}
            if artifacts:
                for key, path in artifacts.items():
                    exists = artifact_exists.get(key)
                    if exists is None:
                        exists = Path(str(path)).exists()
                    state = "OK" if exists else "MISSING"
                    required_layer = optional_artifact_layers.get(str(key))
                    if not exists and required_layer and required_layer not in active_layer_set:
                        state = "DISABLED"
                    lines.append(f"{key}: {state} | {path}")
            else:
                lines.append("-")
            lines.append("")
            lines.append("REPORTS / MANIFESTS")
            lines.append("-" * 72)
            for key in ("status_file", "report_path", "source_manifest_path", "training_manifest_path", "active_status_file", "activated_from_version"):
                value = str(status.get(key, "") or "").strip()
                if value:
                    lines.append(f"{key}: {value}")
            lines.append("")
            lines.append("COMPONENTS AND METRICS")
            lines.append("-" * 72)
            if not components:
                lines.append("-")
            for component in components:
                if not isinstance(component, dict):
                    continue
                name = str(component.get("component", component.get("component_key", "component")) or "component")
                lines.append(f"[{name}] status={component.get('status', '-') or '-'}")
                lines.append(f"message: {component.get('message', '-') or '-'}")
                lines.append(f"samples={component.get('sample_count', '-') or '-'} | features={component.get('feature_count', '-') or '-'}")
                if component.get("artifact_path"):
                    lines.append(f"artifact: {component.get('artifact_path')}")
                if component.get("report_path"):
                    lines.append(f"report: {component.get('report_path')}")
                metrics = component.get("metrics", {})
                if metrics:
                    lines.append("metrics:")
                    lines.append(json.dumps(metrics, indent=2, ensure_ascii=False, default=str))
                lines.append("")
            return "\n".join(lines).strip()
    def _set_trained_model_details_text(self, text: str) -> None:
            if self.trained_model_details_text is None:
                return
            self.trained_model_details_text.configure(state="normal")
            self.trained_model_details_text.delete("1.0", tk.END)
            self.trained_model_details_text.insert("1.0", text)
            self.trained_model_details_text.configure(state="disabled")
    def _schedule_trained_model_details_update(self, record: dict[str, object]) -> None:
            if self._trained_model_details_job:
                try:
                    self.root.after_cancel(self._trained_model_details_job)
                except tk.TclError:
                    pass
                self._trained_model_details_job = None
            token = object()
            self._trained_model_details_token = token
            self._start_small_loader("trained_model_details", "Підвантажую деталі вибраної моделі...")
            self._set_trained_model_details_text("Loading model details in background...")
            record_snapshot = dict(record)

            def start_worker() -> None:
                self._trained_model_details_job = None

                def worker() -> None:
                    try:
                        full_status = self._load_full_trained_model_status(record_snapshot)
                        compatibility_status = evaluate_model_compatibility(full_status, self.config).status
                        details = self._format_trained_model_details(full_status)
                        self.event_queue.put(
                            {
                                "type": "trained_model_details_loaded",
                                "token": token,
                                "details": details,
                                "compatibility_status": compatibility_status,
                            }
                        )
                    except Exception as exc:
                        self.event_queue.put(
                            {
                                "type": "trained_model_details_error",
                                "token": token,
                                "message": str(exc),
                            }
                        )

                threading.Thread(target=worker, daemon=True, name="trained-model-details").start()

            self._trained_model_details_job = self.root.after(140, start_worker)
    def _apply_trained_model_details_result(self, payload: dict[str, object]) -> None:
            if payload.get("token") is not self._trained_model_details_token:
                return
            self._stop_small_loader("trained_model_details", "Деталі моделі оновлено.")
            self._set_trained_model_details_text(str(payload.get("details", "") or "-"))
            compatibility_status = str(payload.get("compatibility_status", "") or "").strip()
            if compatibility_status:
                current = self.trained_model_selection_var.get()
                if "compat=loading" in current:
                    self.trained_model_selection_var.set(current.replace("compat=loading", f"compat={compatibility_status}"))
    def _apply_trained_model_details_error(self, payload: dict[str, object]) -> None:
            if payload.get("token") is not self._trained_model_details_token:
                return
            self._stop_small_loader("trained_model_details", "Деталі моделі: помилка завантаження.")
            message = str(payload.get("message", "") or "Unknown error")
            self._set_trained_model_details_text(f"Cannot load full model details:\n{message}")
    def _refresh_trained_models_catalog(self, *, refresh_top: bool = True, force: bool = False) -> None:
            if self.trained_models_tree is None:
                return
            source_signature = self._trained_models_source_signature()
            if (
                not force
                and self.trained_model_catalog
                and self._trained_models_last_refresh_signature == source_signature
            ):
                self.trained_models_status_var.set("Trained models: catalog is already up to date.")
                if refresh_top:
                    self._schedule_top_models_refresh(350)
                return
            if (
                not force
                and self.trained_model_catalog
                and not self._refresh_gate.should_run("trained_models", source_signature)
            ):
                remaining = self._refresh_gate.remaining("trained_models")
                self.trained_models_status_var.set(f"Trained models: cache is fresh ({remaining:.0f}s). Use Refresh trained models to force.")
                if refresh_top:
                    self._schedule_top_models_refresh(350)
                return
            if self._trained_models_refresh_running:
                self.trained_models_status_var.set("Trained models: catalog is already loading in the background...")
                self._start_small_loader("trained_models", "Каталог моделей вже підвантажується...")
                return
            self._trained_models_refresh_running = True
            self._start_small_loader("trained_models", "Підвантажую каталог натренованих моделей...")
            self.trained_models_status_var.set("Trained models: loading catalog in background...")

            def worker() -> None:
                try:
                    records = list(self.app.list_trained_model_stacks())
                    self.event_queue.put(
                        {
                            "type": "trained_models_loaded",
                            "records": records,
                            "refresh_top": bool(refresh_top),
                            "source_signature": source_signature,
                        }
                    )
                except Exception as exc:
                    self.event_queue.put({"type": "trained_models_error", "message": str(exc)})

            threading.Thread(target=worker, daemon=True, name="trained-models-refresh").start()
    def _apply_trained_models_catalog_records(self, records: list[dict[str, object]], *, refresh_top: bool = True) -> None:
            self._trained_models_refresh_running = False
            if self.trained_models_tree is None:
                return
            self._trained_models_last_refresh_signature = self._trained_models_source_signature()
            render_token = object()
            self._trained_models_render_token = render_token
            previous = self._selected_trained_model_record() or {}
            previous_key = (
                str(previous.get("stack_family", "") or ""),
                str(previous.get("symbol", "") or ""),
                str(previous.get("timeframe", "") or ""),
                str(previous.get("trained_at", "") or ""),
            )
            self.trained_model_catalog = records
            self.trained_model_records.clear()
            for item_id in self.trained_models_tree.get_children():
                self.trained_models_tree.delete(item_id)

            row_specs: list[tuple[tuple[object, ...], tuple[str, ...], dict[str, object], tuple[str, str, str, str]]] = []
            for record in records:
                scenario_key = self._suggest_scenario_for_model(record)
                trained_at = str(record.get("trained_at", "") or "")
                is_version = bool(record.get("is_model_version", False))
                kind = "archive" if is_version else "model"
                foundation_mode = str(record.get("foundation_mode", "") or "").strip() or "-"
                model_display_id = str(record.get("model_display_id", "") or "").strip()
                if not model_display_id:
                    try:
                        model_number = int(record.get("model_number", 0) or 0)
                    except (TypeError, ValueError):
                        model_number = 0
                    model_display_id = f"M{model_number:04d}" if model_number > 0 else "-"
                item_values = (
                    kind,
                    model_display_id,
                    str(record.get("stack_family", "-") or "-"),
                    str(record.get("symbol", "-") or "-"),
                    str(record.get("timeframe", "-") or "-"),
                    str(record.get("summary_status", "-") or "-"),
                    scenario_key,
                    foundation_mode,
                    trained_at or "-",
                    str(record.get("training_period", "-") or "-"),
                )
                item_tags = ("archived_model",) if is_version else ("active_model",)
                record_key = (
                    str(record.get("stack_family", "") or ""),
                    str(record.get("symbol", "") or ""),
                    str(record.get("timeframe", "") or ""),
                    trained_at,
                )
                row_specs.append((item_values, item_tags, record, record_key))

            total = len(row_specs)
            chunk_size = 120
            matched_item_id: str | None = None
            self.trained_models_status_var.set(f"Trained models: rendering catalog 0/{total}")

            def insert_chunk(start_index: int = 0) -> None:
                nonlocal matched_item_id
                if self._trained_models_render_token is not render_token or self.trained_models_tree is None:
                    return
                end_index = min(start_index + chunk_size, total)
                for item_values, item_tags, record, record_key in row_specs[start_index:end_index]:
                    item_id = self.trained_models_tree.insert("", tk.END, values=item_values, tags=item_tags)
                    self.trained_model_records[item_id] = record
                    if matched_item_id is None and record_key == previous_key:
                        matched_item_id = item_id
                if end_index < total:
                    self.trained_models_status_var.set(f"Trained models: rendering catalog {end_index}/{total}")
                    self.root.after(1, lambda: insert_chunk(end_index))
                    return

                if matched_item_id is None:
                    top_rows = self.trained_models_tree.get_children("")
                    matched_item_id = top_rows[0] if top_rows else None
                if matched_item_id:
                    self.trained_models_tree.selection_set((matched_item_id,))
                    self.trained_models_tree.focus(matched_item_id)
                    self.trained_models_tree.see(matched_item_id)
                self._configure_trained_models_tree_sorting()
                self._apply_trained_models_tree_sort()
                self._retag_current_trained_model_row()
                self.trained_models_status_var.set(f"Trained models: {len(records)} stack(s) available")
                self._stop_small_loader("trained_models", "Каталог моделей оновлено.")
                self.status_var.set("Training готовий: каталог моделей оновлено без блокування UI.")
                self._on_trained_model_tree_select()
                if refresh_top:
                    self._refresh_top_models_panel()

            insert_chunk()
    def _handle_trained_models_error(self, message: str) -> None:
            self._trained_models_refresh_running = False
            self._stop_small_loader("trained_models", "Каталог моделей: помилка завантаження.")
            self.trained_models_status_var.set(f"Trained models: cannot load catalog ({message})")
            self.trained_model_selection_var.set("Failed to read trained model catalog.")
            self._append_log(f"Cannot load trained model catalog: {message}")
            self._record_diagnostic(message, source="Trained Models")
    def _current_trained_model_identity(self) -> dict[str, str]:
            symbols = self._selected_symbols()
            symbol = symbols[0] if len(symbols) == 1 else (self.config.symbols[0] if len(self.config.symbols) == 1 else "")
            symbol = str(symbol or "").strip()
            timeframe = str(self.timeframe_var.get().strip() or self.config.timeframe or "").upper()
            family = canonical_stack_family(self.stack_family_var.get().strip().lower() or self.config.stack_family or "current")
            identity = {
                "symbol": symbol.upper(),
                "timeframe": timeframe,
                "stack_family": family,
                "trained_at": "",
                "status_file": "",
                "activated_from_version": "",
                "model_version_id": "",
            }
            if not symbol or not timeframe or not family:
                return identity
            try:
                status = self.app.get_symbol_model_status(symbol, timeframe, family)
            except Exception:
                return identity
            identity["trained_at"] = str(status.get("trained_at", "") or "").strip()
            identity["status_file"] = str(status.get("status_file", "") or "").strip().lower()
            identity["activated_from_version"] = str(status.get("activated_from_version", "") or "").strip().lower()
            identity["model_version_id"] = str(status.get("model_version_id", "") or "").strip().lower()
            return identity
    def _current_trained_model_tree_item_id(self, identity: dict[str, str] | None = None) -> str:
            identity = identity or self._current_trained_model_identity()
            current_item_id = ""
            fallback_item_id = ""
            for item_id, record in self.trained_model_records.items():
                if self._is_current_trained_model_record(record, identity):
                    if not bool(record.get("is_model_version", False)):
                        current_item_id = item_id
                        break
                    if not fallback_item_id:
                        fallback_item_id = item_id
            return current_item_id or fallback_item_id
    def _retag_current_trained_model_row(self) -> None:
            if self.trained_models_tree is None:
                return
            identity = self._current_trained_model_identity()
            current_item_id = self._current_trained_model_tree_item_id(identity)

            for item_id, record in self.trained_model_records.items():
                if item_id == current_item_id:
                    tags = ("current_model",)
                    kind = "ACTIVE"
                elif bool(record.get("is_model_version", False)):
                    tags = ("archived_model",)
                    kind = "archive"
                else:
                    tags = ("active_model",)
                    kind = "model"
                values = list(self.trained_models_tree.item(item_id, "values"))
                if values:
                    values[0] = kind
                    self.trained_models_tree.item(item_id, values=values)
                self.trained_models_tree.item(item_id, tags=tags)
    def _focus_trained_model_record(
            self,
            *,
            symbol: str = "",
            timeframe: str = "",
            stack_family: str = "",
            status_file: str = "",
        ) -> dict[str, object] | None:
            if self.trained_models_tree is None:
                return None
            normalized_status_file = str(status_file or "").strip().lower()
            normalized_symbol = str(symbol or "").strip()
            normalized_timeframe = str(timeframe or "").strip().upper()
            normalized_family = canonical_stack_family(stack_family or "")

            matched_item_id: str | None = None
            for item_id, record in self.trained_model_records.items():
                record_status_file = str(record.get("status_file", "") or "").strip().lower()
                record_symbol = str(record.get("symbol", "") or "").strip()
                record_timeframe = str(record.get("timeframe", "") or "").strip().upper()
                record_family = canonical_stack_family(record.get("stack_family", "") or "")
                if normalized_status_file and record_status_file == normalized_status_file:
                    matched_item_id = item_id
                    break
                if (
                    not normalized_status_file
                    and normalized_symbol
                    and normalized_timeframe
                    and normalized_family
                    and record_symbol == normalized_symbol
                    and record_timeframe == normalized_timeframe
                    and record_family == normalized_family
                ):
                    matched_item_id = item_id
                    break

            if not matched_item_id:
                return None
            self.trained_models_tree.selection_set((matched_item_id,))
            self.trained_models_tree.focus(matched_item_id)
            self.trained_models_tree.see(matched_item_id)
            self._on_trained_model_tree_select()
            return self.trained_model_records.get(matched_item_id)
    def _on_trained_model_tree_select(self, _event: object | None = None) -> None:
            record = self._selected_trained_model_record()
            if record is None:
                self.trained_model_selection_var.set("Select one trained model to apply it to live/backtest controls.")
                self._set_trained_model_details_text("Select a trained model to see full layers, artifacts and metrics.")
                return
            symbol = str(record.get("symbol", "-") or "-")
            timeframe = str(record.get("timeframe", "-") or "-")
            family = canonical_stack_family(record.get("stack_family", "-") or "-")
            status = str(record.get("summary_status", "-") or "-")
            scenario = self._suggest_scenario_for_model(record)
            selection = self.trained_models_tree.selection() if self.trained_models_tree is not None else ()
            selected_tags = self.trained_models_tree.item(selection[0], "tags") if selection and self.trained_models_tree is not None else ()
            if "current_model" in selected_tags:
                kind = "ACTIVE"
            else:
                kind = "archive" if bool(record.get("is_model_version", False)) else "model"
            model_display_id = str(record.get("model_display_id", "") or "").strip() or "-"
            foundation_mode = str(record.get("foundation_mode", "") or "").strip() or "-"
            router_mode = str(record.get("router_mode", "") or "").strip() or "-"
            strict_risk = "ON" if bool(record.get("use_strict_risk_layer", False)) else "OFF"
            self.trained_model_selection_var.set(
                f"Selected trained model: {model_display_id} | {kind} | {symbol} {timeframe} | family={family} | status={status} | "
                f"scenario={scenario} | foundation={foundation_mode} | router={router_mode} | strict risk={strict_risk} | compat=loading"
            )
            self._schedule_trained_model_details_update(record)
    def _open_selected_trained_model_report(self) -> None:
            record = self._selected_trained_model_record()
            if record is None:
                messagebox.showwarning("Trained Models", "Select one trained model first.")
                return
            self._open_local_path(str(record.get("report_path", "") or "-"))
    def _open_selected_trained_model_status(self) -> None:
            record = self._selected_trained_model_record()
            if record is None:
                messagebox.showwarning("Trained Models", "Select one trained model first.")
                return
            self._open_local_path(str(record.get("status_file", "") or "-"))
    def _show_selected_trained_model_details(self) -> None:
            record = self._selected_trained_model_record()
            if record is None:
                messagebox.showwarning("Trained Models", "Select one trained model first.")
                return
            details = self._format_trained_model_details(record)
            top = tk.Toplevel(self.root)
            top.title("Trained Model Details")
            top.geometry("980x720")
            self._mark_auxiliary_window(top)
            top.grid_columnconfigure(0, weight=1)
            top.grid_rowconfigure(1, weight=1)
            ttk.Label(top, text="Trained Model Details", style="Heading.TLabel").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))
            text = tk.Text(top, wrap="word", bg="#ffffff", fg="#0b1f3a", relief="flat", padx=14, pady=12)
            text.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 12))
            scrollbar = ttk.Scrollbar(top, orient="vertical", command=text.yview)
            scrollbar.grid(row=1, column=1, sticky="ns", pady=(0, 12))
            text.configure(yscrollcommand=scrollbar.set)
            text.insert("1.0", details)
            text.configure(state="disabled")
            actions = ttk.Frame(top, style="Root.TFrame")
            actions.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 14))
            actions.grid_columnconfigure(0, weight=1)
            ttk.Button(actions, text="Open status JSON", style="Quiet.TButton", command=self._open_selected_trained_model_status).grid(row=0, column=0, sticky="w")
            ttk.Button(actions, text="Close", style="Neutral.TButton", command=top.destroy).grid(row=0, column=1, sticky="e")
    def _manifest_path_from_trained_model_status(self, status: dict[str, object], *, prefer_training: bool = True) -> str:
            ordered_keys = (
                ("training_manifest_path", "source_manifest_path")
                if prefer_training
                else ("source_manifest_path", "training_manifest_path")
            )

            def candidate_from_value(value: object) -> str:
                raw = str(value or "").strip()
                if not raw:
                    return ""
                path = Path(raw)
                if not path.exists() or not path.is_file():
                    return ""
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    return str(path.resolve())
                if not isinstance(payload, dict):
                    return str(path.resolve())
                manifest_type = str(payload.get("manifest_type", "") or "").strip()
                if manifest_type in {"stack_training_source", "training_dataset"}:
                    return str(path.resolve())
                nested_keys = (
                    ("training_manifest_path", "source_manifest_path")
                    if prefer_training
                    else ("source_manifest_path", "training_manifest_path")
                )
                for nested_key in nested_keys:
                    nested = str(payload.get(nested_key, "") or "").strip()
                    if nested and Path(nested).exists():
                        return str(Path(nested).resolve())
                return str(path.resolve())

            for key in ordered_keys:
                candidate = candidate_from_value(status.get(key))
                if candidate:
                    return candidate
            report_path = str(status.get("report_path", "") or "").strip()
            if report_path and Path(report_path).exists():
                try:
                    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
                except Exception:
                    report = {}
                if isinstance(report, dict):
                    for key in ordered_keys:
                        candidate = candidate_from_value(report.get(key))
                        if candidate:
                            return candidate
            return ""
    def _model_status_needs_resume_or_repair(self, status: dict[str, object]) -> tuple[bool, list[str]]:
            reasons: list[str] = []
            summary_status = str(status.get("summary_status", status.get("status", "")) or "").strip().lower()
            if summary_status in {"error", "stopped", "interrupted", "incomplete", "partial", "trained_with_warnings", "warning"}:
                reasons.append(f"summary={summary_status}")
            for component in list(status.get("components", []) or []):
                if not isinstance(component, dict):
                    continue
                component_name = str(component.get("component", component.get("name", "component")) or "component")
                component_status = str(component.get("status", "") or "").strip().lower()
                if component_status in {"error", "stopped", "interrupted", "incomplete", "fallback", "warning"}:
                    reasons.append(f"{component_name}={component_status}")
            active_layers = {str(layer) for layer in list(status.get("active_layers", []) or [])}
            optional_artifact_layers = {
                "finrl": "finrl_layer",
                "regime_ml": "regime_ml",
                "ai_exit": "ai_exit_layer",
                "wsl_mamba2": "wsl_mamba2_sidecar",
                "mamba2_core": "mamba2_core",
            }
            for artifact_key, exists in dict(status.get("artifact_exists", {}) or {}).items():
                if exists is False:
                    required_layer = optional_artifact_layers.get(str(artifact_key))
                    if required_layer and required_layer not in active_layers:
                        continue
                    reasons.append(f"missing_artifact={artifact_key}")
            return bool(reasons), reasons
    def _resume_or_repair_selected_trained_model(self) -> None:
            if self._is_worker_busy():
                return
            record = self._selected_trained_model_record()
            if record is None:
                messagebox.showwarning("Trained Models", "Select one trained model first.")
                return
            status = self._load_full_trained_model_status(record)
            manifest_path = self._manifest_path_from_trained_model_status(status, prefer_training=True)
            if not manifest_path:
                messagebox.showerror(
                    "Resume / repair selected model",
                    "Cannot find a saved training/source manifest for the selected model.\n\n"
                    f"Status file:\n{status.get('status_file', '-')}",
                )
                return

            needs_repair, reasons = self._model_status_needs_resume_or_repair(status)
            if not needs_repair:
                if not messagebox.askyesno(
                    "Resume / repair selected model",
                    "This model is already marked as trained and no failed components were detected.\n\n"
                    "Start a resume/fine-tune run anyway and save it as a new model version?",
                ):
                    return

            try:
                symbol, timeframe, stack_family, scenario_key = self._prepare_trained_model_record_for_training(status)
            except Exception as exc:
                messagebox.showerror("Resume / repair selected model", str(exc))
                return

            self._last_training_resume_manifest_path = manifest_path
            self._training_snapshot_manifest_path = manifest_path
            self._auto_prepare_selected_sequence_runtime("resume selected model")
            self.training_stop_event = threading.Event()
            path = Path(manifest_path)

            def job() -> None:
                try:
                    summary = self.app.train_model_stack_from_manifest(
                        manifest_path=path,
                        progress_callback=self.event_queue.put,
                        stop_event=self.training_stop_event,
                        resume=True,
                    )
                    self.event_queue.put(
                        {
                            "type": "train_stack_result",
                            "operation": "resume_training",
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "stack_family": stack_family,
                            "bars": self.config.history_bars,
                            "start_date": str(summary.get("training_start_date", "") or ""),
                            "end_date": str(summary.get("training_end_date", "") or ""),
                            "source_manifest_path": str(summary.get("source_manifest_path", manifest_path) or manifest_path),
                            "summary": summary,
                        }
                    )
                except InterruptedError as exc:
                    self.event_queue.put(
                        {
                            "type": "train_stack_result",
                            "operation": "resume_training",
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "stack_family": stack_family,
                            "bars": self.config.history_bars,
                            "source_manifest_path": manifest_path,
                            "summary": {
                                "status": "stopped",
                                "message": str(exc),
                                "source_manifest_path": manifest_path,
                                "components": [],
                            },
                        }
                    )
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Selected model resume/repair failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "train_stack"})

            self._pending_process_action_key = "resume_training"
            if not self._launch_worker(job, mode="train_stack"):
                return
            self.mode_var.set("Resume Training")
            self.status_var.set(f"Resume/repair selected model: {symbol} {timeframe}")
            self.training_status_var.set(f"Resume/repair selected model from manifest: {path.name}")
            self.trained_models_status_var.set(
                f"Resume/repair queued for {status.get('model_display_id', '-') or '-'} | {symbol} {timeframe} | scenario={scenario_key}"
            )
            self._open_training_monitor_window()
            self._reset_training_monitor_state(symbol=symbol, timeframe=timeframe)
            self._append_training_log(
                f"Resume/repair selected model queued | model={status.get('model_display_id', '-') or '-'} | "
                f"{symbol} {timeframe} | family={stack_family} | scenario={scenario_key} | manifest={path}"
            )
            if reasons:
                self._append_training_log("Resume/repair reasons: " + "; ".join(reasons[:12]))
    def _export_selected_trained_model_bundle(self) -> None:
            record = self._selected_trained_model_record()
            if record is None:
                messagebox.showwarning("Trained Models", "Select one trained model first.")
                return
            symbol = str(record.get("symbol", "") or "").strip()
            timeframe = str(record.get("timeframe", "") or "").strip().upper()
            stack_family = canonical_stack_family(record.get("stack_family", "") or "")
            if not symbol or not timeframe or not stack_family:
                messagebox.showwarning("Trained Models", "Selected trained model is incomplete.")
                return
            try:
                summary = self.app.export_model_stack_bundle(
                    symbol=symbol,
                    timeframe=timeframe,
                    stack_family=stack_family,
                    status_file=str(record.get("status_file", "") or "") if bool(record.get("is_model_version", False)) else None,
                )
            except Exception as exc:
                messagebox.showerror("Model Export", f"Cannot export model bundle:\n{exc}")
                self._append_log(f"Model export failed for {symbol} {timeframe} [{stack_family}]: {exc}")
                return
            bundle_path = str(summary.get("bundle_path", "") or "")
            self.trained_models_status_var.set(
                f"Trained models: exported {symbol} {timeframe} [{stack_family}] -> {bundle_path}"
            )
            self._append_log(
                f"Model bundle exported | symbol={symbol} | tf={timeframe} | family={stack_family} | file={bundle_path}"
            )
            messagebox.showinfo(
                "Model Export",
                "Portable model bundle exported to the default folder:\n"
                f"{bundle_path}",
            )
    def _use_selected_trained_model(self) -> None:
            import logging as _diag_log
            _diag_logger = _diag_log.getLogger("DIAG")
            try:
                record = self._selected_trained_model_record()
            except Exception as _exc:
                import traceback as _tb
                _diag_logger.error(f"_use_selected_trained_model DIAG: failed at _selected_trained_model_record: {_exc}\n{_tb.format_exc()}")
                messagebox.showerror("DIAG", f"Помилка: {_exc}\n\n{_tb.format_exc()}")
                return
            if record is None:
                messagebox.showwarning("Trained Models", "Select one trained model first.")
                return
            record = self._load_full_trained_model_status(record)
            symbol = str(record.get("symbol", "") or "").strip()
            timeframe = str(record.get("timeframe", "") or "").strip().upper()
            stack_family = canonical_stack_family(record.get("stack_family", "") or "")
            if not symbol:
                messagebox.showwarning("Trained Models", "Selected trained model has no symbol.")
                return
            try:
                summary_status = str(record.get("summary_status", record.get("status", "")) or "").strip().lower()
                if summary_status == "quality_failed" or record.get("live_backtest_ready") is False:
                    validation = dict(record.get("readiness_validation", {}) or record.get("quality_gate_validation", {}) or {})
                    errors = list(validation.get("errors", []) or record.get("errors", []) or [])
                    reason = "\n".join(str(error) for error in errors[:3]) or "model readiness quality gate failed"
                    messagebox.showerror(
                        "Trained Models",
                        "Selected model cannot be applied because it failed readiness quality gates.\n\n"
                        f"Status: {summary_status or '-'}\n"
                        f"Reason:\n{reason}\n\n"
                        f"Status file:\n{record.get('status_file', '-')}",
                    )
                    self._append_log(f"Cannot apply trained model: quality gate failed | {record.get('status_file', '-')}")
                    return
                artifacts = dict(record.get("artifacts", {}) or {})
                artifact_exists = dict(record.get("artifact_exists", {}) or {})
                if artifacts:
                    artifact_exists = {
                        key: bool(value) and Path(str(artifacts.get(key, ""))).exists()
                        for key, value in artifact_exists.items()
                    } | {
                        key: Path(str(path)).exists()
                        for key, path in artifacts.items()
                        if key not in artifact_exists and str(path or "").strip()
                    }
                if artifacts and artifact_exists.get("catboost") is False:
                    messagebox.showerror(
                        "Trained Models",
                        "Selected model cannot be applied because its CatBoost artifact is missing.\n\n"
                        f"Status file:\n{record.get('status_file', '-')}",
                    )
                    self._append_log(f"Cannot apply trained model: missing catboost artifact | {record.get('status_file', '-')}")
                    return
                if bool(record.get("is_model_version", False)):
                    try:
                        activation = self.app.activate_model_stack_version(str(record.get("status_file", "") or ""))
                        self._append_log(
                            f"Activated model version: {activation.get('model_version_id', '-')} | "
                            f"{activation.get('symbol', symbol)} {activation.get('timeframe', timeframe)} [{activation.get('stack_family', stack_family)}]"
                        )
                    except Exception as exc:
                        messagebox.showerror("Model Version", f"Cannot activate selected model version:\n{exc}")
                        self._append_log(f"Model version activation failed: {exc}")
                        return
                if not self._apply_symbol_stack_selection(
                    symbol=symbol,
                    stack_family=stack_family,
                    timeframe=timeframe,
                    source="Trained Models",
                ):
                    return

                scenario_key = self._suggest_scenario_for_model(record)
                if scenario_key in self.stack_scenario_lookup:
                    self._apply_scenario_key(scenario_key, show_message=False)

                preset_key = str(record.get("selected_layer_preset", "") or "").strip()
                if preset_key and preset_key in self.layer_preset_lookup:
                    self.layer_preset_var.set(preset_key)
                elif getattr(self.config, "selected_layer_preset", ""):
                    self.layer_preset_var.set(self.config.selected_layer_preset)

                self.stack_family_var.set(stack_family or self.config.stack_family)
                self.timeframe_var.set(timeframe or self.config.timeframe)

                training_start = str(record.get("training_start_date", "") or "").strip()
                training_end = str(record.get("training_end_date", "") or "").strip()
                if training_start:
                    self.training_start_date_var.set(training_start)
                if training_end:
                    self.training_end_date_var.set(training_end)

                sequence_backend = str(record.get("sequence_backend", "") or "").strip()
                if sequence_backend:
                    self.sequence_backend_var.set(sequence_backend)

                advanced_settings = dict(
                    record.get("next_gen_settings", {})
                    or record.get(MAMBA_STYLE_SETTINGS_KEY, {})
                    or record.get(LEGACY_MAMBA_STYLE_SETTINGS_KEY, {})
                    or record.get("xlstm_chronos_lab_settings", {})
                    or record.get("mamba3_lab_settings", {})
                    or record.get("mamba2_ssd_lab_settings", {})
                    or {}
                )
                router_mode = str(advanced_settings.get("router_mode", "") or "").strip()
                foundation_mode = str(advanced_settings.get("foundation_mode", "") or "").strip()
                external_runtime = str(advanced_settings.get("experimental_foundation_runtime", "") or "").strip().lower()
                if router_mode:
                    self.next_gen_router_var.set(router_mode)
                if foundation_mode:
                    self.next_gen_foundation_mode_var.set(foundation_mode)
                if external_runtime in set(self.experimental_foundation_runtime_choices):
                    self.experimental_foundation_runtime_var.set(external_runtime)
                if "wsl_mamba2_bridge_enabled" in advanced_settings:
                    self.wsl_mamba2_bridge_enabled_var.set(bool(advanced_settings.get("wsl_mamba2_bridge_enabled", False)))
                if "wsl_mamba2_blend_weight" in advanced_settings:
                    self.wsl_mamba2_blend_weight_var.set(f"{float(advanced_settings.get('wsl_mamba2_blend_weight', 0.0) or 0.0):.2f}")
                if "mamba3_blend_weight" in advanced_settings:
                    self.mamba3_blend_weight_var.set(f"{float(advanced_settings.get('mamba3_blend_weight', 0.30) or 0.30):.2f}")
                self.next_gen_strict_risk_var.set(bool(advanced_settings.get("use_strict_risk_layer", self.next_gen_strict_risk_var.get())))

                self._apply_layer_toggles_from_model_record(record)
                self._sync_layer_toggles_to_config()
                self._sync_session_settings_to_config()
                self._refresh_preset_summary()
                self._refresh_symbol_model_status()
                self._refresh_training_summary()
                self._refresh_trained_models_catalog()
                self._persist_session_settings(show_message=False)

                self.status_var.set(
                    f"Applied trained model: {symbol} {timeframe} | family={stack_family} | scenario={scenario_key}"
                )
                self._append_log(
                    f"Applied trained model to controls: symbol={symbol} timeframe={timeframe} family={stack_family} scenario={scenario_key}"
                )
                self._append_training_log(
                    f"Applied trained model preset: {symbol} {timeframe} | family={stack_family} | status={record.get('summary_status', '-')}"
                )
            except Exception as _exc:
                import traceback as _tb
                _diag_logger.error(f"DIAG: _use_selected_trained_model failed: {_exc}\n{_tb.format_exc()}")
                messagebox.showerror("DIAG", f"Помилка: {_exc}")
    def _refresh_trained_models_catalog_if_visible(self, *, refresh_top: bool = True) -> None:
        """Refresh the heavy model catalog only when its tab is already visible/built."""
        if "Training" not in getattr(self, "_built_main_tabs", set()):
            self._lazy_tab_refresh_done.discard("Training")
            return
        if self.main_notebook is not None:
            try:
                current_tab_id = self.main_notebook.select()
                current_name = str(self.main_notebook.tab(current_tab_id, "text") or "")
                if self._canonical_main_tab_name(current_name) != "Training":
                    self._lazy_tab_refresh_done.discard("Training")
                    return
            except tk.TclError:
                return
        self._refresh_trained_models_catalog(refresh_top=refresh_top)
