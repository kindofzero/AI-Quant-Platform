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
                "Тут зібрані головні параметри бота: AI-сценарій, ризик, період бектесту, "
                "live-поведінка і фільтри, які напряму впливають на відкриття угод."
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
                "5 готових наборів з рейтингом за останнім audit 2026-04-26..2026-05-27. "
                "Рейтинг показує не тільки прибуток, а й правдивість execution: tick > M1 > primary_tf > research engines."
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
            text=self._with_icon("✓", "Apply control preset"),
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
            "Спочатку вибирай сценарій, потім stack family, потім preset. Це головна логіка моделі.",
        )
        scenario_values = self._scenario_combo_values()
        preset_values = [preset.key for preset in self.layer_presets]
        control_scenario_combo = add_combo(
            ai_card,
            "Scenario",
            self.stack_scenario_var,
            scenario_values,
            "Готовий набір поведінки: список вже відсортований за рейтингом. При виборі scenario автоматично змінює stack family, preset і головні AI-опції.",
        )
        control_scenario_combo.bind("<<ComboboxSelected>>", self._on_scenario_selected)
        add_combo(
            ai_card,
            "Stack family",
            self.stack_family_var,
            STACK_FAMILY_CHOICES,
            "Сімейство архітектури, у якому бот шукає натреновану модель.",
        )
        add_combo(
            ai_card,
            "Layer preset",
            self.layer_preset_var,
            preset_values,
            "Швидкий набір layer-ів: core/safe/deep HUD/експериментальні збірки.",
        )
        add_combo(
            ai_card,
            "Sequence backend",
            self.sequence_backend_var,
            ("torch_lstm", "multi_arch_stack", "xlstm", "tcn", "patchtst", "tft", "timesnet", "gru"),
            "Який sequence-блок бере участь у прогнозі, якщо він увімкнений у Layers.",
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
            "Які foundation-моделі додавати як зовнішні ознаки.",
        )
        add_combo(
            ai_card,
            "Advanced router",
            self.next_gen_router_var,
            ("heuristic", "trend_strength", "volatility_balance", "disabled"),
            "Як бот перемикає логіку під режим ринку.",
        )
        add_check(
            ai_card,
            "Strict risk gate",
            self.next_gen_strict_risk_var,
            "Додатковий захисний фільтр: краще менше угод, але менше слабких входів.",
        )

        risk_card = make_card(
            3,
            1,
            "2. Risk, Period & Entry",
            "Ці параметри прямо впливають на розмір позиції, кількість угод і результат бектесту.",
        )
        add_entry(
            risk_card,
            "Initial deposit",
            self.initial_deposit_var,
            "Стартовий баланс для Python/MT5 бектесту, наприклад 500 або 160.",
        )
        add_combo(
            risk_card,
            "Backtest engine",
            self.backtest_engine_var,
            ("custom_event", "vectorbt", "backtrader"),
            "custom_event = найточніше з SL/TP/trailing. vectorbt = швидкий research. backtrader = event-driven research, якщо встановлений пакет.",
        )
        add_combo(
            risk_card,
            "Execution replay",
            self.backtest_execution_mode_var,
            ("m1_replay", "primary_tf", "tick_replay"),
            "m1_replay = сигнал на вибраному TF, виконання SL/TP/trailing по M1. primary_tf = старий швидкий proxy. tick_replay поки безпечний fallback на M1.",
        )
        add_combo(
            risk_card,
            "Execution TF",
            self.backtest_execution_timeframe_var,
            ("M1", "M5", "M15"),
            "Нижчий таймфрейм для виконання угоди в Python backtest. Для реалістичного M15/H1 тесту залишай M1.",
        )
        add_check(
            risk_card,
            "Close on flat signal",
            self.backtest_close_on_flat_var,
            "ON: Python і MT5 закривають відкриту позицію, коли модель дала 0/flat. Це дає parity і більше коротких угод. OFF: позиція тримається до flip/SL/TP/AI Exit.",
        )
        add_entry(
            risk_card,
            "Risk per trade %",
            self.risk_percent_var,
            "Скільки % балансу ризикувати на одну угоду. 1-2% зазвичай безпечніше.",
        )
        add_entry(
            risk_card,
            "Entry confidence",
            self.entry_confidence_threshold_var,
            "Мінімальна впевненість сигналу від 0 до 1. Більше значення = менше, але сильніших угод.",
        )
        add_entry(
            risk_card,
            "ML probability threshold",
            self.ml_probability_threshold_var,
            "Поріг ймовірності ML meta-моделі. Нижче порогу BUY/SELL сигнал перетворюється на HOLD/0.",
        )
        add_entry(
            risk_card,
            "Start date",
            self.start_date_var,
            "Початок періоду бектесту у форматі YYYY-MM-DD.",
        )
        add_entry(
            risk_card,
            "End date",
            self.end_date_var,
            "Кінець періоду бектесту у форматі YYYY-MM-DD.",
        )
        add_entry(
            risk_card,
            "Bars",
            self.bars_var,
            "Скільки останніх свічок підтягувати для аналізу і бектесту.",
        )
        add_combo(
            risk_card,
            "Lot mode",
            self.lot_mode_var,
            ("Auto", "Fixed"),
            "Auto рахує лот від ризику і стопа. Fixed використовує поле Lot size.",
        )
        add_entry(risk_card, "Lot size", self.fixed_lot_var, "Фіксований лот, якщо Lot mode = Fixed.")

        protection_card = make_card(
            4,
            0,
            "3. Protection & Live",
            "Захист депозиту, обмеження торгів і поведінка live-режиму.",
        )
        add_entry(
            protection_card,
            "Daily trade cap",
            self.max_trades_per_day_var,
            "0 = вимкнено. Якщо поставити 3, бот не відкриє більше 3 угод за день.",
        )
        add_entry(
            protection_card,
            "Max DD %",
            self.max_drawdown_percent_var,
            "0 = вимкнено. Якщо просадка досягне порогу, ризик-менеджер зупинить нові входи.",
        )
        add_entry(
            protection_card,
            "Profit-lock trigger %",
            self.profit_lock_trigger_percent_var,
            "0 = вимкнено. Вмикає захист прибутку після досягнення заданого росту equity.",
        )
        add_entry(
            protection_card,
            "Profit-lock giveback %",
            self.profit_lock_giveback_percent_var,
            "Скільки прибутку можна віддати назад після активації profit-lock.",
        )
        add_entry(
            protection_card,
            "Refresh sec",
            self.refresh_var,
            "Як часто live-цикл перевіряє нові дані.",
        )
        add_check(
            protection_card,
            "Dry run orders",
            self.dry_run_var,
            "Сигнали рахуються, але реальні ордери не відправляються.",
        )
        add_check(
            protection_card,
            "Live entry only on new bar",
            self.live_entry_on_new_bar_var,
            "Вхід тільки після закриття нової свічки, щоб не ловити шум всередині бару.",
        )
        add_check(
            protection_card,
            "Enforce live market hours",
            self.live_market_hours_enforced_var,
            "Якщо увімкнено, live не відкриває нові угоди в захисне вікно закриття/роловеру. Для BTC/crypto зазвичай вимикають, бо ринок 24/7.",
        )
        add_check(
            protection_card,
            "Manage open trades intra-bar",
            self.live_manage_intrabar_var,
            "Дозволяє керувати відкритими позиціями між закриттям свічок.",
        )
        add_check(
            protection_card,
            "Auto reconnect + resume live",
            self.auto_resume_live_after_disconnect_var,
            "Після короткого збою інтернету бот перепідключиться до MT5 і відновить live з останніми налаштуваннями.",
        )
        add_check(
            protection_card,
            "Windows startup resume",
            self.auto_launch_and_resume_live_on_windows_startup_var,
            "Додає програму в автозапуск Windows і відновлює останній live-символ після запуску.",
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
                "AI Exit окремо керує фільтром входу і раннім виходом. Для BTC зазвичай починай з Exit only або Soft BTC, "
                "потім порівнюй у backtest з OFF."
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
            text=self._with_icon("✓", "Apply AI Exit preset"),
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
                "скільки свічок вперед вчиться бачити AI Exit",
            ),
            ("Entry hold", self.ai_exit_entry_hold_threshold_var, "поріг блокування входу"),
            ("Close", self.ai_exit_close_threshold_var, "поріг раннього виходу"),
            ("Force close", self.ai_exit_force_close_threshold_var, "сильний сигнал закриття"),
            (
                "Min profit ATR",
                self.ai_exit_min_profit_atr_var,
                "мінімальний прибуток для м'якого раннього виходу",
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
            text=self._with_icon("✓", "Save controls"),
            style="Accent.TButton",
            command=self._save_control_center_settings,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions,
            text=self._with_icon("◉", "Apply scenario"),
            style="Neutral.TButton",
            command=self._apply_selected_scenario,
        ).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions,
            text=self._with_icon("▣", "Apply preset"),
            style="Neutral.TButton",
            command=self._apply_selected_preset,
        ).grid(row=0, column=2, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions, text=self._with_icon("▤", "Run backtest"), style="Neutral.TButton", command=self._run_backtest
        ).grid(row=0, column=3, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions, text=self._with_icon("▶", "Start live"), style="Success.TButton", command=self._start_live
        ).grid(row=0, column=4, sticky="ew")
