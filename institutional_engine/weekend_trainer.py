from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = ENGINE_DIR.parent
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from export_to_onnx import run_export

CONFIG_PATH = PROJECT_DIR / "config.json"
REPORT_DIR = PROJECT_DIR / "research" / "reports"
TERMINAL_FILES = Path(r"D:\MT5_robot\FPMarketsPortable\MQL5\Files")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def fetch_mt5_snapshot(symbol: str, timeframe: str, bars: int) -> dict[str, Any]:
    try:
        import MetaTrader5 as mt5  # type: ignore
    except Exception as exc:
        return {"status": "skipped", "reason": f"MetaTrader5_unavailable:{exc}"}

    if not mt5.initialize():
        return {"status": "failed", "reason": f"mt5_initialize_failed:{mt5.last_error()}"}

    timeframe_value = getattr(mt5, f"TIMEFRAME_{timeframe}", mt5.TIMEFRAME_M15)
    rates = mt5.copy_rates_from_pos(symbol, timeframe_value, 0, bars)
    tick = mt5.symbol_info_tick(symbol)
    mt5.shutdown()

    row_count = int(len(rates)) if rates is not None else 0
    return {
        "status": "ok" if row_count > 0 else "empty",
        "symbol": symbol,
        "timeframe": timeframe,
        "bars_requested": int(bars),
        "bars_received": row_count,
        "last_bid": float(getattr(tick, "bid", 0.0) or 0.0) if tick is not None else 0.0,
        "last_ask": float(getattr(tick, "ask", 0.0) or 0.0) if tick is not None else 0.0,
    }


def sync_terminal_files() -> None:
    TERMINAL_FILES.mkdir(parents=True, exist_ok=True)
    for name in [
        "mt5_trading_model_current.onnx",
        "model_manifest.json",
        "feature_contract_native.json",
        "risk_state.json",
    ]:
        source = ENGINE_DIR / name
        if source.exists():
            shutil.copy2(source, TERMINAL_FILES / name)


def run_weekend_update(symbol: str | None = None, timeframe: str | None = None, bars: int = 5000, no_promote: bool = False) -> dict[str, Any]:
    config = load_config()
    symbol = symbol or (config.get("symbols") or ["XAUEUR"])[0]
    timeframe = timeframe or str(config.get("timeframe", "M15"))
    snapshot = fetch_mt5_snapshot(symbol, timeframe, bars)

    # Phase 3 skeleton currently reuses the deterministic native ONNX exporter.
    # Production training can replace this line with CatBoost/XGBoost/PyTorch fine-tuning,
    # while keeping the same validation and promotion contract.
    manifest = run_export(smoke=True, promote_model=not no_promote)
    sync_terminal_files()

    report = {
        "schema_version": "native_weekend_trainer_report_v1",
        "created_at_utc": utc_now(),
        "symbol": symbol,
        "timeframe": timeframe,
        "snapshot": snapshot,
        "promotion_enabled": not no_promote,
        "model_version": manifest.get("model_version"),
        "validation": manifest.get("validation", {}),
        "thresholds": manifest.get("thresholds", {}),
        "status": "passed" if manifest.get("validation", {}).get("status") == "passed" else "failed",
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"native_weekend_update_{symbol}_{timeframe}_{utc_now().replace(':', '').replace('-', '')}.json"
    report["report_path"] = str(report_path)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Native weekend trainer and model promotion skeleton.")
    parser.add_argument("--symbol", default=None)
    parser.add_argument("--timeframe", default=None)
    parser.add_argument("--bars", type=int, default=5000)
    parser.add_argument("--no-promote", action="store_true")
    args = parser.parse_args()
    report = run_weekend_update(args.symbol, args.timeframe, args.bars, args.no_promote)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
