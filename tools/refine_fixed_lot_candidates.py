from __future__ import annotations

import argparse
import json
import math
import sys
import time
import traceback
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backtester import Backtester  # noqa: E402
from config import load_config  # noqa: E402
from main import TradingApplication  # noqa: E402
from tools.trained_models_forward_candidate_sweep import (  # noqa: E402
    SweepCase,
    _apply_case,
    _apply_status_config,
    _candidate_signal,
    _quality_score,
    _read_json,
    _write_json,
)


SELECTED_MODELS = {"M0047", "M0050", "M0044", "M0045"}


def _selected_status_files() -> list[Path]:
    rows: list[Path] = []
    for path in ROOT.glob("models/versions/**/version_status.json"):
        try:
            status = _read_json(path)
        except Exception:
            continue
        model_id = str(status.get("model_display_id") or "")
        if model_id in SELECTED_MODELS:
            rows.append(path)
    return sorted(rows, key=lambda p: str(p).lower())


def _cases() -> list[SweepCase]:
    rows: list[SweepCase] = []
    case_id = 1
    for entry, mode in ((0.10, "base"), (0.10, "bearish_score4"), (0.20, "bearish_score4"), (0.30, "base")):
        rows.append(
            SweepCase(
                case=case_id,
                risk_per_trade=0.04,
                entry_confidence=entry,
                filter_mode=mode,
                countertrend_confidence_ceiling=0.35,
                countertrend_m15_drop_atr=0.65,
                countertrend_h1_drop_atr=0.45,
                bearish_min_score=4 if mode == "bearish_score4" else 99,
                bearish_m15_drop_atr=0.85 if mode == "bearish_score4" else 99.0,
                bearish_h1_drop_atr=0.55 if mode == "bearish_score4" else 99.0,
                atr_stop_multiple=1.50,
                take_profit_multiple=2.50,
            )
        )
        case_id += 1
    return rows


def _model_label(status: dict[str, Any]) -> str:
    return str(status.get("model_display_id") or "model")


def refine_model(status_path: Path, args: argparse.Namespace, out_dir: Path) -> dict[str, Any]:
    status = _read_json(status_path)
    symbol = str(status.get("symbol") or "").strip().upper()
    timeframe = str(status.get("timeframe") or "M15").strip().upper()
    model_id = _model_label(status)
    result: dict[str, Any] = {
        "model_id": model_id,
        "symbol": symbol,
        "timeframe": timeframe,
        "family": status.get("stack_family"),
        "scenario": status.get("selected_stack_scenario"),
        "preset": status.get("selected_layer_preset"),
        "status_file": str(status_path),
        "cases": [],
        "errors": [],
    }
    print(f"[refine] {model_id} {symbol} {result['family']} {result['scenario']}", flush=True)
    cfg = load_config(ROOT / "config.json")
    _apply_status_config(cfg, status)
    cfg.symbols = [symbol]
    cfg.timeframe = timeframe
    cfg.history_bars = int(args.bars)
    cfg.backtest_initial_deposit = float(args.deposit)
    cfg.backtest_lot_mode = "fixed"
    cfg.backtest_fixed_lot = 0.1
    app = TradingApplication(cfg)
    try:
        app.activate_model_stack_version(status_path)
        app.connector.connect()
        meta_model, signal_engine = app._signal_stack(symbol, timeframe)
        dataset = app._load_backtest_dataset(symbol, timeframe, int(args.bars), args.start_date, args.end_date)
        timeframe_context = app._load_multi_timeframe_datasets(
            symbol,
            timeframe,
            int(args.bars),
            args.start_date,
            args.end_date,
            primary_dataset=dataset,
        )
        signal_engine.set_multi_timeframe_context(symbol, timeframe, timeframe_context)
        frame = signal_engine.prepare_market_data(dataset)
        frame.attrs["symbol"] = symbol
        frame = signal_engine.score_frame(frame, train_meta_model=False, walk_forward=False, frozen_inference=True)
        symbol_info = app.connector.symbol_info(symbol)
        for fixed_lot in args.fixed_lots:
            for case in _cases():
                _apply_case(app, case)
                backtester = Backtester(
                    signal_engine=signal_engine,
                    meta_model=meta_model,
                    risk_manager=app.risk_manager,
                    spread_points=cfg.spread_points_backtest,
                    slippage_points=cfg.backtest_slippage_points,
                    commission_per_lot=cfg.commission_per_lot,
                    initial_equity=float(args.deposit),
                    contract_size=float(getattr(symbol_info, "trade_contract_size", 100000.0) or 100000.0),
                    lot_mode="fixed",
                    fixed_lot=float(fixed_lot),
                    point_size=float(getattr(symbol_info, "point", 0.0001) or 0.0001),
                    use_historical_spread=bool(cfg.backtest_use_historical_spread),
                    intrabar_mode=cfg.backtest_intrabar_mode,
                    close_open_positions_at_end=True,
                    symbol_info=symbol_info,
                    mt5_parity_mode=True,
                    use_model_risk_multiplier=False,
                )
                candidate = frame.copy()
                final_signal, countertrend_block, bearish_active = _candidate_signal(candidate, case)
                candidate["final_signal"] = final_signal
                candidate["countertrend_buy_blocked"] = countertrend_block
                candidate["bearish_reversal_sell_active"] = bearish_active
                trades, equity = backtester._simulate(symbol, candidate)
                stats = backtester._stats(trades, equity)
                row = asdict(case)
                row.update(
                    {
                        "model_id": model_id,
                        "symbol": symbol,
                        "family": result["family"],
                        "scenario": result["scenario"],
                        "lot_mode": "fixed",
                        "fixed_lot": float(fixed_lot),
                        "trades": float(stats.get("trades", 0.0) or 0.0),
                        "win_rate": float(stats.get("win_rate", 0.0) or 0.0),
                        "win_rate_pct": round(float(stats.get("win_rate", 0.0) or 0.0) * 100.0, 2),
                        "profit_factor": float(stats.get("profit_factor", 0.0) if not math.isinf(float(stats.get("profit_factor", 0.0) or 0.0)) else 999.0),
                        "max_drawdown": float(stats.get("max_drawdown", 0.0) or 0.0),
                        "max_drawdown_pct": round(float(stats.get("max_drawdown", 0.0) or 0.0) * 100.0, 2),
                        "net_pnl": float(stats.get("net_pnl", 0.0) or 0.0),
                        "ending_equity": float(stats.get("ending_equity", float(args.deposit)) or float(args.deposit)),
                        "expectancy": float(stats.get("expectancy", 0.0) or 0.0),
                        "quality_score": _quality_score(stats, float(args.deposit)),
                        "countertrend_blocks": int(countertrend_block.sum()),
                        "bearish_overrides": int(bearish_active.sum()),
                    }
                )
                result["cases"].append(row)
                print(
                    f"  lot={fixed_lot:.2f} case={case.case} ec={case.entry_confidence:.2f} {case.filter_mode} "
                    f"pnl={row['net_pnl']:.2f} wr={row['win_rate_pct']:.1f}% pf={row['profit_factor']:.2f} "
                    f"dd={row['max_drawdown_pct']:.1f}% tr={row['trades']:.0f}",
                    flush=True,
                )
                if row["net_pnl"] > 300:
                    slug = f"{model_id}_{symbol}_{timeframe}_lot{fixed_lot:.2f}_case{case.case}_{args.start_date}_{args.end_date}".replace(".", "p")
                    trades_path = out_dir / f"{slug}_trades.csv"
                    equity_path = out_dir / f"{slug}_equity.csv"
                    trades.to_csv(trades_path, index=False)
                    equity.to_csv(equity_path, index=False)
                    row["trades_path"] = str(trades_path)
                    row["equity_path"] = str(equity_path)
        if result["cases"]:
            result["best_case"] = max(result["cases"], key=lambda row: (row["quality_score"], row["net_pnl"]))
    except Exception as exc:
        result["errors"].append(str(exc))
        result["trace"] = traceback.format_exc()
        print(f"  ERROR {model_id}: {exc}", flush=True)
    finally:
        try:
            app.connector.shutdown()
        except Exception:
            pass
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-date", default="2026-03-01")
    parser.add_argument("--end-date", default="2026-04-01")
    parser.add_argument("--bars", type=int, default=5000)
    parser.add_argument("--deposit", type=float, default=500.0)
    parser.add_argument("--fixed-lots", type=float, nargs="+", default=[0.10, 0.20, 0.30, 0.40, 0.50])
    args = parser.parse_args()
    ts = time.strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "research" / "diagnostics" / "trained_model_fixed_lot_refine_20260618" / ts
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "schema_version": "trained_model_fixed_lot_refine_v1",
        "start_date": args.start_date,
        "end_date": args.end_date,
        "deposit": args.deposit,
        "fixed_lots": list(args.fixed_lots),
        "models": [],
    }
    summary_path = out_dir / "summary.json"
    _write_json(summary_path, summary)
    for status_path in _selected_status_files():
        result = refine_model(status_path, args, out_dir)
        summary["models"].append(result)
        rows = [case for model in summary["models"] for case in model.get("cases", [])]
        summary["good_cases_count"] = sum(1 for row in rows if float(row.get("net_pnl", 0.0) or 0.0) > 300.0)
        summary["best_cases"] = sorted(
            (model.get("best_case") for model in summary["models"] if isinstance(model.get("best_case"), dict)),
            key=lambda row: (float(row.get("quality_score", -999999.0)), float(row.get("net_pnl", 0.0))),
            reverse=True,
        )
        _write_json(summary_path, summary)
    rows = [case for model in summary["models"] for case in model.get("cases", [])]
    if rows:
        pd.DataFrame(rows).to_csv(out_dir / "fixed_lot_grid_results.csv", index=False)
    print(f"WROTE {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
