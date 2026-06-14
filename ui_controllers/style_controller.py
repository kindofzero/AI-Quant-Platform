from __future__ import annotations

import tkinter as tk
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

    def _build_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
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
        style.configure("Card.TFrame", background=card, relief="solid", borderwidth=1)
        style.configure("AltCard.TFrame", background=card_alt, relief="solid", borderwidth=1)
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
        style.configure("ScenarioPanel.TFrame", background="#ffffff", relief="solid", borderwidth=1)
        style.configure("ScenarioContent.TFrame", background="#ffffff", relief="solid", borderwidth=1)
        style.configure("ScenarioHeading.TLabel", background="#ffffff", foreground=ink, font=("Segoe UI Semibold", 15))
        style.configure("ScenarioBody.TLabel", background="#ffffff", foreground="#31445a", font=("Segoe UI", 10))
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
        style.configure("TEntry", fieldbackground="#ffffff", foreground=ink, bordercolor=line, insertcolor=ink, padding=8)
        style.configure("Treeview", rowheight=30, fieldbackground=card, background=card, foreground=ink, bordercolor=line)
        style.configure("Treeview.Heading", background=secondary, foreground=ink, font=("Segoe UI Semibold", 10))
        style.map("Treeview", background=[("selected", selected)], foreground=[("selected", ink)])
        style.configure("TNotebook", background=surface, borderwidth=0, tabmargins=(0, 0, 0, 0))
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
            background=secondary,
            foreground=ink,
            padding=(18, 12),
            borderwidth=1,
            relief="solid",
            lightcolor=line,
            darkcolor=line,
            bordercolor=line,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", card), ("active", card_alt)],
            foreground=[("selected", ink)],
            lightcolor=[("selected", line), ("active", line)],
            darkcolor=[("selected", line), ("active", line)],
            bordercolor=[("selected", line), ("active", line)],
            expand=[("selected", (0, 0, 0, 0)), ("active", (0, 0, 0, 0))],
        )
        style.configure("TCombobox", padding=8)
        style.configure("TCheckbutton", background=card, foreground=ink, padding=(8, 4))
        style.map("TCheckbutton", background=[("active", card_alt), ("selected", card), ("!selected", card)])
        style.configure("Symbol.Treeview", rowheight=26, fieldbackground=card, background=card, foreground=ink, bordercolor=line)
        style.configure("Symbol.Treeview.Heading", background=secondary, foreground=ink, font=("Segoe UI Semibold", 10))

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
