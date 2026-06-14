from __future__ import annotations

from typing import Any, Sequence
from tkinter import ttk


class BacktestPanel:
    """Builds the Backtest tab widgets and table."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def build(self, parent: ttk.Frame, columns: Sequence[str], column_widths: dict[str, int]) -> None:
        self = self.app
        backtest_container = ttk.Frame(parent, style="Root.TFrame")
        backtest_container.pack(fill="both", expand=True)
        backtest_container.grid_columnconfigure(0, weight=1)
        backtest_container.grid_rowconfigure(2, weight=1)

        backtest_action_bar = ttk.Frame(backtest_container, style="Card.TFrame", padding=(12, 8))
        backtest_action_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        backtest_action_bar.grid_columnconfigure(0, weight=1)
        ttk.Checkbutton(
            backtest_action_bar,
            text="Use job queue",
            variable=self.job_queue_primary_mode_var,
            style="Modern.TCheckbutton",
        ).grid(row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Button(
            backtest_action_bar,
            text=self._with_icon("▤", "Run Python Backtest"),
            style="Accent.TButton",
            command=self._run_backtest_primary,
        ).grid(row=0, column=1, sticky="e", padx=(0, 8))
        ttk.Button(
            backtest_action_bar,
            text=self._with_icon("◈", "Run MT5 Backtest"),
            style="Neutral.TButton",
            command=self._run_mt5_backtest,
        ).grid(row=0, column=2, sticky="e", padx=(0, 8))
        ttk.Button(
            backtest_action_bar,
            text=self._with_icon("⇄", "Python + MT5"),
            style="Accent.TButton",
            command=self._run_dual_backtest,
        ).grid(row=0, column=3, sticky="e", padx=(0, 8))
        ttk.Button(
            backtest_action_bar,
            text=self._with_icon("＋", "Queue only"),
            style="Neutral.TButton",
            command=self._queue_python_backtest,
        ).grid(row=0, column=4, sticky="e", padx=(0, 8))
        ttk.Button(
            backtest_action_bar,
            text=self._with_icon("▶", "Run Queue"),
            style="Neutral.TButton",
            command=lambda: self._process_local_job_queue_until_idle(reason="backtest_toolbar"),
        ).grid(row=0, column=5, sticky="e", padx=(0, 8))
        ttk.Button(
            backtest_action_bar,
            text=self._with_icon("↻", "Автобектест"),
            style="Accent.TButton",
            command=self._open_auto_backtest_dialog,
        ).grid(row=0, column=6, sticky="e", padx=(0, 8))
        ttk.Button(
            backtest_action_bar,
            text=self._with_icon("ⓘ", "Деталі"),
            style="Neutral.TButton",
            command=self._show_backtest_details,
        ).grid(row=0, column=7, sticky="e", padx=(0, 8))
        ttk.Button(
            backtest_action_bar,
            text=self._with_icon("?", "Help"),
            style="Neutral.TButton",
            command=self._show_backtest_help_dialog,
        ).grid(row=0, column=8, sticky="e")

        backtest_toolbar = ttk.Frame(backtest_container, style="Card.TFrame", padding=(12, 8))
        backtest_toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        backtest_toolbar.grid_columnconfigure(0, weight=1)
        ttk.Label(backtest_toolbar, text="Backtest Runs", style="CardSubHeading.TLabel").grid(row=0, column=0, sticky="w")
        backtest_filter_bar = ttk.Frame(backtest_toolbar, style="CardInner.TFrame", padding=(8, 6))
        backtest_filter_bar.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(backtest_filter_bar, text="Show backtests:", style="CardBody.TLabel").pack(side="left", padx=(0, 10))
        ttk.Checkbutton(
            backtest_filter_bar,
            text="Python",
            variable=self.backtest_show_python_var,
            command=self._refresh_backtest_tree,
        ).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(
            backtest_filter_bar,
            text="MT5",
            variable=self.backtest_show_mt5_var,
            command=self._refresh_backtest_tree,
        ).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(
            backtest_filter_bar,
            text="Show metrics",
            variable=self.backtest_show_metrics_var,
            command=self._apply_backtest_metric_columns_visibility,
        ).pack(side="left", padx=(6, 0))

        backtest_table_host = ttk.Frame(backtest_container, style="Root.TFrame")
        backtest_table_host.grid(row=2, column=0, sticky="nsew")

        self.backtest_tree = self._build_tree(
            backtest_table_host,
            columns,
            column_widths,
        )
        self.backtest_tree.tag_configure("sharpe_good", background="#E8F7EE")
        self.backtest_tree.tag_configure("sharpe_medium", background="#FFF6D8")
        self.backtest_tree.tag_configure("sharpe_danger", background="#FDECEC")
        self._apply_backtest_metric_columns_visibility()
        self._configure_backtest_tree_sorting()

