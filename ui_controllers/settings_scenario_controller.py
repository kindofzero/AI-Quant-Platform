from __future__ import annotations

import os
import time
from datetime import date
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any
import tkinter as tk

import pandas as pd

from config import save_config
from layer_presets import (
    apply_layer_preset,
    apply_stack_scenario,
    get_stack_scenarios,
    scenario_rating,
    stack_scenario_map,
)
from runtime.quality_guard import build_scenario_contract, validate_scenario_contract
from stack_aliases import STACK_FAMILY_CHOICES, canonical_stack_family


TRAINING_QUALITY_PRESETS = ("fast", "standard", "full_quality", "top_replay")


class SettingsScenarioController:
    """Scenario, presets, settings sync, and validation UI actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _night_training_batch_settings(self, batch_key: str) -> dict[str, object]:
            common = {
                "timeframe": "M15",
                "bars": "80000",
                "train_start": "2021-01-01",
                "train_end": "2026-01-01",
                "epochs": "12",
                "batch": "64",
                "gpu_batch": "128",
                "cpu_batch": "64",
                "seq_length": "128",
                "min_samples": "520",
                "hidden_size": "32",
                "foundation_windows": str(getattr(self.config, "next_gen_foundation_max_windows", 96) or 96),
                "device": "auto",
                "amp": True,
                "deep_timeframes": "M15, M30, H1, H4, D1",
            }
            overrides: dict[str, dict[str, object]] = {
                "batch_0_mamba2_ssd_top4_night": {
                    "bars": "100000",
                    "epochs": "32",
                    "batch": "64",
                    "gpu_batch": "128",
                    "cpu_batch": "64",
                    "seq_length": "192",
                    "min_samples": "640",
                    "deep_timeframes": "M15, M30, H1, H4, D1",
                },
                "batch_1_top5": {"bars": "90000", "seq_length": "128", "gpu_batch": "128"},
                "batch_2_top5": {"bars": "85000", "seq_length": "128", "gpu_batch": "128"},
                "batch_3_de_prado_renaissance": {"bars": "90000", "epochs": "14", "seq_length": "160", "min_samples": "640"},
                "batch_4_mamba2_ssd_frontier": {"bars": "100000", "epochs": "14", "gpu_batch": "128", "seq_length": "192", "min_samples": "640"},
                "batch_5_scalper_orderflow": {"bars": "70000", "epochs": "10", "seq_length": "96", "min_samples": "420", "deep_timeframes": "M5, M15, M30, H1"},
                "batch_6_rl_regime_lab": {"bars": "85000", "epochs": "10", "seq_length": "128", "min_samples": "600"},
                "batch_7_foundation_spectrum": {"bars": "80000", "epochs": "12", "seq_length": "128", "min_samples": "520"},
            }
            payload = dict(common)
            payload.update(overrides.get(batch_key, {}))
            return payload

    def _apply_night_batch_settings(self, batch_key: str) -> None:
            settings = self._night_training_batch_settings(batch_key)
            self.timeframe_var.set(str(settings.get("timeframe", self.timeframe_var.get()) or "M15"))
            self.bars_var.set(str(settings.get("bars", self.bars_var.get()) or "80000"))
            self.training_start_date_var.set(str(settings.get("train_start", self.training_start_date_var.get()) or "2021-01-01"))
            self.training_end_date_var.set(str(settings.get("train_end", self.training_end_date_var.get()) or "2026-01-01"))
            self.training_epochs_var.set(str(settings.get("epochs", self.training_epochs_var.get()) or "12"))
            self.training_batch_var.set(str(settings.get("batch", self.training_batch_var.get()) or "64"))
            self.training_gpu_batch_var.set(str(settings.get("gpu_batch", self.training_gpu_batch_var.get()) or "128"))
            self.training_cpu_batch_var.set(str(settings.get("cpu_batch", self.training_cpu_batch_var.get()) or "64"))
            self.training_sequence_length_var.set(str(settings.get("seq_length", self.training_sequence_length_var.get()) or "128"))
            self.training_min_samples_var.set(str(settings.get("min_samples", self.training_min_samples_var.get()) or "520"))
            self.training_hidden_size_var.set(str(settings.get("hidden_size", self.training_hidden_size_var.get()) or "32"))
            self.training_quality_preset_var.set(
                self._normalize_training_quality_preset(settings.get("quality_preset", self.training_quality_preset_var.get()))
            )
            self.foundation_max_windows_var.set(
                str(settings.get("foundation_windows", self.foundation_max_windows_var.get()) or self.config.next_gen_foundation_max_windows)
            )
            self.training_device_var.set(str(settings.get("device", self.training_device_var.get()) or "auto"))
            self.training_amp_var.set(bool(settings.get("amp", True)))
            self.training_timeframes_var.set(str(settings.get("deep_timeframes", self.training_timeframes_var.get()) or "M15, M30, H1, H4, D1"))

    def _apply_night_batch_preset(self, batch_key: str) -> None:
            self._apply_night_batch_settings(batch_key)
            rows = self._available_night_batch_rows(batch_key)
            layer_keys = {key for key, _title in self._night_layer_options()}
            for index, row_config in enumerate(self.night_queue_rows_config):
                row = rows[index] if index < len(rows) else rows[-1]
                enabled_var = row_config.get("enabled")
                scenario_var = row_config.get("scenario")
                layer_vars = dict(row_config.get("layers", {}) or {})
                if hasattr(enabled_var, "set"):
                    enabled_var.set(bool(row.get("enabled", True)))
                if hasattr(scenario_var, "set"):
                    scenario_var.set(str(row.get("scenario", "") or ""))
                additions = set(row.get("additions", set()) or set())
                for key, variable in layer_vars.items():
                    if hasattr(variable, "set"):
                        variable.set(key in layer_keys and key in additions)
            label = self._night_training_batch_labels().get(batch_key, batch_key)
            self.night_queue_batch_status_var.set(
                f"{label} loaded with full training parameters. Only choose one symbol, then press Start auto queue."
            )
            self._refresh_night_queue_global_summary()
            self._refresh_training_summary()
            self._persist_session_settings(show_message=False)

    def _sync_scenario_master_vars_from_config(self) -> None:
            self.stack_family_var.set(self.config.stack_family)
            self.layer_preset_var.set(self.config.selected_layer_preset)
            self.sequence_backend_var.set(self.config.sequence_backend)
            self.next_gen_router_var.set(self.config.next_gen_router_mode)
            self.next_gen_foundation_mode_var.set(self.config.next_gen_foundation_mode)
            self.experimental_foundation_runtime_var.set(self.config.normalized_experimental_foundation_runtime())
            self.next_gen_strict_risk_var.set(bool(self.config.next_gen_use_strict_risk_layer))
            self.training_quality_preset_var.set(
                self._normalize_training_quality_preset(getattr(self.config, "training_quality_preset", "full_quality"))
            )
            self.clean_retrain_var.set(bool(getattr(self.config, "clean_retrain_enabled", False)))
            self.training_epochs_var.set(str(getattr(self.config, "sequence_epochs", 12) or 12))
            self.training_batch_var.set(str(getattr(self.config, "sequence_batch_size", 64) or 64))
            self.training_gpu_batch_var.set(str(getattr(self.config, "sequence_gpu_batch_size", 128) or 128))
            self.training_cpu_batch_var.set(str(getattr(self.config, "sequence_cpu_batch_size", 64) or 64))
            self.training_sequence_length_var.set(str(getattr(self.config, "sequence_length", 128) or 128))
            self.training_min_samples_var.set(str(getattr(self.config, "sequence_min_samples", 520) or 520))
            self.training_hidden_size_var.set(str(getattr(self.config, "sequence_hidden_size", 32) or 32))
            self.foundation_max_windows_var.set(str(getattr(self.config, "next_gen_foundation_max_windows", 96) or 96))
            self.training_amp_var.set(bool(getattr(self.config, "sequence_use_amp", True)))
            self.training_timeframes_var.set(", ".join(getattr(self.config, "sequence_timeframes", []) or []))
            self.rl_risk_algorithm_var.set(str(getattr(self.config, "rl_risk_algorithm", "ppo") or "ppo"))
            self.rl_risk_runtime_var.set(str(getattr(self.config, "rl_risk_runtime", "stable_baselines3") or "stable_baselines3"))
            self.finrl_algorithm_var.set(str(getattr(self.config, "finrl_algorithm", "ppo") or "ppo"))
            self.finrl_runtime_var.set(str(getattr(self.config, "finrl_runtime", "stable_baselines3") or "stable_baselines3"))
            self.regime_detection_method_var.set(str(getattr(self.config, "unsupervised_regime_method", "gmm") or "gmm"))
            self.regime_detection_states_var.set(str(getattr(self.config, "unsupervised_regime_states", 6) or 6))
            self.wsl_mamba2_bridge_enabled_var.set(bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False)))
            self.wsl_mamba2_bridge_auto_start_var.set(bool(getattr(self.config, "wsl_mamba2_bridge_auto_start", False)))
            self.wsl_mamba2_bridge_distro_var.set(str(getattr(self.config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"))
            self.wsl_mamba2_bridge_venv_var.set(str(getattr(self.config, "wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"))
            self.wsl_mamba2_bridge_port_var.set(str(int(getattr(self.config, "wsl_mamba2_bridge_port", 8765) or 8765)))
            self.wsl_mamba2_train_sidecar_var.set(bool(getattr(self.config, "wsl_mamba2_train_sidecar", True)))
            self.wsl_mamba2_blend_weight_var.set(f"{float(getattr(self.config, 'wsl_mamba2_blend_weight', 0.25) or 0.0):.2f}")
            self.mamba3_blend_weight_var.set(f"{float(getattr(self.config, 'mamba3_blend_weight', 0.30) or 0.30):.2f}")
            self._refresh_mamba2_blend_applied_label()
            self._refresh_mamba3_blend_applied_label()
            self._sync_scalper_vars_from_config()
            self._sync_ai_exit_vars_from_config()
            for key, variable in self.layer_toggle_vars.items():
                variable.set(bool(getattr(self.config.layer_toggles, key)))
            self._sync_feature_vars_from_config()

    def _normalize_startup_scenario_master(self) -> None:
            scenario_key = str(getattr(self.config, "selected_stack_scenario", "") or self.stack_scenario_var.get() or "").strip()
            if scenario_key not in self.stack_scenario_lookup:
                return
            self._suppress_session_setting_trace = True
            try:
                scenario = apply_stack_scenario(self.config, scenario_key)
                apply_stack_scenario(self.app.config, scenario_key)
                self.stack_scenario_var.set(scenario.key)
                self._sync_scenario_master_vars_from_config()
            finally:
                self._suppress_session_setting_trace = False

    def _ai_exit_presets(self) -> dict[str, dict[str, object]]:
            return {
                "off_compare": {
                    "title": "OFF / Compare",
                    "enabled": False,
                    "entry_gate": False,
                    "close_management": False,
                    "horizon": 6,
                    "entry_hold": 0.52,
                    "close": 0.42,
                    "force_close": 0.25,
                    "min_profit_atr": 0.25,
                    "note": "AI Exit повністю вимкнений. Найкраще для чесного порівняння базового сигналу.",
                },
                "exit_only": {
                    "title": "Exit only",
                    "enabled": True,
                    "entry_gate": False,
                    "close_management": True,
                    "horizon": 6,
                    "entry_hold": 0.52,
                    "close": 0.42,
                    "force_close": 0.25,
                    "min_profit_atr": 0.25,
                    "note": "Не блокує нові входи, але може раніше закривати слабкі відкриті позиції.",
                },
                "soft_crypto": {
                    "title": "Soft BTC / Crypto",
                    "enabled": True,
                    "entry_gate": True,
                    "close_management": True,
                    "horizon": 4,
                    "entry_hold": 0.47,
                    "close": 0.35,
                    "force_close": 0.18,
                    "min_profit_atr": 0.35,
                    "note": "М'який режим для BTC/crypto: менше шансів заблокувати всі угоди.",
                },
                "balanced": {
                    "title": "Balanced",
                    "enabled": True,
                    "entry_gate": True,
                    "close_management": True,
                    "horizon": 6,
                    "entry_hold": 0.52,
                    "close": 0.42,
                    "force_close": 0.25,
                    "min_profit_atr": 0.25,
                    "note": "Стандартний баланс між захистом і кількістю угод.",
                },
                "strict_capital": {
                    "title": "Strict Capital Protection",
                    "enabled": True,
                    "entry_gate": True,
                    "close_management": True,
                    "horizon": 8,
                    "entry_hold": 0.58,
                    "close": 0.48,
                    "force_close": 0.30,
                    "min_profit_atr": 0.15,
                    "note": "Жорсткий режим: менше угод, більше захисту капіталу.",
                },
                "precision_balanced": {
                    "title": "Precision Balanced 80",
                    "enabled": True,
                    "entry_gate": True,
                    "close_management": True,
                    "horizon": 6,
                    "entry_hold": 0.55,
                    "close": 0.43,
                    "force_close": 0.25,
                    "min_profit_atr": 0.25,
                    "note": "Помірний precision-фільтр: ціль 80%+ win rate без повного знищення кількості угод.",
                },
                "precision_sniper": {
                    "title": "Precision Sniper 85",
                    "enabled": True,
                    "entry_gate": True,
                    "close_management": True,
                    "horizon": 8,
                    "entry_hold": 0.60,
                    "close": 0.46,
                    "force_close": 0.28,
                    "min_profit_atr": 0.20,
                    "note": "Снайперський режим: менше угод, жорсткіший вхід, ціль 85%+ тільки якщо PF і PnL залишаються добрими.",
                },
                "precision_ultra": {
                    "title": "Precision Ultra 92",
                    "enabled": True,
                    "entry_gate": True,
                    "close_management": True,
                    "horizon": 10,
                    "entry_hold": 0.66,
                    "close": 0.50,
                    "force_close": 0.32,
                    "min_profit_atr": 0.12,
                    "note": "Дуже суворий research-режим: приймай тільки якщо є достатньо угод, PF > 1.8 і позитивний monthly PnL.",
                },
            }

    def _ai_exit_preset_choices(self) -> list[str]:
            return [f"{key} — {preset['title']}" for key, preset in self._ai_exit_presets().items()]

    def _selected_ai_exit_preset_key(self) -> str:
            raw_value = str(self.ai_exit_preset_var.get() or "").strip()
            key = raw_value.split(" — ", 1)[0].strip()
            presets = self._ai_exit_presets()
            return key if key in presets else "balanced"

    def _sync_ai_exit_vars_from_config(self) -> None:
            preset_key = str(getattr(self.config, "ai_exit_preset", "balanced") or "balanced")
            if preset_key in self._ai_exit_presets():
                self.ai_exit_preset_var.set(f"{preset_key} — {self._ai_exit_presets()[preset_key]['title']}")
            else:
                self.ai_exit_preset_var.set(preset_key)
            self.ai_exit_entry_gate_var.set(bool(getattr(self.config, "ai_exit_entry_gate_enabled", True)))
            self.ai_exit_close_management_var.set(bool(getattr(self.config, "ai_exit_close_management_enabled", True)))
            self.ai_exit_horizon_bars_var.set(str(int(getattr(self.config, "ai_exit_horizon_bars", 6) or 6)))
            self.ai_exit_entry_hold_threshold_var.set(f"{float(getattr(self.config, 'ai_exit_entry_hold_threshold', 0.52) or 0.52):.2f}")
            self.ai_exit_close_threshold_var.set(f"{float(getattr(self.config, 'ai_exit_close_threshold', 0.42) or 0.42):.2f}")
            self.ai_exit_force_close_threshold_var.set(f"{float(getattr(self.config, 'ai_exit_force_close_threshold', 0.25) or 0.25):.2f}")
            self.ai_exit_min_profit_atr_var.set(f"{float(getattr(self.config, 'ai_exit_min_profit_atr', 0.25) or 0.25):.2f}")

    def _apply_ai_exit_preset(self, preset_key: str | None = None, show_message: bool = True) -> None:
            presets = self._ai_exit_presets()
            key = str(preset_key or self._selected_ai_exit_preset_key()).strip()
            if key not in presets:
                key = "balanced"
            preset = presets[key]
            self.ai_exit_preset_var.set(f"{key} — {preset['title']}")
            enabled = bool(preset["enabled"])
            self.layer_toggle_vars["enable_ai_exit_layer"].set(enabled)
            self.config.layer_toggles.enable_ai_exit_layer = enabled
            self.app.config.layer_toggles.enable_ai_exit_layer = enabled
            self.ai_exit_entry_gate_var.set(bool(preset["entry_gate"]))
            self.ai_exit_close_management_var.set(bool(preset["close_management"]))
            self.ai_exit_horizon_bars_var.set(str(int(preset["horizon"])))
            self.ai_exit_entry_hold_threshold_var.set(f"{float(preset['entry_hold']):.2f}")
            self.ai_exit_close_threshold_var.set(f"{float(preset['close']):.2f}")
            self.ai_exit_force_close_threshold_var.set(f"{float(preset['force_close']):.2f}")
            self.ai_exit_min_profit_atr_var.set(f"{float(preset['min_profit_atr']):.2f}")
            self._sync_ai_exit_settings_to_config()
            self._refresh_backtest_help()
            self._append_log(f"Applied AI Exit preset: {preset['title']} | {preset['note']}")
            if show_message:
                messagebox.showinfo("AI Exit", f"Applied AI Exit preset: {preset['title']}")

    def _sync_ai_exit_settings_to_config(self) -> None:
            preset_key = self._selected_ai_exit_preset_key()
            self.config.ai_exit_preset = preset_key
            self.app.config.ai_exit_preset = preset_key
            self.config.ai_exit_entry_gate_enabled = bool(self.ai_exit_entry_gate_var.get())
            self.app.config.ai_exit_entry_gate_enabled = self.config.ai_exit_entry_gate_enabled
            self.config.ai_exit_close_management_enabled = bool(self.ai_exit_close_management_var.get())
            self.app.config.ai_exit_close_management_enabled = self.config.ai_exit_close_management_enabled
            self.app.risk_manager.ai_exit_entry_gate_enabled = self.config.ai_exit_entry_gate_enabled
            self.app.risk_manager.ai_exit_close_management_enabled = self.config.ai_exit_close_management_enabled
            self.app.mt5_tester.risk_manager.ai_exit_entry_gate_enabled = self.config.ai_exit_entry_gate_enabled
            self.app.mt5_tester.risk_manager.ai_exit_close_management_enabled = self.config.ai_exit_close_management_enabled

            try:
                horizon = int(str(self.ai_exit_horizon_bars_var.get()).strip())
            except (TypeError, ValueError):
                horizon = int(getattr(self.config, "ai_exit_horizon_bars", 6) or 6)
            horizon = max(2, min(horizon, 64))
            self.config.ai_exit_horizon_bars = horizon
            self.app.config.ai_exit_horizon_bars = horizon

            for field_name, variable, min_value, max_value in (
                ("ai_exit_entry_hold_threshold", self.ai_exit_entry_hold_threshold_var, 0.0, 1.0),
                ("ai_exit_close_threshold", self.ai_exit_close_threshold_var, 0.0, 1.0),
                ("ai_exit_force_close_threshold", self.ai_exit_force_close_threshold_var, 0.0, 1.0),
                ("ai_exit_min_profit_atr", self.ai_exit_min_profit_atr_var, 0.0, 10.0),
            ):
                try:
                    parsed_value = float(str(variable.get()).strip())
                except (TypeError, ValueError):
                    continue
                if min_value <= parsed_value <= max_value:
                    setattr(self.config, field_name, parsed_value)
                    setattr(self.app.config, field_name, parsed_value)
                    setattr(self.app.risk_manager, field_name, parsed_value)
                    setattr(self.app.mt5_tester.risk_manager, field_name, parsed_value)

    def _control_center_presets(self) -> dict[str, dict[str, object]]:
            return {
                "truth_tick_replay": {
                    "title": "1. Truth Tick Replay | 100/100",
                    "description": "Найправдивіший контрольний пресет. XAUUSD M15 2026-04-26..2026-05-27: real MT5 ticks=8 915 508, trades=188, winrate=65.43%, PnL=1625.97, PF=4.49, DD=5.05%. Повільніший, але найближчий до реального виконання.",
                    "rating": "100/100 truth",
                    "scenario": "research",
                    "stack_family": "mamba_style",
                    "layer_preset": "deep_hud_stack",
                    "sequence_backend": "multi_arch_stack",
                    "foundation_mode": "timesfm_only",
                    "router": "heuristic",
                    "strict_risk": True,
                    "backtest_engine": "custom_event",
                    "execution_mode": "tick_replay",
                    "execution_tf": "M1",
                    "start_date": "2026-04-26",
                    "end_date": "2026-05-27",
                    "risk_percent": "1.00",
                    "entry_confidence": "0.15",
                    "daily_cap": "0",
                    "max_dd": "0.00",
                    "profit_lock_trigger": "0.00",
                    "profit_lock_giveback": "0.00",
                    "lot_mode": "Auto",
                    "fixed_lot": "0.02",
                    "countertrend_enabled": True,
                    "countertrend_ceiling": "0.35",
                    "countertrend_m15": "0.65",
                    "countertrend_h1": "0.50",
                    "countertrend_atr": "1.10",
                    "bearish_enabled": True,
                    "bearish_score": "5",
                    "bearish_m15": "0.70",
                    "bearish_h1": "0.50",
                    "bearish_atr": "1.05",
                },
                "recommended_m1_replay": {
                    "title": "2. Recommended M1 Replay | 94/100",
                    "description": "Найкращий щоденний баланс точність/швидкість. XAUUSD M15 2026-04-26..2026-05-27: trades=238, winrate=69.75%, PnL=2099.81, PF=5.39, DD=2.73%. Рекомендований default для частих перевірок.",
                    "rating": "94/100 practical",
                    "scenario": "research",
                    "stack_family": "mamba_style",
                    "layer_preset": "deep_hud_stack",
                    "sequence_backend": "multi_arch_stack",
                    "foundation_mode": "timesfm_only",
                    "router": "heuristic",
                    "strict_risk": True,
                    "backtest_engine": "custom_event",
                    "execution_mode": "m1_replay",
                    "execution_tf": "M1",
                    "start_date": "2026-04-26",
                    "end_date": "2026-05-27",
                    "risk_percent": "1.00",
                    "entry_confidence": "0.15",
                    "daily_cap": "0",
                    "max_dd": "0.00",
                    "profit_lock_trigger": "0.00",
                    "profit_lock_giveback": "0.00",
                    "lot_mode": "Auto",
                    "fixed_lot": "0.02",
                    "countertrend_enabled": True,
                    "countertrend_ceiling": "0.35",
                    "countertrend_m15": "0.65",
                    "countertrend_h1": "0.50",
                    "countertrend_atr": "1.10",
                    "bearish_enabled": True,
                    "bearish_score": "5",
                    "bearish_m15": "0.70",
                    "bearish_h1": "0.50",
                    "bearish_atr": "1.05",
                },
                "precision_balanced_80": {
                    "title": "Precision Balanced 80 | target 80%+",
                    "description": "Однокнопковий precision-пресет: ціль win rate 80%+, PF > 1.8, MaxDD до 8%, але без надмірного зменшення кількості угод. Починай саме з нього.",
                    "rating": "precision practical",
                    "scenario": "precision_balanced_80_lab",
                    "stack_family": "mamba2_ssd_lab",
                    "layer_preset": "precision_balanced_80_stack",
                    "sequence_backend": "multi_arch_stack",
                    "foundation_mode": "disabled",
                    "router": "volatility_balance",
                    "strict_risk": True,
                    "backtest_engine": "custom_event",
                    "execution_mode": "m1_replay",
                    "execution_tf": "M1",
                    "risk_percent": "1.00",
                    "entry_confidence": "0.28",
                    "daily_cap": "3",
                    "max_dd": "8.00",
                    "profit_lock_trigger": "12.00",
                    "profit_lock_giveback": "4.00",
                    "lot_mode": "Auto",
                    "fixed_lot": "0.02",
                    "ai_exit_preset": "precision_balanced",
                    "mamba2_blend": "0.20",
                    "countertrend_enabled": True,
                    "countertrend_ceiling": "0.30",
                    "countertrend_m15": "0.70",
                    "countertrend_h1": "0.55",
                    "countertrend_atr": "1.15",
                    "bearish_enabled": True,
                    "bearish_score": "6",
                    "bearish_m15": "0.75",
                    "bearish_h1": "0.55",
                    "bearish_atr": "1.10",
                },
                "precision_sniper_85": {
                    "title": "Precision Sniper 85 | target 85%+",
                    "description": "Суворіший sniper-пресет: менше угод, жорсткіший вхід, daily cap 2. Приймати тільки якщо в місячному тесті PF > 1.8 і позитивний expectancy.",
                    "rating": "precision strict",
                    "scenario": "precision_sniper_85_lab",
                    "stack_family": "mamba2_ssd_lab",
                    "layer_preset": "precision_sniper_85_stack",
                    "sequence_backend": "multi_arch_stack",
                    "foundation_mode": "disabled",
                    "router": "volatility_balance",
                    "strict_risk": True,
                    "backtest_engine": "custom_event",
                    "execution_mode": "m1_replay",
                    "execution_tf": "M1",
                    "risk_percent": "0.75",
                    "entry_confidence": "0.36",
                    "daily_cap": "2",
                    "max_dd": "6.00",
                    "profit_lock_trigger": "10.00",
                    "profit_lock_giveback": "3.00",
                    "lot_mode": "Auto",
                    "fixed_lot": "0.02",
                    "ai_exit_preset": "precision_sniper",
                    "mamba2_blend": "0.15",
                    "countertrend_enabled": True,
                    "countertrend_ceiling": "0.25",
                    "countertrend_m15": "0.80",
                    "countertrend_h1": "0.60",
                    "countertrend_atr": "1.20",
                    "bearish_enabled": True,
                    "bearish_score": "7",
                    "bearish_m15": "0.85",
                    "bearish_h1": "0.65",
                    "bearish_atr": "1.15",
                },
                "precision_ultra_92": {
                    "title": "Precision Ultra 92 | research only",
                    "description": "Найжорсткіший research-пресет: daily cap 1, високі пороги, AI Exit дуже суворий. Не використовуй у live, якщо за місяць мало угод або PnL/PF гірші.",
                    "rating": "precision research",
                    "scenario": "precision_ultra_92_lab",
                    "stack_family": "mamba2_ssd_lab",
                    "layer_preset": "precision_ultra_92_stack",
                    "sequence_backend": "multi_arch_stack",
                    "foundation_mode": "disabled",
                    "router": "volatility_balance",
                    "strict_risk": True,
                    "backtest_engine": "custom_event",
                    "execution_mode": "m1_replay",
                    "execution_tf": "M1",
                    "risk_percent": "0.50",
                    "entry_confidence": "0.45",
                    "daily_cap": "1",
                    "max_dd": "4.00",
                    "profit_lock_trigger": "8.00",
                    "profit_lock_giveback": "2.00",
                    "lot_mode": "Auto",
                    "fixed_lot": "0.01",
                    "ai_exit_preset": "precision_ultra",
                    "mamba2_blend": "0.10",
                    "countertrend_enabled": True,
                    "countertrend_ceiling": "0.20",
                    "countertrend_m15": "0.90",
                    "countertrend_h1": "0.70",
                    "countertrend_atr": "1.30",
                    "bearish_enabled": True,
                    "bearish_score": "8",
                    "bearish_m15": "0.95",
                    "bearish_h1": "0.75",
                    "bearish_atr": "1.25",
                },
                "fast_primary_proxy": {
                    "title": "3. Fast Primary Proxy | 78/100",
                    "description": "Швидкий custom_event без M1/tick execution. XAUUSD M15 2026-04-26..2026-05-27: trades=202, winrate=70.79%, PnL=1977.92, PF=4.26, DD=6.82%. Добре для швидкого чернеткового порівняння, але менш правдивий за tick/M1.",
                    "rating": "78/100 speed",
                    "scenario": "research",
                    "stack_family": "mamba_style",
                    "layer_preset": "deep_hud_stack",
                    "sequence_backend": "multi_arch_stack",
                    "foundation_mode": "timesfm_only",
                    "router": "heuristic",
                    "strict_risk": True,
                    "backtest_engine": "custom_event",
                    "execution_mode": "primary_tf",
                    "execution_tf": "M1",
                    "start_date": "2026-04-26",
                    "end_date": "2026-05-27",
                    "risk_percent": "1.00",
                    "entry_confidence": "0.15",
                    "daily_cap": "0",
                    "max_dd": "0.00",
                    "profit_lock_trigger": "0.00",
                    "profit_lock_giveback": "0.00",
                    "lot_mode": "Auto",
                    "fixed_lot": "0.02",
                    "countertrend_enabled": True,
                    "countertrend_ceiling": "0.35",
                    "countertrend_m15": "0.65",
                    "countertrend_h1": "0.50",
                    "countertrend_atr": "1.10",
                    "bearish_enabled": True,
                    "bearish_score": "5",
                    "bearish_m15": "0.70",
                    "bearish_h1": "0.50",
                    "bearish_atr": "1.05",
                },
                "backtrader_research": {
                    "title": "4. Backtrader Research | 62/100",
                    "description": "Research-only engine для грубого event-driven порівняння сигналів. XAUUSD M15 2026-04-26..2026-05-27: trades=345, winrate=67.83%, PnL=711.02, PF=4.70, DD=1.63%. Не вважати live-правдою, бо немає повної нашої SL/TP/tick логіки.",
                    "rating": "62/100 research",
                    "scenario": "research",
                    "stack_family": "mamba_style",
                    "layer_preset": "deep_hud_stack",
                    "sequence_backend": "multi_arch_stack",
                    "foundation_mode": "timesfm_only",
                    "router": "heuristic",
                    "strict_risk": True,
                    "backtest_engine": "backtrader",
                    "execution_mode": "primary_tf",
                    "execution_tf": "M1",
                    "start_date": "2026-04-26",
                    "end_date": "2026-05-27",
                    "risk_percent": "1.00",
                    "entry_confidence": "0.15",
                    "daily_cap": "0",
                    "max_dd": "0.00",
                    "profit_lock_trigger": "0.00",
                    "profit_lock_giveback": "0.00",
                    "lot_mode": "Auto",
                    "fixed_lot": "0.02",
                    "countertrend_enabled": True,
                    "countertrend_ceiling": "0.35",
                    "countertrend_m15": "0.65",
                    "countertrend_h1": "0.50",
                    "countertrend_atr": "1.10",
                    "bearish_enabled": True,
                    "bearish_score": "5",
                    "bearish_m15": "0.70",
                    "bearish_h1": "0.50",
                    "bearish_atr": "1.05",
                },
                "vectorbt_fast_research": {
                    "title": "5. VectorBT Fast Research | 55/100",
                    "description": "Найшвидший research engine для первинного скринінгу сигналів. XAUUSD M15 2026-04-26..2026-05-27: trades=310, winrate=67.42%, PnL=367.44, PF=3.18, DD=2.62%. Не використовувати як фінальну оцінку прибутку.",
                    "rating": "55/100 research",
                    "scenario": "research",
                    "stack_family": "mamba_style",
                    "layer_preset": "deep_hud_stack",
                    "sequence_backend": "multi_arch_stack",
                    "foundation_mode": "timesfm_only",
                    "router": "heuristic",
                    "strict_risk": True,
                    "backtest_engine": "vectorbt",
                    "execution_mode": "primary_tf",
                    "execution_tf": "M1",
                    "start_date": "2026-04-26",
                    "end_date": "2026-05-27",
                    "risk_percent": "1.00",
                    "entry_confidence": "0.15",
                    "daily_cap": "0",
                    "max_dd": "0.00",
                    "profit_lock_trigger": "0.00",
                    "profit_lock_giveback": "0.00",
                    "lot_mode": "Auto",
                    "fixed_lot": "0.03",
                    "countertrend_enabled": True,
                    "countertrend_ceiling": "0.35",
                    "countertrend_m15": "0.65",
                    "countertrend_h1": "0.50",
                    "countertrend_atr": "1.10",
                    "bearish_enabled": True,
                    "bearish_score": "5",
                    "bearish_m15": "0.70",
                    "bearish_h1": "0.50",
                    "bearish_atr": "1.05",
                },
            }

    def _control_preset_choices(self) -> list[str]:
            return [f"{key} — {preset['title']} — {preset.get('rating', 'unrated')}" for key, preset in self._control_center_presets().items()]

    def _selected_control_preset_key(self) -> str:
            raw_value = self.control_preset_var.get().strip()
            key = raw_value.split(" — ", 1)[0].strip()
            presets = self._control_center_presets()
            return key if key in presets else "recommended_m1_replay"

    def _apply_control_center_preset(self, preset_key: str | None = None) -> None:
            presets = self._control_center_presets()
            key = str(preset_key or self._selected_control_preset_key()).strip()
            if key not in presets:
                key = "recommended_m1_replay"
            preset = presets[key]
            applied_mamba2_blend = max(0.0, min(float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0), 1.0))
            applied_mamba3_blend = max(0.0, min(float(getattr(self.config, "mamba3_blend_weight", 0.30) or 0.30), 1.0))
            self.control_preset_var.set(f"{key} — {preset['title']} — {preset.get('rating', 'unrated')}")

            scenario_key = str(preset.get("scenario", "") or "").strip()
            if scenario_key in self.stack_scenario_lookup:
                self._apply_scenario_key(scenario_key, show_message=False)

            layer_preset_key = str(preset.get("layer_preset", "") or "").strip()
            if layer_preset_key in self.layer_preset_lookup:
                apply_layer_preset(self.config, layer_preset_key)
                apply_layer_preset(self.app.config, layer_preset_key)
                self.config.wsl_mamba2_blend_weight = applied_mamba2_blend
                self.app.config.wsl_mamba2_blend_weight = applied_mamba2_blend
                self.config.mamba3_blend_weight = applied_mamba3_blend
                self.app.config.mamba3_blend_weight = applied_mamba3_blend
                self.config.backtest_mamba3_blend_weight = applied_mamba3_blend
                self.app.config.backtest_mamba3_blend_weight = applied_mamba3_blend

            self._sync_threshold_controls_from_config()
            self.stack_scenario_var.set(scenario_key or self.stack_scenario_var.get())
            self.stack_family_var.set(str(preset.get("stack_family", self.stack_family_var.get())))
            self.layer_preset_var.set(layer_preset_key or self.layer_preset_var.get())
            self.sequence_backend_var.set(str(preset.get("sequence_backend", self.sequence_backend_var.get())))
            self.next_gen_foundation_mode_var.set(str(preset.get("foundation_mode", self.next_gen_foundation_mode_var.get())))
            self.next_gen_router_var.set(str(preset.get("router", self.next_gen_router_var.get())))
            self.next_gen_strict_risk_var.set(bool(preset.get("strict_risk", self.next_gen_strict_risk_var.get())))
            self.backtest_engine_var.set(str(preset.get("backtest_engine", self.backtest_engine_var.get())))
            self.backtest_execution_mode_var.set(str(preset.get("execution_mode", self.backtest_execution_mode_var.get())))
            self.backtest_execution_timeframe_var.set(str(preset.get("execution_tf", self.backtest_execution_timeframe_var.get())))
            self.start_date_var.set(str(preset.get("start_date", self.start_date_var.get())))
            self.end_date_var.set(str(preset.get("end_date", self.end_date_var.get())))
            self.risk_percent_var.set(str(preset.get("risk_percent", self.risk_percent_var.get())))
            self.entry_confidence_threshold_var.set(str(preset.get("entry_confidence", self.entry_confidence_threshold_var.get())))
            if "ml_probability_threshold" in preset:
                self.ml_probability_threshold_var.set(str(preset.get("ml_probability_threshold", self.ml_probability_threshold_var.get())))
            self.max_trades_per_day_var.set(str(preset.get("daily_cap", self.max_trades_per_day_var.get())))
            self.max_drawdown_percent_var.set(str(preset.get("max_dd", self.max_drawdown_percent_var.get())))
            self.profit_lock_trigger_percent_var.set(str(preset.get("profit_lock_trigger", self.profit_lock_trigger_percent_var.get())))
            self.profit_lock_giveback_percent_var.set(str(preset.get("profit_lock_giveback", self.profit_lock_giveback_percent_var.get())))
            self.lot_mode_var.set(str(preset.get("lot_mode", self.lot_mode_var.get())))
            self.fixed_lot_var.set(str(preset.get("fixed_lot", self.fixed_lot_var.get())))
            self.countertrend_buy_filter_enabled_var.set(bool(preset.get("countertrend_enabled", True)))
            self.countertrend_buy_confidence_ceiling_var.set(str(preset.get("countertrend_ceiling", self.countertrend_buy_confidence_ceiling_var.get())))
            self.countertrend_buy_m15_drop_atr_var.set(str(preset.get("countertrend_m15", self.countertrend_buy_m15_drop_atr_var.get())))
            self.countertrend_buy_h1_drop_atr_var.set(str(preset.get("countertrend_h1", self.countertrend_buy_h1_drop_atr_var.get())))
            self.countertrend_buy_atr_expansion_var.set(str(preset.get("countertrend_atr", self.countertrend_buy_atr_expansion_var.get())))
            self.bearish_reversal_sell_enabled_var.set(bool(preset.get("bearish_enabled", True)))
            self.bearish_reversal_sell_min_score_var.set(str(preset.get("bearish_score", self.bearish_reversal_sell_min_score_var.get())))
            self.bearish_reversal_sell_m15_drop_atr_var.set(str(preset.get("bearish_m15", self.bearish_reversal_sell_m15_drop_atr_var.get())))
            self.bearish_reversal_sell_h1_drop_atr_var.set(str(preset.get("bearish_h1", self.bearish_reversal_sell_h1_drop_atr_var.get())))
            self.bearish_reversal_sell_atr_expansion_var.set(str(preset.get("bearish_atr", self.bearish_reversal_sell_atr_expansion_var.get())))
            if "mamba2_blend" in preset:
                blend_text = str(preset.get("mamba2_blend", self.wsl_mamba2_blend_weight_var.get())).strip()
                self.wsl_mamba2_blend_weight_var.set(blend_text)
                try:
                    parsed_blend = max(0.0, min(float(blend_text), 1.0))
                    self.config.wsl_mamba2_blend_weight = parsed_blend
                    self.app.config.wsl_mamba2_blend_weight = parsed_blend
                except (TypeError, ValueError):
                    pass
            if "mamba3_blend" in preset:
                blend_text = str(preset.get("mamba3_blend", self.mamba3_blend_weight_var.get())).strip()
                self.mamba3_blend_weight_var.set(blend_text)
                try:
                    parsed_blend = max(0.0, min(float(blend_text), 1.0))
                    self.config.mamba3_blend_weight = parsed_blend
                    self.app.config.mamba3_blend_weight = parsed_blend
                    self.config.backtest_mamba3_blend_weight = parsed_blend
                    self.app.config.backtest_mamba3_blend_weight = parsed_blend
                except (TypeError, ValueError):
                    pass
            if "ai_exit_preset" in preset:
                self._apply_ai_exit_preset(str(preset["ai_exit_preset"]), show_message=False)

            for toggle_key, variable in self.layer_toggle_vars.items():
                variable.set(bool(getattr(self.config.layer_toggles, toggle_key)))
            self._sync_ai_exit_vars_from_config()
            self._sync_feature_vars_from_config()
            self.wsl_mamba2_blend_weight_var.set(f"{float(getattr(self.config, 'wsl_mamba2_blend_weight', 0.0) or 0.0):.2f}")
            self.mamba3_blend_weight_var.set(f"{float(getattr(self.config, 'mamba3_blend_weight', 0.30) or 0.30):.2f}")
            self._refresh_mamba2_blend_applied_label()
            self._refresh_mamba3_blend_applied_label()
            self._refresh_preset_summary()
            self._refresh_backtest_help()
            self._auto_prepare_mamba2_ssd_runtime("control preset")
            self._auto_prepare_mamba3_runtime("control preset")
            self.status_var.set(f"Applied control preset: {preset['title']}")
            self._append_log(f"Applied control preset: {preset['title']} | {preset['description']}")

    def _normalize_training_quality_preset(self, value: object) -> str:
            preset = str(value or "").strip().lower().replace("-", "_")
            aliases = {
                "quick": "fast",
                "smoke": "fast",
                "quality": "full_quality",
                "full": "full_quality",
                "fullquality": "full_quality",
                "high_quality": "full_quality",
                "top": "top_replay",
                "topreplay": "top_replay",
                "replay": "top_replay",
            }
            preset = aliases.get(preset, preset)
            return preset if preset in TRAINING_QUALITY_PRESETS else "full_quality"

    def _selected_training_quality_preset(self) -> str:
            preset = self._normalize_training_quality_preset(self.training_quality_preset_var.get())
            if self.training_quality_preset_var.get().strip() != preset:
                self.training_quality_preset_var.set(preset)
            return preset

    def _sync_device_var_pair(self, source: str) -> None:
            if getattr(self, "_device_var_sync_in_progress", False):
                return
            self._device_var_sync_in_progress = True
            try:
                if source == "training":
                    normalized = self._normalize_device_choice(self.training_device_var.get())
                    if self.training_device_var.get().strip().lower() != normalized:
                        self.training_device_var.set(normalized)
                    if self.compute_device_var.get().strip().lower() != normalized:
                        self.compute_device_var.set(normalized)
                else:
                    normalized = self._normalize_device_choice(self.compute_device_var.get())
                    if self.compute_device_var.get().strip().lower() != normalized:
                        self.compute_device_var.set(normalized)
                    if self.training_device_var.get().strip().lower() != normalized:
                        self.training_device_var.set(normalized)
            finally:
                self._device_var_sync_in_progress = False
            self._refresh_compute_device_status()

    def _sync_feature_selection_to_config(self) -> None:
            self.config.feature_selection.disabled_groups = [
                key for key, variable in self.feature_group_vars.items() if not bool(variable.get())
            ]
            self.config.feature_selection.disabled_features = [
                key for key, variable in self.feature_vars.items() if not bool(variable.get())
            ]
            self.app.config.feature_selection.disabled_groups = list(self.config.feature_selection.disabled_groups)
            self.app.config.feature_selection.disabled_features = list(self.config.feature_selection.disabled_features)
            self._refresh_feature_summary()
            self._refresh_backtest_help()
            self._refresh_preset_summary()

    def _sync_feature_vars_from_config(self) -> None:
            disabled_groups = set(self.config.feature_selection.disabled_groups)
            disabled_features = set(self.config.feature_selection.disabled_features)
            for group_key, variable in self.feature_group_vars.items():
                variable.set(group_key not in disabled_groups)
            for feature_key, variable in self.feature_vars.items():
                variable.set(feature_key not in disabled_features)

    def _sync_threshold_controls_from_config(self) -> None:
            try:
                entry_confidence = float(getattr(self.config, "entry_confidence_threshold", 0.0) or 0.0)
                self.entry_confidence_threshold_var.set(f"{entry_confidence:.2f}")
            except Exception:
                pass
            try:
                ml_probability = float(getattr(self.config, "ml_probability_threshold", 0.57) or 0.57)
                self.ml_probability_threshold_var.set(f"{ml_probability:.2f}")
            except Exception:
                pass

    def _sync_session_settings_to_config(self) -> None:
            if bool(getattr(self, "_session_sync_in_progress", False)):
                return
            self._session_sync_in_progress = True
            try:
                self.root.after_idle(lambda: setattr(self, "_session_sync_in_progress", False))
            except Exception:
                pass
            self._sync_selected_symbols_to_config()

            self.config.symbol_search_filter = self.search_var.get().strip()
            self.app.config.symbol_search_filter = self.config.symbol_search_filter
            self.config.mt5_server = self.mt5_server_var.get().strip()
            self.app.config.mt5_server = self.config.mt5_server
            try:
                mt5_login = int(str(self.mt5_login_var.get()).strip())
            except (TypeError, ValueError):
                mt5_login = int(getattr(self.config, "mt5_login", 0) or 0)
            self.config.mt5_login = mt5_login
            self.app.config.mt5_login = mt5_login
            self.config.mt5_password = self.mt5_password_var.get().strip()
            self.app.config.mt5_password = self.config.mt5_password
            terminal_path = self.mt5_terminal_path_var.get().strip()
            tester_terminal_path = self.mt5_tester_terminal_path_var.get().strip()
            if terminal_path:
                self.config.terminal_path = terminal_path
                self.app.config.terminal_path = terminal_path
            self.config.tester_terminal_path = tester_terminal_path or None
            self.app.config.tester_terminal_path = tester_terminal_path or None

            stack_family = self.stack_family_var.get().strip().lower() or "current"
            stack_family = canonical_stack_family(stack_family)
            if stack_family not in STACK_FAMILY_CHOICES:
                stack_family = "current"
            self.config.stack_family = stack_family
            self.app.config.stack_family = stack_family
            self.config.selected_stack_scenario = self.stack_scenario_var.get().strip() or "safe"
            self.app.config.selected_stack_scenario = self.config.selected_stack_scenario

            timeframe = self.timeframe_var.get().strip().upper()
            if timeframe:
                self.config.timeframe = timeframe
                self.app.config.timeframe = timeframe

            self.config.backtest_start_date = self.start_date_var.get().strip()
            self.app.config.backtest_start_date = self.config.backtest_start_date
            self.config.backtest_end_date = self.end_date_var.get().strip()
            self.app.config.backtest_end_date = self.config.backtest_end_date
            self.config.training_start_date = self.training_start_date_var.get().strip()
            self.app.config.training_start_date = self.config.training_start_date
            self.config.training_end_date = self.training_end_date_var.get().strip()
            self.app.config.training_end_date = self.config.training_end_date
            quality_preset = self._selected_training_quality_preset()
            self.config.training_quality_preset = quality_preset
            self.config.training_quality_mode = ""
            self.app.config.training_quality_preset = quality_preset
            self.app.config.training_quality_mode = ""
            clean_retrain = bool(getattr(self, "clean_retrain_var", tk.BooleanVar(value=False)).get())
            for config_obj in (self.config, self.app.config):
                config_obj.clean_retrain_enabled = clean_retrain
                config_obj.clean_retrain_force_new_version = True
                config_obj.clean_retrain_ignore_existing_artifacts = clean_retrain
                config_obj.clean_retrain_rebuild_feature_contract = clean_retrain
                config_obj.clean_retrain_block_activation_until_gates = clean_retrain
            router_mode = self.next_gen_router_var.get().strip().lower() or "heuristic"
            if router_mode not in {"heuristic", "trend_strength", "volatility_balance", "disabled"}:
                router_mode = "heuristic"
            self.config.next_gen_router_mode = router_mode
            self.app.config.next_gen_router_mode = router_mode
            foundation_mode = self.next_gen_foundation_mode_var.get().strip().lower() or "all"
            if foundation_mode not in {"all", "timesfm_only", "chronos_only", "chronos2_only", "moirai_only", "timesfm_chronos", "timesfm_chronos2", "timesfm_moirai", "chronos_moirai", "chronos2_moirai", "disabled"}:
                foundation_mode = "all"
            self.config.next_gen_foundation_mode = foundation_mode
            self.app.config.next_gen_foundation_mode = foundation_mode
            experimental_runtime = self.experimental_foundation_runtime_var.get().strip().lower() or "disabled"
            if experimental_runtime not in set(self.experimental_foundation_runtime_choices):
                experimental_runtime = "disabled"
            self.config.experimental_foundation_runtime = experimental_runtime
            self.app.config.experimental_foundation_runtime = experimental_runtime
            external_model_env_root = self.external_model_env_root_var.get().strip()
            if external_model_env_root:
                self.config.external_model_env_root = external_model_env_root
                self.app.config.external_model_env_root = external_model_env_root
            self.config.wsl_mamba2_bridge_enabled = bool(self.wsl_mamba2_bridge_enabled_var.get())
            self.app.config.wsl_mamba2_bridge_enabled = bool(self.wsl_mamba2_bridge_enabled_var.get())
            self.config.wsl_mamba2_bridge_auto_start = bool(self.wsl_mamba2_bridge_auto_start_var.get())
            self.app.config.wsl_mamba2_bridge_auto_start = bool(self.wsl_mamba2_bridge_auto_start_var.get())
            self.config.wsl_mamba2_bridge_distro = self.wsl_mamba2_bridge_distro_var.get().strip() or "Ubuntu-24.04"
            self.app.config.wsl_mamba2_bridge_distro = self.config.wsl_mamba2_bridge_distro
            self.config.wsl_mamba2_bridge_venv_path = self.wsl_mamba2_bridge_venv_var.get().strip() or "~/.venvs/mamba2_bot"
            self.app.config.wsl_mamba2_bridge_venv_path = self.config.wsl_mamba2_bridge_venv_path
            try:
                bridge_port = int(self.wsl_mamba2_bridge_port_var.get().strip())
            except (TypeError, ValueError):
                bridge_port = int(getattr(self.config, "wsl_mamba2_bridge_port", 8765) or 8765)
            bridge_port = max(1024, min(65535, bridge_port))
            self.wsl_mamba2_bridge_port_var.set(str(bridge_port))
            self.config.wsl_mamba2_bridge_port = bridge_port
            self.app.config.wsl_mamba2_bridge_port = bridge_port
            self.config.wsl_mamba2_train_sidecar = bool(self.wsl_mamba2_train_sidecar_var.get())
            self.app.config.wsl_mamba2_train_sidecar = bool(self.wsl_mamba2_train_sidecar_var.get())
            mamba2_ssd_context = (
                stack_family == "mamba2_ssd_lab"
                or experimental_runtime == "mamba2_ssd_wsl"
                or "mamba2_ssd" in self.config.selected_stack_scenario.strip().lower()
            )
            mamba3_context = (
                stack_family == "mamba3_lab"
                or experimental_runtime == "mamba3_ssm_linux"
                or "mamba3" in self.config.selected_stack_scenario.strip().lower()
                or "mamba3" in str(getattr(self.config, "selected_layer_preset", "") or "").strip().lower()
            )
            if mamba2_ssd_context:
                self.experimental_foundation_runtime_var.set("mamba2_ssd_wsl")
                self.wsl_mamba2_bridge_enabled_var.set(True)
                self.wsl_mamba2_bridge_auto_start_var.set(True)
                self.wsl_mamba2_train_sidecar_var.set(True)
                self.config.experimental_foundation_runtime = "mamba2_ssd_wsl"
                self.app.config.experimental_foundation_runtime = "mamba2_ssd_wsl"
                self.config.wsl_mamba2_bridge_enabled = True
                self.app.config.wsl_mamba2_bridge_enabled = True
                self.config.wsl_mamba2_bridge_auto_start = True
                self.app.config.wsl_mamba2_bridge_auto_start = True
                self.config.wsl_mamba2_train_sidecar = True
                self.app.config.wsl_mamba2_train_sidecar = True
            if mamba3_context:
                self.experimental_foundation_runtime_var.set("mamba3_ssm_linux")
                self.config.experimental_foundation_runtime = "mamba3_ssm_linux"
                self.app.config.experimental_foundation_runtime = "mamba3_ssm_linux"
                self.config.linux_mamba3_bridge_enabled = True
                self.app.config.linux_mamba3_bridge_enabled = True
                self.config.linux_mamba3_bridge_auto_start = True
                self.app.config.linux_mamba3_bridge_auto_start = True
                self.config.linux_mamba3_train_sidecar = True
                self.app.config.linux_mamba3_train_sidecar = True
                self.config.wsl_mamba2_bridge_enabled = False
                self.app.config.wsl_mamba2_bridge_enabled = False
                self.config.wsl_mamba2_bridge_auto_start = False
                self.app.config.wsl_mamba2_bridge_auto_start = False
                self.config.wsl_mamba2_train_sidecar = False
                self.app.config.wsl_mamba2_train_sidecar = False
                self.wsl_mamba2_bridge_enabled_var.set(False)
                self.wsl_mamba2_bridge_auto_start_var.set(False)
                self.wsl_mamba2_train_sidecar_var.set(False)
            applied_mamba2_blend = max(0.0, min(float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0), 1.0))
            self.config.wsl_mamba2_blend_weight = applied_mamba2_blend
            self.app.config.wsl_mamba2_blend_weight = applied_mamba2_blend
            self._refresh_mamba2_blend_applied_label()
            try:
                applied_mamba3_blend = max(0.0, min(float(self.mamba3_blend_weight_var.get().strip().replace(",", ".")), 1.0))
            except (TypeError, ValueError):
                applied_mamba3_blend = max(0.0, min(float(getattr(self.config, "mamba3_blend_weight", 0.30) or 0.30), 1.0))
            self.mamba3_blend_weight_var.set(f"{applied_mamba3_blend:.2f}")
            self.config.mamba3_blend_weight = applied_mamba3_blend
            self.app.config.mamba3_blend_weight = applied_mamba3_blend
            self.config.backtest_mamba3_blend_weight = applied_mamba3_blend
            self.app.config.backtest_mamba3_blend_weight = applied_mamba3_blend
            self._refresh_mamba3_blend_applied_label()
            resolved_sources = self.config.resolved_next_gen_foundation_sources()
            self.config.next_gen_foundation_sources = list(resolved_sources)
            self.app.config.next_gen_foundation_sources = list(resolved_sources)
            self.config.next_gen_use_foundation_features = foundation_mode != "disabled"
            self.app.config.next_gen_use_foundation_features = foundation_mode != "disabled"
            self.config.next_gen_use_strict_risk_layer = bool(self.next_gen_strict_risk_var.get())
            self.app.config.next_gen_use_strict_risk_layer = bool(self.next_gen_strict_risk_var.get())
            self.config.next_gen_use_regime_router = router_mode != "disabled"
            self.app.config.next_gen_use_regime_router = router_mode != "disabled"

            lot_mode = self.lot_mode_var.get().strip().lower()
            if lot_mode in {"auto", "fixed"}:
                self.config.backtest_lot_mode = lot_mode
                self.app.config.backtest_lot_mode = lot_mode
            backtest_engine = self.backtest_engine_var.get().strip().lower() or "custom_event"
            if backtest_engine not in {"custom_event", "vectorbt", "backtrader"}:
                backtest_engine = "custom_event"
                self.backtest_engine_var.set(backtest_engine)
            self.config.backtest_engine = backtest_engine
            self.app.config.backtest_engine = backtest_engine
            execution_mode = self.backtest_execution_mode_var.get().strip().lower() or "m1_replay"
            if execution_mode not in {"m1_replay", "primary_tf", "tick_replay"}:
                execution_mode = "m1_replay"
                self.backtest_execution_mode_var.set(execution_mode)
            execution_timeframe = self.backtest_execution_timeframe_var.get().strip().upper() or "M1"
            if execution_timeframe not in {"M1", "M5", "M15"}:
                execution_timeframe = "M1"
                self.backtest_execution_timeframe_var.set(execution_timeframe)
            self.config.backtest_execution_mode = execution_mode
            self.app.config.backtest_execution_mode = execution_mode
            self.config.backtest_execution_timeframe = execution_timeframe
            self.app.config.backtest_execution_timeframe = execution_timeframe
            close_on_flat = bool(self.backtest_close_on_flat_var.get())
            self.config.backtest_close_on_flat_signal = close_on_flat
            self.app.config.backtest_close_on_flat_signal = close_on_flat
            if hasattr(self.app, "mt5_tester"):
                self.app.mt5_tester.close_on_flat_signal = close_on_flat

            try:
                risk_percent = float(self.risk_percent_var.get().strip())
            except (TypeError, ValueError):
                risk_percent = None
            if risk_percent is not None and 0 < risk_percent <= 100:
                risk_fraction = risk_percent / 100.0
                self.config.risk_per_trade = risk_fraction
                self.app.config.risk_per_trade = risk_fraction
                self.app.risk_manager.risk_per_trade = risk_fraction
                self.app.mt5_tester.risk_manager.risk_per_trade = risk_fraction

            try:
                max_trades_per_day = int(self.max_trades_per_day_var.get().strip())
            except (TypeError, ValueError):
                max_trades_per_day = None
            if max_trades_per_day is not None and max_trades_per_day >= 0:
                self.config.max_trades_per_day = max_trades_per_day
                self.app.config.max_trades_per_day = max_trades_per_day
                self.app.risk_manager.max_trades_per_day = max_trades_per_day
                self.app.mt5_tester.risk_manager.max_trades_per_day = max_trades_per_day

            try:
                max_drawdown_percent = float(self.max_drawdown_percent_var.get().strip())
            except (TypeError, ValueError):
                max_drawdown_percent = None
            if max_drawdown_percent is not None and 0 <= max_drawdown_percent <= 100:
                max_drawdown_fraction = max_drawdown_percent / 100.0
                self.config.max_drawdown = max_drawdown_fraction
                self.app.config.max_drawdown = max_drawdown_fraction
                self.app.risk_manager.max_drawdown = max_drawdown_fraction
                self.app.mt5_tester.risk_manager.max_drawdown = max_drawdown_fraction

            try:
                profit_lock_trigger_percent = float(self.profit_lock_trigger_percent_var.get().strip())
            except (TypeError, ValueError):
                profit_lock_trigger_percent = None
            if profit_lock_trigger_percent is not None and 0 <= profit_lock_trigger_percent <= 100:
                profit_lock_trigger_fraction = profit_lock_trigger_percent / 100.0
                self.config.profit_lock_trigger = profit_lock_trigger_fraction
                self.app.config.profit_lock_trigger = profit_lock_trigger_fraction
                self.app.risk_manager.profit_lock_trigger = profit_lock_trigger_fraction
                self.app.mt5_tester.risk_manager.profit_lock_trigger = profit_lock_trigger_fraction

            try:
                profit_lock_giveback_percent = float(self.profit_lock_giveback_percent_var.get().strip())
            except (TypeError, ValueError):
                profit_lock_giveback_percent = None
            if profit_lock_giveback_percent is not None and 0 <= profit_lock_giveback_percent <= 100:
                profit_lock_giveback_fraction = profit_lock_giveback_percent / 100.0
                self.config.profit_lock_giveback = profit_lock_giveback_fraction
                self.app.config.profit_lock_giveback = profit_lock_giveback_fraction
                self.app.risk_manager.profit_lock_giveback = profit_lock_giveback_fraction
                self.app.mt5_tester.risk_manager.profit_lock_giveback = profit_lock_giveback_fraction

            try:
                entry_confidence_threshold = float(self.entry_confidence_threshold_var.get().strip())
            except (TypeError, ValueError):
                entry_confidence_threshold = None
            if entry_confidence_threshold is not None and 0 <= entry_confidence_threshold <= 1:
                self.config.entry_confidence_threshold = entry_confidence_threshold
                self.app.config.entry_confidence_threshold = entry_confidence_threshold
                self.app.risk_manager.entry_confidence_threshold = entry_confidence_threshold
                self.app.mt5_tester.risk_manager.entry_confidence_threshold = entry_confidence_threshold

            try:
                ml_probability_threshold = float(self.ml_probability_threshold_var.get().strip())
            except (TypeError, ValueError):
                ml_probability_threshold = None
            if ml_probability_threshold is not None and 0 <= ml_probability_threshold <= 1:
                self.config.ml_probability_threshold = ml_probability_threshold
                self.app.config.ml_probability_threshold = ml_probability_threshold
                for meta_model in (
                    getattr(self.app, "meta_model", None),
                    getattr(getattr(self.app, "mt5_tester", None), "meta_model", None),
                ):
                    if meta_model is not None and hasattr(meta_model, "probability_threshold"):
                        try:
                            meta_model.probability_threshold = ml_probability_threshold
                        except Exception:
                            pass

            top_down_mode = self.top_down_gate_mode_var.get().strip().lower() or "soft"
            if top_down_mode not in {"audit", "soft", "strict", "disabled"}:
                top_down_mode = "soft"
                self.top_down_gate_mode_var.set(top_down_mode)
            top_down_timeframes = [
                part.strip().upper()
                for part in self.top_down_gate_timeframes_var.get().replace(";", ",").split(",")
                if part.strip()
            ]
            deduped_top_down_timeframes: list[str] = []
            for timeframe_value in top_down_timeframes:
                if timeframe_value not in deduped_top_down_timeframes:
                    deduped_top_down_timeframes.append(timeframe_value)
            if not deduped_top_down_timeframes:
                deduped_top_down_timeframes = ["D1", "H4", "H1"]
            try:
                top_down_min_agreement = int(str(self.top_down_gate_min_agreement_var.get()).strip())
            except (TypeError, ValueError):
                top_down_min_agreement = int(getattr(self.config, "top_down_gate_min_agreement", 2) or 2)
            top_down_min_agreement = max(1, min(top_down_min_agreement, len(deduped_top_down_timeframes)))
            self.top_down_gate_timeframes_var.set(", ".join(deduped_top_down_timeframes))
            self.top_down_gate_min_agreement_var.set(str(top_down_min_agreement))
            self.config.top_down_gate_enabled = bool(self.top_down_gate_enabled_var.get()) and top_down_mode != "disabled"
            self.app.config.top_down_gate_enabled = self.config.top_down_gate_enabled
            self.config.top_down_gate_mode = top_down_mode
            self.app.config.top_down_gate_mode = top_down_mode
            self.config.top_down_gate_timeframes = list(deduped_top_down_timeframes)
            self.app.config.top_down_gate_timeframes = list(deduped_top_down_timeframes)
            self.config.top_down_gate_min_agreement = top_down_min_agreement
            self.app.config.top_down_gate_min_agreement = top_down_min_agreement

            self.config.countertrend_buy_filter_enabled = bool(self.countertrend_buy_filter_enabled_var.get())
            self.app.config.countertrend_buy_filter_enabled = self.config.countertrend_buy_filter_enabled
            self.config.bearish_reversal_sell_enabled = bool(self.bearish_reversal_sell_enabled_var.get())
            self.app.config.bearish_reversal_sell_enabled = self.config.bearish_reversal_sell_enabled

            bounded_float_fields = (
                ("countertrend_buy_confidence_ceiling", self.countertrend_buy_confidence_ceiling_var.get(), 0.0, 1.0),
                ("countertrend_buy_m15_drop_atr", self.countertrend_buy_m15_drop_atr_var.get(), 0.0, 10.0),
                ("countertrend_buy_h1_drop_atr", self.countertrend_buy_h1_drop_atr_var.get(), 0.0, 10.0),
                ("countertrend_buy_atr_expansion", self.countertrend_buy_atr_expansion_var.get(), 0.1, 10.0),
                ("bearish_reversal_sell_m15_drop_atr", self.bearish_reversal_sell_m15_drop_atr_var.get(), 0.0, 10.0),
                ("bearish_reversal_sell_h1_drop_atr", self.bearish_reversal_sell_h1_drop_atr_var.get(), 0.0, 10.0),
                ("bearish_reversal_sell_atr_expansion", self.bearish_reversal_sell_atr_expansion_var.get(), 0.1, 10.0),
            )
            for field_name, raw_value, min_value, max_value in bounded_float_fields:
                try:
                    parsed_value = float(str(raw_value).strip())
                except (TypeError, ValueError):
                    continue
                if min_value <= parsed_value <= max_value:
                    setattr(self.config, field_name, parsed_value)
                    setattr(self.app.config, field_name, parsed_value)

            try:
                bearish_min_score = int(str(self.bearish_reversal_sell_min_score_var.get()).strip())
            except (TypeError, ValueError):
                bearish_min_score = None
            if bearish_min_score is not None and 1 <= bearish_min_score <= 10:
                self.config.bearish_reversal_sell_min_score = bearish_min_score
                self.app.config.bearish_reversal_sell_min_score = bearish_min_score

            self.config.dry_run = bool(self.dry_run_var.get())
            self.app.config.dry_run = self.config.dry_run
            self.config.backtest_forward_mode = bool(self.strict_forward_mode_var.get())
            self.app.config.backtest_forward_mode = self.config.backtest_forward_mode
            self.config.live_entry_on_new_bar_only = bool(self.live_entry_on_new_bar_var.get())
            self.app.config.live_entry_on_new_bar_only = self.config.live_entry_on_new_bar_only
            self.config.live_market_hours_enforced = bool(self.live_market_hours_enforced_var.get())
            self.app.config.live_market_hours_enforced = self.config.live_market_hours_enforced
            self.config.live_manage_positions_intrabar = bool(self.live_manage_intrabar_var.get())
            self.app.config.live_manage_positions_intrabar = self.config.live_manage_positions_intrabar
            self._sync_ai_exit_settings_to_config()
            self.config.auto_resume_live_after_disconnect = bool(self.auto_resume_live_after_disconnect_var.get())
            self.app.config.auto_resume_live_after_disconnect = self.config.auto_resume_live_after_disconnect
            self.config.auto_launch_and_resume_live_on_windows_startup = bool(self.auto_launch_and_resume_live_on_windows_startup_var.get())
            self.app.config.auto_launch_and_resume_live_on_windows_startup = self.config.auto_launch_and_resume_live_on_windows_startup
            self._refresh_live_automation_status()
            self.config.gann.enabled = bool(self.layer_toggle_vars["enable_gann_layer"].get())
            self.app.config.gann.enabled = self.config.gann.enabled
            gann_mode = self.gann_mode_var.get().strip().lower() or "off"
            if gann_mode not in {"off", "standalone", "stacked"}:
                gann_mode = "off"
            if self.config.gann.enabled and gann_mode == "off":
                gann_mode = "stacked"
                self.gann_mode_var.set(gann_mode)
            self.config.gann.mode = gann_mode
            self.app.config.gann.mode = gann_mode
            normalized_modules = [
                module
                for module in (item.strip().lower() for item in self.gann_modules_var.get().split(","))
                if module in {"time_price", "geometry", "cycles", "events"}
            ]
            if not normalized_modules:
                normalized_modules = ["time_price", "geometry"]
            self.config.gann.modules = list(normalized_modules)
            self.app.config.gann.modules = list(normalized_modules)
            try:
                gann_weight = float(self.gann_weight_var.get().strip())
            except (TypeError, ValueError):
                gann_weight = float(self.config.gann.weight)
            self.config.gann.weight = max(gann_weight, 0.0)
            self.app.config.gann.weight = self.config.gann.weight

            sequence_backend = self.sequence_backend_var.get().strip() or "torch_lstm"
            self.config.sequence_backend = sequence_backend
            self.app.config.sequence_backend = sequence_backend
            compute_device = self._normalize_device_choice(self.compute_device_var.get() or self.training_device_var.get())
            self.compute_device_var.set(compute_device)
            self.training_device_var.set(compute_device)
            self.config.training_device = compute_device
            self.config.sequence_device = compute_device
            self.config.next_gen_foundation_device = compute_device
            self.app.config.training_device = compute_device
            self.app.config.sequence_device = compute_device
            self.app.config.next_gen_foundation_device = compute_device
            self.config.sequence_use_amp = bool(self.training_amp_var.get())
            self.app.config.sequence_use_amp = bool(self.training_amp_var.get())
            self.config.selected_layer_preset = self.layer_preset_var.get().strip() or "legacy_safe"
            self.app.config.selected_layer_preset = self.config.selected_layer_preset
            for field_name, variable, allowed in (
                ("rl_risk_algorithm", self.rl_risk_algorithm_var, {"ppo", "sac", "td3", "dreamerv3"}),
                ("rl_risk_runtime", self.rl_risk_runtime_var, {"stable_baselines3", "ray_rllib"}),
                ("finrl_algorithm", self.finrl_algorithm_var, {"ppo", "sac", "td3", "dreamerv3"}),
                ("finrl_runtime", self.finrl_runtime_var, {"stable_baselines3", "ray_rllib"}),
                ("unsupervised_regime_method", self.regime_detection_method_var, {"gmm", "bayesian_switching", "kmeans", "clustering", "hmm", "hdbscan"}),
            ):
                value = str(variable.get() or "").strip().lower()
                if value not in allowed:
                    if field_name.endswith("algorithm"):
                        value = "ppo"
                    elif field_name.endswith("runtime"):
                        value = "stable_baselines3"
                    else:
                        value = "gmm"
                    variable.set(value)
                setattr(self.config, field_name, value)
                setattr(self.app.config, field_name, value)
            try:
                regime_states = int(str(self.regime_detection_states_var.get()).strip())
            except (TypeError, ValueError):
                regime_states = int(getattr(self.config, "unsupervised_regime_states", 6) or 6)
            regime_states = max(2, min(regime_states, 12))
            self.config.unsupervised_regime_states = regime_states
            self.app.config.unsupervised_regime_states = regime_states
            scalper_enabled = bool(self.scalper_enabled_var.get())
            try:
                model_feature_columns = list(getattr(getattr(self.app, "meta_model", None), "model_feature_columns", []) or [])
            except Exception:
                model_feature_columns = []
            if any(str(column).startswith("scalper_") for column in model_feature_columns):
                scalper_enabled = True
                self.scalper_enabled_var.set(True)
            self.layer_toggle_vars["enable_ai_scalper_layer"].set(scalper_enabled)
            self.config.layer_toggles.enable_ai_scalper_layer = scalper_enabled
            self.app.config.layer_toggles.enable_ai_scalper_layer = scalper_enabled
            scalper_float_fields = (
                ("scalper_confidence_threshold", self.scalper_confidence_threshold_var.get(), 0.0, 1.0),
                ("scalper_max_spread_points", self.scalper_max_spread_points_var.get(), 0.0, 100000.0),
                ("scalper_min_displacement_atr", self.scalper_min_displacement_atr_var.get(), 0.0, 10.0),
                ("scalper_min_volatility_compression", self.scalper_min_volatility_compression_var.get(), 0.0, 1.0),
                ("adaptive_scalper_min_score", self.adaptive_scalper_min_score_var.get(), 0.0, 1.0),
                ("scalper_stop_atr_multiple", self.scalper_stop_atr_multiple_var.get(), 0.05, 10.0),
                ("scalper_take_profit_atr_multiple", self.scalper_take_profit_atr_multiple_var.get(), 0.05, 20.0),
                ("scalper_trailing_atr_multiple", self.scalper_trailing_atr_multiple_var.get(), 0.0, 10.0),
            )
            for field_name, raw_value, min_value, max_value in scalper_float_fields:
                try:
                    parsed_value = float(str(raw_value).strip())
                except (TypeError, ValueError):
                    continue
                if min_value <= parsed_value <= max_value:
                    setattr(self.config, field_name, parsed_value)
                    setattr(self.app.config, field_name, parsed_value)
            scalper_session = self.scalper_session_filter_var.get().strip().lower() or "london_ny"
            if scalper_session not in {"london_ny", "any"}:
                scalper_session = "london_ny"
            self.config.scalper_session_filter = scalper_session
            self.app.config.scalper_session_filter = scalper_session
            self.config.scalper_allow_signal_override = bool(self.scalper_allow_signal_override_var.get())
            self.app.config.scalper_allow_signal_override = self.config.scalper_allow_signal_override
            self.config.scalper_use_rl_constraints = bool(self.scalper_use_rl_constraints_var.get())
            self.app.config.scalper_use_rl_constraints = self.config.scalper_use_rl_constraints
            self.config.adaptive_scalper_enabled = bool(self.adaptive_scalper_enabled_var.get())
            self.app.config.adaptive_scalper_enabled = self.config.adaptive_scalper_enabled
            if bool(self.scalper_enabled_var.get()):
                self.layer_toggle_vars["enable_rl_risk_service"].set(self.config.scalper_use_rl_constraints)
                self.config.layer_toggles.enable_rl_risk_service = self.config.scalper_use_rl_constraints
                self.app.config.layer_toggles.enable_rl_risk_service = self.config.scalper_use_rl_constraints
            self._refresh_scalper_status()

            int_fields = (
                ("history_bars", self.bars_var.get()),
                ("refresh_seconds", self.refresh_var.get()),
            )
            for field_name, raw_value in int_fields:
                try:
                    parsed_value = int(str(raw_value).strip())
                except (TypeError, ValueError):
                    continue
                if parsed_value > 0:
                    setattr(self.config, field_name, parsed_value)
                    setattr(self.app.config, field_name, parsed_value)

            try:
                parsed_daily_cap = int(str(self.max_trades_per_day_var.get()).strip())
            except (TypeError, ValueError):
                parsed_daily_cap = None
            if parsed_daily_cap is not None and parsed_daily_cap >= 0:
                self.config.max_trades_per_day = parsed_daily_cap
                self.app.config.max_trades_per_day = parsed_daily_cap

            float_fields = (
                ("backtest_initial_deposit", self.initial_deposit_var.get()),
                ("backtest_fixed_lot", self.fixed_lot_var.get()),
            )
            for field_name, raw_value in float_fields:
                try:
                    parsed_value = float(str(raw_value).strip())
                except (TypeError, ValueError):
                    continue
                if parsed_value > 0:
                    setattr(self.config, field_name, parsed_value)
                    setattr(self.app.config, field_name, parsed_value)

            training_int_fields = (
                ("sequence_epochs", self.training_epochs_var.get()),
                ("sequence_batch_size", self.training_batch_var.get()),
                ("sequence_gpu_batch_size", self.training_gpu_batch_var.get()),
                ("sequence_cpu_batch_size", self.training_cpu_batch_var.get()),
                ("sequence_length", self.training_sequence_length_var.get()),
                ("sequence_min_samples", self.training_min_samples_var.get()),
                ("sequence_hidden_size", self.training_hidden_size_var.get()),
                ("next_gen_foundation_max_windows", self.foundation_max_windows_var.get()),
            )
            for field_name, raw_value in training_int_fields:
                try:
                    parsed_value = int(str(raw_value).strip())
                except (TypeError, ValueError):
                    continue
                if parsed_value > 0:
                    setattr(self.config, field_name, parsed_value)
                    setattr(self.app.config, field_name, parsed_value)

            if mamba2_ssd_context:
                # Single-model Mamba-2 SSD training should use the full WSL sidecar path,
                # not the quick cached-dataset profile used by old unattended tests.
                self.next_gen_foundation_mode_var.set("disabled")
                for config_obj in (self.config, self.app.config):
                    config_obj.next_gen_foundation_mode = "disabled"
                    config_obj.next_gen_use_foundation_features = False
                    config_obj.next_gen_foundation_sources = []
                    config_obj.experimental_foundation_runtime = "mamba2_ssd_wsl"
                    config_obj.wsl_mamba2_bridge_enabled = True
                    config_obj.wsl_mamba2_bridge_auto_start = True
                    config_obj.wsl_mamba2_train_sidecar = True
                    if hasattr(config_obj, "wsl_mamba2_full_training_enabled"):
                        config_obj.wsl_mamba2_full_training_enabled = True
                    if hasattr(config_obj, "wsl_mamba2_full_training_use_source_rows"):
                        config_obj.wsl_mamba2_full_training_use_source_rows = True
                    if hasattr(config_obj, "wsl_mamba2_min_full_windows"):
                        config_obj.wsl_mamba2_min_full_windows = max(int(getattr(config_obj, "wsl_mamba2_min_full_windows", 0) or 0), 30000)
                    desired_mamba2_epochs = min(max(int(getattr(config_obj, "sequence_epochs", 20) or 20), 1), 20)
                    if hasattr(config_obj, "sequence_epochs"):
                        config_obj.sequence_epochs = desired_mamba2_epochs
                    if hasattr(config_obj, "wsl_mamba2_min_full_epochs"):
                        config_obj.wsl_mamba2_min_full_epochs = min(12, desired_mamba2_epochs)
                    if hasattr(config_obj, "wsl_mamba2_training_epochs"):
                        config_obj.wsl_mamba2_training_epochs = desired_mamba2_epochs
                    if hasattr(config_obj, "wsl_mamba2_training_batch_size"):
                        config_obj.wsl_mamba2_training_batch_size = max(int(getattr(config_obj, "wsl_mamba2_training_batch_size", 0) or 0), 64)
                    if hasattr(config_obj, "wsl_mamba2_training_d_model"):
                        config_obj.wsl_mamba2_training_d_model = max(int(getattr(config_obj, "wsl_mamba2_training_d_model", 0) or 0), 256)

            if bool(locals().get("mamba3_context", False)):
                institutional_mamba3 = "institutional" in self.config.selected_stack_scenario.strip().lower()
                self.next_gen_foundation_mode_var.set("all" if institutional_mamba3 else "disabled")
                for config_obj in (self.config, self.app.config):
                    config_obj.next_gen_foundation_mode = "all" if institutional_mamba3 else "disabled"
                    config_obj.next_gen_use_foundation_features = institutional_mamba3
                    config_obj.next_gen_foundation_sources = ["timesfm", "chronos", "moirai"] if institutional_mamba3 else []
                    config_obj.experimental_foundation_runtime = "mamba3_ssm_linux"
                    config_obj.linux_mamba3_bridge_enabled = True
                    config_obj.linux_mamba3_bridge_auto_start = True
                    config_obj.linux_mamba3_train_sidecar = True
                    config_obj.wsl_mamba2_bridge_enabled = False
                    config_obj.wsl_mamba2_bridge_auto_start = False
                    config_obj.wsl_mamba2_train_sidecar = False
                    if hasattr(config_obj, "linux_mamba3_training_epochs"):
                        max_epochs = 64 if institutional_mamba3 else 20
                        min_epochs = 24 if institutional_mamba3 else 8
                        config_obj.linux_mamba3_training_epochs = min(max(int(getattr(config_obj, "linux_mamba3_training_epochs", 12) or 12), min_epochs), max_epochs)
                    if hasattr(config_obj, "linux_mamba3_training_batch_size"):
                        config_obj.linux_mamba3_training_batch_size = min(max(int(getattr(config_obj, "linux_mamba3_training_batch_size", 4) or 4), 1), 4)
                    if hasattr(config_obj, "linux_mamba3_training_d_model"):
                        min_d_model = 192 if institutional_mamba3 else 64
                        max_d_model = 256 if institutional_mamba3 else 192
                        config_obj.linux_mamba3_training_d_model = min(max(int(getattr(config_obj, "linux_mamba3_training_d_model", 96) or 96), min_d_model), max_d_model)
                    if hasattr(config_obj, "linux_mamba3_training_max_windows"):
                        max_windows = 120000 if institutional_mamba3 else 30000
                        min_windows = 120000 if institutional_mamba3 else 10000
                        config_obj.linux_mamba3_training_max_windows = min(max(int(getattr(config_obj, "linux_mamba3_training_max_windows", 30000) or 30000), min_windows), max_windows)
                    if hasattr(config_obj, "linux_mamba3_sidecar_max_rows"):
                        max_rows = 160000 if institutional_mamba3 else 30000
                        min_rows = 160000 if institutional_mamba3 else 10000
                        config_obj.linux_mamba3_sidecar_max_rows = min(max(int(getattr(config_obj, "linux_mamba3_sidecar_max_rows", 30000) or 30000), min_rows), max_rows)

            deep_timeframes = [item.strip().upper() for item in self.training_timeframes_var.get().split(",") if item.strip()]
            if deep_timeframes:
                self.config.sequence_timeframes = deep_timeframes
                self.app.config.sequence_timeframes = list(deep_timeframes)
                if hasattr(self.app, "mt5_tester"):
                    self.app.mt5_tester.context_timeframes = self.app.mt5_tester._normalize_context_timeframes(deep_timeframes)
            self._session_sync_in_progress = False

    def _apply_selected_preset(self) -> None:
            preset_key = self.layer_preset_var.get().strip()
            if preset_key not in self.layer_preset_lookup:
                messagebox.showwarning("Preset", "Select a valid layer preset.")
                return
            applied_mamba2_blend = max(0.0, min(float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0), 1.0))
            applied_mamba3_blend = max(0.0, min(float(getattr(self.config, "mamba3_blend_weight", 0.30) or 0.30), 1.0))
            preset = apply_layer_preset(self.config, preset_key)
            apply_layer_preset(self.app.config, preset_key)
            self.config.wsl_mamba2_blend_weight = applied_mamba2_blend
            self.app.config.wsl_mamba2_blend_weight = applied_mamba2_blend
            self.config.mamba3_blend_weight = applied_mamba3_blend
            self.app.config.mamba3_blend_weight = applied_mamba3_blend
            self.config.backtest_mamba3_blend_weight = applied_mamba3_blend
            self.app.config.backtest_mamba3_blend_weight = applied_mamba3_blend
            self.wsl_mamba2_blend_weight_var.set(f"{applied_mamba2_blend:.2f}")
            self.mamba3_blend_weight_var.set(f"{applied_mamba3_blend:.2f}")
            self._refresh_mamba2_blend_applied_label()
            self._refresh_mamba3_blend_applied_label()
            self.sequence_backend_var.set(self.config.sequence_backend)
            self.rl_risk_algorithm_var.set(str(getattr(self.config, "rl_risk_algorithm", "ppo") or "ppo"))
            self.rl_risk_runtime_var.set(str(getattr(self.config, "rl_risk_runtime", "stable_baselines3") or "stable_baselines3"))
            self.finrl_algorithm_var.set(str(getattr(self.config, "finrl_algorithm", "ppo") or "ppo"))
            self.finrl_runtime_var.set(str(getattr(self.config, "finrl_runtime", "stable_baselines3") or "stable_baselines3"))
            self.regime_detection_method_var.set(str(getattr(self.config, "unsupervised_regime_method", "gmm") or "gmm"))
            self.regime_detection_states_var.set(str(getattr(self.config, "unsupervised_regime_states", 6) or 6))
            self.training_quality_preset_var.set(
                self._normalize_training_quality_preset(getattr(self.config, "training_quality_preset", "full_quality"))
            )
            self.clean_retrain_var.set(bool(getattr(self.config, "clean_retrain_enabled", False)))
            self.foundation_max_windows_var.set(str(getattr(self.config, "next_gen_foundation_max_windows", 96) or 96))
            self._sync_threshold_controls_from_config()
            self._sync_scalper_vars_from_config()
            self._sync_ai_exit_vars_from_config()
            for key, variable in self.layer_toggle_vars.items():
                variable.set(bool(getattr(self.config.layer_toggles, key)))
            self._sync_feature_vars_from_config()
            self._sync_layer_toggles_to_config()
            self._append_log(f"Applied layer preset: {preset.title}")
            self._persist_session_settings(show_message=False)
            self._auto_prepare_mamba2_ssd_runtime("preset")
            self._auto_prepare_mamba3_runtime("preset")
            messagebox.showinfo("Preset", f"Applied preset: {preset.title}")

    def _scenario_group(self, scenario: object) -> str:
            explicit = str(getattr(scenario, "group", "") or "").strip()
            if explicit and explicit != "General":
                return explicit
            key = str(getattr(scenario, "key", "") or "").strip().lower()
            family = canonical_stack_family(getattr(scenario, "stack_family", "") or "")
            if family == "current" or key in {"safe", "balanced", "research"}:
                return "Legacy / Baseline"
            if key.startswith("chronos") or "chronos" in key or key in {"microservice_alpha"}:
                return "Chronos / Foundation"
            if "scalper" in key or "orderflow" in key:
                return "Scalping / Microstructure"
            if key.startswith("regime_"):
                return "Regime Detection"
            if key.startswith("rl_"):
                return "RL Research"
            if key in {"fincast_finance_lab", "chronosx_covariate_lab", "tirex_xlstm_lab", "kronos_finance_lab", "moirai_moe_prob_lab", "sundial_prob_lab", "timemoe_scale_lab"}:
                return "External Runtime Labs"
            if key in {"tcn_live", "tcn_benchmark", "transformer_timeseries_lab", "patchtst_tft_live"}:
                return "Transformer / TCN"
            if key == "news_sentiment_alpha":
                return "News / Sentiment"
            if key in {"hybrid_quant_smc_lab", "institutional_feature_edge_lab"}:
                return "Hybrid Quant / SMC"
            if key in {"renaissance_lab", "renaissance_mamba1_lab", "renaissance_mamba_style"}:
                return "Renaissance / Anomaly"
            return "General"

    def _visible_stack_scenarios(self) -> list[object]:
            selected_group = self.stack_scenario_group_var.get().strip() if hasattr(self, "stack_scenario_group_var") else "All"
            scenarios = list(self.stack_scenarios)
            if selected_group == "All":
                scenarios = [scenario for scenario in scenarios if str(getattr(scenario, "stack_family", "") or "").strip().lower() != "current"]
            if selected_group and selected_group != "All":
                scenarios = [scenario for scenario in scenarios if self._scenario_group(scenario) == selected_group]
            return scenarios

    def _scenario_combo_values(self) -> list[str]:
            values = [scenario.key for scenario in self._visible_stack_scenarios()]
            selected = self.stack_scenario_var.get().strip()
            if selected and selected not in values and selected in self.stack_scenario_lookup:
                values.append(selected)
            return values

    def _on_scenario_group_selected(self, _event: object | None = None) -> None:
            self._start_small_loader("scenario_group", "Підвантажую список сценаріїв...")
            values = self._scenario_combo_values()
            try:
                if self.stack_scenario_combo is not None:
                    self.stack_scenario_combo.configure(values=values)
                if values and self.stack_scenario_var.get().strip() not in values:
                    self.stack_scenario_var.set(values[0])
                    self._apply_scenario_key(values[0], show_message=False)
                else:
                    self._refresh_preset_summary()
            finally:
                self._stop_small_loader("scenario_group", "Сценарії оновлено.")

    def _on_scenario_selected(self, _event: object | None = None) -> None:
            self._apply_scenario_key(self.stack_scenario_var.get().strip(), show_message=False)

    def _apply_selected_scenario(self) -> None:
            self._apply_scenario_key(self.stack_scenario_var.get().strip(), show_message=True)

    def _apply_scenario_key(self, scenario_key: str, show_message: bool = True) -> None:
            scenario_key = str(scenario_key or "").strip()
            if scenario_key not in self.stack_scenario_lookup:
                messagebox.showwarning("Scenario", "Select a valid stack scenario.")
                return
            self._start_small_loader("scenario_apply", "Застосовую Scenario і layer stack...")
            try:
                self._suppress_session_setting_trace = True
                try:
                    scenario = apply_stack_scenario(self.config, scenario_key)
                    apply_stack_scenario(self.app.config, scenario_key)
                    self.stack_scenario_var.set(scenario.key)
                    self._sync_scenario_master_vars_from_config()
                    self._sync_threshold_controls_from_config()
                    if self.stack_scenario_combo is not None:
                        self.stack_scenario_combo.configure(values=self._scenario_combo_values())
                finally:
                    self._suppress_session_setting_trace = False
                self._sync_layer_toggles_to_config()
                self._sync_session_settings_to_config()
                self._refresh_preset_summary()
                self._refresh_symbol_model_status()
                rating = scenario_rating(scenario.key)
                self._append_log(
                    f"Applied stack scenario: #{rating.get('rank', '-')} {scenario.title} "
                    f"({rating.get('score', '-')}/100)"
                )
                self._persist_session_settings(show_message=False)
                self._auto_prepare_mamba2_ssd_runtime("scenario")
                self._auto_prepare_mamba3_runtime("scenario")
                self._refresh_scenario_contract_report()
                if show_message:
                    messagebox.showinfo("Scenario", f"Applied scenario: {scenario.title}")
            finally:
                self._stop_small_loader("scenario_apply", "Scenario застосовано.")

    def _refresh_scenario_contract_report(self) -> dict[str, object]:
            scenario_key = str(getattr(self.config, "selected_stack_scenario", "") or "").strip()
            scenario = self.stack_scenario_lookup.get(scenario_key)
            contract = build_scenario_contract(self.config, scenario)
            validation = validate_scenario_contract(contract)
            report: dict[str, object] = {"contract": contract, "validation": validation}
            if bool(validation.get("requires_mamba2_bridge", False)):
                report["mamba2_evidence"] = read_mamba2_evidence(Path(getattr(self.app, "root", Path.cwd())))
            self._last_scenario_contract_report = report
            warnings = list(validation.get("warnings", []) or [])
            status = str(validation.get("status", "ok") or "ok")
            if warnings:
                self._append_log(f"Scenario contract {status}: " + " | ".join(str(item) for item in warnings[:3]))
            else:
                self._append_log(f"Scenario contract ok: {contract.get('scenario', '-')}")
            try:
                job_id = f"scenario_contract_{int(time.time() * 1000)}"
                self._job_runner.store.write_event(job_id, {"event": "scenario_contract", "report": report})
            except Exception:
                pass
            return report

    def _sync_scalper_vars_from_config(self) -> None:
            self.scalper_enabled_var.set(bool(getattr(self.config.layer_toggles, "enable_ai_scalper_layer", False)))
            self.scalper_confidence_threshold_var.set(f"{float(getattr(self.config, 'scalper_confidence_threshold', 0.78) or 0.78):.2f}")
            self.scalper_max_spread_points_var.set(f"{float(getattr(self.config, 'scalper_max_spread_points', 35.0) or 35.0):.1f}")
            self.scalper_min_displacement_atr_var.set(f"{float(getattr(self.config, 'scalper_min_displacement_atr', 0.65) or 0.65):.2f}")
            self.scalper_min_volatility_compression_var.set(f"{float(getattr(self.config, 'scalper_min_volatility_compression', 0.18) or 0.18):.2f}")
            self.scalper_session_filter_var.set(str(getattr(self.config, "scalper_session_filter", "london_ny") or "london_ny"))
            self.scalper_allow_signal_override_var.set(bool(getattr(self.config, "scalper_allow_signal_override", False)))
            self.scalper_use_rl_constraints_var.set(bool(getattr(self.config, "scalper_use_rl_constraints", True)))
            self.adaptive_scalper_enabled_var.set(bool(getattr(self.config, "adaptive_scalper_enabled", False)))
            self.adaptive_scalper_min_score_var.set(f"{float(getattr(self.config, 'adaptive_scalper_min_score', 0.72) or 0.72):.2f}")
            self.scalper_stop_atr_multiple_var.set(f"{float(getattr(self.config, 'scalper_stop_atr_multiple', 0.8) or 0.8):.2f}")
            self.scalper_take_profit_atr_multiple_var.set(f"{float(getattr(self.config, 'scalper_take_profit_atr_multiple', 1.2) or 1.2):.2f}")
            self.scalper_trailing_atr_multiple_var.set(f"{float(getattr(self.config, 'scalper_trailing_atr_multiple', 0.55) or 0.55):.2f}")
            self._refresh_scalper_status()

    def _apply_scalper_scenario(self) -> None:
            self.stack_scenario_var.set("adaptive_ai_scalping_2026")
            self._apply_selected_scenario()
            self.scalper_enabled_var.set(True)
            self.layer_toggle_vars["enable_ai_scalper_layer"].set(True)
            self.adaptive_scalper_enabled_var.set(True)
            self.scalper_allow_signal_override_var.set(bool(getattr(self.config, "scalper_allow_signal_override", True)))
            self.scalper_use_rl_constraints_var.set(bool(getattr(self.config, "scalper_use_rl_constraints", True)))
            self._save_scalper_settings(show_message=False)
            self._focus_main_tab("Scalper")

    def _save_scalper_settings(self, show_message: bool = True) -> None:
            self.layer_toggle_vars["enable_ai_scalper_layer"].set(bool(self.scalper_enabled_var.get()))
            self.config.layer_toggles.enable_ai_scalper_layer = bool(self.scalper_enabled_var.get())
            self.app.config.layer_toggles.enable_ai_scalper_layer = bool(self.scalper_enabled_var.get())
            bounded_float_fields = (
                ("scalper_confidence_threshold", self.scalper_confidence_threshold_var.get(), 0.0, 1.0),
                ("scalper_max_spread_points", self.scalper_max_spread_points_var.get(), 0.0, 100000.0),
                ("scalper_min_displacement_atr", self.scalper_min_displacement_atr_var.get(), 0.0, 10.0),
                ("scalper_min_volatility_compression", self.scalper_min_volatility_compression_var.get(), 0.0, 1.0),
                ("adaptive_scalper_min_score", self.adaptive_scalper_min_score_var.get(), 0.0, 1.0),
                ("scalper_stop_atr_multiple", self.scalper_stop_atr_multiple_var.get(), 0.05, 10.0),
                ("scalper_take_profit_atr_multiple", self.scalper_take_profit_atr_multiple_var.get(), 0.05, 20.0),
                ("scalper_trailing_atr_multiple", self.scalper_trailing_atr_multiple_var.get(), 0.0, 10.0),
            )
            for field_name, raw_value, min_value, max_value in bounded_float_fields:
                try:
                    parsed = float(str(raw_value).strip())
                except (TypeError, ValueError):
                    continue
                if min_value <= parsed <= max_value:
                    setattr(self.config, field_name, parsed)
                    setattr(self.app.config, field_name, parsed)
            session_filter = self.scalper_session_filter_var.get().strip().lower() or "london_ny"
            if session_filter not in {"london_ny", "any"}:
                session_filter = "london_ny"
                self.scalper_session_filter_var.set(session_filter)
            self.config.scalper_session_filter = session_filter
            self.app.config.scalper_session_filter = session_filter
            self.config.scalper_allow_signal_override = bool(self.scalper_allow_signal_override_var.get())
            self.app.config.scalper_allow_signal_override = bool(self.scalper_allow_signal_override_var.get())
            self.config.scalper_use_rl_constraints = bool(self.scalper_use_rl_constraints_var.get())
            self.app.config.scalper_use_rl_constraints = bool(self.scalper_use_rl_constraints_var.get())
            self.config.adaptive_scalper_enabled = bool(self.adaptive_scalper_enabled_var.get())
            self.app.config.adaptive_scalper_enabled = bool(self.adaptive_scalper_enabled_var.get())
            if bool(self.scalper_enabled_var.get()):
                self.layer_toggle_vars["enable_rl_risk_service"].set(self.config.scalper_use_rl_constraints)
                self.config.layer_toggles.enable_rl_risk_service = self.config.scalper_use_rl_constraints
                self.app.config.layer_toggles.enable_rl_risk_service = self.config.scalper_use_rl_constraints
            self.config.atr_stop_multiple = float(getattr(self.config, "scalper_stop_atr_multiple", self.config.atr_stop_multiple))
            self.app.config.atr_stop_multiple = self.config.atr_stop_multiple
            self.config.take_profit_multiple = float(getattr(self.config, "scalper_take_profit_atr_multiple", self.config.take_profit_multiple))
            self.app.config.take_profit_multiple = self.config.take_profit_multiple
            self._sync_layer_toggles_to_config()
            self._refresh_scalper_status()
            self._persist_session_settings(show_message=False)
            if show_message:
                messagebox.showinfo("AI Scalper", "Scalper settings saved.")

    def _refresh_preset_summary(self) -> None:
            scenario_key = self.stack_scenario_var.get().strip() or getattr(self.config, "selected_stack_scenario", "")
            scenario = self.stack_scenario_lookup.get(scenario_key)
            preset_key = self.layer_preset_var.get().strip() or self.config.selected_layer_preset
            preset = self.layer_preset_lookup.get(preset_key)
            if scenario is None and preset is None:
                self.layer_preset_desc_var.set("Custom manual configuration.")
                self.stack_scenario_desc_var.set(self._scenario_description_text(scenario_key))
                self._render_scenario_ranking_text_if_needed()
                self._refresh_stack_badges()
                return
            parts: list[str] = []
            if scenario is not None:
                parts.append(f"Scenario {scenario.title}: {scenario.description}")
            if preset is not None:
                parts.append(f"Layer preset {preset.title}: {preset.description}")
            runtime_key = self.experimental_foundation_runtime_var.get().strip().lower()
            if runtime_key and runtime_key != "disabled":
                parts.append(f"External runtime: {runtime_key}")
            runtime_root = self.external_model_env_root_var.get().strip()
            if runtime_root:
                parts.append(f"Env root: {runtime_root}")
            self.layer_preset_desc_var.set(" | ".join(parts))
            self.stack_scenario_desc_var.set(self._scenario_description_text(scenario_key))
            self._render_scenario_ranking_text_if_needed()
            self._refresh_stack_badges()

    def _render_scenario_ranking_text_if_needed(self, *, force: bool = False) -> None:
            if self.scenario_ranking_text is None:
                return
            signature = (
                self.stack_scenario_var.get().strip(),
                self.stack_scenario_group_var.get().strip(),
            )
            if not force and self._scenario_ranking_render_signature == signature:
                return
            self._scenario_ranking_render_signature = signature
            self._render_scenario_ranking_text()

    def _scenario_description_text(self, scenario_key: str) -> str:
            scenario = self.stack_scenario_lookup.get(str(scenario_key or "").strip())
            if scenario is None:
                return "Scenario: custom/manual. Рейтинг недоступний, бо це не готовий сценарій."
            rating = scenario_rating(scenario.key)
            rank = int(rating.get("rank", 900) or 900)
            score = int(rating.get("score", 0) or 0)
            tier = str(rating.get("tier", "-") or "-")
            risk = str(rating.get("risk", "-") or "-")
            summary = str(rating.get("summary", scenario.description) or scenario.description)
            return (
                f"#{rank} | {score}/100 | {tier} | risk: {risk}\n"
                f"{scenario.key}: {scenario.title}. {summary}\n"
                "При виборі цього Scenario програма автоматично виставляє Stack family, Layer preset, AI layers, router, foundation mode, RL/regime/runtime налаштування."
            )

    def _scenario_ranking_lines(self) -> list[str]:
            lines: list[str] = []
            selected_key = self.stack_scenario_var.get().strip()
            for scenario in self._visible_stack_scenarios():
                rating = scenario_rating(scenario.key)
                marker = ">" if scenario.key == selected_key else " "
                lines.append(
                    f"{marker} #{int(rating.get('rank', 900) or 900):02d}  "
                    f"{int(rating.get('score', 0) or 0):03d}/100  "
                    f"{scenario.key}  |  {rating.get('tier', '-')}  |  risk: {rating.get('risk', '-')}\n"
                    f"    {rating.get('summary', scenario.description)}"
                )
            return lines

    def _scenario_compact_description(self, scenario: object, rating: dict[str, object], layers: list[str]) -> str:
            key = str(getattr(scenario, "key", "") or "")
            group = self._scenario_group(scenario)
            details = self._scenario_detail_overrides().get(key, {})
            purpose = str(details.get("purpose") or getattr(scenario, "description", "") or rating.get("summary", "") or "").strip()
            best_with = str(details.get("best_with") or "").strip()
            layer_hint = ", ".join(layers[:4])
            if len(layers) > 4:
                layer_hint += f", +{len(layers) - 4}"

            group_hint = {
                "Mamba-2 SSD": "Фокус: реальна Mamba-2 SSD як швидкий prediction/context brain для довгих sequence, tick/order-flow і low-latency research.",
                "State Space + RL": "Фокус: state-space прогноз плюс RL-рішення щодо входу, виходу, position sizing і execution.",
                "World Models": "Фокус: research-only latent simulation market, де AI намагається моделювати майбутні стани ринку.",
                "Multi-Agent": "Фокус: кілька спеціалізованих агентів голосують через risk gate.",
                "Scalping / Microstructure": "Фокус: тики, delta, liquidity grabs, spread/session logic і швидке виконання.",
                "Chronos / Foundation": "Фокус: foundation/time-series контекст як більш стабільний benchmark для прогнозу.",
                "Hybrid Quant / SMC": "Фокус: SMC, статистика, volatility, cycles, order-flow і risk як цілісна trading-система.",
                "Renaissance / Anomaly": "Фокус: пошук аномалій, hidden regimes і статистичних неефективностей.",
                "Transformer / TCN": "Фокус: Transformer/TCN time-series патерни для порівняння з Mamba/xLSTM.",
            }.get(group, "Фокус: готовий сценарій, який автоматично виставляє stack, preset, layers і runtime.")

            parts = [purpose]
            if best_with:
                parts.append(f"Краще застосовувати: {best_with}")
            parts.append(group_hint)
            if layer_hint:
                parts.append(f"Ключові layers: {layer_hint}.")
            parts.append(f"Рівень ризику: {rating.get('risk', '-')}; рейтинг: {rating.get('score', '-')}/100.")
            return " ".join(part for part in parts if part).strip()

    def _scenario_compare_rows(self) -> list[dict[str, object]]:
            rows: list[dict[str, object]] = []
            for scenario in self.stack_scenarios:
                rating = scenario_rating(scenario.key)
                settings = getattr(scenario, "settings", {}) or {}
                layers = self._scenario_layer_labels(scenario.key)
                rows.append(
                    {
                        "group": self._scenario_group(scenario),
                        "rank": int(rating.get("rank", 900) or 900),
                        "score": int(rating.get("score", 0) or 0),
                        "risk": str(rating.get("risk", "-") or "-"),
                        "tier": str(rating.get("tier", "-") or "-"),
                        "key": scenario.key,
                        "title": scenario.title,
                        "family": scenario.stack_family,
                        "preset": scenario.base_preset_key,
                        "runtime": str(settings.get("experimental_foundation_runtime", "disabled") or "disabled"),
                        "foundation": str(settings.get("next_gen_foundation_mode", "-") or "-"),
                        "backend": str(settings.get("sequence_backend", "-") or "-"),
                        "router": str(settings.get("next_gen_router_mode", "-") or "-"),
                        "strict_risk": "ON" if bool(settings.get("next_gen_use_strict_risk_layer", False)) else "-",
                        "layers": ", ".join(layers[:7]) + (f", +{len(layers) - 7}" if len(layers) > 7 else ""),
                        "description": self._scenario_compact_description(scenario, rating, layers),
                        "summary": str(rating.get("summary", scenario.description) or scenario.description),
                    }
                )
            return sorted(rows, key=lambda row: (str(row["group"]), int(row["rank"]), -int(row["score"]), str(row["key"])))

    def _scenario_group_explanation(self, group: str) -> str:
            explanations = {
                "Mamba-2 SSD": (
                    "Головний прогнозний мозок на реальній Mamba-2 SSD через WSL/Linux: швидко читає довгі ринкові послідовності, "
                    "тики/order-flow/volatility patterns і дає prediction/context signal. Найпрактичніша high-tech група для training/backtest/live через bridge."
                ),
                "Mamba-3": (
                    "Окрема група для переходу на реальну Mamba-3 через Linux sidecar: лабораторний запуск, production-кандидат, "
                    "frontier research, low-latency контроль і benchmark для чесного A/B проти Mamba-3. Базовий внесок sidecar контролюється через blend 0.30."
                ),
                "State Space + RL": (
                    "State-space модель читає стан ринку, а RL-агент вирішує дію: enter, skip, reduce size, trail, partial close або hedge. "
                    "Сильніше за чистий прогноз, але ризик переоптимізації вищий, тому потрібні A/B і MT5 parity."
                ),
                "World Models": (
                    "Research-only напрямок: AI будує latent simulation market і тренує/перевіряє дії в уявній моделі ринку. "
                    "Найреволюційніше, але поки не перший вибір для live."
                ),
                "Multi-Agent": (
                    "Кілька агентів окремо оцінюють volatility, liquidity, execution, macro/news/sentiment і голосують через risk gate. "
                    "Добре для складного контексту, але потребує дисципліни в backtest."
                ),
                "Scalping / Microstructure": (
                    "Фокус на tick speed, delta, liquidity grab, imbalance, spread і session logic. "
                    "Підходить для M1/M5/tick-replay, але дуже чутливий до спреду та виконання."
                ),
                "Chronos / Foundation": (
                    "Foundation/time-series контекст: Chronos/TimesFM/подібні моделі дають широкий часовий контекст, а локальний стек приймає trading-рішення. "
                    "Добрий benchmark і часто безпечніший старт, ніж RL/World Models."
                ),
                "Hybrid Quant / SMC": (
                    "Комбінація SMC, статистики, циклів, AI, volatility modeling, order-flow і risk/portfolio logic. "
                    "Практичний кандидат, якщо хочеш не лише нейромережу, а повну trading-систему."
                ),
                "Renaissance / Anomaly": (
                    "Пошук неефективностей: HMM/GMM, hidden regimes, anomalies, robust statistics, meta-labeling і ensembles. "
                    "Сильний research-напрямок для стабільних статистичних edge."
                ),
                "Meta-Labeling / Risk": (
                    "Lopez de Prado style Trader B: основна стратегія дає напрямок BUY/SELL, а meta-model вчиться, "
                    "коли ці сигнали історично варто було фінансувати, а коли краще пропустити через режим, сесію, волатильність або spread."
                ),
                "Transformer / TCN": (
                    "PatchTST/TFT/TCN для temporal patterns: Transformer краще бачить контекст, TCN швидкий і стабільний для локальних патернів. "
                    "Корисно як порівняння до Mamba/xLSTM."
                ),
            }
            return explanations.get(group, "Змішана категорія сценаріїв. Дивись рядки нижче: вони показують family, preset, runtime, layers, ризик і короткий аналіз.")

    def _scenario_comparison_copy_text(self, rows: list[dict[str, object]]) -> str:
            lines = [
                "Порівняльний аналіз сценаріїв AI Quant Platform",
                "",
                "Колонки: Rank, Score, Risk, Family, Preset, Runtime, Foundation, Backend, Router, Strict Risk, Layers, Description, Summary.",
                "",
            ]
            current_group = ""
            for row in rows:
                group = str(row["group"])
                if group != current_group:
                    current_group = group
                    lines.extend(["", f"## {group}", self._scenario_group_explanation(group)])
                lines.append(
                    f"#{int(row['rank']):02d} | {int(row['score']):03d}/100 | {row['key']} | "
                    f"risk={row['risk']} | family={row['family']} | preset={row['preset']} | "
                    f"runtime={row['runtime']} | foundation={row['foundation']} | backend={row['backend']} | "
                    f"router={row['router']} | strict={row['strict_risk']} | layers={row['layers']} | "
                    f"description={row['description']} | summary={row['summary']}"
                )
            return "\n".join(lines).strip()

    def _show_scenario_comparison_dialog(self) -> None:
            existing = getattr(self, "scenario_compare_window", None)
            try:
                if existing is not None and existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return
            except tk.TclError:
                pass

            self._start_small_loader("scenario_compare", "Готую таблицю порівняння сценаріїв...")
            try:
                rows = self._scenario_compare_rows()
                selected_key = self.stack_scenario_var.get().strip()

                window = tk.Toplevel(self.root)
                self.scenario_compare_window = window
                window.title("Порівняння сценаріїв")
                window.geometry("1500x820")
                window.minsize(1100, 640)
                window.configure(bg="#f4f7fb")
                self._mark_auxiliary_window(window)
                window.grid_columnconfigure(0, weight=1)
                window.grid_rowconfigure(1, weight=1)
            finally:
                self._stop_small_loader("scenario_compare", "Таблиця сценаріїв готова.")

            hero = tk.Frame(window, bg="#ffffff", padx=18, pady=16, highlightbackground="#d8e1ec", highlightthickness=1)
            hero.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
            hero.grid_columnconfigure(0, weight=1)
            tk.Label(
                hero,
                text="Порівняльна таблиця сценаріїв",
                bg="#ffffff",
                fg="#102033",
                font=("Segoe UI Semibold", 22),
                anchor="w",
            ).grid(row=0, column=0, sticky="w")
            tk.Label(
                hero,
                text=(
                    "Сценарій тут є головним механізмом: він визначає family, preset, layers, foundation, backend, router, "
                    "runtime і risk-gate. Групи можна розгортати/згортати. Подвійний клік по сценарію відкриває детальне пояснення."
                ),
                bg="#ffffff",
                fg="#52667d",
                font=("Segoe UI", 10),
                wraplength=1180,
                justify="left",
                anchor="w",
            ).grid(row=1, column=0, sticky="ew", pady=(6, 0))
            tk.Label(
                hero,
                text=f"Усього сценаріїв: {len(rows)} | Поточний: {selected_key or '-'}",
                bg="#edf5ff",
                fg="#174a7c",
                font=("Segoe UI Semibold", 9),
                padx=10,
                pady=5,
            ).grid(row=0, column=1, sticky="e", padx=(12, 0))

            table_card = ttk.Frame(window, style="Card.TFrame", padding=12)
            table_card.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 10))
            table_card.grid_columnconfigure(0, weight=1)
            table_card.grid_rowconfigure(0, weight=1)

            columns = (
                "rank",
                "score",
                "risk",
                "family",
                "preset",
                "runtime",
                "foundation",
                "backend",
                "router",
                "strict_risk",
                "layers",
                "description",
                "summary",
            )
            tree = ttk.Treeview(table_card, columns=columns, show="tree headings", selectmode="browse")
            tree.heading("#0", text="Group / Scenario")
            tree.column("#0", width=310, minwidth=220, anchor="w", stretch=False)
            column_specs = {
                "rank": ("Rank", 70),
                "score": ("Score", 80),
                "risk": ("Risk", 105),
                "family": ("Stack Family", 135),
                "preset": ("Preset", 170),
                "runtime": ("Runtime", 150),
                "foundation": ("Foundation", 150),
                "backend": ("Backend", 150),
                "router": ("Router", 145),
                "strict_risk": ("Strict", 70),
                "layers": ("Main Layers", 320),
                "description": ("Scenario Description", 760),
                "summary": ("Comparative Analysis", 520),
            }
            for column, (label, width) in column_specs.items():
                tree.heading(column, text=label)
                tree.column(column, width=width, minwidth=min(width, 120), anchor="w" if column in {"layers", "description", "summary", "preset", "runtime", "foundation", "backend", "router"} else "center")

            scroll_y = ttk.Scrollbar(table_card, orient="vertical", command=tree.yview)
            scroll_x = ttk.Scrollbar(table_card, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
            tree.grid(row=0, column=0, sticky="nsew")
            scroll_y.grid(row=0, column=1, sticky="ns")
            scroll_x.grid(row=1, column=0, sticky="ew")

            tree.tag_configure("selected_scenario", background="#e9f3ff")
            tree.tag_configure("high_score", foreground="#0b6848")
            tree.tag_configure("mid_score", foreground="#175bc4")
            tree.tag_configure("low_score", foreground="#8a5b00")
            tree.tag_configure("group", foreground="#102033")

            item_to_scenario: dict[str, str] = {}
            group_items: dict[str, str] = {}
            group_counts: dict[str, int] = {}
            group_best_scores: dict[str, int] = {}
            for row in rows:
                group = str(row["group"])
                group_counts[group] = group_counts.get(group, 0) + 1
                group_best_scores[group] = max(group_best_scores.get(group, 0), int(row["score"]))
            for row in rows:
                group = str(row["group"])
                if group not in group_items:
                    group_items[group] = tree.insert(
                        "",
                        tk.END,
                        text=f"{group} ({group_counts[group]} сценаріїв, best {group_best_scores[group]}/100)",
                        values=("", "", "", "", "", "", "", "", "", "", "", self._scenario_group_explanation(group), ""),
                        open=True,
                        tags=("group",),
                    )
                score = int(row["score"])
                tags = ["selected_scenario"] if row["key"] == selected_key else []
                tags.append(self._scenario_score_tag(score))
                item_id = tree.insert(
                    group_items[group],
                    tk.END,
                    text=f"{row['key']}  |  {row['title']}",
                    values=(
                        f"#{int(row['rank']):02d}",
                        f"{score}/100",
                        row["risk"],
                        row["family"],
                        row["preset"],
                        row["runtime"],
                        row["foundation"],
                        row["backend"],
                        row["router"],
                        row["strict_risk"],
                        row["layers"],
                        row["description"],
                        row["summary"],
                    ),
                    tags=tuple(tags),
                )
                item_to_scenario[item_id] = str(row["key"])
                if row["key"] == selected_key:
                    tree.selection_set(item_id)
                    tree.focus(item_id)
                    tree.see(item_id)

            def selected_scenario_key() -> str | None:
                selection = tree.selection()
                if not selection:
                    return None
                return item_to_scenario.get(selection[0])

            def open_selected_details(_event: object | None = None) -> None:
                key = selected_scenario_key()
                if not key:
                    return
                self._show_scenario_help(key)

            def apply_selected() -> None:
                key = selected_scenario_key()
                if not key:
                    messagebox.showwarning("Scenario comparison", "Вибери конкретний сценарій, не групу.")
                    return
                self.stack_scenario_var.set(key)
                self._apply_scenario_key(key, show_message=True)
                if self.stack_scenario_combo is not None:
                    self.stack_scenario_combo.configure(values=self._scenario_combo_values())

            def copy_table() -> None:
                self.root.clipboard_clear()
                self.root.clipboard_append(self._scenario_comparison_copy_text(rows))
                self.leaderboard_status_var.set("Scenario comparison copied to clipboard.")

            tree.bind("<Double-1>", open_selected_details)
            tree.bind("<Return>", open_selected_details)

            actions = ttk.Frame(window, style="Root.TFrame", padding=(16, 0, 16, 16))
            actions.grid(row=2, column=0, sticky="ew")
            actions.grid_columnconfigure(0, weight=1)
            ttk.Button(actions, text=self._with_icon("ⓘ", "Деталі вибраного"), style="Neutral.TButton", command=open_selected_details).grid(row=0, column=1, sticky="e", padx=(0, 8))
            ttk.Button(actions, text=self._with_icon("◉", "Застосувати вибраний Scenario"), style="Accent.TButton", command=apply_selected).grid(row=0, column=2, sticky="e", padx=(0, 8))
            ttk.Button(actions, text=self._with_icon("⧉", "Copy table"), style="Quiet.TButton", command=copy_table).grid(row=0, column=3, sticky="e", padx=(0, 8))
            ttk.Button(actions, text=self._with_icon("×", "Закрити"), style="Neutral.TButton", command=window.destroy).grid(row=0, column=4, sticky="e")

    def _configure_scenario_ranking_text_widget(self, text_widget: tk.Text) -> None:
            text_widget.tag_configure("selected_block", background="#eef6ff", lmargin1=10, lmargin2=10, rmargin=10, spacing1=8, spacing3=10)
            text_widget.tag_configure("normal_block", lmargin1=10, lmargin2=10, rmargin=10, spacing1=6, spacing3=8)
            text_widget.tag_configure("rank", foreground="#1769e0", font=("Segoe UI Semibold", 10))
            text_widget.tag_configure("score_high", foreground="#0f9f6e", font=("Segoe UI Semibold", 10))
            text_widget.tag_configure("score_mid", foreground="#b7791f", font=("Segoe UI Semibold", 10))
            text_widget.tag_configure("score_low", foreground="#b42318", font=("Segoe UI Semibold", 10))
            text_widget.tag_configure("scenario_key", foreground="#071b33", font=("Segoe UI Semibold", 11))
            text_widget.tag_configure("tier", foreground="#50637a", font=("Segoe UI", 9))
            text_widget.tag_configure("risk", foreground="#7a4b00", font=("Segoe UI", 9))
            text_widget.tag_configure("summary", foreground="#31445a", font=("Segoe UI", 10))
            text_widget.tag_configure("selected_label", foreground="#0f5fc4", font=("Segoe UI Semibold", 9))
            text_widget.tag_configure("click_hint", foreground="#64748b", font=("Segoe UI", 9))
            text_widget.bind("<Button-1>", self._on_scenario_rating_click)
            text_widget.bind("<Motion>", self._on_scenario_rating_motion)
            self._bind_text_actions(text_widget, "scenario rating")

    def _refresh_scenario_rating_window(self) -> None:
            self._start_small_loader("scenario_rating", "Оновлюю рейтинг сценаріїв...")
            try:
                self._render_scenario_ranking_text_if_needed(force=True)
            finally:
                self._stop_small_loader("scenario_rating", "Рейтинг сценаріїв оновлено.")

    def _show_scenario_rating_window(self) -> None:
            existing = getattr(self, "scenario_rating_window", None)
            try:
                if existing is not None and existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    self._refresh_scenario_rating_window()
                    return
            except tk.TclError:
                pass

            self._start_small_loader("scenario_rating", "Відкриваю рейтинг сценаріїв...")
            window = tk.Toplevel(self.root)
            self.scenario_rating_window = window
            window.title("Scenario Rating")
            window.geometry("1180x780")
            window.minsize(860, 560)
            window.configure(bg="#f4f7fb")
            self._mark_auxiliary_window(window)
            window.grid_columnconfigure(0, weight=1)
            window.grid_rowconfigure(1, weight=1)

            def close_window() -> None:
                if self.scenario_ranking_text is not None:
                    self.scenario_ranking_text = None
                self._scenario_rating_ranges = []
                try:
                    window.destroy()
                except tk.TclError:
                    pass

            window.protocol("WM_DELETE_WINDOW", close_window)

            hero = tk.Frame(window, bg="#ffffff", padx=18, pady=16, highlightbackground="#d8e1ec", highlightthickness=1)
            hero.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
            hero.grid_columnconfigure(0, weight=1)
            tk.Label(
                hero,
                text="Scenario Rating",
                bg="#ffffff",
                fg="#102033",
                font=("Segoe UI Semibold", 22),
                anchor="w",
            ).grid(row=0, column=0, sticky="w")
            tk.Label(
                hero,
                textvariable=self.stack_scenario_desc_var,
                bg="#ffffff",
                fg="#52667d",
                font=("Segoe UI", 10),
                wraplength=900,
                justify="left",
                anchor="w",
            ).grid(row=1, column=0, sticky="ew", pady=(6, 0))
            ttk.Button(hero, text="Refresh", style="Quiet.TButton", command=self._refresh_scenario_rating_window).grid(row=0, column=1, sticky="e", padx=(12, 0))
            ttk.Button(hero, text="Table", style="Quiet.TButton", command=self._show_scenario_comparison_dialog).grid(row=0, column=2, sticky="e", padx=(8, 0))
            ttk.Button(hero, text="Close", style="Neutral.TButton", command=close_window).grid(row=0, column=3, sticky="e", padx=(8, 0))

            content = ttk.Frame(window, style="ScenarioPanel.TFrame", padding=12)
            content.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))
            content.grid_columnconfigure(0, weight=1)
            content.grid_rowconfigure(0, weight=1)

            self.scenario_ranking_text = tk.Text(
                content,
                height=max(20, min(36, len(self._visible_stack_scenarios()) * 3)),
                wrap="word",
                borderwidth=0,
                highlightthickness=0,
                padx=14,
                pady=12,
                bg="#ffffff",
                fg="#15243b",
                insertbackground="#15243b",
                selectbackground="#dbeafe",
                selectforeground="#071b33",
                font=("Segoe UI", 10),
                spacing1=2,
                spacing2=1,
                spacing3=8,
            )
            scenario_scroll = ttk.Scrollbar(content, orient="vertical", command=self.scenario_ranking_text.yview)
            self.scenario_ranking_text.configure(yscrollcommand=scenario_scroll.set)
            self.scenario_ranking_text.grid(row=0, column=0, sticky="nsew")
            scenario_scroll.grid(row=0, column=1, sticky="ns")
            self._configure_scenario_ranking_text_widget(self.scenario_ranking_text)
            self.scenario_ranking_text.configure(state="disabled")
            try:
                self._render_scenario_ranking_text_if_needed(force=True)
            finally:
                self._stop_small_loader("scenario_rating", "Рейтинг сценаріїв відкрито.")

    def _scenario_score_tag(self, score: int) -> str:
            if score >= 88:
                return "score_high"
            if score >= 70:
                return "score_mid"
            return "score_low"

    def _render_scenario_ranking_text(self) -> None:
            if self.scenario_ranking_text is None:
                return
            selected_key = self.stack_scenario_var.get().strip()
            self.scenario_ranking_text.configure(state="normal")
            self.scenario_ranking_text.delete("1.0", tk.END)
            self._scenario_rating_ranges = []
            try:
                visible_scenarios = self._visible_stack_scenarios()
                self.scenario_ranking_text.insert(
                    tk.END,
                    "Натисни на будь-який сценарій, щоб відкрити детальне пояснення, сумісні опції та інструкцію тренування.\n\n",
                    ("click_hint",),
                )
                self.scenario_ranking_text.insert(
                    tk.END,
                    f"Group: {self.stack_scenario_group_var.get().strip() or 'All'} | visible: {len(visible_scenarios)} | legacy/current scenarios are hidden from this main list.\n\n",
                    ("click_hint",),
                )
                if not visible_scenarios:
                    self.scenario_ranking_text.insert(
                        tk.END,
                        "Сценарії для поточної групи не знайдені. Перемкни Group на All або перевір get_stack_scenarios().",
                        ("summary",),
                    )
                for scenario in visible_scenarios:
                    rating = scenario_rating(scenario.key)
                    rank = int(rating.get("rank", 900) or 900)
                    score = int(rating.get("score", 0) or 0)
                    tier = str(rating.get("tier", "-") or "-")
                    risk = str(rating.get("risk", "-") or "-")
                    summary = str(rating.get("summary", scenario.description) or scenario.description)
                    block_start = self.scenario_ranking_text.index(tk.END)
                    is_selected = scenario.key == selected_key

                    if is_selected:
                        self.scenario_ranking_text.insert(tk.END, "SELECTED  ", ("selected_label",))
                    self.scenario_ranking_text.insert(tk.END, f"#{rank:02d}  ", ("rank",))
                    self.scenario_ranking_text.insert(tk.END, f"{score:03d}/100  ", (self._scenario_score_tag(score),))
                    self.scenario_ranking_text.insert(tk.END, scenario.key, ("scenario_key",))
                    self.scenario_ranking_text.insert(tk.END, f"   {tier}", ("tier",))
                    self.scenario_ranking_text.insert(tk.END, f"   risk: {risk}\n", ("risk",))
                    self.scenario_ranking_text.insert(tk.END, f"{summary}\n\n", ("summary",))

                    block_end = self.scenario_ranking_text.index(tk.END)
                    self.scenario_ranking_text.tag_add("selected_block" if is_selected else "normal_block", block_start, block_end)
                    self._scenario_rating_ranges.append((block_start, block_end, scenario.key))
            except Exception as exc:
                self.scenario_ranking_text.insert(
                    tk.END,
                    f"Scenario rating не зміг відрендеритись: {exc}",
                    ("summary",),
                )
            self.scenario_ranking_text.configure(state="disabled")

    def _scenario_key_at_text_index(self, index: str) -> str | None:
            if self.scenario_ranking_text is None:
                return None
            for start, end, scenario_key in self._scenario_rating_ranges:
                try:
                    if (
                        self.scenario_ranking_text.compare(index, ">=", start)
                        and self.scenario_ranking_text.compare(index, "<", end)
                    ):
                        return scenario_key
                except tk.TclError:
                    continue
            return None

    def _on_scenario_rating_click(self, event: tk.Event[tk.Text]) -> str | None:
            if self.scenario_ranking_text is None:
                return None
            scenario_key = self._scenario_key_at_text_index(self.scenario_ranking_text.index(f"@{event.x},{event.y}"))
            if not scenario_key:
                return None
            self.stack_scenario_var.set(scenario_key)
            self._refresh_preset_summary()
            self._show_scenario_help(scenario_key)
            return "break"

    def _on_scenario_rating_motion(self, event: tk.Event[tk.Text]) -> None:
            if self.scenario_ranking_text is None:
                return
            scenario_key = self._scenario_key_at_text_index(self.scenario_ranking_text.index(f"@{event.x},{event.y}"))
            self.scenario_ranking_text.configure(cursor="hand2" if scenario_key else "xterm")

    def _scenario_layer_labels(self, scenario_key: str) -> list[str]:
            scenario = self.stack_scenario_lookup.get(str(scenario_key or "").strip())
            if scenario is None:
                return []
            labels = {
                "enable_feature_pipeline": "Feature Pipeline",
                "enable_triple_barrier_labeling": "Triple Barrier labels",
                "enable_meta_labeling": "Meta-labeling",
                "enable_sample_weighting": "Sample Weighting",
                "enable_model_registry": "Model Registry",
                "enable_sequence_models": "Sequence Models",
                "enable_xlstm_layer": "xLSTM",
                "enable_tcn_layer": "TCN",
                "enable_patchtst_layer": "PatchTST",
                "enable_tft_layer": "TFT",
                "enable_timesnet_layer": "TimesNet",
                "enable_orderflow_tick_ai_layer": "Order Flow / Tick AI",
                "enable_ai_scalper_layer": "AI Scalper",
                "enable_gru_layer": "GRU",
                "enable_mamba_layer": "Mamba-style",
                "enable_xgboost_stacker": "XGBoost Stacker",
                "enable_regime_ml": "Regime ML",
                "enable_ai_exit_layer": "AI Exit",
                "enable_sentiment_service": "NLP Sentiment",
                "enable_unsupervised_regime_service": "Unsupervised Regime",
                "enable_rl_risk_service": "RL Risk",
                "enable_portfolio_optimization_layer": "Portfolio Optimization",
                "enable_ensemble_layer": "Ensemble",
                "enable_finrl_layer": "FinRL",
                "enable_onnx_inference": "ONNX",
            }
            enabled_labels = [label for key, label in labels.items() if bool(scenario.toggles.get(key))]
            runtime = str(getattr(scenario, "settings", {}).get("experimental_foundation_runtime", "") or "").strip().lower()
            if str(getattr(scenario, "stack_family", "") or "").strip().lower() == "mamba2_ssd_lab" or runtime == "mamba2_ssd_wsl":
                enabled_labels.insert(0, "Real Mamba-2 SSD")
            return enabled_labels

    def _scenario_detail_overrides(self) -> dict[str, dict[str, str]]:
            return {
                "mamba2_super_four_ai": {
                    "purpose": "Mamba-2 Super Four AI — новий non-scalping супер-сценарій: real Mamba-2 SSD WSL sidecar плюс чотири найсильніші AI-компаньйони навколо нього: xLSTM regime memory, PatchTST market-structure transformer, TimesNet multi-period reasoning і OrderFlow CNN/Transformer microstructure. XGBoost director, regime/RL risk і portfolio guard не додаються для краси, а контролюють якість сигналу та виконання.",
                    "best_with": "BTCUSD/XAUUSD/indices на M15 з M1 replay для чесного виконання; WSL bridge READY; окрема model version; перший тест з Blend 0.00-0.12, потім A/B 0.00/0.05/0.10/0.15.",
                    "train": "Вибери `mamba2_super_four_ai` -> Apply scenario -> One-click launch Mamba-2 bridge -> тренуй нову model version. Для швидкого proof-test 3-6 місяців, для серйозного кандидата 1-3 роки. Після train перевір `wsl_mamba2_sidecar=trained`, Deep Director архітектури xLSTM/PatchTST/TimesNet, потім custom_event + M1 replay.",
                    "avoid": "Не став у live одразу. Це найсильніший, але важкий research/live-candidate. Якщо мало угод, спершу перевір AI Exit/strict risk/spread/session gates, а не піднімай risk.",
                },
                "mamba2_nexus_tick_intelligence": {
                    "purpose": "Nexus Tick Intelligence — №1 highest-tech research flagship. Повний шлях: tick/order-flow features -> real Mamba-2 SSD -> xLSTM/TiRex regime memory -> PatchTST/TFT/Transformer attention -> XGBoost director -> RL execution -> Bayesian Risk -> Regime/AI Exit -> MT5. Mamba-2 читає tick streams/order-flow/low-latency scalping context; xLSTM тримає прихований regime state; attention відповідає за cross-market reasoning типу gold ↔ DXY, BTC ↔ Nasdaq; RL вирішує enter/exit/reduce/trail/skip/partial close; TCN/VAE anomaly detector шукає abnormal temporal patterns.",
                    "best_with": "XAUUSD, BTCUSD, indices, активні FX majors; H4=context, H1=bias, M15=setup, M5=execution, tick=micro-timing; M1/tick replay для чесного execution backtest; WSL bridge ON після перевірки, Blend=0.00 для першого тренування.",
                    "train": "Вибери `mamba2_nexus_tick_intelligence` -> Apply scenario -> One-click launch Mamba-2 bridge -> тренуй окрему model version. Для першого тесту 3-6 місяців; для серйозного порівняння 1-3 роки. Після train порівняй Blend 0.00/0.05/0.10/0.15 на однакових датах.",
                    "avoid": "Це дуже потужний, але важкий research/live-candidate. Не став одразу у live з Blend > 0.15, без tick/M1 replay, без перевірки spread/slippage і без walk-forward. Якщо модель дає мало угод або зависає, зменши sequence length або вимкни sentiment/FinRL.",
                },
                "mamba2_ssd_hybrid_systems": {
                    "purpose": "Найчистіша Mamba-2 архітектура для реальної перевірки: Market Data -> Feature Extraction -> real Mamba-2 SSD -> xLSTM memory layer -> Attention reasoning -> RL execution agent -> MT5. Mamba відповідає за speed, long sequence efficiency і low latency; xLSTM за regime memory/state persistence; attention-style layers за relationships, cross-market logic і reasoning. Це більш практичний Mamba-2 кандидат, ніж надважкий Nexus.",
                    "best_with": "Research/live-candidate після WSL setup, M15/H1, XAUUSD/BTCUSD/indices, M1 replay для execution, увімкнений bridge, але `Blend=0.00` під час першого тренування.",
                    "train": "Натисни `One-click launch`, тренуй dedicated stack, переконайся що `wsl_mamba2_sidecar=trained`, потім порівнюй backtest з Blend 0.00/0.05/0.10/0.15 на однакових датах.",
                    "avoid": "Не став одразу в live з Blend > 0.15. Це найсильніша концепція, але вона має багато шарів і потребує walk-forward.",
                },
                "mamba2_ssd_state_space_rl": {
                    "purpose": "State Space + RL research: Mamba + PPO, Mamba + SAC, DreamerV3 + Mamba. Ідея: Mamba читає довгу послідовність станів, RL вирішує execution/risk/action style.",
                    "best_with": "Окремий research cycle, simulator, strict risk, transaction costs/slippage, M1/M5 replay.",
                    "train": "Спочатку тренуй supervised stack + Mamba-2 sidecar, потім перевіряй RL risk/execution. PPO безпечніший старт; SAC агресивніший; DreamerV3 тільки як майбутній service-lab.",
                    "avoid": "Не використовуй як перший live-сценарій. RL легко переадаптовується до бектесту.",
                },
                "mamba2_ssd_world_models": {
                    "purpose": "World Models: бот будує latent simulation market, тобто внутрішню модель того, як ринок може перейти між станами. Це DeepMind-style / Renaissance-style research direction.",
                    "best_with": "Довгі datasets, режимні/аномальні ринки, BTC/XAUUSD/indices, research supervisor і leaderboard comparison.",
                    "train": "Тренуй тільки окремою model version. Порівнюй не тільки PnL, а й стабільність по місяцях, drawdown, кількість угод і regime attribution.",
                    "avoid": "Не live-first. Якщо мало даних або багато fallback у логах, результат буде шумовий.",
                },
                "mamba2_ssd_multi_agent": {
                    "purpose": "Multi-agent trading AI: окремі агенти volatility, liquidity, execution, macro, news і sentiment дають сигнали в загальний risk-gated Mamba-2/xLSTM контур.",
                    "best_with": "News-sensitive symbols, XAUUSD, indices, BTCUSD, активний news ingest, sentiment service, regime detection.",
                    "train": "Тренуй після перевірки, що news/sentiment реально наповнюються. Порівнюй з hybrid scenario на тих самих датах.",
                    "avoid": "Не використовуй, якщо news ingest порожній або інтернет/feeds нестабільні.",
                },
                "mamba2_ssd_ccd_lab": {
                    "purpose": "Mamba-2 SSD Control Deck: практичний стартовий сценарій для реального WSL sidecar. CCD тут означає контрольну панель/coordination deck, а модельна основа залишається Mamba-2 SSD.",
                    "best_with": "Перший реальний Mamba-2 sidecar train, перевірка bridge, small blend A/B testing.",
                    "train": "One-click launch -> Train dedicated stack -> перевір `wsl_mamba2_sidecar` -> backtest Blend 0.00/0.05/0.10/0.15.",
                    "avoid": "Не очікуй магії без тренування sidecar. Smoke predict не є торговою моделлю.",
                },
                "precision_balanced_80_lab": {
                    "purpose": "Precision Balanced 80 — практичний режим для цілі Win rate 80%+ без надмірного зменшення кількості угод. Він піднімає entry confidence, вмикає regime guard, Mamba-2 SSD sidecar, xLSTM+TCN, order-flow proxy і помірний AI Exit.",
                    "best_with": "Перший precision-тест на XAUUSD/BTCUSD/EURUSD, M15 primary, M1 replay або tick replay, 1% risk, мінімум 20-30 угод на місяць, PF > 1.8, MaxDD бажано < 8%.",
                    "train": "Вибери `precision_balanced_80_lab` -> Apply scenario -> перевір `Runtime: Mamba-2 WSL (ON)` -> натренуй окрему model version -> Backtest через M1 replay. Якщо угод забагато і win rate нижче 80%, переходь до `precision_sniper_85_lab`.",
                    "avoid": "Не оцінюй тільки по win rate. Якщо PnL або expectancy падає, повернись до balanced/CCD. Не став Blend вище 0.20 без A/B тесту.",
                },
                "precision_sniper_85_lab": {
                    "purpose": "Precision Sniper 85 — суворіший фільтр для цілі Win rate 85%+. Він піднімає probability/entry thresholds, daily cap=2, вимагає сильнішого regime confirmation і використовує AI Exit як Trader-B gate.",
                    "best_with": "Коли Balanced вже дає позитивний PF/PnL, але win rate хочеться підняти. Добрий для XAUUSD/BTCUSD на активних сесіях, але тільки після M1/tick replay.",
                    "train": "Тренуй як нову model version. Потім backtest: той самий символ, той самий період, порівняй проти `precision_balanced_80_lab`. Приймати тільки якщо Win >= 80-85%, PF > 1.8, MaxDD < 6% і не менше 15-20 угод/місяць.",
                    "avoid": "Може зробити мало угод. Якщо менше 10 угод/місяць або PnL нижчий, це не покращення, навіть якщо win rate красивий.",
                },
                "precision_ultra_92_lab": {
                    "purpose": "Precision Ultra 92 — дослідницький ultra-sniper режим. Його мета не просто 92% win rate, а перевірити межу, де фільтр стає занадто жорстким. Daily cap=1, високі thresholds, AI Exit strict.",
                    "best_with": "Тільки research/A-B тест, коли треба зрозуміти, чи high-conviction модель справді має edge. Порівнюй на 3-6 місяцях, а не одному короткому відрізку.",
                    "train": "Тренуй окремо після Balanced/Sniper. Backtest приймай тільки якщо є позитивний monthly PnL, PF > 1.8, MaxDD < 4% і достатньо угод. Інакше це over-filter.",
                    "avoid": "Не live-first. Win rate 90-92% часто купується ціною нульової активності або маленького прибутку. Якщо угод мало, використовуй `precision_sniper_85_lab` або `precision_balanced_80_lab`.",
                },
                "timesnet_market_ai_lab": {
                    "purpose": "TimesNet Market AI Lab: multi-period temporal AI для циклів, імпульсів, volatility compression/expansion і regime shifts. Він додає окремий TimesNet probability у deep stack, а XGBoost director вирішує, як змішати його з xLSTM/PatchTST/TFT.",
                    "best_with": "M15/H1, XAUUSD/BTCUSD/indices, достатня історія, multi_arch_stack, Chronos-only foundation як стабільний контекст.",
                    "train": "Вибери сценарій -> Apply scenario -> тренуй нову model version. Після цього порівнюй з `patchtst_tft_live` і `chronos_balanced` на однакових датах. Якщо TimesNet увімкнув/вимкнув після тренування, потрібне нове тренування.",
                    "avoid": "Не вмикай як ще один важкий layer, якщо програма вже зависає або якщо тест ultra-scalping без якісного M1/tick replay.",
                },
                "dreamerv3_world_model_lab": {
                    "purpose": "DreamerV3 World Model Lab: ідея world-model RL, де агент вчиться у latent simulation market. У поточній desktop-збірці це research-only/fallback сценарій, а не готовий live-виконавець.",
                    "best_with": "Окремий research, довгі datasets, strict slippage/commission, Research Supervisor, backtest-only порівняння.",
                    "train": "Спочатку тренуй supervised stack/TimesNet/xLSTM. DreamerV3 позначений як `ray_rllib` runtime, але без окремого сервісу він не має вважатися повноцінним live RL.",
                    "avoid": "Не запускати в live як головну логіку, доки немає окремого DreamerV3 service bridge, simulator і walk-forward evidence.",
                },
                "muzero_roadmap_lab": {
                    "purpose": "MuZero Roadmap Lab: майбутній planner, який мав би вивчати dynamics/reward/policy та планувати дії. Зараз це чесно залишено як roadmap-disabled, щоб не створити фальшиве відчуття готовності.",
                    "best_with": "Документація, Research Supervisor, майбутній simulator/planner service.",
                    "train": "Поточний сценарій використовує безпечний supervised TimesNet/xLSTM контур. Справжній MuZero треба додавати окремим сервісом після побудови market simulator.",
                    "avoid": "Не використовувати як доказ SOTA live, бо MuZero-style planner ще не вбудований.",
                },
                "safe": {
                    "purpose": "Старий next_gen safe baseline. Він лишається для контролю, але прихований з основного `All`, щоб не змішувати стару архітектуру з новими 2026 сценаріями.",
                    "best_with": "Контрольний backtest, перевірка старої next_gen логіки, порівняння до Chronos/Mamba-2.",
                    "train": "Тренуй окрему next_gen model version. Не змішуй з `xlstm_chronos_lab` або Mamba-2 SSD sidecar.",
                    "avoid": "Не перший вибір для нового live. Для сучасного live краще `chronos_safe`, `chronos_balanced` або Mamba-2 Control Deck після перевірки.",
                },
                "adaptive_ai_scalping_2026": {
                    "purpose": "Найсильніша концепція для скальпінгу: regime AI визначає фазу ринку, setup AI шукає liquidity/FVG/displacement, RL/Risk AI керує розміром позиції, а ensemble голосує за фінальний сигнал.",
                    "best_with": "XAUUSD, US500/NAS100, M1/M5 execution, M15 context, low spread, London/NY sessions, tick collector, M1/tick replay backtest.",
                    "train": "Тренуй окрему model version. Primary TF: M5 або M15; context TF: M1/M5/M15/M30/H1. Для чесного тесту включай M1/tick replay, historical spread, slippage і walk-forward.",
                    "avoid": "Не став одразу на нічний live без тесту. Не використовуй при широкому spread, rollover, тонкому ринку або без tick/M1 даних.",
                },
                "renaissance_lab": {
                    "purpose": "Найкраща лабораторія anomaly/inefficiency research у стилі Renaissance: шукає неефективності через anomaly detection, robust z-score, приховані режими HMM/GMM, meta-labeling і ensemble confirmation. Ідея не в тому, щоб одна AI-модель вгадувала напрямок, а щоб багато малих статистичних переваг проходили суворий фільтр ризику.",
                    "best_with": "BTCUSD, XAUUSD, FX majors, indices; M15/H1 для research, M1/M5 як execution replay; feature selection, regime comparison, anomaly sweeps, strict risk і frozen-model backtest.",
                    "train": "Тренуй тільки як окрему model version. Рекомендовано 1-3 роки історії, primary TF M15, context TF M30/H1/H4/D1; для BTC додай M1/M5 execution replay. Після тренування обов'язково порівняй проти `hybrid_quant_smc_lab`, `chronos_balanced`, `regime_gmm_lab` і `regime_hmm_lab` на однакових датах.",
                    "avoid": "Не використовуй одразу в live. Це research-сценарій: HMM/anomaly можуть легко переадаптуватися, якщо не перевіряти walk-forward, drawdown, кількість угод і стабільність по режимах.",
                },
                "meta_label_guardian_lab": {
                    "purpose": "De Prado Meta-Label Guardian — це чистий Trader B за логікою Marcos Lopez de Prado. Trader A (`primary_signal`) каже тільки напрямок BUY/SELL. Triple Barrier перевіряє історично, чи такий сигнал досяг TP раніше за SL або дав позитивний результат. Meta-model вчиться відповідати не `куди піде ціна?`, а `чи варто взагалі брати цей сигнал і давати йому ризик?`.",
                    "best_with": "XAUUSD, BTCUSD, FX majors і indices на M15/H1; ситуації, де є багато первинних сигналів, але треба відсіяти слабкі: п'ятниця/вечір, низька волатильність, поганий режим, широкий spread, слабка впевненість моделі.",
                    "train": "Вибери `meta_label_guardian_lab` -> Apply scenario -> тренуй нову model version. Сценарій автоматично вмикає Triple Barrier, Meta-labeling, Sample Weighting, calendar/session/volatility context, order-flow proxy, regime filter, xLSTM+TCN context і XGBoost confirmation. Після тренування порівняй однаковий період з AI Exit OFF/ON, але базово AI Exit залишай OFF, бо Meta-label вже є головним фільтром.",
                    "avoid": "Не використовуй на дуже малих datasets або коли primary strategy майже не генерує сигналів: Meta-labeling потребує достатньо прикладів `добрий сигнал/поганий сигнал`. Якщо після backtest мало угод, знизь `ml_probability_threshold` з 0.64 до 0.60-0.62 або збільш період тренування.",
                },
                "renaissance_mamba1_lab": {
                    "purpose": "Mamba-1 версія Renaissance Lab: Mamba selective-state layer читає довшу послідовність anomaly/regime features, TCN ловить короткі імпульси, XGBoost/meta-labeling підтверджують вхід, а AI Exit/RL Risk не дають слабким сигналам пройти в угоду.",
                    "best_with": "BTCUSD, XAUUSD, indices і активні FX majors; M15 як primary TF, M1/M5 для execution replay; anomaly features, hidden-regime фільтр, order-flow/tick proxy і strict risk.",
                    "train": "Тренуй тільки як нову model version. Рекомендовано 1-3 роки історії, sequence length 96, мінімум 300 sequence samples. Після тренування порівняй проти `renaissance_lab`: якщо Mamba-1 дає кращий profit factor і менший drawdown на walk-forward, тоді його є сенс залишати.",
                    "avoid": "Не плутай з Mamba-2 SSD. Це Windows-friendly Mamba-style/Mamba-1 layer у нашому multi_arch_stack. Не став у live, якщо backtest має мало угод, сильний drawdown або нестабільність між місяцями.",
                },
                "renaissance_mamba_style": {
                    "purpose": "Renaissance Mamba-2 SSD Lab — це версія Renaissance-підходу з реальною Mamba-2 SSD через WSL bridge. Сценарій шукає статистичні неефективності через hidden regimes, robust anomaly/z-score, order-flow context і meta-labeling, а Mamba-2 SSD читає довгі послідовності станів як швидкий state-space brain.",
                    "best_with": "XAUUSD, BTCUSD, indices і активні FX majors; primary TF M15, context M30/H1/H4/D1; M1/tick replay для execution-перевірки; WSL bridge READY, `Train sidecar` ON, перший Blend 0.00-0.15.",
                    "train": "Вибери `renaissance_mamba_style` -> Apply scenario -> One-click launch Mamba-2 bridge -> тренуй тільки нову model version. Рекомендовано 1-3 роки історії, sequence length 128, мінімум 360 sequence samples. Після тренування порівняй з `renaissance_lab`, `renaissance_mamba1_lab` і `mamba2_ssd_hybrid_systems` на однаковому періоді.",
                    "avoid": "Не запускай одразу в live без walk-forward. Якщо bridge не READY або model status не показує `deep=trained@cuda`/sidecar trained, це ще не чесна Mamba-2 SSD модель. AI Exit у цьому сценарії вимкнений за замовчуванням, щоб не різати всі угоди.",
                },
                "hybrid_quant_smc_lab": {
                    "purpose": "Найкращий practical quant/SMC live candidate: SMC, статистика, цикли, order-flow, volatility modeling, AI sequence, RL risk і portfolio optimization працюють як один гібрид. Це головний практичний конкурент `mamba2_ssd_hybrid_systems` у A/B тестах.",
                    "best_with": "XAUUSD, majors, indices; M15/H1 swing або intraday; SMC/FVG/liquidity features; portfolio risk якщо торгуєш кілька символів.",
                    "train": "Тренуй як окрему сильну версію на 1-3 роки даних, потім walk-forward і останній місяць out-of-sample. Бажано порівняти з `chronos_balanced`.",
                    "avoid": "Не для швидкого MVP: багато шарів, тому без A/B тесту складно зрозуміти, що саме дає edge.",
                },
                "chronos_balanced": {
                    "purpose": "Найкращий practical live-safe benchmark: xLSTM + Chronos, AI Exit, regime context і RL risk без надмірної агресії. Саме з ним варто порівнювати Mamba-2 Nexus, Mamba-2 Hybrid і Hybrid SMC, щоб зрозуміти, чи складніший стек реально додає edge.",
                    "best_with": "M15/H1, XAUUSD/FX majors, backtrader або MT5 tester, strict risk ON, frozen-model backtest.",
                    "train": "Окрема model version. Тренуй на M15 з контекстом M30/H1/H4, мінімум кілька місяців, краще 1-3 роки. Після тренування запускай Python Backtest, потім MT5 Backtest.",
                    "avoid": "Не змішуй з моделлю, натренованою на `mamba_style` або іншому foundation mode.",
                },
                "chronos2_balanced": {
                    "purpose": "Найкращий Chronos-2 benchmark: той самий balanced xLSTM/risk контур, але foundation mode = `chronos2_only`, щоб чесно порівняти Chronos-2 проти Chronos-Bolt, Mamba-2 і Hybrid SMC на однакових датах.",
                    "best_with": "M15/H1, XAUUSD, BTCUSD, FX majors; однакові дати проти `chronos_balanced`, frozen-model backtest, M1 replay для execution.",
                    "train": "Тренуй тільки як окрему model version. Якщо змінюєш `chronos_only` на `chronos2_only`, стара модель не є чесним порівнянням, бо набір foundation features інший.",
                    "avoid": "Не став одразу в live: Chronos-2 важчий за Bolt Tiny і може бути повільнішим на CPU. Спершу перевір runtime, кількість угод, drawdown і чи немає foundation fallback.",
                },
                "chronos2_safe": {
                    "purpose": "Найобережніший Chronos-2 тест: xLSTM + Chronos-2 + AI Exit + unsupervised regime без RL/news агресії.",
                    "best_with": "Перший Chronos-2 backtest, XAUUSD/majors/BTCUSD, M15, strict risk ON, порівняння проти `chronos_safe`.",
                    "train": "Тренуй окрему model version. Це найкращий старт, якщо хочеш зрозуміти, чи Chronos-2 додає користь без зайвих шарів.",
                    "avoid": "Не очікуй багато угод, якщо AI Exit/strict risk занадто суворі. Для BTC може знадобитися `chronos2_btc_lab`.",
                },
                "chronos2_research": {
                    "purpose": "Research-сценарій Chronos-2 з TCN, sentiment, unsupervised regime, RL risk і ensemble confirmation.",
                    "best_with": "A/B експерименти, XAUUSD/indices/majors, macro/news-sensitive періоди, однакові дати проти `chronos2_balanced`.",
                    "train": "Тренуй окремо. Оцінюй не тільки PnL, а й кількість угод, drawdown, profit factor і стабільність по місяцях.",
                    "avoid": "Не перший live-вибір: багато шарів, тому складніше зрозуміти, що саме дає edge.",
                },
                "chronos2_btc_lab": {
                    "purpose": "BTC-орієнтований Chronos-2 сценарій: довший sequence context, TCN/order-flow proxy, м'якший entry confidence і AI Exit для більшої кількості угод.",
                    "best_with": "BTCUSD M15, context M30/H1/H4/D1, M1/M5 replay для execution, окремий BTC walk-forward.",
                    "train": "Тренуй окремо на BTC. Рекомендовано 1-3 роки історії; backtest роби на кількох місяцях, бо один місяць може бути випадковим.",
                    "avoid": "Не змішуй з XAUUSD моделлю. Якщо знову 1-2 угоди за місяць, перевір AI Exit і strict risk.",
                },
                "chronos2_scalper_context": {
                    "purpose": "Chronos-2 як вищий контекст для скальпера: не самостійний скальпер, а foundation-фільтр поверх tick speed/liquidity/FVG/order-flow логіки.",
                    "best_with": "M1/M5 execution, M15 context, XAUUSD/BTCUSD, low spread, London/NY, tick collector і M1/tick replay.",
                    "train": "Тренуй окремо. Порівнюй з `ai_scalper_lab`: якщо Chronos-2 зменшує погані входи без знищення кількості угод, сценарій корисний.",
                    "avoid": "Не використовуй без якісних M1/tick даних. Якщо backtest engine primary_tf, скальперний висновок буде слабкий.",
                },
                "ai_scalper_lab": {
                    "purpose": "Лабораторія окремого скальпера: шукає regime, liquidity sweep, displacement candle, FVG retest, tick speed, delta acceleration і rule-constrained RL.",
                    "best_with": "M1/M5 execution, XAUUSD, low spread, London/NY, small risk, strict spread/session filter, tick collector.",
                    "train": "Тренуй окремо. Почни з M5/M15 моделі, але backtest роби через M1/tick replay. Перевір min score, spread limit і session filter.",
                    "avoid": "Не використовуй на H1/D1 як основний сценарій. Не підходить при поганій якості тикових даних.",
                },
                "orderflow_tick_ai_lab": {
                    "purpose": "Order-flow напрямок: CNN/Transformer-style логіка читає ticks, microstructure, delta, imbalance і стакан/market-book proxy.",
                    "best_with": "Tick collector, market book якщо брокер дає дані, M1/M5, symbols з активним потоком тиков.",
                    "train": "Спочатку накопич якісні tick/M1 дані. Тренуй окрему версію і обов'язково тестуй із spread/slippage. Без тикової історії результат може бути умовним.",
                    "avoid": "Не очікуй користі, якщо дані тільки M15 OHLC і немає реального tick/order-flow контексту.",
                },
                "microservice_alpha": {
                    "purpose": "Паралельний alpha-стек з xLSTM + Chronos, sentiment, regime і RL directives. Добрий для перевірки майбутньої мікросервісної архітектури.",
                    "best_with": "Research mode, A/B comparison, external services поступово, M15/H1.",
                    "train": "Тренуй окремо після налаштування потрібних сервісів. Якщо сервіс вимкнений, перевір fallback у логах.",
                    "avoid": "Не перший вибір для простого live, якщо не хочеш обслуговувати додаткові runtime-компоненти.",
                },
                "patchtst_tft_live": {
                    "purpose": "Практичний Transformer time-series live-кандидат: PatchTST ловить довші патерни, TFT додає attention/variable-selection стиль.",
                    "best_with": "M15/H1, довший контекст, стабільні символи, порівняння проти `chronos_safe` і `tcn_live`.",
                    "train": "Потрібен retrain, бо змінюється sequence architecture. Бажано більше історії і walk-forward.",
                    "avoid": "Не вмикай на слабкому CPU з дуже коротким refresh, якщо live починає підвисати.",
                },
                "chronos_safe": {
                    "purpose": "Найобережніший сучасний старт: xLSTM + Chronos, AI Exit і regime filter без RL/news залежностей.",
                    "best_with": "Перший modern live-кандидат, M15, strict risk ON, 1% risk, XAUUSD або majors.",
                    "train": "Тренуй нову версію на M15. Після цього перевір останній місяць, потім 3-6 місяців, потім MT5 parity.",
                    "avoid": "Не найагресивніший варіант для скальпінгу; якщо потрібна швидкість, дивись `adaptive_ai_scalping_2026`.",
                },
                "institutional_feature_edge_lab": {
                    "purpose": "Лабораторія фіч: SMC, Gann/cycles, статистика, microstructure і alternative-data slots для пошуку справжнього edge.",
                    "best_with": "Feature selection, Calculation Selector, research sweeps, порівняння фіч групами.",
                    "train": "Вмикай групи поступово. Після зміни features завжди тренуй нову model version і порівнюй з baseline.",
                    "avoid": "Не додавай всі фічі без контролю: більше ознак не завжди означає кращий результат.",
                },
                "tcn_live": {
                    "purpose": "Швидкий temporal сценарій: xLSTM + TCN добре ловить локальні часові патерни без важкого Transformer runtime.",
                    "best_with": "M5/M15, VPS/CPU live, коли важливі швидкість і менше зависань.",
                    "train": "Retrain обов'язковий. Порівняй з `chronos_safe` і `tcn_benchmark` на одному періоді.",
                    "avoid": "Не очікуй глибокого довгого контексту як у PatchTST/TFT.",
                },
                "transformer_timeseries_lab": {
                    "purpose": "Research-порівняння PatchTST + TFT проти xLSTM/TCN/Mamba-style стеків.",
                    "best_with": "Довші datasets, M15/H1, GPU або сильний CPU, leaderboard comparison.",
                    "train": "Тренуй окремо. Запускай однаковий backtest period для чесного порівняння з іншими сценаріями.",
                    "avoid": "Не перший live-вибір, якщо ще немає стабільного baseline.",
                },
                "balanced": {
                    "purpose": "Старіший next_gen balanced: xLSTM + GRU + Mamba-style + ensemble і всі foundation sources.",
                    "best_with": "Порівняння зі старою архітектурою, M15, research/backtest.",
                    "train": "Потрібна окрема next_gen model version. Не використовуй модель з `xlstm_chronos_lab`.",
                    "avoid": "Для нового live частіше краще `chronos_safe` або `chronos_balanced`.",
                },
                "news_sentiment_alpha": {
                    "purpose": "Новинний alpha-сценарій: FinBERT/news sentiment додає напрямок, confidence і volatility impact до ринкового контексту.",
                    "best_with": "XAUUSD, USDJPY, indices, macro calendar, central bank speeches, активний news ingest.",
                    "train": "Тренуй окремо і перевір, чи news feed реально наповнюється. Backtest без історичних новин може недооцінити або спотворити сценарій.",
                    "avoid": "Не використовуй як єдиний аргумент входу; sentiment має бути допоміжним фільтром.",
                },
                "tcn_benchmark": {
                    "purpose": "Чистий benchmark для TCN: потрібен, щоб зрозуміти, чи TCN реально додає edge у порівнянні з базою.",
                    "best_with": "A/B тест на тих самих датах, символі, ризику і spread.",
                    "train": "Тренуй окремо і порівнюй з `chronos_safe` та `tcn_live`.",
                    "avoid": "Не оцінюй по одному дуже короткому місяцю; benchmark потребує кількох періодів.",
                },
                "rl_sac_sb3_lab": {
                    "purpose": "RL SAC для адаптивного risk sizing/execution style. SAC добре працює з continuous-control, але легко переадаптовується.",
                    "best_with": "Тільки research, simulator, strict rule constraints, невеликий risk.",
                    "train": "Спочатку натренуй supervised baseline, потім RL policy. Перевір walk-forward і drawdown before live.",
                    "avoid": "Не став у live без довгої симуляції, reward validation і обмежень ризику.",
                },
                "rl_ppo_sb3_lab": {
                    "purpose": "PPO як стабільніший RL baseline для risk/execution порівнянь.",
                    "best_with": "Research, conservative risk, порівняння з SAC/TD3.",
                    "train": "Тренуй після базової моделі. PPO має оцінювати risk decision, а не замінювати весь сигнал.",
                    "avoid": "Не використовуй без transaction costs/slippage у симуляторі.",
                },
                "regime_gmm_lab": {
                    "purpose": "GMM regime detector кластеризує ринок на режими: trend, mean reversion, volatility expansion, accumulation/manipulation/news-like states.",
                    "best_with": "Будь-який основний сценарій як regime filter, M15/H1.",
                    "train": "Тренуй/перевіряй на довшій історії. Добрий baseline, бо не має важких залежностей.",
                    "avoid": "Не використовуй сам по собі як entry model.",
                },
                "regime_bayesian_switching_lab": {
                    "purpose": "Bayesian switching дає м'якші імовірні переходи між режимами, корисно для ринку, який часто змінює фазу.",
                    "best_with": "Volatility balance router, AI Exit, conservative entries.",
                    "train": "Порівняй з GMM на тих самих періодах. Дивись не тільки winrate, а й drawdown.",
                    "avoid": "Не ускладнюй ним стек, якщо GMM вже дає стабільний результат.",
                },
                "fincast_finance_lab": {
                    "purpose": "Finance TSFM proxy lab: тестує ідею finance-native foundation context з консервативним AI Exit.",
                    "best_with": "External runtime experiments, M15/H1, capital preservation tests.",
                    "train": "Перевір external runtime/env root. Якщо runtime disabled, сценарій працює як proxy і потребує чесного порівняння.",
                    "avoid": "Не live-first, якщо зовнішня модель не налаштована.",
                },
                "chronosx_covariate_lab": {
                    "purpose": "ChronosX-style covariate research: додає новини, regime і RL directives як додаткові covariates.",
                    "best_with": "News ingest, macro symbols, XAUUSD, USDJPY.",
                    "train": "Тренуй окремо і перевір, які covariates реально доступні на іншому комп'ютері/VPS.",
                    "avoid": "Не використовуй для порівняння з моделлю без covariates.",
                },
                "tirex_xlstm_lab": {
                    "purpose": "TiRex-inspired xLSTM lab для експериментів з alternative foundation/runtime і xLSTM core.",
                    "best_with": "Research only, external model env root, long context.",
                    "train": "Спершу перевір, що модель/середовище реально доступні локально. Далі тренуй окрему версію.",
                    "avoid": "Не для першого live, якщо runtime не перевірений.",
                },
                "kronos_finance_lab": {
                    "purpose": "Kronos finance proxy lab для перевірки finance-native foundation ідей у Chronos-first стеку.",
                    "best_with": "External runtime, research sweeps, M15/H1.",
                    "train": "Тільки окрема версія. Спочатку перевір шлях до model env і лог завантаження.",
                    "avoid": "Не очікуй повної сили Kronos, якщо runtime disabled.",
                },
                "moirai_moe_prob_lab": {
                    "purpose": "Moirai-MoE probabilistic proxy: корисний для distribution-aware forecast і uncertainty-aware risk.",
                    "best_with": "Probabilistic comparison, volatility_balance router, RL risk.",
                    "train": "Тренуй окремо і оцінюй не тільки PnL, а й calibration/uncertainty поведінку.",
                    "avoid": "Не перший live-кандидат, якщо потрібна простота.",
                },
                "sundial_prob_lab": {
                    "purpose": "Sundial proxy lab для обережних probabilistic сценаріїв з regime context.",
                    "best_with": "Research, cautious risk, uncertainty tests.",
                    "train": "Тренуй окремо і порівнюй з `chronos_safe`.",
                    "avoid": "Не використовуй без перевірки runtime/fallback.",
                },
                "timemoe_scale_lab": {
                    "purpose": "Time-MoE scale lab для перевірки масштабованих time-series MoE ідей разом з xLSTM/TCN та RL risk.",
                    "best_with": "Research sweeps, довші історії, GPU/потужний CPU.",
                    "train": "Окрема версія; порівняти з TCN і Transformer scenarios на однакових датах.",
                    "avoid": "Не як перший live, бо це high-research напрямок.",
                },
                "regime_hmm_lab": {
                    "purpose": "HMM regime detector: класичний режимний підхід, якщо встановлений `hmmlearn`; інакше бот переходить у safe fallback.",
                    "best_with": "Trend/flat/volatility segmentation, AI Exit, strict risk.",
                    "train": "Перевір залежність `hmmlearn`. Порівняй з GMM, бо GMM часто стабільніший у desktop setup.",
                    "avoid": "Не покладайся на HMM, якщо в логах видно fallback.",
                },
                "regime_hdbscan_lab": {
                    "purpose": "HDBSCAN density clustering шукає щільні/аномальні режими без жорсткого припущення про форму кластерів.",
                    "best_with": "Anomaly/regime research, volatility expansion, manipulation-like periods.",
                    "train": "Потрібен пакет `hdbscan`; якщо його немає, буде fallback. Тестуй на довшій історії.",
                    "avoid": "Не використовуй для коротких datasets: density clustering може бути нестабільним.",
                },
                "rl_td3_sb3_lab": {
                    "purpose": "TD3 continuous-control RL для консервативного порівняння з SAC/PPO у risk/execution задачах.",
                    "best_with": "Research simulator, strict risk caps, transaction costs.",
                    "train": "Після supervised baseline. Окремо валідуй reward, drawdown і turnover.",
                    "avoid": "Не live-first; TD3 може бути чутливим до reward design.",
                },
                "current_safe": {
                    "purpose": "Старий контрольний baseline без deep sequence stack. Потрібен, щоб бачити, чи нові AI справді кращі.",
                    "best_with": "Контрольний backtest, простий CPU/VPS, швидка перевірка символу.",
                    "train": "Можна тренувати швидше, ніж deep stacks. Використовуй як baseline перед складними сценаріями.",
                    "avoid": "Не очікуй переваг сучасних sequence/foundation моделей.",
                },
                "safe": {
                    "purpose": "Next_gen safe baseline: xLSTM + GRU + Mamba-style + XGBoost, TimesFM-only і strict risk.",
                    "best_with": "Порівняння зі старою next_gen гілкою, M15, контрольні тести.",
                    "train": "Окрема next_gen model version. Не змішуй з `current` або `xlstm_chronos_lab`.",
                    "avoid": "Для нового live частіше краще `chronos_safe`.",
                },
                "research": {
                    "purpose": "Mamba Style research: контрольована лабораторія Mamba-style core + xLSTM/GRU + XGBoost. Це Windows-safe sequence ensemble, а не реальна Linux Mamba-2 SSD.",
                    "best_with": "Mamba-2 порівняння, M15, TimesFM-only foundation context, strict risk.",
                    "train": "Тренуй окремо в `mamba_style`. Ця модель не взаємозамінна з Chronos/xLSTM family.",
                    "avoid": "Не плутай із `mamba2_ssd_lab`: це Windows-safe Mamba-style lab, а реальна Linux/WSL Mamba-2 SSD живе в окремому стеку `mamba2_ssd_lab`.",
                },
                "rl_dreamerv3_rllib_lab": {
                    "purpose": "Експериментальний DreamerV3/Ray RLlib service bridge. На desktop live має працювати тільки через fallback або окремий RLlib сервіс.",
                    "best_with": "Окремий research server, Ray RLlib service, симулятор, не live-first.",
                    "train": "Не починай з нього. Спершу стабільний supervised baseline, потім окремий RLlib експеримент.",
                    "avoid": "Не використовуй у live без окремого сервісу і довгої валідації.",
                },
            }

    def _scenario_detail_text(self, scenario_key: str) -> str:
            scenario = self.stack_scenario_lookup.get(str(scenario_key or "").strip())
            if scenario is None:
                return "Сценарій не знайдено."
            rating = scenario_rating(scenario.key)
            details = self._scenario_detail_overrides().get(scenario.key, {})
            layers = self._scenario_layer_labels(scenario.key)
            settings = scenario.settings or {}
            foundation = str(settings.get("next_gen_foundation_mode", "-"))
            runtime = str(settings.get("experimental_foundation_runtime", "disabled"))
            router = str(settings.get("next_gen_router_mode", "-"))
            sequence_backend = str(settings.get("sequence_backend", "-"))
            strict_risk = "ON" if bool(settings.get("next_gen_use_strict_risk_layer", False)) else "за налаштуванням"
            retrain = "Так. Для чесного результату роби окрему trained model version після зміни Scenario, Stack family, Layer preset, sequence architecture, foundation/runtime або ключових AI layers."
            if scenario.key in {"current_safe", "regime_gmm_lab", "regime_bayesian_switching_lab", "regime_hmm_lab", "regime_hdbscan_lab"}:
                retrain = "Бажано так, якщо сценарій впливає на features/model stack. Для чистого regime overlay можна A/B тестувати, але для фінального порівняння краще окрема model version."
            return (
                f"{scenario.title}\n"
                f"Scenario key: {scenario.key}\n\n"
                f"Group: {self._scenario_group(scenario)}\n"
                f"Рейтинг: #{int(rating.get('rank', 900) or 900)} | {int(rating.get('score', 0) or 0)}/100 | "
                f"{rating.get('tier', '-')} | Ризик: {rating.get('risk', '-')}\n\n"
                f"Що це:\n{details.get('purpose', scenario.description)}\n\n"
                f"З чим іде в програмі:\n"
                f"Stack family: {scenario.stack_family}\n"
                f"Layer preset: {scenario.base_preset_key}\n"
                f"Sequence backend: {sequence_backend}\n"
                f"Foundation mode: {foundation}\n"
                f"External runtime: {runtime}\n"
                f"Router: {router}\n"
                f"Strict risk gate: {strict_risk}\n"
                f"Активні AI/layer-и: {', '.join(layers) if layers else 'немає окремих layer toggles'}\n\n"
                f"Де краще застосовувати:\n{details.get('best_with', 'Backtest/live comparison після окремого тренування.')}\n\n"
                f"Як встановити цей Scenario:\n"
                f"1. Відкрий вкладку `Layers` або `Controls`.\n"
                f"2. У полі `Scenario` вибери `{scenario.key}`.\n"
                f"3. Натисни `Apply scenario`.\n"
                f"4. Перевір, що `Stack family` став `{scenario.stack_family}`, а `Layer preset` став `{scenario.base_preset_key}`.\n"
                f"5. Якщо сценарій новий для цього symbol/timeframe, переходь у `Training` і тренуй окрему версію моделі.\n\n"
                f"Як тренувати найкраще:\n{details.get('train', 'Тренуй окрему model version, після цього запускай Python Backtest, MT5 Backtest і порівнюй з baseline на однакових датах.')}\n\n"
                f"Коли НЕ застосовувати:\n{details.get('avoid', 'Не використовуй у live без backtest, MT5 parity і перевірки логів.')}\n\n"
                f"Чи треба перенавчати модель:\n{retrain}\n\n"
                f"Практичний порядок перевірки:\n"
                f"1. Train model stack на потрібному symbol/timeframe.\n"
                f"2. Python Backtest на останньому місяці.\n"
                f"3. Backtest на 3-6 місяцях.\n"
                f"4. MT5 Strategy Tester/parity, якщо сценарій кандидат на live.\n"
                f"5. Тільки після цього live з малим risk і журналом причин входу/відмови."
            )

    def _apply_scenario_from_help(self, scenario_key: str) -> None:
            if scenario_key not in self.stack_scenario_lookup:
                return
            self.stack_scenario_var.set(scenario_key)
            self._apply_scenario_key(scenario_key, show_message=True)
            self._show_scenario_help(scenario_key)

    def _show_scenario_help(self, scenario_key: str) -> None:
            scenario = self.stack_scenario_lookup.get(str(scenario_key or "").strip())
            if scenario is None:
                messagebox.showwarning("Scenario", "Scenario not found.")
                return
            existing = getattr(self, "scenario_info_window", None)
            try:
                if existing is not None and existing.winfo_exists():
                    if getattr(self, "_scenario_info_window_key", None) == scenario.key:
                        self._raise_auxiliary_window(existing)
                        return
                    existing.destroy()
            except tk.TclError:
                pass

            rating = scenario_rating(scenario.key)
            score = int(rating.get("score", 0) or 0)
            accent = "#0f9f6e" if score >= 88 else "#1769e0" if score >= 70 else "#b7791f"

            window = tk.Toplevel(self.root)
            self.scenario_info_window = window
            self._scenario_info_window_key = scenario.key
            window.title(f"Scenario: {scenario.title}")
            window.geometry("980x760")
            window.minsize(780, 560)
            window.configure(bg="#f4f7fb")
            self._mark_auxiliary_window(window)

            shell = tk.Frame(window, bg="#f4f7fb", padx=18, pady=18)
            shell.pack(fill="both", expand=True)
            shell.grid_columnconfigure(0, weight=1)
            shell.grid_rowconfigure(2, weight=1)

            hero = tk.Frame(shell, bg="#ffffff", padx=18, pady=16, highlightbackground="#d8e1ec", highlightthickness=1)
            hero.grid(row=0, column=0, sticky="ew")
            hero.grid_columnconfigure(0, weight=1)
            tk.Frame(hero, bg=accent, height=4).grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 12))
            tk.Label(
                hero,
                text=scenario.title,
                bg="#ffffff",
                fg="#102033",
                font=("Segoe UI Semibold", 22),
                anchor="w",
            ).grid(row=1, column=0, sticky="w")
            badge_specs = [
                ("Rank", f"#{rating.get('rank', '-')}", "#eef4fb", "#23415f"),
                ("Score", f"{rating.get('score', '-')}/100", "#eaf8f1", "#0b6848"),
                ("Risk", str(rating.get("risk", "-")), "#fff6df", "#8a5b00"),
            ]
            for index, (label, value, bg_color, fg_color) in enumerate(badge_specs, start=1):
                tk.Label(
                    hero,
                    text=f"{label}: {value}",
                    bg=bg_color,
                    fg=fg_color,
                    font=("Segoe UI Semibold", 9),
                    padx=10,
                    pady=5,
                ).grid(row=1, column=index, sticky="e", padx=(8, 0))
            tk.Label(
                hero,
                text=f"{scenario.key} | family={scenario.stack_family} | preset={scenario.base_preset_key}",
                bg="#ffffff",
                fg="#61748a",
                font=("Segoe UI", 10),
                wraplength=900,
                justify="left",
                anchor="w",
            ).grid(row=2, column=0, columnspan=4, sticky="ew", pady=(10, 0))

            hint = tk.Label(
                shell,
                text="Це інформаційне вікно не змінює налаштування саме по собі. Якщо хочеш застосувати сценарій, натисни кнопку внизу.",
                bg="#f4f7fb",
                fg="#4f6278",
                font=("Segoe UI", 9),
                anchor="w",
                justify="left",
                wraplength=920,
            )
            hint.grid(row=1, column=0, sticky="ew", pady=(10, 8))

            body_card = tk.Frame(shell, bg="#ffffff", highlightbackground="#d8e1ec", highlightthickness=1)
            body_card.grid(row=2, column=0, sticky="nsew")
            body_card.grid_columnconfigure(0, weight=1)
            body_card.grid_rowconfigure(0, weight=1)

            text = tk.Text(
                body_card,
                wrap="word",
                bg="#ffffff",
                fg="#203040",
                relief="flat",
                font=("Segoe UI", 11),
                padx=22,
                pady=20,
                borderwidth=0,
                highlightthickness=0,
            )
            scroll = ttk.Scrollbar(body_card, orient="vertical", command=text.yview)
            text.configure(yscrollcommand=scroll.set)
            text.grid(row=0, column=0, sticky="nsew")
            scroll.grid(row=0, column=1, sticky="ns")
            text.insert("1.0", self._scenario_detail_text(scenario.key))
            text.tag_configure("section", foreground="#102033", font=("Segoe UI Semibold", 11))
            for section in [
                "Що це:",
                "З чим іде в програмі:",
                "Де краще застосовувати:",
                "Як встановити цей Scenario:",
                "Як тренувати найкраще:",
                "Коли НЕ застосовувати:",
                "Чи треба перенавчати модель:",
                "Практичний порядок перевірки:",
            ]:
                start = "1.0"
                while True:
                    pos = text.search(section, start, stopindex="end")
                    if not pos:
                        break
                    end = f"{pos}+{len(section)}c"
                    text.tag_add("section", pos, end)
                    start = end
            text.configure(state="disabled")
            self._bind_text_actions(text, f"scenario help {scenario.key}")

            buttons = ttk.Frame(shell, style="Root.TFrame")
            buttons.grid(row=3, column=0, sticky="ew", pady=(12, 0))
            ttk.Button(
                buttons,
                text=self._with_icon("◉", "Застосувати цей Scenario"),
                style="Accent.TButton",
                command=lambda key=scenario.key: self._apply_scenario_from_help(key),
            ).pack(side="left")
            ttk.Button(buttons, text=self._with_icon("×", "Закрити"), style="Neutral.TButton", command=window.destroy).pack(side="right")
            self._raise_auxiliary_window(window)

    def _load_latest_preset_benchmark_summary(self) -> None:
            latest_files = sorted(
                Path("outputs").glob("preset_benchmark_*.csv"),
                key=lambda item: item.stat().st_mtime,
                reverse=True,
            )
            if not latest_files:
                return
            self._update_preset_benchmark_scoreboard(latest_files[0])

    def _update_preset_benchmark_scoreboard(self, summary_path: str | Path) -> None:
            try:
                frame = pd.read_csv(summary_path)
            except Exception as exc:
                self.preset_benchmark_var.set(f"Cannot read preset benchmark summary: {exc}")
                return
            if frame.empty:
                self.preset_benchmark_var.set("Preset benchmark summary is empty.")
                return

            ranked = frame.copy()
            for column in ("net_pnl", "profit_factor", "max_drawdown", "ending_equity"):
                if column in ranked.columns:
                    ranked[column] = pd.to_numeric(ranked[column], errors="coerce")

            best_pnl = ranked.sort_values("net_pnl", ascending=False).iloc[0]
            best_pf = ranked.sort_values("profit_factor", ascending=False).iloc[0]
            lowest_dd = ranked.sort_values("max_drawdown", ascending=True).iloc[0]
            self.preset_benchmark_var.set(
                f"Best net PnL: {best_pnl.get('preset_title', best_pnl.get('preset_key', '-'))} | "
                f"PnL {float(best_pnl.get('net_pnl', 0.0)):.2f} | equity {float(best_pnl.get('ending_equity', 0.0)):.2f}\n"
                f"Best profit factor: {best_pf.get('preset_title', best_pf.get('preset_key', '-'))} | "
                f"PF {float(best_pf.get('profit_factor', 0.0)):.3f}\n"
                f"Lowest drawdown: {lowest_dd.get('preset_title', lowest_dd.get('preset_key', '-'))} | "
                f"DD {float(lowest_dd.get('max_drawdown', 0.0)):.2%}\n"
                f"Source: {Path(summary_path).resolve()}"
            )

    def _enable_mamba2_ssd_runtime_settings(self) -> bool:
            if not self._is_mamba2_ssd_runtime_context():
                return False
            self.experimental_foundation_runtime_var.set("mamba2_ssd_wsl")
            self.wsl_mamba2_bridge_enabled_var.set(True)
            self.wsl_mamba2_bridge_auto_start_var.set(True)
            self.wsl_mamba2_train_sidecar_var.set(True)
            self.config.experimental_foundation_runtime = "mamba2_ssd_wsl"
            self.app.config.experimental_foundation_runtime = "mamba2_ssd_wsl"
            self.config.wsl_mamba2_bridge_enabled = True
            self.app.config.wsl_mamba2_bridge_enabled = True
            self.config.wsl_mamba2_bridge_auto_start = True
            self.app.config.wsl_mamba2_bridge_auto_start = True
            self.config.wsl_mamba2_train_sidecar = True
            self.app.config.wsl_mamba2_train_sidecar = True
            return True

    def _enable_mamba3_runtime_settings(self) -> bool:
            if not self._is_mamba3_runtime_context():
                return False
            self.experimental_foundation_runtime_var.set("mamba3_ssm_linux")
            self.config.experimental_foundation_runtime = "mamba3_ssm_linux"
            self.app.config.experimental_foundation_runtime = "mamba3_ssm_linux"
            self.config.linux_mamba3_bridge_enabled = True
            self.app.config.linux_mamba3_bridge_enabled = True
            self.config.linux_mamba3_bridge_auto_start = True
            self.app.config.linux_mamba3_bridge_auto_start = True
            self.config.linux_mamba3_train_sidecar = True
            self.app.config.linux_mamba3_train_sidecar = True
            self.config.wsl_mamba2_bridge_enabled = False
            self.app.config.wsl_mamba2_bridge_enabled = False
            self.config.wsl_mamba2_bridge_auto_start = False
            self.app.config.wsl_mamba2_bridge_auto_start = False
            self.config.wsl_mamba2_train_sidecar = False
            self.app.config.wsl_mamba2_train_sidecar = False
            self.wsl_mamba2_bridge_enabled_var.set(False)
            self.wsl_mamba2_bridge_auto_start_var.set(False)
            self.wsl_mamba2_train_sidecar_var.set(False)
            return True

    def _persist_session_settings(self, show_message: bool = False) -> bool:
            self._session_autosave_in_progress = True
            try:
                self._sync_layer_toggles_to_config()
                self._sync_session_settings_to_config()
                self._sync_windows_startup_registration(log_change=False)
                save_config(self.config, self.config_path)
                self._persist_ui_session_state()
            except Exception as exc:
                self._append_log(f"Cannot save session settings: {exc}")
                if show_message:
                    messagebox.showerror("Settings", f"Cannot save settings:\n{exc}")
                return False
            finally:
                self._session_autosave_in_progress = False
            self._append_log(f"Session settings saved to {self.config_path}")
            if show_message:
                messagebox.showinfo("Settings", "Current symbols and session settings saved.")
            return True

    def _sync_windows_startup_registration(self, *, log_change: bool = True) -> None:
            startup_enabled = bool(self.auto_launch_and_resume_live_on_windows_startup_var.get())
            launcher_path = self._startup_launcher_path
            if startup_enabled and not os.environ.get("APPDATA"):
                raise RuntimeError("APPDATA is not available. Cannot configure Windows Startup on this machine.")
            for legacy_path in getattr(self, "_legacy_startup_launcher_paths", []):
                if legacy_path != launcher_path and legacy_path.exists():
                    legacy_path.unlink()
                    if log_change:
                        self._append_log(f"Removed legacy Windows startup launcher: {legacy_path}")
            if startup_enabled:
                launcher_path.parent.mkdir(parents=True, exist_ok=True)
                project_root = Path(__file__).resolve().parent
                launcher_body = (
                    "@echo off\n"
                    f'cd /d "{project_root}"\n'
                    f"{self._startup_launch_command()}\n"
                )
                launcher_path.write_text(launcher_body, encoding="utf-8")
                if log_change:
                    self._append_log(f"Windows startup launcher enabled: {launcher_path}")
                return
            if launcher_path.exists():
                launcher_path.unlink()
                if log_change:
                    self._append_log(f"Windows startup launcher removed: {launcher_path}")

    def _save_feature_settings(self) -> None:
            self._sync_feature_selection_to_config()
            if self._persist_session_settings(show_message=False):
                self._append_log("Calculation inputs saved to config.json")
                messagebox.showinfo("Calculation Inputs", "Selected groups and features for layer calculations were saved to config.json.")

    def _sync_layer_toggles_to_config(self) -> None:
            if (
                not self.layer_toggle_vars["use_legacy_signal_pipeline"].get()
                and not self.layer_toggle_vars["enable_feature_pipeline"].get()
            ):
                self.layer_toggle_vars["use_legacy_signal_pipeline"].set(True)
            for key, variable in self.layer_toggle_vars.items():
                value = bool(variable.get())
                setattr(self.config.layer_toggles, key, value)
                setattr(self.app.config.layer_toggles, key, value)
            scalper_var = self.layer_toggle_vars.get("enable_ai_scalper_layer")
            scalper_layer_enabled = bool(scalper_var.get()) if scalper_var is not None else False
            if bool(self.scalper_enabled_var.get()) != scalper_layer_enabled:
                self.scalper_enabled_var.set(scalper_layer_enabled)
            self.config.sequence_backend = self.sequence_backend_var.get().strip() or "torch_lstm"
            self.app.config.sequence_backend = self.config.sequence_backend
            self._sync_feature_selection_to_config()
            self._refresh_layer_summary()
            self._refresh_training_summary()
            self._apply_gann_block_state()

    def _on_layer_toggle_change(self) -> None:
            self._sync_layer_toggles_to_config()
            self._append_log("Layer stack updated: " + ", ".join(self.config.layer_toggles.active_layers()))
            self._append_training_log("Training stack components updated: " + ", ".join(self._active_training_component_labels()))
            self._schedule_light_status_refresh(delay_ms=600)
            self._schedule_session_autosave()

    def _save_layer_settings(self) -> None:
            if self._persist_session_settings(show_message=False):
                self._append_log("Layer settings saved to config.json")
                messagebox.showinfo("Layers", "Layer settings saved to config.json")

    def _save_training_settings(self) -> None:
            if self._persist_session_settings(show_message=False):
                self._append_log("Training settings saved to config.json")
                self._append_training_log("Training settings saved to config.json")
                messagebox.showinfo("Training", "Training settings saved to config.json")

    def _save_control_center_settings(self) -> None:
            if self._persist_session_settings(show_message=False):
                self._refresh_backtest_help()
                self._refresh_preset_summary()
                self._append_log("Control Center settings saved to config.json")
                messagebox.showinfo(
                    "Control Center",
                    "Головні параметри збережені. Нові backtest/live запуски будуть використовувати ці значення.",
                )

    def _run_preset_benchmarks(self) -> None:
            symbols = self._selected_symbols()
            if not symbols:
                messagebox.showwarning("Preset Benchmarks", "Select at least one symbol.")
                return
            settings = self._validated_settings()
            if settings is None or self._is_worker_busy():
                return
            bars = int(settings["bars"])
            preset_keys = [preset.key for preset in self.layer_presets]

            def job() -> None:
                try:
                    self.app.run_preset_backtests(
                        symbols=symbols,
                        timeframe=self.timeframe_var.get(),
                        bars=bars,
                        start_date=str(settings["start_date"]),
                        end_date=str(settings["end_date"]),
                        initial_deposit=float(settings["initial_deposit"]),
                        lot_mode=str(settings["lot_mode"]),
                        fixed_lot=float(settings["fixed_lot"]),
                        preset_keys=preset_keys,
                        progress_callback=self.event_queue.put,
                    )
                    self.event_queue.put({"type": "status", "message": "Preset benchmark sweep finished"})
                except Exception as exc:
                    self.event_queue.put({"type": "error", "message": f"Preset benchmark failed: {exc}"})
                finally:
                    self.event_queue.put({"type": "job_done", "mode": "preset_benchmarks"})

            self._launch_worker(job, mode="preset_benchmarks")
            self.mode_var.set("Preset Benchmarks")
            self.status_var.set(f"Running preset benchmark sweep for {', '.join(symbols)}")
            self._append_log(
                f"Preset benchmark queued for {', '.join(symbols)} | tf={self.timeframe_var.get()} | "
                f"bars={bars} | period={settings['start_date'] or '-'}..{settings['end_date'] or '-'}"
            )

    def _set_config_layer_toggle(self, key: str, enabled: bool) -> None:
            for cfg in (self.config, self.app.config):
                toggles = getattr(cfg, "layer_toggles", None)
                if toggles is not None and hasattr(toggles, key):
                    setattr(toggles, key, bool(enabled))

    def _apply_model_record_layer_toggles_to_config(self, record: dict[str, object]) -> None:
            layer_toggle_payload = dict(record.get("layer_toggles", {}) or {})
            if layer_toggle_payload:
                for key, value in layer_toggle_payload.items():
                    self._set_config_layer_toggle(str(key), bool(value))
                return

            active_layers = {str(item).strip().lower() for item in list(record.get("active_layers", []))}
            layer_map = {
                "use_legacy_signal_pipeline": "legacy_signal_pipeline",
                "enable_feature_pipeline": "feature_pipeline",
                "enable_gann_layer": "gann_layer",
                "enable_triple_barrier_labeling": "triple_barrier_labeling",
                "enable_meta_labeling": "meta_labeling",
                "enable_sample_weighting": "sample_weighting",
                "enable_model_registry": "model_registry",
                "enable_sequence_models": "sequence_models",
                "enable_xlstm_layer": "xlstm_layer",
                "enable_tcn_layer": "tcn_layer",
                "enable_patchtst_layer": "patchtst_layer",
                "enable_tft_layer": "tft_layer",
                "enable_timesnet_layer": "timesnet_layer",
                "enable_orderflow_tick_ai_layer": "orderflow_tick_ai_layer",
                "enable_ai_scalper_layer": "ai_scalper_layer",
                "enable_gru_layer": "gru_layer",
                "enable_mamba_layer": "mamba_layer",
                "enable_xgboost_stacker": "xgboost_stacker",
                "enable_regime_ml": "regime_ml",
                "enable_ai_exit_layer": "ai_exit_layer",
                "enable_portfolio_optimization_layer": "portfolio_optimization_layer",
                "enable_ensemble_layer": "ensemble_layer",
                "enable_finrl_layer": "finrl_layer",
                "enable_onnx_inference": "onnx_inference",
            }
            for key, layer_name in layer_map.items():
                self._set_config_layer_toggle(key, layer_name in active_layers)

    def _validated_settings(self) -> dict[str, object] | None:
            try:
                bars = int(self.bars_var.get())
                refresh_seconds = int(self.refresh_var.get())
                initial_deposit = float(self.initial_deposit_var.get())
                risk_percent = float(self.risk_percent_var.get())
                entry_confidence_threshold = float(self.entry_confidence_threshold_var.get())
                ml_probability_threshold = float(self.ml_probability_threshold_var.get())
                max_trades_per_day = int(self.max_trades_per_day_var.get())
                max_drawdown_percent = float(self.max_drawdown_percent_var.get())
                profit_lock_trigger_percent = float(self.profit_lock_trigger_percent_var.get())
                profit_lock_giveback_percent = float(self.profit_lock_giveback_percent_var.get())
                fixed_lot = float(self.fixed_lot_var.get())
                top_down_min_agreement = int(self.top_down_gate_min_agreement_var.get())
            except ValueError:
                messagebox.showerror("Settings", "Bars/refresh, daily trade cap, and top-down min agreement must be integers. Deposit, risk, entry confidence, ML probability threshold, max drawdown, profit-lock, and lot size must be numbers.")
                return None
            if bars <= 0 or refresh_seconds <= 0:
                messagebox.showerror("Settings", "Bars and refresh seconds must be positive.")
                return None
            if initial_deposit <= 0:
                messagebox.showerror("Settings", "Initial deposit must be positive.")
                return None
            if risk_percent <= 0 or risk_percent > 100:
                messagebox.showerror("Settings", "Risk percent must be between 0 and 100.")
                return None
            if entry_confidence_threshold < 0 or entry_confidence_threshold > 1:
                messagebox.showerror("Settings", "Entry confidence must be between 0.00 and 1.00.")
                return None
            if ml_probability_threshold < 0 or ml_probability_threshold > 1:
                messagebox.showerror("Settings", "ML probability threshold must be between 0.00 and 1.00.")
                return None
            if max_trades_per_day < 0:
                messagebox.showerror("Settings", "Daily trade cap must be 0 or higher.")
                return None
            if max_drawdown_percent < 0 or max_drawdown_percent > 100:
                messagebox.showerror("Settings", "Max DD must be between 0 and 100 percent.")
                return None
            if profit_lock_trigger_percent < 0 or profit_lock_trigger_percent > 100:
                messagebox.showerror("Settings", "Profit-lock trigger must be between 0 and 100 percent.")
                return None
            if profit_lock_giveback_percent < 0 or profit_lock_giveback_percent > 100:
                messagebox.showerror("Settings", "Profit-lock giveback must be between 0 and 100 percent.")
                return None
            if fixed_lot <= 0:
                messagebox.showerror("Settings", "Lot size must be positive.")
                return None
            top_down_mode = self.top_down_gate_mode_var.get().strip().lower() or "soft"
            if top_down_mode not in {"audit", "soft", "strict", "disabled"}:
                messagebox.showerror("Settings", "Top-down mode must be audit, soft, strict, or disabled.")
                return None
            top_down_timeframes = [part.strip().upper() for part in self.top_down_gate_timeframes_var.get().replace(";", ",").split(",") if part.strip()]
            if bool(self.top_down_gate_enabled_var.get()) and not top_down_timeframes:
                messagebox.showerror("Settings", "Top-down TFs must contain at least one timeframe when the gate is enabled.")
                return None
            if top_down_min_agreement <= 0:
                messagebox.showerror("Settings", "Top-down min agreement must be at least 1.")
                return None

            start_date = self.start_date_var.get().strip()
            end_date = self.end_date_var.get().strip()
            if bool(start_date) != bool(end_date):
                messagebox.showerror("Settings", "Fill both start date and end date, or leave both empty.")
                return None
            if start_date and end_date:
                try:
                    start_value = date.fromisoformat(start_date)
                    end_value = date.fromisoformat(end_date)
                except ValueError:
                    messagebox.showerror("Settings", "Dates must use YYYY-MM-DD format.")
                    return None
                if end_value < start_value:
                    messagebox.showerror("Settings", "End date must be on or after start date.")
                    return None

            lot_mode = self.lot_mode_var.get().strip().lower() or "auto"
            if lot_mode not in {"auto", "fixed"}:
                messagebox.showerror("Settings", "Lot mode must be Auto or Fixed.")
                return None

            return {
                "bars": bars,
                "refresh_seconds": refresh_seconds,
                "start_date": start_date,
                "end_date": end_date,
                "initial_deposit": initial_deposit,
                "risk_percent": risk_percent,
                "entry_confidence_threshold": entry_confidence_threshold,
                "ml_probability_threshold": ml_probability_threshold,
                "max_trades_per_day": max_trades_per_day,
                "max_drawdown_percent": max_drawdown_percent,
                "profit_lock_trigger_percent": profit_lock_trigger_percent,
                "profit_lock_giveback_percent": profit_lock_giveback_percent,
                "lot_mode": lot_mode,
                "fixed_lot": fixed_lot,
                "backtest_close_on_flat_signal": bool(self.backtest_close_on_flat_var.get()),
                "top_down_gate_enabled": bool(self.top_down_gate_enabled_var.get()),
                "top_down_gate_mode": top_down_mode,
                "top_down_gate_timeframes": top_down_timeframes,
                "top_down_gate_min_agreement": top_down_min_agreement,
            }
