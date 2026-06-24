from __future__ import annotations

import argparse
import json
import math
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = ENGINE_DIR.parent
CONFIG_PATH = PROJECT_DIR / "config.json"
RISK_STATE_PATH = ENGINE_DIR / "risk_state.json"
PROJECT_MQL5_FILES = PROJECT_DIR / "mql5" / "Files"
TERMINAL_MQL5_FILES = Path(r"D:\MT5_robot\FPMarketsPortable\MQL5\Files")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    json.loads(tmp.read_text(encoding="utf-8"))
    os.replace(tmp, path)


def classify_from_rates(rates: Any, spread_points: float, max_spread_points: float) -> dict[str, Any]:
    mode = "normal"
    multiplier = 1.0
    reason = "normal_conditions"
    volatility_ratio = 1.0

    try:
        highs = [float(row[2]) for row in rates]
        lows = [float(row[3]) for row in rates]
        _closes = [float(row[4]) for row in rates]
        ranges = [max(high - low, 0.0) for high, low in zip(highs, lows)]
        recent = ranges[-20:] if len(ranges) >= 20 else ranges
        baseline = ranges[-120:] if len(ranges) >= 120 else ranges
        recent_avg = sum(recent) / max(len(recent), 1)
        baseline_avg = sum(baseline) / max(len(baseline), 1)
        volatility_ratio = recent_avg / baseline_avg if baseline_avg > 0 else 1.0
        if not math.isfinite(volatility_ratio):
            volatility_ratio = 1.0
    except Exception:
        volatility_ratio = 1.0

    if max_spread_points > 0 and spread_points > max_spread_points * 1.75:
        mode = "blocked"
        multiplier = 0.0
        reason = "spread_extreme"
    elif max_spread_points > 0 and spread_points > max_spread_points:
        mode = "spread_stress"
        multiplier = 0.20
        reason = "spread_above_gate"
    elif volatility_ratio >= 2.0:
        mode = "high_volatility"
        multiplier = 0.25
        reason = "volatility_ratio_high"
    elif volatility_ratio >= 1.45:
        mode = "reduced_risk"
        multiplier = 0.50
        reason = "volatility_ratio_elevated"

    return {
        "timestamp_utc": utc_now(),
        "risk_multiplier": round(float(multiplier), 4),
        "mode": mode,
        "reason": reason,
        "spread_points": float(spread_points),
        "max_spread_points": float(max_spread_points),
        "volatility_ratio": round(float(volatility_ratio), 6),
    }


def update_risk_state(symbol: str | None = None, timeframe: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    config = load_config()
    symbol = symbol or (config.get("symbols") or ["XAUEUR"])[0]
    timeframe = timeframe or str(config.get("timeframe", "M15"))
    max_spread_points = float(config.get("native_max_spread_points", 60) or 60)

    try:
        import MetaTrader5 as mt5  # type: ignore
    except Exception as exc:
        payload = {
            "timestamp_utc": utc_now(),
            "risk_multiplier": 0.25,
            "mode": "bootstrap_safe",
            "reason": f"MetaTrader5_unavailable:{exc}",
            "symbol": symbol,
            "timeframe": timeframe,
        }
        if not dry_run:
            atomic_write_json(RISK_STATE_PATH, payload)
        return payload

    initialized = mt5.initialize()
    if not initialized:
        payload = {
            "timestamp_utc": utc_now(),
            "risk_multiplier": 0.25,
            "mode": "bootstrap_safe",
            "reason": f"mt5_initialize_failed:{mt5.last_error()}",
            "symbol": symbol,
            "timeframe": timeframe,
        }
        if not dry_run:
            atomic_write_json(RISK_STATE_PATH, payload)
        return payload

    timeframe_value = getattr(mt5, f"TIMEFRAME_{timeframe}", mt5.TIMEFRAME_M15)
    rates = mt5.copy_rates_from_pos(symbol, timeframe_value, 0, 160)
    tick = mt5.symbol_info_tick(symbol)
    info = mt5.symbol_info(symbol)
    point = float(getattr(info, "point", 0.0) or 0.0)
    spread_points = 0.0
    if tick is not None and point > 0:
        spread_points = abs(float(tick.ask) - float(tick.bid)) / point
    elif info is not None:
        spread_points = float(getattr(info, "spread", 0.0) or 0.0)

    rates_payload = rates if rates is not None else []
    payload = classify_from_rates(rates_payload, spread_points, max_spread_points)
    payload["symbol"] = symbol
    payload["timeframe"] = timeframe

    mt5.shutdown()

    if not dry_run:
        atomic_write_json(RISK_STATE_PATH, payload)
        PROJECT_MQL5_FILES.mkdir(parents=True, exist_ok=True)
        shutil.copy2(RISK_STATE_PATH, PROJECT_MQL5_FILES / RISK_STATE_PATH.name)
        TERMINAL_MQL5_FILES.mkdir(parents=True, exist_ok=True)
        shutil.copy2(RISK_STATE_PATH, TERMINAL_MQL5_FILES / RISK_STATE_PATH.name)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Update native MT5 risk_state.json atomically.")
    parser.add_argument("--symbol", default=None)
    parser.add_argument("--timeframe", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    payload = update_risk_state(args.symbol, args.timeframe, args.dry_run)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
