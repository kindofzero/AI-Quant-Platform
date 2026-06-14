from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ui_table_schemas import BACKTEST_COLUMNS, BACKTEST_COLUMN_WIDTHS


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
        ttk.Button(controls, text=self._with_icon("?", "Info"), style="Quiet.TButton", command=self._show_info).grid(row=34, column=0, columnspan=3, sticky="ew", pady=(8, 0))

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
