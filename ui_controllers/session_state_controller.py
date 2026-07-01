from __future__ import annotations

import json
import tkinter as tk
from datetime import datetime
from pathlib import Path
from typing import Any


class SessionStateController:
    """UI session restore/autosave and reactive setting sync helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _ui_session_variable_names(self) -> tuple[str, ...]:
        return (
            "search_var",
            "timeframe_var",
            "stack_family_var",
            "stack_scenario_var",
            "stack_scenario_group_var",
            "next_gen_router_var",
            "next_gen_foundation_mode_var",
            "experimental_foundation_runtime_var",
            "external_model_env_root_var",
            "wsl_mamba2_bridge_enabled_var",
            "wsl_mamba2_bridge_auto_start_var",
            "wsl_mamba2_bridge_distro_var",
            "wsl_mamba2_bridge_venv_var",
            "wsl_mamba2_bridge_port_var",
            "wsl_mamba2_train_sidecar_var",
            "mamba3_blend_weight_var",
            "bars_var",
            "start_date_var",
            "end_date_var",
            "training_start_date_var",
            "training_end_date_var",
            "initial_deposit_var",
            "backtest_engine_var",
            "backtest_execution_mode_var",
            "backtest_execution_timeframe_var",
            "backtest_close_on_flat_var",
            "risk_percent_var",
            "entry_confidence_threshold_var",
            "ml_probability_threshold_var",
            "top_down_gate_enabled_var",
            "top_down_gate_mode_var",
            "top_down_gate_timeframes_var",
            "top_down_gate_min_agreement_var",
            "max_trades_per_day_var",
            "max_drawdown_percent_var",
            "profit_lock_trigger_percent_var",
            "profit_lock_giveback_percent_var",
            "countertrend_buy_filter_enabled_var",
            "countertrend_buy_confidence_ceiling_var",
            "countertrend_buy_m15_drop_atr_var",
            "countertrend_buy_h1_drop_atr_var",
            "countertrend_buy_atr_expansion_var",
            "bearish_reversal_sell_enabled_var",
            "bearish_reversal_sell_min_score_var",
            "bearish_reversal_sell_m15_drop_atr_var",
            "bearish_reversal_sell_h1_drop_atr_var",
            "bearish_reversal_sell_atr_expansion_var",
            "ai_exit_preset_var",
            "ai_exit_entry_gate_var",
            "ai_exit_close_management_var",
            "ai_exit_horizon_bars_var",
            "ai_exit_entry_hold_threshold_var",
            "ai_exit_close_threshold_var",
            "ai_exit_force_close_threshold_var",
            "ai_exit_min_profit_atr_var",
            "lot_mode_var",
            "fixed_lot_var",
            "refresh_var",
            "dry_run_var",
            "strict_forward_mode_var",
            "live_entry_on_new_bar_var",
            "live_market_hours_enforced_var",
            "live_manage_intrabar_var",
            "auto_resume_live_after_disconnect_var",
            "auto_launch_and_resume_live_on_windows_startup_var",
            "gann_mode_var",
            "gann_modules_var",
            "gann_weight_var",
            "scanner_timeframe_var",
            "scanner_bars_var",
            "scanner_filter_var",
            "scanner_top_n_var",
            "sequence_backend_var",
            "layer_preset_var",
            "training_quality_preset_var",
            "clean_retrain_var",
            "training_epochs_var",
            "training_batch_var",
            "training_gpu_batch_var",
            "training_cpu_batch_var",
            "training_sequence_length_var",
            "training_min_samples_var",
            "training_hidden_size_var",
            "foundation_max_windows_var",
            "compute_device_var",
            "training_device_var",
            "training_amp_var",
            "training_timeframes_var",
            "rl_risk_algorithm_var",
            "rl_risk_runtime_var",
            "finrl_algorithm_var",
            "finrl_runtime_var",
            "regime_detection_method_var",
            "regime_detection_states_var",
            "scalper_enabled_var",
            "scalper_confidence_threshold_var",
            "scalper_max_spread_points_var",
            "scalper_min_displacement_atr_var",
            "scalper_min_volatility_compression_var",
            "scalper_session_filter_var",
            "scalper_allow_signal_override_var",
            "scalper_use_rl_constraints_var",
            "adaptive_scalper_enabled_var",
            "adaptive_scalper_min_score_var",
            "scalper_stop_atr_multiple_var",
            "scalper_take_profit_atr_multiple_var",
            "scalper_trailing_atr_multiple_var",
            "leaderboard_family_filter_var",
            "leaderboard_run_type_filter_var",
            "leaderboard_symbol_filter_var",
            "backtest_show_python_var",
            "backtest_show_mt5_var",
            "backtest_show_metrics_var",
            "leaderboard_show_python_var",
            "leaderboard_show_mt5_var",
            "research_supervisor_enabled_var",
            "research_supervisor_auto_var",
            "research_supervisor_dialogue_var",
            "research_supervisor_auto_request_var",
            "mt5_terminal_path_var",
            "mt5_tester_terminal_path_var",
            "mt5_server_var",
            "mt5_login_var",
            "mt5_password_var",
            "night_queue_cumulative_var",
        )

    def _collect_ui_session_state(self) -> dict[str, object]:
        variables: dict[str, object] = {}
        for name in self._ui_session_variable_names():
            variable = getattr(self, name, None)
            if isinstance(variable, tk.Variable):
                variables[name] = variable.get()

        night_rows: list[dict[str, object]] = []
        for row_config in self.night_queue_rows_config:
            enabled_var = row_config.get("enabled")
            force_resume_var = row_config.get("force_resume")
            scenario_var = row_config.get("scenario")
            layer_vars = dict(row_config.get("layers", {}) or {})
            night_rows.append(
                {
                    "enabled": bool(enabled_var.get()) if isinstance(enabled_var, tk.Variable) else True,
                    "force_resume": bool(force_resume_var.get()) if isinstance(force_resume_var, tk.Variable) else False,
                    "scenario": str(scenario_var.get()) if isinstance(scenario_var, tk.Variable) else "",
                    "layers": {
                        key: bool(variable.get())
                        for key, variable in layer_vars.items()
                        if isinstance(variable, tk.Variable)
                    },
                }
            )

        selected_tab = ""
        if self.main_notebook is not None:
            try:
                selected_widget = self.main_notebook.select()
                selected_tab = next((name for name, tab in self.main_tab_map.items() if str(tab) == str(selected_widget)), "")
            except tk.TclError:
                selected_tab = ""

        sash_position = None
        if self.root_split is not None:
            try:
                sash_position = int(self.root_split.sashpos(0))
            except tk.TclError:
                sash_position = None

        return {
            "version": 1,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "window_geometry": self.root.geometry(),
            "root_sash_position": sash_position,
            "selected_main_tab": self._startup_safe_tab_name(selected_tab),
            "variables": variables,
            "layer_toggles": {key: bool(variable.get()) for key, variable in self.layer_toggle_vars.items()},
            "feature_selection": {
                "groups": {key: bool(variable.get()) for key, variable in self.feature_group_vars.items()},
                "features": {key: bool(variable.get()) for key, variable in self.feature_vars.items()},
            },
            "night_queue_rows": night_rows,
            "sorts": {
                "leaderboard": [self.leaderboard_sort_column, self.leaderboard_sort_descending],
                "top_models": [self.top_models_sort_column, self.top_models_sort_descending],
                "trained_models": [self.trained_models_sort_column, self.trained_models_sort_descending],
                "scanner": [self.scanner_sort_column, self.scanner_sort_descending],
            },
        }

    def _startup_safe_tab_name(self, tab_name: str) -> str:
        """Avoid reopening heavy data tabs before the first window paint."""
        normalized = self._canonical_main_tab_name(tab_name)
        heavy_tabs = {"Training", "Leaderboard", "Layers", "Researcher", "Model Health"}
        if normalized in heavy_tabs:
            return "Signals"
        return normalized or "Signals"

    def _persist_ui_session_state(self) -> None:
        self.ui_session_state_path.write_text(
            json.dumps(self._collect_ui_session_state(), indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )

    def _config_is_newer_than_ui_session_state(self) -> bool:
        try:
            config_path = Path(getattr(self.app, "root", Path.cwd())) / "config.json"
            if not config_path.exists() or not self.ui_session_state_path.exists():
                return False
            return config_path.stat().st_mtime > self.ui_session_state_path.stat().st_mtime + 0.5
        except Exception:
            return False

    def _config_protected_session_variable_names(self) -> set[str]:
        return {
            "stack_family_var",
            "stack_scenario_var",
            "stack_scenario_group_var",
            "next_gen_router_var",
            "next_gen_foundation_mode_var",
            "experimental_foundation_runtime_var",
            "wsl_mamba2_bridge_enabled_var",
            "wsl_mamba2_bridge_auto_start_var",
            "wsl_mamba2_train_sidecar_var",
            "timeframe_var",
            "bars_var",
            "start_date_var",
            "end_date_var",
            "initial_deposit_var",
            "backtest_engine_var",
            "backtest_execution_mode_var",
            "backtest_execution_timeframe_var",
            "backtest_close_on_flat_var",
            "risk_percent_var",
            "entry_confidence_threshold_var",
            "ml_probability_threshold_var",
            "max_trades_per_day_var",
            "max_drawdown_percent_var",
            "profit_lock_trigger_percent_var",
            "profit_lock_giveback_percent_var",
            "countertrend_buy_filter_enabled_var",
            "bearish_reversal_sell_enabled_var",
            "lot_mode_var",
            "fixed_lot_var",
            "sequence_backend_var",
            "layer_preset_var",
            "training_quality_preset_var",
            "clean_retrain_var",
            "training_epochs_var",
            "training_batch_var",
            "training_gpu_batch_var",
            "training_cpu_batch_var",
            "training_sequence_length_var",
            "training_min_samples_var",
            "training_hidden_size_var",
            "foundation_max_windows_var",
            "training_timeframes_var",
            "rl_risk_algorithm_var",
            "rl_risk_runtime_var",
            "finrl_algorithm_var",
            "finrl_runtime_var",
            "regime_detection_method_var",
            "regime_detection_states_var",
        }

    def _restore_ui_session_state(self) -> None:
        if not self.ui_session_state_path.exists():
            return
        self._session_restore_in_progress = True
        try:
            payload = json.loads(self.ui_session_state_path.read_text(encoding="utf-8"))
            preserve_config_training_profile = self._config_is_newer_than_ui_session_state()
            protected_variables = self._config_protected_session_variable_names() if preserve_config_training_profile else set()
            variables = dict(payload.get("variables", {}) or {})
            for name, value in variables.items():
                if name in protected_variables:
                    continue
                variable = getattr(self, name, None)
                if isinstance(variable, tk.Variable):
                    try:
                        if name == "training_quality_preset_var":
                            value = self._normalize_training_quality_preset(value)
                        variable.set(value)
                    except tk.TclError:
                        continue

            if not preserve_config_training_profile:
                layer_toggles = dict(payload.get("layer_toggles", {}) or {})
                for key, value in layer_toggles.items():
                    if (
                        key == "enable_ai_scalper_layer"
                        and bool(getattr(self.config.layer_toggles, "enable_ai_scalper_layer", False))
                        and not bool(value)
                    ):
                        continue
                    variable = self.layer_toggle_vars.get(key)
                    if variable is not None:
                        variable.set(bool(value))

                feature_payload = dict(payload.get("feature_selection", {}) or {})
                for key, value in dict(feature_payload.get("groups", {}) or {}).items():
                    variable = self.feature_group_vars.get(key)
                    if variable is not None:
                        variable.set(bool(value))
                for key, value in dict(feature_payload.get("features", {}) or {}).items():
                    variable = self.feature_vars.get(key)
                    if variable is not None:
                        variable.set(bool(value))

            night_rows = list(payload.get("night_queue_rows", []) or [])
            for index, row_payload in enumerate(night_rows[: len(self.night_queue_rows_config)]):
                row_config = self.night_queue_rows_config[index]
                enabled_var = row_config.get("enabled")
                force_resume_var = row_config.get("force_resume")
                scenario_var = row_config.get("scenario")
                if isinstance(enabled_var, tk.Variable):
                    enabled_var.set(bool(row_payload.get("enabled", True)))
                if isinstance(force_resume_var, tk.Variable):
                    force_resume_var.set(bool(row_payload.get("force_resume", False)))
                if isinstance(scenario_var, tk.Variable):
                    scenario_var.set(str(row_payload.get("scenario", "") or ""))
                layer_values = dict(row_payload.get("layers", {}) or {})
                for key, value in layer_values.items():
                    layer_var = dict(row_config.get("layers", {}) or {}).get(key)
                    if isinstance(layer_var, tk.Variable):
                        layer_var.set(bool(value))

            sorts = dict(payload.get("sorts", {}) or {})
            if isinstance(sorts.get("leaderboard"), list) and len(sorts["leaderboard"]) == 2:
                self.leaderboard_sort_column = str(sorts["leaderboard"][0])
                self.leaderboard_sort_descending = bool(sorts["leaderboard"][1])
            if isinstance(sorts.get("top_models"), list) and len(sorts["top_models"]) == 2:
                self.top_models_sort_column = str(sorts["top_models"][0])
                self.top_models_sort_descending = bool(sorts["top_models"][1])
            if isinstance(sorts.get("trained_models"), list) and len(sorts["trained_models"]) == 2:
                self.trained_models_sort_column = str(sorts["trained_models"][0])
                self.trained_models_sort_descending = bool(sorts["trained_models"][1])
            if isinstance(sorts.get("scanner"), list) and len(sorts["scanner"]) == 2:
                self.scanner_sort_column = str(sorts["scanner"][0])
                self.scanner_sort_descending = bool(sorts["scanner"][1])

            # Keep variables/tabs/sash restored, but never restore the old
            # top-level geometry: the workstation should always reopen maximized.
            self._restored_main_tab_name = self._startup_safe_tab_name(str(payload.get("selected_main_tab", "") or ""))
            self._restored_root_sash_position = payload.get("root_sash_position")
        except Exception as exc:
            self.status_var.set(f"Cannot restore UI session state: {exc}")
        finally:
            self._session_restore_in_progress = False

    def _apply_restored_layout_state(self) -> None:
        tab_name = str(getattr(self, "_restored_main_tab_name", "") or "").strip()
        if tab_name and self.main_notebook is not None and tab_name in self.main_tab_map:
            try:
                # Keep startup responsive: show the already-built default workspace
                # first, then restore heavier tabs after Tk has painted/maximized.
                current_tab_id = self.main_notebook.select()
                current_name = str(self.main_notebook.tab(current_tab_id, "text") or "")
                if self._canonical_main_tab_name(current_name) != tab_name:
                    self.root.after(2600, lambda name=tab_name: self._restore_main_tab_after_startup(name))
                else:
                    self.root.after(120, lambda name=tab_name: self._on_restored_main_tab_ready(name))
            except tk.TclError:
                pass
        sash_position = getattr(self, "_restored_root_sash_position", None)
        if sash_position is not None and self.root_split is not None:
            try:
                self.root_split.sashpos(0, int(sash_position))
            except (tk.TclError, TypeError, ValueError):
                pass

    def _restore_main_tab_after_startup(self, tab_name: str) -> None:
        if self.main_notebook is None or tab_name not in self.main_tab_map:
            return
        try:
            self.main_notebook.select(self.main_tab_map[tab_name])
            self.root.after(140, lambda name=tab_name: self._on_restored_main_tab_ready(name))
        except tk.TclError:
            return

    def _on_restored_main_tab_ready(self, tab_name: str) -> None:
        if self._ensure_main_tab_built(tab_name):
            self._schedule_lazy_tab_refresh(tab_name)

    def _coalesced_background_delay_ms(self, requested_delay_ms: int | None, floor_attr: str) -> int:
        floor_ms = int(getattr(self, floor_attr, 60_000) or 60_000)
        try:
            requested_ms = int(requested_delay_ms) if requested_delay_ms is not None else floor_ms
        except (TypeError, ValueError):
            requested_ms = floor_ms
        return max(floor_ms, requested_ms, 0)

    def _schedule_session_autosave(self, delay_ms: int | None = None) -> None:
        if (
            bool(getattr(self, "_session_restore_in_progress", False))
            or bool(getattr(self, "_session_autosave_in_progress", False))
        ):
            return
        delay_ms = self._coalesced_background_delay_ms(delay_ms, "_autosave_refresh_interval_ms")
        if self._session_autosave_job is not None:
            try:
                self.root.after_cancel(self._session_autosave_job)
            except tk.TclError:
                pass
        self._session_autosave_job = self.root.after(delay_ms, self._perform_session_autosave)

    def _perform_session_autosave(self) -> None:
        self._session_autosave_job = None
        self._persist_session_settings(show_message=False)

    def _on_hint_change(self, *_args: object) -> None:
        if bool(getattr(self, "_session_sync_in_progress", False)):
            return
        self._refresh_backtest_help()
        self._sync_session_settings_to_config()
        self._schedule_light_status_refresh(delay_ms=500)
        self._schedule_session_autosave()

    def _on_session_setting_change(self, *_args: object) -> None:
        if bool(getattr(self, "_suppress_session_setting_trace", False)) or bool(getattr(self, "_session_sync_in_progress", False)):
            return
        scenario_key = self.stack_scenario_var.get().strip()
        current_scenario = str(getattr(self.config, "selected_stack_scenario", "") or "").strip()
        if scenario_key in self.stack_scenario_lookup and scenario_key != current_scenario:
            self._apply_scenario_key(scenario_key, show_message=False)
            return
        was_mamba2_auto_ready = bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False)) and bool(getattr(self.config, "wsl_mamba2_bridge_auto_start", False))
        was_mamba3_auto_ready = bool(getattr(self.config, "linux_mamba3_bridge_enabled", False)) and bool(getattr(self.config, "linux_mamba3_bridge_auto_start", False))
        self._sync_session_settings_to_config()
        if self._is_mamba2_ssd_runtime_context() and not was_mamba2_auto_ready:
            self._auto_prepare_mamba2_ssd_runtime("stack/runtime selection")
        if self._is_mamba3_runtime_context() and not was_mamba3_auto_ready:
            self._auto_prepare_mamba3_runtime("stack/runtime selection")
        self._schedule_light_status_refresh(delay_ms=500)
        self._schedule_session_autosave()

    def _bind_dynamic_hints(self) -> None:
        for variable in (
            self.bars_var,
            self.start_date_var,
            self.end_date_var,
            self.initial_deposit_var,
            self.backtest_engine_var,
            self.backtest_execution_mode_var,
            self.backtest_execution_timeframe_var,
            self.risk_percent_var,
            self.entry_confidence_threshold_var,
            self.ml_probability_threshold_var,
            self.max_trades_per_day_var,
            self.max_drawdown_percent_var,
            self.profit_lock_trigger_percent_var,
            self.profit_lock_giveback_percent_var,
            self.lot_mode_var,
            self.fixed_lot_var,
            self.timeframe_var,
        ):
            variable.trace_add("write", self._on_hint_change)
        for variable in (
            self.search_var,
            self.refresh_var,
            self.dry_run_var,
            self.strict_forward_mode_var,
            self.stack_scenario_var,
            self.live_entry_on_new_bar_var,
            self.live_market_hours_enforced_var,
            self.live_manage_intrabar_var,
            self.auto_resume_live_after_disconnect_var,
            self.auto_launch_and_resume_live_on_windows_startup_var,
            self.gann_enabled_var,
            self.gann_mode_var,
            self.gann_modules_var,
            self.gann_weight_var,
            self.backtest_close_on_flat_var,
            self.top_down_gate_enabled_var,
            self.top_down_gate_mode_var,
            self.top_down_gate_timeframes_var,
            self.top_down_gate_min_agreement_var,
            self.countertrend_buy_filter_enabled_var,
            self.countertrend_buy_confidence_ceiling_var,
            self.countertrend_buy_m15_drop_atr_var,
            self.countertrend_buy_h1_drop_atr_var,
            self.countertrend_buy_atr_expansion_var,
            self.bearish_reversal_sell_enabled_var,
            self.bearish_reversal_sell_min_score_var,
            self.bearish_reversal_sell_m15_drop_atr_var,
            self.bearish_reversal_sell_h1_drop_atr_var,
            self.bearish_reversal_sell_atr_expansion_var,
            self.ai_exit_preset_var,
            self.ai_exit_entry_gate_var,
            self.ai_exit_close_management_var,
            self.ai_exit_horizon_bars_var,
            self.ai_exit_entry_hold_threshold_var,
            self.ai_exit_close_threshold_var,
            self.ai_exit_force_close_threshold_var,
            self.ai_exit_min_profit_atr_var,
            self.stack_family_var,
            self.stack_scenario_group_var,
            self.next_gen_router_var,
            self.next_gen_foundation_mode_var,
            self.experimental_foundation_runtime_var,
            self.external_model_env_root_var,
            self.wsl_mamba2_bridge_enabled_var,
            self.wsl_mamba2_bridge_auto_start_var,
            self.wsl_mamba2_bridge_distro_var,
            self.wsl_mamba2_bridge_venv_var,
            self.wsl_mamba2_bridge_port_var,
            self.wsl_mamba2_train_sidecar_var,
            self.mamba3_blend_weight_var,
            self.next_gen_strict_risk_var,
            self.sequence_backend_var,
            self.layer_preset_var,
            self.training_quality_preset_var,
            self.clean_retrain_var,
            self.scanner_timeframe_var,
            self.scanner_bars_var,
            self.scanner_filter_var,
            self.scanner_top_n_var,
            self.training_start_date_var,
            self.training_end_date_var,
            self.training_epochs_var,
            self.training_batch_var,
            self.training_gpu_batch_var,
            self.training_cpu_batch_var,
            self.training_sequence_length_var,
            self.training_min_samples_var,
            self.training_hidden_size_var,
            self.foundation_max_windows_var,
            self.training_device_var,
            self.training_amp_var,
            self.training_timeframes_var,
            self.rl_risk_algorithm_var,
            self.rl_risk_runtime_var,
            self.finrl_algorithm_var,
            self.finrl_runtime_var,
            self.regime_detection_method_var,
            self.regime_detection_states_var,
            self.scalper_enabled_var,
            self.scalper_confidence_threshold_var,
            self.scalper_max_spread_points_var,
            self.scalper_min_displacement_atr_var,
            self.scalper_min_volatility_compression_var,
            self.scalper_session_filter_var,
            self.scalper_allow_signal_override_var,
            self.scalper_use_rl_constraints_var,
            self.adaptive_scalper_enabled_var,
            self.adaptive_scalper_min_score_var,
            self.scalper_stop_atr_multiple_var,
            self.scalper_take_profit_atr_multiple_var,
            self.scalper_trailing_atr_multiple_var,
            self.leaderboard_family_filter_var,
            self.leaderboard_run_type_filter_var,
            self.leaderboard_symbol_filter_var,
            self.backtest_show_python_var,
            self.backtest_show_mt5_var,
            self.backtest_show_metrics_var,
            self.leaderboard_show_python_var,
            self.leaderboard_show_mt5_var,
            self.research_supervisor_enabled_var,
            self.research_supervisor_auto_var,
            self.research_supervisor_dialogue_var,
            self.research_supervisor_auto_request_var,
            self.mt5_terminal_path_var,
            self.mt5_tester_terminal_path_var,
            self.mt5_server_var,
            self.mt5_login_var,
            self.mt5_password_var,
            self.night_queue_cumulative_var,
        ):
            variable.trace_add("write", self._on_session_setting_change)
