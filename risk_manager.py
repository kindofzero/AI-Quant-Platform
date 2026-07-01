from __future__ import annotations

import logging
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ProtectionLevels:
    stop_loss: float
    take_profit: float


class RiskManager:
    def __init__(
        self,
        risk_per_trade: float = 0.015,
        max_drawdown: float = 0.15,
        profit_lock_trigger: float = 0.0,
        profit_lock_giveback: float = 0.0,
        max_trades_per_day: int = 5,
        atr_stop_multiple: float = 1.55,
        take_profit_multiple: float = 2.2,
        entry_confidence_threshold: float = 0.30,
        ai_exit_entry_gate_enabled: bool = True,
        ai_exit_close_management_enabled: bool = True,
        ai_exit_entry_hold_threshold: float = 0.52,
        ai_exit_close_threshold: float = 0.42,
        ai_exit_force_close_threshold: float = 0.25,
        ai_exit_min_profit_atr: float = 0.25,
        max_consecutive_losses: int = 3,
        daily_loss_limit: float = 0.02,
    ) -> None:
        self.risk_per_trade = risk_per_trade
        self.max_drawdown = max_drawdown
        self.profit_lock_trigger = profit_lock_trigger
        self.profit_lock_giveback = profit_lock_giveback
        self.max_trades_per_day = max_trades_per_day
        self.atr_stop_multiple = atr_stop_multiple
        self.take_profit_multiple = take_profit_multiple
        self.entry_confidence_threshold = entry_confidence_threshold
        self.ai_exit_entry_gate_enabled = ai_exit_entry_gate_enabled
        self.ai_exit_close_management_enabled = ai_exit_close_management_enabled
        self.ai_exit_entry_hold_threshold = ai_exit_entry_hold_threshold
        self.ai_exit_close_threshold = ai_exit_close_threshold
        self.ai_exit_force_close_threshold = ai_exit_force_close_threshold
        self.ai_exit_min_profit_atr = ai_exit_min_profit_atr
        self.max_consecutive_losses = max_consecutive_losses
        self.daily_loss_limit = daily_loss_limit
        self.starting_equity = 0.0
        self.peak_equity = 0.0
        self.profit_lock_armed = False
        self.daily_trades: defaultdict[date, int] = defaultdict(int)
        self.consecutive_losses = 0
        self.daily_pnl: defaultdict[date, float] = defaultdict(float)

    def reset_state(self, starting_equity: float | None = None) -> None:
        initial_equity = max(float(starting_equity or 0.0), 0.0)
        self.starting_equity = initial_equity
        self.peak_equity = initial_equity
        self.profit_lock_armed = False
        self.daily_trades = defaultdict(int)
        self.consecutive_losses = 0
        self.daily_pnl = defaultdict(float)

    def equity_protection_reason(self, equity: float) -> str:
        equity_value = max(float(equity), 0.0)
        if self.starting_equity <= 0 and equity_value > 0:
            self.starting_equity = equity_value
        reference_start = max(self.starting_equity, 0.0)
        self.peak_equity = max(self.peak_equity, equity_value, reference_start)

        if self.max_drawdown > 0 and self.peak_equity > 0:
            drawdown = (self.peak_equity - equity_value) / self.peak_equity
            if drawdown >= self.max_drawdown:
                return f"Max drawdown reached: {drawdown:.2%}"

        if self.profit_lock_trigger > 0 and self.profit_lock_giveback > 0 and self.starting_equity > 0:
            peak_profit = self.peak_equity - self.starting_equity
            current_profit = equity_value - self.starting_equity
            trigger_profit = self.starting_equity * self.profit_lock_trigger
            if peak_profit >= trigger_profit > 0:
                self.profit_lock_armed = True
            if self.profit_lock_armed and peak_profit > 0:
                giveback_ratio = (peak_profit - current_profit) / peak_profit
                if giveback_ratio >= self.profit_lock_giveback:
                    return (
                        f"Profit lock hit: gave back {giveback_ratio:.2%} "
                        f"after peak profit {(peak_profit / self.starting_equity):.2%}"
                    )

        return ""

    def risk_budget_multiplier(
        self,
        model_profile: str = "default",
        model_confidence: float = 0.5,
        model_agreement: float = 0.5,
    ) -> float:
        confidence = max(0.0, min(float(model_confidence), 1.0))
        agreement = max(0.0, min(float(model_agreement), 1.0))
        if str(model_profile).startswith("next_gen"):
            multiplier = 0.22 + 0.85 * confidence * max(agreement, 0.20)
            if "strict_risk" in str(model_profile):
                multiplier *= 0.72
            return max(0.15, min(multiplier, 0.90))
        if not str(model_profile).startswith("deep_stack"):
            return 1.0
        multiplier = 0.35 + 1.1 * confidence * max(agreement, 0.25)
        return max(0.30, min(multiplier, 1.20))

    def can_trade(self, equity: float, current_day: date) -> tuple[bool, str]:
        protection_reason = self.equity_protection_reason(equity)
        if protection_reason:
            return False, protection_reason
        if self.max_trades_per_day > 0 and self.daily_trades[current_day] >= self.max_trades_per_day:
            return False, f"Daily trade cap reached: {self.daily_trades[current_day]}"
        if self.max_consecutive_losses > 0 and self.consecutive_losses >= self.max_consecutive_losses:
            return False, f"Consecutive loss limit hit: {self.consecutive_losses}"
        if self.daily_loss_limit > 0 and self.starting_equity > 0:
            daily_loss = self.daily_pnl[current_day]
            if daily_loss <= -(self.starting_equity * self.daily_loss_limit):
                return False, f"Daily loss limit hit: ${daily_loss:.2f}"
        return True, "OK"

    def register_trade(self, trade_day: date) -> None:
        self.daily_trades[trade_day] += 1

    def record_trade_result(self, trade_day: date, pnl: float) -> None:
        self.daily_pnl[trade_day] += pnl
        if pnl < 0:
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0

    def initial_protection(
        self,
        side: int,
        entry_price: float,
        atr: float,
        regime: str,
        model_profile: str = "default",
        model_confidence: float = 0.5,
        model_agreement: float = 0.5,
    ) -> ProtectionLevels:
        confidence = max(0.0, min(float(model_confidence), 1.0))
        agreement = max(0.0, min(float(model_agreement), 1.0))
        stop_multiple = self.atr_stop_multiple * (1.2 if regime == "high_volatility" else 1.0)
        tp_multiple = self.take_profit_multiple * (
            1.15 if regime == "trend" else 0.9 if regime == "mean_reversion" else 1.0
        )
        if str(model_profile).startswith("next_gen"):
            stop_multiple *= 1.12 - min(confidence, 0.85) * 0.10
            tp_multiple *= 0.82 + confidence * 0.28
            if "strict_risk" in str(model_profile):
                stop_multiple *= 1.08
                tp_multiple *= 0.88
            if agreement < 0.58:
                stop_multiple *= 1.05
                tp_multiple *= 0.90
        elif str(model_profile).startswith("deep_stack"):
            stop_multiple *= 1.08 - min(confidence, 0.8) * 0.18
            tp_multiple *= 0.90 + confidence * 0.45
            if agreement < 0.55:
                stop_multiple *= 1.04
                tp_multiple *= 0.92
        stop_distance = atr * stop_multiple
        take_distance = atr * tp_multiple
        if side > 0:
            return ProtectionLevels(
                stop_loss=entry_price - stop_distance,
                take_profit=entry_price + take_distance,
            )
        return ProtectionLevels(
            stop_loss=entry_price + stop_distance,
            take_profit=entry_price - take_distance,
        )

    def trailing_stop(
        self,
        side: int,
        entry_price: float,
        market_price: float,
        current_sl: float,
        atr: float,
        model_profile: str = "default",
        model_confidence: float = 0.5,
    ) -> float:
        if atr <= 0:
            return current_sl
        confidence = max(0.0, min(float(model_confidence), 1.0))
        trail_multiple = 1.25
        breakeven_trigger = 1.0
        if str(model_profile).startswith("next_gen"):
            trail_multiple = 1.00 if confidence >= 0.62 else 1.22
            breakeven_trigger = 0.68 if confidence >= 0.62 else 0.95
            if "strict_risk" in str(model_profile):
                trail_multiple = min(trail_multiple, 1.05)
                breakeven_trigger = min(breakeven_trigger, 0.78)
        elif str(model_profile).startswith("deep_stack"):
            trail_multiple = 1.10 if confidence >= 0.60 else 1.35
            breakeven_trigger = 0.80 if confidence >= 0.60 else 1.10
        if side > 0:
            breakeven = entry_price if market_price - entry_price > atr * breakeven_trigger else current_sl
            trailing_candidate = market_price - trail_multiple * atr
            return max(current_sl, breakeven, trailing_candidate)
        breakeven = entry_price if entry_price - market_price > atr * breakeven_trigger else current_sl
        trailing_candidate = market_price + trail_multiple * atr
        if current_sl == 0:
            return min(breakeven, trailing_candidate)
        return min(current_sl, breakeven, trailing_candidate)

    def dynamic_take_profit(
        self,
        side: int,
        market_price: float,
        entry_price: float,
        current_tp: float,
        atr: float,
        regime: str,
        signal_strength: float,
        model_profile: str = "default",
        model_confidence: float = 0.5,
    ) -> float:
        if atr <= 0:
            return current_tp
        confidence = max(0.0, min(float(model_confidence), 1.0))
        extension = 2.6 if regime == "trend" else 1.8
        extension *= 1.0 + min(abs(signal_strength), 1.0) * 0.35
        if str(model_profile).startswith("next_gen"):
            extension *= 0.84 + confidence * 0.20
            if "strict_risk" in str(model_profile):
                extension *= 0.88
        elif str(model_profile).startswith("deep_stack"):
            extension *= 0.92 + confidence * 0.30
        candidate = market_price + side * atr * extension
        if current_tp == 0:
            return candidate
        if side > 0:
            baseline = max(entry_price + atr, current_tp)
            return max(baseline, candidate)
        baseline = min(entry_price - atr, current_tp)
        return min(baseline, candidate)

    def calculate_position_size(
        self,
        balance: float,
        symbol_info: object,
        entry_price: float,
        stop_loss: float,
        risk_multiplier: float = 1.0,
    ) -> float:
        risk_amount = balance * self.risk_per_trade * max(0.10, float(risk_multiplier))
        stop_distance = abs(entry_price - stop_loss)
        if stop_distance <= 0:
            logger.warning(
                "Position size requested with non-positive stop distance "
                "(entry=%s, stop_loss=%s); returning 0 to skip the trade instead of "
                "silently sizing to the minimum lot.",
                entry_price,
                stop_loss,
            )
            return 0.0

        tick_size = float(getattr(symbol_info, "trade_tick_size", 0.0) or getattr(symbol_info, "point", 0.0001))
        tick_value = float(getattr(symbol_info, "trade_tick_value", 0.0))
        if tick_value <= 0:
            contract_size = float(getattr(symbol_info, "trade_contract_size", 100000.0))
            tick_value = contract_size * tick_size

        value_per_price_unit = tick_value / tick_size if tick_size > 0 else tick_value
        loss_per_lot = stop_distance * value_per_price_unit
        if loss_per_lot <= 0:
            logger.warning(
                "Position size requested with non-positive loss-per-lot "
                "(stop_distance=%s, value_per_price_unit=%s); returning 0 to skip the "
                "trade instead of silently sizing to the minimum lot.",
                stop_distance,
                value_per_price_unit,
            )
            return 0.0

        raw_volume = risk_amount / loss_per_lot
        volume_step = float(getattr(symbol_info, "volume_step", 0.01) or 0.01)
        volume_min = float(getattr(symbol_info, "volume_min", volume_step) or volume_step)
        volume_max = float(getattr(symbol_info, "volume_max", max(volume_min, raw_volume)) or raw_volume)
        stepped = math.floor(raw_volume / volume_step) * volume_step
        clamped = min(max(stepped, volume_min), volume_max)
        decimals = max(0, len(str(volume_step).split(".")[-1].rstrip("0")))
        return round(clamped, decimals)

    def normalize_volume(self, symbol_info: object, requested_volume: float) -> float:
        volume_step = float(getattr(symbol_info, "volume_step", 0.01) or 0.01)
        volume_min = float(getattr(symbol_info, "volume_min", volume_step) or volume_step)
        volume_max = float(getattr(symbol_info, "volume_max", max(volume_min, requested_volume)) or requested_volume)
        stepped = math.floor(requested_volume / volume_step) * volume_step
        clamped = min(max(stepped, volume_min), volume_max)
        decimals = max(0, len(str(volume_step).split(".")[-1].rstrip("0")))
        return round(clamped, decimals)

    def calculate_portfolio_var(
        self,
        positions: list[dict[str, float]],
        returns_history: pd.DataFrame | None = None,
        confidence: float = 0.95,
        lookback: int = 100,
    ) -> dict[str, float]:
        if not positions:
            return {"var": 0.0, "cvar": 0.0, "total_exposure": 0.0, "var_per_position": {}}

        total_exposure = sum(abs(p.get("notional", 0.0)) for p in positions)
        if total_exposure <= 0:
            return {"var": 0.0, "cvar": 0.0, "total_exposure": 0.0, "var_per_position": {}}

        position_weights = {}
        for pos in positions:
            symbol = pos.get("symbol", "unknown")
            notional = abs(pos.get("notional", 0.0))
            position_weights[symbol] = position_weights.get(symbol, 0.0) + notional / total_exposure

        if returns_history is not None and not returns_history.empty and len(returns_history) >= 20:
            portfolio_returns = pd.Series(0.0, index=returns_history.index)
            for symbol, weight in position_weights.items():
                if symbol in returns_history.columns:
                    portfolio_returns += weight * returns_history[symbol].fillna(0.0)

            portfolio_returns = portfolio_returns.dropna()
            if len(portfolio_returns) < 20:
                var_percentile = np.percentile([0.0], 100)
                cvar_value = 0.0
            else:
                historical_var = np.percentile(portfolio_returns, (1 - confidence) * 100)
                var_percentile = abs(historical_var)
                tail_returns = portfolio_returns[portfolio_returns <= historical_var]
                cvar_value = abs(tail_returns.mean()) if len(tail_returns) > 0 else var_percentile
        else:
            individual_vars = []
            for pos in positions:
                volatility = pos.get("volatility", 0.02)
                notional = abs(pos.get("notional", 0.0))
                position_var = notional * volatility * np.sqrt(1 / 252)
                individual_vars.append(position_var)

            if len(individual_vars) > 1:
                correlation_benefit = 0.7
                portfolio_var = math.sqrt(
                    sum(v**2 for v in individual_vars)
                    + 2
                    * correlation_benefit
                    * sum(
                        individual_vars[i] * individual_vars[j]
                        for i in range(len(individual_vars))
                        for j in range(i + 1, len(individual_vars))
                    )
                )
            else:
                portfolio_var = individual_vars[0] if individual_vars else 0.0
            var_percentile = portfolio_var
            cvar_value = portfolio_var * 1.3

        var_per_position = {}
        for pos in positions:
            symbol = pos.get("symbol", "unknown")
            notional = abs(pos.get("notional", 0.0))
            volatility = pos.get("volatility", 0.02)
            position_var = notional * volatility * np.sqrt(1 / 252)
            var_per_position[symbol] = position_var

        return {
            "var": var_percentile,
            "cvar": cvar_value,
            "total_exposure": total_exposure,
            "var_per_position": var_per_position,
        }

    def check_portfolio_risk_limits(
        self,
        positions: list[dict[str, float]],
        equity: float,
        max_gross_exposure: float = 3.0,
        max_net_exposure: float = 1.5,
        max_portfolio_var_pct: float = 0.05,
    ) -> tuple[bool, str]:
        if not positions:
            return True, "OK"

        total_long = sum(p.get("notional", 0.0) for p in positions if p.get("side", 0) > 0)
        total_short = sum(abs(p.get("notional", 0.0)) for p in positions if p.get("side", 0) < 0)
        gross_exposure = (total_long + total_short) / equity if equity > 0 else 0.0
        net_exposure = (total_long - total_short) / equity if equity > 0 else 0.0

        if gross_exposure > max_gross_exposure:
            return False, f"Gross exposure {gross_exposure:.2f}x > max {max_gross_exposure:.2f}x"

        if abs(net_exposure) > max_net_exposure:
            return False, f"Net exposure {net_exposure:.2f}x > max {max_net_exposure:.2f}x"

        var_result = self.calculate_portfolio_var(positions)
        var_pct = var_result["var"] / equity if equity > 0 else 0.0
        if var_pct > max_portfolio_var_pct:
            return False, f"Portfolio VaR {var_pct:.2%} > max {max_portfolio_var_pct:.2%}"

        max_corr = self._check_position_correlation(positions)
        if max_corr > 0.85:
            return False, f"Position correlation {max_corr:.2f} > 0.85 threshold"

        return True, "OK"

    def _check_position_correlation(self, positions: list[dict[str, float]]) -> float:
        if len(positions) < 2:
            return 0.0
        max_corr = 0.0
        symbols = [p.get("symbol", "") for p in positions]
        for i in range(len(positions)):
            for j in range(i + 1, len(positions)):
                same_underlying = (
                    symbols[i][:3] == symbols[j][:3] if len(symbols[i]) >= 3 and len(symbols[j]) >= 3 else False
                )
                if same_underlying:
                    max_corr = max(max_corr, 0.95)
                else:
                    side_i = positions[i].get("side", 0)
                    side_j = positions[j].get("side", 0)
                    if side_i == side_j:
                        max_corr = max(max_corr, 0.60)
                    else:
                        max_corr = max(max_corr, 0.30)
        return max_corr
