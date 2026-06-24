"""Autonomous fast 40-test sweep for M0047 next_gen XAUEUR M15.

Design goals:
- connect to MT5 only once;
- load the forward period data only once;
- score the frozen model only once;
- run 40 candidate simulations in memory;
- save CSV, JSON summary, best trades, best equity and best preset.

This script is intentionally different from the old slow sweep. It does not start
40 subprocesses and does not repeatedly download the same MT5 data.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backtester import Backtester
from config import load_config
from main import TradingApplication

OUTPUT_DIR = ROOT / "outputs" / "m0047_sweep"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SYMBOL = "XAUEUR"
TIMEFRAME = "M15"
START = "2026-01-01"
END = "2026-02-01"
DEPOSIT = 2000.0
BARS = 5000


@dataclass(slots=True)
class SweepCase:
    case: int
    entry_confidence: float
    bearish_min_score: int
    countertrend_confidence_ceiling: float
    countertrend_m15_drop_atr: float
    countertrend_h1_drop_atr: float
    bearish_m15_drop_atr: float
    bearish_h1_drop_atr: float
    atr_stop_multiple: float
    take_profit_multiple: float
    regime_ev_filter_enabled: bool
    school_risk_multiplier_enabled: bool
    wsl_mamba2_blend_weight: float
    sequence_blend_weight: float = 0.35
    ensemble_blend_weight: float = 0.15


def build_40_cases() -> list[SweepCase]:
    """Hand-picked compact grid based on the strongest historical settings.

    The 40 cases cover c05-c30, EV on/off, school risk on/off and three Mamba2
    blend levels without exploding the grid size.
    """
    rows: list[dict[str, Any]] = []
    case_id = 1
    for ev in [True, False]:
        for school in [True, False]:
            for ec in [0.05, 0.10, 0.15, 0.20, 0.25]:
                rows.append(
                    {
                        "case": case_id,
                        "entry_confidence": ec,
                        "bearish_min_score": 4 if ec <= 0.15 else 5,
                        "countertrend_confidence_ceiling": max(0.30, ec + 0.15),
                        "countertrend_m15_drop_atr": 0.65,
                        "countertrend_h1_drop_atr": 0.40,
                        "bearish_m15_drop_atr": 0.85,
                        "bearish_h1_drop_atr": 0.50,
                        "atr_stop_multiple": 1.30 if ev else 1.50,
                        "take_profit_multiple": 2.80 if school else 2.50,
                        "regime_ev_filter_enabled": ev,
                        "school_risk_multiplier_enabled": school,
                        "wsl_mamba2_blend_weight": 0.25,
                    }
                )
                case_id += 1
    # Block 2 (12 cases): sequence/ensemble blend x confidence
    for seq_w, ens_w in [(0.20, 0.10), (0.35, 0.20), (0.50, 0.25)]:
        for ec in [0.15, 0.25, 0.35, 0.45]:
            rows.append(
                {
                    "case": case_id,
                    "entry_confidence": ec,
                    "bearish_min_score": 4,
                    "countertrend_confidence_ceiling": max(0.35, ec + 0.12),
                    "countertrend_m15_drop_atr": 0.70,
                    "countertrend_h1_drop_atr": 0.45,
                    "bearish_m15_drop_atr": 0.85,
                    "bearish_h1_drop_atr": 0.50,
                    "atr_stop_multiple": 1.50,
                    "take_profit_multiple": 2.80,
                    "regime_ev_filter_enabled": False,
                    "school_risk_multiplier_enabled": True,
                    "wsl_mamba2_blend_weight": 0.0,
                    "sequence_blend_weight": seq_w,
                    "ensemble_blend_weight": ens_w,
                }
            )
            case_id += 1

    # Block 3 (8 cases): TP/SL variations on historical winner baseline
    for atr_m, tp_m in [(1.25, 3.00), (1.50, 3.20), (1.75, 2.80), (1.30, 2.40)]:
        for ev in [True, False]:
            rows.append(
                {
                    "case": case_id,
                    "entry_confidence": 0.25,
                    "bearish_min_score": 5,
                    "countertrend_confidence_ceiling": 0.40,
                    "countertrend_m15_drop_atr": 0.65,
                    "countertrend_h1_drop_atr": 0.40,
                    "bearish_m15_drop_atr": 0.85,
                    "bearish_h1_drop_atr": 0.50,
                    "atr_stop_multiple": atr_m,
                    "take_profit_multiple": tp_m,
                    "regime_ev_filter_enabled": ev,
                    "school_risk_multiplier_enabled": True,
                    "wsl_mamba2_blend_weight": 0.0,
                    "sequence_blend_weight": 0.35,
                    "ensemble_blend_weight": 0.15,
                }
            )
            case_id += 1
    return [SweepCase(**row) for row in rows[:40]]


def signal_counts(series: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in series.value_counts(dropna=False).sort_index().to_dict().items()}


def apply_candidate_signal(frame: pd.DataFrame, case: SweepCase) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    final_signal = pd.to_numeric(frame.get("director_signal", frame.get("final_signal", 0)), errors="coerce").fillna(0).astype(int)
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

    low_confidence = model_confidence < max(case.countertrend_confidence_ceiling, case.entry_confidence + 0.03)
    m15_down = m15_drop <= -abs(case.countertrend_m15_drop_atr)
    h1_down = h1_drop <= -abs(case.countertrend_h1_drop_atr)
    very_strong_m15_down = m15_drop <= -(abs(case.countertrend_m15_drop_atr) * 1.75)
    sharp_h1_down = h1_drop <= -(abs(case.countertrend_h1_drop_atr) * 2.0)
    countertrend_block = (
        (final_signal > 0)
        & low_confidence
        & m15_down
        & ((h1_down & atr_rising) | very_strong_m15_down | (sharp_h1_down & atr_rising))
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

    if case.regime_ev_filter_enabled:
        ev_est = pd.to_numeric(frame.get("regime_ev_estimate_atr", 0.0), errors="coerce").fillna(0.0)
        blocked_by_ev = ((final_signal != 0) & (ev_est < 0.02)).fillna(False)
        final_signal = pd.Series(np.where(blocked_by_ev, 0, final_signal), index=frame.index).astype(int)
    else:
        blocked_by_ev = pd.Series(False, index=frame.index)

    return final_signal, countertrend_block.astype(bool), bearish_active.astype(bool), blocked_by_ev.astype(bool)


def objective(stats: dict[str, float], deposit: float) -> float:
    trades = float(stats.get("trades", 0.0) or 0.0)
    win_rate = float(stats.get("win_rate", 0.0) or 0.0)
    profit_factor = float(stats.get("profit_factor", 0.0) or 0.0)
    if math.isinf(profit_factor):
        profit_factor = 10.0
    max_drawdown = float(stats.get("max_drawdown", 0.0) or 0.0)
    net_pnl = float(stats.get("net_pnl", 0.0) or 0.0)
    expectancy = float(stats.get("expectancy", 0.0) or 0.0)
    if trades < 20 or net_pnl <= 0 or profit_factor < 1.10:
        return -10000.0 + net_pnl + profit_factor * 100.0 + trades
    return (
        min(win_rate * 100.0, 100.0) * 0.25
        + min(profit_factor, 5.0) * 12.0
        + min(max(net_pnl / max(deposit, 1.0) * 100.0, 0.0), 300.0) * 0.25
        + min(trades / 100.0, 1.0) * 10.0
        + max(expectancy, 0.0) * 0.8
        - max_drawdown * 120.0
    )


def patch_runtime(app: TradingApplication, case: SweepCase) -> None:
    cfg = app.config
    cfg.entry_confidence_threshold = case.entry_confidence
    cfg.atr_stop_multiple = case.atr_stop_multiple
    cfg.take_profit_multiple = case.take_profit_multiple
    cfg.regime_ev_filter_enabled = case.regime_ev_filter_enabled
    cfg.school_risk_multiplier_enabled = case.school_risk_multiplier_enabled
    cfg.wsl_mamba2_blend_weight = case.wsl_mamba2_blend_weight
    cfg.backtest_wsl_mamba2_blend_weight = case.wsl_mamba2_blend_weight
    if hasattr(cfg, "sequence_blend_weight"):
        cfg.sequence_blend_weight = getattr(case, "sequence_blend_weight", 0.35)
    if hasattr(cfg, "ensemble_blend_weight"):
        cfg.ensemble_blend_weight = getattr(case, "ensemble_blend_weight", 0.15)
    rm = app.risk_manager
    rm.entry_confidence_threshold = case.entry_confidence
    rm.atr_stop_multiple = case.atr_stop_multiple
    rm.take_profit_multiple = case.take_profit_multiple


def main() -> int:
    parser = argparse.ArgumentParser(description="Autonomous one-load 40-test M0056 forward sweep.")
    parser.add_argument("--symbol", default=SYMBOL)
    parser.add_argument("--timeframe", default=TIMEFRAME)
    parser.add_argument("--start-date", default=START)
    parser.add_argument("--end-date", default=END)
    parser.add_argument("--bars", type=int, default=BARS)
    parser.add_argument("--deposit", type=float, default=DEPOSIT)
    parser.add_argument("--risk", type=float, default=0.01)
    parser.add_argument("--top", type=int, default=15)
    args = parser.parse_args()

    label = f"{args.symbol}_{args.timeframe}_{args.start_date}_{args.end_date}_40fast".replace("/", "_").replace(":", "")
    csv_path = OUTPUT_DIR / f"{label}.csv"
    summary_path = OUTPUT_DIR / f"{label}_summary.json"
    best_trades_path = OUTPUT_DIR / f"{label}_best_trades.csv"
    best_equity_path = OUTPUT_DIR / f"{label}_best_equity.csv"
    best_preset_path = OUTPUT_DIR / f"{label}_best_preset.json"

    t0 = time.time()
    cfg = load_config(ROOT / "config.json")
    cfg.symbols = [args.symbol]
    cfg.timeframe = args.timeframe
    cfg.history_bars = int(args.bars)
    cfg.backtest_initial_deposit = float(args.deposit)
    cfg.backtest_lot_mode = "auto"
    cfg.backtest_forward_mode = False
    cfg.backtest_execution_mode = "m1_replay"
    cfg.backtest_execution_timeframe = "M1"
    cfg.risk_per_trade = float(args.risk)
    cfg.countertrend_buy_filter_enabled = True
    cfg.bearish_reversal_sell_enabled = True

    # Switch to next_gen stack (M0047)
    cfg.stack_family = "next_gen"
    cfg.selected_stack_scenario = "hybrid_quant_smc_lab"
    cfg.next_gen_router_mode = "volatility_balance"
    cfg.next_gen_foundation_mode = "disabled"
    cfg.next_gen_use_foundation_features = False
    cfg.next_gen_foundation_sources = []
    cfg.next_gen_use_regime_router = True
    cfg.next_gen_use_strict_risk_layer = True

    cfg.layer_toggles.enable_finrl_layer = False
    cfg.layer_toggles.enable_rl_risk_service = False
    cfg.layer_toggles.enable_portfolio_optimization_layer = False
    cfg.layer_toggles.enable_sentiment_service = False
    cfg.layer_toggles.enable_ai_exit_layer = False
    cfg.finrl_runtime = "disabled"
    cfg.wsl_mamba2_bridge_enabled = False
    cfg.wsl_mamba2_bridge_auto_start = False
    cfg.linux_mamba3_bridge_enabled = False
    cfg.linux_mamba3_bridge_auto_start = False

    print("M0047 next_gen autonomous fast sweep")
    print(f"Symbol={args.symbol} TF={args.timeframe} Period={args.start_date}..{args.end_date} Deposit={args.deposit} Risk={args.risk}")
    print("Step 1/3: connecting MT5 and loading application once...")
    app = TradingApplication(cfg)
    app.connector.connect()

    try:
        print("Step 2/3: loading MT5 forward data once and scoring frozen model once...")
        meta_model, signal_engine = app._signal_stack(args.symbol, args.timeframe)
        dataset = app._load_backtest_dataset(args.symbol, args.timeframe, int(args.bars), args.start_date, args.end_date)
        timeframe_context = app._load_multi_timeframe_datasets(
            args.symbol,
            args.timeframe,
            int(args.bars),
            args.start_date,
            args.end_date,
            primary_dataset=dataset,
        )
        signal_engine.set_multi_timeframe_context(args.symbol, args.timeframe, timeframe_context)
        symbol_info = app.connector.symbol_info(args.symbol)
        frame = signal_engine.prepare_market_data(dataset)
        frame.attrs["symbol"] = args.symbol
        frame = signal_engine.score_frame(frame, train_meta_model=False, walk_forward=False, frozen_inference=True)
        print(f"Scored frame rows: {len(frame)}")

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

        print("Step 3/3: running 40 in-memory simulations...")
        rows: list[dict[str, Any]] = []
        best_score = -float("inf")
        best_case: SweepCase | None = None
        best_stats: dict[str, float] = {}
        best_trades = pd.DataFrame()
        best_equity = pd.DataFrame()
        cases = build_40_cases()

        for idx, case in enumerate(cases, start=1):
            patch_runtime(app, case)
            candidate = frame.copy()
            final_signal, countertrend_block, bearish_active, ev_block = apply_candidate_signal(candidate, case)
            candidate["final_signal"] = final_signal
            candidate["countertrend_buy_blocked"] = countertrend_block
            candidate["bearish_reversal_sell_active"] = bearish_active
            candidate["regime_ev_blocked"] = ev_block
            trades, equity = backtester._simulate(args.symbol, candidate)
            stats = backtester._stats(trades, equity)
            score = objective(stats, float(args.deposit))
            row = asdict(case)
            row.update(
                {
                    "objective": round(float(score), 6),
                    "trades": float(stats.get("trades", 0.0) or 0.0),
                    "win_rate": float(stats.get("win_rate", 0.0) or 0.0),
                    "win_rate_pct": round(float(stats.get("win_rate", 0.0) or 0.0) * 100.0, 2),
                    "net_pnl": float(stats.get("net_pnl", 0.0) or 0.0),
                    "return_pct": round(float(stats.get("net_pnl", 0.0) or 0.0) / float(args.deposit) * 100.0, 2),
                    "ending_equity": float(stats.get("ending_equity", float(args.deposit)) or float(args.deposit)),
                    "max_drawdown": float(stats.get("max_drawdown", 0.0) or 0.0),
                    "max_drawdown_pct": round(float(stats.get("max_drawdown", 0.0) or 0.0) * 100.0, 2),
                    "profit_factor": float(stats.get("profit_factor", 0.0) if not math.isinf(float(stats.get("profit_factor", 0.0) or 0.0)) else 999.0),
                    "expectancy": float(stats.get("expectancy", 0.0) or 0.0),
                    "countertrend_blocks": int(countertrend_block.sum()),
                    "bearish_overrides": int(bearish_active.sum()),
                    "ev_blocks": int(ev_block.sum()),
                    "signal_counts": json.dumps(signal_counts(final_signal), ensure_ascii=False),
                }
            )
            rows.append(row)
            print(
                f"[{idx:02d}/40] obj={row['objective']:.2f} WR={row['win_rate_pct']:.2f}% "
                f"PF={row['profit_factor']:.3f} PnL={row['net_pnl']:.2f} DD={row['max_drawdown_pct']:.2f}% "
                f"T={row['trades']:.0f} ec={case.entry_confidence} ev={int(case.regime_ev_filter_enabled)} "
                f"school={int(case.school_risk_multiplier_enabled)} mb={case.wsl_mamba2_blend_weight}"
            )
            if score > best_score:
                best_score = score
                best_case = case
                best_stats = dict(stats)
                best_trades = trades.copy()
                best_equity = equity.copy()

        result_frame = pd.DataFrame(rows).sort_values("objective", ascending=False)
        result_frame.to_csv(csv_path, index=False)
        if not best_trades.empty:
            best_trades.to_csv(best_trades_path, index=False)
        if not best_equity.empty:
            best_equity.to_csv(best_equity_path)

        best_preset: dict[str, Any] = {}
        if best_case is not None:
            best_preset = {
                "description": f"M0047 next_gen autonomous 40-test winner, objective={best_score:.3f}",
                "symbol": args.symbol,
                "timeframe": args.timeframe,
                "period": {"start": args.start_date, "end": args.end_date},
                "risk_per_trade": float(args.risk),
                "entry_confidence_threshold": best_case.entry_confidence,
                "atr_stop_multiple": best_case.atr_stop_multiple,
                "take_profit_multiple": best_case.take_profit_multiple,
                "regime_ev_filter_enabled": best_case.regime_ev_filter_enabled,
                "school_risk_multiplier_enabled": best_case.school_risk_multiplier_enabled,
                "wsl_mamba2_blend_weight": best_case.wsl_mamba2_blend_weight,
                "bearish_reversal_sell_min_score": best_case.bearish_min_score,
                "countertrend_buy_confidence_ceiling": best_case.countertrend_confidence_ceiling,
                "countertrend_buy_m15_drop_atr": best_case.countertrend_m15_drop_atr,
                "countertrend_buy_h1_drop_atr": best_case.countertrend_h1_drop_atr,
                "bearish_reversal_sell_m15_drop_atr": best_case.bearish_m15_drop_atr,
                "bearish_reversal_sell_h1_drop_atr": best_case.bearish_h1_drop_atr,
                "best_stats": best_stats,
            }
            best_preset_path.write_text(json.dumps(best_preset, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

        summary = {
            "script": str(Path(__file__).resolve()),
            "symbol": args.symbol,
            "timeframe": args.timeframe,
            "period": {"start": args.start_date, "end": args.end_date},
            "deposit": float(args.deposit),
            "risk_per_trade": float(args.risk),
            "tested_cases": len(cases),
            "elapsed_seconds": round(time.time() - t0, 2),
            "best_case": asdict(best_case) if best_case is not None else {},
            "best_objective": best_score,
            "best_stats": best_stats,
            "top_rows": result_frame.head(int(args.top)).to_dict("records"),
            "csv_path": str(csv_path.resolve()),
            "summary_path": str(summary_path.resolve()),
            "best_preset_path": str(best_preset_path.resolve()) if best_preset_path.exists() else "",
            "best_trades_path": str(best_trades_path.resolve()) if best_trades_path.exists() else "",
            "best_equity_path": str(best_equity_path.resolve()) if best_equity_path.exists() else "",
        }
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

        print("\nDONE")
        print(f"CSV: {csv_path}")
        print(f"Summary: {summary_path}")
        print(f"Best preset: {best_preset_path}")
        print("\nTOP RESULTS:")
        for row in result_frame.head(int(args.top)).to_dict("records"):
            print(
                f"  obj={row['objective']:.2f} WR={row['win_rate_pct']:.2f}% PF={row['profit_factor']:.3f} "
                f"PnL={row['net_pnl']:.2f} DD={row['max_drawdown_pct']:.2f}% T={row['trades']:.0f} "
                f"ec={row['entry_confidence']} ev={int(row['regime_ev_filter_enabled'])} "
                f"school={int(row['school_risk_multiplier_enabled'])} mb={row['wsl_mamba2_blend_weight']}"
            )
    finally:
        try:
            app.connector.shutdown()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
