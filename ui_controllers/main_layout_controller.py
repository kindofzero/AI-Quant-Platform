from __future__ import annotations

import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ui_table_schemas import BACKTEST_COLUMN_WIDTHS, BACKTEST_COLUMNS


class MainLayoutController:
    def __init__(self, app: object) -> None:
        self._app = app

    def __getattr__(self, name: str):
        return getattr(self._app, name)

    def __setattr__(self, name: str, value: object) -> None:
        if name == "_app":
            object.__setattr__(self, name, value)
        else:
            setattr(self._app, name, value)

    def _build_layout(self) -> None:
        from ui import CircularProgressIndicator

        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        self.root_split = ttk.Panedwindow(self.root, orient="horizontal")
        self.root_split.grid(row=0, column=0, sticky="nsew")
        self._build_heavy_loader_overlay()

        sidebar_host = ttk.Frame(self.root_split, style="Panel.TFrame", padding=(0, 0, 0, 0), width=430)
        sidebar_host.grid_columnconfigure(0, weight=1)
        sidebar_host.grid_rowconfigure(0, weight=1)
        self.root_split.add(sidebar_host, weight=0)
        self.sidebar_host = sidebar_host

        main = ttk.Frame(self.root_split, style="Root.TFrame", padding=(18, 18, 18, 18))
        self.root_split.add(main, weight=1)
        self.main_host = main

        sidebar_scroll = self._build_scrollable_panel(sidebar_host, canvas_bg="#f7f2ea", inner_style="Panel.TFrame")
        sidebar_scroll.grid_columnconfigure(0, weight=1)
        sidebar = ttk.Frame(sidebar_scroll, style="Panel.TFrame", padding=20)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(2, weight=1)

        sidebar_brand = ttk.Frame(sidebar, style="Panel.TFrame")
        sidebar_brand.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        sidebar_brand.grid_columnconfigure(1, weight=1)
        self._build_logo_mark(sidebar_brand, size=72, bg="#f7f9fc").grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 16))
        ttk.Label(sidebar_brand, text="AI Quant Platform", style="Heading.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Label(sidebar_brand, text="Multi-model trading intelligence", style="SubHeading.TLabel").grid(row=1, column=1, sticky="w", pady=(2, 0))

        ttk.Label(sidebar, text="Symbol filter", style="Body.TLabel").grid(row=2, column=0, sticky="w")
        search_entry = ttk.Entry(sidebar, textvariable=self.search_var)
        search_entry.grid(row=3, column=0, sticky="ew", pady=(6, 8))
        ttk.Button(sidebar, text=self._with_icon("◌", "Load symbols"), style="Neutral.TButton", command=self._load_symbols).grid(row=4, column=0, sticky="ew")

        ttk.Label(sidebar, text="Market Watch", style="Body.TLabel").grid(row=5, column=0, sticky="w", pady=(18, 6))
        symbol_frame = ttk.Frame(sidebar, style="Panel.TFrame")
        symbol_frame.grid(row=6, column=0, sticky="nsew")
        sidebar.grid_rowconfigure(6, weight=1, minsize=260)
        self.symbol_tree = ttk.Treeview(
            symbol_frame,
            columns=["symbol"],
            show="tree headings",
            selectmode="extended",
            style="Symbol.Treeview",
        )
        self.symbol_tree.heading("#0", text="Category")
        self.symbol_tree.heading("symbol", text="Instrument")
        self.symbol_tree.column("#0", width=180, anchor="w")
        self.symbol_tree.column("symbol", width=150, anchor="w")
        symbol_scroll = ttk.Scrollbar(symbol_frame, orient="vertical", command=self.symbol_tree.yview)
        self.symbol_tree.configure(yscrollcommand=symbol_scroll.set)
        self.symbol_tree.grid(row=0, column=0, sticky="nsew")
        symbol_scroll.grid(row=0, column=1, sticky="ns")
        symbol_frame.grid_columnconfigure(0, weight=1)
        symbol_frame.grid_rowconfigure(0, weight=1)
        self.symbol_tree.bind("<<TreeviewSelect>>", self._on_symbol_tree_select)
        self.symbol_tree.bind("<Double-1>", self._on_symbol_tree_double_click)

        symbol_actions = ttk.Frame(sidebar, style="Card.TFrame", padding=12)
        symbol_actions.grid(row=7, column=0, sticky="ew", pady=(8, 0))
        symbol_actions.grid_columnconfigure(0, weight=1)
        symbol_actions.grid_columnconfigure(1, weight=1)
        ttk.Button(symbol_actions, text=self._with_icon("◫", "Select group"), style="Neutral.TButton", command=self._select_group).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(symbol_actions, text=self._with_icon("×", "Clear selection"), style="Neutral.TButton", command=self._clear_symbol_selection).grid(row=0, column=1, sticky="ew")
        ttk.Label(symbol_actions, textvariable=self.selected_symbols_var, style="Body.TLabel", wraplength=340, justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(symbol_actions, textvariable=self.symbol_model_status_var, style="CardTitle.TLabel", wraplength=340, justify="left").grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

        controls = ttk.Frame(sidebar, style="Card.TFrame", padding=14)
        controls.grid(row=8, column=0, sticky="ew", pady=(18, 0))
        controls.grid_columnconfigure(0, weight=0, minsize=120)
        controls.grid_columnconfigure(1, weight=1, minsize=0)
        controls.grid_columnconfigure(2, weight=0, minsize=0)
        ttk.Label(controls, text="Trade Settings", style="SubHeading.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

        ttk.Label(controls, text="Timeframe", style="Body.TLabel").grid(row=1, column=0, sticky="w", pady=(0, 8))
        ttk.Combobox(
            controls,
            textvariable=self.timeframe_var,
            values=["M1", "M2", "M3", "M4", "M5", "M6", "M10", "M12", "M15", "M20", "M30", "H1", "H2", "H3", "H4", "H6", "H8", "H12", "D1", "W1", "MN1"],
            state="readonly",
        ).grid(row=1, column=1, sticky="ew", pady=(0, 8))

        ttk.Label(controls, text="Bars", style="Body.TLabel").grid(row=2, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.bars_var).grid(row=2, column=1, columnspan=2, sticky="ew", pady=(0, 8))

        self._build_date_field(
            controls,
            row=3,
            label="Start date",
            target_var=self.start_date_var,
            picker_title="Pick start date",
            frame_style="Card.TFrame",
        )
        self._build_date_field(
            controls,
            row=4,
            label="End date",
            target_var=self.end_date_var,
            picker_title="Pick end date",
            frame_style="Card.TFrame",
        )
        ttk.Label(controls, text="Format: YYYY-MM-DD", style="CardTitle.TLabel").grid(row=5, column=1, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Label(controls, text="Initial deposit", style="Body.TLabel").grid(row=6, column=0, sticky="w", pady=(0, 8))
        deposit_row = ttk.Frame(controls, style="PanelInner.TFrame")
        deposit_row.grid(row=6, column=1, columnspan=2, sticky="ew", pady=(0, 8))
        deposit_row.grid_columnconfigure(0, weight=3)
        deposit_row.grid_columnconfigure(1, weight=0)
        deposit_row.grid_columnconfigure(2, weight=1)
        ttk.Entry(deposit_row, textvariable=self.initial_deposit_var).grid(row=0, column=0, sticky="ew")
        ttk.Label(deposit_row, text="Risk %", style="Body.TLabel").grid(row=0, column=1, sticky="w", padx=(10, 8))
        ttk.Entry(deposit_row, textvariable=self.risk_percent_var, width=8).grid(row=0, column=2, sticky="ew")

        ttk.Label(controls, text="Backtest engine", style="Body.TLabel").grid(row=7, column=0, sticky="w", pady=(0, 8))
        ttk.Combobox(
            controls,
            textvariable=self.backtest_engine_var,
            values=["custom_event", "vectorbt", "backtrader"],
            state="readonly",
        ).grid(row=7, column=1, columnspan=2, sticky="ew", pady=(0, 8))

        filters_card = ttk.LabelFrame(controls, text="Filters / Фільтри", padding=10)
        filters_card.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(4, 12))
        filters_card.grid_columnconfigure(0, weight=0, minsize=112)
        filters_card.grid_columnconfigure(1, weight=1)
        filters_card.grid_columnconfigure(2, weight=0)
        ttk.Label(
            filters_card,
            text="Фільтри вирішують, чи сирий BUY/SELL сигнал можна пропустити до реальної угоди.",
            style="CardTitle.TLabel",
            wraplength=310,
            justify="left",
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Label(filters_card, text="Confidence", style="Body.TLabel").grid(row=1, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(filters_card, textvariable=self.entry_confidence_threshold_var).grid(row=1, column=1, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(filters_card, text="ML prob threshold", style="Body.TLabel").grid(row=2, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(filters_card, textvariable=self.ml_probability_threshold_var).grid(row=2, column=1, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Checkbutton(filters_card, text="Strict risk gate", variable=self.next_gen_strict_risk_var).grid(row=3, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Checkbutton(filters_card, text="Strict Forward Mode", variable=self.strict_forward_mode_var).grid(row=4, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Checkbutton(filters_card, text="Live entry only on new bar", variable=self.live_entry_on_new_bar_var).grid(row=5, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Checkbutton(filters_card, text="Enforce live market hours", variable=self.live_market_hours_enforced_var).grid(row=6, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Checkbutton(filters_card, text="Close on flat signal", variable=self.backtest_close_on_flat_var).grid(row=7, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Checkbutton(filters_card, text="AI Exit Layer", variable=self.layer_toggle_vars["enable_ai_exit_layer"]).grid(row=8, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Combobox(
            filters_card,
            textvariable=self.ai_exit_preset_var,
            values=self._ai_exit_preset_choices(),
            state="readonly",
        ).grid(row=9, column=0, columnspan=2, sticky="ew", pady=(0, 0))
        ttk.Button(
            filters_card,
            text="Apply AI Exit",
            style="Neutral.TButton",
            command=self._apply_ai_exit_preset,
        ).grid(row=9, column=2, sticky="ew", padx=(6, 0), pady=(0, 0))

        ttk.Label(controls, text="Mamba-2 Blend", style="Body.TLabel").grid(row=9, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.wsl_mamba2_blend_weight_var).grid(row=9, column=1, sticky="ew", pady=(0, 8))
        ttk.Button(
            controls,
            text="Apply",
            style="Neutral.TButton",
            command=self._apply_mamba2_blend_weight,
        ).grid(row=9, column=2, sticky="ew", padx=(6, 0), pady=(0, 8))

        ttk.Label(controls, text="Mamba-3 Blend", style="Body.TLabel").grid(row=10, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.mamba3_blend_weight_var).grid(row=10, column=1, sticky="ew", pady=(0, 8))
        ttk.Button(
            controls,
            text="Apply",
            style="Neutral.TButton",
            command=self._apply_mamba3_blend_weight,
        ).grid(row=10, column=2, sticky="ew", padx=(6, 0), pady=(0, 8))

        ttk.Label(controls, text="Daily trade cap", style="Body.TLabel").grid(row=11, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.max_trades_per_day_var).grid(row=11, column=1, columnspan=2, sticky="ew", pady=(0, 8))

        ttk.Label(controls, text="Max DD %", style="Body.TLabel").grid(row=12, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.max_drawdown_percent_var).grid(row=12, column=1, columnspan=2, sticky="ew", pady=(0, 8))

        ttk.Label(controls, text="Lock start %", style="Body.TLabel").grid(row=13, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.profit_lock_trigger_percent_var).grid(row=13, column=1, columnspan=2, sticky="ew", pady=(0, 8))

        ttk.Label(controls, text="Giveback %", style="Body.TLabel").grid(row=14, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.profit_lock_giveback_percent_var).grid(row=14, column=1, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(controls, text="0 = OFF for cap / DD / lock", style="CardTitle.TLabel").grid(row=15, column=1, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Label(controls, text="Lot mode", style="Body.TLabel").grid(row=16, column=0, sticky="w", pady=(0, 8))
        ttk.Combobox(
            controls,
            textvariable=self.lot_mode_var,
            values=["Auto", "Fixed"],
            state="readonly",
        ).grid(row=16, column=1, columnspan=2, sticky="ew", pady=(0, 8))

        ttk.Label(controls, text="Lot size", style="Body.TLabel").grid(row=17, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.fixed_lot_var).grid(row=17, column=1, columnspan=2, sticky="ew", pady=(0, 8))

        ttk.Label(controls, text="Refresh sec", style="Body.TLabel").grid(row=18, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(controls, textvariable=self.refresh_var).grid(row=18, column=1, columnspan=2, sticky="ew", pady=(0, 8))

        ttk.Label(controls, text="Compute device", style="Body.TLabel").grid(row=19, column=0, sticky="w", pady=(0, 8))
        ttk.Combobox(
            controls,
            textvariable=self.compute_device_var,
            values=["auto", "cpu", "cuda"],
            state="readonly",
        ).grid(row=19, column=1, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(controls, textvariable=self.compute_device_status_var, style="CardTitle.TLabel").grid(row=20, column=1, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Checkbutton(controls, text="Dry run orders", variable=self.dry_run_var).grid(row=21, column=0, columnspan=3, sticky="w", pady=(2, 6))
        ttk.Checkbutton(controls, text="Manage open trades intra-bar", variable=self.live_manage_intrabar_var).grid(row=22, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Checkbutton(
            controls,
            text="Auto-recover MT5 and resume live after disconnect",
            variable=self.auto_resume_live_after_disconnect_var,
            command=self._toggle_live_automation_settings,
        ).grid(row=23, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Checkbutton(
            controls,
            text="Windows autostart and resume last live session",
            variable=self.auto_launch_and_resume_live_on_windows_startup_var,
            command=self._toggle_live_automation_settings,
        ).grid(row=24, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Label(
            controls,
            textvariable=self.live_automation_status_var,
            style="CardTitle.TLabel",
            wraplength=330,
            justify="left",
        ).grid(row=25, column=0, columnspan=3, sticky="w", pady=(0, 8))

        self.gann_settings_card = ttk.Frame(controls, style="Panel.TFrame", padding=10)
        self.gann_settings_card.grid(row=26, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        self.gann_settings_card.grid_columnconfigure(1, weight=1)
        ttk.Label(self.gann_settings_card, text="Gann Research Layer", style="SubHeading.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(
            self.gann_settings_card,
            text="Enable the Gann layer from the Layers tab, then configure its mode and modules here.",
            style="CardTitle.TLabel",
            wraplength=320,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 8))
        ttk.Label(self.gann_settings_card, text="Gann mode", style="Body.TLabel").grid(row=2, column=0, sticky="w", pady=(0, 8))
        self.gann_mode_combo = ttk.Combobox(
            self.gann_settings_card,
            textvariable=self.gann_mode_var,
            values=["off", "standalone", "stacked"],
            state="readonly",
        )
        self.gann_mode_combo.grid(row=2, column=1, sticky="ew", pady=(0, 8))
        ttk.Label(self.gann_settings_card, text="Gann modules", style="Body.TLabel").grid(row=3, column=0, sticky="w", pady=(0, 8))
        self.gann_modules_entry = ttk.Entry(self.gann_settings_card, textvariable=self.gann_modules_var)
        self.gann_modules_entry.grid(row=3, column=1, sticky="ew", pady=(0, 8))
        ttk.Label(self.gann_settings_card, text="Gann weight", style="Body.TLabel").grid(row=4, column=0, sticky="w", pady=(0, 8))
        self.gann_weight_entry = ttk.Entry(self.gann_settings_card, textvariable=self.gann_weight_var)
        self.gann_weight_entry.grid(row=4, column=1, sticky="ew", pady=(0, 8))
        self.gann_hint_label = ttk.Label(
            self.gann_settings_card,
            text="Layer status: OFF in Layers",
            style="CardTitle.TLabel",
            wraplength=320,
            justify="left",
        )
        self.gann_hint_label.grid(row=5, column=0, columnspan=2, sticky="w")

        self.gann_test_button = ttk.Button(controls, text=self._with_icon("◇", "Run Gann Standalone Test"), style="Neutral.TButton", command=self._run_gann_backtest)
        self.gann_test_button.grid(row=31, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        ttk.Button(controls, text=self._with_icon("▶", "Start live"), style="Success.TButton", command=self._start_live).grid(row=32, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        self.stop_button = ttk.Button(controls, text=self._with_icon("■", "Stop live"), style="Danger.TButton", command=self._stop_live)
        self.stop_button.grid(row=33, column=0, columnspan=3, sticky="ew")
        self.stop_button.state(["disabled"])
        ttk.Button(controls, text=self._with_icon("⤓", "Load settings preset"), style="Neutral.TButton", command=self._load_settings_preset).grid(row=34, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        ttk.Button(controls, text=self._with_icon("?", "Info"), style="Quiet.TButton", command=self._show_info).grid(row=35, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self._build_layers_filters_info(controls, 36)

        topbar = ttk.Frame(main, style="Root.TFrame")
        topbar.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        topbar.grid_columnconfigure(0, weight=1)
        topbar.grid_columnconfigure(1, weight=0)
        self.process_banner = tk.Frame(topbar, bg="#e8eef7", padx=14, pady=9, highlightthickness=0)
        self.process_banner.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self.process_banner.grid_columnconfigure(1, weight=1)
        self.process_state_badge = tk.Label(
            self.process_banner,
            textvariable=self.process_state_var,
            bg="#61748a",
            fg="#ffffff",
            font=("Segoe UI Semibold", 10),
            padx=12,
            pady=5,
        )
        self.process_state_badge.grid(row=0, column=0, rowspan=2, sticky="nsw", padx=(0, 12))
        self.process_title_label = tk.Label(
            self.process_banner,
            textvariable=self.process_title_var,
            bg="#e8eef7",
            fg="#162334",
            font=("Segoe UI Semibold", 11),
            anchor="w",
        )
        self.process_title_label.grid(row=0, column=1, sticky="ew")
        self.process_detail_label = tk.Label(
            self.process_banner,
            textvariable=self.process_detail_var,
            bg="#e8eef7",
            fg="#31445a",
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.process_detail_label.grid(row=1, column=1, sticky="ew", pady=(2, 0))
        process_actions = tk.Frame(self.process_banner, bg="#e8eef7", highlightthickness=0)
        process_actions.grid(row=0, column=2, rowspan=2, sticky="e", padx=(14, 0))
        self.progress_ring = CircularProgressIndicator(
            process_actions,
            size=38,
            background="#e8eef7",
            track="#cbd7e6",
            accent="#1769e0",
            show_percent=True,
        )
        self.progress_ring.grid(row=0, column=0, sticky="e", padx=(0, 10))
        self.tab_loader_shell = tk.Frame(process_actions, bg="#e8eef7", width=34, height=40, highlightthickness=0)
        self.tab_loader_shell.grid(row=0, column=1, sticky="e", padx=(0, 8))
        self.tab_loader_shell.grid_propagate(False)
        self.tab_loader_ring = CircularProgressIndicator(
            self.tab_loader_shell,
            size=28,
            thickness=3,
            background="#e8eef7",
            track="#cbd7e6",
            accent="#0f9f6e",
            show_percent=False,
        )
        self.tab_loader_ring.place(relx=0.5, rely=0.5, anchor="center")
        self.tab_loader_ring.delete("all")
        self.process_play_button = ttk.Button(
            process_actions,
            text=self._with_icon("▶", "Run again"),
            style="Success.TButton",
            command=self._run_last_process_again,
        )
        self.process_play_button.grid(row=0, column=2, sticky="e", padx=(0, 6))
        self.process_stop_button = ttk.Button(
            process_actions,
            text=self._with_icon("■", "Stop"),
            style="Danger.TButton",
            command=self._stop_active_process,
        )
        self.process_stop_button.grid(row=0, column=3, sticky="e", padx=(0, 6))
        self.process_resume_button = ttk.Button(
            process_actions,
            text=self._with_icon("↻", "Resume"),
            style="Neutral.TButton",
            command=self._resume_training_from_last_checkpoint,
        )
        self.process_resume_button.grid(row=0, column=4, sticky="e")
        self.queue_status_label = tk.Label(
            process_actions,
            textvariable=self.queue_status_var,
            bg="#e8eef7",
            fg="#31445a",
            font=("Segoe UI", 8),
            anchor="e",
        )
        self.queue_status_label.grid(row=1, column=0, columnspan=5, sticky="e", pady=(4, 0))
        self._sync_process_controls()
        self._schedule_queue_status_badge_refresh(delay_ms=2500)
        self._schedule_mamba2_bridge_health_refresh(delay_ms=3500)

        ttk.Label(topbar, text="Trading Workspace", style="Heading.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Label(topbar, textvariable=self.status_var, style="SubHeading.TLabel").grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.mt5_runtime_badge = ttk.Label(topbar, textvariable=self.mt5_runtime_state_var, style="Mt5Disconnected.TLabel")
        self.mt5_runtime_badge.grid(row=1, column=1, rowspan=2, sticky="e", padx=(18, 0))
        ttk.Label(
            topbar,
            textvariable=self.active_model_topbar_var,
            style="Body.TLabel",
            wraplength=1120,
            justify="left",
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        cards = ttk.Frame(main, style="Root.TFrame")
        cards.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for idx in range(5):
            cards.grid_columnconfigure(idx, weight=1)

        self._build_card(cards, 0, "Mode", self.mode_var)
        self._build_card(cards, 1, "Account", self.account_var)
        self._build_card(cards, 2, "Equity", self.equity_var)
        self._build_card(cards, 3, "PnL", self.profit_var)
        self._build_card(cards, 4, "Signal", self.signal_var)

        notebook = ttk.Notebook(main)
        notebook.grid(row=2, column=0, sticky="nsew")
        self.main_notebook = notebook

        dashboard_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        controls_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        mt5_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        scanner_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        scalper_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        hud_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        model_health_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        positions_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        backtest_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        leaderboard_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        researcher_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        training_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        night_trainer_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        layers_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        log_tab = ttk.Frame(notebook, style="Root.TFrame", padding=12)
        notebook.add(dashboard_tab, text=self._with_icon("○", "Signals"))
        notebook.add(controls_tab, text=self._with_icon("◉", "Controls"))
        notebook.add(mt5_tab, text=self._with_icon("◇", "MT5"))
        notebook.add(scanner_tab, text=self._with_icon("⌕", "Scanner"))
        notebook.add(scalper_tab, text=self._with_icon("◍", "Scalper"))
        notebook.add(hud_tab, text=self._with_icon("□", "HUD"))
        notebook.add(model_health_tab, text=self._with_icon("◌", "Model Health"))
        notebook.add(positions_tab, text=self._with_icon("▭", "Positions"))
        notebook.add(backtest_tab, text=self._with_icon("≣", "Backtest"))
        notebook.add(leaderboard_tab, text=self._with_icon("▤", "Leaderboard"))
        notebook.add(researcher_tab, text=self._with_icon("◇", "Researcher"))
        notebook.add(training_tab, text=self._with_icon("△", "Training"))
        notebook.add(night_trainer_tab, text=self._with_icon("↻", "Auto Trainer"))
        notebook.add(layers_tab, text=self._with_icon("⚙", "Layers"))
        notebook.add(log_tab, text=self._with_icon("☰", "Log"))
        self.main_tab_map = {
            "Signals": dashboard_tab,
            "Controls": controls_tab,
            "MT5": mt5_tab,
            "Scanner": scanner_tab,
            "Scalper": scalper_tab,
            "HUD": hud_tab,
            "Model Health": model_health_tab,
            "Positions": positions_tab,
            "Backtest": backtest_tab,
            "Leaderboard": leaderboard_tab,
            "Researcher": researcher_tab,
            "Training": training_tab,
            "Auto Trainer": night_trainer_tab,
            "Layers": layers_tab,
            "Log": log_tab,
        }
        notebook.bind("<<NotebookTabChanged>>", self._on_main_tab_changed)

        self.signal_tree = self._build_tree(
            dashboard_tab,
            ["symbol", "time", "action", "regime", "strategy", "ml_prob", "price", "atr", "actions"],
            {
                "symbol": 110,
                "time": 170,
                "action": 90,
                "regime": 120,
                "strategy": 120,
                "ml_prob": 90,
                "price": 90,
                "atr": 90,
                "actions": 280,
            },
        )
        self._build_dashboard_controls_tab(controls_tab)
        self._build_scanner_panel(scanner_tab)
        self._build_scalper_panel(scalper_tab)

        self.positions_tree = self._build_tree(
            positions_tab,
            ["ticket", "symbol", "side", "volume", "open", "sl", "tp", "pnl"],
            {
                "ticket": 110,
                "symbol": 120,
                "side": 80,
                "volume": 90,
                "open": 100,
                "sl": 100,
                "tp": 100,
                "pnl": 100,
            },
        )

        self.hud_tree = self._build_tree(
            hud_tab,
            ["tf", "action", "director", "sell", "hold", "buy", "stack", "confidence", "agreement", "accuracy", "samples", "slstm", "tcn", "patchtst", "tft", "timesnet", "orderflow", "gru", "mamba", "state"],
            {
                "tf": 90,
                "action": 80,
                "director": 90,
                "sell": 75,
                "hold": 75,
                "buy": 75,
                "stack": 85,
                "confidence": 90,
                "agreement": 90,
                "accuracy": 90,
                "samples": 80,
                "slstm": 85,
                "tcn": 85,
                "patchtst": 95,
                "tft": 85,
                "timesnet": 95,
                "orderflow": 105,
                "gru": 85,
                "mamba": 85,
                "state": 120,
            },
        )

        self._build_model_health_snapshot_panel(model_health_tab)
        self._build_diagnostics_panel(model_health_tab)
        self.model_health_tree = self._build_tree(
            model_health_tab,
            ["component", "backend", "state", "accuracy", "confidence", "agreement", "samples", "notes"],
            {
                "component": 220,
                "backend": 160,
                "state": 110,
                "accuracy": 90,
                "confidence": 90,
                "agreement": 90,
                "samples": 90,
                "notes": 330,
            },
        )

        self.backtest_panel.build(backtest_tab, BACKTEST_COLUMNS, BACKTEST_COLUMN_WIDTHS)

        self._register_lazy_main_tab("Leaderboard", leaderboard_tab, self._build_leaderboard_panel)
        self._register_lazy_main_tab("Researcher", researcher_tab, self._build_research_supervisor_panel)
        self._register_lazy_main_tab("Training", training_tab, self._build_training_panel)
        self._register_lazy_main_tab("Auto Trainer", night_trainer_tab, self._build_night_trainer_panel)
        self._register_lazy_main_tab("Layers", layers_tab, self._build_layers_panel)
        self._build_mt5_panel(mt5_tab)

        log_frame = ttk.Frame(log_tab, style="Card.TFrame")
        log_frame.pack(fill="both", expand=True)
        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(1, weight=0)
        log_frame.grid_rowconfigure(2, weight=1)
        log_actions = ttk.Frame(log_frame, style="CardInner.TFrame")
        log_actions.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 0))
        ttk.Button(log_actions, text=self._with_icon("⧉", "Copy app log"), style="Neutral.TButton", command=lambda: self._copy_text_widget(self.log_text, all_text=True, label="app log")).pack(side="left")
        self._build_task_monitor_panel(log_frame)
        self.log_text = tk.Text(
            log_frame,
            wrap="word",
            bg="#fffdf9",
            fg="#203040",
            relief="flat",
            font=("Consolas", 10),
            padx=12,
            pady=12,
        )
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.grid(row=2, column=0, sticky="nsew", padx=(8, 0), pady=8)
        log_scroll.grid(row=2, column=1, sticky="ns", pady=8)
        self._bind_text_actions(self.log_text, "app log")

    def _build_dashboard_controls_tab(self, parent: ttk.Frame) -> None:
        self.live_panel.build_dashboard_controls(parent)

    def _build_dashboard_controls_tab_legacy(self, parent: ttk.Frame) -> None:
        self.live_panel.build_dashboard_controls(parent)

    def _build_training_panel(self, parent: ttk.Frame) -> None:
        self.training_panel.build(parent)

    def _build_training_panel_legacy(self, parent: ttk.Frame) -> None:
        self.training_panel.build(parent)

    def _build_layers_filters_info(self, parent, start_row):
        try:
            _st = ttk.Style()
            _st.configure('LFHead.TLabel', foreground='#61748a', font=('Segoe UI Semibold', 9))
            _st.configure('LFItemOn.TLabel', foreground='#162334', font=('Segoe UI', 10))
            _st.configure('LFItemOff.TLabel', foreground='#9aa6b4', font=('Segoe UI', 10))
            _st.configure('LFMeta.TLabel', foreground='#8a97a8', font=('Segoe UI', 8))
            _st.configure('LFValue.TLabel', foreground='#1769e0', font=('Segoe UI Semibold', 10))
            _st.configure('LFDivider.TFrame', background='#e4ebf3')
            _st.configure('LFOn.TLabel', foreground='#0f9f6e')
            _st.configure('LFOff.TLabel', foreground='#9aa6b4')
        except Exception:
            pass
        card = ttk.LabelFrame(parent, text='Active Layers & Filters / Активні шари та фільтри', padding=10)
        card.grid(row=start_row, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        try:
            card.grid_columnconfigure(0, weight=1)
        except Exception:
            pass
        self._lf_info_card = card
        self._lf_info_body = ttk.Frame(card)
        self._lf_info_body.grid(row=0, column=0, sticky='ew')
        try:
            self._refresh_layers_filters_info()
        except Exception:
            pass

    def _refresh_layers_filters_info(self) -> None:
        body = getattr(self, '_lf_info_body', None)
        if body is None:
            return
        try:
            for _child in body.winfo_children():
                _child.destroy()
        except Exception:
            return
        cfg = getattr(getattr(self, 'app', None), 'config', None) or getattr(self, 'config', None)
        if cfg is None:
            return
        self._lf_toggle_widgets = {}
        try:
            body_bg = ttk.Style().lookup('TFrame', 'background') or '#ffffff'
        except Exception:
            body_bg = '#ffffff'
        def _toggle(key):
            lt = getattr(cfg, 'layer_toggles', None)
            if lt is not None and not isinstance(lt, dict) and hasattr(lt, key):
                return bool(getattr(lt, key, False))
            if isinstance(lt, dict) and key in lt:
                return bool(lt.get(key, False))
            return bool(getattr(cfg, key, False))
        def _num(key, default=0.0):
            try:
                return float(getattr(cfg, key, default))
            except Exception:
                return default
        try:
            body.grid_columnconfigure(0, weight=1)
            body.grid_columnconfigure(1, weight=0)
        except Exception:
            pass
        state = {'r': 0}
        def _section(title):
            r = state['r']
            if r:
                sep = ttk.Frame(body, height=1, style='LFDivider.TFrame')
                sep.grid(row=r, column=0, columnspan=2, sticky='ew', pady=(10, 0))
                r += 1
            ttk.Label(body, text=title, style='LFHead.TLabel').grid(row=r, column=0, columnspan=2, sticky='w', pady=(8 if r else 0, 4))
            state['r'] = r + 1
        def _switch_row(key, title, meta=''):
            r = state['r']
            on = _toggle(key)
            cell = ttk.Frame(body)
            cell.grid(row=r, column=0, sticky='w', pady=3)
            ttk.Label(cell, text=title, style=('LFItemOn.TLabel' if on else 'LFItemOff.TLabel')).grid(row=0, column=0, sticky='w')
            if meta:
                ttk.Label(cell, text=meta, style='LFMeta.TLabel').grid(row=1, column=0, sticky='w')
            try:
                sw = _ToggleSwitch(body, value=on, bg=body_bg, command=lambda v, k=key: self._lf_on_toggle(k, v))
                sw.grid(row=r, column=1, sticky='e', padx=(10, 0))
                self._lf_toggle_widgets[key] = sw
            except Exception:
                pass
            state['r'] = r + 1
        def _value_row(title, value):
            r = state['r']
            ttk.Label(body, text=title, style='LFItemOn.TLabel').grid(row=r, column=0, sticky='w', pady=3)
            ttk.Label(body, text=value, style='LFValue.TLabel').grid(row=r, column=1, sticky='e', padx=(10, 0))
            state['r'] = r + 1
        _section('Layers / \u0428\u0430\u0440\u0438')
        m2_bridge = bool(getattr(cfg, 'wsl_mamba2_bridge_enabled', False))
        _switch_row('enable_mamba_layer', 'Mamba-2', 'blend %.2f%s' % (_num('wsl_mamba2_blend_weight'), '' if m2_bridge else ' \u00b7 bridge off'))
        _switch_row('linux_mamba3_bridge_enabled', 'Mamba-3', 'blend %.2f' % _num('mamba3_blend_weight'))
        _switch_row('enable_ensemble_layer', 'Ensemble', 'blend %.2f' % _num('ensemble_blend_weight'))
        _switch_row('enable_finrl_layer', 'FinRL', 'blend %.2f' % _num('finrl_blend_weight'))
        _switch_row('enable_sequence_models', 'Sequence', 'blend %.2f' % _num('sequence_blend_weight'))
        for (name, key) in [('xLSTM','enable_xlstm_layer'),('TCN','enable_tcn_layer'),('TimesNet','enable_timesnet_layer'),('GRU','enable_gru_layer'),('OrderflowAI','enable_orderflow_tick_ai_layer'),('XGB stacker','enable_xgboost_stacker'),('Regime ML','enable_regime_ml'),('Unsup. Regime','enable_unsupervised_regime_service'),('RL risk','enable_rl_risk_service'),('Portfolio','enable_portfolio_optimization_layer'),('AI Exit','enable_ai_exit_layer'),('AI Scalper','enable_ai_scalper_layer'),('Gann','enable_gann_layer'),('PatchTST','enable_patchtst_layer'),('TFT','enable_tft_layer'),('Sentiment','enable_sentiment_service'),('ONNX','enable_onnx_inference')]:
            _switch_row(key, name)
        _section('Filters / \u0424\u0456\u043b\u044c\u0442\u0440\u0438')
        _value_row('Confidence / \u0412\u043f\u0435\u0432\u043d\u0435\u043d\u0456\u0441\u0442\u044c', '%.2f' % _num('entry_confidence_threshold'))
        try:
            _mc = int(getattr(cfg, 'ensemble_uncertainty_filter_min_components', 0))
        except Exception:
            _mc = 0
        _switch_row('ensemble_uncertainty_filter_enabled', 'Ensemble uncertainty', 'max %.2f \u00b7 min comp %d' % (_num('ensemble_uncertainty_filter_max_uncertainty', 0.6), _mc))
        _switch_row('regime_ev_filter_enabled', 'Regime EV filter')

    def _lf_on_toggle(self, key, new_val) -> None:
        new_val = bool(new_val)
        owners = []
        c0 = getattr(self, 'config', None)
        if c0 is not None:
            owners.append(c0)
        c1 = getattr(getattr(self, 'app', None), 'config', None)
        if c1 is not None and c1 is not c0:
            owners.append(c1)
        for owner in owners:
            try:
                lt = getattr(owner, 'layer_toggles', None)
                if lt is not None and not isinstance(lt, dict) and hasattr(lt, key):
                    setattr(lt, key, new_val)
                elif isinstance(lt, dict) and key in lt:
                    lt[key] = new_val
                else:
                    setattr(owner, key, new_val)
            except Exception:
                pass
        try:
            app = getattr(self, 'app', None)
            ltv = getattr(app, 'layer_toggle_vars', None)
            if isinstance(ltv, dict) and key in ltv:
                ltv[key].set(new_val)
        except Exception:
            pass
        try:
            from config import save_config
            save_config(self.config, self.config_path)
        except Exception:
            pass
        try:
            body = getattr(self, '_lf_info_body', None)
            if body is not None:
                body.after_idle(self._refresh_layers_filters_info)
            else:
                self._refresh_layers_filters_info()
        except Exception:
            pass

    def _load_settings_preset(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Load settings preset",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialdir=str(Path(__file__).resolve().parent.parent),
        )
        if not file_path:
            return
        try:
            payload = json.loads(Path(file_path).read_text(encoding="utf-8"))
        except Exception as exc:
            messagebox.showerror("Load preset", f"Cannot read preset file:\n{exc}")
            return
        applied: list[str] = []
        settings = dict(payload.get("settings", payload) if isinstance(payload.get("settings", payload), dict) else {})
        if not settings:
            messagebox.showwarning("Load preset", "Preset file does not contain a settings object.")
            return

        def _first_value(*keys: str) -> object | None:
            for key in keys:
                if key in settings:
                    return settings[key]
                if key in payload:
                    return payload[key]
            return None

        if "symbol" in payload and "symbols" not in settings:
            settings["symbols"] = [payload["symbol"]]
        if "timeframe" in payload and "timeframe" not in settings:
            settings["timeframe"] = payload["timeframe"]
        validation = payload.get("forward_validation", {})
        if isinstance(validation, dict):
            settings.setdefault("backtest_start_date", validation.get("period_start"))
            settings.setdefault("backtest_end_date", validation.get("period_end"))

        countertrend = settings.pop("countertrend_filter", None)
        if isinstance(countertrend, dict):
            countertrend_mapping = {
                "enabled": "countertrend_buy_filter_enabled",
                "confidence_ceiling": "countertrend_buy_confidence_ceiling",
                "m15_drop_atr": "countertrend_buy_m15_drop_atr",
                "h1_drop_atr": "countertrend_buy_h1_drop_atr",
                "atr_expansion": "countertrend_buy_atr_expansion",
            }
            for source_key, target_key in countertrend_mapping.items():
                if source_key in countertrend:
                    settings[target_key] = countertrend[source_key]
        bearish = settings.pop("bearish_reversal_filter", None)
        if isinstance(bearish, dict):
            bearish_mapping = {
                "enabled": "bearish_reversal_sell_enabled",
                "min_score": "bearish_reversal_sell_min_score",
                "m15_drop_atr": "bearish_reversal_sell_m15_drop_atr",
                "h1_drop_atr": "bearish_reversal_sell_h1_drop_atr",
                "atr_expansion": "bearish_reversal_sell_atr_expansion",
            }
            for source_key, target_key in bearish_mapping.items():
                if source_key in bearish:
                    settings[target_key] = bearish[source_key]

        def _set_var(name: str, value: object, converter=str) -> None:
            variable = getattr(self, name, None)
            if variable is None or value is None:
                return
            try:
                variable.set(converter(value))
                applied.append(f"{name}={value}")
            except Exception:
                pass

        def _percent_text(value: object) -> str:
            numeric = float(value)
            if abs(numeric) <= 1.0:
                numeric *= 100.0
            return f"{numeric:.2f}"

        def _fraction_percent_text(value: object) -> str:
            numeric = float(value)
            if abs(numeric) <= 1.0:
                numeric *= 100.0
            return f"{numeric:.2f}"

        scenario_key = str(_first_value("selected_stack_scenario") or "").strip()
        layer_preset_key = str(_first_value("selected_layer_preset") or "").strip()
        try:
            from layer_presets import apply_layer_preset, apply_stack_scenario, layer_preset_map, stack_scenario_map

            scenarios = stack_scenario_map()
            presets = layer_preset_map()
            if scenario_key in scenarios:
                apply_stack_scenario(self.config, scenario_key)
                apply_stack_scenario(self.app.config, scenario_key)
                self.stack_scenario_var.set(scenario_key)
                self._sync_scenario_master_vars_from_config()
                applied.append(f"selected_stack_scenario={scenario_key}")
            elif layer_preset_key in presets:
                apply_layer_preset(self.config, layer_preset_key)
                apply_layer_preset(self.app.config, layer_preset_key)
                self.layer_preset_var.set(layer_preset_key)
                self._sync_scenario_master_vars_from_config()
                applied.append(f"selected_layer_preset={layer_preset_key}")
        except Exception as exc:
            self._append_log(f"Preset scenario/layer apply skipped: {exc}")

        if "stack_family" in settings:
            _set_var("stack_family_var", settings["stack_family"])
        if scenario_key:
            _set_var("stack_scenario_var", scenario_key)
        if layer_preset_key:
            _set_var("layer_preset_var", layer_preset_key)
        if "timeframe" in settings:
            _set_var("timeframe_var", str(settings["timeframe"]).upper())
        if "backtest_start_date" in settings:
            _set_var("start_date_var", settings["backtest_start_date"])
        if "backtest_end_date" in settings:
            _set_var("end_date_var", settings["backtest_end_date"])
        if "backtest_initial_deposit" in settings:
            _set_var("initial_deposit_var", settings["backtest_initial_deposit"])
        if "backtest_engine" in settings:
            _set_var("backtest_engine_var", settings["backtest_engine"])
        if "backtest_execution_mode" in settings:
            _set_var("backtest_execution_mode_var", settings["backtest_execution_mode"])
        if "backtest_execution_timeframe" in settings:
            _set_var("backtest_execution_timeframe_var", str(settings["backtest_execution_timeframe"]).upper())
        if "backtest_lot_mode" in settings:
            _set_var("lot_mode_var", str(settings["backtest_lot_mode"]).capitalize())
        if "backtest_fixed_lot" in settings:
            _set_var("fixed_lot_var", settings["backtest_fixed_lot"])
        if "risk_per_trade" in settings:
            _set_var("risk_percent_var", settings["risk_per_trade"], _percent_text)
        if "entry_confidence_threshold" in settings:
            _set_var("entry_confidence_threshold_var", settings["entry_confidence_threshold"], lambda v: f"{float(v):.2f}")
        if "ml_probability_threshold" in settings:
            _set_var("ml_probability_threshold_var", settings["ml_probability_threshold"], lambda v: f"{float(v):.2f}")
        if "max_drawdown" in settings:
            _set_var("max_drawdown_percent_var", settings["max_drawdown"], _fraction_percent_text)
        if "profit_lock_trigger" in settings:
            _set_var("profit_lock_trigger_percent_var", settings["profit_lock_trigger"], _fraction_percent_text)
        if "profit_lock_giveback" in settings:
            _set_var("profit_lock_giveback_percent_var", settings["profit_lock_giveback"], _fraction_percent_text)
        if "max_trades_per_day" in settings:
            _set_var("max_trades_per_day_var", settings["max_trades_per_day"])
        if "wsl_mamba2_blend_weight" in settings:
            _set_var("wsl_mamba2_blend_weight_var", settings["wsl_mamba2_blend_weight"], lambda v: f"{float(v):.2f}")
        if "countertrend_buy_filter_enabled" in settings:
            _set_var("countertrend_buy_filter_enabled_var", bool(settings["countertrend_buy_filter_enabled"]), bool)
        if "countertrend_buy_confidence_ceiling" in settings:
            _set_var("countertrend_buy_confidence_ceiling_var", settings["countertrend_buy_confidence_ceiling"], lambda v: f"{float(v):.2f}")
        if "countertrend_buy_m15_drop_atr" in settings:
            _set_var("countertrend_buy_m15_drop_atr_var", settings["countertrend_buy_m15_drop_atr"], lambda v: f"{float(v):.2f}")
        if "countertrend_buy_h1_drop_atr" in settings:
            _set_var("countertrend_buy_h1_drop_atr_var", settings["countertrend_buy_h1_drop_atr"], lambda v: f"{float(v):.2f}")
        if "countertrend_buy_atr_expansion" in settings:
            _set_var("countertrend_buy_atr_expansion_var", settings["countertrend_buy_atr_expansion"], lambda v: f"{float(v):.2f}")
        if "bearish_reversal_sell_enabled" in settings:
            _set_var("bearish_reversal_sell_enabled_var", bool(settings["bearish_reversal_sell_enabled"]), bool)
        if "bearish_reversal_sell_min_score" in settings:
            _set_var("bearish_reversal_sell_min_score_var", settings["bearish_reversal_sell_min_score"], lambda v: str(int(v)))
        if "bearish_reversal_sell_m15_drop_atr" in settings:
            _set_var("bearish_reversal_sell_m15_drop_atr_var", settings["bearish_reversal_sell_m15_drop_atr"], lambda v: f"{float(v):.2f}")
        if "bearish_reversal_sell_h1_drop_atr" in settings:
            _set_var("bearish_reversal_sell_h1_drop_atr_var", settings["bearish_reversal_sell_h1_drop_atr"], lambda v: f"{float(v):.2f}")
        if "bearish_reversal_sell_atr_expansion" in settings:
            _set_var("bearish_reversal_sell_atr_expansion_var", settings["bearish_reversal_sell_atr_expansion"], lambda v: f"{float(v):.2f}")

        symbols_value = settings.get("symbols")
        if isinstance(symbols_value, str):
            symbols = [symbols_value.strip()] if symbols_value.strip() else []
        elif isinstance(symbols_value, list):
            symbols = [str(symbol).strip() for symbol in symbols_value if str(symbol).strip()]
        else:
            symbols = []
        if symbols:
            self.config.symbols = list(symbols)
            self.app.config.symbols = list(symbols)
            self.selected_symbols_var.set(f"Selected: {', '.join(symbols[:4])}")
            applied.append(f"symbols={','.join(symbols)}")

        mapping = {
            "entry_confidence_threshold": (self.entry_confidence_threshold_var, lambda v: f"{float(v):.2f}"),
            "ml_probability_threshold": (self.ml_probability_threshold_var, lambda v: f"{float(v):.2f}"),
            "risk_per_trade": (self.risk_percent_var, _percent_text),
            "max_drawdown": (self.max_drawdown_percent_var, lambda v: str(round(v * 100, 1)) if isinstance(v, (int, float)) and v <= 1 else str(v)),
            "profit_lock_trigger": (self.profit_lock_trigger_percent_var, lambda v: str(round(v * 100, 1)) if isinstance(v, (int, float)) and v <= 1 else str(v)),
            "profit_lock_giveback": (self.profit_lock_giveback_percent_var, lambda v: str(round(v * 100, 1)) if isinstance(v, (int, float)) and v <= 1 else str(v)),
            "max_trades_per_day": (self.max_trades_per_day_var, str),
        }
        for key, (var, converter) in mapping.items():
            if var is None or key not in settings:
                continue
            try:
                value = settings[key]
                var.set(converter(value))
                applied.append(f"{key}={value}")
            except Exception:
                pass
        cfg = self.config
        for key in ("atr_stop_multiple", "take_profit_multiple", "regime_ev_filter_enabled",
                     "wsl_mamba2_blend_weight", "sequence_blend_weight", "ensemble_blend_weight", "finrl_blend_weight"):
            if key in settings and hasattr(cfg, key):
                setattr(cfg, key, settings[key])
                setattr(self.app.config, key, settings[key])
                applied.append(f"{key}={settings[key]}")
        for key, value in settings.items():
            if hasattr(cfg, key) and not isinstance(value, dict):
                try:
                    setattr(cfg, key, value)
                    setattr(self.app.config, key, value)
                except Exception:
                    pass
        from config import save_config
        try:
            self._sync_layer_toggles_to_config()
            self._sync_session_settings_to_config()
            if symbols:
                self.config.symbols = list(symbols)
                self.app.config.symbols = list(symbols)
            if "backtest_wsl_mamba2_blend_weight" in settings:
                self.config.backtest_wsl_mamba2_blend_weight = float(settings["backtest_wsl_mamba2_blend_weight"])
                self.app.config.backtest_wsl_mamba2_blend_weight = float(settings["backtest_wsl_mamba2_blend_weight"])
            if "backtest_freeze_wsl_mamba2_sidecar" in settings:
                self.config.backtest_freeze_wsl_mamba2_sidecar = bool(settings["backtest_freeze_wsl_mamba2_sidecar"])
                self.app.config.backtest_freeze_wsl_mamba2_sidecar = bool(settings["backtest_freeze_wsl_mamba2_sidecar"])
            save_config(self.config, self.config_path)
        except Exception:
            pass
        try:
            self._refresh_preset_summary()
            self._refresh_symbol_model_status()
            self._refresh_mamba2_blend_applied_label()
            self._refresh_backtest_help()
            try:
                self._refresh_layers_filters_info()
            except Exception:
                pass
        except Exception:
            pass
        desc = payload.get("purpose", payload.get("description", ""))
        msg = f"Loaded preset: {Path(file_path).name}\n\n{desc}\n\nApplied: {', '.join(applied)}" if applied else f"Loaded preset: {Path(file_path).name}\n\nNo matching parameters found."
        self._append_log(msg.replace("\n\n", " | "))
        messagebox.showinfo("Settings preset", msg)

class _ToggleSwitch(tk.Canvas):
    """Compact 2026-style on/off pill toggle (pure Tk, no images)."""

    def __init__(self, master, value=False, command=None,
                 on_color='#0f9f6e', off_color='#cdd6e2', knob='#ffffff',
                 width=42, height=22, bg=None, **kw):
        if bg is None:
            try:
                bg = master.cget('background')
            except Exception:
                bg = '#ffffff'
        super().__init__(master, width=width, height=height,
                         highlightthickness=0, bd=0, bg=bg, cursor='hand2', **kw)
        self._value = bool(value)
        self._command = command
        self._on_color = on_color
        self._off_color = off_color
        self._knob = knob
        self._sw_w = int(width)
        self._sw_h = int(height)
        self.bind('<Button-1>', self._on_click)
        self._draw()

    def _draw(self):
        self.delete('all')
        w, h = self._sw_w, self._sw_h
        track = self._on_color if self._value else self._off_color
        r = h // 2
        self.create_oval(0, 0, h, h, fill=track, outline=track)
        self.create_oval(w - h, 0, w, h, fill=track, outline=track)
        self.create_rectangle(r, 0, w - r, h, fill=track, outline=track)
        pad = 2
        d = h - 2 * pad
        kx = (w - h + pad) if self._value else pad
        self.create_oval(kx, pad, kx + d, pad + d, fill=self._knob, outline=self._knob)

    def _on_click(self, _event=None):
        self._value = not self._value
        self._draw()
        if self._command:
            try:
                self._command(self._value)
            except Exception:
                pass

    def set(self, value):
        self._value = bool(value)
        self._draw()

    def get(self):
        return self._value

