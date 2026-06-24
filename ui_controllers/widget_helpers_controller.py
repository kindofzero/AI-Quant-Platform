from __future__ import annotations

import re
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk
from typing import Any

from ui_controllers.leaderboard.ui_leaderboard_formatting import format_compact_number
from ui_table_schemas import TREE_HEADING_LABELS


class WidgetHelpersController:
    """Shared Tk widget builders and small display-formatting helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _build_card(
        self, parent: ttk.Frame, column: int, title: str, variable: tk.StringVar
    ) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        card.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 10, 0))
        ttk.Label(card, text=title, style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(card, textvariable=variable, style="CardValue.TLabel").grid(
            row=1, column=0, sticky="w", pady=(6, 0)
        )

    def _build_compact_card(
        self, parent: ttk.Frame, column: int, title: str, variable: tk.StringVar
    ) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=12)
        card.grid(
            row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 10, 0)
        )
        card.grid_columnconfigure(0, weight=1)
        ttk.Label(card, text=title, style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            card,
            textvariable=variable,
            style="CompactCardValue.TLabel",
            wraplength=310,
            justify="left",
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

    def _build_logo_mark(
        self, parent: tk.Misc, *, size: int = 46, bg: str = "#f4f7fb"
    ) -> tk.Widget:
        assets_dir = Path(__file__).resolve().parent.parent / "assets"
        candidates = [
            assets_dir / f"ai_quant_platform_mark_{size}.png",
            assets_dir / "ai_quant_platform_mark_44.png",
            assets_dir / "ai_quant_platform.png",
        ]
        for image_path in candidates:
            if not image_path.exists():
                continue
            try:
                image = tk.PhotoImage(file=str(image_path))
                self._logo_image_refs.append(image)
                return tk.Label(parent, image=image, bg=bg, bd=0, highlightthickness=0)
            except Exception:
                continue

        # Safe fallback if assets are missing: text badge keeps the UI usable.
        return tk.Label(
            parent,
            text="AI",
            width=4,
            height=2,
            bg=bg,
            fg="#1769e0",
            bd=0,
            highlightthickness=0,
            font=("Segoe UI Semibold", max(10, size // 4)),
        )

    def _build_date_field(
        self,
        parent: ttk.Frame,
        *,
        row: int,
        label: str,
        target_var: tk.StringVar,
        picker_title: str,
        label_column: int = 0,
        field_column: int = 1,
        field_columnspan: int = 2,
        pady: tuple[int, int] = (0, 8),
        frame_style: str = "Panel.TFrame",
        help_key: str | None = None,
    ) -> ttk.Entry:
        if help_key:
            self._build_training_setup_label(
                parent,
                text=label,
                help_key=help_key,
                row=row,
                column=label_column,
                pady=pady,
            )
        else:
            ttk.Label(parent, text=label, style="Body.TLabel").grid(
                row=row, column=label_column, sticky="w", pady=pady
            )
        field_row = ttk.Frame(parent, style=frame_style)
        field_row.grid(
            row=row,
            column=field_column,
            columnspan=field_columnspan,
            sticky="ew",
            pady=pady,
        )
        field_row.grid_columnconfigure(0, weight=1, minsize=120)
        field_row.grid_columnconfigure(1, weight=0, minsize=30)
        field_row.grid_columnconfigure(2, weight=0, minsize=28)

        entry = ttk.Entry(field_row, textvariable=target_var, width=16)
        entry.grid(row=0, column=0, sticky="ew")
        self._bind_entry_actions(entry)

        ttk.Button(
            field_row,
            text="…",
            style="TinyNeutral.TButton",
            command=lambda: self._open_date_picker(target_var, picker_title),
            width=2,
        ).grid(row=0, column=1, sticky="e", padx=(4, 2))
        ttk.Button(
            field_row,
            text="×",
            style="TinyQuiet.TButton",
            command=lambda: target_var.set(""),
            width=2,
        ).grid(row=0, column=2, sticky="e")
        return entry

    def _build_tree(
        self,
        parent: ttk.Frame,
        columns: list[str],
        widths: dict[str, int],
        *,
        use_grid: bool = False,
        grid_row: int | None = None,
        grid_column: int = 0,
        grid_columnspan: int = 1,
    ) -> ttk.Treeview:
        frame = ttk.Frame(parent, style="Root.TFrame")
        if use_grid:
            frame.grid(
                row=0 if grid_row is None else grid_row,
                column=grid_column,
                columnspan=grid_columnspan,
                sticky="nsew",
            )
        else:
            frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=columns, show="headings")
        for column in columns:
            tree.heading(column, text=column.replace("_", " ").title())
            tree.column(column, width=widths.get(column, 100), anchor="center")
        scroll_y = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scroll_x = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        return tree

    def _build_health_snapshot_card(
        self,
        parent: ttk.Frame,
        slot: int,
        title: str,
        text_var: tk.StringVar,
        hint: str,
    ) -> None:
        row = 1 + ((slot - 1) // 3)
        column = (slot - 1) % 3
        card = ttk.Frame(parent, style="Panel.TFrame", padding=(10, 8))
        card.grid(
            row=row,
            column=column,
            sticky="nsew",
            padx=(0 if column == 0 else 8, 0),
            pady=(0, 8),
        )
        card.grid_columnconfigure(0, weight=1)
        ttk.Label(card, text=title, style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            card,
            textvariable=text_var,
            style="CardTitle.TLabel",
            wraplength=430,
            justify="left",
        ).grid(row=1, column=0, sticky="ew", pady=(4, 0))
        ttk.Label(
            card, text=hint, style="Muted.TLabel", wraplength=430, justify="left"
        ).grid(row=2, column=0, sticky="ew", pady=(4, 0))

    def _format_last_training_snapshot(self) -> str:
        report_text = str(
            self.training_last_report_var.get()
            if hasattr(self, "training_last_report_var")
            else ""
        ).strip()
        status_text = str(
            self.training_monitor_stage_var.get()
            if hasattr(self, "training_monitor_stage_var")
            else ""
        ).strip()
        report_path = (
            report_text.replace("Last report:", "", 1).strip()
            if report_text.lower().startswith("last report:")
            else report_text
        )
        if not report_path or report_path == "-":
            return "Last training: -"
        report_name = Path(report_path).name if len(report_path) > 90 else report_path
        status = (
            status_text.replace("Stage:", "", 1).strip()
            if status_text.lower().startswith("stage:")
            else status_text
        )
        return f"Last training: {status or '-'} | {report_name}"

    def _refresh_health_snapshot(self, *, ping_bridge: bool = False) -> None:
        if hasattr(self, "health_last_backtest_var"):
            self.health_last_backtest_var.set(self._format_latest_backtest_snapshot())
        if hasattr(self, "health_last_training_var"):
            self.health_last_training_var.set(self._format_last_training_snapshot())
        if hasattr(self, "health_snapshot_updated_var"):
            self.health_snapshot_updated_var.set(
                f"Snapshot updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
        if ping_bridge:
            self._refresh_mamba2_bridge_health_async()

    def _tree_heading_label(self, column: str) -> str:
        return TREE_HEADING_LABELS.get(column, column.replace("_", " ").title())

    def _parse_tree_number(self, value: object) -> float:
        text = str(value or "").strip()
        if not text or text == "-":
            return float("-inf")
        cleaned = text.replace(",", "").replace("%", "")
        match = re.search(r"[-+]?\d+(?:\.\d+)?", cleaned)
        if match is None:
            return float("-inf")
        try:
            number = float(match.group(0))
        except (TypeError, ValueError):
            return float("-inf")
        if "%" in text:
            return number / 100.0
        return number

    def _build_scrollable_panel(
        self,
        parent: ttk.Frame,
        *,
        canvas_bg: str = "#f4f7fb",
        inner_style: str = "Root.TFrame",
    ) -> ttk.Frame:
        outer = ttk.Frame(parent, style="Root.TFrame")
        outer.pack(fill="both", expand=True)
        outer.grid_columnconfigure(0, weight=1)
        outer.grid_rowconfigure(0, weight=1)

        canvas = tk.Canvas(outer, bg=canvas_bg, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        scroll_frame = ttk.Frame(canvas, style=inner_style)
        window_id = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")

        def on_frame_configure(_event: object) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))

        def on_outer_configure(event: tk.Event[tk.Misc]) -> None:
            canvas.itemconfigure(window_id, width=max(event.width - 18, 200))

        def on_mousewheel(event: tk.Event[tk.Misc]) -> None:
            if event.delta:
                canvas.yview_scroll(int(-event.delta / 120), "units")

        def bind_mousewheel(_event: object) -> None:
            canvas.bind_all("<MouseWheel>", on_mousewheel)

        def unbind_mousewheel(_event: object) -> None:
            canvas.unbind_all("<MouseWheel>")

        scroll_frame.bind("<Configure>", on_frame_configure)
        outer.bind("<Configure>", on_outer_configure)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        canvas.bind("<Enter>", bind_mousewheel)
        canvas.bind("<Leave>", unbind_mousewheel)
        return scroll_frame

    def _with_icon(self, icon: str, label: str) -> str:
        clean_icon = str(icon or "").strip()
        clean_label = str(label or "").strip()
        return f"{clean_icon} {clean_label}".strip() if clean_icon else clean_label

    def _format_compact_number(self, value: float) -> str:
        return format_compact_number(value)

    def _open_date_picker(self, target_var: tk.StringVar, title: str) -> None:
        from ui import DatePickerDialog

        DatePickerDialog(
            parent=self.gui.root if hasattr(self, "gui") else None,
            title=title,
            initial_value=target_var.get(),
            on_select=target_var.set,
        )

    def _set_text_var_if_present(
        self, variable: tk.StringVar, *values: object, formatter: object | None = None
    ) -> bool:
        value = self.gui._leaderboard_text(*values) if hasattr(self, "gui") else None
        if not value:
            return False
        if formatter is not None:
            try:
                value = str(formatter(value))
            except Exception:
                return False
        variable.set(value)
        return True
