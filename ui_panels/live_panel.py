from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from stack_aliases import STACK_FAMILY_CHOICES


class LivePanel:
    """Builds dashboard controls, including live-trading controls."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def build_dashboard_controls(self, parent: ttk.Frame) -> None:
        self = self.app
        content = self._build_scrollable_panel(parent, canvas_bg="#f4f7fb", inner_style="Root.TFrame")
        content.grid_columnconfigure(0, weight=1, uniform="controls")
        content.grid_columnconfigure(1, weight=1, uniform="controls")

        ttk.Label(content, text="Control Center", style="Heading.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        ttk.Label(
            content,
            text=(
                "РўСѓС‚ Р·С–Р±СЂР°РЅС– РіРѕР»РѕРІРЅС– РїР°СЂР°РјРµС‚СЂРё Р±РѕС‚Р°: AI-СЃС†РµРЅР°СЂС–Р№, СЂРёР·РёРє, РїРµСЂС–РѕРґ Р±РµРєС‚РµСЃС‚Сѓ, "
                "live-РїРѕРІРµРґС–РЅРєР° С– С„С–Р»СЊС‚СЂРё, СЏРєС– РЅР°РїСЂСЏРјСѓ РІРїР»РёРІР°СЋС‚СЊ РЅР° РІС–РґРєСЂРёС‚С‚СЏ СѓРіРѕРґ."
            ),
            style="SubHeading.TLabel",
            wraplength=980,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 14))

        def make_card(row: int, column: int, title: str, subtitle: str = "") -> ttk.Frame:
            card = ttk.Frame(content, style="Card.TFrame", padding=14)
            card.grid(row=row, column=column, sticky="nsew", padx=(0 if column == 0 else 10, 0), pady=(0, 10))
            card.grid_columnconfigure(1, weight=1)
            ttk.Label(card, text=title, style="CardValue.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
            if subtitle:
                ttk.Label(
                    card,
                    text=subtitle,
                    style="CardTitle.TLabel",
                    wraplength=520,
                    justify="left",
                ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 10))
                start_row = 2
            else:
                start_row = 1
            card._next_row = start_row  # type: ignore[attr-defined]
            return card

        def next_row(card: ttk.Frame) -> int:
            row_index = int(getattr(card, "_next_row", 1))
            card._next_row = row_index + 1  # type: ignore[attr-defined]
            return row_index

        def add_entry(card: ttk.Frame, label: str, variable: tk.StringVar, hint: str, width: int = 18) -> None:
            row_index = next_row(card)
            ttk.Label(card, text=label, style="Body.TLabel").grid(row=row_index, column=0, sticky="w", pady=(0, 8))
            ttk.Entry(card, textvariable=variable, width=width).grid(row=row_index, column=1, sticky="ew", pady=(0, 8))
            row_index = next_row(card)
            ttk.Label(
                card,
                text=hint,
                style="CardTitle.TLabel",
                wraplength=520,
                justify="left",
            ).grid(row=row_index, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        def add_combo(
            card: ttk.Frame,
            label: str,
            variable: tk.StringVar,
            values: list[str] | tuple[str, ...],
            hint: str,
        ) -> ttk.Combobox:
            row_index = next_row(card)
            ttk.Label(card, text=label, style="Body.TLabel").grid(row=row_index, column=0, sticky="w", pady=(0, 8))
            combo = ttk.Combobox(card, textvariable=variable, values=values, state="readonly")
            combo.grid(
                row=row_index,
                column=1,
                sticky="ew",
                pady=(0, 8),
            )
            row_index = next_row(card)
            ttk.Label(
                card,
                text=hint,
                style="CardTitle.TLabel",
                wraplength=520,
                justify="left",
            ).grid(row=row_index, column=0, columnspan=2, sticky="ew", pady=(0, 8))
            return combo

        def add_check(card: ttk.Frame, label: str, variable: tk.BooleanVar, hint: str) -> None:
            row_index = next_row(card)
            ttk.Checkbutton(card, text=label, variable=variable).grid(
                row=row_index,
                column=0,
                columnspan=2,
                sticky="w",
                pady=(0, 6),
            )
            row_index = next_row(card)
            ttk.Label(
                card,
                text=hint,
                style="CardTitle.TLabel",
                wraplength=520,
                justify="left",
            ).grid(row=row_index, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        preset_card = ttk.Frame(content, style="Card.TFrame", padding=14)
        preset_card.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        preset_card.grid_columnconfigure(1, weight=1)
        ttk.Label(preset_card, text="0. Best Control Presets", style="CardValue.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        ttk.Label(
            preset_card,
            text=(
                "5 РіРѕС‚РѕРІРёС… РЅР°Р±РѕСЂС–РІ Р· СЂРµР№С‚РёРЅРіРѕРј Р·Р° РѕСЃС‚Р°РЅРЅС–Рј audit 2026-04-26..2026-05-27. "
                "Р РµР№С‚РёРЅРі РїРѕРєР°Р·СѓС” РЅРµ С‚С–Р»СЊРєРё РїСЂРёР±СѓС‚РѕРє, Р° Р№ РїСЂР°РІРґРёРІС–СЃС‚СЊ execution: tick > M1 > primary_tf > research engines."
            ),
            style="CardTitle.TLabel",
            wraplength=980,
            justify="left",
        ).grid(row=1, column=0, columnspan=3, sticky="ew", pady=(2, 10))
        ttk.Label(preset_card, text="Preset", style="Body.TLabel").grid(row=2, column=0, sticky="w", pady=(0, 8))
        ttk.Combobox(
            preset_card,
            textvariable=self.control_preset_var,
            values=self._control_preset_choices(),
            state="readonly",
        ).grid(row=2, column=1, sticky="ew", pady=(0, 8), padx=(10, 8))
        ttk.Button(
            preset_card,
            text=self._with_icon("вњ“", "Apply control preset"),
            style="Accent.TButton",
            command=self._apply_control_center_preset,
        ).grid(row=2, column=2, sticky="ew", pady=(0, 8))
        preset_buttons = ttk.Frame(preset_card, style="CardInner.TFrame")
        preset_buttons.grid(row=3, column=0, columnspan=3, sticky="ew")
        for index in range(5):
            preset_buttons.grid_columnconfigure(index, weight=1)
        for index, (preset_key, preset) in enumerate(self._control_center_presets().items()):
            ttk.Button(
                preset_buttons,
                text=str(preset["title"]),
                style="Neutral.TButton",
                command=lambda value=preset_key: self._apply_control_center_preset(value),
            ).grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 8, 0), pady=(0, 4))

        ai_card = make_card(
            3,
            0,
            "1. AI Stack",
            "РЎРїРѕС‡Р°С‚РєСѓ РІРёР±РёСЂР°Р№ СЃС†РµРЅР°СЂС–Р№, РїРѕС‚С–Рј stack family, РїРѕС‚С–Рј preset. Р¦Рµ РіРѕР»РѕРІРЅР° Р»РѕРіС–РєР° РјРѕРґРµР»С–.",
        )
        scenario_values = self._scenario_combo_values()
        preset_values = [preset.key for preset in self.layer_presets]
        control_scenario_combo = add_combo(
            ai_card,
            "Scenario",
            self.stack_scenario_var,
            scenario_values,
            "Р“РѕС‚РѕРІРёР№ РЅР°Р±С–СЂ РїРѕРІРµРґС–РЅРєРё: СЃРїРёСЃРѕРє РІР¶Рµ РІС–РґСЃРѕСЂС‚РѕРІР°РЅРёР№ Р·Р° СЂРµР№С‚РёРЅРіРѕРј. РџСЂРё РІРёР±РѕСЂС– scenario Р°РІС‚РѕРјР°С‚РёС‡РЅРѕ Р·РјС–РЅСЋС” stack family, preset С– РіРѕР»РѕРІРЅС– AI-РѕРїС†С–С—.",
        )
        control_scenario_combo.bind("<<ComboboxSelected>>", self._on_scenario_selected)
        add_combo(
            ai_card,
            "Stack family",
            self.stack_family_var,
            STACK_FAMILY_CHOICES,
            "РЎС–РјРµР№СЃС‚РІРѕ Р°СЂС…С–С‚РµРєС‚СѓСЂРё, Сѓ СЏРєРѕРјСѓ Р±РѕС‚ С€СѓРєР°С” РЅР°С‚СЂРµРЅРѕРІР°РЅСѓ РјРѕРґРµР»СЊ.",
        )
        add_combo(
            ai_card,
            "Layer preset",
            self.layer_preset_var,
            preset_values,
            "РЁРІРёРґРєРёР№ РЅР°Р±С–СЂ layer-С–РІ: core/safe/deep HUD/РµРєСЃРїРµСЂРёРјРµРЅС‚Р°Р»СЊРЅС– Р·Р±С–СЂРєРё.",
        )
        add_combo(
            ai_card,
            "Sequence backend",
            self.sequence_backend_var,
            ("torch_lstm", "multi_arch_stack", "xlstm", "tcn", "patchtst", "tft", "timesnet", "gru"),
            "РЇРєРёР№ sequence-Р±Р»РѕРє Р±РµСЂРµ СѓС‡Р°СЃС‚СЊ Сѓ РїСЂРѕРіРЅРѕР·С–, СЏРєС‰Рѕ РІС–РЅ СѓРІС–РјРєРЅРµРЅРёР№ Сѓ Layers.",
        )
        add_combo(
            ai_card,
            "Foundation mode",
            self.next_gen_foundation_mode_var,
            (
                "all",
                "timesfm_only",
                "chronos_only",
                "chronos2_only",
                "moirai_only",
                "timesfm_chronos",
                "timesfm_chronos2",
                "timesfm_moirai",
                "chronos_moirai",
                "chronos2_moirai",
                "disabled",
            ),
            "РЇРєС– foundation-РјРѕРґРµР»С– РґРѕРґР°РІР°С‚Рё СЏРє Р·РѕРІРЅС–С€РЅС– РѕР·РЅР°РєРё.",
        )
        add_combo(
            ai_card,
            "Advanced router",
            self.next_gen_router_var,
            ("heuristic", "trend_strength", "volatility_balance", "disabled"),
            "РЇРє Р±РѕС‚ РїРµСЂРµРјРёРєР°С” Р»РѕРіС–РєСѓ РїС–Рґ СЂРµР¶РёРј СЂРёРЅРєСѓ.",
        )
        add_check(
            ai_card,
            "Strict risk gate",
            self.next_gen_strict_risk_var,
            "Р”РѕРґР°С‚РєРѕРІРёР№ Р·Р°С…РёСЃРЅРёР№ С„С–Р»СЊС‚СЂ: РєСЂР°С‰Рµ РјРµРЅС€Рµ СѓРіРѕРґ, Р°Р»Рµ РјРµРЅС€Рµ СЃР»Р°Р±РєРёС… РІС…РѕРґС–РІ.",
        )

        risk_card = make_card(
            3,
            1,
            "2. Risk, Period & Entry",
            "Р¦С– РїР°СЂР°РјРµС‚СЂРё РїСЂСЏРјРѕ РІРїР»РёРІР°СЋС‚СЊ РЅР° СЂРѕР·РјС–СЂ РїРѕР·РёС†С–С—, РєС–Р»СЊРєС–СЃС‚СЊ СѓРіРѕРґ С– СЂРµР·СѓР»СЊС‚Р°С‚ Р±РµРєС‚РµСЃС‚Сѓ.",
        )
        add_entry(
            risk_card,
            "Initial deposit",
            self.initial_deposit_var,
            "РЎС‚Р°СЂС‚РѕРІРёР№ Р±Р°Р»Р°РЅСЃ РґР»СЏ Python/MT5 Р±РµРєС‚РµСЃС‚Сѓ, РЅР°РїСЂРёРєР»Р°Рґ 500 Р°Р±Рѕ 160.",
        )
        add_combo(
            risk_card,
            "Backtest engine",
            self.backtest_engine_var,
            ("custom_event", "vectorbt", "backtrader"),
            "custom_event = РЅР°Р№С‚РѕС‡РЅС–С€Рµ Р· SL/TP/trailing. vectorbt = С€РІРёРґРєРёР№ research. backtrader = event-driven research, СЏРєС‰Рѕ РІСЃС‚Р°РЅРѕРІР»РµРЅРёР№ РїР°РєРµС‚.",
        )
        add_combo(
            risk_card,
            "Execution replay",
            self.backtest_execution_mode_var,
            ("m1_replay", "primary_tf", "tick_replay"),
            "m1_replay = СЃРёРіРЅР°Р» РЅР° РІРёР±СЂР°РЅРѕРјСѓ TF, РІРёРєРѕРЅР°РЅРЅСЏ SL/TP/trailing РїРѕ M1. primary_tf = СЃС‚Р°СЂРёР№ С€РІРёРґРєРёР№ proxy. tick_replay РїРѕРєРё Р±РµР·РїРµС‡РЅРёР№ fallback РЅР° M1.",
        )
        add_combo(
            risk_card,
            "Execution TF",
            self.backtest_execution_timeframe_var,
            ("M1", "M5", "M15"),
            "РќРёР¶С‡РёР№ С‚Р°Р№РјС„СЂРµР№Рј РґР»СЏ РІРёРєРѕРЅР°РЅРЅСЏ СѓРіРѕРґРё РІ Python backtest. Р”Р»СЏ СЂРµР°Р»С–СЃС‚РёС‡РЅРѕРіРѕ M15/H1 С‚РµСЃС‚Сѓ Р·Р°Р»РёС€Р°Р№ M1.",
        )
        add_check(
            risk_card,
            "Close on flat signal",
            self.backtest_close_on_flat_var,
            "ON: Python С– MT5 Р·Р°РєСЂРёРІР°СЋС‚СЊ РІС–РґРєСЂРёС‚Сѓ РїРѕР·РёС†С–СЋ, РєРѕР»Рё РјРѕРґРµР»СЊ РґР°Р»Р° 0/flat. Р¦Рµ РґР°С” parity С– Р±С–Р»СЊС€Рµ РєРѕСЂРѕС‚РєРёС… СѓРіРѕРґ. OFF: РїРѕР·РёС†С–СЏ С‚СЂРёРјР°С”С‚СЊСЃСЏ РґРѕ flip/SL/TP/AI Exit.",
        )
        add_entry(
            risk_card,
            "Risk per trade %",
            self.risk_percent_var,
            "РЎРєС–Р»СЊРєРё % Р±Р°Р»Р°РЅСЃСѓ СЂРёР·РёРєСѓРІР°С‚Рё РЅР° РѕРґРЅСѓ СѓРіРѕРґСѓ. 1-2% Р·Р°Р·РІРёС‡Р°Р№ Р±РµР·РїРµС‡РЅС–С€Рµ.",
        )
        add_entry(
            risk_card,
            "Entry confidence",
            self.entry_confidence_threshold_var,
            "РњС–РЅС–РјР°Р»СЊРЅР° РІРїРµРІРЅРµРЅС–СЃС‚СЊ СЃРёРіРЅР°Р»Сѓ РІС–Рґ 0 РґРѕ 1. Р‘С–Р»СЊС€Рµ Р·РЅР°С‡РµРЅРЅСЏ = РјРµРЅС€Рµ, Р°Р»Рµ СЃРёР»СЊРЅС–С€РёС… СѓРіРѕРґ.",
        )
        add_entry(
            risk_card,
            "ML probability threshold",
            self.ml_probability_threshold_var,
            "РџРѕСЂС–Рі Р№РјРѕРІС–СЂРЅРѕСЃС‚С– ML meta-РјРѕРґРµР»С–. РќРёР¶С‡Рµ РїРѕСЂРѕРіСѓ BUY/SELL СЃРёРіРЅР°Р» РїРµСЂРµС‚РІРѕСЂСЋС”С‚СЊСЃСЏ РЅР° HOLD/0.",
        )
        add_entry(
            risk_card,
            "Start date",
            self.start_date_var,
            "РџРѕС‡Р°С‚РѕРє РїРµСЂС–РѕРґСѓ Р±РµРєС‚РµСЃС‚Сѓ Сѓ С„РѕСЂРјР°С‚С– YYYY-MM-DD.",
        )
        add_entry(
            risk_card,
            "End date",
            self.end_date_var,
            "РљС–РЅРµС†СЊ РїРµСЂС–РѕРґСѓ Р±РµРєС‚РµСЃС‚Сѓ Сѓ С„РѕСЂРјР°С‚С– YYYY-MM-DD.",
        )
        add_entry(
            risk_card,
            "Bars",
            self.bars_var,
            "РЎРєС–Р»СЊРєРё РѕСЃС‚Р°РЅРЅС–С… СЃРІС–С‡РѕРє РїС–РґС‚СЏРіСѓРІР°С‚Рё РґР»СЏ Р°РЅР°Р»С–Р·Сѓ С– Р±РµРєС‚РµСЃС‚Сѓ.",
        )
        add_combo(
            risk_card,
            "Lot mode",
            self.lot_mode_var,
            ("Auto", "Fixed"),
            "Auto СЂР°С…СѓС” Р»РѕС‚ РІС–Рґ СЂРёР·РёРєСѓ С– СЃС‚РѕРїР°. Fixed РІРёРєРѕСЂРёСЃС‚РѕРІСѓС” РїРѕР»Рµ Lot size.",
        )
        add_entry(risk_card, "Lot size", self.fixed_lot_var, "Р¤С–РєСЃРѕРІР°РЅРёР№ Р»РѕС‚, СЏРєС‰Рѕ Lot mode = Fixed.")

        protection_card = make_card(
            4,
            0,
            "3. Protection & Live",
            "Р—Р°С…РёСЃС‚ РґРµРїРѕР·РёС‚Сѓ, РѕР±РјРµР¶РµРЅРЅСЏ С‚РѕСЂРіС–РІ С– РїРѕРІРµРґС–РЅРєР° live-СЂРµР¶РёРјСѓ.",
        )
        add_entry(
            protection_card,
            "Daily trade cap",
            self.max_trades_per_day_var,
            "0 = РІРёРјРєРЅРµРЅРѕ. РЇРєС‰Рѕ РїРѕСЃС‚Р°РІРёС‚Рё 3, Р±РѕС‚ РЅРµ РІС–РґРєСЂРёС” Р±С–Р»СЊС€Рµ 3 СѓРіРѕРґ Р·Р° РґРµРЅСЊ.",
        )
        add_entry(
            protection_card,
            "Max DD %",
            self.max_drawdown_percent_var,
            "0 = РІРёРјРєРЅРµРЅРѕ. РЇРєС‰Рѕ РїСЂРѕСЃР°РґРєР° РґРѕСЃСЏРіРЅРµ РїРѕСЂРѕРіСѓ, СЂРёР·РёРє-РјРµРЅРµРґР¶РµСЂ Р·СѓРїРёРЅРёС‚СЊ РЅРѕРІС– РІС…РѕРґРё.",
        )
        add_entry(
            protection_card,
            "Profit-lock trigger %",
            self.profit_lock_trigger_percent_var,
            "0 = РІРёРјРєРЅРµРЅРѕ. Р’РјРёРєР°С” Р·Р°С…РёСЃС‚ РїСЂРёР±СѓС‚РєСѓ РїС–СЃР»СЏ РґРѕСЃСЏРіРЅРµРЅРЅСЏ Р·Р°РґР°РЅРѕРіРѕ СЂРѕСЃС‚Сѓ equity.",
        )
        add_entry(
            protection_card,
            "Profit-lock giveback %",
            self.profit_lock_giveback_percent_var,
            "РЎРєС–Р»СЊРєРё РїСЂРёР±СѓС‚РєСѓ РјРѕР¶РЅР° РІС–РґРґР°С‚Рё РЅР°Р·Р°Рґ РїС–СЃР»СЏ Р°РєС‚РёРІР°С†С–С— profit-lock.",
        )
        add_entry(
            protection_card,
            "Refresh sec",
            self.refresh_var,
            "РЇРє С‡Р°СЃС‚Рѕ live-С†РёРєР» РїРµСЂРµРІС–СЂСЏС” РЅРѕРІС– РґР°РЅС–.",
        )
        add_check(
            protection_card,
            "Dry run orders",
            self.dry_run_var,
            "РЎРёРіРЅР°Р»Рё СЂР°С…СѓСЋС‚СЊСЃСЏ, Р°Р»Рµ СЂРµР°Р»СЊРЅС– РѕСЂРґРµСЂРё РЅРµ РІС–РґРїСЂР°РІР»СЏСЋС‚СЊСЃСЏ.",
        )
        add_check(
            protection_card,
            "Live entry only on new bar",
            self.live_entry_on_new_bar_var,
            "Р’С…С–Рґ С‚С–Р»СЊРєРё РїС–СЃР»СЏ Р·Р°РєСЂРёС‚С‚СЏ РЅРѕРІРѕС— СЃРІС–С‡РєРё, С‰РѕР± РЅРµ Р»РѕРІРёС‚Рё С€СѓРј РІСЃРµСЂРµРґРёРЅС– Р±Р°СЂСѓ.",
        )
        add_check(
            protection_card,
            "Enforce live market hours",
            self.live_market_hours_enforced_var,
            "РЇРєС‰Рѕ СѓРІС–РјРєРЅРµРЅРѕ, live РЅРµ РІС–РґРєСЂРёРІР°С” РЅРѕРІС– СѓРіРѕРґРё РІ Р·Р°С…РёСЃРЅРµ РІС–РєРЅРѕ Р·Р°РєСЂРёС‚С‚СЏ/СЂРѕР»РѕРІРµСЂСѓ. Р”Р»СЏ BTC/crypto Р·Р°Р·РІРёС‡Р°Р№ РІРёРјРёРєР°СЋС‚СЊ, Р±Рѕ СЂРёРЅРѕРє 24/7.",
        )
        add_check(
            protection_card,
            "Manage open trades intra-bar",
            self.live_manage_intrabar_var,
            "Р”РѕР·РІРѕР»СЏС” РєРµСЂСѓРІР°С‚Рё РІС–РґРєСЂРёС‚РёРјРё РїРѕР·РёС†С–СЏРјРё РјС–Р¶ Р·Р°РєСЂРёС‚С‚СЏРј СЃРІС–С‡РѕРє.",
        )
        add_check(
            protection_card,
            "Auto reconnect + resume live",
            self.auto_resume_live_after_disconnect_var,
            "РџС–СЃР»СЏ РєРѕСЂРѕС‚РєРѕРіРѕ Р·Р±РѕСЋ С–РЅС‚РµСЂРЅРµС‚Сѓ Р±РѕС‚ РїРµСЂРµРїС–РґРєР»СЋС‡РёС‚СЊСЃСЏ РґРѕ MT5 С– РІС–РґРЅРѕРІРёС‚СЊ live Р· РѕСЃС‚Р°РЅРЅС–РјРё РЅР°Р»Р°С€С‚СѓРІР°РЅРЅСЏРјРё.",
        )
        add_check(
            protection_card,
            "Windows startup resume",
            self.auto_launch_and_resume_live_on_windows_startup_var,
            "Р”РѕРґР°С” РїСЂРѕРіСЂР°РјСѓ РІ Р°РІС‚РѕР·Р°РїСѓСЃРє Windows С– РІС–РґРЅРѕРІР»СЋС” РѕСЃС‚Р°РЅРЅС–Р№ live-СЃРёРјРІРѕР» РїС–СЃР»СЏ Р·Р°РїСѓСЃРєСѓ.",
        )

        self.winrate_filters_panel.build(
            content=content,
            make_card=make_card,
            add_check=add_check,
            add_entry=add_entry,
            add_combo=add_combo,
        )

        ai_exit_card = ttk.Frame(content, style="Card.TFrame", padding=14)
        ai_exit_card.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        for column in range(6):
            ai_exit_card.grid_columnconfigure(column, weight=1)
        ttk.Label(ai_exit_card, text="5. AI Exit Controls", style="CardValue.TLabel").grid(
            row=0, column=0, columnspan=6, sticky="w"
        )
        ttk.Label(
            ai_exit_card,
            text=(
                "AI Exit РѕРєСЂРµРјРѕ РєРµСЂСѓС” С„С–Р»СЊС‚СЂРѕРј РІС…РѕРґСѓ С– СЂР°РЅРЅС–Рј РІРёС…РѕРґРѕРј. Р”Р»СЏ BTC Р·Р°Р·РІРёС‡Р°Р№ РїРѕС‡РёРЅР°Р№ Р· Exit only Р°Р±Рѕ Soft BTC, "
                "РїРѕС‚С–Рј РїРѕСЂС–РІРЅСЋР№ Сѓ backtest Р· OFF."
            ),
            style="CardTitle.TLabel",
            wraplength=980,
            justify="left",
        ).grid(row=1, column=0, columnspan=6, sticky="ew", pady=(2, 10))
        ttk.Label(ai_exit_card, text="Preset", style="Body.TLabel").grid(row=2, column=0, sticky="w", pady=(0, 8))
        ttk.Combobox(
            ai_exit_card,
            textvariable=self.ai_exit_preset_var,
            values=self._ai_exit_preset_choices(),
            state="readonly",
        ).grid(row=2, column=1, columnspan=3, sticky="ew", pady=(0, 8), padx=(8, 8))
        ttk.Button(
            ai_exit_card,
            text=self._with_icon("вњ“", "Apply AI Exit preset"),
            style="Neutral.TButton",
            command=self._apply_ai_exit_preset,
        ).grid(row=2, column=4, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Checkbutton(
            ai_exit_card, text="AI Exit Layer ON", variable=self.layer_toggle_vars["enable_ai_exit_layer"]
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Checkbutton(ai_exit_card, text="Entry gate", variable=self.ai_exit_entry_gate_var).grid(
            row=3, column=2, columnspan=2, sticky="w", pady=(0, 8)
        )
        ttk.Checkbutton(ai_exit_card, text="Close management", variable=self.ai_exit_close_management_var).grid(
            row=3, column=4, columnspan=2, sticky="w", pady=(0, 8)
        )
        ai_exit_fields = (
            (
                "Horizon bars",
                self.ai_exit_horizon_bars_var,
                "СЃРєС–Р»СЊРєРё СЃРІС–С‡РѕРє РІРїРµСЂРµРґ РІС‡РёС‚СЊСЃСЏ Р±Р°С‡РёС‚Рё AI Exit",
            ),
            ("Entry hold", self.ai_exit_entry_hold_threshold_var, "РїРѕСЂС–Рі Р±Р»РѕРєСѓРІР°РЅРЅСЏ РІС…РѕРґСѓ"),
            ("Close", self.ai_exit_close_threshold_var, "РїРѕСЂС–Рі СЂР°РЅРЅСЊРѕРіРѕ РІРёС…РѕРґСѓ"),
            ("Force close", self.ai_exit_force_close_threshold_var, "СЃРёР»СЊРЅРёР№ СЃРёРіРЅР°Р» Р·Р°РєСЂРёС‚С‚СЏ"),
            (
                "Min profit ATR",
                self.ai_exit_min_profit_atr_var,
                "РјС–РЅС–РјР°Р»СЊРЅРёР№ РїСЂРёР±СѓС‚РѕРє РґР»СЏ Рј'СЏРєРѕРіРѕ СЂР°РЅРЅСЊРѕРіРѕ РІРёС…РѕРґСѓ",
            ),
        )
        for index, (label, variable, hint) in enumerate(ai_exit_fields):
            column = index % 3
            row = 4 + (index // 3) * 2
            ttk.Label(ai_exit_card, text=label, style="Body.TLabel").grid(
                row=row, column=column * 2, sticky="w", pady=(0, 6)
            )
            ttk.Entry(ai_exit_card, textvariable=variable, width=12).grid(
                row=row, column=column * 2 + 1, sticky="ew", pady=(0, 6), padx=(6, 12)
            )
            ttk.Label(ai_exit_card, text=hint, style="CardTitle.TLabel", wraplength=260).grid(
                row=row + 1, column=column * 2, columnspan=2, sticky="w", pady=(0, 8)
            )

        actions = ttk.Frame(content, style="Card.TFrame", padding=14)
        actions.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        for index in range(5):
            actions.grid_columnconfigure(index, weight=1)
        ttk.Button(
            actions,
            text=self._with_icon("вњ“", "Save controls"),
            style="Accent.TButton",
            command=self._save_control_center_settings,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions,
            text=self._with_icon("в—‰", "Apply scenario"),
            style="Neutral.TButton",
            command=self._apply_selected_scenario,
        ).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions,
            text=self._with_icon("в–Ј", "Apply preset"),
            style="Neutral.TButton",
            command=self._apply_selected_preset,
        ).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions, text=self._with_icon("в–¤", "Run backtest"), style="Neutral.TButton", command=self._run_backtest
        ).grid(row=0, column=3, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions, text=self._with_icon("в–¶", "Start live"), style="Success.TButton", command=self._start_live
        ).grid(row=0, column=4, sticky="ew")
