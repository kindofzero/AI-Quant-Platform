from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Any


class UiStyleController:
    """Tk styles and high-level overlay widgets for the desktop UI."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _configure_unicode_fonts(self) -> None:
        """Force Unicode-capable fonts for Ukrainian/Cyrillic text in Tk widgets."""
        preferred_font = "Segoe UI"
        preferred_bold_font = "Segoe UI Semibold"
        monospace_font = "Consolas"

        try:
            available = set(tkfont.families(self.root))
        except tk.TclError:
            available = set()

        if available:
            if preferred_font not in available:
                for candidate in ("Arial", "Tahoma", "Noto Sans", "DejaVu Sans"):
                    if candidate in available:
                        preferred_font = candidate
                        preferred_bold_font = candidate
                        break
            if monospace_font not in available:
                for candidate in ("Courier New", "Noto Sans Mono", "DejaVu Sans Mono"):
                    if candidate in available:
                        monospace_font = candidate
                        break

        for font_name in (
            "TkDefaultFont",
            "TkTextFont",
            "TkFixedFont",
            "TkMenuFont",
            "TkHeadingFont",
            "TkCaptionFont",
            "TkSmallCaptionFont",
            "TkIconFont",
            "TkTooltipFont",
        ):
            try:
                named_font = tkfont.nametofont(font_name)
            except tk.TclError:
                continue

            if font_name == "TkFixedFont":
                named_font.configure(family=monospace_font, size=10)
            elif font_name == "TkHeadingFont":
                named_font.configure(family=preferred_bold_font, size=10)
            else:
                named_font.configure(family=preferred_font, size=10)

        try:
            self.root.option_add("*Font", (preferred_font, 10))
            self.root.option_add("*Menu.Font", (preferred_font, 10))
            self.root.option_add("*Text.Font", (monospace_font, 10))
            self.root.option_add("*Listbox.Font", (preferred_font, 10))
            self.root.option_add("*Entry.Font", (preferred_font, 10))
        except tk.TclError:
            pass

    def _build_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        self._configure_unicode_fonts()
        surface = "#f4f7fb"
        panel = "#f7f9fc"
        card = "#ffffff"
        card_alt = "#f5f8ff"
        ink = "#162334"
        muted = "#61748a"
        line = "#d8e1ec"
        primary = "#1769e0"
        primary_hover = "#1258bc"
        secondary = "#e8eef7"
        secondary_hover = "#dbe5f2"
        success = "#0f9f6e"
        success_hover = "#0b855c"
        danger = "#d5475f"
        danger_hover = "#bb3a50"
        selected = "#dbe9ff"

        style.configure(".", font=("Segoe UI", 10))
        style.configure("Root.TFrame", background=surface)
        style.configure("Panel.TFrame", background=panel)
        style.configure("Card.TFrame", background=card, relief="solid", borderwidth=1, bordercolor=line, lightcolor=line, darkcolor=line)
        style.configure("AltCard.TFrame", background=card_alt, relief="solid", borderwidth=1, bordercolor=line, lightcolor=line, darkcolor=line)
        # Inner frames sit inside cards and should not draw their own border:
        # a nested solid border can pass through status labels and checkbox text.
        style.configure("CardInner.TFrame", background=card, relief="flat", borderwidth=0)
        style.configure("AltCardInner.TFrame", background=card_alt, relief="flat", borderwidth=0)
        style.configure("PanelInner.TFrame", background=panel, relief="flat", borderwidth=0)
        style.configure("Heading.TLabel", background=surface, foreground=ink, font=("Segoe UI Semibold", 22))
        style.configure("SubHeading.TLabel", background=panel, foreground=ink, font=("Segoe UI Semibold", 11))
        style.configure("Body.TLabel", background=panel, foreground=ink, padding=(3, 2))
        style.configure("CardSubHeading.TLabel", background=card, foreground=ink, font=("Segoe UI Semibold", 11))
        style.configure("CardBody.TLabel", background=card, foreground=ink, padding=(3, 2))
        style.configure("Muted.TLabel", background=panel, foreground=muted, font=("Segoe UI", 9), padding=(3, 2))
        style.configure("AltMuted.TLabel", background=card_alt, foreground=muted, font=("Segoe UI", 9), padding=(3, 2))
        style.configure("CardTitle.TLabel", background=card, foreground=muted, font=("Segoe UI Semibold", 9), padding=(3, 2))
        style.configure("CardValue.TLabel", background=card, foreground=ink, font=("Segoe UI Semibold", 14))
        style.configure("CompactCardValue.TLabel", background=card, foreground=ink, font=("Segoe UI Semibold", 10), padding=(3, 2))
        style.configure("AltCardTitle.TLabel", background=card_alt, foreground=muted, font=("Segoe UI Semibold", 9), padding=(3, 2))
        style.configure("AltCardValue.TLabel", background=card_alt, foreground=ink, font=("Segoe UI Semibold", 14))
        style.configure("ScenarioPanel.TFrame", background="#ffffff", relief="solid", borderwidth=1, bordercolor=line, lightcolor=line, darkcolor=line)
        style.configure("ScenarioContent.TFrame", background="#ffffff", relief="solid", borderwidth=1, bordercolor=line, lightcolor=line, darkcolor=line)
        style.configure("ScenarioHeading.TLabel", background="#ffffff", foreground=ink, font=("Segoe UI Semibold", 15))
        style.configure("ScenarioBody.TLabel", background="#ffffff", foreground="#31445a", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI Symbol", 10))
        style.map("TButton", foreground=[("disabled", muted)])
        style.configure("Accent.TButton", background=primary, foreground="white", padding=(14, 10), borderwidth=0)
        style.map("Accent.TButton", background=[("active", primary_hover), ("pressed", primary_hover)])
        style.configure("Neutral.TButton", background=secondary, foreground=ink, padding=(14, 10), borderwidth=0)
        style.map("Neutral.TButton", background=[("active", secondary_hover), ("pressed", secondary_hover)])
        style.configure("TinyNeutral.TButton", background=secondary, foreground=ink, padding=(4, 2), borderwidth=0)
        style.map("TinyNeutral.TButton", background=[("active", secondary_hover), ("pressed", secondary_hover)])
        style.configure("Success.TButton", background=success, foreground="white", padding=(14, 10), borderwidth=0)
        style.map("Success.TButton", background=[("active", success_hover), ("pressed", success_hover)])
        style.configure("Quiet.TButton", background=card, foreground=ink, padding=(12, 10), borderwidth=0)
        style.map("Quiet.TButton", background=[("active", card_alt), ("pressed", card_alt)])
        style.configure("TinyQuiet.TButton", background=card, foreground=ink, padding=(4, 2), borderwidth=0)
        style.map("TinyQuiet.TButton", background=[("active", card_alt), ("pressed", card_alt)])
        style.configure("Danger.TButton", background=danger, foreground="white", padding=(14, 10), borderwidth=0)
        style.map("Danger.TButton", background=[("active", danger_hover), ("pressed", danger_hover)])
        style.configure("Mt5Connected.TLabel", background=success, foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("Mt5Reconnecting.TLabel", background="#d98e04", foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("Mt5Recovered.TLabel", background="#1f8fca", foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("Mt5Disconnected.TLabel", background="#7a8797", foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("Mt5Connecting.TLabel", background=primary, foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("Mt5Error.TLabel", background=danger, foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("StackBadgeNeutral.TLabel", background="#eef3f8", foreground=ink, padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("StackBadgeBlue.TLabel", background="#1769e0", foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("StackBadgeTeal.TLabel", background="#0f9f6e", foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("StackBadgeAmber.TLabel", background="#d98e04", foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("StackBadgeSlate.TLabel", background="#61748a", foreground="white", padding=(12, 7), font=("Segoe UI Semibold", 10))
        style.configure("TEntry", fieldbackground="#ffffff", foreground=ink, bordercolor=line, insertcolor=ink, padding=8, relief="flat", borderwidth=1)
        style.map("TEntry", bordercolor=[("focus", primary)], lightcolor=[("focus", primary)], darkcolor=[("focus", primary)])
        style.configure("Treeview", rowheight=34, fieldbackground=card, background=card, foreground=ink, bordercolor=line, borderwidth=0, relief="flat")
        style.configure("Treeview.Heading", background=card, foreground=muted, font=("Segoe UI Semibold", 9), relief="flat", borderwidth=0, padding=(12, 10))
        style.map("Treeview", background=[("selected", selected)], foreground=[("selected", ink)])
        style.map("Treeview.Heading", background=[("active", secondary)], foreground=[("active", ink)])
        # --- 2026 modern scrollbars: thin, flat, no arrow buttons ---
        style.configure("Vertical.TScrollbar", troughcolor=surface, background="#b4c1d2", bordercolor=surface, arrowcolor=muted, relief="flat", borderwidth=0, gripcount=0)
        style.configure("Horizontal.TScrollbar", troughcolor=surface, background="#b4c1d2", bordercolor=surface, arrowcolor=muted, relief="flat", borderwidth=0, gripcount=0)
        style.map("Vertical.TScrollbar", background=[("active", "#8696aa"), ("pressed", "#8696aa")])
        style.map("Horizontal.TScrollbar", background=[("active", "#8696aa"), ("pressed", "#8696aa")])
        try:
            style.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"children": [("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})], "sticky": "ns"})])
            style.layout("Horizontal.TScrollbar", [("Horizontal.Scrollbar.trough", {"children": [("Horizontal.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})], "sticky": "ew"})])
        except tk.TclError:
            pass
        style.configure("TNotebook", background=surface, borderwidth=1, bordercolor=line, relief="solid", tabmargins=(0, 0, -1, 0))
        style.layout(
            "TNotebook.Tab",
            [
                (
                    "Notebook.tab",
                    {
                        "sticky": "nswe",
                        "children": [
                            (
                                "Notebook.padding",
                                {
                                    "side": "top",
                                    "sticky": "nswe",
                                    "children": [
                                        ("Notebook.label", {"side": "top", "sticky": ""}),
                                    ],
                                },
                            )
                        ],
                    },
                )
            ],
        )
        style.configure(
            "TNotebook.Tab",
            background=surface,
            foreground=muted,
            font=("Segoe UI Symbol", 10),
            padding=(18, 11),
            borderwidth=1,
            relief="flat",
            lightcolor=line,
            darkcolor=line,
            bordercolor=line,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", card), ("active", card_alt)],
            foreground=[("selected", primary), ("active", ink)],
            lightcolor=[("selected", primary), ("active", line)],
            darkcolor=[("selected", primary), ("active", line)],
            bordercolor=[("selected", primary), ("active", line)],
            expand=[("selected", (0, 0, 0, 0)), ("active", (0, 0, 0, 0))],
        )
        style.configure("TCombobox", padding=8, fieldbackground=card, background=card, foreground=ink, bordercolor=line, arrowcolor=muted, relief="flat", borderwidth=1)
        style.map("TCombobox", fieldbackground=[("readonly", card)], bordercolor=[("focus", primary), ("active", primary)], lightcolor=[("focus", primary)], darkcolor=[("focus", primary)], arrowcolor=[("active", primary)])
        # --- 2026 modern checkboxes: flat accent indicator ---
        style.configure("TCheckbutton", background=card, foreground=ink, padding=(8, 5), indicatorrelief="flat", indicatormargin=(0, 0, 8, 0))
        style.map(
            "TCheckbutton",
            background=[("active", card_alt), ("selected", card), ("!selected", card)],
            indicatorbackground=[("selected", primary), ("active", card_alt), ("!selected", card)],
            indicatorforeground=[("selected", "white")],
            bordercolor=[("selected", primary), ("active", primary), ("!selected", line)],
            lightcolor=[("selected", primary), ("!selected", card)],
            darkcolor=[("selected", primary), ("!selected", card)],
        )
        # --- 2026 modern radiobuttons: flat accent dot ---
        style.configure("TRadiobutton", background=card, foreground=ink, padding=(8, 5), indicatorrelief="flat", indicatormargin=(0, 0, 8, 0))
        style.map(
            "TRadiobutton",
            background=[("active", card_alt), ("selected", card), ("!selected", card)],
            indicatorbackground=[("selected", primary), ("active", card_alt), ("!selected", card)],
            bordercolor=[("selected", primary), ("active", primary), ("!selected", line)],
            lightcolor=[("selected", primary), ("!selected", card)],
            darkcolor=[("selected", primary), ("!selected", card)],
        )
        # --- 2026 progressbar: blue accent on soft track ---
        style.configure("Horizontal.TProgressbar", troughcolor=secondary, background=primary, bordercolor=secondary, lightcolor=primary, darkcolor=primary, thickness=10)
        style.configure("Vertical.TProgressbar", troughcolor=secondary, background=primary, bordercolor=secondary, lightcolor=primary, darkcolor=primary, thickness=10)
        # --- 2026 group container (LabelFrame): clean 1px border, muted label ---
        style.configure("TLabelframe", background=card, relief="solid", borderwidth=1, bordercolor=line, lightcolor=line, darkcolor=line)
        style.configure("TLabelframe.Label", background=card, foreground=muted, font=("Segoe UI Semibold", 9))
        style.configure("Symbol.Treeview", rowheight=26, fieldbackground=card, background=card, foreground=ink, bordercolor=line)
        style.configure("Symbol.Treeview.Heading", background=secondary, foreground=ink, font=("Segoe UI Semibold", 10))

        # --- 2026 raw tk-widget defaults (Text / Listbox / Menu) via option DB ---
        root = self.root if hasattr(self, "root") else self.gui.root
        # tk.Text: flat hairline border, theme colors, soft selection
        root.option_add("*Text.background", card)
        root.option_add("*Text.foreground", ink)
        root.option_add("*Text.relief", "flat")
        root.option_add("*Text.borderWidth", 1)
        root.option_add("*Text.highlightThickness", 1)
        root.option_add("*Text.highlightBackground", line)
        root.option_add("*Text.highlightColor", primary)
        root.option_add("*Text.insertBackground", ink)
        root.option_add("*Text.selectBackground", secondary)
        root.option_add("*Text.selectForeground", ink)
        root.option_add("*Text.padX", 8)
        root.option_add("*Text.padY", 6)
        # tk.Listbox: flat hairline border, soft selection, no dotted active
        root.option_add("*Listbox.background", card)
        root.option_add("*Listbox.foreground", ink)
        root.option_add("*Listbox.relief", "flat")
        root.option_add("*Listbox.borderWidth", 1)
        root.option_add("*Listbox.highlightThickness", 1)
        root.option_add("*Listbox.highlightBackground", line)
        root.option_add("*Listbox.highlightColor", primary)
        root.option_add("*Listbox.selectBackground", secondary)
        root.option_add("*Listbox.selectForeground", ink)
        root.option_add("*Listbox.activeStyle", "none")
        # native menus: flat, theme accent on hover
        root.option_add("*Menu.background", card)
        root.option_add("*Menu.foreground", ink)
        root.option_add("*Menu.activeBackground", secondary)
        root.option_add("*Menu.activeForeground", ink)
        root.option_add("*Menu.relief", "flat")
        root.option_add("*Menu.borderWidth", 1)
        root.option_add("*Menu.activeBorderWidth", 0)

    def _build_heavy_loader_overlay(self) -> None:
        self.heavy_loader_title_var = tk.StringVar(value="Processing")
        self.heavy_loader_detail_var = tk.StringVar(value="Preparing task...")
        overlay = tk.Frame(
            self.root,
            bg="#f4f7fb",
            padx=0,
            pady=0,
            highlightthickness=0,
        )
        overlay.grid_columnconfigure(0, weight=1)
        self.heavy_loader_overlay = overlay
        card = tk.Frame(
            overlay,
            bg="#ffffff",
            padx=16,
            pady=14,
            highlightthickness=1,
            highlightbackground="#d8e1ec",
            highlightcolor="#d8e1ec",
        )
        card.grid(row=0, column=0, sticky="nsew")
        card.grid_columnconfigure(1, weight=1)
        self.heavy_loader_card = card
        from ui import SpiralVortexLoader

        self.heavy_loader_canvas = SpiralVortexLoader(card, size=118, background="#ffffff", accent="#1769e0")
        self.heavy_loader_canvas.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 16))
        tk.Label(
            card,
            textvariable=self.heavy_loader_title_var,
            bg="#ffffff",
            fg="#162334",
            font=("Segoe UI Semibold", 14),
        ).grid(row=0, column=1, sticky="w")
        tk.Label(
            card,
            textvariable=self.heavy_loader_detail_var,
            bg="#ffffff",
            fg="#61748a",
            font=("Segoe UI", 10),
            wraplength=360,
            justify="left",
        ).grid(row=1, column=1, sticky="w", pady=(3, 0))
        overlay.place_forget()
