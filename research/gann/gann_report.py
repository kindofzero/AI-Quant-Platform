from __future__ import annotations

import json
import math
from pathlib import Path

from research.gann.gann_backtester import GannBacktestResult


def _sanitize_for_json(value: object) -> object:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _sanitize_for_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_sanitize_for_json(item) for item in value]
    return value


def write_gann_backtest_report(
    *,
    result: GannBacktestResult,
    symbol: str,
    timeframe: str,
    output_root: str | Path,
    train_start_date: str = "",
    train_end_date: str = "",
    test_start_date: str = "",
    test_end_date: str = "",
    modules: list[str] | None = None,
) -> dict[str, str]:
    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)

    suffix = f"{symbol.replace('/', '_')}_{timeframe}"
    trades_path = root / f"gann_only_{suffix}_trades.csv"
    equity_path = root / f"gann_only_{suffix}_equity.csv"
    signals_path = root / f"gann_only_{suffix}_signals.csv"
    report_path = root / f"gann_only_{suffix}_report.json"

    result.trades.to_csv(trades_path, index=False)
    result.equity_curve.to_csv(equity_path, index=True)
    result.signal_frame.to_csv(signals_path, index=True)

    payload = {
        "run_type": "gann_standalone_backtest",
        "symbol": symbol,
        "timeframe": timeframe,
        "train_start_date": train_start_date,
        "train_end_date": train_end_date,
        "test_start_date": test_start_date,
        "test_end_date": test_end_date,
        "modules": list(modules or []),
        "stats": result.stats,
        "signal_summary": result.signal_summary,
        "sample_trade": result.sample_trade,
        "paths": {
            "trades_path": str(trades_path.resolve()),
            "equity_path": str(equity_path.resolve()),
            "signals_path": str(signals_path.resolve()),
        },
    }
    payload = _sanitize_for_json(payload)
    report_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return {
        "trades_path": str(trades_path.resolve()),
        "equity_path": str(equity_path.resolve()),
        "signals_path": str(signals_path.resolve()),
        "report_path": str(report_path.resolve()),
    }
