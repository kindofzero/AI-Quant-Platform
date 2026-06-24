from __future__ import annotations

import copy
import gc
import json
import re
import sys
import threading
import tkinter as tk
import traceback
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from config import save_config
from layer_presets import apply_stack_scenario
from runtime.job_client import LocalJobClient
from serving.mamba2_wsl.client import Mamba2BridgeClient
from stack_aliases import (
    LEGACY_MAMBA_STYLE_SETTINGS_KEY,
    MAMBA_STYLE_SETTINGS_KEY,
    canonical_stack_family,
    is_mamba_style_family,
)


class TrainingQueueController:
    """Auto Trainer, night queue, and training queue preparation actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _night_layer_options(self) -> tuple[tuple[str, str], ...]:
        return (
            ("enable_xlstm_layer", "xLSTM"),
            ("enable_tcn_layer", "TCN"),
            ("enable_mamba_layer", "Mamba"),
            ("enable_patchtst_layer", "PatchTST"),
            ("enable_tft_layer", "TFT"),
            ("enable_timesnet_layer", "TimesNet"),
            ("enable_orderflow_tick_ai_layer", "Order Flow"),
            ("enable_ai_scalper_layer", "Scalper"),
            ("enable_regime_ml", "Regime ML"),
            ("enable_unsupervised_regime_service", "Unsupervised"),
            ("enable_rl_risk_service", "RL Risk"),
            ("enable_ai_exit_layer", "AI Exit"),
            ("enable_portfolio_optimization_layer", "Portfolio"),
            ("enable_ensemble_layer", "Ensemble"),
        )

    def _night_training_batches(self) -> dict[str, list[dict[str, object]]]:
        return {
            "batch_0_mamba2_ssd_top4_night": [
                {
                    "scenario": "mamba2_super_four_ai",
                    "additions": {
                        "enable_xlstm_layer",
                        "enable_patchtst_layer",
                        "enable_timesnet_layer",
                        "enable_orderflow_tick_ai_layer",
                        "enable_rl_risk_service",
                    },
                },
                {
                    "scenario": "mamba2_ssd_hybrid_systems",
                    "additions": {
                        "enable_xlstm_layer",
                        "enable_patchtst_layer",
                        "enable_tft_layer",
                        "enable_orderflow_tick_ai_layer",
                        "enable_rl_risk_service",
                    },
                },
                {
                    "scenario": "mamba2_ssd_state_space_rl",
                    "additions": {
                        "enable_xlstm_layer",
                        "enable_mamba_layer",
                        "enable_orderflow_tick_ai_layer",
                        "enable_rl_risk_service",
                    },
                },
                {
                    "scenario": "mamba2_ssd_multi_agent",
                    "additions": {
                        "enable_mamba_layer",
                        "enable_orderflow_tick_ai_layer",
                        "enable_rl_risk_service",
                        "enable_portfolio_optimization_layer",
                    },
                },
                {"scenario": "mamba2_ssd_multi_agent", "additions": set(), "enabled": False},
            ],
            "batch_1_top5": [
                {
                    "scenario": "mamba2_nexus_tick_intelligence",
                    "additions": {"enable_tcn_layer", "enable_patchtst_layer", "enable_timesnet_layer"},
                },
                {
                    "scenario": "mamba2_ssd_hybrid_systems",
                    "additions": {
                        "enable_xlstm_layer",
                        "enable_mamba_layer",
                        "enable_orderflow_tick_ai_layer",
                        "enable_rl_risk_service",
                    },
                },
                {
                    "scenario": "renaissance_mamba_style",
                    "additions": {"enable_tcn_layer", "enable_orderflow_tick_ai_layer", "enable_ai_exit_layer"},
                },
                {
                    "scenario": "mamba2_ssd_ccd_lab",
                    "additions": {
                        "enable_xlstm_layer",
                        "enable_tcn_layer",
                        "enable_orderflow_tick_ai_layer",
                        "enable_rl_risk_service",
                    },
                },
                {
                    "scenario": "meta_label_guardian_lab",
                    "additions": {
                        "enable_regime_ml",
                        "enable_unsupervised_regime_service",
                        "enable_rl_risk_service",
                        "enable_ai_exit_layer",
                    },
                },
            ],
            "batch_2_top5": [
                {"scenario": "hybrid_quant_smc_lab", "additions": {"enable_tft_layer", "enable_timesnet_layer"}},
                {
                    "scenario": "adaptive_ai_scalping_2026",
                    "additions": {
                        "enable_orderflow_tick_ai_layer",
                        "enable_ai_scalper_layer",
                        "enable_rl_risk_service",
                    },
                },
                {"scenario": "chronos_balanced", "additions": {"enable_xlstm_layer", "enable_tcn_layer"}},
                {"scenario": "timesnet_market_ai_lab", "additions": {"enable_timesnet_layer", "enable_patchtst_layer"}},
                {
                    "scenario": "patchtst_tft_live",
                    "additions": {"enable_patchtst_layer", "enable_tft_layer", "enable_ensemble_layer"},
                },
            ],
            "batch_3_de_prado_renaissance": [
                {
                    "scenario": "meta_label_guardian_lab",
                    "additions": {"enable_regime_ml", "enable_unsupervised_regime_service", "enable_ensemble_layer"},
                },
                {
                    "scenario": "renaissance_lab",
                    "additions": {"enable_tcn_layer", "enable_unsupervised_regime_service"},
                },
                {
                    "scenario": "renaissance_mamba_style",
                    "additions": {"enable_mamba_layer", "enable_orderflow_tick_ai_layer"},
                },
                {
                    "scenario": "hybrid_quant_smc_lab",
                    "additions": {
                        "enable_tft_layer",
                        "enable_timesnet_layer",
                        "enable_orderflow_tick_ai_layer",
                        "enable_rl_risk_service",
                    },
                },
                {
                    "scenario": "mamba2_ssd_hybrid_systems",
                    "additions": {
                        "enable_xlstm_layer",
                        "enable_mamba_layer",
                        "enable_orderflow_tick_ai_layer",
                        "enable_rl_risk_service",
                    },
                },
            ],
            "batch_4_mamba2_ssd_frontier": [
                {
                    "scenario": "mamba2_ssd_state_space_rl",
                    "additions": {"enable_mamba_layer", "enable_rl_risk_service"},
                },
                {"scenario": "mamba2_ssd_world_models", "additions": {"enable_mamba_layer", "enable_timesnet_layer"}},
                {
                    "scenario": "mamba2_ssd_multi_agent",
                    "additions": {"enable_mamba_layer", "enable_orderflow_tick_ai_layer", "enable_rl_risk_service"},
                },
                {"scenario": "mamba2_ssd_wsl_lab", "additions": {"enable_mamba_layer", "enable_xlstm_layer"}},
                {"scenario": "mamba2_ssd_ccd_lab", "additions": {"enable_xlstm_layer", "enable_tcn_layer"}},
            ],
            "batch_5_scalper_orderflow": [
                {
                    "scenario": "adaptive_ai_scalping_2026",
                    "additions": {
                        "enable_orderflow_tick_ai_layer",
                        "enable_ai_scalper_layer",
                        "enable_rl_risk_service",
                    },
                },
                {
                    "scenario": "ai_scalper_lab",
                    "additions": {"enable_ai_scalper_layer", "enable_orderflow_tick_ai_layer"},
                },
                {
                    "scenario": "orderflow_tick_ai_lab",
                    "additions": {"enable_orderflow_tick_ai_layer", "enable_tcn_layer"},
                },
                {
                    "scenario": "chronos2_scalper_context",
                    "additions": {"enable_ai_scalper_layer", "enable_xlstm_layer"},
                },
                {
                    "scenario": "hybrid_quant_smc_lab",
                    "additions": {"enable_orderflow_tick_ai_layer", "enable_unsupervised_regime_service"},
                },
            ],
            "batch_6_rl_regime_lab": [
                {"scenario": "rl_ppo_sb3_lab", "additions": {"enable_rl_risk_service", "enable_regime_ml"}},
                {
                    "scenario": "rl_sac_sb3_lab",
                    "additions": {"enable_rl_risk_service", "enable_unsupervised_regime_service"},
                },
                {"scenario": "rl_td3_sb3_lab", "additions": {"enable_rl_risk_service", "enable_tcn_layer"}},
                {
                    "scenario": "dreamerv3_world_model_lab",
                    "additions": {"enable_rl_risk_service", "enable_timesnet_layer"},
                },
                {"scenario": "regime_hmm_lab", "additions": {"enable_regime_ml", "enable_unsupervised_regime_service"}},
            ],
            "batch_7_foundation_spectrum": [
                {"scenario": "chronos2_balanced", "additions": {"enable_xlstm_layer", "enable_tcn_layer"}},
                {"scenario": "chronosx_covariate_lab", "additions": {"enable_xlstm_layer", "enable_ensemble_layer"}},
                {"scenario": "fincast_finance_lab", "additions": {"enable_ensemble_layer", "enable_regime_ml"}},
                {
                    "scenario": "moirai_moe_prob_lab",
                    "additions": {"enable_ensemble_layer", "enable_unsupervised_regime_service"},
                },
                {"scenario": "tirex_xlstm_lab", "additions": {"enable_xlstm_layer", "enable_tcn_layer"}},
            ],
        }

    def _night_training_batch_labels(self) -> dict[str, str]:
        return {
            "batch_0_mamba2_ssd_top4_night": "super mamba2",
            "batch_1_top5": "Batch 1: Top 5 auto",
            "batch_2_top5": "Batch 2: next Top 5",
            "batch_3_de_prado_renaissance": "Batch 3: De Prado + Renaissance Pro",
            "batch_4_mamba2_ssd_frontier": "Batch 4: Mamba-2 SSD frontier",
            "batch_5_scalper_orderflow": "Batch 5: Scalper + Order Flow",
            "batch_6_rl_regime_lab": "Batch 6: RL + Regime lab",
            "batch_7_foundation_spectrum": "Batch 7: Foundation spectrum",
        }

    def _available_night_batch_rows(self, batch_key: str) -> list[dict[str, object]]:
        scenario_keys = {scenario.key for scenario in self.stack_scenarios}
        fallback = self.stack_scenario_var.get().strip() or (
            self.stack_scenarios[0].key if self.stack_scenarios else "safe"
        )
        rows: list[dict[str, object]] = []
        for row in self._night_training_batches().get(batch_key, []):
            scenario = str(row.get("scenario", "") or "").strip()
            rows.append(
                {
                    "scenario": scenario if scenario in scenario_keys else fallback,
                    "additions": set(row.get("additions", set()) or set()),
                    "enabled": bool(row.get("enabled", True)),
                }
            )
        while len(rows) < 5:
            rows.append({"scenario": fallback, "additions": set(), "enabled": False})
        return rows[:5]

    def _refresh_night_queue_global_summary(self) -> None:
        symbols = self._selected_symbols()
        symbol_text = ", ".join(symbols[:3]) if symbols else "selected symbol from left panel"
        if len(symbols) > 3:
            symbol_text += f" +{len(symbols) - 3}"
        self.night_queue_global_summary_var.set(
            "Global block: "
            f"symbol={symbol_text} | tf={self.timeframe_var.get().strip() or self.config.timeframe} | "
            f"train={self.training_start_date_var.get().strip() or '-'}..{self.training_end_date_var.get().strip() or '-'} | "
            f"quality={self._selected_training_quality_preset()} | "
            f"clean_retrain={bool(getattr(self, 'clean_retrain_var', tk.BooleanVar(value=False)).get())} | "
            f"bars={self.bars_var.get().strip() or '-'} | epochs={self.training_epochs_var.get().strip() or '-'} | "
            f"batch={self.training_batch_var.get().strip() or '-'} | gpu_batch={self.training_gpu_batch_var.get().strip() or '-'} | "
            f"seq={self.training_sequence_length_var.get().strip() or '-'} | device={self.training_device_var.get().strip() or 'auto'}"
        )

    def _initialize_night_trainer_vars(self) -> None:
        layer_options = self._night_layer_options()
        self._apply_night_batch_settings("batch_0_mamba2_ssd_top4_night")
        defaults = self._available_night_batch_rows("batch_0_mamba2_ssd_top4_night")
        self.night_queue_rows_config = []
        for index in range(6):
            row_default = defaults[index] if index < len(defaults) else defaults[-1]
            additions = set(row_default.get("additions", set()) or set())
            row = {
                "enabled": tk.BooleanVar(value=bool(row_default.get("enabled", True))),
                "force_resume": tk.BooleanVar(value=False),
                "scenario": tk.StringVar(value=str(row_default.get("scenario", "") or "")),
                "layers": {key: tk.BooleanVar(value=key in additions) for key, _title in layer_options},
            }
            self.night_queue_rows_config.append(row)
            row["enabled"].trace_add("write", self._on_night_queue_setting_change)  # type: ignore[union-attr]
            row["force_resume"].trace_add("write", self._on_night_queue_setting_change)  # type: ignore[union-attr]
            row["scenario"].trace_add("write", self._on_night_queue_setting_change)  # type: ignore[union-attr]
            for variable in row["layers"].values():  # type: ignore[union-attr]
                variable.trace_add("write", self._on_night_queue_setting_change)

    def _on_night_queue_setting_change(self, *_args: object) -> None:
        self._refresh_night_queue_global_summary()
        self._schedule_session_autosave()

    def _build_night_trainer_panel(self, parent: ttk.Frame) -> None:
        container = self._build_scrollable_panel(parent)
        container.grid_columnconfigure(0, weight=1)
        ttk.Label(container, text="Auto Trainer", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            container,
            text=(
                "РђРІС‚РѕРјР°С‚РёС‡РЅР° С‡РµСЂРіР° С‚СЂРµРЅСѓРІР°РЅСЊ: РІРёР±РµСЂРё batch, Р° Р±РѕС‚ Р±СѓРґРµ РїРѕ С‡РµСЂР·С– С‚СЂРµРЅСѓРІР°С‚Рё РЅРѕРІС– model versions "
                "РЅР° С‚РѕРјСѓ СЃР°РјРѕРјСѓ СЃРёРјРІРѕР»С–, timeframe С– РґР°С‚Р°С…. РЈ СЂРµР¶РёРјС– cumulative РєРѕР¶РЅРёР№ РЅР°СЃС‚СѓРїРЅРёР№ РєСЂРѕРє РґРѕРґР°С” РІРёР±СЂР°РЅС– "
                "С€Р°СЂРё РґРѕ РїРѕРїРµСЂРµРґРЅС–С…. MT5-РґР°РЅС– СЃРєР°С‡СѓСЋС‚СЊСЃСЏ РѕРґРёРЅ СЂР°Р· РЅР° РїРµСЂС€РѕРјСѓ РєСЂРѕС†С–, РїС–СЃР»СЏ С‡РѕРіРѕ РІСЃС– РЅР°СЃС‚СѓРїРЅС– РєСЂРѕРєРё "
                "Р±РµСЂСѓС‚СЊ С‚РѕР№ СЃР°РјРёР№ Р»РѕРєР°Р»СЊРЅРёР№ snapshot/manifest С– РјРѕР¶СѓС‚СЊ РїСЂРѕРґРѕРІР¶СѓРІР°С‚РёСЃСЏ Р±РµР· С–РЅС‚РµСЂРЅРµС‚Сѓ."
            ),
            style="SubHeading.TLabel",
            wraplength=1120,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(4, 12))

        self._refresh_night_queue_global_summary()
        global_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        global_card.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        global_card.grid_columnconfigure(0, weight=1)
        ttk.Label(global_card, text="1. Global Training Parameters", style="SubHeading.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            global_card,
            textvariable=self.night_queue_global_summary_var,
            style="CardTitle.TLabel",
            wraplength=1120,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(
            global_card,
            text=(
                "Р¦Рµ СЃС‚Р°Р±С–Р»СЊРЅС– РїР°СЂР°РјРµС‚СЂРё РґР»СЏ РІСЃС–С”С— Р°РІС‚РѕРјР°С‚РёС‡РЅРѕС— С‡РµСЂРіРё. РЎРёРјРІРѕР» РЅРµ Р·Р°С€РёС‚РёР№ Сѓ batch: РІРёР±РµСЂРё BTCUSD, XAUUSD Р°Р±Рѕ EURUSD "
                "Сѓ Р»С–РІС–Р№ РїР°РЅРµР»С–/Market Watch, Р° Auto Trainer Р·Р°СЃС‚РѕСЃСѓС” С‚С– СЃР°РјС– РґР°С‚Рё, timeframe, epochs, batch, device С– risk-base РґРѕ РІСЃС–С… СѓРІС–РјРєРЅРµРЅРёС… РєСЂРѕРєС–РІ."
            ),
            style="Muted.TLabel",
            wraplength=1120,
            justify="left",
        ).grid(row=2, column=0, sticky="w", pady=(6, 0))

        control_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        control_card.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        control_card.grid_columnconfigure(0, weight=1)
        control_card.grid_columnconfigure(1, weight=1)
        control_card.grid_columnconfigure(2, weight=1)
        ttk.Label(control_card, text="2. Batch Presets And Queue Settings", style="SubHeading.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        for button_index, (batch_key, label) in enumerate(self._night_training_batch_labels().items()):
            button_row = 1 + button_index // 3
            button_column = button_index % 3
            button_style = "Accent.TButton" if batch_key == "batch_0_mamba2_ssd_top4_night" else "Neutral.TButton"
            ttk.Button(
                control_card,
                text=label,
                style=button_style,
                command=lambda key=batch_key: self._apply_night_batch_preset(key),
            ).grid(
                row=button_row,
                column=button_column,
                sticky="ew",
                pady=(8, 0),
                padx=(0, 8) if button_column < 2 else (0, 0),
            )
        ttk.Label(
            control_card,
            textvariable=self.night_queue_batch_status_var,
            style="CardTitle.TLabel",
            wraplength=1120,
            justify="left",
        ).grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Checkbutton(
            control_card,
            text="Cumulative layer additions: Training 2 inherits Training 1, Training 3 inherits 1+2, etc.",
            variable=self.night_queue_cumulative_var,
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Label(
            control_card,
            text=(
                "РџСЂРµСЃРµС‚ СЃР°Рј РІРёСЃС‚Р°РІР»СЏС” timeframe, dates, bars, epochs, batch, GPU/CPU batch, sequence length, min samples, device, AMP С– deep timeframes. "
                "РЎРёРјРІРѕР» РЅР°РІРјРёСЃРЅРѕ РЅРµ РІС…РѕРґРёС‚СЊ Сѓ РїСЂРµСЃРµС‚: РІРёР±РµСЂРё BTCUSD, XAUUSD Р°Р±Рѕ EURUSD РѕРґРёРЅ СЂР°Р· РїРµСЂРµРґ Р·Р°РїСѓСЃРєРѕРј. "
                "РџС–СЃР»СЏ РїРѕРІС–РґРѕРјР»РµРЅРЅСЏ 'Offline Snapshot Ready' РјРѕР¶РЅР° РІС–РґРєР»СЋС‡Р°С‚Рё С–РЅС‚РµСЂРЅРµС‚: Auto Trainer РїРµСЂРµСЋР·Р°С” Р»РѕРєР°Р»СЊРЅС– parquet-С„Р°Р№Р»Рё."
            ),
            style="CardTitle.TLabel",
            wraplength=1120,
            justify="left",
        ).grid(row=6, column=0, columnspan=3, sticky="w", pady=(8, 0))

        scenario_values = [scenario.key for scenario in self.stack_scenarios]
        layer_options = self._night_layer_options()
        scenario_column_width = max(
            42, min(72, max((len(scenario.key) for scenario in self.stack_scenarios), default=32) + 4)
        )
        rows_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        rows_card.grid(row=4, column=0, sticky="ew", pady=(0, 10))
        rows_card.grid_columnconfigure(0, weight=1)
        ttk.Label(rows_card, text="3. Per-Training Variable Steps", style="SubHeading.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        for index, row_config in enumerate(self.night_queue_rows_config, start=1):
            row_frame = ttk.Frame(rows_card, style="AltCard.TFrame", padding=10)
            row_frame.grid(row=index, column=0, sticky="ew", pady=(8, 0))
            row_frame.grid_columnconfigure(1, weight=1)
            enabled_var = row_config["enabled"]
            scenario_var = row_config["scenario"]
            layer_vars = dict(row_config["layers"])
            ttk.Checkbutton(row_frame, text=f"Training {index}", variable=enabled_var).grid(
                row=0, column=0, sticky="w", padx=(0, 14)
            )
            ttk.Combobox(
                row_frame,
                textvariable=scenario_var,
                values=scenario_values,
                state="readonly",
                width=scenario_column_width,
            ).grid(row=0, column=1, sticky="ew")
            ttk.Label(row_frame, text="Additional layers for this step", style="AltMuted.TLabel").grid(
                row=1, column=0, columnspan=2, sticky="w", pady=(8, 4)
            )
            layer_box = ttk.Frame(row_frame, style="AltCardInner.TFrame", padding=(8, 6))
            layer_box.grid(row=2, column=0, columnspan=2, sticky="ew")
            for layer_column in range(7):
                layer_box.grid_columnconfigure(layer_column, weight=1)
            for layer_index, (key, title) in enumerate(layer_options):
                tk.Checkbutton(
                    layer_box,
                    text=title,
                    variable=layer_vars[key],
                    bg="#f3f7fd",
                    fg="#0b1f3a",
                    activebackground="#e7eef8",
                    activeforeground="#0b1f3a",
                    selectcolor="#ffffff",
                    relief="flat",
                    borderwidth=0,
                    highlightthickness=0,
                    font=("Segoe UI", 9),
                    anchor="w",
                    padx=4,
                    pady=2,
                ).grid(
                    row=layer_index // 7,
                    column=layer_index % 7,
                    sticky="ew",
                    padx=(0, 8),
                    pady=(0, 4),
                )

        queue_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        queue_card.grid(row=5, column=0, sticky="nsew", pady=(0, 10))
        queue_card.grid_columnconfigure(0, weight=1)
        queue_card.grid_rowconfigure(1, weight=1)
        ttk.Label(queue_card, text="Auto Queue Monitor", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        self.night_queue_tree = self._build_tree(
            queue_card,
            ["step", "scenario", "layers", "status", "report"],
            {"step": 70, "scenario": 230, "layers": 520, "status": 150, "report": 420},
            use_grid=True,
            grid_row=1,
        )

        actions = ttk.Frame(container, style="CardInner.TFrame", padding=12)
        actions.grid(row=6, column=0, sticky="ew")
        for column in range(6):
            actions.grid_columnconfigure(column, weight=1)
        ttk.Button(
            actions, text="Start auto queue", style="Accent.TButton", command=self._start_night_training_queue
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions,
            text="Resume failed steps",
            style="Neutral.TButton",
            command=self._resume_failed_night_training_queue,
        ).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions, text="Queue batch steps", style="Neutral.TButton", command=self._queue_night_training_steps
        ).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions, text="Stop after current", style="Neutral.TButton", command=self._stop_night_queue_after_current
        ).grid(row=0, column=3, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions, text="Force stop current training", style="Danger.TButton", command=self._force_stop_night_training
        ).grid(row=0, column=4, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions, text="Open Training Monitor", style="Quiet.TButton", command=self._open_training_monitor_window
        ).grid(row=0, column=5, sticky="ew")
        ttk.Label(
            actions, textvariable=self.night_queue_status_var, style="Body.TLabel", wraplength=1120, justify="left"
        ).grid(row=1, column=0, columnspan=6, sticky="w", pady=(10, 0))

    def _copy_last_training_manifest_path(self) -> None:
        manifest_path = self._resolved_training_resume_manifest_path()
        if not manifest_path:
            self._append_training_monitor_log("[resume] No saved training manifest is available yet.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(manifest_path)
        self._append_training_monitor_log(f"[resume] Copied manifest path: {manifest_path}")

    def _format_eta_seconds(self, seconds: float) -> str:
        if seconds <= 0:
            return "00:00"
        total_seconds = int(round(seconds))
        hours, remainder = divmod(total_seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"

    def _suggest_scenario_for_model(self, record: dict[str, object]) -> str:
        explicit = str(record.get("selected_stack_scenario", "") or "").strip().lower()
        if explicit in self.stack_scenario_lookup:
            return explicit

        family = canonical_stack_family(record.get("stack_family", "") or "")
        foundation_mode = str(record.get("foundation_mode", "") or "").strip().lower()
        active_layers = {str(item).strip().lower() for item in list(record.get("active_layers", []))}
        if family == "current":
            return "current_safe"
        if is_mamba_style_family(family):
            return "research"
        if family == "mamba2_ssd_lab":
            if (
                "orderflow_tick_ai_layer" in active_layers
                or "order_flow_tick_ai" in active_layers
                or "ai_scalper_layer" in active_layers
                or "patchtst_layer" in active_layers
                or "tft_layer" in active_layers
            ):
                return "mamba2_nexus_tick_intelligence"
            if "rl_risk_service" in active_layers or "finrl_layer" in active_layers:
                return "mamba2_ssd_state_space_rl"
            if "sentiment_service" in active_layers or "portfolio_optimization_layer" in active_layers:
                return "mamba2_ssd_hybrid_systems"
            return "mamba2_ssd_ccd_lab"
        if family == "xlstm_chronos_lab":
            if "orderflow_tick_ai_layer" in active_layers:
                return "orderflow_tick_ai_lab"
            if "patchtst_layer" in active_layers or "tft_layer" in active_layers:
                return "transformer_timeseries_lab"
            if "tcn_layer" in active_layers:
                return "tcn_benchmark"
            return "microservice_alpha"
        if family == "next_gen":
            if foundation_mode == "all" or "ensemble_layer" in active_layers:
                return "balanced"
            return "safe"
        return "safe"

    def _apply_layer_toggles_from_model_record(self, record: dict[str, object]) -> None:
        layer_toggle_payload = dict(record.get("layer_toggles", {}) or {})
        if layer_toggle_payload:
            for key, variable in self.layer_toggle_vars.items():
                variable.set(bool(layer_toggle_payload.get(key, False)))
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
            enabled = layer_name in active_layers
            if (
                key == "use_legacy_signal_pipeline"
                and not active_layers
                and self.stack_family_var.get().strip().lower() == "current"
            ):
                enabled = True
            self.layer_toggle_vars[key].set(enabled)

    def _prepare_trained_model_record_for_training(self, record: dict[str, object]) -> tuple[str, str, str, str]:
        symbol = str(record.get("symbol", "") or "").strip()
        timeframe = str(record.get("timeframe", "") or "").strip().upper()
        stack_family = canonical_stack_family(record.get("stack_family", "") or "")
        if not symbol:
            raise ValueError("Selected trained model has no symbol.")
        if not timeframe:
            raise ValueError("Selected trained model has no timeframe.")
        if not stack_family:
            raise ValueError("Selected trained model has no stack family.")
        if not self._apply_symbol_stack_selection(
            symbol=symbol,
            stack_family=stack_family,
            timeframe=timeframe,
            source="Trained Models resume",
        ):
            raise ValueError(f"Cannot select symbol/stack for {symbol} {timeframe}.")

        scenario_key = self._suggest_scenario_for_model(record)
        if scenario_key in self.stack_scenario_lookup:
            self._apply_scenario_key(scenario_key, show_message=False)

        preset_key = str(record.get("selected_layer_preset", "") or "").strip()
        if preset_key and preset_key in self.layer_preset_lookup:
            self.layer_preset_var.set(preset_key)
        self.stack_family_var.set(stack_family)
        self.timeframe_var.set(timeframe)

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
            self.wsl_mamba2_blend_weight_var.set(
                f"{float(advanced_settings.get('wsl_mamba2_blend_weight', 0.0) or 0.0):.2f}"
            )
        if "mamba3_blend_weight" in advanced_settings:
            self.mamba3_blend_weight_var.set(f"{float(advanced_settings.get('mamba3_blend_weight', 0.30) or 0.30):.2f}")
        self.next_gen_strict_risk_var.set(
            bool(advanced_settings.get("use_strict_risk_layer", self.next_gen_strict_risk_var.get()))
        )

        self._apply_layer_toggles_from_model_record(record)
        self._sync_layer_toggles_to_config()
        self._sync_session_settings_to_config()
        self._refresh_preset_summary()
        self._refresh_training_summary()
        self._persist_session_settings(show_message=False)
        return symbol, timeframe, stack_family, scenario_key

    def _collect_night_training_queue(self) -> list[dict[str, object]]:
        queue_items: list[dict[str, object]] = []
        for index, row_config in enumerate(self.night_queue_rows_config, start=1):
            enabled_var = row_config.get("enabled")
            force_resume_var = row_config.get("force_resume")
            if hasattr(enabled_var, "get") and not bool(enabled_var.get()):
                continue
            scenario_var = row_config.get("scenario")
            scenario_key = scenario_var.get().strip() if hasattr(scenario_var, "get") else ""
            if scenario_key not in self.stack_scenario_lookup:
                continue
            layer_vars = dict(row_config.get("layers", {}) or {})
            additions = [
                key for key, variable in layer_vars.items() if hasattr(variable, "get") and bool(variable.get())
            ]
            queue_items.append(
                {
                    "index": index,
                    "scenario": scenario_key,
                    "additions": additions,
                    "force_resume": bool(force_resume_var.get()) if hasattr(force_resume_var, "get") else False,
                }
            )
        return queue_items

    def _reset_night_queue_tree(self, queue_items: list[dict[str, object]]) -> None:
        if self.night_queue_tree is None:
            return
        for item_id in self.night_queue_tree.get_children():
            self.night_queue_tree.delete(item_id)
        self.night_queue_rows.clear()
        layer_titles = dict(self._night_layer_options())
        for item in queue_items:
            step = int(item.get("index", 0) or 0)
            scenario = str(item.get("scenario", "") or "")
            additions = [layer_titles.get(key, key) for key in list(item.get("additions", []))]
            if bool(item.get("force_resume", False)):
                additions.append("force resume")
            item_id = self.night_queue_tree.insert(
                "",
                tk.END,
                values=(step, scenario, ", ".join(additions) or "base scenario only", "queued", ""),
            )
            self.night_queue_rows[str(step)] = item_id

    def _apply_night_queue_status(self, payload: dict[str, object]) -> None:
        step = str(payload.get("step", "") or "")
        status = str(payload.get("status", "") or "")
        message = str(payload.get("message", "") or "")
        report = str(payload.get("report", "") or "")
        self._write_current_job_event(
            "night_queue",
            {"step": step, "status": status, "message": message, "report": report},
        )
        if message:
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            if status.lower() == "error":
                self.app.logger.error("Auto Trainer queue step error | step=%s | %s", step or "-", message)
            else:
                self.app.logger.info(
                    "Auto Trainer queue update | step=%s | status=%s | %s", step or "-", status or "-", message
                )
        if self.night_queue_tree is None or step not in self.night_queue_rows:
            return
        item_id = self.night_queue_rows[step]
        values = list(self.night_queue_tree.item(item_id, "values"))
        while len(values) < 5:
            values.append("")
        values[3] = status or values[3]
        if report:
            values[4] = report
        self.night_queue_tree.item(item_id, values=values)

    def _set_config_layer_enabled(self, key: str, enabled: bool) -> None:
        setattr(self.config.layer_toggles, key, bool(enabled))
        setattr(self.app.config.layer_toggles, key, bool(enabled))

    def _apply_night_training_layers(self, additions: set[str]) -> None:
        sequence_layer_keys = {
            "enable_xlstm_layer",
            "enable_tcn_layer",
            "enable_mamba_layer",
            "enable_patchtst_layer",
            "enable_tft_layer",
            "enable_timesnet_layer",
            "enable_orderflow_tick_ai_layer",
            "enable_ai_scalper_layer",
            "enable_gru_layer",
        }
        if additions & sequence_layer_keys:
            self._set_config_layer_enabled("enable_sequence_models", True)
        for key in additions:
            if hasattr(self.config.layer_toggles, key):
                self._set_config_layer_enabled(key, True)
        if additions:
            self._set_config_layer_enabled("enable_model_registry", True)

    def _apply_auto_trainer_safe_runtime(self) -> None:
        """Keep unattended queue runs focused on core trainable components."""
        for config_obj in (self.config, self.app.config):
            layer_toggles = getattr(config_obj, "layer_toggles", None)
            if layer_toggles is not None and hasattr(layer_toggles, "skip_training_auxiliary_scored_frame"):
                setattr(layer_toggles, "skip_training_auxiliary_scored_frame", True)
            for field_name, value in (
                ("training_offline_after_data_download", True),
                ("training_force_local_model_files", True),
                ("sequence_pin_memory", False),
                ("sequence_num_workers", 0),
                ("sequence_use_torch_compile", False),
            ):
                if hasattr(config_obj, field_name):
                    setattr(config_obj, field_name, value)

    def _apply_layer_additions_to_config(config: object, additions: set[str]) -> None:
        layer_toggles = getattr(config, "layer_toggles", None)
        if layer_toggles is None:
            return
        sequence_layer_keys = {
            "enable_xlstm_layer",
            "enable_tcn_layer",
            "enable_mamba_layer",
            "enable_patchtst_layer",
            "enable_tft_layer",
            "enable_timesnet_layer",
            "enable_orderflow_tick_ai_layer",
            "enable_ai_scalper_layer",
            "enable_gru_layer",
        }
        if additions & sequence_layer_keys and hasattr(layer_toggles, "enable_sequence_models"):
            setattr(layer_toggles, "enable_sequence_models", True)
        for key in additions:
            if hasattr(layer_toggles, key):
                setattr(layer_toggles, key, True)
        if additions and hasattr(layer_toggles, "enable_model_registry"):
            setattr(layer_toggles, "enable_model_registry", True)

    def _write_auto_trainer_step_config(
        self,
        *,
        symbol: str,
        timeframe: str,
        bars: int,
        training_start_date: str,
        training_end_date: str,
        step: int,
        scenario_key: str,
        effective_additions: set[str],
    ) -> Path:
        step_config = copy.deepcopy(self.config)
        apply_stack_scenario(step_config, scenario_key)
        self._apply_layer_additions_to_config(step_config, effective_additions)
        step_config.symbols = [symbol]
        step_config.timeframe = timeframe
        step_config.history_bars = bars
        step_config.training_start_date = training_start_date or ""
        step_config.training_end_date = training_end_date or ""
        step_config.selected_stack_scenario = scenario_key
        step_config.training_quality_preset = self._selected_training_quality_preset()
        step_config.training_quality_mode = ""
        snapshot_dir = Path(getattr(self.app, "root", Path.cwd())) / ".runtime" / "auto_trainer_configs"
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        safe_scenario = re.sub(r"[^A-Za-z0-9_.-]+", "_", scenario_key).strip("_") or "scenario"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        snapshot_path = snapshot_dir / f"{timestamp}_step{step:02d}_{safe_scenario}.json"
        save_config(step_config, snapshot_path)
        return snapshot_path

    def _prepare_auto_trainer_queue_items(
        self,
        queue_items: list[dict[str, object]],
        *,
        cumulative: bool,
    ) -> list[dict[str, object]]:
        prepared: list[dict[str, object]] = []
        inherited_additions: set[str] = set()
        for item in queue_items:
            additions = {str(key) for key in list(item.get("additions", []))}
            if cumulative:
                inherited_additions.update(additions)
                effective_additions = set(inherited_additions)
            else:
                effective_additions = set(additions)
            prepared_item = dict(item)
            prepared_item["effective_additions"] = effective_additions
            prepared.append(prepared_item)
        return prepared

    def _queue_night_training_steps(self) -> None:
        self.app.logger.info("Auto Trainer queue-first button pressed")
        self._sync_layer_toggles_to_config()
        self._refresh_night_queue_global_summary()
        symbols = self._selected_symbols()
        if len(symbols) != 1:
            message = f"Queue-first Auto Trainer blocked: select exactly one symbol, current selection={symbols or '-'}"
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            messagebox.showwarning("Auto Trainer", "Select exactly one symbol for queue-first Auto Trainer.")
            return
        settings = self._validated_settings()
        training_dates = self._validated_training_dates()
        queue_items = self._collect_night_training_queue()
        if settings is None or training_dates is None:
            message = "Queue-first Auto Trainer blocked: invalid general settings or training dates."
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            return
        if not queue_items:
            message = "Queue-first Auto Trainer blocked: no enabled queue steps."
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            messagebox.showwarning("Auto Trainer", "Enable at least one Training step.")
            return
        symbol = symbols[0]
        timeframe = self.timeframe_var.get().strip().upper() or self.config.timeframe
        bars = int(settings["bars"])
        training_start_date, training_end_date = training_dates
        source_manifest_path = self._latest_auto_trainer_source_manifest_path(
            symbol=symbol,
            timeframe=timeframe,
            start_date=training_start_date or "",
            end_date=training_end_date or "",
        )
        if not source_manifest_path:
            message = (
                "Queue-first Auto Trainer needs an existing offline snapshot for this symbol/timeframe/date range. "
                "Run Start auto queue once until 'Offline Snapshot Ready', or create/download the MT5 data first."
            )
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            messagebox.showwarning("Auto Trainer", message)
            return
        cumulative = bool(self.night_queue_cumulative_var.get())
        queue_items = self._prepare_auto_trainer_queue_items(queue_items, cumulative=cumulative)
        self._persist_session_settings(show_message=False)
        self._reset_night_queue_tree(queue_items)
        root_path = Path(getattr(self.app, "root", Path.cwd()))
        client = LocalJobClient.from_root(root_path)
        queued_ids: list[str] = []
        for position, item in enumerate(queue_items, start=1):
            step = int(item.get("index", position) or position)
            scenario_key = str(item.get("scenario", "") or "").strip()
            effective_additions = {str(key) for key in list(item.get("effective_additions", []))}
            try:
                config_snapshot_path = self._write_auto_trainer_step_config(
                    symbol=symbol,
                    timeframe=timeframe,
                    bars=bars,
                    training_start_date=training_start_date or "",
                    training_end_date=training_end_date or "",
                    step=step,
                    scenario_key=scenario_key,
                    effective_additions=effective_additions,
                )
                queued = client.enqueue_training_run(
                    {
                        "manifest_path": source_manifest_path,
                        "training_mode": "train-stack",
                        "symbols": [symbol],
                        "timeframe": timeframe,
                        "config": str(config_snapshot_path),
                        "auto_trainer": True,
                        "auto_trainer_step": step,
                        "scenario": scenario_key,
                        "layer_additions": sorted(effective_additions),
                        "source_manifest_path": source_manifest_path,
                        "training_quality_preset": self._selected_training_quality_preset(),
                        "training_quality_mode": "",
                    }
                )
                job_id = str(queued.get("job_id", "") or "-")
                queued_ids.append(job_id)
                self.event_queue.put(
                    {
                        "type": "night_queue",
                        "step": step,
                        "status": "queued",
                        "report": job_id,
                        "message": f"Queue-first Auto Trainer: step {step} queued | scenario={scenario_key} | job={job_id}",
                    }
                )
            except Exception as exc:
                self.event_queue.put(
                    {
                        "type": "night_queue",
                        "step": step,
                        "status": "error",
                        "message": f"Queue-first Auto Trainer: could not queue step {step} | {exc}",
                    }
                )
        if not queued_ids:
            self.night_queue_status_var.set("Queue-first Auto Trainer: no jobs were queued.")
            return
        self.night_queue_status_var.set(
            f"Queue-first Auto Trainer queued {len(queued_ids)} jobs. First job will start through Local Job Queue."
        )
        self._append_training_log(
            f"Queue-first Auto Trainer queued {len(queued_ids)} jobs | snapshot={source_manifest_path} | jobs={', '.join(queued_ids)}"
        )
        self.status_var.set(f"Auto Trainer queued jobs: {len(queued_ids)}")
        self._refresh_task_monitor()
        self._process_local_job_queue_until_idle(reason="auto_trainer_batch")

    def _night_queue_mamba2_context(self) -> bool:
        scenario = str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower()
        family = canonical_stack_family(getattr(self.config, "stack_family", "") or "")
        runtime = str(getattr(self.config, "experimental_foundation_runtime", "") or "").strip().lower()
        return family == "mamba2_ssd_lab" or runtime == "mamba2_ssd_wsl" or "mamba2_ssd" in scenario

    def _prepare_mamba2_bridge_for_night_worker(self) -> dict[str, object]:
        self.config.experimental_foundation_runtime = "mamba2_ssd_wsl"
        self.app.config.experimental_foundation_runtime = "mamba2_ssd_wsl"
        self.config.wsl_mamba2_bridge_enabled = True
        self.app.config.wsl_mamba2_bridge_enabled = True
        self.config.wsl_mamba2_bridge_auto_start = True
        self.app.config.wsl_mamba2_bridge_auto_start = True
        self.config.wsl_mamba2_train_sidecar = True
        self.app.config.wsl_mamba2_train_sidecar = True
        client = Mamba2BridgeClient(
            host=str(getattr(self.config, "wsl_mamba2_bridge_host", "127.0.0.1") or "127.0.0.1"),
            port=int(getattr(self.config, "wsl_mamba2_bridge_port", 8765) or 8765),
            distro=str(getattr(self.config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
            venv_path=str(
                getattr(self.config, "wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"
            ),
            workspace=Path(getattr(self.app, "root", Path(__file__).resolve().parent)),
            timeout_seconds=float(getattr(self.config, "wsl_mamba2_bridge_timeout_seconds", 3.0) or 3.0),
        )
        start_result = client.start(wait_seconds=75)
        if not bool(start_result.get("ok", False)):
            return start_result
        return client.health()

    def _finalize_night_manifest_training_summary(
        self,
        *,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str,
        end_date: str,
        source_manifest_path: str,
        summary: dict[str, object],
    ) -> dict[str, object]:
        """Persist model status for Auto Trainer steps that reuse an existing offline source manifest."""
        summary["training_start_date"] = start_date or ""
        summary["training_end_date"] = end_date or ""
        summary["source_manifest_path"] = str(summary.get("source_manifest_path", "") or source_manifest_path)
        summary["offline_manifest_locked"] = True
        summary["offline_manifest_reused"] = True
        summary["night_trainer_shared_source_manifest_path"] = (
            str(Path(source_manifest_path).resolve()) if source_manifest_path else ""
        )
        summary["data_fetch_policy"] = "reuse_first_step_mt5_snapshot"
        status_path = self.app._write_symbol_model_status(symbol=symbol, timeframe=timeframe, summary=summary)
        try:
            version_status_path = self.app._snapshot_model_stack_version(
                symbol=symbol,
                timeframe=timeframe,
                stack_family=self.config.stack_family,
                status_path=status_path,
            )
            summary["model_version_status_file"] = str(version_status_path.resolve())
        except Exception as exc:
            self.app.logger.warning("Could not snapshot night trainer model version: %s", exc)
        summary["status_file"] = str(status_path.resolve())
        self.app._register_training_experiment(
            symbol=symbol,
            timeframe=timeframe,
            summary=summary,
            manifest_path=str(source_manifest_path),
            start_date=start_date,
            end_date=end_date,
        )
        return summary

    def _latest_auto_trainer_source_manifest_path(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str,
        end_date: str,
    ) -> str:
        manifest_dir = Path(self.app.root) / "datasets" / "manifests" / "stack_training_source"
        if not manifest_dir.exists():
            return ""
        candidates: list[tuple[float, Path]] = []
        for path in manifest_dir.glob(f"{symbol}_{timeframe}_*.json"):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if str(payload.get("manifest_type", "") or "") != "stack_training_source":
                continue
            if str(payload.get("symbol", "") or "").strip().upper() != symbol.upper():
                continue
            if str(payload.get("timeframe", "") or "").strip().upper() != timeframe.upper():
                continue
            if start_date and str(payload.get("start_date", "") or "") != start_date:
                continue
            if end_date and str(payload.get("end_date", "") or "") != end_date:
                continue
            candidates.append((path.stat().st_mtime, path))
        if not candidates:
            return ""
        return str(max(candidates, key=lambda item: item[0])[1].resolve())

    def _completed_auto_trainer_scenarios(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str,
        end_date: str,
    ) -> set[str]:
        completed: set[str] = set()
        try:
            records = self.app.list_trained_model_stacks()
        except Exception as exc:
            self._append_training_log(f"Auto Trainer resume scan skipped model catalog: {exc}")
            return completed
        good_statuses = {"trained", "trained_with_warnings", "ready", "finished"}
        for record in records:
            if str(record.get("symbol", "") or "").strip().upper() != symbol.upper():
                continue
            if str(record.get("timeframe", "") or "").strip().upper() != timeframe.upper():
                continue
            if start_date and str(record.get("training_start_date", "") or "") != start_date:
                continue
            if end_date and str(record.get("training_end_date", "") or "") != end_date:
                continue
            if str(record.get("summary_status", "") or "").strip().lower() not in good_statuses:
                continue
            if not bool(record.get("has_core_stack", False)):
                continue
            scenario = str(record.get("selected_stack_scenario", "") or "").strip()
            if not scenario:
                scenario = self._suggest_scenario_for_model(record)
            if scenario:
                completed.add(scenario)
        return completed

    def _resume_failed_night_training_queue(self) -> None:
        self._start_night_training_queue(resume_failed=True)

    def _release_auto_trainer_memory(self, *, reason: str) -> None:
        try:
            gc.collect()
        except Exception:
            pass
        torch_module = sys.modules.get("torch")
        if torch_module is None:
            return
        try:
            cuda = getattr(torch_module, "cuda", None)
            if cuda is None or not cuda.is_available():
                return
            cuda.empty_cache()
            try:
                cuda.ipc_collect()
            except Exception:
                pass
            self.app.logger.info("Auto Trainer released CUDA cache after %s", reason)
        except Exception as exc:
            self.app.logger.debug("Auto Trainer memory cleanup skipped after %s: %s", reason, exc)

    def _start_night_training_queue(self, resume_failed: bool = False) -> None:
        self.app.logger.info("Auto Trainer %s button pressed", "resume failed" if resume_failed else "start")
        self._sync_layer_toggles_to_config()
        self._refresh_night_queue_global_summary()
        symbols = self._selected_symbols()
        if len(symbols) != 1:
            message = f"Auto Trainer blocked: select exactly one symbol, current selection={symbols or '-'}"
            self.app.logger.warning(message)
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            messagebox.showwarning("Auto Trainer", "Select exactly one symbol for the auto training queue.")
            return
        settings = self._validated_settings()
        training_dates = self._validated_training_dates()
        queue_items = self._collect_night_training_queue()
        if settings is None or training_dates is None:
            message = "Auto Trainer blocked: invalid general settings or training dates."
            self.app.logger.warning(message)
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            return
        if not queue_items:
            message = "Auto Trainer blocked: no enabled queue steps."
            self.app.logger.warning(message)
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            messagebox.showwarning("Auto Trainer", "Enable at least one Training step.")
            return
        if self._is_worker_busy():
            message = f"Auto Trainer blocked: worker is busy with mode={self.running_mode or 'unknown'}."
            self.app.logger.warning(message)
            self.night_queue_status_var.set(message)
            self._append_training_log(message)
            return
        symbol = symbols[0]
        timeframe = self.timeframe_var.get().strip().upper() or self.config.timeframe
        bars = int(settings["bars"])
        training_start_date, training_end_date = training_dates
        cumulative = bool(self.night_queue_cumulative_var.get())
        if cumulative:
            inherited_additions: set[str] = set()
            for item in queue_items:
                inherited_additions.update({str(key) for key in list(item.get("additions", []))})
                item["effective_additions"] = set(inherited_additions)
        else:
            for item in queue_items:
                item["effective_additions"] = {str(key) for key in list(item.get("additions", []))}
        initial_source_manifest_path = ""
        if resume_failed:
            initial_source_manifest_path = self._latest_auto_trainer_source_manifest_path(
                symbol=symbol,
                timeframe=timeframe,
                start_date=training_start_date or "",
                end_date=training_end_date or "",
            )
            if not initial_source_manifest_path:
                message = (
                    "Auto Trainer resume blocked: no matching offline snapshot was found for the selected "
                    "symbol/timeframe/date range. Run Start auto queue once, or check the training dates."
                )
                self.app.logger.warning(message)
                self.night_queue_status_var.set(message)
                self._append_training_log(message)
                messagebox.showwarning("Auto Trainer", message)
                return
            completed_scenarios = self._completed_auto_trainer_scenarios(
                symbol=symbol,
                timeframe=timeframe,
                start_date=training_start_date or "",
                end_date=training_end_date or "",
            )
            original_count = len(queue_items)
            queue_items = [
                item
                for item in queue_items
                if bool(item.get("force_resume", False))
                or str(item.get("scenario", "") or "").strip() not in completed_scenarios
            ]
            if not queue_items:
                message = (
                    "Auto Trainer resume: all enabled queue scenarios already have trained model versions "
                    "for this symbol/timeframe/date range."
                )
                self.night_queue_status_var.set(message)
                self._append_training_log(message)
                messagebox.showinfo("Auto Trainer", message)
                return
            self._append_training_log(
                "Auto Trainer resume prepared | "
                f"remaining={len(queue_items)}/{original_count} | completed={', '.join(sorted(completed_scenarios)) or '-'} | "
                f"snapshot={initial_source_manifest_path}"
            )
        self._persist_session_settings(show_message=False)
        self._reset_night_queue_tree(queue_items)
        self.night_queue_stop_after_current.clear()
        self.training_stop_event = threading.Event()

        def job() -> None:
            cumulative_additions: set[str] = set()
            shared_source_manifest_path = initial_source_manifest_path
            completed_steps = 0
            failed_steps = 0
            try:
                for position, item in enumerate(queue_items, start=1):
                    if self.night_queue_stop_after_current.is_set():
                        break
                    step = int(item.get("index", position) or position)
                    scenario_key = str(item.get("scenario", "") or "")
                    additions = {str(key) for key in list(item.get("additions", []))}
                    if resume_failed and "effective_additions" in item:
                        effective_additions = {str(key) for key in list(item.get("effective_additions", []))}
                    elif cumulative:
                        cumulative_additions.update(additions)
                        effective_additions = set(cumulative_additions)
                    else:
                        effective_additions = set(additions)

                    self.event_queue.put(
                        {
                            "type": "night_queue",
                            "step": step,
                            "status": "running",
                            "message": f"Auto Trainer: Training {step}/{len(queue_items)} started | scenario={scenario_key}",
                        }
                    )
                    try:
                        apply_stack_scenario(self.config, scenario_key)
                        apply_stack_scenario(self.app.config, scenario_key)
                        self._apply_night_training_layers(effective_additions)
                        self._apply_auto_trainer_safe_runtime()
                        if self._night_queue_mamba2_context():
                            bridge_result = self._prepare_mamba2_bridge_for_night_worker()
                            if bridge_result.get("ok") is False:
                                raise RuntimeError(f"Mamba-2 WSL bridge failed: {bridge_result.get('error', '-')}")

                        if not shared_source_manifest_path:
                            self.event_queue.put(
                                {
                                    "type": "night_queue",
                                    "step": step,
                                    "status": "downloading",
                                    "message": (
                                        "Auto Trainer: first available step is downloading MT5 data and building the shared offline snapshot. "
                                        "After Offline Snapshot Ready, the remaining steps reuse local data."
                                    ),
                                }
                            )
                            summary = self.app.train_model_stack(
                                symbol=symbol,
                                timeframe=timeframe,
                                bars=bars,
                                start_date=training_start_date,
                                end_date=training_end_date,
                                progress_callback=self.event_queue.put,
                                stop_event=self.training_stop_event,
                                resume=False,
                            )
                            shared_source_manifest_path = str(summary.get("source_manifest_path", "") or "")
                            if not shared_source_manifest_path or not Path(shared_source_manifest_path).exists():
                                raise RuntimeError(
                                    "Auto Trainer could not resolve the shared offline source manifest after this training step."
                                )
                            summary["offline_manifest_locked"] = True
                            summary["offline_manifest_reused"] = False
                            summary["night_trainer_shared_source_manifest_path"] = str(
                                Path(shared_source_manifest_path).resolve()
                            )
                            summary["data_fetch_policy"] = "first_step_download_then_offline_reuse"
                            self._last_training_resume_manifest_path = shared_source_manifest_path
                            self._training_snapshot_manifest_path = shared_source_manifest_path
                            self.event_queue.put(
                                {
                                    "type": "night_queue",
                                    "step": step,
                                    "status": "offline-ready",
                                    "message": f"Auto Trainer: shared MT5 snapshot ready. Next steps will train offline from {shared_source_manifest_path}",
                                }
                            )
                        else:
                            self.event_queue.put(
                                {
                                    "type": "night_queue",
                                    "step": step,
                                    "status": "offline",
                                    "message": f"Auto Trainer: Training {step} uses cached MT5 snapshot, no MT5 download needed.",
                                    "report": shared_source_manifest_path,
                                }
                            )
                            summary = self.app.train_model_stack_from_manifest(
                                manifest_path=Path(shared_source_manifest_path),
                                progress_callback=self.event_queue.put,
                                stop_event=self.training_stop_event,
                                resume=False,
                            )
                            summary = self._finalize_night_manifest_training_summary(
                                symbol=symbol,
                                timeframe=timeframe,
                                bars=bars,
                                start_date=training_start_date or "",
                                end_date=training_end_date or "",
                                source_manifest_path=shared_source_manifest_path,
                                summary=summary,
                            )
                        report = str(summary.get("report_path", "") or summary.get("status_file", "") or "")
                        status = str(summary.get("status", "finished") or "finished")
                        if status.lower() in {"error", "failed"}:
                            failed_steps += 1
                        else:
                            completed_steps += 1
                        self.event_queue.put(
                            {
                                "type": "night_queue",
                                "step": step,
                                "status": status,
                                "report": report,
                                "message": f"Auto Trainer: Training {step} finished | status={status} | report={report or '-'}",
                            }
                        )
                    except InterruptedError:
                        raise
                    except Exception as step_exc:
                        if self.training_stop_event.is_set() or self.night_queue_stop_after_current.is_set():
                            raise InterruptedError(str(step_exc))
                        failed_steps += 1
                        traceback_text = traceback.format_exc()
                        self.app.logger.exception(
                            "Auto Trainer step failed | step=%s/%s | scenario=%s | additions=%s",
                            step,
                            len(queue_items),
                            scenario_key,
                            sorted(effective_additions),
                        )
                        fallback_manifest = ""
                        if not shared_source_manifest_path:
                            fallback_manifest = self._latest_auto_trainer_source_manifest_path(
                                symbol=symbol,
                                timeframe=timeframe,
                                start_date=training_start_date or "",
                                end_date=training_end_date or "",
                            )
                            if fallback_manifest:
                                shared_source_manifest_path = fallback_manifest
                                self._last_training_resume_manifest_path = shared_source_manifest_path
                                self._training_snapshot_manifest_path = shared_source_manifest_path
                                self.app.logger.info(
                                    "Auto Trainer recovered offline snapshot after failed step | step=%s | manifest=%s",
                                    step,
                                    shared_source_manifest_path,
                                )
                        self._write_current_job_event(
                            "night_queue_error",
                            {
                                "step": step,
                                "scenario": scenario_key,
                                "additions": sorted(effective_additions),
                                "error": str(step_exc),
                                "traceback": traceback_text,
                                "recovered_source_manifest_path": fallback_manifest,
                            },
                        )
                        self.event_queue.put(
                            {
                                "type": "night_queue",
                                "step": step,
                                "status": "error",
                                "report": fallback_manifest,
                                "message": f"Auto Trainer: Training {step} failed but queue will continue | {step_exc}",
                            }
                        )
                        self.event_queue.put(
                            {
                                "type": "status",
                                "message": f"Auto Trainer recovered from step {step} error and continues with the next training.",
                            }
                        )
                    self._release_auto_trainer_memory(reason=f"step {step}")
                    if self.night_queue_stop_after_current.is_set():
                        break
                self.event_queue.put(
                    {
                        "type": "status",
                        "message": f"Auto Trainer queue finished | completed={completed_steps} | failed={failed_steps} | planned={len(queue_items)}",
                    }
                )
            except InterruptedError as exc:
                self.event_queue.put(
                    {"type": "night_queue", "status": "stopped", "message": f"Auto Trainer stopped: {exc}"}
                )
            except Exception as exc:
                self.event_queue.put({"type": "error", "message": f"Auto Trainer failed: {exc}"})
            finally:
                self.event_queue.put({"type": "job_done", "mode": "night_train"})

        if not self._launch_worker(job, mode="night_train"):
            return
        self.app.logger.info(
            "Auto Trainer queued | symbol=%s | tf=%s | period=%s..%s | steps=%s | cumulative=%s",
            symbol,
            timeframe,
            training_start_date or "-",
            training_end_date or "-",
            len(queue_items),
            cumulative,
        )
        self.mode_var.set("Auto Trainer")
        self.status_var.set(f"Auto Trainer started for {symbol} {timeframe}")
        self.training_status_var.set(
            f"Auto Trainer running: {len(queue_items)} queued trainings for {symbol} {timeframe}"
        )
        self.night_queue_status_var.set(
            f"Auto Trainer running: {len(queue_items)} queued trainings for {symbol} {timeframe}"
        )
        self._open_training_monitor_window()
        self._reset_training_monitor_state(symbol=symbol, timeframe=timeframe)
        self._append_training_log(
            f"Auto Trainer queued | symbol={symbol} | tf={timeframe} | period={training_start_date or '-'}..{training_end_date or '-'} | "
            f"quality={self._selected_training_quality_preset()} | steps={len(queue_items)} | cumulative={cumulative}"
        )

    def _stop_night_queue_after_current(self) -> None:
        self.night_queue_stop_after_current.set()
        self.night_queue_status_var.set("Auto Trainer: will stop after the current training finishes.")
        self._append_training_log("Auto Trainer stop-after-current requested.")

    def _force_stop_night_training(self) -> None:
        self.night_queue_stop_after_current.set()
        self.training_stop_event.set()
        self.night_queue_status_var.set(
            "Auto Trainer: force stop requested. Current training will stop at the next safe checkpoint."
        )
        self._append_training_log("Auto Trainer force stop requested.")

    def _repair_failed_components(self) -> None:
        self._sync_layer_toggles_to_config()
        symbols = self._selected_symbols()
        if len(symbols) != 1:
            messagebox.showwarning(
                "Repair failed components",
                "For component repair select exactly one symbol.",
            )
            return
        if self._is_worker_busy():
            return
        self._persist_session_settings(show_message=False)
        self._auto_prepare_selected_sequence_runtime("repair")

        symbol = symbols[0]
        timeframe = self.timeframe_var.get()
        self.training_stop_event = threading.Event()

        def job() -> None:
            try:
                self.app.repair_model_stack_failed_components(
                    symbol=symbol,
                    timeframe=timeframe,
                    progress_callback=self.event_queue.put,
                    stop_event=self.training_stop_event,
                )
            except InterruptedError as exc:
                self.event_queue.put(
                    {
                        "type": "train_stack_result",
                        "operation": "repair_failed_components",
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "stack_family": self.config.stack_family,
                        "bars": self.config.history_bars,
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
                self.event_queue.put({"type": "error", "message": f"Model-stack repair failed: {exc}"})
            finally:
                self.event_queue.put({"type": "job_done", "mode": "repair_stack"})

        if not self._launch_worker(job, mode="repair_stack"):
            return
        self.mode_var.set("Repair Stack")
        self.status_var.set(f"Repairing failed model-stack components for {symbol}")
        self.training_status_var.set(f"Repair run started for {symbol} {timeframe}")
        self._open_training_monitor_window()
        self._reset_training_monitor_state(symbol=symbol, timeframe=timeframe)
        self._append_log(
            f"Repair-stack queued for {symbol} | tf={timeframe} | "
            f"family={self.stack_family_var.get().strip() or self.config.stack_family} | "
            f"router={self.next_gen_router_var.get().strip() or self.config.next_gen_router_mode} | "
            f"preset={self.layer_preset_var.get().strip() or self.config.selected_layer_preset} | "
            f"layers={', '.join(self.config.layer_toggles.active_layers()) or 'none'}"
        )
        self._append_training_log(
            f"Queued repair for failed dedicated stack components: {symbol} {timeframe} | "
            f"family={self.stack_family_var.get().strip() or self.config.stack_family} | "
            f"router={self.next_gen_router_var.get().strip() or self.config.next_gen_router_mode} | "
            f"device={self.training_device_var.get()} | amp={self.training_amp_var.get()}"
        )
