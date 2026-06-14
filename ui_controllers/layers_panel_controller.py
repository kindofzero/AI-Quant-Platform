from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from features.feature_pipeline import LEGACY_FEATURE_COLUMNS, all_modular_feature_columns
from stack_aliases import STACK_FAMILY_CHOICES


class LayersPanelController:
    """AI layer stack panel, feature selector, and layer summary helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _initialize_feature_selection_vars(self) -> None:
        disabled_groups = set(self.config.feature_selection.disabled_groups)
        disabled_features = set(self.config.feature_selection.disabled_features)
        self.feature_group_vars.clear()
        self.feature_vars.clear()
        for group in self.feature_group_catalog:
            group_key = str(group["key"])
            self.feature_group_vars[group_key] = tk.BooleanVar(value=group_key not in disabled_groups)
            for feature_name in group["columns"]:
                column = str(feature_name)
                if column not in self.feature_vars:
                    self.feature_vars[column] = tk.BooleanVar(value=column not in disabled_features)

    def _build_layers_panel(self, parent: ttk.Frame) -> None:
        container = self._build_scrollable_panel(parent)
        for column in range(3):
            container.grid_columnconfigure(column, weight=1)

        header = tk.Frame(container, bg="#eef4fb", padx=16, pady=14)
        header.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 12))
        header.grid_columnconfigure(0, weight=1)
        tk.Label(
            header,
            text="Layer Stack Controls",
            bg="#eef4fb",
            fg="#102033",
            font=("Segoe UI Semibold", 22),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            header,
            text=(
                "Преміальна панель керування AI-layer-ами: вмикай поступово, порівнюй через backtest, "
                "а перед live залишай тільки ті блоки, які дали стабільний результат."
            ),
            bg="#eef4fb",
            fg="#4f6278",
            font=("Segoe UI", 10),
            wraplength=1200,
            justify="left",
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        cards = [
            ("use_legacy_signal_pipeline", "Legacy Signal Pipeline", "Keep current stable path available."),
            ("enable_feature_pipeline", "Modular Feature Pipeline", "Use 50+ engineered features."),
            ("enable_gann_layer", "Gann Research Layer", "Enable the optional Gann research block and unlock its standalone/stacked controls."),
            ("enable_triple_barrier_labeling", "Triple Barrier", "Use modular barrier labeling."),
            ("enable_meta_labeling", "Meta-labeling", "Build meta dataset through modular layer."),
            ("enable_sample_weighting", "Sample Weighting", "Use weighted samples in training."),
            ("enable_model_registry", "Model Registry", "Store trained model metadata."),
            ("enable_sequence_models", "Sequence Models", "Blend temporal neural sequence score into final signal."),
            ("enable_xlstm_layer", "xLSTM Layer", "Use the sLSTM/xLSTM-style temporal block inside the deep stack."),
            ("enable_tcn_layer", "TCN Layer", "Use a Temporal Convolutional Network block for fast dilated sequence modeling."),
            ("enable_patchtst_layer", "PatchTST Layer", "Use a patch-based Transformer for longer time-series context."),
            ("enable_tft_layer", "TFT Layer", "Use a Temporal Fusion Transformer-style block with variable selection and attention."),
            ("enable_timesnet_layer", "TimesNet Layer", "Use a multi-period temporal block for repeating cycles, impulses and regime shifts."),
            ("enable_orderflow_tick_ai_layer", "Order Flow / Tick AI", "Use CNN + Transformer on microstructure, delta, imbalance and tick/order-book proxies."),
            ("enable_ai_scalper_layer", "AI Scalper Layer", "Separate scalper constraints: tick speed, delta acceleration, liquidity grab, volatility compression, sessions and spread filter."),
            ("enable_gru_layer", "GRU Layer", "Use the GRU temporal model inside the deep stack."),
            ("enable_mamba_layer", "Mamba Layer", "Use the diagonal SSM / Mamba-style sequence block."),
            ("enable_xgboost_stacker", "XGBoost Stacker", "Aggregate deep sequence outputs with XGBoost instead of a simple mean stack."),
            ("enable_regime_ml", "Regime ML", "Use a trained ML classifier to override and smooth market regime selection."),
            ("enable_ai_exit_layer", "AI Exit Layer", "Use a trained hold/exit model to filter entries and close weak trades earlier."),
            ("enable_sentiment_service", "NLP Sentiment Service", "Read recent finance/news feed items and emit a sentiment direction, confidence and volatility impact vector."),
            ("enable_unsupervised_regime_service", "Unsupervised Regime", "Use an unsupervised market-state detector to classify neutral, trend, mean-reversion and panic-like phases."),
            ("enable_rl_risk_service", "RL Risk Service", "Use a PPO-style service to propose risk fraction and execution style for each trade."),
            ("enable_portfolio_optimization_layer", "Portfolio Optimization", "Use volatility-targeted portfolio risk budgeting before sizing each trade."),
            ("enable_ensemble_layer", "Ensemble Layer", "Blend CatBoost with XGBoost and RandomForest."),
            ("enable_finrl_layer", "FinRL Layer", "Blend reinforcement-learning policy score from FinRL/SB3."),
            ("enable_onnx_inference", "ONNX Inference", "Reserve ONNX runtime scoring layer."),
        ]

        layer_catalog = self._layer_help_catalog()
        for idx, (key, title, description) in enumerate(cards, start=2):
            column = (idx - 2) % 3
            row = 2 + (idx - 2) // 3
            padx = (0, 10) if column < 2 else (0, 0)
            self._build_layer_card(container, row, column, padx, key, title, description, layer_catalog.get(key, {}))

        summary_row = 2 + len(cards) // 3 + (1 if len(cards) % 3 else 0)
        summary = ttk.Frame(container, style="Card.TFrame", padding=12)
        summary.grid(row=summary_row, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        summary.grid_columnconfigure(0, weight=1)
        summary.grid_columnconfigure(1, weight=1)
        summary.grid_columnconfigure(2, weight=1)
        ttk.Label(summary, text="Current Stack Summary", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            summary,
            text="Scenario тепер головний механізм. Вибрав Scenario — програма автоматично виставляє Stack family, Layer preset, layers, foundation mode, sequence backend, router, runtime, bridge та пов'язані AI-налаштування. Поля нижче — це ручні override після вибору сценарію.",
            style="Body.TLabel",
            wraplength=1120,
            justify="left",
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))

        action_bar = ttk.Frame(summary, style="CardInner.TFrame", padding=12)
        action_bar.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        for column in range(4):
            action_bar.grid_columnconfigure(column, weight=1)
        ttk.Button(action_bar, text="Re-apply scenario", style="Accent.TButton", command=self._apply_selected_scenario).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(action_bar, text="Apply preset", style="Neutral.TButton", command=self._apply_selected_preset).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(action_bar, text="Backtest presets", style="Neutral.TButton", command=self._run_preset_benchmarks).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(action_bar, text="Save layer settings", style="Quiet.TButton", command=self._save_layer_settings).grid(row=0, column=3, sticky="ew")

        badge_row = ttk.Frame(summary, style="Root.TFrame")
        badge_row.grid(row=3, column=0, columnspan=3, sticky="w", pady=(10, 0))
        self.stack_family_badge_label = ttk.Label(badge_row, textvariable=self.stack_family_badge_var, style="StackBadgeSlate.TLabel")
        self.stack_family_badge_label.pack(side="left")
        self.stack_runtime_badge_label = ttk.Label(badge_row, textvariable=self.stack_runtime_badge_var, style="StackBadgeBlue.TLabel")
        self.stack_runtime_badge_label.pack(side="left", padx=(10, 0))
        self.stack_risk_badge_label = ttk.Label(badge_row, textvariable=self.stack_risk_badge_var, style="StackBadgeTeal.TLabel")
        self.stack_risk_badge_label.pack(side="left", padx=(10, 0))

        preset_row = ttk.Frame(summary, style="CardInner.TFrame", padding=14)
        preset_row.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        for column in range(4):
            preset_row.grid_columnconfigure(column, weight=1, minsize=220)

        scenario_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        scenario_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=(0, 10))
        scenario_card.grid_columnconfigure(0, weight=1)
        scenario_card.grid_columnconfigure(1, weight=0)
        scenario_card.grid_columnconfigure(2, weight=0)
        ttk.Label(scenario_card, text="1. Scenario", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(
            scenario_card,
            text="Rating",
            style="Quiet.TButton",
            command=self._show_scenario_rating_window,
        ).grid(row=0, column=1, sticky="e", padx=(8, 0))
        ttk.Button(
            scenario_card,
            text="Table",
            style="Quiet.TButton",
            command=self._show_scenario_comparison_dialog,
        ).grid(row=0, column=2, sticky="e", padx=(6, 0))
        ttk.Label(scenario_card, text="Group", style="AltMuted.TLabel").grid(row=1, column=0, sticky="w", pady=(6, 0))
        scenario_group_combo = ttk.Combobox(
            scenario_card,
            textvariable=self.stack_scenario_group_var,
            values=self.stack_scenario_groups,
            state="readonly",
            width=30,
        )
        scenario_group_combo.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(3, 0))
        scenario_group_combo.bind("<<ComboboxSelected>>", self._on_scenario_group_selected)
        ttk.Label(scenario_card, text="Scenario", style="AltMuted.TLabel").grid(row=3, column=0, sticky="w", pady=(6, 0))
        scenario_combo = ttk.Combobox(
            scenario_card,
            textvariable=self.stack_scenario_var,
            values=self._scenario_combo_values(),
            state="readonly",
            width=30,
        )
        self.stack_scenario_combo = scenario_combo
        scenario_combo.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(3, 0))
        scenario_combo.bind("<<ComboboxSelected>>", self._on_scenario_selected)

        family_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        family_card.grid(row=0, column=1, sticky="nsew", padx=(0, 10), pady=(0, 10))
        family_card.grid_columnconfigure(0, weight=1)
        ttk.Label(family_card, text="2. Stack family", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Combobox(
            family_card,
            textvariable=self.stack_family_var,
            values=list(STACK_FAMILY_CHOICES),
            state="readonly",
            width=28,
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        preset_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        preset_card.grid(row=0, column=2, sticky="nsew", padx=(0, 10), pady=(0, 10))
        preset_card.grid_columnconfigure(0, weight=1)
        ttk.Label(preset_card, text="3. Layer preset", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Combobox(
            preset_card,
            textvariable=self.layer_preset_var,
            values=[preset.key for preset in self.layer_presets],
            state="readonly",
            width=30,
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        risk_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        risk_card.grid(row=0, column=3, sticky="nsew", pady=(0, 10))
        risk_card.grid_columnconfigure(0, weight=1)
        ttk.Label(risk_card, text="4. Risk gate", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(
            risk_card,
            text="Strict risk gate",
            variable=self.next_gen_strict_risk_var,
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        foundation_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        foundation_card.grid(row=1, column=0, sticky="nsew", padx=(0, 10), pady=(0, 10))
        foundation_card.grid_columnconfigure(0, weight=1)
        ttk.Label(foundation_card, text="5. Foundation mode", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Combobox(
            foundation_card,
            textvariable=self.next_gen_foundation_mode_var,
            values=["all", "timesfm_only", "chronos_only", "chronos2_only", "moirai_only", "timesfm_chronos", "timesfm_chronos2", "timesfm_moirai", "chronos_moirai", "chronos2_moirai", "disabled"],
            state="readonly",
            width=30,
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        backend_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        backend_card.grid(row=1, column=1, sticky="nsew", padx=(0, 10), pady=(0, 10))
        backend_card.grid_columnconfigure(0, weight=1)
        ttk.Label(backend_card, text="6. Sequence backend", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Combobox(
            backend_card,
            textvariable=self.sequence_backend_var,
            values=["torch_lstm", "multi_arch_stack", "keras_lstm", "keras_transformer", "patchtst", "tft", "timesnet"],
            state="readonly",
            width=30,
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        router_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        router_card.grid(row=1, column=2, sticky="nsew", padx=(0, 10), pady=(0, 10))
        router_card.grid_columnconfigure(0, weight=1)
        ttk.Label(router_card, text="7. Advanced router", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Combobox(
            router_card,
            textvariable=self.next_gen_router_var,
            values=["heuristic", "trend_strength", "volatility_balance", "disabled"],
            state="readonly",
            width=28,
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        runtime_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        runtime_card.grid(row=1, column=3, sticky="nsew", pady=(0, 10))
        runtime_card.grid_columnconfigure(0, weight=1)
        ttk.Label(runtime_card, text="8. External runtime", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Combobox(
            runtime_card,
            textvariable=self.experimental_foundation_runtime_var,
            values=self.experimental_foundation_runtime_choices,
            state="readonly",
            width=30,
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        runtime_path_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        runtime_path_card.grid(row=2, column=0, columnspan=4, sticky="ew")
        runtime_path_card.grid_columnconfigure(0, weight=0)
        runtime_path_card.grid_columnconfigure(1, weight=1)
        runtime_path_card.grid_columnconfigure(2, weight=0)
        ttk.Label(runtime_path_card, text="Runtime env root", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            runtime_path_card,
            text="Папка, де лежать зовнішні forecasting runtime-и. Якщо перенесеш `.model_envs`, достатньо змінити тільки цей шлях.",
            style="AltMuted.TLabel",
            wraplength=1080,
            justify="left",
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 8))
        runtime_env_entry = ttk.Entry(runtime_path_card, textvariable=self.external_model_env_root_var)
        runtime_env_entry.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(0, 10))
        self._bind_entry_actions(runtime_env_entry)
        ttk.Button(
            runtime_path_card,
            text="Browse",
            style="Neutral.TButton",
            command=self._browse_external_model_env_root,
        ).grid(row=2, column=2, sticky="ew")

        bridge_card = ttk.Frame(preset_row, style="AltCard.TFrame", padding=12)
        bridge_card.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        bridge_card.grid_columnconfigure(1, weight=1)
        bridge_card.grid_columnconfigure(3, weight=1)
        bridge_card.grid_columnconfigure(5, weight=0)
        bridge_card.grid_columnconfigure(6, weight=0)
        ttk.Label(bridge_card, text="Mamba-2 SSD WSL Bridge", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            bridge_card,
            textvariable=self.wsl_mamba2_bridge_status_var,
            style="AltMuted.TLabel",
            wraplength=880,
            justify="left",
        ).grid(row=0, column=1, columnspan=5, sticky="w", padx=(10, 0))
        ttk.Checkbutton(
            bridge_card,
            text="Enable bridge use",
            variable=self.wsl_mamba2_bridge_enabled_var,
            command=lambda: self._persist_session_settings(show_message=False),
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Checkbutton(
            bridge_card,
            text="Auto-start bridge",
            variable=self.wsl_mamba2_bridge_auto_start_var,
            command=lambda: self._persist_session_settings(show_message=False),
        ).grid(row=1, column=1, sticky="w", pady=(8, 0))
        ttk.Checkbutton(
            bridge_card,
            text="Train sidecar on stack training",
            variable=self.wsl_mamba2_train_sidecar_var,
            command=lambda: self._persist_session_settings(show_message=False),
        ).grid(row=1, column=2, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(bridge_card, text="Blend 0..1", style="AltMuted.TLabel").grid(row=1, column=4, sticky="w", pady=(8, 0))
        blend_entry = ttk.Entry(bridge_card, textvariable=self.wsl_mamba2_blend_weight_var, width=8)
        blend_entry.grid(row=1, column=5, sticky="ew", padx=(8, 0), pady=(8, 0))
        self._bind_entry_actions(blend_entry)
        ttk.Button(
            bridge_card,
            text="Apply Blend",
            style="Accent.TButton",
            command=self._apply_mamba2_blend_weight,
        ).grid(row=1, column=6, sticky="ew", padx=(8, 0), pady=(8, 0))
        ttk.Label(
            bridge_card,
            textvariable=self.wsl_mamba2_blend_applied_var,
            style="AltMuted.TLabel",
        ).grid(row=2, column=6, sticky="w", padx=(8, 0), pady=(8, 0))
        ttk.Label(bridge_card, text="Mamba-3 Blend 0..1", style="AltMuted.TLabel").grid(row=3, column=4, sticky="w", pady=(8, 0))
        mamba3_blend_entry = ttk.Entry(bridge_card, textvariable=self.mamba3_blend_weight_var, width=8)
        mamba3_blend_entry.grid(row=3, column=5, sticky="ew", padx=(8, 0), pady=(8, 0))
        self._bind_entry_actions(mamba3_blend_entry)
        ttk.Button(
            bridge_card,
            text="Apply M3 Blend",
            style="Accent.TButton",
            command=self._apply_mamba3_blend_weight,
        ).grid(row=3, column=6, sticky="ew", padx=(8, 0), pady=(8, 0))
        ttk.Label(
            bridge_card,
            textvariable=self.mamba3_blend_applied_var,
            style="AltMuted.TLabel",
        ).grid(row=4, column=6, sticky="w", padx=(8, 0), pady=(8, 0))
        ttk.Label(bridge_card, text="Distro", style="AltMuted.TLabel").grid(row=2, column=0, sticky="w", pady=(8, 0))
        distro_entry = ttk.Entry(bridge_card, textvariable=self.wsl_mamba2_bridge_distro_var, width=22)
        distro_entry.grid(row=2, column=1, sticky="ew", padx=(8, 14), pady=(8, 0))
        self._bind_entry_actions(distro_entry)
        ttk.Label(bridge_card, text="Venv", style="AltMuted.TLabel").grid(row=2, column=2, sticky="w", pady=(8, 0))
        venv_entry = ttk.Entry(bridge_card, textvariable=self.wsl_mamba2_bridge_venv_var, width=28)
        venv_entry.grid(row=2, column=3, sticky="ew", padx=(8, 14), pady=(8, 0))
        self._bind_entry_actions(venv_entry)
        ttk.Label(bridge_card, text="Port", style="AltMuted.TLabel").grid(row=2, column=4, sticky="w", pady=(8, 0))
        port_entry = ttk.Entry(bridge_card, textvariable=self.wsl_mamba2_bridge_port_var, width=8)
        port_entry.grid(row=2, column=5, sticky="ew", padx=(8, 0), pady=(8, 0))
        self._bind_entry_actions(port_entry)
        bridge_buttons = ttk.Frame(bridge_card, style="AltCardInner.TFrame")
        bridge_buttons.grid(row=5, column=0, columnspan=7, sticky="ew", pady=(10, 0))
        for column in range(5):
            bridge_buttons.grid_columnconfigure(column, weight=1)
        ttk.Button(bridge_buttons, text="One-click launch", style="Accent.TButton", command=self._one_click_launch_mamba2_bridge).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(bridge_buttons, text="Check bridge", style="Neutral.TButton", command=self._probe_mamba2_bridge).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(bridge_buttons, text="Start bridge", style="Neutral.TButton", command=self._start_mamba2_bridge).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(bridge_buttons, text="Stop bridge", style="Neutral.TButton", command=self._stop_mamba2_bridge).grid(row=0, column=3, sticky="ew", padx=(0, 8))
        ttk.Button(bridge_buttons, text="Smoke predict", style="Quiet.TButton", command=self._smoke_predict_mamba2_bridge).grid(row=0, column=4, sticky="ew")
        ttk.Label(
            summary,
            textvariable=self.layer_preset_desc_var,
            style="CardTitle.TLabel",
            wraplength=1120,
            justify="left",
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(10, 0))

        stack_card = ttk.Frame(summary, style="PanelInner.TFrame", padding=10)
        stack_card.grid(row=6, column=0, sticky="nsew", padx=(0, 8), pady=(10, 0))
        stack_card.grid_columnconfigure(0, weight=1)
        ttk.Label(stack_card, text="Stack", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            stack_card,
            textvariable=self.layer_summary_var,
            style="Body.TLabel",
            wraplength=340,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        calc_card = ttk.Frame(summary, style="Panel.TFrame", padding=10)
        calc_card.grid(row=6, column=1, sticky="nsew", padx=(0, 8), pady=(10, 0))
        calc_card.grid_columnconfigure(0, weight=1)
        ttk.Label(calc_card, text="Calculation Inputs", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            calc_card,
            textvariable=self.feature_summary_var,
            style="Body.TLabel",
            wraplength=340,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        benchmark_card = ttk.Frame(summary, style="Panel.TFrame", padding=10)
        benchmark_card.grid(row=6, column=2, sticky="nsew", pady=(10, 0))
        benchmark_card.grid_columnconfigure(0, weight=1)
        ttk.Label(benchmark_card, text="Preset Benchmark Scoreboard", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            benchmark_card,
            textvariable=self.preset_benchmark_var,
            style="Body.TLabel",
            wraplength=340,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        buttons = ttk.Frame(summary, style="CardInner.TFrame")
        buttons.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        for column in range(3):
            buttons.grid_columnconfigure(column, weight=1)
        ttk.Button(buttons, text="Save layer settings", style="Accent.TButton", command=self._save_layer_settings).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(buttons, text="Calculation selector", style="Neutral.TButton", command=self._open_feature_selector).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(buttons, text="Save calculation inputs", style="Neutral.TButton", command=self._save_feature_settings).grid(row=0, column=2, sticky="ew")

    def _build_layer_card(
        self,
        parent: ttk.Frame,
        row: int,
        column: int,
        padx: tuple[int, int],
        key: str,
        title: str,
        description: str,
        details: dict[str, str],
    ) -> None:
        accent = str(details.get("accent", "#1769e0"))
        border = str(details.get("border", "#d8e1ec"))
        rating = str(details.get("rating", "n/a"))
        retrain = str(details.get("retrain", "перевірити"))
        best_with = str(details.get("best_with", "scenario + backtest"))

        outer = tk.Frame(parent, bg=border, highlightthickness=0)
        outer.grid(row=row, column=column, sticky="nsew", padx=padx, pady=(0, 10))
        outer.grid_columnconfigure(0, weight=1)

        card = tk.Frame(outer, bg="#ffffff", padx=12, pady=10)
        card.grid(row=0, column=0, sticky="nsew", padx=1, pady=1)
        card.grid_columnconfigure(1, weight=1)

        tk.Frame(card, bg=accent, height=3).grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 9))
        tk.Checkbutton(
            card,
            text="",
            variable=self.layer_toggle_vars[key],
            command=self._on_layer_toggle_change,
            bg="#ffffff",
            activebackground="#ffffff",
            selectcolor="#eaf2ff",
            cursor="hand2",
            relief="flat",
            bd=0,
            highlightthickness=0,
            width=2,
        ).grid(row=1, column=0, sticky="nw", padx=(0, 4))

        title_label = tk.Label(
            card,
            text=title,
            bg="#ffffff",
            fg="#102033",
            cursor="hand2",
            anchor="w",
            font=("Segoe UI Semibold", 10),
        )
        title_label.grid(row=1, column=1, sticky="ew")

        def open_layer_help(_event: object, layer_key: str = key, layer_title: str = title) -> str:
            self._show_layer_help(layer_key, layer_title)
            return "break"

        title_label.bind("<Button-1>", open_layer_help)
        title_label.bind("<Enter>", lambda _event, label=title_label, color=accent: label.configure(fg=color))
        title_label.bind("<Leave>", lambda _event, label=title_label: label.configure(fg="#102033"))

        tk.Label(
            card,
            text=rating,
            bg="#eef4fb",
            fg="#23415f",
            font=("Segoe UI Semibold", 8),
            padx=7,
            pady=2,
        ).grid(row=1, column=2, sticky="e", padx=(8, 4))

        info_badge = tk.Label(
            card,
            text="i",
            bg=accent,
            fg="#ffffff",
            cursor="hand2",
            width=2,
            anchor="center",
            font=("Segoe UI Semibold", 9),
            padx=2,
            pady=1,
        )
        info_badge.grid(row=1, column=3, sticky="e")
        info_badge.bind("<Button-1>", open_layer_help)
        info_badge.bind("<Enter>", lambda _event, badge=info_badge: badge.configure(bg="#0f4fa8"))
        info_badge.bind("<Leave>", lambda _event, badge=info_badge, color=accent: badge.configure(bg=color))

        tk.Label(
            card,
            text=description,
            bg="#ffffff",
            fg="#4f6278",
            font=("Segoe UI", 9),
            wraplength=330,
            justify="left",
            anchor="w",
        ).grid(row=2, column=0, columnspan=4, sticky="ew", pady=(8, 0))

        meta = tk.Frame(card, bg="#ffffff")
        meta.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(8, 0))
        meta.grid_columnconfigure(1, weight=1)
        tk.Label(
            meta,
            text=f"Retrain: {retrain}",
            bg="#f5f8fc",
            fg="#35516c",
            font=("Segoe UI Semibold", 8),
            padx=7,
            pady=3,
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            meta,
            text=f"Best: {best_with}",
            bg="#ffffff",
            fg="#7a8797",
            font=("Segoe UI", 8),
            wraplength=220,
            justify="left",
        ).grid(row=0, column=1, sticky="w", padx=(8, 0))

    def _active_feature_columns(self) -> list[str]:
        if not self.config.layer_toggles.enable_feature_pipeline:
            return list(LEGACY_FEATURE_COLUMNS)

        active_columns: list[str] = []
        seen: set[str] = set()
        for group in self.feature_group_catalog:
            group_key = str(group["key"])
            if not self.feature_group_vars[group_key].get():
                continue
            for feature_name in group["columns"]:
                column = str(feature_name)
                if not self.feature_vars[column].get() or column in seen:
                    continue
                seen.add(column)
                active_columns.append(column)
        return active_columns or list(all_modular_feature_columns())

    def _refresh_feature_summary(self) -> None:
        selected_columns = self._active_feature_columns()
        enabled_groups = [
            self.feature_group_titles[key]
            for key, variable in self.feature_group_vars.items()
            if bool(variable.get())
        ]
        preview = ", ".join(selected_columns[:5])
        if len(selected_columns) > 5:
            preview = f"{preview}, +{len(selected_columns) - 5}"
        if not preview:
            preview = "none"
        groups_preview = ", ".join(enabled_groups[:4])
        if len(enabled_groups) > 4:
            groups_preview = f"{groups_preview}, +{len(enabled_groups) - 4}"
        if not groups_preview:
            groups_preview = "none"
        self.feature_summary_var.set(
            f"Groups: {len(enabled_groups)}/{len(self.feature_group_catalog)} active\n"
            f"Features: {len(selected_columns)}\n"
            f"Enabled: {groups_preview}\n"
            f"Preview: {preview}"
        )

    def _on_feature_group_toggle(self, group_key: str) -> None:
        is_enabled = bool(self.feature_group_vars[group_key].get())
        for widget in self.feature_widgets.get(group_key, []):
            if is_enabled:
                widget.state(["!disabled"])
            else:
                widget.state(["disabled"])
        self._sync_feature_selection_to_config()
        self._append_log(f"Feature group updated: {self.feature_group_titles.get(group_key, group_key)} -> {is_enabled}")
        self._schedule_session_autosave()

    def _on_feature_toggle_change(self) -> None:
        self._sync_feature_selection_to_config()
        self._schedule_session_autosave()

    def _reset_feature_selection(self) -> None:
        for variable in self.feature_group_vars.values():
            variable.set(True)
        for variable in self.feature_vars.values():
            variable.set(True)
        for group_key in self.feature_widgets:
            self._on_feature_group_toggle(group_key)
        self._sync_feature_selection_to_config()

    def _open_feature_selector(self) -> None:
        if self.feature_window is not None and self.feature_window.winfo_exists():
            self.feature_window.lift()
            self.feature_window.focus_force()
            return

        self.feature_window = tk.Toplevel(self.root)
        self.feature_window.title("Calculation Selector")
        self._mark_auxiliary_window(self.feature_window)
        self.feature_window.geometry("1120x760")
        self.feature_window.minsize(840, 620)
        self.feature_window.configure(bg="#f4f7fb")

        outer = ttk.Frame(self.feature_window, style="Panel.TFrame", padding=16)
        outer.pack(fill="both", expand=True)
        outer.grid_columnconfigure(0, weight=1)
        outer.grid_rowconfigure(0, weight=0)
        outer.grid_rowconfigure(1, weight=1)
        outer.grid_rowconfigure(2, weight=0)

        header = ttk.Frame(outer, style="Panel.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.grid_columnconfigure(0, weight=1)
        ttk.Label(header, text="Calculation Selector", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Select feature groups and individual calculations used by the modular feature pipeline, training and inference.",
            style="SubHeading.TLabel",
            wraplength=980,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        body = ttk.Frame(outer, style="Card.TFrame", padding=10)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        canvas = tk.Canvas(body, bg="#ffffff", highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        scroll_frame = ttk.Frame(canvas, style="Card.TFrame")
        scroll_frame.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_window = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        body.bind("<Configure>", lambda event: canvas.itemconfigure(canvas_window, width=max(event.width - 26, 420)))

        def _scroll_feature_canvas(event: tk.Event) -> str:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"

        canvas.bind("<MouseWheel>", _scroll_feature_canvas)
        scroll_frame.bind("<MouseWheel>", _scroll_feature_canvas)

        self.feature_widgets = {}
        for row_index, group in enumerate(self.feature_group_catalog):
            group_key = str(group["key"])
            card = ttk.Frame(scroll_frame, style="Card.TFrame", padding=12)
            card.grid(row=row_index, column=0, sticky="ew", pady=(0, 8), padx=(0, 2))
            card.grid_columnconfigure(0, weight=1)
            ttk.Checkbutton(
                card,
                text=str(group["title"]),
                variable=self.feature_group_vars[group_key],
                command=lambda value=group_key: self._on_feature_group_toggle(value),
            ).grid(row=0, column=0, sticky="w")
            ttk.Label(
                card,
                text=str(group["description"]),
                style="CardTitle.TLabel",
                wraplength=840,
                justify="left",
            ).grid(row=1, column=0, sticky="w", pady=(6, 10))

            feature_box = ttk.Frame(card, style="CardInner.TFrame", padding=(8, 6))
            feature_box.grid(row=2, column=0, sticky="ew")
            feature_box.grid_columnconfigure(0, weight=1)
            feature_box.grid_columnconfigure(1, weight=1)
            feature_box.grid_columnconfigure(2, weight=1)
            feature_box.grid_columnconfigure(3, weight=1)
            feature_widgets: list[ttk.Checkbutton] = []
            feature_columns = 4
            for feature_index, feature_name in enumerate(group["columns"]):
                widget = ttk.Checkbutton(
                    feature_box,
                    text=str(feature_name),
                    variable=self.feature_vars[str(feature_name)],
                    command=self._on_feature_toggle_change,
                )
                widget.grid(row=feature_index // feature_columns, column=feature_index % feature_columns, sticky="w", padx=(0, 14), pady=(0, 6))
                feature_widgets.append(widget)
            self.feature_widgets[group_key] = feature_widgets

        footer = ttk.Frame(outer, style="Panel.TFrame")
        footer.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        ttk.Button(footer, text="Enable all", style="Neutral.TButton", command=self._reset_feature_selection).pack(side="left")
        ttk.Button(footer, text="Save calculation inputs", style="Accent.TButton", command=self._save_feature_settings).pack(side="left", padx=(10, 0))
        ttk.Button(footer, text="Close", style="Neutral.TButton", command=self.feature_window.destroy).pack(side="right")

        for group_key in self.feature_widgets:
            self._on_feature_group_toggle(group_key)
        self._refresh_feature_summary()

        def on_close() -> None:
            if self.feature_window is not None:
                self.feature_window.destroy()
            self.feature_window = None

        self.feature_window.protocol("WM_DELETE_WINDOW", on_close)

    def _apply_gann_block_state(self) -> None:
        enabled = bool(self.layer_toggle_vars["enable_gann_layer"].get())
        self.gann_enabled_var.set(enabled)
        if hasattr(self, "gann_settings_card"):
            if enabled:
                self.gann_settings_card.grid()
            else:
                self.gann_settings_card.grid_remove()
        for widget in (self.gann_mode_combo, self.gann_modules_entry, self.gann_weight_entry):
            if enabled:
                widget.state(["!disabled"])
            else:
                widget.state(["disabled"])
        if hasattr(self, "gann_test_button"):
            if enabled:
                self.gann_test_button.grid()
                self.gann_test_button.state(["!disabled"])
            else:
                self.gann_test_button.state(["disabled"])
                self.gann_test_button.grid_remove()
        if hasattr(self, "gann_hint_label"):
            if enabled:
                self.gann_hint_label.configure(text="Layer status: ON in Layers")
            else:
                self.gann_hint_label.configure(text="Layer status: OFF in Layers")

    def _refresh_layer_summary(self) -> None:
        active_layers = self.config.layer_toggles.active_layers()
        feature_count = len(self._active_feature_columns())
        mode = "modular" if self.config.layer_toggles.enable_feature_pipeline else "legacy"
        active_layers_preview = ", ".join(active_layers[:4])
        if len(active_layers) > 4:
            active_layers_preview = f"{active_layers_preview}, +{len(active_layers) - 4}"
        if not active_layers_preview:
            active_layers_preview = "none"
        timeframe_preview = ", ".join(self.config.sequence_timeframes[:4])
        if len(self.config.sequence_timeframes) > 4:
            timeframe_preview = f"{timeframe_preview}, +{len(self.config.sequence_timeframes) - 4}"
        deep_arch_preview = ", ".join(self.config.active_deep_sequence_architectures())
        stack_backend = "xgboost" if self.config.layer_toggles.enable_xgboost_stacker else "mean_stack"
        training_device = self.config.sequence_device or self.config.training_device
        summary = (
            f"Family: {self.config.stack_family}\n"
            f"Mode: {mode}\n"
            f"Features: {feature_count}\n"
            f"Layers: {active_layers_preview}\n"
            f"Backend: {self.config.sequence_backend}\n"
            f"Deep arch: {deep_arch_preview}\n"
            f"Deep stacker: {stack_backend}\n"
            f"Advanced router: {self.config.next_gen_router_mode} | strict risk: {'on' if self.config.next_gen_use_strict_risk_layer else 'off'}\n"
            f"Foundation mode: {self.config.normalized_next_gen_foundation_mode()} | sources: {', '.join(self.config.next_gen_foundation_sources) if self.config.next_gen_foundation_sources else 'disabled'}\n"
            f"WSL Mamba-2: {'on' if bool(getattr(self.config, 'wsl_mamba2_bridge_enabled', False)) else 'off'} | blend {float(getattr(self.config, 'wsl_mamba2_blend_weight', 0.0) or 0.0):.2f}\n"
            f"Linux Mamba-3: {'on' if bool(getattr(self.config, 'linux_mamba3_bridge_enabled', False)) else 'off'} | blend {float(getattr(self.config, 'mamba3_blend_weight', 0.30) or 0.30):.2f}\n"
            f"Train device: {training_device} | AMP: {'on' if self.config.sequence_use_amp else 'off'}\n"
            f"Deep TFs: {timeframe_preview}\n"
            f"Blend: seq {self.config.sequence_blend_weight:.2f} | ens {self.config.ensemble_blend_weight:.2f} | rl {self.config.finrl_blend_weight:.2f}"
        )
        self.layer_summary_var.set(summary)

    def _current_ai_layer_status_lines(self, timeframe: str) -> str:
        symbols = self._selected_symbols()
        if len(symbols) != 1:
            return "AI layer artifacts: select exactly one symbol to inspect readiness"

        symbol = symbols[0]
        try:
            status = self.app.get_symbol_model_status(symbol, timeframe, self.config.stack_family)
        except Exception:
            return "AI layer artifacts: status unavailable"

        artifact_exists = dict(status.get("artifact_exists", {}) or {})
        regime_ready = "YES" if bool(artifact_exists.get("regime_ml")) else "NO"
        ai_exit_ready = "YES" if bool(artifact_exists.get("ai_exit")) else "NO"
        unsupervised_ready = "YES" if bool(artifact_exists.get("unsupervised_regime")) else "NO"
        rl_risk_ready = "YES" if bool(artifact_exists.get("rl_risk")) else "NO"
        summary_status = str(status.get("summary_status", "missing") or "missing").strip() or "missing"
        runtime_status = dict(status.get("external_foundation_runtime_status", {}) or {})
        runtime_key = str(status.get("external_foundation_runtime", "disabled") or "disabled").strip().lower()
        runtime_line = (
            f"External lab runtime: {runtime_key} | status={runtime_status.get('status', 'disabled')} | "
            f"integration={runtime_status.get('integration_mode', 'off')}"
            if runtime_key != "disabled"
            else "External lab runtime: disabled"
        )
        lines = [
            f"AI layer artifacts: Regime ML {regime_ready} | AI Exit {ai_exit_ready} | Unsupervised Regime {unsupervised_ready} | RL Risk {rl_risk_ready}",
            runtime_line,
            f"Dedicated stack status: {summary_status} for {symbol} {timeframe} [{self.config.stack_family}]",
        ]
        return "\n".join(lines)
