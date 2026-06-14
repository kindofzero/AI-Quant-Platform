from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from config import AppConfig
from features.gann import GannEngine
from features.gann.standalone_signal import GannStandaloneSignal
from performance_metrics import calculate_annualized_sharpe
from risk_manager import RiskManager
from strategies import compute_indicators


@dataclass(slots=True)
class GannBacktestResult:
    stats: dict[str, float]
    trades: pd.DataFrame
    equity_curve: pd.DataFrame
    signal_frame: pd.DataFrame
    signal_summary: dict[str, object]
    sample_trade: dict[str, float | str]


class GannStandaloneBacktester:
    def __init__(
        self,
        config: AppConfig,
        *,
        spread_points: float | None = None,
        commission_per_lot: float | None = None,
        initial_equity: float | None = None,
        contract_size: float = 100000.0,
        lot_mode: str = "auto",
        fixed_lot: float = 0.10,
        point_size: float = 0.0001,
        slippage_points: float | None = None,
        use_historical_spread: bool = True,
        intrabar_mode: str = "pessimistic",
        close_open_positions_at_end: bool = True,
        symbol_info: object | None = None,
    ) -> None:
        self.config = config
        self.gann_engine = GannEngine(config)
        self.risk_manager = RiskManager(
            risk_per_trade=config.risk_per_trade,
            max_drawdown=config.max_drawdown,
            profit_lock_trigger=config.profit_lock_trigger,
            profit_lock_giveback=config.profit_lock_giveback,
            max_trades_per_day=config.max_trades_per_day,
            atr_stop_multiple=config.atr_stop_multiple,
            take_profit_multiple=config.take_profit_multiple,
            entry_confidence_threshold=config.entry_confidence_threshold,
        )
        self.spread_points = float(spread_points if spread_points is not None else config.spread_points_backtest)
        self.commission_per_lot = float(commission_per_lot if commission_per_lot is not None else config.commission_per_lot)
        self.initial_equity = float(initial_equity if initial_equity is not None else config.backtest_initial_deposit)
        self.contract_size = float(contract_size)
        self.lot_mode = str(lot_mode).strip().lower()
        self.fixed_lot = float(fixed_lot)
        self.point_size = point_size if point_size > 0 else 0.0001
        self.slippage_points = float(slippage_points if slippage_points is not None else config.backtest_slippage_points)
        self.use_historical_spread = bool(use_historical_spread)
        self.intrabar_mode = str(intrabar_mode).strip().lower() or "pessimistic"
        self.close_open_positions_at_end = bool(close_open_positions_at_end)
        self.symbol_info = symbol_info

    def run(self, symbol: str, frame: pd.DataFrame) -> GannBacktestResult:
        prepared = self._prepare_signal_frame(frame)
        trades, equity_curve = self._simulate(symbol, prepared)
        stats = self._stats(trades, equity_curve)
        self._attach_sharpe_stats(stats, equity_curve, timeframe=str(frame.attrs.get("timeframe", getattr(self.config, "timeframe", "M15")) or "M15"))
        sample_trade = trades.iloc[0].to_dict() if not trades.empty else {}
        signal_summary = self._signal_summary(prepared)
        return GannBacktestResult(
            stats=stats,
            trades=trades,
            equity_curve=equity_curve,
            signal_frame=prepared,
            signal_summary=signal_summary,
            sample_trade=sample_trade,
        )

    def _prepare_signal_frame(self, frame: pd.DataFrame) -> pd.DataFrame:
        enriched = compute_indicators(frame.copy())
        feature_result = self.gann_engine.build_feature_frame(enriched, mode_override="standalone")
        signal_frame = enriched.join(feature_result.frame, how="left")

        payload_rows: list[dict[str, object]] = []
        if feature_result.frame.empty:
            payload_rows = [
                {
                    "final_signal": 0,
                    "ml_probability": 0.5,
                    "model_confidence": 0.0,
                    "model_agreement": 0.0,
                    "signal_strength": 0.0,
                    "model_profile": "gann_standalone",
                    "director_signal": 0,
                    "gann_bias": 0.0,
                    "gann_confluence": 0.0,
                    "gann_directional_score": 0.0,
                    "gann_reason": "empty_feature_frame",
                }
                for _ in range(len(signal_frame))
            ]
        else:
            feature_only = feature_result.frame
            scorer = GannStandaloneSignal(
                threshold=float(self.config.gann.standalone_threshold),
                weight=float(self.config.gann.weight),
                require_confluence=bool(self.config.gann.require_confluence),
            )
            for idx in range(len(feature_only)):
                payload = scorer.generate(feature_only.iloc[[idx]], active_modules=feature_result.modules)
                signal = int(payload.get("signal", 0) or 0)
                buy_prob = float(payload.get("buy_prob", 0.0) or 0.0)
                hold_prob = float(payload.get("hold_prob", 1.0) or 1.0)
                sell_prob = float(payload.get("sell_prob", 0.0) or 0.0)
                selected_prob = hold_prob if signal == 0 else buy_prob if signal > 0 else sell_prob
                payload_rows.append(
                    {
                        "final_signal": signal,
                        "ml_probability": float(selected_prob),
                        "model_confidence": float(payload.get("confidence", 0.0) or 0.0),
                        "model_agreement": float(payload.get("confluence_score", 0.0) or 0.0),
                        "signal_strength": float(payload.get("directional_score", 0.0) or 0.0),
                        "model_profile": "gann_standalone",
                        "director_signal": signal,
                        "gann_bias": float(payload.get("bias", 0.0) or 0.0),
                        "gann_confluence": float(payload.get("confluence_score", 0.0) or 0.0),
                        "gann_directional_score": float(payload.get("directional_score", 0.0) or 0.0),
                        "gann_reason": str(payload.get("reason", "") or ""),
                    }
                )

        payload_frame = pd.DataFrame(payload_rows, index=signal_frame.index)
        signal_frame = signal_frame.join(payload_frame, how="left")
        signal_frame["market_regime"] = self._derive_market_regime(signal_frame)
        signal_frame["strategy_name"] = "gann_standalone"
        return signal_frame

    def _derive_market_regime(self, frame: pd.DataFrame) -> pd.Series:
        trend_strength = pd.to_numeric(frame.get("trend_strength"), errors="coerce").fillna(0.0)
        zscore = pd.to_numeric(frame.get("zscore_50"), errors="coerce").fillna(0.0)
        volatility = pd.to_numeric(frame.get("volatility_20"), errors="coerce").fillna(0.0)
        volatility_threshold = volatility.rolling(50, min_periods=10).median().fillna(volatility.median())
        return pd.Series(
            np.select(
                [
                    volatility > (volatility_threshold * 1.25),
                    trend_strength.abs() >= 0.95,
                    zscore.abs() >= 1.35,
                ],
                ["high_volatility", "trend", "mean_reversion"],
                default="neutral",
            ),
            index=frame.index,
        )

    def _signal_summary(self, frame: pd.DataFrame) -> dict[str, object]:
        if frame.empty:
            return {
                "row_count": 0,
                "period_start": "",
                "period_end": "",
                "final_signal_counts": {},
                "model_profile_counts": {},
                "mean_ml_probability": 0.0,
                "mean_model_confidence": 0.0,
                "mean_gann_confluence": 0.0,
            }
        final_signal_counts = frame["final_signal"].value_counts(dropna=False).sort_index().to_dict()
        model_profile_counts = frame["model_profile"].value_counts(dropna=False).sort_index().to_dict()
        return {
            "row_count": int(len(frame)),
            "period_start": str(frame.index[0]),
            "period_end": str(frame.index[-1]),
            "final_signal_counts": {str(key): int(value) for key, value in final_signal_counts.items()},
            "model_profile_counts": {str(key): int(value) for key, value in model_profile_counts.items()},
            "mean_ml_probability": float(pd.to_numeric(frame.get("ml_probability"), errors="coerce").fillna(0.0).mean()),
            "mean_model_confidence": float(pd.to_numeric(frame.get("model_confidence"), errors="coerce").fillna(0.0).mean()),
            "mean_gann_confluence": float(pd.to_numeric(frame.get("gann_confluence"), errors="coerce").fillna(0.0).mean()),
        }

    def _spread_price(self, row: pd.Series) -> float:
        if self.use_historical_spread and "spread" in row and pd.notna(row["spread"]):
            return max(float(row["spread"]), 0.0) * self.point_size
        return max(float(self.spread_points), 0.0) * self.point_size

    def _slippage_price(self) -> float:
        return self.slippage_points * self.point_size

    def _bar_prices(self, row: pd.Series) -> dict[str, float]:
        spread = self._spread_price(row)
        return {
            "spread": spread,
            "bid_open": float(row["open"]),
            "bid_high": float(row["high"]),
            "bid_low": float(row["low"]),
            "bid_close": float(row["close"]),
            "ask_open": float(row["open"]) + spread,
            "ask_high": float(row["high"]) + spread,
            "ask_low": float(row["low"]) + spread,
            "ask_close": float(row["close"]) + spread,
        }

    def _resolve_intrabar_exit(
        self,
        trade: dict[str, Any],
        prices: dict[str, float],
    ) -> tuple[float | None, str | None]:
        side = int(trade["side"])
        sl = float(trade["sl"])
        tp = float(trade["tp"])
        slippage = self._slippage_price()

        if side > 0:
            sl_hit = prices["bid_low"] <= sl
            tp_hit = prices["bid_high"] >= tp
            if sl_hit and tp_hit:
                if self.intrabar_mode == "optimistic":
                    return tp, "take_profit"
                if self.intrabar_mode == "distance":
                    tp_distance = abs(tp - prices["bid_open"])
                    sl_distance = abs(prices["bid_open"] - sl)
                    if tp_distance < sl_distance:
                        return tp, "take_profit"
                return sl - slippage, "stop_loss"
            if sl_hit:
                return sl - slippage, "stop_loss"
            if tp_hit:
                return tp, "take_profit"
            return None, None

        sl_hit = prices["ask_high"] >= sl
        tp_hit = prices["ask_low"] <= tp
        if sl_hit and tp_hit:
            if self.intrabar_mode == "optimistic":
                return tp, "take_profit"
            if self.intrabar_mode == "distance":
                tp_distance = abs(prices["ask_open"] - tp)
                sl_distance = abs(sl - prices["ask_open"])
                if tp_distance < sl_distance:
                    return tp, "take_profit"
            return sl + slippage, "stop_loss"
        if sl_hit:
            return sl + slippage, "stop_loss"
        if tp_hit:
            return tp, "take_profit"
        return None, None

    def _close_trade(
        self,
        symbol: str,
        trades: list[dict[str, Any]],
        curve: list[dict[str, float]],
        open_trade: dict[str, Any],
        exit_time: pd.Timestamp,
        exit_price: float,
        exit_reason: str,
        equity: float,
        peak: float,
    ) -> tuple[float, float]:
        side = int(open_trade["side"])
        pnl = side * (float(exit_price) - float(open_trade["entry_price"])) * float(open_trade["units"])
        pnl -= float(open_trade["commission"])
        equity += pnl
        peak = max(peak, equity)
        drawdown = (peak - equity) / peak if peak else 0.0
        trades.append(
            {
                "symbol": symbol,
                "entry_time": open_trade["entry_time"],
                "exit_time": exit_time,
                "side": "BUY" if side > 0 else "SELL",
                "entry_price": float(open_trade["entry_price"]),
                "exit_price": float(exit_price),
                "stop_loss": float(open_trade["initial_sl"]),
                "take_profit": float(open_trade["initial_tp"]),
                "lot_size": float(open_trade["lot_size"]),
                "units": float(open_trade["units"]),
                "entry_spread_points": float(open_trade.get("entry_spread_points", 0.0)),
                "commission": float(open_trade["commission"]),
                "pnl": pnl,
                "equity": equity,
                "exit_reason": exit_reason,
            }
        )
        curve.append({"time": exit_time, "equity": equity, "drawdown": drawdown})
        return equity, peak

    def _simulate(self, symbol: str, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        equity = self.initial_equity
        peak = equity
        self.risk_manager.reset_state(starting_equity=self.initial_equity)
        trades: list[dict[str, Any]] = []
        curve: list[dict[str, float]] = [{"time": frame.index[0], "equity": equity, "drawdown": 0.0}]
        open_trade: dict[str, Any] | None = None

        for i in range(1, len(frame)):
            signal_row = frame.iloc[i - 1]
            bar = frame.iloc[i]
            bar_time = frame.index[i]
            trade_day = bar_time.date()
            prices = self._bar_prices(bar)
            self.risk_manager.equity_protection_reason(equity)
            peak = max(peak, self.risk_manager.peak_equity)

            if open_trade is not None:
                side = int(open_trade["side"])
                signal = int(signal_row["final_signal"])
                if signal != 0 and signal != side:
                    market_exit = prices["bid_open"] - self._slippage_price() if side > 0 else prices["ask_open"] + self._slippage_price()
                    equity, peak = self._close_trade(
                        symbol=symbol,
                        trades=trades,
                        curve=curve,
                        open_trade=open_trade,
                        exit_time=bar_time,
                        exit_price=market_exit,
                        exit_reason="signal_flip",
                        equity=equity,
                        peak=peak,
                    )
                    open_trade = None
                else:
                    market_price = prices["bid_open"] if side > 0 else prices["ask_open"]
                    trailing = self.risk_manager.trailing_stop(
                        side,
                        float(open_trade["entry_price"]),
                        market_price,
                        float(open_trade["sl"]),
                        float(signal_row["atr"]),
                        model_profile="gann_standalone",
                        model_confidence=float(signal_row.get("model_confidence", 0.0)),
                    )
                    dynamic_tp = self.risk_manager.dynamic_take_profit(
                        side=side,
                        market_price=market_price,
                        entry_price=float(open_trade["entry_price"]),
                        current_tp=float(open_trade["tp"]),
                        atr=float(signal_row["atr"]),
                        regime=str(signal_row["market_regime"]),
                        signal_strength=float(signal_row.get("signal_strength", 0.0)),
                        model_profile="gann_standalone",
                        model_confidence=float(signal_row.get("model_confidence", 0.0)),
                    )
                    open_trade["sl"] = trailing
                    open_trade["tp"] = dynamic_tp
                    exit_price, exit_reason = self._resolve_intrabar_exit(open_trade, prices)
                    if exit_price is not None:
                        equity, peak = self._close_trade(
                            symbol=symbol,
                            trades=trades,
                            curve=curve,
                            open_trade=open_trade,
                            exit_time=bar_time,
                            exit_price=float(exit_price),
                            exit_reason=str(exit_reason),
                            equity=equity,
                            peak=peak,
                        )
                        self.risk_manager.equity_protection_reason(equity)
                        peak = max(peak, self.risk_manager.peak_equity)
                        open_trade = None

            if open_trade is None:
                signal = int(signal_row["final_signal"])
                can_trade, _ = self.risk_manager.can_trade(equity=equity, current_day=trade_day)
                if (
                    signal != 0
                    and not pd.isna(signal_row["atr"])
                    and float(signal_row["atr"]) > 0
                    and can_trade
                    and float(signal_row.get("model_confidence", 0.0)) >= max(0.01, self.config.gann.standalone_threshold)
                ):
                    entry_price = prices["ask_open"] + self._slippage_price() if signal > 0 else prices["bid_open"] - self._slippage_price()
                    protection = self.risk_manager.initial_protection(
                        signal,
                        entry_price,
                        float(signal_row["atr"]),
                        str(signal_row["market_regime"]),
                        model_profile="gann_standalone",
                        model_confidence=float(signal_row.get("model_confidence", 0.0)),
                        model_agreement=float(signal_row.get("model_agreement", 0.0)),
                    )
                    stop_distance = abs(entry_price - protection.stop_loss)
                    if stop_distance > 0:
                        if self.lot_mode == "fixed":
                            lot_size = float(self.fixed_lot)
                        elif self.symbol_info is not None:
                            lot_size = self.risk_manager.calculate_position_size(
                                balance=equity,
                                symbol_info=self.symbol_info,
                                entry_price=entry_price,
                                stop_loss=protection.stop_loss,
                                risk_multiplier=1.0,
                            )
                        else:
                            risk_amount = equity * self.risk_manager.risk_per_trade
                            units = risk_amount / stop_distance
                            lot_size = units / self.contract_size
                        lot_size = max(lot_size, 0.0)
                        units = lot_size * self.contract_size
                        commission = lot_size * self.commission_per_lot
                        open_trade = {
                            "entry_time": bar_time,
                            "side": signal,
                            "entry_price": entry_price,
                            "sl": protection.stop_loss,
                            "tp": protection.take_profit,
                            "initial_sl": protection.stop_loss,
                            "initial_tp": protection.take_profit,
                            "lot_size": lot_size,
                            "units": units,
                            "commission": commission,
                            "entry_spread_points": self._spread_price(bar) / self.point_size if self.point_size > 0 else 0.0,
                        }
                        self.risk_manager.register_trade(trade_day)
                        exit_price, exit_reason = self._resolve_intrabar_exit(open_trade, prices)
                        if exit_price is not None:
                            equity, peak = self._close_trade(
                                symbol=symbol,
                                trades=trades,
                                curve=curve,
                                open_trade=open_trade,
                                exit_time=bar_time,
                                exit_price=float(exit_price),
                                exit_reason=str(exit_reason),
                                equity=equity,
                                peak=peak,
                            )
                            self.risk_manager.equity_protection_reason(equity)
                            peak = max(peak, self.risk_manager.peak_equity)
                            open_trade = None

            curve.append({"time": bar_time, "equity": equity, "drawdown": (peak - equity) / peak if peak else 0.0})

        if open_trade is not None and self.close_open_positions_at_end:
            last_row = frame.iloc[-1]
            last_time = frame.index[-1]
            prices = self._bar_prices(last_row)
            side = int(open_trade["side"])
            market_exit = prices["bid_close"] if side > 0 else prices["ask_close"]
            equity, peak = self._close_trade(
                symbol=symbol,
                trades=trades,
                curve=curve,
                open_trade=open_trade,
                exit_time=last_time,
                exit_price=market_exit,
                exit_reason="end_of_test",
                equity=equity,
                peak=peak,
            )
            self.risk_manager.equity_protection_reason(equity)
            peak = max(peak, self.risk_manager.peak_equity)

        trades_df = pd.DataFrame(trades)
        equity_curve = pd.DataFrame(curve).drop_duplicates(subset=["time"]).set_index("time")
        return trades_df, equity_curve

    def _stats(self, trades: pd.DataFrame, equity_curve: pd.DataFrame) -> dict[str, float]:
        if trades.empty:
            return {
                "trades": 0.0,
                "win_rate": 0.0,
                "net_pnl": 0.0,
                "profit_factor": 0.0,
                "max_drawdown": float(equity_curve["drawdown"].max()) if not equity_curve.empty else 0.0,
                "ending_equity": self.initial_equity,
            }
        gross_profit = trades.loc[trades["pnl"] > 0, "pnl"].sum()
        gross_loss = abs(trades.loc[trades["pnl"] < 0, "pnl"].sum())
        win_rate = float((trades["pnl"] > 0).mean())
        max_drawdown = float(equity_curve["drawdown"].max()) if not equity_curve.empty else 0.0
        return {
            "trades": float(len(trades)),
            "win_rate": win_rate,
            "net_pnl": float(trades["pnl"].sum()),
            "profit_factor": float(gross_profit / gross_loss) if gross_loss > 0 else float("inf") if gross_profit > 0 else 0.0,
            "max_drawdown": max_drawdown,
            "ending_equity": float(trades["equity"].iloc[-1]),
        }

    def _attach_sharpe_stats(self, stats: dict[str, object], equity_curve: pd.DataFrame, *, timeframe: str) -> None:
        result = calculate_annualized_sharpe(equity_curve, timeframe=timeframe)
        stats["sharpe_ratio"] = result.sharpe_ratio
        stats["sharpe_status"] = result.status
        stats["sharpe_annualization_factor"] = result.annualization_factor
        stats["sharpe_periods"] = float(result.periods)
        stats["sharpe_reason"] = result.reason
        stats["total_return_pct"] = result.total_return * 100.0
