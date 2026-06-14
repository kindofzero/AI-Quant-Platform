from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backtester import Backtester
from config import load_config
from main import TradingApplication


@dataclass(slots=True)
class SweepCase:
    entry_confidence: float
    bearish_min_score: int
    countertrend_confidence_ceiling: float
    countertrend_m15_drop_atr: float
    countertrend_h1_drop_atr: float
    bearish_m15_drop_atr: float
    bearish_h1_drop_atr: float


def _parse_floats(raw: str) -> list[float]:
    return [float(value.strip()) for value in raw.split(",") if value.strip()]


def _parse_ints(raw: str) -> list[int]:
    return [int(value.strip()) for value in raw.split(",") if value.strip()]


def _signal_counts(series: pd.Series) -> dict[str, int]:
    return {str(key): int(value) for key, value in series.value_counts(dropna=False).sort_index().to_dict().items()}


def _apply_candidate_signal(frame: pd.DataFrame, case: SweepCase) -> tuple[pd.Series, pd.Series, pd.Series]:
    final_signal = pd.to_numeric(frame.get("director_signal", 0), errors="coerce").fillna(0).astype(int)
    strict_gate = pd.to_numeric(frame.get("strict_risk_gate", 1.0), errors="coerce").fillna(1.0)
    model_confidence = pd.to_numeric(frame.get("model_confidence", 0.0), errors="coerce").fillna(0.0)
    final_signal = pd.Series(np.where(strict_gate < 0.35, 0, final_signal), index=frame.index).astype(int)
    final_signal = pd.Series(np.where(model_confidence < case.entry_confidence, 0, final_signal), index=frame.index).astype(int)

    m15_drop = pd.to_numeric(frame.get("countertrend_m15_drop_atr", 0.0), errors="coerce").fillna(0.0)
    h1_drop = pd.to_numeric(frame.get("countertrend_h1_drop_atr", 0.0), errors="coerce").fillna(0.0)
    atr_expansion = pd.to_numeric(frame.get("countertrend_atr_expansion", 1.0), errors="coerce").fillna(1.0)
    atr = pd.to_numeric(frame.get("atr", 0.0), errors="coerce").replace(0.0, np.nan)
    atr_baseline = atr.rolling(20, min_periods=8).median()
    atr_rising = (atr_expansion >= 1.10) | ((atr.diff(4) > 0) & (atr >= atr_baseline.fillna(atr)))

    m15_down = m15_drop <= -abs(case.countertrend_m15_drop_atr)
    h1_down = h1_drop <= -abs(case.countertrend_h1_drop_atr)
    very_strong_m15_down = m15_drop <= -(abs(case.countertrend_m15_drop_atr) * 1.75)
    sharp_h1_down = h1_drop <= -(abs(case.countertrend_h1_drop_atr) * 2.0)
    low_confidence = model_confidence < max(case.countertrend_confidence_ceiling, case.entry_confidence + 0.03)
    countertrend_block = (
        (final_signal > 0)
        & low_confidence
        & m15_down
        & (
            (h1_down & (atr_rising | (m15_drop <= -(abs(case.countertrend_m15_drop_atr) * 1.15))))
            | very_strong_m15_down
            | (sharp_h1_down & atr_rising)
        )
    ).fillna(False)
    final_signal = pd.Series(np.where(countertrend_block, 0, final_signal), index=frame.index).astype(int)

    close = pd.to_numeric(frame.get("close"), errors="coerce")
    low = pd.to_numeric(frame.get("low"), errors="coerce")
    ema_21 = pd.to_numeric(frame.get("ema_21", close.ewm(span=21, adjust=False).mean()), errors="coerce")
    ema_55 = pd.to_numeric(frame.get("ema_55", close.ewm(span=55, adjust=False).mean()), errors="coerce")
    rolling_low_break = close < low.rolling(12, min_periods=4).min().shift(1)
    score_parts = pd.DataFrame(
        {
            "m15_down": m15_drop <= -abs(case.bearish_m15_drop_atr),
            "h1_down": h1_drop <= -abs(case.bearish_h1_drop_atr),
            "atr_rising": (atr_expansion >= 1.05) | ((atr.diff(4) > 0) & (atr >= atr_baseline.fillna(atr))),
            "below_ema21": close < ema_21,
            "below_ema55": close < ema_55,
            "ema21_falling": ema_21.diff(4) < 0,
            "breakdown": rolling_low_break.fillna(False),
        },
        index=frame.index,
    ).fillna(False)
    bearish_score = score_parts.astype(int).sum(axis=1)
    bearish_active = (
        (final_signal >= 0)
        & (bearish_score >= max(case.bearish_min_score, 3))
        & (m15_drop <= -abs(case.bearish_m15_drop_atr))
        & (h1_drop <= -abs(case.bearish_h1_drop_atr))
    ).fillna(False)
    final_signal = pd.Series(np.where(bearish_active, -1, final_signal), index=frame.index).astype(int)
    return final_signal, countertrend_block.astype(bool), bearish_active.astype(bool)


def _score_objective(stats: dict[str, float], trades: pd.DataFrame, initial_deposit: float) -> float:
    trade_count = float(stats.get("trades", 0.0) or 0.0)
    win_rate = float(stats.get("win_rate", 0.0) or 0.0)
    profit_factor = float(stats.get("profit_factor", 0.0) or 0.0)
    if math.isinf(profit_factor):
        profit_factor = 10.0
    max_drawdown = float(stats.get("max_drawdown", 0.0) or 0.0)
    net_pnl = float(stats.get("net_pnl", 0.0) or 0.0)
    if trade_count < 20 or net_pnl <= 0:
        return -9999.0 + net_pnl
    return win_rate * 100.0 + min(profit_factor, 5.0) * 8.0 + (net_pnl / max(initial_deposit, 1.0)) * 2.5 - max_drawdown * 120.0


def main() -> int:
    parser = argparse.ArgumentParser(description="Fast win-rate sweep over entry/risk gates using one frozen model score pass.")
    parser.add_argument("--symbol", default="XAUUSD")
    parser.add_argument("--timeframe", default="M15")
    parser.add_argument("--start-date", default="2026-04-28")
    parser.add_argument("--end-date", default="2026-05-29")
    parser.add_argument("--deposit", type=float, default=500.0)
    parser.add_argument("--risk", type=float, default=None)
    parser.add_argument("--entry-confidence", default="0.15,0.20,0.25,0.30")
    parser.add_argument("--bearish-score", default="4,5")
    parser.add_argument("--countertrend-confidence", default="0.30,0.35,0.40")
    parser.add_argument("--countertrend-m15", default="0.55,0.65,0.80")
    parser.add_argument("--countertrend-h1", default="0.30,0.40,0.55")
    parser.add_argument("--bearish-m15", default="0.70,0.85,1.00")
    parser.add_argument("--bearish-h1", default="0.40,0.50,0.65")
    parser.add_argument("--top", type=int, default=15)
    args = parser.parse_args()

    cfg = load_config(ROOT / "config.json")
    cfg.symbols = [args.symbol]
    cfg.timeframe = args.timeframe
    cfg.backtest_initial_deposit = float(args.deposit)
    cfg.backtest_lot_mode = "auto"
    cfg.backtest_forward_mode = False
    cfg.countertrend_buy_filter_enabled = True
    cfg.bearish_reversal_sell_enabled = True
    if args.risk is not None:
        cfg.risk_per_trade = float(args.risk)

    app = TradingApplication(cfg)
    app.connector.connect()
    try:
        meta_model, signal_engine = app._signal_stack(args.symbol, args.timeframe)
        dataset = app._load_backtest_dataset(args.symbol, args.timeframe, cfg.history_bars, args.start_date, args.end_date)
        timeframe_context = app._load_multi_timeframe_datasets(
            args.symbol,
            args.timeframe,
            cfg.history_bars,
            args.start_date,
            args.end_date,
            primary_dataset=dataset,
        )
        signal_engine.set_multi_timeframe_context(args.symbol, args.timeframe, timeframe_context)
        symbol_info = app.connector.symbol_info(args.symbol)
        frame = signal_engine.prepare_market_data(dataset)
        frame.attrs["symbol"] = args.symbol
        frame = signal_engine.score_frame(frame, train_meta_model=False, walk_forward=False, frozen_inference=True)

        backtester = Backtester(
            signal_engine=signal_engine,
            meta_model=meta_model,
            risk_manager=app.risk_manager,
            spread_points=cfg.spread_points_backtest,
            slippage_points=cfg.backtest_slippage_points,
            commission_per_lot=cfg.commission_per_lot,
            initial_equity=float(args.deposit),
            contract_size=float(getattr(symbol_info, "trade_contract_size", 100000.0) or 100000.0),
            lot_mode="auto",
            fixed_lot=cfg.backtest_fixed_lot,
            point_size=float(getattr(symbol_info, "point", 0.0001) or 0.0001),
            use_historical_spread=bool(cfg.backtest_use_historical_spread),
            intrabar_mode=cfg.backtest_intrabar_mode,
            close_open_positions_at_end=True,
            symbol_info=symbol_info,
            mt5_parity_mode=True,
            use_model_risk_multiplier=bool(cfg.backtest_use_model_risk_multiplier),
        )

        cases: list[SweepCase] = []
        for entry_confidence in _parse_floats(args.entry_confidence):
            for bearish_score in _parse_ints(args.bearish_score):
                for countertrend_confidence in _parse_floats(args.countertrend_confidence):
                    for countertrend_m15 in _parse_floats(args.countertrend_m15):
                        for countertrend_h1 in _parse_floats(args.countertrend_h1):
                            for bearish_m15 in _parse_floats(args.bearish_m15):
                                for bearish_h1 in _parse_floats(args.bearish_h1):
                                    cases.append(
                                        SweepCase(
                                            entry_confidence=entry_confidence,
                                            bearish_min_score=bearish_score,
                                            countertrend_confidence_ceiling=countertrend_confidence,
                                            countertrend_m15_drop_atr=countertrend_m15,
                                            countertrend_h1_drop_atr=countertrend_h1,
                                            bearish_m15_drop_atr=bearish_m15,
                                            bearish_h1_drop_atr=bearish_h1,
                                        )
                                    )

        rows: list[dict[str, object]] = []
        best_trades = pd.DataFrame()
        best_equity = pd.DataFrame()
        best_score = -float("inf")
        best_case: SweepCase | None = None
        best_stats: dict[str, float] = {}

        for index, case in enumerate(cases, start=1):
            candidate = frame.copy()
            final_signal, countertrend_block, bearish_active = _apply_candidate_signal(candidate, case)
            candidate["final_signal"] = final_signal
            candidate["countertrend_buy_blocked"] = countertrend_block
            candidate["bearish_reversal_sell_active"] = bearish_active
            trades, equity = backtester._simulate(args.symbol, candidate)
            stats = backtester._stats(trades, equity)
            objective = _score_objective(stats, trades, float(args.deposit))
            row = asdict(case)
            row.update(
                {
                    "case": index,
                    "objective": objective,
                    "trades": float(stats.get("trades", 0.0)),
                    "win_rate": float(stats.get("win_rate", 0.0)),
                    "net_pnl": float(stats.get("net_pnl", 0.0)),
                    "ending_equity": float(stats.get("ending_equity", float(args.deposit))),
                    "max_drawdown": float(stats.get("max_drawdown", 0.0)),
                    "profit_factor": float(stats.get("profit_factor", 0.0) if not math.isinf(float(stats.get("profit_factor", 0.0))) else 999.0),
                    "countertrend_blocks": int(countertrend_block.sum()),
                    "bearish_overrides": int(bearish_active.sum()),
                    "signal_counts": json.dumps(_signal_counts(final_signal), ensure_ascii=False),
                }
            )
            rows.append(row)
            if objective > best_score:
                best_score = objective
                best_case = case
                best_stats = dict(stats)
                best_trades = trades.copy()
                best_equity = equity.copy()

        result_frame = pd.DataFrame(rows).sort_values("objective", ascending=False)
        output_dir = ROOT / "outputs" / "winrate_sweep"
        output_dir.mkdir(parents=True, exist_ok=True)
        label = f"{args.symbol}_{args.timeframe}_{args.start_date}_{args.end_date}".replace("/", "_").replace(":", "")
        csv_path = output_dir / f"{label}_sweep.csv"
        json_path = output_dir / f"{label}_summary.json"
        trades_path = output_dir / f"{label}_best_trades.csv"
        equity_path = output_dir / f"{label}_best_equity.csv"
        result_frame.to_csv(csv_path, index=False)
        if not best_trades.empty:
            best_trades.to_csv(trades_path, index=False)
        if not best_equity.empty:
            best_equity.to_csv(equity_path)

        summary = {
            "symbol": args.symbol,
            "timeframe": args.timeframe,
            "period": {"start": args.start_date, "end": args.end_date},
            "deposit": float(args.deposit),
            "risk_per_trade": float(cfg.risk_per_trade),
            "tested_cases": len(cases),
            "best_case": asdict(best_case) if best_case is not None else {},
            "best_stats": best_stats,
            "top_rows": result_frame.head(int(args.top)).to_dict("records"),
            "csv_path": str(csv_path.resolve()),
            "best_trades_path": str(trades_path.resolve()) if trades_path.exists() else "",
            "best_equity_path": str(equity_path.resolve()) if equity_path.exists() else "",
        }
        json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
    finally:
        app.connector.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
