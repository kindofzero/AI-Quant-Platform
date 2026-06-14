from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any


class ScalperController:
    """AI Scalper workspace panel and status helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _build_scalper_panel(self, parent: ttk.Frame) -> None:
        content = self._build_scrollable_panel(parent, canvas_bg="#f4f7fb", inner_style="Root.TFrame")
        for column in range(3):
            content.grid_columnconfigure(column, weight=1, uniform="scalper")

        ttk.Label(content, text="AI Scalper Workspace", style="Heading.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(
            content,
            text=(
                "Окремий інструмент для швидких входів: Regime -> Liquidity sweep -> Displacement -> "
                "FVG retest -> Confidence -> Execution. Без LSTM/GRU/Mamba у готовому сценарії."
            ),
            style="SubHeading.TLabel",
            wraplength=1180,
            justify="left",
        ).grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 12))

        status = ttk.Frame(content, style="Card.TFrame", padding=14)
        status.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        status.grid_columnconfigure(1, weight=1)
        ttk.Checkbutton(
            status,
            text="Enable AI Scalper layer",
            variable=self.scalper_enabled_var,
            command=self._on_scalper_toggle,
        ).grid(row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Label(status, textvariable=self.scalper_status_var, style="CardValue.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Button(status, text=self._with_icon("◍", "Apply AI Scalper scenario"), style="Accent.TButton", command=self._apply_scalper_scenario).grid(row=0, column=2, sticky="ew")

        def card(row: int, column: int, title: str, text: str) -> ttk.Frame:
            frame = ttk.Frame(content, style="Card.TFrame", padding=16)
            frame.grid(row=row, column=column, sticky="nsew", padx=(0 if column == 0 else 10, 0), pady=(0, 10))
            frame.grid_columnconfigure(1, weight=1)
            ttk.Label(frame, text=title, style="CardValue.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
            ttk.Label(frame, text=text, style="CardTitle.TLabel", wraplength=360, justify="left").grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 10))
            return frame

        def add_entry(frame: ttk.Frame, row: int, label: str, variable: tk.StringVar, hint: str) -> None:
            ttk.Label(frame, text=label, style="Body.TLabel").grid(row=row, column=0, sticky="w", pady=(0, 8))
            ttk.Entry(frame, textvariable=variable, width=14).grid(row=row, column=1, sticky="ew", pady=(0, 8))
            ttk.Label(frame, text=hint, style="CardTitle.TLabel", wraplength=360, justify="left").grid(row=row + 1, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        entry_card = card(
            3,
            0,
            "1. Entry Logic",
            "AI входить тільки коли є узгодженість: sweep, displacement, FVG retest, volatility expansion і confidence.",
        )
        add_entry(entry_card, 2, "Confidence threshold", self.scalper_confidence_threshold_var, "Типово 0.78. Вище = менше угод, але чистіші входи.")
        add_entry(entry_card, 4, "Min displacement ATR", self.scalper_min_displacement_atr_var, "Мінімальна імпульсна свічка в ATR-одиницях.")
        add_entry(entry_card, 6, "Min compression", self.scalper_min_volatility_compression_var, "Стискання волатильності перед імпульсом.")
        ttk.Checkbutton(entry_card, text="Allow scalper signal override", variable=self.scalper_allow_signal_override_var).grid(row=8, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(entry_card, text="Adaptive AI scoring 2026", variable=self.adaptive_scalper_enabled_var).grid(row=9, column=0, columnspan=2, sticky="w", pady=(4, 0))
        add_entry(entry_card, 10, "Adaptive min score", self.adaptive_scalper_min_score_var, "Мінімальний сумарний score: regime + setup + execution + risk + ensemble.")

        filter_card = card(
            3,
            1,
            "2. Spread & Sessions",
            "Для скальпера важливо не торгувати в дорогому spread, rollover і слабкій ліквідності.",
        )
        add_entry(filter_card, 2, "Max spread points", self.scalper_max_spread_points_var, "Якщо spread завеликий, scalper блокує вхід.")
        ttk.Label(filter_card, text="Session filter", style="Body.TLabel").grid(row=4, column=0, sticky="w", pady=(0, 8))
        ttk.Combobox(
            filter_card,
            textvariable=self.scalper_session_filter_var,
            values=("london_ny", "any"),
            state="readonly",
        ).grid(row=4, column=1, sticky="ew", pady=(0, 8))
        ttk.Label(
            filter_card,
            text="london_ny = тільки London/NY open. any = без сесійного фільтра.",
            style="CardTitle.TLabel",
            wraplength=360,
            justify="left",
        ).grid(row=5, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(
            filter_card,
            text="Логіка: Tick Speed + Delta Acceleration + Liquidity Grab + Volatility Compression + Session Logic.",
            style="Body.TLabel",
            wraplength=360,
            justify="left",
        ).grid(row=6, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        risk_card = card(
            3,
            2,
            "3. Risk & Execution",
            "RL використовується не самостійно, а тільки всередині правил: position sizing, exit timing, trailing і scaling.",
        )
        ttk.Checkbutton(risk_card, text="Use RL rule constraints", variable=self.scalper_use_rl_constraints_var).grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Label(risk_card, text="RL algo", style="Body.TLabel").grid(row=3, column=0, sticky="w", pady=(0, 8))
        ttk.Combobox(risk_card, textvariable=self.rl_risk_algorithm_var, values=("ppo", "sac", "td3", "dreamerv3"), state="readonly").grid(row=3, column=1, sticky="ew", pady=(0, 8))
        add_entry(risk_card, 4, "Stop ATR", self.scalper_stop_atr_multiple_var, "Адаптивний SL: не фіксований, а від ATR.")
        add_entry(risk_card, 6, "Take profit ATR", self.scalper_take_profit_atr_multiple_var, "Адаптивний TP від ATR.")
        add_entry(risk_card, 8, "Trailing ATR", self.scalper_trailing_atr_multiple_var, "Підтягування стопа після руху в правильний бік.")

        architecture = ttk.Frame(content, style="Card.TFrame", padding=14)
        architecture.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        architecture.grid_columnconfigure(0, weight=1)
        ttk.Label(architecture, text="Recommended Scalper AI Stack", style="CardValue.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            architecture,
            text=(
                "Adaptive 2026: Regime AI + Setup AI + RL execution + Risk AI + Ensemble voting. "
                "Direction: LightGBM-capable Tree Ensemble + CatBoost baseline. "
                "Sequences: PatchTST + TFT. Tick patterns: CNN. Order flow: Transformer. "
                "Execution: PPO/SAC/TD3, але тільки під rule constraints. "
                "Готовий scenario: adaptive_ai_scalping_2026."
            ),
            style="Body.TLabel",
            wraplength=1180,
            justify="left",
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        actions = ttk.Frame(content, style="CardInner.TFrame", padding=14)
        actions.grid(row=5, column=0, columnspan=3, sticky="ew")
        for column in range(4):
            actions.grid_columnconfigure(column, weight=1)
        ttk.Button(actions, text=self._with_icon("✓", "Save scalper settings"), style="Accent.TButton", command=self._save_scalper_settings).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text=self._with_icon("▤", "Run backtest"), style="Neutral.TButton", command=self._run_backtest).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text=self._with_icon("▶", "Start live"), style="Success.TButton", command=self._start_live).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text=self._with_icon("?", "Open info"), style="Neutral.TButton", command=lambda: self._show_info(section_title="18. AI Scalper Workspace")).grid(row=0, column=3, sticky="ew")

    def _refresh_scalper_status(self) -> None:
        enabled = bool(self.scalper_enabled_var.get())
        threshold = self.scalper_confidence_threshold_var.get().strip() or "-"
        spread = self.scalper_max_spread_points_var.get().strip() or "-"
        session = self.scalper_session_filter_var.get().strip() or "-"
        override = "override ON" if bool(self.scalper_allow_signal_override_var.get()) else "confirm-only"
        adaptive = "adaptive ON" if bool(self.adaptive_scalper_enabled_var.get()) else "adaptive OFF"
        self.scalper_status_var.set(
            f"AI Scalper: {'ON' if enabled else 'OFF'} | confidence>={threshold} | spread<={spread} | session={session} | {override} | {adaptive}"
        )

    def _on_scalper_toggle(self) -> None:
        enabled = bool(self.scalper_enabled_var.get())
        self.layer_toggle_vars["enable_ai_scalper_layer"].set(enabled)
        self._sync_layer_toggles_to_config()
        self._refresh_scalper_status()
        self._append_log(f"AI Scalper layer {'enabled' if enabled else 'disabled'}")
