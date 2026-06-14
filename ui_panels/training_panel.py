from __future__ import annotations

from typing import Any
import tkinter as tk
from tkinter import ttk

from stack_aliases import STACK_FAMILY_CHOICES


TRAINING_QUALITY_PRESETS = ("fast", "standard", "full_quality", "top_replay")


class TrainingPanel:
    """Builds the Training Workspace tab."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def build(self, parent: ttk.Frame) -> None:
        self = self.app
        container = self._build_scrollable_panel(parent)
        for column in range(2):
            container.grid_columnconfigure(column, weight=1)

        ttk.Label(container, text="Training Workspace", style="Heading.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(
            container,
            text="Dedicated per-symbol model training. Each symbol/timeframe keeps its own CatBoost, tree ensemble, sequence and director artifacts.",
            style="SubHeading.TLabel",
            wraplength=980,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 12))

        quick_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        quick_card.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        for column in range(8):
            quick_card.grid_columnconfigure(column, weight=1)
        ttk.Label(quick_card, text="Training Quick Setup", style="SubHeading.TLabel").grid(row=0, column=0, columnspan=8, sticky="w")
        self._build_date_field(
            quick_card,
            row=1,
            label="Train start",
            target_var=self.training_start_date_var,
            picker_title="Pick training start date",
            label_column=0,
            field_column=1,
            field_columnspan=2,
            pady=(8, 6),
            frame_style="Card.TFrame",
            help_key="train_start",
        )
        self._build_date_field(
            quick_card,
            row=1,
            label="Train end",
            target_var=self.training_end_date_var,
            picker_title="Pick training end date",
            label_column=3,
            field_column=4,
            field_columnspan=2,
            pady=(8, 6),
            frame_style="Card.TFrame",
            help_key="train_end",
        )
        self._build_training_setup_label(quick_card, text="Stack family", help_key="stack_family", row=2, column=0)
        ttk.Combobox(quick_card, textvariable=self.stack_family_var, values=list(STACK_FAMILY_CHOICES), state="readonly").grid(row=2, column=1, columnspan=2, sticky="ew", pady=(0, 6), padx=(0, 8))
        self._build_training_setup_label(quick_card, text="Device", help_key="device", row=2, column=3)
        ttk.Combobox(quick_card, textvariable=self.training_device_var, values=["auto", "cpu", "cuda"], state="readonly").grid(row=2, column=4, sticky="ew", pady=(0, 6), padx=(0, 8))
        self._build_training_setup_label(quick_card, text="Foundation", help_key="foundation_mode", row=2, column=5)
        ttk.Combobox(
            quick_card,
            textvariable=self.next_gen_foundation_mode_var,
            values=["all", "timesfm_only", "chronos_only", "chronos2_only", "moirai_only", "timesfm_chronos", "timesfm_chronos2", "timesfm_moirai", "chronos_moirai", "chronos2_moirai", "disabled"],
            state="readonly",
        ).grid(row=2, column=6, columnspan=2, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(quick_card, text="Quality", help_key="quality_preset", row=3, column=0)
        ttk.Combobox(
            quick_card,
            textvariable=self.training_quality_preset_var,
            values=list(TRAINING_QUALITY_PRESETS),
            state="readonly",
        ).grid(row=3, column=1, columnspan=2, sticky="ew", pady=(0, 6), padx=(0, 8))
        self._build_training_setup_label(quick_card, text="Epochs", help_key="epochs", row=3, column=3)
        ttk.Entry(quick_card, textvariable=self.training_epochs_var, width=8).grid(row=3, column=4, sticky="ew", pady=(0, 6), padx=(0, 8))
        self._build_training_setup_label(quick_card, text="Batch", help_key="batch", row=3, column=5)
        ttk.Entry(quick_card, textvariable=self.training_batch_var, width=8).grid(row=3, column=6, sticky="ew", pady=(0, 6), padx=(0, 8))
        toggles = ttk.Frame(quick_card, style="CardInner.TFrame")
        toggles.grid(row=3, column=7, sticky="w", pady=(0, 6))
        ttk.Checkbutton(toggles, text="AMP", variable=self.training_amp_var).pack(side="left", padx=(0, 8))
        ttk.Checkbutton(toggles, text="Clean", variable=self.clean_retrain_var).pack(side="left", padx=(0, 8))
        ttk.Checkbutton(toggles, text="Strict gate", variable=self.next_gen_strict_risk_var).pack(side="left")
        quick_actions = ttk.Frame(quick_card, style="CardInner.TFrame")
        quick_actions.grid(row=4, column=0, columnspan=8, sticky="ew", pady=(6, 0))
        for column in range(6):
            quick_actions.grid_columnconfigure(column, weight=1)
        ttk.Button(quick_actions, text=self._with_icon("◬", "Train dedicated stack"), style="Accent.TButton", command=self._train_model_stack).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(quick_actions, text=self._with_icon("▣", "Open training monitor"), style="Neutral.TButton", command=self._open_training_monitor_window).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(quick_actions, text=self._with_icon("↻", "Refresh Training"), style="Quiet.TButton", command=self._manual_refresh_training_workspace).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(quick_actions, text=self._with_icon("✓", "Save training settings"), style="Quiet.TButton", command=self._save_training_settings).grid(row=0, column=3, sticky="ew", padx=(0, 8))
        ttk.Button(quick_actions, text=self._with_icon("◇", "Repair failed components"), style="Neutral.TButton", command=self._repair_failed_components).grid(row=0, column=4, sticky="ew", padx=(0, 8))
        ttk.Button(quick_actions, text=self._with_icon("▶", "Queue + run resume"), style="Accent.TButton", command=self._queue_and_run_resume_training_job).grid(row=0, column=5, sticky="ew")
        ttk.Label(quick_card, textvariable=self.training_status_var, style="Body.TLabel", wraplength=980, justify="left").grid(row=5, column=0, columnspan=8, sticky="w", pady=(8, 0))

        trained_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        trained_card.grid(row=5, column=0, columnspan=2, sticky="nsew", pady=(0, 10))
        trained_card.grid_columnconfigure(0, weight=1)
        trained_card.grid_rowconfigure(2, weight=1)
        trained_card.grid_rowconfigure(4, weight=1)
        ttk.Label(trained_card, text="Trained Models", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            trained_card,
            text="Select an already trained model stack and apply its symbol, timeframe, family, scenario and saved stack settings to the main controls.",
            style="CardTitle.TLabel",
            wraplength=980,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(6, 8))
        top_models_card = ttk.Frame(trained_card, style="AltCard.TFrame", padding=10)
        top_models_card.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        top_models_card.grid_columnconfigure(0, weight=1)
        top_models_card.grid_rowconfigure(2, weight=1)
        top_models_header = ttk.Frame(top_models_card, style="AltCardInner.TFrame")
        top_models_header.grid(row=0, column=0, sticky="ew")
        top_models_header.grid_columnconfigure(0, weight=1)
        ttk.Label(top_models_header, text="AI Top 10 Trained Models", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(top_models_header, text="Refresh AI Top 10", style="Quiet.TButton", command=lambda: self._refresh_top_models_panel(force=True)).grid(row=0, column=1, sticky="e")
        ttk.Label(
            top_models_card,
            textvariable=self.top_models_summary_var,
            style="AltMuted.TLabel",
            wraplength=980,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(6, 8))
        self.top_models_tree = self._build_tree(
            top_models_card,
            ["rank", "ai_score", "model", "scenario", "symbol", "tf", "best_pnl", "net_pnl", "monthly", "win", "pf", "dd", "trades", "risk", "verdict"],
            {
                "rank": 58,
                "ai_score": 78,
                "model": 220,
                "scenario": 170,
                "symbol": 90,
                "tf": 60,
                "best_pnl": 95,
                "net_pnl": 95,
                "monthly": 95,
                "win": 75,
                "pf": 70,
                "dd": 75,
                "trades": 72,
                "risk": 72,
                "verdict": 330,
            },
            use_grid=True,
            grid_row=2,
        )
        self.top_models_tree.configure(height=10)
        self.top_models_tree.tag_configure("top_model", foreground="#0B1F3A")
        self.top_models_tree.tag_configure("current_model", background="#DDF7E8", foreground="#0B6848")
        self._configure_top_models_tree_sorting()
        self.top_models_tree.bind("<<TreeviewSelect>>", self._on_top_model_tree_select)
        self.top_models_tree.bind("<Double-1>", lambda _event: self._use_selected_top_model())
        top_model_actions = ttk.Frame(top_models_card, style="AltCardInner.TFrame", padding=(8, 6))
        top_model_actions.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        for column in range(3):
            top_model_actions.grid_columnconfigure(column, weight=1)
        ttk.Button(top_model_actions, text="Use selected Top model", style="Accent.TButton", command=self._use_selected_top_model).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(top_model_actions, text="Show selected Top explanation", style="Neutral.TButton", command=self._show_selected_top_model_details).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Label(top_model_actions, textvariable=self.top_models_status_var, style="AltMuted.TLabel", wraplength=560, justify="left").grid(row=0, column=2, sticky="ew", padx=(8, 0))
        trained_tree_host = ttk.Frame(trained_card, style="Card.TFrame")
        trained_tree_host.grid(row=4, column=0, sticky="nsew")
        trained_tree_host.grid_columnconfigure(0, weight=1)
        trained_tree_host.grid_rowconfigure(0, weight=1)
        self.trained_models_tree = self._build_tree(
            trained_tree_host,
            ["kind", "model_id", "family", "symbol", "tf", "status", "scenario", "foundation", "trained", "period"],
            {"kind": 82, "model_id": 82, "family": 120, "symbol": 110, "tf": 70, "status": 130, "scenario": 135, "foundation": 130, "trained": 150, "period": 230},
        )
        self.trained_models_tree.tag_configure("active_model", foreground="#0B1F3A")
        self.trained_models_tree.tag_configure("current_model", background="#DDF7E8", foreground="#0B6848")
        self.trained_models_tree.tag_configure("archived_model", foreground="#50637A")
        self._configure_trained_models_tree_sorting()
        self.trained_models_tree.bind("<<TreeviewSelect>>", self._on_trained_model_tree_select)
        self.trained_models_tree.bind("<Double-1>", lambda _event: self._use_selected_trained_model())
        trained_actions = ttk.Frame(trained_card, style="CardInner.TFrame")
        trained_actions.grid(row=5, column=0, sticky="ew", pady=(10, 0))
        for column in range(3):
            trained_actions.grid_columnconfigure(column, weight=1)
        ttk.Button(
            trained_actions,
            text="Refresh trained models",
            style="Neutral.TButton",
            command=lambda: self._refresh_trained_models_catalog(force=True),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(trained_actions, text="Use selected model", style="Accent.TButton", command=self._use_selected_trained_model).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(trained_actions, text="Export selected model", style="Quiet.TButton", command=self._export_selected_trained_model_bundle).grid(row=0, column=2, sticky="ew")
        ttk.Button(trained_actions, text="Import model bundle", style="Neutral.TButton", command=self._import_model_bundle).grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(8, 0))
        ttk.Button(trained_actions, text="Open selected report", style="Quiet.TButton", command=self._open_selected_trained_model_report).grid(row=1, column=1, sticky="ew", padx=(0, 8), pady=(8, 0))
        ttk.Button(trained_actions, text="Open selected status", style="Quiet.TButton", command=self._open_selected_trained_model_status).grid(row=1, column=2, sticky="ew", pady=(8, 0))
        ttk.Button(trained_actions, text="Show full details", style="Neutral.TButton", command=self._show_selected_trained_model_details).grid(row=2, column=0, sticky="ew", padx=(0, 8), pady=(8, 0))
        ttk.Button(trained_actions, text="Delete selected version", style="Danger.TButton", command=self._delete_selected_model_version).grid(row=2, column=1, sticky="ew", padx=(0, 8), pady=(8, 0))
        ttk.Button(
            trained_actions,
            text=self._with_icon("↻", "Resume / repair selected"),
            style="Neutral.TButton",
            command=self._resume_or_repair_selected_trained_model,
        ).grid(row=2, column=2, sticky="ew", pady=(8, 0))
        details_frame = ttk.Frame(trained_card, style="AltCard.TFrame", padding=8)
        details_frame.grid(row=6, column=0, sticky="nsew", pady=(10, 0))
        details_frame.grid_columnconfigure(0, weight=1)
        details_frame.grid_rowconfigure(1, weight=1)
        ttk.Label(details_frame, text="Selected Model Details", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        self.trained_model_details_text = tk.Text(
            details_frame,
            height=9,
            wrap="word",
            bg="#ffffff",
            fg="#0b1f3a",
            relief="flat",
            padx=10,
            pady=8,
        )
        self.trained_model_details_text.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        self.trained_model_details_text.configure(state="disabled")
        ttk.Label(trained_card, textvariable=self.trained_models_status_var, style="Body.TLabel", wraplength=980, justify="left").grid(row=7, column=0, sticky="w", pady=(10, 0))
        ttk.Label(trained_card, textvariable=self.trained_model_selection_var, style="CardTitle.TLabel", wraplength=980, justify="left").grid(row=8, column=0, sticky="w", pady=(4, 0))

        setup_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        setup_card.grid(row=3, column=0, sticky="nsew", padx=(0, 10), pady=(0, 10))
        setup_card.grid_columnconfigure(0, weight=0)
        setup_card.grid_columnconfigure(1, weight=1, minsize=240)
        setup_card.grid_columnconfigure(2, weight=0, minsize=78)
        setup_card.grid_columnconfigure(3, weight=0, minsize=78)
        ttk.Label(setup_card, text="Setup", style="SubHeading.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        self._build_date_field(
            setup_card,
            row=1,
            label="Train start",
            target_var=self.training_start_date_var,
            picker_title="Pick training start date",
            label_column=0,
            field_column=1,
            field_columnspan=3,
            pady=(8, 6),
            frame_style="Card.TFrame",
            help_key="train_start",
        )
        ttk.Label(setup_card, text="Format: YYYY-MM-DD", style="CardTitle.TLabel").grid(row=2, column=1, columnspan=3, sticky="w", pady=(0, 6))
        self._build_date_field(
            setup_card,
            row=3,
            label="Train end",
            target_var=self.training_end_date_var,
            picker_title="Pick training end date",
            label_column=0,
            field_column=1,
            field_columnspan=3,
            pady=(0, 6),
            frame_style="Card.TFrame",
            help_key="train_end",
        )
        self._build_training_setup_label(setup_card, text="Stack family", help_key="stack_family", row=4, column=0)
        ttk.Combobox(setup_card, textvariable=self.stack_family_var, values=list(STACK_FAMILY_CHOICES), state="readonly").grid(row=4, column=1, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Device", help_key="device", row=4, column=2, padx=(12, 0))
        ttk.Combobox(setup_card, textvariable=self.training_device_var, values=["auto", "cpu", "cuda"], state="readonly").grid(row=4, column=3, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Advanced router", help_key="advanced_router", row=5, column=0)
        ttk.Combobox(
            setup_card,
            textvariable=self.next_gen_router_var,
            values=["heuristic", "trend_strength", "volatility_balance", "disabled"],
            state="readonly",
        ).grid(row=5, column=1, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Foundation mode", help_key="foundation_mode", row=5, column=2, padx=(12, 0))
        ttk.Combobox(
            setup_card,
            textvariable=self.next_gen_foundation_mode_var,
            values=["all", "timesfm_only", "chronos_only", "chronos2_only", "moirai_only", "timesfm_chronos", "timesfm_chronos2", "timesfm_moirai", "chronos_moirai", "chronos2_moirai", "disabled"],
            state="readonly",
        ).grid(row=5, column=3, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="External runtime", help_key="external_runtime", row=6, column=0)
        ttk.Combobox(
            setup_card,
            textvariable=self.experimental_foundation_runtime_var,
            values=self.experimental_foundation_runtime_choices,
            state="readonly",
        ).grid(row=6, column=1, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Foundation windows", help_key="foundation_windows", row=6, column=2, padx=(12, 0))
        ttk.Entry(setup_card, textvariable=self.foundation_max_windows_var, width=10).grid(row=6, column=3, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Quality preset", help_key="quality_preset", row=7, column=0)
        ttk.Combobox(
            setup_card,
            textvariable=self.training_quality_preset_var,
            values=list(TRAINING_QUALITY_PRESETS),
            state="readonly",
        ).grid(row=7, column=1, columnspan=3, sticky="ew", pady=(0, 6))
        clean_retrain_row = ttk.Frame(setup_card, style="CardInner.TFrame")
        clean_retrain_row.grid(row=8, column=0, columnspan=4, sticky="w", pady=(2, 6))
        ttk.Checkbutton(clean_retrain_row, text="Clean retrain", variable=self.clean_retrain_var).pack(side="left")
        ttk.Label(clean_retrain_row, text="?", style="Body.TLabel", cursor="hand2").pack(side="left", padx=(4, 0))
        clean_retrain_row.winfo_children()[-1].bind("<Button-1>", lambda _event: self._show_training_setup_help("clean_retrain"))
        strict_gate_row = ttk.Frame(setup_card, style="CardInner.TFrame")
        strict_gate_row.grid(row=13, column=2, columnspan=2, sticky="w", pady=(4, 0), padx=(12, 0))
        ttk.Checkbutton(strict_gate_row, text="Strict risk gate", variable=self.next_gen_strict_risk_var).pack(side="left")
        ttk.Label(strict_gate_row, text="?", style="Body.TLabel", cursor="hand2").pack(side="left", padx=(4, 0))
        strict_gate_row.winfo_children()[-1].bind("<Button-1>", lambda _event: self._show_training_setup_help("strict_risk_gate"))
        self._build_training_setup_label(setup_card, text="Epochs", help_key="epochs", row=9, column=0)
        ttk.Entry(setup_card, textvariable=self.training_epochs_var, width=10).grid(row=9, column=1, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Batch", help_key="batch", row=9, column=2, padx=(12, 0))
        ttk.Entry(setup_card, textvariable=self.training_batch_var, width=10).grid(row=9, column=3, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="GPU batch", help_key="gpu_batch", row=10, column=0)
        ttk.Entry(setup_card, textvariable=self.training_gpu_batch_var, width=10).grid(row=10, column=1, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="CPU batch", help_key="cpu_batch", row=10, column=2, padx=(12, 0))
        ttk.Entry(setup_card, textvariable=self.training_cpu_batch_var, width=10).grid(row=10, column=3, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Seq length", help_key="sequence_length", row=11, column=0)
        ttk.Entry(setup_card, textvariable=self.training_sequence_length_var, width=10).grid(row=11, column=1, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Min samples", help_key="min_samples", row=11, column=2, padx=(12, 0))
        ttk.Entry(setup_card, textvariable=self.training_min_samples_var, width=10).grid(row=11, column=3, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Hidden size", help_key="hidden_size", row=12, column=0)
        ttk.Entry(setup_card, textvariable=self.training_hidden_size_var, width=10).grid(row=12, column=1, sticky="ew", pady=(0, 6))
        self._build_training_setup_label(setup_card, text="Deep TFs", help_key="deep_tfs", row=12, column=2, padx=(12, 0))
        ttk.Entry(setup_card, textvariable=self.training_timeframes_var).grid(row=12, column=3, sticky="ew", pady=(0, 6))
        amp_row = ttk.Frame(setup_card, style="CardInner.TFrame")
        amp_row.grid(row=13, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Checkbutton(amp_row, text="Use AMP", variable=self.training_amp_var).pack(side="left")
        ttk.Label(amp_row, text="?", style="Body.TLabel", cursor="hand2").pack(side="left", padx=(4, 0))
        amp_row.winfo_children()[-1].bind("<Button-1>", lambda _event: self._show_training_setup_help("amp"))
        setup_guide = ttk.Frame(setup_card, style="AltCard.TFrame", padding=10)
        setup_guide.grid(row=14, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        setup_guide.grid_columnconfigure(0, weight=1)
        ttk.Label(setup_guide, text="Training Setup Guide", style="AltCardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            setup_guide,
            text=(
                "Порядок роботи: 1) вибери Scenario у Layers, 2) перевір Stack family, 3) вибери Foundation mode, "
                "4) залиш Device=auto, якщо не тестуєш CPU/GPU вручну, 5) після кожної зміни foundation/router/layers тренуй нову model version "
                "і порівнюй її в Backtest на однакових датах. Натискай на назви з `?`, щоб побачити коротке пояснення."
            ),
            style="AltMuted.TLabel",
            wraplength=920,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))
        rl_setup = ttk.Frame(setup_card, style="AltCard.TFrame", padding=10)
        rl_setup.grid(row=15, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        for column in range(4):
            rl_setup.grid_columnconfigure(column, weight=1)
        ttk.Label(rl_setup, text="RL Self-Learning Lab", style="AltCardTitle.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(rl_setup, text="RL Risk algo", style="AltMuted.TLabel").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Combobox(rl_setup, textvariable=self.rl_risk_algorithm_var, values=["ppo", "sac", "td3", "dreamerv3"], state="readonly").grid(row=2, column=0, sticky="ew", padx=(0, 8))
        ttk.Label(rl_setup, text="RL Risk runtime", style="AltMuted.TLabel").grid(row=1, column=1, sticky="w", pady=(8, 0))
        ttk.Combobox(rl_setup, textvariable=self.rl_risk_runtime_var, values=["stable_baselines3", "ray_rllib"], state="readonly").grid(row=2, column=1, sticky="ew", padx=(0, 8))
        ttk.Label(rl_setup, text="FinRL algo", style="AltMuted.TLabel").grid(row=1, column=2, sticky="w", pady=(8, 0))
        ttk.Combobox(rl_setup, textvariable=self.finrl_algorithm_var, values=["ppo", "sac", "td3", "dreamerv3"], state="readonly").grid(row=2, column=2, sticky="ew", padx=(0, 8))
        ttk.Label(rl_setup, text="FinRL runtime", style="AltMuted.TLabel").grid(row=1, column=3, sticky="w", pady=(8, 0))
        ttk.Combobox(rl_setup, textvariable=self.finrl_runtime_var, values=["stable_baselines3", "ray_rllib"], state="readonly").grid(row=2, column=3, sticky="ew")
        ttk.Label(
            rl_setup,
            text="PPO/SAC/TD3 реально тренуються через Stable-Baselines3. DreamerV3/Ray RLlib позначені як experimental і зараз безпечно fallback-яться, щоб не ламати desktop live.",
            style="AltMuted.TLabel",
            wraplength=920,
            justify="left",
        ).grid(row=3, column=0, columnspan=4, sticky="w", pady=(8, 0))
        regime_setup = ttk.Frame(setup_card, style="AltCard.TFrame", padding=10)
        regime_setup.grid(row=16, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        for column in range(4):
            regime_setup.grid_columnconfigure(column, weight=1)
        ttk.Label(regime_setup, text="Regime Detection AI", style="AltCardTitle.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(regime_setup, text="Detection method", style="AltMuted.TLabel").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Combobox(
            regime_setup,
            textvariable=self.regime_detection_method_var,
            values=["gmm", "bayesian_switching", "kmeans", "clustering", "hmm", "hdbscan"],
            state="readonly",
        ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=(0, 8))
        ttk.Label(regime_setup, text="States", style="AltMuted.TLabel").grid(row=1, column=2, sticky="w", pady=(8, 0))
        ttk.Entry(regime_setup, textvariable=self.regime_detection_states_var, width=10).grid(row=2, column=2, sticky="ew", padx=(0, 8))
        ttk.Label(regime_setup, text="Labels: trend, mean reversion, volatility expansion, accumulation, manipulation, news regime.", style="AltMuted.TLabel", wraplength=920, justify="left").grid(row=3, column=0, columnspan=4, sticky="w", pady=(8, 0))

        model_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        model_card.grid(row=3, column=1, sticky="nsew", pady=(0, 10))
        model_card.grid_columnconfigure(0, weight=1)
        ttk.Label(model_card, text="Selected Stack", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        selected_stack_items = (
            ("enable_xlstm_layer", "xLSTM"),
            ("enable_tcn_layer", "TCN"),
            ("enable_patchtst_layer", "PatchTST"),
            ("enable_tft_layer", "TFT"),
            ("enable_timesnet_layer", "TimesNet"),
            ("enable_orderflow_tick_ai_layer", "Order Flow AI"),
            ("enable_ai_scalper_layer", "AI Scalper"),
            ("enable_portfolio_optimization_layer", "Portfolio Optimizer"),
            ("enable_gru_layer", "GRU"),
            ("enable_mamba_layer", "Mamba"),
            ("enable_xgboost_stacker", "XGBoost Director"),
            ("enable_ensemble_layer", "Tree Ensemble"),
            ("enable_model_registry", "Model Registry"),
        )
        for idx, (key, title) in enumerate(selected_stack_items, start=1):
            ttk.Checkbutton(model_card, text=title, variable=self.layer_toggle_vars[key], command=self._on_layer_toggle_change).grid(row=idx, column=0, sticky="w", pady=(0, 4))
        summary_row = len(selected_stack_items) + 1
        ttk.Label(model_card, textvariable=self.training_summary_var, style="Body.TLabel", wraplength=440, justify="left").grid(row=summary_row, column=0, sticky="w", pady=(8, 0))
        ttk.Label(model_card, text="Trained Model", style="SubHeading.TLabel").grid(row=summary_row + 1, column=0, sticky="w", pady=(14, 0))
        badge_row = ttk.Frame(model_card, style="CardInner.TFrame")
        badge_row.grid(row=summary_row + 2, column=0, sticky="ew", pady=(8, 0))
        badge_row.grid_columnconfigure(0, weight=1)
        badge_row.grid_columnconfigure(1, weight=1)
        self._build_card(badge_row, 0, "Active Family", self.training_model_badge_primary_var)
        self._build_card(badge_row, 1, "Model State", self.training_model_badge_secondary_var)

        action_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        action_card.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        for column in range(4):
            action_card.grid_columnconfigure(column, weight=1)
        ttk.Label(action_card, text="Training Controls", style="SubHeading.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Button(action_card, text=self._with_icon("◬", "Train dedicated stack"), style="Accent.TButton", command=self._train_model_stack).grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(10, 0))
        ttk.Button(action_card, text=self._with_icon("↻", "Refresh Training"), style="Quiet.TButton", command=self._manual_refresh_training_workspace).grid(row=1, column=1, sticky="ew", padx=(0, 8), pady=(10, 0))
        ttk.Button(action_card, text=self._with_icon("↗", "Open last report"), style="Quiet.TButton", command=lambda: self._open_local_path(self.training_last_report_var.get())).grid(row=1, column=2, sticky="ew", padx=(0, 8), pady=(10, 0))
        ttk.Button(action_card, text=self._with_icon("↗", "Open status file"), style="Quiet.TButton", command=lambda: self._open_local_path(self.training_last_status_file_var.get())).grid(row=1, column=3, sticky="ew", pady=(10, 0))
        ttk.Button(action_card, text=self._with_icon("▣", "Open training monitor"), style="Neutral.TButton", command=self._open_training_monitor_window).grid(row=2, column=0, sticky="ew", padx=(0, 8), pady=(8, 0))
        ttk.Button(action_card, text=self._with_icon("◇", "Repair failed components"), style="Neutral.TButton", command=self._repair_failed_components).grid(row=2, column=1, sticky="ew", padx=(0, 8), pady=(8, 0))
        ttk.Button(action_card, text=self._with_icon("＋", "Queue resume manifest"), style="Neutral.TButton", command=self._queue_resume_training_job).grid(row=2, column=2, sticky="ew", padx=(0, 8), pady=(8, 0))
        ttk.Button(action_card, text=self._with_icon("✓", "Save training settings"), style="Quiet.TButton", command=self._save_training_settings).grid(row=2, column=3, sticky="ew", pady=(8, 0))
        ttk.Button(action_card, text=self._with_icon("▶", "Queue + run resume"), style="Accent.TButton", command=self._queue_and_run_resume_training_job).grid(row=3, column=0, columnspan=2, sticky="ew", padx=(0, 8), pady=(8, 0))
        ttk.Label(action_card, textvariable=self.training_status_var, style="Body.TLabel", wraplength=980, justify="left").grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))
        self.training_progress_bar = ttk.Progressbar(action_card, orient="horizontal", mode="determinate", maximum=100, value=0)
        self.training_progress_bar.grid(row=5, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        ttk.Label(action_card, textvariable=self.training_progress_var, style="Body.TLabel").grid(row=6, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Label(action_card, textvariable=self.training_last_report_var, style="CardTitle.TLabel", wraplength=980, justify="left").grid(row=7, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Label(action_card, textvariable=self.training_last_status_file_var, style="CardTitle.TLabel", wraplength=980, justify="left").grid(row=8, column=0, columnspan=4, sticky="w", pady=(4, 0))

        history_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        history_card.grid(row=6, column=0, sticky="nsew", padx=(0, 10))
        history_card.grid_columnconfigure(0, weight=1)
        history_card.grid_rowconfigure(1, weight=1)
        ttk.Label(history_card, text="Training History", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        history_host = ttk.Frame(history_card, style="Card.TFrame")
        history_host.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.training_tree = self._build_tree(
            history_host,
            ["run", "time", "symbol", "tf", "status", "device", "models", "epochs", "batch", "report"],
            {"run": 55, "time": 150, "symbol": 110, "tf": 80, "status": 90, "device": 90, "models": 210, "epochs": 70, "batch": 70, "report": 300},
        )

        log_card = ttk.Frame(container, style="Card.TFrame", padding=12)
        log_card.grid(row=6, column=1, sticky="nsew")
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)
        header_row = ttk.Frame(log_card, style="CardInner.TFrame")
        header_row.grid(row=0, column=0, sticky="ew")
        header_row.grid_columnconfigure(0, weight=1)
        ttk.Label(header_row, text="Training Log", style="SubHeading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(
            header_row,
            text=self._with_icon("⧉", "Copy training log"),
            style="Neutral.TButton",
            command=lambda: self._copy_text_widget(self.training_log_text, all_text=True, label="training log"),
        ).grid(row=0, column=1, sticky="e")
        log_host = ttk.Frame(log_card, style="Card.TFrame")
        log_host.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.training_log_text = tk.Text(
            log_host,
            wrap="word",
            bg="#fffdf9",
            fg="#203040",
            relief="flat",
            font=("Consolas", 10),
            padx=12,
            pady=12,
            height=18,
        )
        train_log_scroll = ttk.Scrollbar(log_host, orient="vertical", command=self.training_log_text.yview)
        self.training_log_text.configure(yscrollcommand=train_log_scroll.set)
        self.training_log_text.pack(side="left", fill="both", expand=True)
        train_log_scroll.pack(side="right", fill="y")
        self._bind_text_actions(self.training_log_text, "training log")

