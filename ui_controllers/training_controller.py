from __future__ import annotations

import sys
import threading
import traceback
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from stack_aliases import canonical_stack_family, display_stack_family_name, is_advanced_stack_family

from .training_catalog_controller import TrainingCatalogController
from .training_monitor_controller import TrainingMonitorController
from .training_queue_controller import TrainingQueueController
from .training_recovery_controller import TrainingRecoveryController
from .training_top_models_controller import TrainingTopModelsController


class TrainingController:
    """Training monitor, recovery/resume, and trained-model catalog UI actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)
        object.__setattr__(self, "training_monitor_controller", TrainingMonitorController(gui))
        object.__setattr__(self, "training_recovery_controller", TrainingRecoveryController(gui))
        object.__setattr__(self, "training_catalog_controller", TrainingCatalogController(gui))
        object.__setattr__(self, "training_queue_controller", TrainingQueueController(gui))
        object.__setattr__(self, "training_top_models_controller", TrainingTopModelsController(gui))

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _night_layer_options(self, *args, **kwargs):
        return self.training_queue_controller._night_layer_options(*args, **kwargs)
    def _night_training_batches(self, *args, **kwargs):
        return self.training_queue_controller._night_training_batches(*args, **kwargs)
    def _night_training_batch_labels(self, *args, **kwargs):
        return self.training_queue_controller._night_training_batch_labels(*args, **kwargs)
    def _available_night_batch_rows(self, *args, **kwargs):
        return self.training_queue_controller._available_night_batch_rows(*args, **kwargs)
    def _refresh_night_queue_global_summary(self, *args, **kwargs):
        return self.training_queue_controller._refresh_night_queue_global_summary(*args, **kwargs)
    def _initialize_night_trainer_vars(self, *args, **kwargs):
        return self.training_queue_controller._initialize_night_trainer_vars(*args, **kwargs)
    def _on_night_queue_setting_change(self, *args, **kwargs):
        return self.training_queue_controller._on_night_queue_setting_change(*args, **kwargs)
    def _build_night_trainer_panel(self, *args, **kwargs):
        return self.training_queue_controller._build_night_trainer_panel(*args, **kwargs)
    def _apply_train_stack_result(self, payload: dict[str, object]) -> None:
        operation = str(payload.get("operation", "") or "")
        is_repair = operation == "repair_failed_components"
        is_auto_recovery = operation == "auto_recover_training"
        symbol = str(payload.get("symbol", ""))
        timeframe = str(payload.get("timeframe", ""))
        stack_family = str(payload.get("stack_family", self.config.stack_family))
        bars = int(payload.get("bars", self.config.history_bars))
        start_date = str(payload.get("start_date", ""))
        end_date = str(payload.get("end_date", ""))
        source_manifest_path = str(payload.get("source_manifest_path", ""))
        summary = dict(payload.get("summary", {}))
        if source_manifest_path:
            self._last_training_resume_manifest_path = source_manifest_path
        components = list(summary.get("components", []))
        status_file = str(summary.get("status_file", ""))
        deep_component = next((component for component in components if str(component.get("component", "")) == "deep_director_stack"), {})
        deep_summary = self._component_status_summary(deep_component)

        is_resume = operation == "resume_training"
        summary_status = str(summary.get("status", "") or "").strip().lower()
        promotion_status = str(summary.get("promotion_status", "") or "").strip().lower()
        is_stopped = summary_status == "stopped"
        is_not_promoted = (
            not is_stopped
            and not is_repair
            and promotion_status in {"not_promoted", "quality_gate_blocked"}
        )
        if not is_not_promoted and not is_stopped and not is_repair and not is_auto_recovery and not is_resume:
            is_not_promoted = bool(summary_status and summary_status != "trained")
        mode_label = "Auto Recovery" if is_auto_recovery else ("Resume Training" if is_resume else ("Repair Stack" if is_repair else "Train Stack"))
        default_status_message = "Model-stack repair finished" if is_repair else "Model stack training finished"
        if is_auto_recovery:
            default_status_message = "Model-stack auto-recovery finished"
        if is_resume:
            default_status_message = "Model-stack resume finished"
        self.mode_var.set(mode_label)
        if is_stopped:
            signal_state = "stopped"
        elif is_not_promoted:
            signal_state = "not promoted"
        elif is_repair:
            signal_state = "repaired"
        elif is_auto_recovery:
            signal_state = "auto-recovered"
        elif is_resume:
            signal_state = "resumed"
        else:
            signal_state = "trained"
        self.signal_var.set(f"{symbol}: {stack_family} stack {signal_state}")
        self.status_var.set(str(summary.get("message", default_status_message)))
        self.training_status_var.set(
            (
                f"Candidate not promoted: {summary.get('message', default_status_message)} | active model preserved | deep={deep_summary}"
                if is_not_promoted
                else f"{summary.get('message', default_status_message)} | deep={deep_summary}"
            )
        )
        stage_label = "stopped" if is_stopped else ("not promoted" if is_not_promoted else "finished")
        self.training_monitor_stage_var.set(f"Stage: {stage_label} | {summary.get('status', '-')}")
        self.training_monitor_component_var.set("Component: all")
        self.training_monitor_epoch_var.set("Epoch: stopped" if is_stopped else ("Epoch: not promoted" if is_not_promoted else "Epoch: complete"))
        self.training_monitor_detail_var.set(f"Details: report={summary.get('report_path', '-')}")
        self.training_monitor_eta_var.set("ETA: stopped" if is_stopped else ("ETA: review needed" if is_not_promoted else "ETA: done"))
        if is_stopped:
            self._finalize_training_monitor_stage_rows("stopped")
        else:
            self._finalize_training_monitor_stage_rows("done" if summary_status == "trained" else "warning")
        if self.training_monitor_progress_bar is not None:
            self.training_monitor_progress_bar["value"] = 100 if not is_stopped else max(float(self.training_monitor_progress_bar["value"] or 0), 0)
        if self.training_epoch_progress_bar is not None:
            self.training_epoch_progress_bar["value"] = 100 if not is_stopped else max(float(self.training_epoch_progress_bar["value"] or 0), 0)
        self.training_last_report_var.set(f"Last report: {summary.get('report_path', '-')}")
        self.training_last_status_file_var.set(f"Status file: {status_file or '-'}")

        self._append_log(
            f"{'Auto-recovery' if is_auto_recovery else ('Repair' if is_repair else 'Train')}-stack finished for {symbol} {timeframe} | training_period={start_date or '-'}..{end_date or '-'} | "
            f"bars={bars} | source_manifest={source_manifest_path}"
        )
        self._append_training_log(
            f"Finished dedicated stack {'auto-recovery' if is_auto_recovery else ('repair' if is_repair else 'training')}: {symbol} {timeframe} | "
            f"status={summary.get('status', '-')} | promotion={promotion_status or '-'} | report={summary.get('report_path', '-')}"
        )
        for component in components:
            runtime_info = dict(component.get("metrics", {}) or {}).get("runtime_info", {})
            runtime_suffix = ""
            if runtime_info:
                runtime_suffix = (
                    f" | runtime={runtime_info.get('resolved_device', '-')}"
                    f" | amp={runtime_info.get('amp_enabled', False)}"
                    f" | note={runtime_info.get('reason', '')}"
                )
            self._append_log(
                f"  - {component.get('component')}: {component.get('status')} | "
                f"{component.get('message')} | artifact={component.get('artifact_path', '')}{runtime_suffix}"
            )
            self._append_training_log(
                f"  - {component.get('component')}: {component.get('status')} | {component.get('message')}{runtime_suffix}"
            )

        compact_lines = [
            (
                f"{component.get('component')}: {component.get('status')}"
                + (
                    f" ({dict(component.get('metrics', {}) or {}).get('runtime_info', {}).get('resolved_device', '-')})"
                    if dict(component.get("metrics", {}) or {}).get("runtime_info")
                    else ""
                )
            )
            for component in components
        ]
        if len(compact_lines) > 6:
            compact_lines = compact_lines[:6] + ["..."]
        active_models = ", ".join(self._active_training_component_labels())
        device_label = self.training_device_var.get().strip() or "auto"
        history_values = (
            self._next_training_run_id(),
            self._session_timestamp(),
            symbol,
            timeframe,
            str(summary.get("status", "-")),
            device_label,
            active_models,
            self.training_epochs_var.get().strip() or "-",
            self.training_batch_var.get().strip() or "-",
            str(summary.get("report_path", "-")),
        )
        self.training_tree.insert("", tk.END, values=history_values)
        dialog_title = "Resume training" if is_resume else ("Repair failed components" if is_repair else ("Training candidate not promoted" if is_not_promoted else "Train model stack"))
        dialog_body = (
            (
                "Training stopped safely. You can press Resume / continue in Training Monitor.\n\n"
                if is_stopped
                else (
                    "Training finished, but the candidate was not promoted. The previous active model remains selected.\n\n"
                    if is_not_promoted
                    else ("Model-stack resume finished.\n\n" if is_resume else ("Model-stack repair finished.\n\n" if is_repair else "Model-stack training finished.\n\n"))
                )
            )
            + f"Symbol: {symbol}\n"
            + f"Timeframe: {timeframe}\n"
            + f"Stack family: {stack_family}\n"
            + f"Status: {summary.get('status', '-')}\n"
            + f"Promotion: {promotion_status or '-'}\n"
            + f"Deep director: {deep_summary}\n"
            + f"Report: {summary.get('report_path', '-')}\n\n"
            + "\n".join(compact_lines)
        )
        is_auto_trainer_context = self.running_mode == "night_train" or bool(
            summary.get("night_trainer_shared_source_manifest_path")
        )
        if is_auto_trainer_context:
            # Auto Trainer must continue to the next queued model without waiting for an OK button.
            self._append_training_log(f"Auto Trainer step result (popup skipped):\n{dialog_body}")
            self.night_queue_status_var.set(
                f"Auto Trainer step finished: {symbol} {timeframe} | status={summary.get('status', '-')}"
            )
        elif is_not_promoted:
            messagebox.showwarning(dialog_title, dialog_body)
        else:
            messagebox.showinfo(dialog_title, dialog_body)
        self._refresh_trained_models_catalog_if_visible()
        self._refresh_symbol_model_status()
        self._schedule_leaderboard_refresh(silent=True)
        self._refresh_health_snapshot()

    def _open_training_monitor_window(self) -> None:
        return self.training_monitor_controller._open_training_monitor_window()
    def _raise_training_monitor_window(self) -> None:
        return self.training_monitor_controller._raise_training_monitor_window()
    def _auto_open_training_monitor_for_active_training(self, *, reason: str = "") -> None:
            mode = str(self.running_mode or "")
            if mode not in {"train_stack", "repair_stack", "night_train", "local_job_queue", "local_job_queue_loop"}:
                return
            job_marker = str(self.current_job_id or mode or reason or "training")
            if self._training_monitor_auto_job_id == job_marker:
                return
            self._training_monitor_auto_job_id = job_marker
            try:
                self._open_training_monitor_window()
                if reason:
                    self._append_training_monitor_log(f"[monitor] Auto-opened Training Monitor: {reason}")
            except Exception as exc:
                try:
                    self._append_log(f"Training Monitor auto-open skipped: {exc}")
                except Exception:
                    pass

    def _close_training_monitor_window(self) -> None:
        return self.training_monitor_controller._close_training_monitor_window()
    def _reset_training_monitor_state(self, *, symbol: str, timeframe: str) -> None:
        return self.training_monitor_controller._reset_training_monitor_state(symbol=symbol, timeframe=timeframe)
    def _latest_training_source_manifest_path(self, symbol: str | None = None, timeframe: str | None = None) -> str:
        return self.training_recovery_controller._latest_training_source_manifest_path(symbol=symbol, timeframe=timeframe)
    def _resolved_training_resume_manifest_path(self) -> str:
        return self.training_recovery_controller._resolved_training_resume_manifest_path()
    def _copy_last_training_manifest_path(self, *args, **kwargs):
        return self.training_queue_controller._copy_last_training_manifest_path(*args, **kwargs)
    def _queue_resume_training_job(self) -> str | None:
        return self.training_recovery_controller._queue_resume_training_job()
    def _queue_and_run_resume_training_job(self) -> None:
        return self.training_recovery_controller._queue_and_run_resume_training_job()
    def _maybe_auto_recover_training_after_crash(self) -> None:
        return self.training_recovery_controller._maybe_auto_recover_training_after_crash()
    def _stop_training_forcefully(self) -> None:
            if self.running_mode not in {"train_stack", "repair_stack", "night_train", "local_job_queue", "local_job_queue_loop"}:
                self._append_training_monitor_log("[stop] No active training job is running.")
                return
            if self.running_mode in {"night_train", "local_job_queue", "local_job_queue_loop"}:
                self.night_queue_stop_after_current.set()
            self.training_stop_event.set()
            self.status_var.set("Stopping training...")
            self.training_status_var.set("Stop requested. Current component will stop at the next safe checkpoint.")
            self.training_monitor_stage_var.set("Stage: stop requested")
            self.training_monitor_eta_var.set("ETA: stopping...")
            self._append_log("Stop requested for model-stack training")
            self._append_training_log(
                "Stop requested: training will stop at the next safe checkpoint. Use Resume / continue after it stops."
            )
            if self._is_mamba2_ssd_runtime_context():
                self._append_training_monitor_log(
                    "[stop] If WSL Mamba-2 sidecar is currently training, the bridge may finish the active request before stopping. Resume will fine-tune from the last saved artifact."
                )

    def _resume_training_from_last_checkpoint(self) -> None:
        return self.training_recovery_controller._resume_training_from_last_checkpoint()
    def _append_training_monitor_log(self, message: str) -> None:
        return self.training_monitor_controller._append_training_monitor_log(message)
    def _training_status_tag(self, status: str) -> str:
            normalized = status.strip().lower()
            if normalized in {"running", "started", "active", "in_progress", "progress"}:
                return "status_running"
            if normalized in {"done", "completed", "success", "finished"}:
                return "status_done"
            if normalized in {"warning", "skipped", "partial", "stopped", "cancelled", "canceled"}:
                return "status_warning"
            if normalized in {"error", "failed"}:
                return "status_error"
            return "status_idle"

    def _finalize_training_monitor_stage_rows(self, final_status: str = "done") -> None:
        return self.training_monitor_controller._finalize_training_monitor_stage_rows(final_status=final_status)
    def _format_eta_seconds(self, *args, **kwargs):
        return self.training_queue_controller._format_eta_seconds(*args, **kwargs)
    def _update_training_eta(self, percent: float, status: str) -> None:
        return self.training_monitor_controller._update_training_eta(percent, status)
    def _apply_training_stage_event(self, payload: dict[str, object]) -> None:
        return self.training_monitor_controller._apply_training_stage_event(payload)
    def _show_training_data_snapshot_ready(self, manifest_path: str, *, percent: float) -> None:
        return self.training_monitor_controller._show_training_data_snapshot_ready(manifest_path, percent=percent)
    def _apply_training_epoch_event(self, payload: dict[str, object]) -> None:
        return self.training_monitor_controller._apply_training_epoch_event(payload)
    def _configure_trained_models_tree_sorting(self, *args, **kwargs):
        return self.training_catalog_controller._configure_trained_models_tree_sorting(*args, **kwargs)
    def _trained_models_heading_text(self, column: str) -> str:
            label = self._tree_heading_label(column)
            if column != self.trained_models_sort_column:
                return label
            arrow = "↓" if self.trained_models_sort_descending else "↑"
            return f"{label} {arrow}"

    def _trained_models_sort_key(self, *args, **kwargs):
        return self.training_catalog_controller._trained_models_sort_key(*args, **kwargs)
    def _sort_trained_models_tree_by(self, *args, **kwargs):
        return self.training_catalog_controller._sort_trained_models_tree_by(*args, **kwargs)
    def _apply_trained_models_tree_sort(self, *args, **kwargs):
        return self.training_catalog_controller._apply_trained_models_tree_sort(*args, **kwargs)
    def _validated_training_dates(self) -> tuple[str, str] | None:
            start_date = self.training_start_date_var.get().strip()
            end_date = self.training_end_date_var.get().strip()
            if bool(start_date) != bool(end_date):
                messagebox.showerror("Training settings", "Fill both training start date and training end date, or leave both empty.")
                return None
            if start_date and end_date:
                try:
                    start_value = date.fromisoformat(start_date)
                    end_value = date.fromisoformat(end_date)
                except ValueError:
                    messagebox.showerror("Training settings", "Training dates must use YYYY-MM-DD format.")
                    return None
                if end_value < start_value:
                    messagebox.showerror("Training settings", "Training end date must be on or after training start date.")
                    return None
            return start_date, end_date

    def _selected_symbols(self) -> list[str]:
            symbols = self._selected_symbols_from_tree()
            return symbols or list(self.config.symbols)

    def _trained_model_record_from_item(self, item_id: str) -> dict[str, object] | None:
            return self.trained_model_records.get(item_id)

    def _selected_trained_model_record(self, *args, **kwargs):
        return self.training_catalog_controller._selected_trained_model_record(*args, **kwargs)
    def _load_full_trained_model_status(self, *args, **kwargs):
        return self.training_catalog_controller._load_full_trained_model_status(*args, **kwargs)
    def _format_trained_model_details(self, *args, **kwargs):
        return self.training_catalog_controller._format_trained_model_details(*args, **kwargs)
    def _set_trained_model_details_text(self, *args, **kwargs):
        return self.training_catalog_controller._set_trained_model_details_text(*args, **kwargs)
    def _schedule_trained_model_details_update(self, *args, **kwargs):
        return self.training_catalog_controller._schedule_trained_model_details_update(*args, **kwargs)
    def _apply_trained_model_details_result(self, *args, **kwargs):
        return self.training_catalog_controller._apply_trained_model_details_result(*args, **kwargs)
    def _apply_trained_model_details_error(self, *args, **kwargs):
        return self.training_catalog_controller._apply_trained_model_details_error(*args, **kwargs)
    def _suggest_scenario_for_model(self, *args, **kwargs):
        return self.training_queue_controller._suggest_scenario_for_model(*args, **kwargs)
    def _apply_layer_toggles_from_model_record(self, *args, **kwargs):
        return self.training_queue_controller._apply_layer_toggles_from_model_record(*args, **kwargs)
    def _refresh_trained_models_catalog(self, *args, **kwargs):
        return self.training_catalog_controller._refresh_trained_models_catalog(*args, **kwargs)
    def _apply_trained_models_catalog_records(self, *args, **kwargs):
        return self.training_catalog_controller._apply_trained_models_catalog_records(*args, **kwargs)
    def _handle_trained_models_error(self, *args, **kwargs):
        return self.training_catalog_controller._handle_trained_models_error(*args, **kwargs)
    def _current_trained_model_identity(self, *args, **kwargs):
        return self.training_catalog_controller._current_trained_model_identity(*args, **kwargs)
    def _is_current_trained_model_record(self, record: dict[str, object], identity: dict[str, str]) -> bool:
            if not identity:
                return False
            if str(record.get("symbol", "") or "").strip().upper() != identity.get("symbol", ""):
                return False
            if str(record.get("timeframe", "") or "").strip().upper() != identity.get("timeframe", ""):
                return False
            if canonical_stack_family(record.get("stack_family", "") or "") != identity.get("stack_family", ""):
                return False

            record_status_file = str(record.get("status_file", "") or "").strip().lower()
            record_version_ref = str(record.get("activated_from_version", "") or "").strip().lower()
            record_version_id = str(record.get("model_version_id", "") or "").strip().lower()
            identity_status_file = identity.get("status_file", "")
            identity_version_ref = identity.get("activated_from_version", "")
            identity_version_id = identity.get("model_version_id", "")
            if record_status_file and record_status_file in {identity_status_file, identity_version_ref}:
                return True
            if record_version_ref and record_version_ref in {identity_status_file, identity_version_ref}:
                return True
            if record_version_id and identity_version_id and record_version_id == identity_version_id:
                return True

            record_trained_at = str(record.get("trained_at", "") or "").strip()
            return bool(record_trained_at and record_trained_at == identity.get("trained_at", ""))

    def _current_trained_model_tree_item_id(self, *args, **kwargs):
        return self.training_catalog_controller._current_trained_model_tree_item_id(*args, **kwargs)
    def _is_current_top_model_candidate(self, *args, **kwargs):
        return self.training_top_models_controller._is_current_top_model_candidate(*args, **kwargs)
    def _retag_current_top_model_row(self, *args, **kwargs):
        return self.training_top_models_controller._retag_current_top_model_row(*args, **kwargs)
    def _retag_current_trained_model_row(self, *args, **kwargs):
        return self.training_catalog_controller._retag_current_trained_model_row(*args, **kwargs)
    def _focus_trained_model_record(self, *args, **kwargs):
        return self.training_catalog_controller._focus_trained_model_record(*args, **kwargs)
    def _on_trained_model_tree_select(self, *args, **kwargs):
        return self.training_catalog_controller._on_trained_model_tree_select(*args, **kwargs)
    def _open_selected_trained_model_report(self, *args, **kwargs):
        return self.training_catalog_controller._open_selected_trained_model_report(*args, **kwargs)
    def _open_selected_trained_model_status(self, *args, **kwargs):
        return self.training_catalog_controller._open_selected_trained_model_status(*args, **kwargs)
    def _show_selected_trained_model_details(self, *args, **kwargs):
        return self.training_catalog_controller._show_selected_trained_model_details(*args, **kwargs)
    def _manifest_path_from_trained_model_status(self, *args, **kwargs):
        return self.training_catalog_controller._manifest_path_from_trained_model_status(*args, **kwargs)
    def _model_status_needs_resume_or_repair(self, *args, **kwargs):
        return self.training_catalog_controller._model_status_needs_resume_or_repair(*args, **kwargs)
    def _prepare_trained_model_record_for_training(self, *args, **kwargs):
        return self.training_queue_controller._prepare_trained_model_record_for_training(*args, **kwargs)
    def _resume_or_repair_selected_trained_model(self, *args, **kwargs):
        return self.training_catalog_controller._resume_or_repair_selected_trained_model(*args, **kwargs)
    def _delete_selected_model_version(self) -> None:
            record = self._selected_trained_model_record()
            if record is None:
                messagebox.showwarning("Trained Models", "Select one trained model first.")
                return
            if not bool(record.get("is_model_version", False)):
                messagebox.showwarning("Trained Models", "Only archived model versions can be deleted. Active model stacks are protected.")
                return
            symbol = str(record.get("symbol", "-") or "-")
            timeframe = str(record.get("timeframe", "-") or "-")
            family = canonical_stack_family(record.get("stack_family", "-") or "-")
            version_id = str(record.get("model_version_id", "") or Path(str(record.get("status_file", ""))).parent.name)
            if not messagebox.askyesno(
                "Delete Model Version",
                "Delete this archived model version?\n\n"
                f"{symbol} {timeframe} [{family}]\n"
                f"Version: {version_id}\n\n"
                "This removes its version folder from models/versions. The active model copy is not deleted.",
            ):
                return
            try:
                result = self.app.delete_model_stack_version(str(record.get("status_file", "") or ""))
            except Exception as exc:
                messagebox.showerror("Delete Model Version", f"Cannot delete selected version:\n{exc}")
                self._append_log(f"Delete model version failed: {exc}")
                return
            self._append_log(
                f"Deleted model version | {result.get('symbol', symbol)} {result.get('timeframe', timeframe)} "
                f"[{result.get('stack_family', family)}] | version={result.get('model_version_id', version_id)}"
            )
            self.trained_models_status_var.set(f"Deleted model version: {version_id}")
            self._refresh_trained_models_catalog()

    def _export_selected_trained_model_bundle(self, *args, **kwargs):
        return self.training_catalog_controller._export_selected_trained_model_bundle(*args, **kwargs)
    def _import_model_bundle(self) -> None:
            initial_dir = (Path.cwd() / "exports" / "model_bundles").resolve()
            if not initial_dir.exists():
                initial_dir = Path.cwd().resolve()
            bundle_path = filedialog.askopenfilename(
                parent=self.root,
                title="Import model bundle",
                initialdir=str(initial_dir),
                filetypes=[("Model bundle", "*.zip"), ("All files", "*.*")],
            )
            if not bundle_path:
                return
            try:
                summary = self.app.import_model_stack_bundle(bundle_path)
            except Exception as exc:
                messagebox.showerror("Model Import", f"Cannot import model bundle:\n{exc}")
                self._append_log(f"Model import failed | bundle={bundle_path} | error={exc}")
                return

            symbol = str(summary.get("symbol", "") or "").strip()
            timeframe = str(summary.get("timeframe", "") or "").strip().upper()
            stack_family = canonical_stack_family(summary.get("stack_family", "") or "")
            status_file = str(summary.get("status_file", "") or "").strip()
            imported_count = int(summary.get("imported_count", 0) or 0)
            self._refresh_trained_models_catalog()
            imported_record = self._focus_trained_model_record(
                symbol=symbol,
                timeframe=timeframe,
                stack_family=stack_family,
                status_file=status_file,
            )
            if symbol and timeframe and stack_family:
                self._apply_symbol_stack_selection(
                    symbol=symbol,
                    stack_family=stack_family,
                    timeframe=timeframe,
                    source="Imported Model Bundle",
                )
            if imported_record is not None:
                self._use_selected_trained_model()
            self.trained_models_status_var.set(
                f"Trained models: imported {symbol or '-'} {timeframe or '-'} [{stack_family or '-'}] | ready for Backtest / Live"
            )
            self.trained_model_selection_var.set(
                f"Imported model ready: {symbol or '-'} {timeframe or '-'} | family={stack_family or '-'} | "
                f"files={imported_count} | status={status_file or '-'}"
            )
            self._append_log(
                f"Model bundle imported | symbol={symbol or '-'} | tf={timeframe or '-'} | family={stack_family or '-'} | bundle={bundle_path}"
            )
            messagebox.showinfo(
                "Model Import",
                "Model bundle imported and applied.\n\n"
                f"Symbol: {symbol or '-'}\n"
                f"Timeframe: {timeframe or '-'}\n"
                f"Family: {stack_family or '-'}\n"
                f"Imported files: {imported_count}\n\n"
                "The model is now selected and ready for Backtest / Live.",
            )

    def _use_selected_trained_model(self, *args, **kwargs):
        return self.training_catalog_controller._use_selected_trained_model(*args, **kwargs)
    def _train_model_stack(self) -> None:
        self._sync_layer_toggles_to_config()
        symbols = self._selected_symbols()
        if len(symbols) != 1:
            messagebox.showwarning("Train model stack", "For model-stack training select exactly one symbol.")
            return
        settings = self._validated_settings()
        training_dates = self._validated_training_dates()
        if settings is None or training_dates is None or self._is_worker_busy():
            return
        self._persist_session_settings(show_message=False)
        self._auto_prepare_selected_sequence_runtime("training")

        bars = int(settings["bars"])
        symbol = symbols[0]
        training_start_date, training_end_date = training_dates
        self.training_stop_event = threading.Event()

        def job() -> None:
            try:
                self.app.train_model_stack(
                    symbol=symbol,
                    timeframe=self.timeframe_var.get(),
                    bars=bars,
                    start_date=training_start_date,
                    end_date=training_end_date,
                    progress_callback=self.event_queue.put,
                    stop_event=self.training_stop_event,
                    resume=False,
                )
            except InterruptedError as exc:
                self.event_queue.put(
                    {
                        "type": "train_stack_result",
                        "symbol": symbol,
                        "timeframe": self.timeframe_var.get(),
                        "stack_family": self.config.stack_family,
                        "bars": bars,
                        "start_date": training_start_date or "",
                        "end_date": training_end_date or "",
                        "source_manifest_path": self._last_training_resume_manifest_path,
                        "summary": {
                            "status": "stopped",
                            "message": str(exc),
                            "source_manifest_path": self._last_training_resume_manifest_path,
                            "components": [],
                        },
                    }
                )
            except Exception as exc:
                self._append_log(f"Model-stack training failed: {exc}\n{traceback.format_exc()}")
                self.event_queue.put({"type": "error", "message": f"Model-stack training failed: {exc}"})
            finally:
                self.event_queue.put({"type": "job_done", "mode": "train_stack"})

        if not self._launch_worker(job, mode="train_stack"):
            return
        self.mode_var.set("Train Stack")
        self.status_var.set(f"Model-stack training started for {symbol}")
        self.training_status_var.set(f"Dedicated stack training started for {symbol} {self.timeframe_var.get()}")
        self._open_training_monitor_window()
        self._reset_training_monitor_state(symbol=symbol, timeframe=self.timeframe_var.get())
        self._append_log(
            f"Train-stack queued for {symbol} | tf={self.timeframe_var.get()} | "
            f"bars={bars} | training_period={training_start_date or '-'}..{training_end_date or '-'} | "
            f"family={self.stack_family_var.get().strip() or self.config.stack_family} | "
            f"router={self.next_gen_router_var.get().strip() or self.config.next_gen_router_mode} | "
            f"quality={self._selected_training_quality_preset()} | "
            f"clean_retrain={bool(getattr(self, 'clean_retrain_var', tk.BooleanVar(value=False)).get())} | "
            f"preset={self.layer_preset_var.get().strip() or self.config.selected_layer_preset} | "
            f"layers={', '.join(self.config.layer_toggles.active_layers()) or 'none'}"
        )
        self._append_training_log(
            f"Queued training for dedicated symbol stack: {symbol} {self.timeframe_var.get()} | "
            f"period={training_start_date or '-'}..{training_end_date or '-'} | "
            f"family={self.stack_family_var.get().strip() or self.config.stack_family} | "
            f"router={self.next_gen_router_var.get().strip() or self.config.next_gen_router_mode} | "
            f"quality={self._selected_training_quality_preset()} | "
            f"clean_retrain={bool(getattr(self, 'clean_retrain_var', tk.BooleanVar(value=False)).get())} | "
            f"epochs={self.training_epochs_var.get()} | batch={self.training_batch_var.get()} | "
            f"device={self.training_device_var.get()} | amp={self.training_amp_var.get()}"
        )

    def _collect_night_training_queue(self, *args, **kwargs):
        return self.training_queue_controller._collect_night_training_queue(*args, **kwargs)
    def _reset_night_queue_tree(self, *args, **kwargs):
        return self.training_queue_controller._reset_night_queue_tree(*args, **kwargs)
    def _apply_night_queue_status(self, *args, **kwargs):
        return self.training_queue_controller._apply_night_queue_status(*args, **kwargs)
    def _set_config_layer_enabled(self, *args, **kwargs):
        return self.training_queue_controller._set_config_layer_enabled(*args, **kwargs)
    def _apply_night_training_layers(self, *args, **kwargs):
        return self.training_queue_controller._apply_night_training_layers(*args, **kwargs)
    def _apply_auto_trainer_safe_runtime(self, *args, **kwargs):
        return self.training_queue_controller._apply_auto_trainer_safe_runtime(*args, **kwargs)
    def _apply_layer_additions_to_config(self, *args, **kwargs):
        return self.training_queue_controller._apply_layer_additions_to_config(*args, **kwargs)
    def _write_auto_trainer_step_config(self, *args, **kwargs):
        return self.training_queue_controller._write_auto_trainer_step_config(*args, **kwargs)
    def _prepare_auto_trainer_queue_items(self, *args, **kwargs):
        return self.training_queue_controller._prepare_auto_trainer_queue_items(*args, **kwargs)
    def _queue_night_training_steps(self, *args, **kwargs):
        return self.training_queue_controller._queue_night_training_steps(*args, **kwargs)
    def _night_queue_mamba2_context(self, *args, **kwargs):
        return self.training_queue_controller._night_queue_mamba2_context(*args, **kwargs)
    def _prepare_mamba2_bridge_for_night_worker(self, *args, **kwargs):
        return self.training_queue_controller._prepare_mamba2_bridge_for_night_worker(*args, **kwargs)
    def _finalize_night_manifest_training_summary(self, *args, **kwargs):
        return self.training_queue_controller._finalize_night_manifest_training_summary(*args, **kwargs)
    def _latest_auto_trainer_source_manifest_path(self, *args, **kwargs):
        return self.training_queue_controller._latest_auto_trainer_source_manifest_path(*args, **kwargs)
    def _completed_auto_trainer_scenarios(self, *args, **kwargs):
        return self.training_queue_controller._completed_auto_trainer_scenarios(*args, **kwargs)
    def _resume_failed_night_training_queue(self, *args, **kwargs):
        return self.training_queue_controller._resume_failed_night_training_queue(*args, **kwargs)
    def _release_auto_trainer_memory(self, *args, **kwargs):
        return self.training_queue_controller._release_auto_trainer_memory(*args, **kwargs)
    def _start_night_training_queue(self, *args, **kwargs):
        return self.training_queue_controller._start_night_training_queue(*args, **kwargs)
    def _stop_night_queue_after_current(self, *args, **kwargs):
        return self.training_queue_controller._stop_night_queue_after_current(*args, **kwargs)
    def _force_stop_night_training(self, *args, **kwargs):
        return self.training_queue_controller._force_stop_night_training(*args, **kwargs)
    def _repair_failed_components(self, *args, **kwargs):
        return self.training_queue_controller._repair_failed_components(*args, **kwargs)
    def _schedule_top_models_refresh(self, *args, **kwargs):
        return self.training_top_models_controller._schedule_top_models_refresh(*args, **kwargs)
    def _run_scheduled_top_models_refresh(self, *args, **kwargs):
        return self.training_top_models_controller._run_scheduled_top_models_refresh(*args, **kwargs)
    def _top_models_source_signature(self, *args, **kwargs):
        return self.training_top_models_controller._top_models_source_signature(*args, **kwargs)
    def _configure_top_models_tree_sorting(self, *args, **kwargs):
        return self.training_top_models_controller._configure_top_models_tree_sorting(*args, **kwargs)
    def _top_models_heading_text(self, *args, **kwargs):
        return self.training_top_models_controller._top_models_heading_text(*args, **kwargs)
    def _top_models_sort_key(self, *args, **kwargs):
        return self.training_top_models_controller._top_models_sort_key(*args, **kwargs)
    def _sort_top_models_tree_by(self, *args, **kwargs):
        return self.training_top_models_controller._sort_top_models_tree_by(*args, **kwargs)
    def _top_model_static_verdict(self, *args, **kwargs):
        return self.training_top_models_controller._top_model_static_verdict(*args, **kwargs)
    def _top_model_candidate_details(self, *args, **kwargs):
        return self.training_top_models_controller._top_model_candidate_details(*args, **kwargs)
    def _top_model_scenario_label(self, *args, **kwargs):
        return self.training_top_models_controller._top_model_scenario_label(*args, **kwargs)
    def _top_model_risk_label(self, *args, **kwargs):
        return self.training_top_models_controller._top_model_risk_label(*args, **kwargs)
    def _rank_top_trained_models(self, *args, **kwargs):
        return self.training_top_models_controller._rank_top_trained_models(*args, **kwargs)
    def _refresh_top_models_panel(self, *args, **kwargs):
        return self.training_top_models_controller._refresh_top_models_panel(*args, **kwargs)
    def _apply_top_models_panel(self, *args, **kwargs):
        return self.training_top_models_controller._apply_top_models_panel(*args, **kwargs)
    def _handle_top_models_error(self, *args, **kwargs):
        return self.training_top_models_controller._handle_top_models_error(*args, **kwargs)
    def _selected_top_model_candidate(self, *args, **kwargs):
        return self.training_top_models_controller._selected_top_model_candidate(*args, **kwargs)
    def _on_top_model_tree_select(self, *args, **kwargs):
        return self.training_top_models_controller._on_top_model_tree_select(*args, **kwargs)
    def _show_selected_top_model_details(self, *args, **kwargs):
        return self.training_top_models_controller._show_selected_top_model_details(*args, **kwargs)
    def _use_selected_top_model(self, *args, **kwargs):
        return self.training_top_models_controller._use_selected_top_model(*args, **kwargs)
    def _model_display_id_from_sources(self, *args, **kwargs):
        return self.training_top_models_controller._model_display_id_from_sources(*args, **kwargs)
    def _refresh_trained_models_catalog_if_visible(self, *args, **kwargs):
        return self.training_catalog_controller._refresh_trained_models_catalog_if_visible(*args, **kwargs)
    def _component_status_summary(self, component: dict[str, object] | None) -> str:
        if not isinstance(component, dict) or not component:
            return "missing"
        status = str(component.get("status", "missing")).strip() or "missing"
        metrics = dict(component.get("metrics", {}) or {})
        runtime = dict(metrics.get("runtime_info", {}) or {})
        device = str(runtime.get("resolved_device", "") or "").strip()
        if runtime.get("fallback_trigger") == "cuda_runtime_error":
            summary = f"cpu-fallback@{device or 'cpu'}"
        elif status == "error":
            summary = "error"
        elif status == "trained":
            summary = f"trained@{device}" if device else "trained"
        elif status == "fallback":
            summary = f"fallback@{device}" if device else "fallback"
        else:
            summary = status
        message = str(component.get("message", "") or "").strip()
        if status == "error" and message:
            first_line = message.splitlines()[0].strip()
            if len(first_line) > 84:
                first_line = first_line[:81] + "..."
            summary = f"{summary} ({first_line})"
        return summary

    def _is_advanced_stack_family(self, stack_family: str) -> bool:
        return is_advanced_stack_family(stack_family)

    def _display_stack_family_name(self, stack_family: str) -> str:
        return display_stack_family_name(stack_family)

    def _play_training_finished_sound(self) -> None:
        try:
            if sys.platform.startswith("win"):
                import winsound

                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                self.root.after(300, lambda: winsound.MessageBeep(winsound.MB_OK))
                return
        except Exception:
            pass
        try:
            self.root.bell()
            self.root.after(300, self.root.bell)
        except Exception:
            pass