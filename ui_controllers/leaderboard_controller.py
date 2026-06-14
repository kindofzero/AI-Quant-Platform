from __future__ import annotations
from stack_aliases import canonical_stack_family

import json
import time
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any
import tkinter as tk

import pandas as pd

from performance_score import calculate_backtest_score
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
from ui_leaderboard_panel import build_leaderboard_panel
from ui_leaderboard_renderer import apply_leaderboard_payload
from ui_leaderboard_controller import (
    handle_leaderboard_error,
    load_leaderboard_payload_for_ui,
    refresh_leaderboard,
    run_scheduled_leaderboard_refresh,
    schedule_leaderboard_refresh,
)


class LeaderboardController:
    """Leaderboard panel, history, details, restore, and cleanup UI actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _build_leaderboard_panel(self, parent: ttk.Frame) -> None:
            build_leaderboard_panel(self, parent)

    def _configure_leaderboard_tree_sorting(self) -> None:
            if not hasattr(self, "leaderboard_tree"):
                return
            for column in self.leaderboard_tree["columns"]:
                self.leaderboard_tree.heading(
                    column,
                    text=self._leaderboard_heading_text(str(column)),
                    command=lambda col=str(column): self._sort_leaderboard_tree_by(col),
                )

    def _leaderboard_heading_text(self, column: str) -> str:
            label = self._tree_heading_label(column)
            if column != self.leaderboard_sort_column:
                return label
            arrow = "↓" if self.leaderboard_sort_descending else "↑"
            return f"{label} {arrow}"

    def _leaderboard_sort_key(self, column: str, value: object) -> object:
            text = str(value).strip()
            if column in LEADERBOARD_NUMERIC_SORT_COLUMNS:
                try:
                    return float(text)
                except (TypeError, ValueError):
                    return float("-inf")
            if column in LEADERBOARD_PERCENT_SORT_COLUMNS:
                try:
                    return float(text.replace("%", "")) / 100.0
                except (TypeError, ValueError):
                    return float("-inf")
            if column == "time":
                return text
            return text.lower()

    def _sort_leaderboard_tree_by(self, column: str) -> None:
            if not hasattr(self, "leaderboard_tree"):
                return
            if self.leaderboard_sort_column == column:
                self.leaderboard_sort_descending = not self.leaderboard_sort_descending
            else:
                self.leaderboard_sort_column = column
                self.leaderboard_sort_descending = column in LEADERBOARD_DEFAULT_DESC_COLUMNS

            columns = list(self.leaderboard_tree["columns"])
            column_index = columns.index(column)
            rows: list[tuple[object, str]] = []
            for item_id in self.leaderboard_tree.get_children(""):
                values = self.leaderboard_tree.item(item_id, "values")
                raw_value = values[column_index] if column_index < len(values) else ""
                rows.append((self._leaderboard_sort_key(column, raw_value), item_id))

            rows.sort(key=lambda item: item[0], reverse=self.leaderboard_sort_descending)
            for new_index, (_key, item_id) in enumerate(rows):
                self.leaderboard_tree.move(item_id, "", new_index)

            self._configure_leaderboard_tree_sorting()
            direction = "desc" if self.leaderboard_sort_descending else "asc"
            self.leaderboard_status_var.set(f"Leaderboard sorted by {column.replace('_', ' ')} ({direction})")

    def _format_leaderboard_best(self, title: str, rows: object) -> str:
            return format_leaderboard_best(title, rows)

    def _leaderboard_drawdown_fraction(self, value: object) -> float:
            return leaderboard_drawdown_fraction(value)

    def _leaderboard_drawdown_amount(self, row: dict[str, object], *, stats: dict[str, object] | None = None) -> float:
            return leaderboard_drawdown_amount(row, stats=stats)

    def _leaderboard_test_months(self, row: dict[str, object]) -> float:
            start_text = str(row.get("test_start_date", "") or "").strip()
            end_text = str(row.get("test_end_date", "") or "").strip()
            try:
                start = pd.to_datetime(start_text[:10], errors="raise")
                end = pd.to_datetime(end_text[:10], errors="raise")
                days = max((end - start).days, 1)
                return max(days / 30.4375, 1.0 / 30.4375)
            except (TypeError, ValueError):
                return 1.0

    def _leaderboard_monthly_return(self, row: dict[str, object]) -> float:
            deposit = self._leaderboard_float(row.get("initial_deposit"), default=500.0) or 500.0
            if deposit <= 0:
                deposit = 500.0
            net_pnl = self._leaderboard_float(row.get("net_pnl"))
            return (net_pnl / deposit) / max(self._leaderboard_test_months(row), 1.0 / 30.4375)

    def _leaderboard_monthly_profit_score(self, row: dict[str, object]) -> float:
            monthly_return = self._leaderboard_monthly_return(row)
            return min(max(monthly_return, 0.0), 3.0) / 3.0

    def _leaderboard_monthly_profit_label(self, row: dict[str, object]) -> str:
            monthly_return = self._leaderboard_monthly_return(row)
            deposit = self._leaderboard_float(row.get("initial_deposit"), default=500.0) or 500.0
            monthly_money = monthly_return * deposit
            return f"{monthly_money:.2f} / {monthly_return:.1%}"

    def _leaderboard_model_display_id(self, row: dict[str, object]) -> str:
            model_id = self._model_display_id_from_sources(row)
            if model_id != "-":
                return model_id
            manifest, parameters, notes, _artifacts, _stats = self._leaderboard_manifest_blocks(row)
            model_id = self._model_display_id_from_sources(row, manifest, parameters, notes)
            if model_id != "-":
                return model_id

            # Fallback for older rows created before Model Id was stored in manifests.
            symbol = self._leaderboard_text(row.get("symbol"), manifest.get("symbol")).upper()
            timeframe = self._leaderboard_text(row.get("timeframe"), manifest.get("timeframe")).upper()
            family = canonical_stack_family(self._leaderboard_text(row.get("stack_family"), parameters.get("stack_family"), notes.get("stack_family")))
            trained_at = self._leaderboard_text(row.get("train_end_date"), parameters.get("train_end_date"))
            # Do not scan the full model catalog from every leaderboard row.
            # The catalog refresh runs separately; repeated filesystem scans here
            # were the main source of freezes when opening Leaderboard/Models tabs.
            records = list(getattr(self, "trained_model_catalog", []) or [])
            for record in records:
                if symbol and str(record.get("symbol", "") or "").upper() != symbol:
                    continue
                if timeframe and str(record.get("timeframe", "") or "").upper() != timeframe:
                    continue
                if family and canonical_stack_family(record.get("stack_family", "") or "") != family:
                    continue
                if trained_at and str(record.get("training_end_date", "") or "") not in {"", trained_at}:
                    continue
                candidate = self._model_display_id_from_sources(record)
                if candidate != "-":
                    return candidate
            return "-"

    def _refresh_leaderboard(self, *, silent: bool = False) -> None:
            refresh_leaderboard(self, silent=silent)

    def _schedule_leaderboard_refresh(self, *, silent: bool = True, delay_ms: int | None = None) -> None:
            schedule_leaderboard_refresh(self, silent=silent, delay_ms=delay_ms)

    def _run_scheduled_leaderboard_refresh(self, *, silent: bool = True) -> None:
            run_scheduled_leaderboard_refresh(self, silent=silent)

    def _load_leaderboard_payload(self, filters: dict[str, object]) -> dict[str, object]:
            return load_leaderboard_payload_for_ui(self, filters)

    def _apply_leaderboard_payload(self, payload: dict[str, object]) -> None:
            apply_leaderboard_payload(self, payload)

    def _handle_leaderboard_error(self, message: str, *, silent: bool = False) -> None:
            handle_leaderboard_error(self, message, silent=silent)

    def _leaderboard_is_missing(self, value: object) -> bool:
            return leaderboard_is_missing(value)

    def _leaderboard_text(self, *values: object, default: str = "") -> str:
            return leaderboard_text(*values, default=default)

    def _leaderboard_float(self, *values: object, default: float = 0.0) -> float:
            return leaderboard_float(*values, default=default)

    def _update_hidden_zero_leaderboard_button(self) -> None:
            button = getattr(self, "hidden_zero_leaderboard_button", None)
            if button is None:
                return
            count = len(getattr(self, "hidden_zero_leaderboard_rows", []))
            button.configure(
                text=self._with_icon("⊘", f"Hidden 0% win-rate rows: {count}"),
                state="normal" if count else "disabled",
            )

    def _leaderboard_zero_filter_reason(self, row: dict[str, object]) -> str:
            return leaderboard_zero_filter_reason(row)

    def _leaderboard_percent_text(self, fraction: float) -> str:
            return f"{fraction * 100:.2f}"

    def _selected_leaderboard_payload(self) -> dict[str, object] | None:
            if not hasattr(self, "leaderboard_tree"):
                return None
            selection = self.leaderboard_tree.selection()
            if not selection:
                messagebox.showwarning("Leaderboard", "Select one leaderboard row first.")
                return None
            item_id = selection[0]
            payload = dict(self.leaderboard_row_payloads.get(item_id, {}))
            if payload:
                return payload

            values = self.leaderboard_tree.item(item_id, "values")
            columns = list(self.leaderboard_tree["columns"])
            if not values:
                messagebox.showwarning("Leaderboard", "Cannot read the selected leaderboard row.")
                return None
            return {column: values[index] for index, column in enumerate(columns) if index < len(values)}

    def _selected_leaderboard_payloads(self) -> list[dict[str, object]]:
            if not hasattr(self, "leaderboard_tree"):
                return []
            rows: list[dict[str, object]] = []
            columns = list(self.leaderboard_tree["columns"])
            for item_id in self.leaderboard_tree.selection():
                payload = dict(self.leaderboard_row_payloads.get(item_id, {}))
                if payload:
                    rows.append(payload)
                    continue
                values = self.leaderboard_tree.item(item_id, "values")
                if values:
                    rows.append({column: values[index] for index, column in enumerate(columns) if index < len(values)})
            return rows

    def _select_all_visible_leaderboard_rows(self, _event: object | None = None) -> str:
            if not hasattr(self, "leaderboard_tree"):
                return "break"
            items = self.leaderboard_tree.get_children("")
            if items:
                self.leaderboard_tree.selection_set(items)
                self.leaderboard_tree.focus(items[0])
            return "break"

    def _delete_selected_leaderboard_backtests_event(self, _event: object | None = None) -> str:
            self._delete_selected_leaderboard_backtests()
            return "break"

    def _leaderboard_delete_key(self, row: dict[str, object]) -> tuple[str, ...]:
            return leaderboard_delete_key(row)

    def _is_deletable_leaderboard_backtest(self, row: dict[str, object]) -> bool:
            return is_deletable_leaderboard_backtest(row)

    def _delete_selected_leaderboard_backtests(self) -> None:
            selected_rows = self._selected_leaderboard_payloads()
            if not selected_rows:
                messagebox.showwarning("Leaderboard", "Select one or more leaderboard backtests first.")
                return

            deletable_rows, skipped_count = split_deletable_rows(selected_rows)
            if not deletable_rows:
                messagebox.showwarning(
                    "Leaderboard",
                    "Selected rows do not contain backtests. Only rows whose run type contains 'backtest' can be deleted here.",
                )
                return

            sample = "\n".join(
                f"- {self._leaderboard_text(row.get('created_at'), default='-')} | "
                f"{self._leaderboard_text(row.get('run_type'), default='-')} | "
                f"{self._leaderboard_text(row.get('symbol'), default='-')} "
                f"{self._leaderboard_text(row.get('timeframe'), default='-')} | "
                f"win={self._leaderboard_float(row.get('win_rate')):.2%} | "
                f"trades={self._leaderboard_float(row.get('trades')):.0f}"
                for row in deletable_rows[:10]
            )
            if len(deletable_rows) > 10:
                sample += f"\n- ... and {len(deletable_rows) - 10} more"
            if skipped_count:
                sample += f"\n\nSkipped non-backtest rows: {skipped_count}"

            confirmed = messagebox.askyesno(
                "Delete selected backtests",
                (
                    f"Delete {len(deletable_rows)} selected backtest row(s) from Leaderboard/registry?\n\n"
                    f"{sample}\n\n"
                    "A backup will be created first. Report/manifest/trades files are not physically deleted."
                ),
            )
            if not confirmed:
                return

            try:
                result = delete_leaderboard_backtests(
                    selected_rows=selected_rows,
                    registry_path=self.leaderboard_registry_path,
                    csv_path=self.leaderboard_csv_path,
                    project_root=Path(".").resolve(),
                )
            except LookupError as exc:
                messagebox.showwarning(
                    "Leaderboard",
                    (
                        "Selected rows were not found in the experiment registry, so nothing was deleted.\n\n"
                        f"Backup of the selected rows is saved here:\n{exc}"
                    ),
                )
                return
            except Exception as exc:
                messagebox.showerror("Leaderboard", f"Delete failed and registry was restored when possible:\n{exc}")
                return

            self._schedule_leaderboard_refresh(silent=True)
            self._refresh_top_models_panel()
            self.leaderboard_status_var.set(f"Deleted {result.removed_count} backtest row(s). Backup: {result.selected_backup}")
            self._append_log(
                f"Leaderboard delete: removed={result.removed_count} skipped_non_backtest={result.skipped_count} backup={result.selected_backup}"
            )
            messagebox.showinfo(
                "Delete selected backtests",
                (
                    f"Deleted {result.removed_count} backtest row(s).\n\n"
                    f"Backup folder:\n{result.backup_dir}\n\n"
                    "Report/manifest/trades files were not physically deleted."
                ),
            )

    def _leaderboard_manifest_payload(self, row: dict[str, object]) -> dict[str, Any]:
            manifest_path = self._leaderboard_text(row.get("manifest_path"))
            if not manifest_path:
                return {}
            try:
                path = Path(manifest_path)
                if not path.exists():
                    return {}
                payload = json.loads(path.read_text(encoding="utf-8"))
                return payload if isinstance(payload, dict) else {}
            except Exception as exc:
                self._append_log(f"Leaderboard manifest read failed: {manifest_path} | {exc}")
                return {}

    def _leaderboard_manifest_blocks(
            self, row: dict[str, object]
        ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
            manifest = self._leaderboard_manifest_payload(row)
            parameters = manifest.get("parameters") if isinstance(manifest.get("parameters"), dict) else {}
            notes = manifest.get("notes") if isinstance(manifest.get("notes"), dict) else {}
            artifacts = manifest.get("artifacts") if isinstance(manifest.get("artifacts"), dict) else {}
            stats = manifest.get("stats") if isinstance(manifest.get("stats"), dict) else {}
            backtest_stats = notes.get("backtest_stats") if isinstance(notes.get("backtest_stats"), dict) else {}
            tester_stats = notes.get("tester_stats") if isinstance(notes.get("tester_stats"), dict) else {}
            if not stats:
                stats = backtest_stats or tester_stats
            return manifest, parameters, notes, artifacts, stats

    def _leaderboard_config_snapshot(
            self,
            manifest: dict[str, Any],
            parameters: dict[str, Any],
            notes: dict[str, Any],
        ) -> dict[str, Any]:
            for source in (notes, parameters, manifest):
                snapshot = source.get("config_snapshot") if isinstance(source, dict) else None
                if isinstance(snapshot, dict):
                    return snapshot
            return {}

    def _leaderboard_model_status_snapshot(
            self,
            manifest: dict[str, Any],
            parameters: dict[str, Any],
            notes: dict[str, Any],
        ) -> dict[str, Any]:
            for key in ("model_status_snapshot", "model_status"):
                for source in (notes, parameters, manifest):
                    snapshot = source.get(key) if isinstance(source, dict) else None
                    if isinstance(snapshot, dict):
                        return snapshot
            return {}

    def _apply_leaderboard_config_snapshot(self, snapshot: dict[str, Any]) -> bool:
            if not snapshot:
                return False

            def is_secret_field(field_name: str, value: object) -> bool:
                lowered = field_name.lower()
                return value == "***" or any(part in lowered for part in ("password", "token", "secret", "api_key", "private_key"))

            for field_name, value in snapshot.items():
                if field_name in {"layer_toggles", "feature_selection", "gann"} or is_secret_field(field_name, value):
                    continue
                if hasattr(self.config, field_name):
                    try:
                        setattr(self.config, field_name, value)
                        setattr(self.app.config, field_name, value)
                    except Exception:
                        continue

            layer_payload = snapshot.get("layer_toggles")
            if isinstance(layer_payload, dict):
                for key, variable in self.layer_toggle_vars.items():
                    if key in layer_payload:
                        variable.set(bool(layer_payload.get(key)))
                        if hasattr(self.config.layer_toggles, key):
                            setattr(self.config.layer_toggles, key, bool(layer_payload.get(key)))
                            setattr(self.app.config.layer_toggles, key, bool(layer_payload.get(key)))

            feature_payload = snapshot.get("feature_selection")
            if isinstance(feature_payload, dict):
                disabled_groups = list(feature_payload.get("disabled_groups", []) or [])
                disabled_features = list(feature_payload.get("disabled_features", []) or [])
                self.config.feature_selection.disabled_groups = disabled_groups
                self.config.feature_selection.disabled_features = disabled_features
                self.app.config.feature_selection.disabled_groups = list(disabled_groups)
                self.app.config.feature_selection.disabled_features = list(disabled_features)
                self._sync_feature_vars_from_config()

            gann_payload = snapshot.get("gann")
            if isinstance(gann_payload, dict):
                for key, value in gann_payload.items():
                    if hasattr(self.config.gann, key):
                        try:
                            setattr(self.config.gann, key, value)
                            setattr(self.app.config.gann, key, value)
                        except Exception:
                            continue

            string_vars = {
                "stack_family": self.stack_family_var,
                "selected_stack_scenario": self.stack_scenario_var,
                "selected_layer_preset": self.layer_preset_var,
                "timeframe": self.timeframe_var,
                "history_bars": self.bars_var,
                "backtest_start_date": self.start_date_var,
                "backtest_end_date": self.end_date_var,
                "training_start_date": self.training_start_date_var,
                "training_end_date": self.training_end_date_var,
                "max_trades_per_day": self.max_trades_per_day_var,
                "backtest_engine": self.backtest_engine_var,
                "backtest_execution_mode": self.backtest_execution_mode_var,
                "backtest_execution_timeframe": self.backtest_execution_timeframe_var,
                "backtest_lot_mode": self.lot_mode_var,
                "backtest_fixed_lot": self.fixed_lot_var,
                "refresh_seconds": self.refresh_var,
                "next_gen_router_mode": self.next_gen_router_var,
                "next_gen_foundation_mode": self.next_gen_foundation_mode_var,
                "experimental_foundation_runtime": self.experimental_foundation_runtime_var,
                "external_model_env_root": self.external_model_env_root_var,
                "sequence_backend": self.sequence_backend_var,
                "training_quality_preset": self.training_quality_preset_var,
                "training_device": self.training_device_var,
                "sequence_epochs": self.training_epochs_var,
                "sequence_batch_size": self.training_batch_var,
                "sequence_gpu_batch_size": self.training_gpu_batch_var,
                "sequence_cpu_batch_size": self.training_cpu_batch_var,
                "sequence_length": self.training_sequence_length_var,
                "sequence_min_samples": self.training_min_samples_var,
                "sequence_hidden_size": self.training_hidden_size_var,
                "next_gen_foundation_max_windows": self.foundation_max_windows_var,
                "wsl_mamba2_bridge_distro": self.wsl_mamba2_bridge_distro_var,
                "wsl_mamba2_bridge_venv_path": self.wsl_mamba2_bridge_venv_var,
                "wsl_mamba2_bridge_port": self.wsl_mamba2_bridge_port_var,
                "mamba3_blend_weight": self.mamba3_blend_weight_var,
                "rl_risk_algorithm": self.rl_risk_algorithm_var,
                "rl_risk_runtime": self.rl_risk_runtime_var,
                "finrl_algorithm": self.finrl_algorithm_var,
                "finrl_runtime": self.finrl_runtime_var,
                "unsupervised_regime_method": self.regime_detection_method_var,
                "unsupervised_regime_states": self.regime_detection_states_var,
                "scalper_confidence_threshold": self.scalper_confidence_threshold_var,
                "scalper_max_spread_points": self.scalper_max_spread_points_var,
                "scalper_min_displacement_atr": self.scalper_min_displacement_atr_var,
                "scalper_min_volatility_compression": self.scalper_min_volatility_compression_var,
                "scalper_session_filter": self.scalper_session_filter_var,
                "adaptive_scalper_min_score": self.adaptive_scalper_min_score_var,
                "scalper_stop_atr_multiple": self.scalper_stop_atr_multiple_var,
                "scalper_take_profit_atr_multiple": self.scalper_take_profit_atr_multiple_var,
                "scalper_trailing_atr_multiple": self.scalper_trailing_atr_multiple_var,
                "ai_exit_horizon_bars": self.ai_exit_horizon_bars_var,
                "ai_exit_entry_hold_threshold": self.ai_exit_entry_hold_threshold_var,
                "ai_exit_close_threshold": self.ai_exit_close_threshold_var,
                "ai_exit_force_close_threshold": self.ai_exit_force_close_threshold_var,
                "ai_exit_min_profit_atr": self.ai_exit_min_profit_atr_var,
                "top_down_gate_mode": self.top_down_gate_mode_var,
                "top_down_gate_min_agreement": self.top_down_gate_min_agreement_var,
            }
            for field_name, variable in string_vars.items():
                if field_name not in snapshot:
                    continue
                value = snapshot.get(field_name)
                if field_name == "backtest_lot_mode":
                    value = str(value or "auto").capitalize()
                elif field_name == "training_quality_preset":
                    value = self._normalize_training_quality_preset(value)
                variable.set(str(value))

            if "backtest_initial_deposit" in snapshot:
                self.initial_deposit_var.set(str(snapshot.get("backtest_initial_deposit") or ""))
            for field_name, variable in (
                ("risk_per_trade", self.risk_percent_var),
                ("max_drawdown", self.max_drawdown_percent_var),
                ("profit_lock_trigger", self.profit_lock_trigger_percent_var),
                ("profit_lock_giveback", self.profit_lock_giveback_percent_var),
            ):
                if field_name in snapshot:
                    variable.set(self._leaderboard_percent_text(self._leaderboard_float(snapshot.get(field_name))))
            if "entry_confidence_threshold" in snapshot:
                self.entry_confidence_threshold_var.set(str(snapshot.get("entry_confidence_threshold") or ""))
            if "ml_probability_threshold" in snapshot:
                self.ml_probability_threshold_var.set(str(snapshot.get("ml_probability_threshold") or ""))
            if "top_down_gate_timeframes" in snapshot:
                raw_timeframes = snapshot.get("top_down_gate_timeframes")
                if isinstance(raw_timeframes, str):
                    self.top_down_gate_timeframes_var.set(raw_timeframes)
                else:
                    self.top_down_gate_timeframes_var.set(", ".join(str(item).upper() for item in list(raw_timeframes or [])))

            bool_vars = {
                "dry_run": self.dry_run_var,
                "backtest_forward_mode": self.strict_forward_mode_var,
                "live_entry_on_new_bar_only": self.live_entry_on_new_bar_var,
                "live_market_hours_enforced": self.live_market_hours_enforced_var,
                "live_manage_positions_intrabar": self.live_manage_intrabar_var,
                "backtest_close_on_flat_signal": self.backtest_close_on_flat_var,
                "auto_resume_live_after_disconnect": self.auto_resume_live_after_disconnect_var,
                "auto_launch_and_resume_live_on_windows_startup": self.auto_launch_and_resume_live_on_windows_startup_var,
                "next_gen_use_strict_risk_layer": self.next_gen_strict_risk_var,
                "sequence_use_amp": self.training_amp_var,
                "wsl_mamba2_bridge_enabled": self.wsl_mamba2_bridge_enabled_var,
                "wsl_mamba2_bridge_auto_start": self.wsl_mamba2_bridge_auto_start_var,
                "wsl_mamba2_train_sidecar": self.wsl_mamba2_train_sidecar_var,
                "ai_exit_entry_gate_enabled": self.ai_exit_entry_gate_var,
                "ai_exit_close_management_enabled": self.ai_exit_close_management_var,
                "top_down_gate_enabled": self.top_down_gate_enabled_var,
                "scalper_allow_signal_override": self.scalper_allow_signal_override_var,
                "scalper_use_rl_constraints": self.scalper_use_rl_constraints_var,
                "adaptive_scalper_enabled": self.adaptive_scalper_enabled_var,
            }
            for field_name, variable in bool_vars.items():
                if field_name in snapshot:
                    variable.set(bool(snapshot.get(field_name)))

            if "ai_exit_preset" in snapshot:
                preset_key = str(snapshot.get("ai_exit_preset") or "balanced")
                presets = self._ai_exit_presets()
                if preset_key in presets:
                    self.ai_exit_preset_var.set(f"{preset_key} — {presets[preset_key]['title']}")
                else:
                    self.ai_exit_preset_var.set(preset_key)

            if "sequence_timeframes" in snapshot and isinstance(snapshot.get("sequence_timeframes"), list):
                self.training_timeframes_var.set(", ".join(str(item) for item in snapshot.get("sequence_timeframes", []) if str(item).strip()))

            if "wsl_mamba2_blend_weight" in snapshot:
                try:
                    blend = max(0.0, min(float(snapshot.get("wsl_mamba2_blend_weight") or 0.0), 1.0))
                    self.config.wsl_mamba2_blend_weight = blend
                    self.app.config.wsl_mamba2_blend_weight = blend
                    self.wsl_mamba2_blend_weight_var.set(f"{blend:.2f}")
                except (TypeError, ValueError):
                    pass
            if "mamba3_blend_weight" in snapshot:
                try:
                    blend = max(0.0, min(float(snapshot.get("mamba3_blend_weight") or 0.30), 1.0))
                    self.config.mamba3_blend_weight = blend
                    self.app.config.mamba3_blend_weight = blend
                    self.config.backtest_mamba3_blend_weight = blend
                    self.app.config.backtest_mamba3_blend_weight = blend
                    self.mamba3_blend_weight_var.set(f"{blend:.2f}")
                except (TypeError, ValueError):
                    pass

            self._sync_layer_toggles_to_config()
            self._sync_session_settings_to_config()
            self._refresh_mamba2_blend_applied_label()
            self._refresh_mamba3_blend_applied_label()
            self._refresh_scalper_status()
            self._refresh_backtest_help()
            self._refresh_preset_summary()
            return True

    def _restore_leaderboard_model_version(self, model_status: dict[str, Any]) -> str:
            if not model_status:
                return ""
            candidates = [
                str(model_status.get("activated_from_version", "") or "").strip(),
                str(model_status.get("status_file", "") or "").strip() if bool(model_status.get("is_model_version", False)) else "",
                str(model_status.get("active_status_file", "") or "").strip() if bool(model_status.get("is_model_version", False)) else "",
            ]
            for candidate in candidates:
                if not candidate:
                    continue
                path = Path(candidate)
                if not path.exists() or not path.is_file():
                    continue
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(payload, dict) or not bool(payload.get("is_model_version", False)):
                        continue
                    result = self.app.activate_model_stack_version(path)
                    self._append_log(f"Leaderboard restored model version: {path}")
                    return str(result.get("model_version_id", "") or payload.get("model_version_id", "") or path.parent.name)
                except Exception as exc:
                    self._append_log(f"Leaderboard model version restore skipped: {path} | {exc}")
            return ""

    def _use_selected_leaderboard_run(self) -> None:
            row = self._selected_leaderboard_payload()
            if row is None:
                return
            self._apply_leaderboard_run_payload(row)

    def _apply_leaderboard_run_payload(self, row: dict[str, object]) -> bool:
            manifest, parameters, notes, _artifacts, stats = self._leaderboard_manifest_blocks(row)
            config_snapshot = self._leaderboard_config_snapshot(manifest, parameters, notes)
            model_status_snapshot = self._leaderboard_model_status_snapshot(manifest, parameters, notes)
            restore_plan = build_leaderboard_run_restore_plan(
                row=row,
                manifest=manifest,
                parameters=parameters,
                notes=notes,
                stats=stats,
                config_snapshot=config_snapshot,
                model_status_snapshot=model_status_snapshot,
            )

            symbol = str(restore_plan.get("symbol", "") or "")
            timeframe = str(restore_plan.get("timeframe", "") or "")
            stack_family = str(restore_plan.get("stack_family", "current") or "current")
            if not symbol:
                messagebox.showwarning("Leaderboard", "Selected leaderboard row has no symbol.")
                return False
            if not self._apply_symbol_stack_selection(
                symbol=symbol,
                stack_family=stack_family,
                timeframe=timeframe,
                source="Leaderboard",
            ):
                return False

            restored_model_version = self._restore_leaderboard_model_version(model_status_snapshot)
            scenario_key = str(restore_plan.get("scenario_key", "") or "")
            if not scenario_key and model_status_snapshot:
                scenario_key = self._suggest_scenario_for_model(model_status_snapshot)
            if scenario_key in self.stack_scenario_lookup:
                self._apply_scenario_key(scenario_key, show_message=False)

            snapshot_applied = self._apply_leaderboard_config_snapshot(config_snapshot)

            self._set_text_var_if_present(
                self.start_date_var,
                restore_plan.get("start_date"),
            )
            self._set_text_var_if_present(
                self.end_date_var,
                restore_plan.get("end_date"),
            )
            self._set_text_var_if_present(self.training_start_date_var, restore_plan.get("training_start_date"))
            self._set_text_var_if_present(self.training_end_date_var, restore_plan.get("training_end_date"))
            self._set_text_var_if_present(self.bars_var, restore_plan.get("bars"))

            deposit = float(restore_plan.get("deposit", 0.0) or 0.0)
            if deposit > 0:
                self.initial_deposit_var.set(f"{deposit:.2f}")
            risk_fraction = float(restore_plan.get("risk_fraction", 0.0) or 0.0)
            if risk_fraction > 0:
                self.risk_percent_var.set(self._leaderboard_percent_text(risk_fraction))
            entry_confidence = float(restore_plan.get("entry_confidence", 0.0) or 0.0)
            if entry_confidence > 0:
                self.entry_confidence_threshold_var.set(f"{entry_confidence:.2f}")
            ml_probability_threshold = float(restore_plan.get("ml_probability_threshold", 0.0) or 0.0)
            if ml_probability_threshold > 0:
                self.ml_probability_threshold_var.set(f"{ml_probability_threshold:.2f}")
            blend_value = float(restore_plan.get("blend_value", 0.0) or 0.0)
            if blend_value >= 0:
                blend_value = max(0.0, min(blend_value, 1.0))
                if self._is_mamba3_runtime_context():
                    self.config.mamba3_blend_weight = blend_value
                    self.app.config.mamba3_blend_weight = blend_value
                    self.config.backtest_mamba3_blend_weight = blend_value
                    self.app.config.backtest_mamba3_blend_weight = blend_value
                    self.mamba3_blend_weight_var.set(f"{blend_value:.2f}")
                    self._refresh_mamba3_blend_applied_label()
                else:
                    self.config.wsl_mamba2_blend_weight = blend_value
                    self.app.config.wsl_mamba2_blend_weight = blend_value
                    self.wsl_mamba2_blend_weight_var.set(f"{blend_value:.2f}")
                    self._refresh_mamba2_blend_applied_label()
            max_dd_limit = float(restore_plan.get("max_dd_limit", 0.0) or 0.0)
            if max_dd_limit >= 0:
                self.max_drawdown_percent_var.set(self._leaderboard_percent_text(max_dd_limit))
            profit_lock_trigger = float(restore_plan.get("profit_lock_trigger", 0.0) or 0.0)
            if profit_lock_trigger >= 0:
                self.profit_lock_trigger_percent_var.set(self._leaderboard_percent_text(profit_lock_trigger))
            profit_lock_giveback = float(restore_plan.get("profit_lock_giveback", 0.0) or 0.0)
            if profit_lock_giveback >= 0:
                self.profit_lock_giveback_percent_var.set(self._leaderboard_percent_text(profit_lock_giveback))

            lot_mode = str(restore_plan.get("lot_mode", "") or "").lower()
            if lot_mode in {"auto", "fixed"}:
                self.lot_mode_var.set(lot_mode.capitalize())
            fixed_lot = float(restore_plan.get("fixed_lot", 0.0) or 0.0)
            if fixed_lot > 0:
                self.fixed_lot_var.set(f"{fixed_lot:.2f}")
            engine = str(restore_plan.get("engine", "") or "")
            if engine:
                self.backtest_engine_var.set(engine)
            execution_mode = str(restore_plan.get("execution_mode", "") or "")
            if execution_mode:
                self.backtest_execution_mode_var.set(execution_mode)
            execution_timeframe = str(restore_plan.get("execution_timeframe", "") or "")
            if execution_timeframe:
                self.backtest_execution_timeframe_var.set(execution_timeframe.upper())
            close_on_flat = restore_plan.get("close_on_flat")
            if close_on_flat is not None:
                self.backtest_close_on_flat_var.set(bool(close_on_flat))
            selected_preset = str(restore_plan.get("selected_preset", "") or "")
            if selected_preset:
                self.layer_preset_var.set(selected_preset)
            if not snapshot_applied:
                self._apply_layer_toggles_from_model_record(
                    {
                        "layer_toggles": parameters.get("layer_toggles", {}),
                        "active_layers": manifest.get("active_layers", []),
                    }
                )
                feature_payload = parameters.get("feature_selection") if isinstance(parameters.get("feature_selection"), dict) else manifest.get("feature_selection")
                if isinstance(feature_payload, dict):
                    self.config.feature_selection.disabled_groups = list(feature_payload.get("disabled_groups", []) or [])
                    self.config.feature_selection.disabled_features = list(feature_payload.get("disabled_features", []) or [])
                    self.app.config.feature_selection.disabled_groups = list(self.config.feature_selection.disabled_groups)
                    self.app.config.feature_selection.disabled_features = list(self.config.feature_selection.disabled_features)
                    self._sync_feature_vars_from_config()

            self._sync_session_settings_to_config()
            self._refresh_backtest_help()
            self._refresh_preset_summary()
            self._refresh_symbol_model_status()
            self._refresh_training_summary()
            self._refresh_trained_models_catalog_if_visible(refresh_top=False)
            self._persist_session_settings(show_message=False)

            trades = float(restore_plan.get("trades", 0.0) or 0.0)
            wins = float(restore_plan.get("wins", 0.0) or 0.0)
            losses = float(restore_plan.get("losses", 0.0) or 0.0)
            drawdown_pct = float(restore_plan.get("drawdown_pct", 0.0) or 0.0)
            drawdown_money = float(restore_plan.get("drawdown_money", 0.0) or 0.0)
            restore_scope = "exact snapshot" if snapshot_applied else "legacy partial manifest"
            version_note = f" | model version={restored_model_version}" if restored_model_version else ""
            self.leaderboard_status_var.set(
                f"Loaded run ({restore_scope}): {symbol} {timeframe or '-'} | risk={risk_fraction * 100:.2f}% | "
                f"deposit={deposit:.2f} | trades={trades:.0f} | wins={wins:.0f} | losses={losses:.0f} | "
                f"DD amount={drawdown_money:.2f} | relative={drawdown_pct:.2%}{version_note}"
            )
            self._append_log(
                f"Leaderboard full run loaded ({restore_scope}): symbol={symbol} timeframe={timeframe or '-'} family={stack_family or '-'} "
                f"scenario={self.stack_scenario_var.get().strip() or '-'} preset={self.layer_preset_var.get().strip() or '-'} "
                f"deposit={deposit:.2f} risk={risk_fraction * 100:.2f}% trades={trades:.0f} wins={wins:.0f} "
                f"losses={losses:.0f} drawdown_amount={drawdown_money:.2f} relative_dd={drawdown_pct:.2%}{version_note}"
            )
            return True

    def _open_backtest_details_text_window(
            self,
            *,
            title: str,
            heading: str,
            intro: str,
            details_text: str,
            parent: tk.Misc | None = None,
        ) -> None:
            owner = parent if parent is not None else self.root
            window = tk.Toplevel(owner)
            window.title(title)
            self._mark_auxiliary_window(window, owner=owner)
            window.geometry("980x700")
            window.minsize(760, 560)
            window.configure(bg="#f6f8fb")

            shell = ttk.Frame(window, style="Root.TFrame", padding=16)
            shell.pack(fill="both", expand=True)
            ttk.Label(shell, text=heading, style="Heading.TLabel").pack(anchor="w")
            ttk.Label(shell, text=intro, style="SubHeading.TLabel", wraplength=920, justify="left").pack(anchor="w", pady=(4, 12))

            text = tk.Text(shell, wrap="word", bg="#ffffff", fg="#0b1f3a", relief="flat", padx=14, pady=12)
            scrollbar = ttk.Scrollbar(shell, orient="vertical", command=text.yview)
            text.configure(yscrollcommand=scrollbar.set)
            text.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            text.insert("1.0", details_text)
            text.focus_set()

    def _backtest_payload_to_leaderboard_row(
            self,
            payload: dict[str, object],
            row_values: dict[str, object] | None = None,
        ) -> dict[str, object]:
            row_values = row_values or {}
            stats = dict(payload.get("stats", {}) or {})
            model_status = dict(payload.get("model_status", {}) or {})
            mode = self._leaderboard_text(row_values.get("mode"), payload.get("mode"), default="")
            mode_lower = mode.lower()
            if "mt5" in mode_lower:
                run_type = "mt5_backtest"
            elif "gann" in mode_lower:
                run_type = "gann_standalone_backtest"
            else:
                run_type = "python_backtest"

            stack_family = self._leaderboard_text(
                payload.get("stack_family"),
                model_status.get("family"),
                getattr(self.config, "stack_family", ""),
                default="-",
            )
            stack_variant = self._leaderboard_text(
                payload.get("stack_variant"),
                payload.get("variant"),
                payload.get("scenario"),
                row_values.get("scenario"),
                default="-",
            )
            model_id = self._model_display_id_from_sources(model_status, payload, row_values)
            report_path = self._leaderboard_text(
                payload.get("report_path"),
                payload.get("report_file"),
                payload.get("trades_path"),
                payload.get("equity_path"),
                payload.get("manifest_path"),
                default="",
            )
            drawdown = self._leaderboard_drawdown_fraction(stats.get("max_drawdown"))
            initial_deposit = self._leaderboard_float(payload.get("initial_deposit"), row_values.get("deposit"))
            score = self._leaderboard_float(stats.get("score"), row_values.get("score"), default=-1.0)
            if score < 0.0:
                score = calculate_backtest_score(stats, initial_deposit=initial_deposit)
            return {
                "run_type": run_type,
                "symbol": self._leaderboard_text(payload.get("symbol"), row_values.get("symbol"), default="-"),
                "timeframe": self._leaderboard_text(payload.get("timeframe"), row_values.get("tf"), default="-"),
                "stack_family": stack_family,
                "stack_variant": stack_variant,
                "model_id": model_id,
                "status": self._leaderboard_text(payload.get("status"), stats.get("status"), default="finished"),
                "created_at": self._leaderboard_text(row_values.get("time"), payload.get("created_at"), default=self._session_timestamp()),
                "test_start_date": self._leaderboard_text(payload.get("start_date"), default=""),
                "test_end_date": self._leaderboard_text(payload.get("end_date"), default=""),
                "initial_deposit": initial_deposit,
                "risk_per_trade": self._leaderboard_float(payload.get("risk_per_trade")),
                "entry_confidence_threshold": self._leaderboard_float(payload.get("entry_confidence_threshold")),
                "ml_probability_threshold": self._leaderboard_float(payload.get("ml_probability_threshold")),
                "max_drawdown_limit": self._leaderboard_float(payload.get("max_drawdown")),
                "profit_lock_trigger": self._leaderboard_float(payload.get("profit_lock_trigger")),
                "profit_lock_giveback": self._leaderboard_float(payload.get("profit_lock_giveback")),
                "lot_mode": self._leaderboard_text(payload.get("lot_mode"), default=""),
                "fixed_lot": self._leaderboard_float(payload.get("fixed_lot")),
                "backtest_engine": self._leaderboard_text(payload.get("resolved_backtest_engine"), payload.get("backtest_engine"), default=""),
                "backtest_execution_mode": self._leaderboard_text(payload.get("backtest_execution_mode"), default=""),
                "backtest_execution_timeframe": self._leaderboard_text(payload.get("backtest_execution_timeframe"), default=""),
                "backtest_close_on_flat_signal": payload.get("backtest_close_on_flat_signal", ""),
                "wsl_mamba2_blend_weight": self._leaderboard_float(
                    payload.get("mamba3_blend_weight"),
                    stats.get("mamba3_blend_weight"),
                    payload.get("wsl_mamba2_blend_weight"),
                    stats.get("wsl_mamba2_blend_weight"),
                ),
                "score": score,
                "net_pnl": self._leaderboard_float(stats.get("net_pnl"), row_values.get("net_pnl")),
                "win_rate": self._leaderboard_float(stats.get("win_rate")),
                "profit_factor": self._leaderboard_float(stats.get("profit_factor")),
                "max_drawdown": drawdown,
                "max_drawdown_amount": self._leaderboard_float(
                    stats.get("max_drawdown_amount"),
                    stats.get("max_balance_drawdown"),
                    stats.get("max_drawdown_value"),
                ),
                "ending_equity": self._leaderboard_float(stats.get("ending_equity"), row_values.get("end_balance")),
                "trades": self._leaderboard_float(stats.get("trades"), row_values.get("trades")),
                "profit_trades": self._leaderboard_float(stats.get("profit_trades")),
                "loss_trades": self._leaderboard_float(stats.get("loss_trades")),
                "report_path": report_path,
                "manifest_path": self._leaderboard_text(payload.get("manifest_path"), default=""),
                "notes": self._leaderboard_text(row_values.get("details"), default=""),
                "signal_summary": payload.get("signal_summary", {}),
            }

    def _selected_backtest_details_text(self) -> str | None:
            if not hasattr(self, "backtest_tree"):
                return None
            selection = self.backtest_tree.selection()
            if not selection:
                return None
            item_id = selection[0]
            values = self.backtest_tree.item(item_id, "values")
            columns = list(self.backtest_tree["columns"])
            value_map = {column: values[index] for index, column in enumerate(columns) if index < len(values)}
            payload = dict(self.backtest_row_payloads.get(item_id, {}))
            if payload:
                return self._leaderboard_run_details_text(self._backtest_payload_to_leaderboard_row(payload, value_map))
            return self._backtest_tree_values_to_text(value_map)

    def _load_backtest_history_rows(self) -> list[dict[str, object]]:
            rows: list[dict[str, object]] = []
            if self.leaderboard_csv_path.exists():
                try:
                    frame = pd.read_csv(self.leaderboard_csv_path)
                    for raw in frame.to_dict("records"):
                        row = {
                            str(key): ("" if pd.isna(value) else value)
                            for key, value in raw.items()
                        }
                        rows.append(row)
                except Exception as exc:
                    self._append_log(f"Backtest details history CSV load failed: {exc}")
            if not rows and self.leaderboard_registry_path.exists():
                try:
                    payload = json.loads(self.leaderboard_registry_path.read_text(encoding="utf-8"))
                    if isinstance(payload, list):
                        rows = [dict(row) for row in payload if isinstance(row, dict)]
                except Exception as exc:
                    self._append_log(f"Backtest details registry load failed: {exc}")
            filtered = [
                row
                for row in rows
                if "backtest" in self._leaderboard_text(row.get("run_type"), default="").lower()
            ]
            filtered.sort(key=lambda row: self._leaderboard_text(row.get("created_at"), default=""), reverse=True)
            return filtered

    def _show_backtest_history_dialog(self) -> None:
            rows = self._load_backtest_history_rows()
            if not rows:
                messagebox.showinfo("Backtest details", "Старих бектестів у leaderboard/registry ще не знайдено.")
                return

            window = tk.Toplevel(self.root)
            window.title("Backtest history details")
            self._mark_auxiliary_window(window)
            window.geometry("1320x760")
            window.minsize(980, 560)
            window.configure(bg="#f6f8fb")
            window.grid_columnconfigure(0, weight=1)
            window.grid_rowconfigure(2, weight=1)

            ttk.Label(window, text="Історія бектестів", style="Heading.TLabel").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 4))
            ttk.Label(
                window,
                text="Вибери старий Python/MT5/Gann бектест і відкрий повну картку: параметри, модель, ризики, Blend, метрики, Sharpe та файли.",
                style="SubHeading.TLabel",
                wraplength=1180,
                justify="left",
            ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 12))

            host = ttk.Frame(window, style="Card.TFrame", padding=12)
            host.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 12))
            host.grid_columnconfigure(0, weight=1)
            host.grid_rowconfigure(0, weight=1)
            columns = ["time", "run_type", "model_id", "symbol", "tf", "family", "variant", "deposit", "risk", "blend", "trades", "win_rate", "net_pnl", "pf", "dd_amount", "dd_pct", "report"]
            tree = self._build_tree(
                host,
                columns,
                {
                    "time": 170,
                    "run_type": 145,
                    "model_id": 85,
                    "symbol": 90,
                    "tf": 65,
                    "family": 135,
                    "variant": 145,
                    "deposit": 85,
                    "risk": 75,
                    "blend": 80,
                    "trades": 70,
                    "win_rate": 85,
                    "net_pnl": 95,
                    "pf": 70,
                    "dd_amount": 95,
                    "dd_pct": 90,
                    "report": 360,
                },
            )
            rows_by_item: dict[str, dict[str, object]] = {}
            for row in rows:
                blend_text = self._backtest_blend_text(row, fallback_for_mamba2=False)
                drawdown = self._leaderboard_drawdown_fraction(row.get("max_drawdown"))
                drawdown_amount = self._leaderboard_drawdown_amount(row)
                report_path = self._leaderboard_text(row.get("report_path"), row.get("parity_compare_path"), row.get("manifest_path"), default="-")
                values = (
                    self._leaderboard_text(row.get("created_at"), default="-"),
                    self._leaderboard_text(row.get("run_type"), default="-"),
                    self._leaderboard_model_display_id(row),
                    self._leaderboard_text(row.get("symbol"), default="-"),
                    self._leaderboard_text(row.get("timeframe"), default="-"),
                    self._leaderboard_text(row.get("stack_family"), default="-"),
                    self._display_stack_variant_name(row.get("stack_variant")),
                    f"{self._leaderboard_float(row.get('initial_deposit')):.2f}",
                    f"{self._leaderboard_float(row.get('risk_per_trade')) * 100:.2f}%",
                    blend_text,
                    f"{self._leaderboard_float(row.get('trades')):.0f}",
                    f"{self._leaderboard_float(row.get('win_rate')):.2%}",
                    f"{self._leaderboard_float(row.get('net_pnl')):.2f}",
                    f"{self._leaderboard_float(row.get('profit_factor')):.2f}",
                    f"{drawdown_amount:.2f}",
                    f"{drawdown:.2%}",
                    report_path,
                )
                item_id = tree.insert("", tk.END, values=values)
                rows_by_item[item_id] = row

            def selected_row() -> dict[str, object] | None:
                selection = tree.selection()
                if not selection:
                    messagebox.showwarning("Backtest details", "Спочатку вибери рядок бектесту.")
                    return None
                return rows_by_item.get(selection[0])

            def show_details(_event: object | None = None) -> None:
                row = selected_row()
                if row is None:
                    return
                self._open_backtest_details_text_window(
                    title="Backtest run details",
                    heading="Детальна картка бектесту",
                    intro="Повна інформація з leaderboard + manifest. Текст можна виділити і скопіювати.",
                    details_text=self._leaderboard_run_details_text(row),
                    parent=window,
                )

            tree.bind("<Double-1>", show_details)
            first = tree.get_children("")
            if first:
                tree.selection_set((first[0],))
                tree.focus(first[0])
                tree.see(first[0])

            actions = ttk.Frame(window, style="Root.TFrame", padding=(16, 0, 16, 14))
            actions.grid(row=3, column=0, sticky="ew")
            actions.grid_columnconfigure(0, weight=1)
            ttk.Button(actions, text=self._with_icon("ⓘ", "Show selected details"), style="Accent.TButton", command=show_details).grid(
                row=0, column=1, sticky="e", padx=(0, 10)
            )
            ttk.Button(actions, text="Close", style="Quiet.TButton", command=window.destroy).grid(row=0, column=2, sticky="e")

    def _show_backtest_details(self) -> None:
            details_text = self._selected_backtest_details_text()
            if details_text:
                self._open_backtest_details_text_window(
                    title="Backtest details",
                    heading="Деталі вибраного бектесту",
                    intro="Це детальна картка рядка з поточної Backtest-таблиці. Текст можна виділити і скопіювати.",
                    details_text=details_text,
                )
                return
            self._show_backtest_history_dialog()

    def _leaderboard_signal_summary(
            self,
            manifest: dict[str, Any],
            parameters: dict[str, Any],
            notes: dict[str, Any],
            row: dict[str, object],
        ) -> dict[str, Any]:
            for source in (notes, parameters, manifest, row):
                if not isinstance(source, dict):
                    continue
                summary = source.get("signal_summary")
                if isinstance(summary, dict):
                    return summary
                if isinstance(summary, str) and summary.strip():
                    try:
                        parsed = json.loads(summary)
                        if isinstance(parsed, dict):
                            return parsed
                    except Exception:
                        continue
            return {}

    def _format_decision_diagnostics(self, signal_summary: dict[str, Any]) -> list[str]:
            diagnostics = signal_summary.get("decision_diagnostics")
            if not isinstance(diagnostics, dict):
                return []
            chain = diagnostics.get("decision_chain")
            skipped = diagnostics.get("skipped_signals")
            directions = diagnostics.get("direction_counts")
            thresholds = diagnostics.get("thresholds")
            lines = ["", "Decision chain / чому бот відкрив або пропустив угоди"]
            evaluated = self._leaderboard_float(diagnostics.get("evaluated_bars"))
            if evaluated:
                lines.append(f"Evaluated bars: {evaluated:.0f}")
            if isinstance(chain, list) and chain:
                lines.append("Pipeline:")
                for item in chain:
                    if not isinstance(item, dict):
                        continue
                    stage = self._leaderboard_text(item.get("stage"), default="-")
                    count = self._leaderboard_float(item.get("count"))
                    lines.append(f"  {stage}: {count:.0f}")
            if isinstance(skipped, dict) and skipped:
                lines.append("Skipped / filtered:")
                for key, value in skipped.items():
                    label = str(key).replace("_", " ")
                    lines.append(f"  {label}: {self._leaderboard_float(value):.0f}")
            if isinstance(directions, dict) and directions:
                lines.append("Direction diagnostics:")
                for key, value in directions.items():
                    label = str(key).replace("_", " ")
                    lines.append(f"  {label}: {self._leaderboard_float(value):.0f}")
            if isinstance(thresholds, dict) and thresholds:
                lines.append("Thresholds used:")
                for key, value in thresholds.items():
                    label = str(key).replace("_", " ")
                    lines.append(f"  {label}: {value}")
            return lines

    def _leaderboard_run_details_text(self, row: dict[str, object]) -> str:
            manifest, parameters, notes, artifacts, stats = self._leaderboard_manifest_blocks(row)
            signal_summary = self._leaderboard_signal_summary(manifest, parameters, notes, row)
            return format_leaderboard_run_details(
                row=row,
                manifest=manifest,
                parameters=parameters,
                notes=notes,
                artifacts=artifacts,
                stats=stats,
                signal_summary_lines=self._format_decision_diagnostics(signal_summary),
                model_id=self._leaderboard_model_display_id(row),
                stack_variant_display=self._display_stack_variant_name(row.get("stack_variant")),
                blend_text=self._backtest_blend_text(row, parameters, notes, fallback_for_mamba2=False),
            )

    def _show_selected_leaderboard_details(self) -> None:
            row = self._selected_leaderboard_payload()
            if row is None:
                return
            window = tk.Toplevel(self.root)
            window.title("Leaderboard run details")
            self._mark_auxiliary_window(window)
            window.minsize(760, 560)
            window.configure(bg="#f6f8fb")

            shell = ttk.Frame(window, style="Root.TFrame", padding=16)
            shell.pack(fill="both", expand=True)
            ttk.Label(shell, text="Деталі вибраного бектесту", style="Heading.TLabel").pack(anchor="w")
            ttk.Label(
                shell,
                text="Це повний знімок налаштувань і метрик із leaderboard + manifest. Текст можна виділити і скопіювати.",
                style="SubHeading.TLabel",
                wraplength=980,
                justify="left",
            ).pack(anchor="w", pady=(4, 12))

            text = tk.Text(shell, wrap="word", bg="#ffffff", fg="#0b1f3a", relief="flat", padx=14, pady=12)
            scrollbar = ttk.Scrollbar(shell, orient="vertical", command=text.yview)
            text.configure(yscrollcommand=scrollbar.set)
            text.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            text.insert("1.0", self._leaderboard_run_details_text(row))
            text.focus_set()

    def _show_hidden_zero_leaderboard_runs(self) -> None:
            rows = list(getattr(self, "hidden_zero_leaderboard_rows", []))
            if not rows:
                messagebox.showinfo("Hidden zero backtests", "There are no hidden zero-trade or zero-win-rate backtests for the current filters.")
                return

            window = tk.Toplevel(self.root)
            window.title("Hidden zero backtests")
            self._mark_auxiliary_window(window)
            window.geometry("1280x680")
            window.minsize(960, 520)
            window.configure(bg="#f6f8fb")
            window.grid_columnconfigure(0, weight=1)
            window.grid_rowconfigure(2, weight=1)

            ttk.Label(window, text="Приховані нульові бектести", style="Heading.TLabel").grid(
                row=0, column=0, sticky="w", padx=16, pady=(14, 4)
            )
            ttk.Label(
                window,
                text=(
                    "Ці рядки не показуються в основному leaderboard, бо вони мають 0 угод або 0% win rate. "
                    "Вони залишаються в CSV/registry, але не заважають вибору сильних моделей."
                ),
                style="SubHeading.TLabel",
                wraplength=1120,
                justify="left",
            ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 12))

            host = ttk.Frame(window, style="Card.TFrame", padding=12)
            host.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 12))
            host.grid_columnconfigure(0, weight=1)
            host.grid_rowconfigure(0, weight=1)
            tree = self._build_tree(
                host,
                HIDDEN_LEADERBOARD_COLUMNS,
                HIDDEN_LEADERBOARD_COLUMN_WIDTHS,
            )
            row_by_item: dict[str, dict[str, object]] = {}
            for row in rows:
                values = build_hidden_leaderboard_values(
                    row,
                    model_display_id=self._leaderboard_model_display_id(row),
                    variant_display_name=self._display_stack_variant_name(row.get("stack_variant")),
                )
                item_id = tree.insert("", tk.END, values=values)
                row_by_item[item_id] = row

            def selected_hidden_row() -> dict[str, object] | None:
                selection = tree.selection()
                if not selection:
                    messagebox.showwarning("Hidden zero backtests", "Select one hidden row first.")
                    return None
                return row_by_item.get(selection[0])

            def show_hidden_details(_event: object | None = None) -> None:
                row = selected_hidden_row()
                if row is None:
                    return
                details = tk.Toplevel(window)
                details.title("Hidden zero backtest details")
                self._mark_auxiliary_window(details, owner=window)
                details.geometry("900x640")
                details.minsize(760, 520)
                details.configure(bg="#f6f8fb")
                shell = ttk.Frame(details, style="Root.TFrame", padding=16)
                shell.pack(fill="both", expand=True)
                ttk.Label(shell, text="Деталі прихованого бектесту", style="Heading.TLabel").pack(anchor="w")
                text = tk.Text(shell, wrap="word", bg="#ffffff", fg="#0b1f3a", relief="flat", padx=14, pady=12)
                scrollbar = ttk.Scrollbar(shell, orient="vertical", command=text.yview)
                text.configure(yscrollcommand=scrollbar.set)
                text.pack(side="left", fill="both", expand=True, pady=(10, 0))
                scrollbar.pack(side="right", fill="y", pady=(10, 0))
                reason = self._leaderboard_text(row.get("_hidden_reason"), default="-")
                text.insert("1.0", f"Hidden reason: {reason}\n\n{self._leaderboard_run_details_text(row)}")
                text.focus_set()

            tree.bind("<Double-1>", show_hidden_details)
            first = tree.get_children("")
            if first:
                tree.selection_set((first[0],))
                tree.focus(first[0])

            actions = ttk.Frame(window, style="Root.TFrame", padding=(16, 0, 16, 14))
            actions.grid(row=3, column=0, sticky="ew")
            actions.grid_columnconfigure(0, weight=1)
            ttk.Button(actions, text=self._with_icon("ⓘ", "Show selected details"), style="Neutral.TButton", command=show_hidden_details).grid(
                row=0, column=1, sticky="e", padx=(0, 10)
            )
            ttk.Button(actions, text="Close", style="Quiet.TButton", command=window.destroy).grid(row=0, column=2, sticky="e")

    def _use_leaderboard_winner(self) -> None:
            if not hasattr(self, "leaderboard_tree"):
                return
            top_rows = self.leaderboard_tree.get_children("")
            if not top_rows:
                messagebox.showwarning("Leaderboard", "No visible leaderboard rows to apply.")
                return
            self.leaderboard_tree.selection_set((top_rows[0],))
            self.leaderboard_tree.focus(top_rows[0])
            self.leaderboard_tree.see(top_rows[0])
            self._use_selected_leaderboard_run()

    def _play_backtest_finished_sound(self) -> None:
            try:
                if sys.platform.startswith("win"):
                    import winsound

                    winsound.MessageBeep(winsound.MB_ICONASTERISK)
                    self.root.after(260, lambda: winsound.MessageBeep(winsound.MB_OK))
                    return
            except Exception:
                pass
            try:
                self.root.bell()
                self.root.after(250, self.root.bell)
            except Exception:
                pass
