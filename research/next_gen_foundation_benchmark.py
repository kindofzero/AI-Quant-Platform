from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import load_config
from main import TradingApplication


DEFAULT_MODES = ["all", "timesfm_chronos", "timesfm_only"]


def _configure_next_gen_stack(app: TradingApplication, foundation_mode: str) -> None:
    app.config.stack_family = "next_gen"
    app.config.next_gen_foundation_mode = foundation_mode
    app.config.next_gen_foundation_sources = list(app.config.resolved_next_gen_foundation_sources())
    app.config.next_gen_use_foundation_features = foundation_mode != "disabled"
    app.config.next_gen_use_regime_router = True
    app.config.next_gen_use_strict_risk_layer = True

    # Force the sequence/director layers needed for the next-gen stack.
    toggles = app.config.layer_toggles
    toggles.enable_feature_pipeline = True
    toggles.enable_triple_barrier_labeling = True
    toggles.enable_meta_labeling = True
    toggles.enable_sample_weighting = True
    toggles.enable_model_registry = True
    toggles.enable_sequence_models = True
    toggles.enable_xlstm_layer = True
    toggles.enable_gru_layer = True
    toggles.enable_mamba_layer = True
    toggles.enable_xgboost_stacker = True
    app.config.sequence_backend = "multi_arch_stack"


def run_benchmark(
    *,
    symbol: str,
    timeframe: str,
    modes: list[str],
    bars: int,
    train_start: str,
    train_end: str,
    backtest_start: str,
    backtest_end: str,
    initial_deposit: float,
    lot_mode: str,
    fixed_lot: float,
) -> dict[str, object]:
    config = load_config(ROOT_DIR / "config.json")
    app = TradingApplication(config)

    rows: list[dict[str, object]] = []
    for mode in modes:
        _configure_next_gen_stack(app, mode)
        train_result = app.train_model_stack(
            symbol=symbol,
            timeframe=timeframe,
            bars=bars,
            start_date=train_start,
            end_date=train_end,
        )
        backtest_result = app.run_backtest(
            [symbol],
            timeframe,
            bars,
            start_date=backtest_start,
            end_date=backtest_end,
            initial_deposit=initial_deposit,
            lot_mode=lot_mode,
            fixed_lot=fixed_lot,
        )[0]
        stats = dict(backtest_result.get("stats", {}))
        deep_component = next(
            (component for component in train_result.get("components", []) if component.get("component") == "deep_director_stack"),
            {},
        )
        net_pnl = float(stats.get("net_pnl", 0.0))
        ending_equity = float(stats.get("ending_equity", initial_deposit))
        profit_pct = (net_pnl / initial_deposit * 100.0) if initial_deposit > 0 else 0.0
        rows.append(
            {
                "foundation_mode": mode,
                "symbol": symbol,
                "timeframe": timeframe,
                "train_start": train_start,
                "train_end": train_end,
                "backtest_start": backtest_start,
                "backtest_end": backtest_end,
                "stack_family": "next_gen",
                "training_status": train_result.get("status", ""),
                "deep_status": deep_component.get("status", ""),
                "deep_message": deep_component.get("message", ""),
                "report_path": train_result.get("report_path", ""),
                "trades": float(stats.get("trades", 0.0)),
                "win_rate": float(stats.get("win_rate", 0.0)),
                "net_pnl": net_pnl,
                "profit_pct": profit_pct,
                "ending_equity": ending_equity,
                "max_drawdown": float(stats.get("max_drawdown", 0.0)),
                "profit_factor": float(stats.get("profit_factor", 0.0)),
                "trades_path": backtest_result.get("trades_path", ""),
                "equity_path": backtest_result.get("equity_path", ""),
                "manifest_path": backtest_result.get("manifest_path", ""),
            }
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = ROOT_DIR / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / f"next_gen_foundation_benchmark_{symbol.replace('/', '_')}_{timeframe}_{timestamp}.csv"
    json_path = output_dir / f"next_gen_foundation_benchmark_{symbol.replace('/', '_')}_{timeframe}_{timestamp}.json"

    frame = pd.DataFrame(rows)
    frame.sort_values(by=["net_pnl", "win_rate"], ascending=[False, False], inplace=True)
    frame.to_csv(csv_path, index=False)

    payload = {
        "symbol": symbol,
        "timeframe": timeframe,
        "modes": modes,
        "train_period": {"start": train_start, "end": train_end},
        "backtest_period": {"start": backtest_start, "end": backtest_end},
        "initial_deposit": initial_deposit,
        "lot_mode": lot_mode,
        "fixed_lot": fixed_lot,
        "csv_path": str(csv_path.resolve()),
        "results": frame.to_dict(orient="records"),
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark next_gen foundation modes on a symbol/timeframe.")
    parser.add_argument("--symbol", default="XAUUSD.r")
    parser.add_argument("--timeframe", default="M15")
    parser.add_argument("--bars", type=int, default=5000)
    parser.add_argument("--train-start", default="")
    parser.add_argument("--train-end", default="")
    parser.add_argument("--backtest-start", default="")
    parser.add_argument("--backtest-end", default="")
    parser.add_argument("--initial-deposit", type=float, default=500.0)
    parser.add_argument("--lot-mode", default="auto")
    parser.add_argument("--fixed-lot", type=float, default=0.01)
    parser.add_argument("--modes", default=",".join(DEFAULT_MODES))
    args = parser.parse_args()

    config = load_config(ROOT_DIR / "config.json")
    train_start = args.train_start or config.training_start_date or config.backtest_start_date
    train_end = args.train_end or config.training_end_date or config.backtest_end_date
    backtest_start = args.backtest_start or config.backtest_start_date
    backtest_end = args.backtest_end or config.backtest_end_date
    modes = [mode.strip().lower() for mode in str(args.modes).split(",") if mode.strip()]

    payload = run_benchmark(
        symbol=args.symbol,
        timeframe=args.timeframe,
        modes=modes,
        bars=args.bars,
        train_start=train_start,
        train_end=train_end,
        backtest_start=backtest_start,
        backtest_end=backtest_end,
        initial_deposit=args.initial_deposit,
        lot_mode=args.lot_mode,
        fixed_lot=args.fixed_lot,
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
