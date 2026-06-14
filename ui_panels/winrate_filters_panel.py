from __future__ import annotations

from typing import Any, Callable


class WinrateFiltersPanel:
    """Builds the winrate filter control card."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def build(
        self,
        *,
        content: Any,
        make_card: Callable[..., Any],
        add_check: Callable[..., Any],
        add_entry: Callable[..., Any],
        add_combo: Callable[..., Any],
    ) -> None:
        self = self.app
        filters_card = make_card(
            4,
            1,
            "4. Winrate Filters",
            "Це останні фільтри, які ми додали для підвищення winrate: блокування слабких BUY і SELL при ведмежому розвороті.",
        )
        add_check(filters_card, "Countertrend BUY filter", self.countertrend_buy_filter_enabled_var, "Блокує BUY, якщо золото падає на M15/H1, а впевненість сигналу слабка.")
        add_entry(filters_card, "BUY confidence ceiling", self.countertrend_buy_confidence_ceiling_var, "BUY нижче або близько цього порогу може бути заблокований як контртрендовий.")
        add_entry(filters_card, "BUY M15 drop ATR", self.countertrend_buy_m15_drop_atr_var, "Наскільки сильно M15 має впасти в ATR-одиницях, щоб BUY вважався небезпечним.")
        add_entry(filters_card, "BUY H1 drop ATR", self.countertrend_buy_h1_drop_atr_var, "Підтвердження падіння на H1. Більше значення = фільтр суворіший.")
        add_entry(filters_card, "BUY ATR expansion", self.countertrend_buy_atr_expansion_var, "Поріг розширення волатильності. Коли ATR росте, слабкий BUY небезпечніший.")
        add_check(filters_card, "Bearish reversal SELL", self.bearish_reversal_sell_enabled_var, "Дозволяє боту перейти в SELL, якщо умови явно ведмежі, навіть коли базовий сигнал слабкий.")
        add_entry(filters_card, "SELL min score", self.bearish_reversal_sell_min_score_var, "Скільки ведмежих умов має зійтися. Більше = менше SELL, але вони чистіші.")
        add_entry(filters_card, "SELL M15 drop ATR", self.bearish_reversal_sell_m15_drop_atr_var, "Сила падіння M15 для активації bearish SELL.")
        add_entry(filters_card, "SELL H1 drop ATR", self.bearish_reversal_sell_h1_drop_atr_var, "Сила падіння H1 для підтвердження bearish SELL.")
        add_entry(filters_card, "SELL ATR expansion", self.bearish_reversal_sell_atr_expansion_var, "Поріг волатильності для ведмежого розвороту.")
        add_check(filters_card, "Top-down gate", self.top_down_gate_enabled_var, "Фільтр входів за узгодженням старших TF. OFF не змінює сигнали; Audit тільки рахує вплив.")
        add_combo(filters_card, "Top-down mode", self.top_down_gate_mode_var, ("audit", "soft", "strict", "disabled"), "audit = тільки діагностика; soft = мінімальна згода; strict = усі TF мають збігтися.")
        add_entry(filters_card, "Top-down TFs", self.top_down_gate_timeframes_var, "Список старших TF через кому, наприклад D1,H4,H1.")
        add_entry(filters_card, "Min agreement", self.top_down_gate_min_agreement_var, "Для soft-режиму: скільки TF мають збігтися з напрямком входу.")

