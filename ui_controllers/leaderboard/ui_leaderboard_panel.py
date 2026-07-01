from __future__ import annotations

from tkinter import ttk
from typing import Any

from stack_aliases import STACK_FAMILY_CHOICES
from ui_table_schemas import LEADERBOARD_COLUMN_WIDTHS, LEADERBOARD_COLUMNS


def build_leaderboard_panel(ui: Any, parent: ttk.Frame) -> None:
    container = ttk.Frame(parent, style="Root.TFrame")
    container.pack(fill="both", expand=True)
    container.grid_columnconfigure(0, weight=1)
    container.grid_rowconfigure(4, weight=1)

    ttk.Label(container, text="Experiment Leaderboard", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(
        container,
        text="Research view for comparing current, next_gen and mamba_style runs. It reads the experiment registry and leaderboard files only; it does not change trading logic.",
        style="SubHeading.TLabel",
        wraplength=1080,
        justify="left",
    ).grid(row=1, column=0, sticky="w", pady=(4, 12))

    controls = ttk.Frame(container, style="Card.TFrame", padding=12)
    controls.grid(row=2, column=0, sticky="ew", pady=(0, 10))
    for column in range(8):
        controls.grid_columnconfigure(column, weight=1 if column % 2 == 1 else 0)
    ttk.Label(controls, text="Family", style="Body.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
    family_combo = ttk.Combobox(
        controls,
        textvariable=ui.leaderboard_family_filter_var,
        values=["all", *STACK_FAMILY_CHOICES, "gann"],
        state="readonly",
    )
    family_combo.grid(row=0, column=1, sticky="ew", pady=(0, 8))
    family_combo.bind("<<ComboboxSelected>>", lambda _event: ui._schedule_leaderboard_refresh(silent=False))
    ttk.Label(controls, text="Run type", style="Body.TLabel").grid(row=0, column=2, sticky="w", padx=(10, 0), pady=(0, 8))
    run_type_combo = ttk.Combobox(
        controls,
        textvariable=ui.leaderboard_run_type_filter_var,
        values=["all", "train_stack", "python_backtest", "gann_standalone_backtest", "mt5_backtest", "parity_compare"],
        state="readonly",
    )
    run_type_combo.grid(row=0, column=3, sticky="ew", pady=(0, 8))
    run_type_combo.bind("<<ComboboxSelected>>", lambda _event: ui._schedule_leaderboard_refresh(silent=False))
    ttk.Label(controls, text="Symbol filter", style="Body.TLabel").grid(row=0, column=4, sticky="w", padx=(10, 0), pady=(0, 8))
    symbol_entry = ttk.Entry(controls, textvariable=ui.leaderboard_symbol_filter_var)
    symbol_entry.grid(row=0, column=5, columnspan=3, sticky="ew", pady=(0, 8))
    symbol_entry.bind("<Return>", lambda _event: ui._refresh_leaderboard())
    symbol_entry.bind("<FocusOut>", lambda _event: ui._schedule_leaderboard_refresh(silent=True))
    ttk.Button(controls, text=ui._with_icon("↻", "Refresh leaderboard"), style="Accent.TButton", command=ui._refresh_leaderboard).grid(row=1, column=0, columnspan=2, sticky="ew")
    ttk.Button(controls, text=ui._with_icon("↗", "Open leaderboard CSV"), style="Quiet.TButton", command=lambda: ui._open_local_path(str(ui.leaderboard_csv_path))).grid(row=1, column=2, columnspan=2, sticky="ew", padx=(10, 0))
    ttk.Button(controls, text=ui._with_icon("↗", "Open summary JSON"), style="Quiet.TButton", command=lambda: ui._open_local_path(str(ui.leaderboard_summary_path))).grid(row=1, column=4, columnspan=2, sticky="ew", padx=(10, 0))
    ttk.Button(controls, text=ui._with_icon("↗", "Open registry"), style="Quiet.TButton", command=lambda: ui._open_local_path(str(ui.leaderboard_registry_path))).grid(row=1, column=6, columnspan=2, sticky="ew", padx=(10, 0))
    ttk.Button(controls, text=ui._with_icon("◫", "Load full selected run"), style="Accent.TButton", command=ui._use_selected_leaderboard_run).grid(row=2, column=0, columnspan=3, sticky="ew", pady=(8, 0))
    ttk.Button(controls, text=ui._with_icon("★", "Use leaderboard winner"), style="Neutral.TButton", command=ui._use_leaderboard_winner).grid(row=2, column=3, columnspan=2, sticky="ew", padx=(10, 0), pady=(8, 0))
    ttk.Button(controls, text=ui._with_icon("ⓘ", "Show run details"), style="Neutral.TButton", command=ui._show_selected_leaderboard_details).grid(row=2, column=5, columnspan=3, sticky="ew", padx=(10, 0), pady=(8, 0))
    ui.hidden_zero_leaderboard_button = ttk.Button(
        controls,
        text=ui._with_icon("⊘", "Hidden zero tests: 0"),
        style="Neutral.TButton",
        command=ui._show_hidden_zero_leaderboard_runs,
        state="disabled",
    )
    ui.hidden_zero_leaderboard_button.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    ttk.Button(
        controls,
        text=ui._with_icon("✕", "Delete selected backtests"),
        style="Danger.TButton",
        command=ui._delete_selected_leaderboard_backtests,
    ).grid(row=3, column=2, columnspan=2, sticky="ew", padx=(10, 0), pady=(8, 0))
    ttk.Label(
        controls,
        text="Shift-click selects a range. Ctrl-click adds/removes rows. Delete key removes selected backtests after confirmation.",
        style="Body.TLabel",
        wraplength=680,
        justify="left",
    ).grid(row=3, column=4, columnspan=4, sticky="w", padx=(10, 0), pady=(10, 0))
    leaderboard_filter_bar = ttk.Frame(controls, style="CardInner.TFrame", padding=(8, 6))
    leaderboard_filter_bar.grid(row=4, column=0, columnspan=8, sticky="w", pady=(10, 0))
    ttk.Label(leaderboard_filter_bar, text="Show backtests:", style="CardBody.TLabel").pack(side="left", padx=(0, 10))
    ttk.Checkbutton(
        leaderboard_filter_bar,
        text="Python",
        variable=ui.leaderboard_show_python_var,
        command=lambda: ui._schedule_leaderboard_refresh(silent=False),
    ).pack(side="left", padx=(0, 10))
    ttk.Checkbutton(
        leaderboard_filter_bar,
        text="MT5",
        variable=ui.leaderboard_show_mt5_var,
        command=lambda: ui._schedule_leaderboard_refresh(silent=False),
    ).pack(side="left", padx=(0, 10))
    ttk.Label(
        leaderboard_filter_bar,
        text="both OFF = show all registry rows",
        style="CardTitle.TLabel",
    ).pack(side="left", padx=(8, 0))
    ttk.Label(controls, textvariable=ui.leaderboard_status_var, style="Body.TLabel", wraplength=1180, justify="left").grid(row=5, column=0, columnspan=8, sticky="w", pady=(10, 0))
    ui.leaderboard_loading_bar = ttk.Progressbar(controls, orient="horizontal", mode="indeterminate")
    ui.leaderboard_loading_bar.grid(row=6, column=0, columnspan=8, sticky="ew", pady=(8, 0))

    scoreboard = ttk.Frame(container, style="Root.TFrame")
    scoreboard.grid(row=3, column=0, sticky="ew", pady=(0, 10))
    for idx in range(5):
        scoreboard.grid_columnconfigure(idx, weight=1)
    ui._build_compact_card(scoreboard, 0, "Best Overall", ui.leaderboard_best_overall_var)
    ui._build_compact_card(scoreboard, 1, "Best Current", ui.leaderboard_best_current_var)
    ui._build_compact_card(scoreboard, 2, "Best Next Gen", ui.leaderboard_best_next_gen_var)
    ui._build_compact_card(scoreboard, 3, "Best Mamba Style", ui.leaderboard_best_mamba_style_var)
    ui._build_compact_card(scoreboard, 4, "Best xLSTM + Chronos", ui.leaderboard_best_xlstm_chronos_var)

    table_card = ttk.Frame(container, style="Card.TFrame", padding=12)
    table_card.grid(row=4, column=0, sticky="nsew")
    table_card.grid_columnconfigure(0, weight=1)
    table_card.grid_rowconfigure(1, weight=1)
    ttk.Label(table_card, text="Experiment Runs", style="CardSubHeading.TLabel").grid(row=0, column=0, sticky="w")
    leaderboard_host = ttk.Frame(table_card, style="Card.TFrame")
    leaderboard_host.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
    leaderboard_host.grid_columnconfigure(0, weight=1)
    leaderboard_host.grid_rowconfigure(0, weight=1)
    ui.leaderboard_tree = ui._build_tree(
        leaderboard_host,
        LEADERBOARD_COLUMNS,
        LEADERBOARD_COLUMN_WIDTHS,
    )
    ui.leaderboard_tree.configure(selectmode="extended")
    ui.leaderboard_tree.bind("<Control-a>", ui._select_all_visible_leaderboard_rows)
    ui.leaderboard_tree.bind("<Control-A>", ui._select_all_visible_leaderboard_rows)
    ui.leaderboard_tree.bind("<Delete>", ui._delete_selected_leaderboard_backtests_event)
    ui._configure_leaderboard_tree_sorting()
    ui.root.after(250, lambda: ui._refresh_leaderboard(silent=True))
