from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, TYPE_CHECKING

import MetaTrader5 as mt5

from mt5_connector import MT5Connector, OrderResponse
from risk_manager import ProtectionLevels, RiskManager

if TYPE_CHECKING:
    from signal_engine import SignalDecision


@dataclass(slots=True)
class TradeActionResult:
    action: str
    success: bool
    message: str
    volume: float = 0.0
    price: float = 0.0
    sl: float = 0.0
    tp: float = 0.0


class TradeManager:
    def __init__(
        self,
        connector: MT5Connector,
        risk_manager: RiskManager,
        dry_run: bool = True,
    ) -> None:
        self.connector = connector
        self.risk_manager = risk_manager
        self.dry_run = dry_run
        self.logger = logging.getLogger(self.__class__.__name__)

    def _position_side(self, position: Any) -> int:
        return 1 if position.type == mt5.POSITION_TYPE_BUY else -1

    def _entry_from_tick(self, symbol: str, side: int) -> float:
        tick = self.connector.latest_tick(symbol)
        return float(tick.ask if side > 0 else tick.bid)

    def _simulate(self, action: str, message: str, price: float = 0.0, volume: float = 0.0, sl: float = 0.0, tp: float = 0.0) -> TradeActionResult:
        self.logger.info("DRY RUN %s: %s", action, message)
        return TradeActionResult(action=action, success=True, message=f"DRY RUN: {message}", price=price, volume=volume, sl=sl, tp=tp)

    def _open_trade(
        self,
        decision: SignalDecision,
        protection: ProtectionLevels,
    ) -> TradeActionResult:
        account_info = self.connector.account_info()
        symbol_info = self.connector.symbol_info(decision.symbol)
        entry_price = self._entry_from_tick(decision.symbol, decision.final_signal)
        risk_multiplier = self.risk_manager.risk_budget_multiplier(
            model_profile=decision.model_profile,
            model_confidence=decision.model_confidence,
            model_agreement=decision.model_agreement,
        )
        risk_multiplier *= max(0.10, float(getattr(decision, "rl_risk_fraction", 1.0) or 1.0))
        volume = self.risk_manager.calculate_position_size(
            balance=float(account_info.balance),
            symbol_info=symbol_info,
            entry_price=entry_price,
            stop_loss=protection.stop_loss,
            risk_multiplier=risk_multiplier,
        )
        if volume <= 0:
            return TradeActionResult(action="OPEN", success=False, message="Calculated volume is zero")
        if self.dry_run:
            return self._simulate(
                action="OPEN",
                message=f"{decision.action} {decision.symbol}",
                price=entry_price,
                volume=volume,
                sl=protection.stop_loss,
                tp=protection.take_profit,
            )

        response = self.connector.open_position(
            symbol=decision.symbol,
            side=decision.action.lower(),
            volume=volume,
            sl=protection.stop_loss,
            tp=protection.take_profit,
            comment=(
                f"{decision.strategy_name}"
                f"-p{decision.ml_probability:.2f}"
                f"-rf{decision.rl_risk_fraction:.2f}"
            ),
        )
        if response.success:
            self.risk_manager.register_trade(datetime.now(timezone.utc).date())
        return self._order_response_to_action("OPEN", response, volume, entry_price, protection.stop_loss, protection.take_profit)

    def _close_trade(self, position: Any, reason: str) -> TradeActionResult:
        if self.dry_run:
            return self._simulate(action="CLOSE", message=f"{position.symbol} ticket={position.ticket} {reason}")
        response = self.connector.close_position(position, comment=reason)
        return self._order_response_to_action("CLOSE", response)

    def _modify_trade(self, position: Any, sl: float, tp: float, reason: str) -> TradeActionResult:
        if self.dry_run:
            return self._simulate(action="MODIFY", message=f"{position.symbol} ticket={position.ticket} {reason}", sl=sl, tp=tp)
        response = self.connector.order_modify(position, sl=sl, tp=tp, comment=reason)
        return self._order_response_to_action("MODIFY", response, sl=sl, tp=tp)

    def _order_response_to_action(
        self,
        action: str,
        response: OrderResponse,
        volume: float = 0.0,
        price: float = 0.0,
        sl: float = 0.0,
        tp: float = 0.0,
    ) -> TradeActionResult:
        return TradeActionResult(
            action=action,
            success=response.success,
            message=response.message or str(response.retcode),
            volume=volume,
            price=price,
            sl=sl,
            tp=tp,
        )

    def process_signal(
        self,
        decision: SignalDecision,
        latest_row: Any,
        allow_entry: bool = True,
    ) -> list[TradeActionResult]:
        positions = self.connector.positions_get(symbol=decision.symbol)
        actions: list[TradeActionResult] = []
        account = self.connector.account_info()
        can_trade, reason = self.risk_manager.can_trade(
            equity=float(account.equity),
            current_day=datetime.now(timezone.utc).date(),
        )

        if not positions and decision.final_signal != 0 and can_trade:
            if not allow_entry:
                actions.append(
                    TradeActionResult(
                        action="WAIT",
                        success=False,
                        message="Entry blocked until a new closed bar is available",
                    )
                )
                return actions
            entry_confidence_threshold = max(float(getattr(self.risk_manager, "entry_confidence_threshold", 0.18) or 0.18), 0.0)
            if decision.model_confidence < entry_confidence_threshold:
                actions.append(TradeActionResult(action="SKIP", success=False, message="Confidence below entry threshold"))
                return actions
            entry_price = self._entry_from_tick(decision.symbol, decision.final_signal)
            protection = self.risk_manager.initial_protection(
                side=decision.final_signal,
                entry_price=entry_price,
                atr=decision.atr,
                regime=decision.market_regime,
                model_profile=decision.model_profile,
                model_confidence=decision.model_confidence,
                model_agreement=decision.model_agreement,
            )
            actions.append(self._open_trade(decision, protection))
            return actions

        if not positions:
            if not can_trade:
                actions.append(TradeActionResult(action="SKIP", success=False, message=reason))
            return actions

        market_price = float(latest_row["close"])
        for position in positions:
            side = self._position_side(position)
            if decision.final_signal != 0 and decision.final_signal != side:
                actions.append(self._close_trade(position, reason="signal_flip"))
                continue
            if (
                bool(getattr(self.risk_manager, "ai_exit_close_management_enabled", True))
                and getattr(self.risk_manager, "ai_exit_close_threshold", 0.0) > 0
            ):
                hold_probability = (
                    float(decision.ai_exit_buy_hold_probability)
                    if side > 0
                    else float(decision.ai_exit_sell_hold_probability)
                )
                profit_atr = 0.0
                if decision.atr > 0:
                    profit_atr = side * (market_price - float(position.price_open)) / decision.atr
                if hold_probability < float(self.risk_manager.ai_exit_close_threshold) and (
                    profit_atr >= float(self.risk_manager.ai_exit_min_profit_atr)
                    or hold_probability < float(self.risk_manager.ai_exit_force_close_threshold)
                    or decision.final_signal == 0
                ):
                    actions.append(self._close_trade(position, reason="ai_exit"))
                    continue
            new_sl = self.risk_manager.trailing_stop(
                side=side,
                entry_price=float(position.price_open),
                market_price=market_price,
                current_sl=float(position.sl),
                atr=decision.atr,
                model_profile=decision.model_profile,
                model_confidence=decision.model_confidence,
            )
            new_tp = self.risk_manager.dynamic_take_profit(
                side=side,
                market_price=market_price,
                entry_price=float(position.price_open),
                current_tp=float(position.tp),
                atr=decision.atr,
                regime=decision.market_regime,
                signal_strength=decision.signal_strength,
                model_profile=decision.model_profile,
                model_confidence=decision.model_confidence,
            )
            point = float(getattr(self.connector.symbol_info(decision.symbol), "point", 0.0001))
            sl_changed = abs(new_sl - float(position.sl)) > point * 3
            tp_changed = abs(new_tp - float(position.tp)) > point * 3
            if sl_changed or tp_changed:
                actions.append(self._modify_trade(position, new_sl, new_tp, reason="dynamic_sltp"))
        return actions

    def position_snapshot(self, symbol: str | None = None) -> list[dict[str, Any]]:
        positions = self.connector.positions_get(symbol=symbol)
        snapshots: list[dict[str, Any]] = []
        for position in positions:
            snapshots.append(
                {
                    "ticket": position.ticket,
                    "symbol": position.symbol,
                    "side": "BUY" if self._position_side(position) > 0 else "SELL",
                    "volume": float(position.volume),
                    "price_open": float(position.price_open),
                    "sl": float(position.sl),
                    "tp": float(position.tp),
                    "profit": float(position.profit),
                }
            )
        return snapshots
