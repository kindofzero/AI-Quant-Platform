#!/usr/bin/env python
"""
run_auto_backtest.py
====================
РђРІС‚РѕРјР°С‚РёС‡РЅРёР№ РїРµСЂРµР±С–СЂ РїР°СЂР°РјРµС‚СЂС–РІ Р±РµРєС‚РµСЃС‚Сѓ РґР»СЏ РґРѕСЃСЏРіРЅРµРЅРЅСЏ С†С–Р»СЊРѕРІРёС… РјРµС‚СЂРёРє:
  - Score  >= 80
  - Win Rate > 70%
  - Profit  >= 100% РІС–Рґ РїРѕС‡Р°С‚РєРѕРІРѕРіРѕ РґРµРїРѕР·РёС‚Сѓ
  - Max Drawdown РјС–Р¶ 10% С– 20%

Р—Р°РїСѓСЃРє:
    python run_auto_backtest.py

РЎРєСЂРёРїС‚:
  1. Р§РёС‚Р°С” config.json
  2. РџРµСЂРµР±РёСЂР°С” РєРѕРјР±С–РЅР°С†С–С— РїР°СЂР°РјРµС‚СЂС–РІ
  3. Р”Р»СЏ РєРѕР¶РЅРѕС— РєРѕРјР±С–РЅР°С†С–С— Р·Р°РїРёСЃСѓС” С‚РёРјС‡Р°СЃРѕРІРёР№ config С– Р·Р°РїСѓСЃРєР°С”
     python main.py --mode backtest --config <temp_config>
  4. РђРЅР°Р»С–Р·СѓС” СЂРµР·СѓР»СЊС‚Р°С‚ Р· parity summary JSON
  5. Р—Р±РµСЂС–РіР°С” Р·РІРµРґРµРЅСѓ С‚Р°Р±Р»РёС†СЋ Сѓ backtest_sweep_results.csv
  6. Р’РёРІРѕРґРёС‚СЊ РЅР°Р№РєСЂР°С‰Сѓ Р·РЅР°Р№РґРµРЅСѓ РєРѕРЅС„С–РіСѓСЂР°С†С–СЋ
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))


import argparse
import csv
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from itertools import product
from pathlib import Path

# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
# Р¦С–Р»С–
# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
TARGET_SCORE       = 80.0
TARGET_WIN_RATE    = 0.70   # > 70 %
TARGET_PROFIT_PCT  = 1.00   # >= 100 % РІС–Рґ РґРµРїРѕР·РёС‚Сѓ
TARGET_DD_MIN      = 0.10   # >= 10 %
TARGET_DD_MAX      = 0.20   # <= 20 %

# Project root. This script lives in tools/, while config.json and main.py live one
# directory above it. The previous value pointed to tools/ and made the launcher
# fail with: "config.json not found at ...\\tools\\config.json".
ROOT = Path(__file__).resolve().parents[1]

# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
# РџР°СЂР°РјРµС‚СЂРё РїРѕС€СѓРєСѓ
# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
PARAM_GRID: dict[str, list] = {
    # TP/SL ratio (take_profit_multiple / atr_stop_multiple)
    "take_profit_multiple":       [1.5, 2.0, 2.5, 3.0],
    "atr_stop_multiple":          [0.8, 1.0, 1.2, 1.5],
    # Р РёР·РёРє РЅР° СѓРіРѕРґСѓ
    "risk_per_trade":             [0.008, 0.010, 0.012, 0.015],
    # РџРѕСЂС–Рі РІРїРµРІРЅРµРЅРѕСЃС‚С– РІС…РѕРґСѓ
    "entry_confidence_threshold": [0.45, 0.50, 0.55, 0.60],
}

# РњР°РєСЃРёРјСѓРј РєРѕРјР±С–РЅР°С†С–Р№ РґР»СЏ РїРµСЂРµРІС–СЂРєРё (С‰РѕР± РЅРµ Р±С–РіС‚Рё РЅРµСЃРєС–РЅС‡РµРЅРЅРѕ)
MAX_COMBINATIONS = 40

HIGH_WINRATE_GRID: dict[str, list] = {
    "take_profit_multiple": [1.2, 1.5, 1.8, 2.2],
    "atr_stop_multiple": [1.2, 1.5, 1.8, 2.0],
    "risk_per_trade": [0.003, 0.005, 0.007, 0.010],
    "entry_confidence_threshold": [0.55, 0.60, 0.65, 0.70],
    "ml_probability_threshold": [0.60, 0.65, 0.70, 0.75],
}

FAST_HIGH_WINRATE_GRID: dict[str, list] = {
    "take_profit_multiple": [1.2, 1.5],
    "atr_stop_multiple": [1.5, 1.8],
    "risk_per_trade": [0.003, 0.005],
    "entry_confidence_threshold": [0.60, 0.65],
    "ml_probability_threshold": [0.65, 0.70],
}


# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
# Score helper (РґСѓР±Р»СЋС” performance_score.py)
# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
def _clip01(v: float) -> float:
    return max(0.0, min(v, 1.0))


def calculate_backtest_score(stats: dict, initial_deposit: float) -> float:
    def f(k, d=0.0):
        try:
            v = stats.get(k, d)
            if v is None or v == "":
                return d
            n = float(str(v).replace("%", ""))
            return d if (math.isnan(n) or math.isinf(n)) else n
        except Exception:
            return d

    deposit = initial_deposit or f("initial_deposit") or 1.0
    trades = f("trades")
    net_pnl = f("net_pnl")
    win_rate = f("win_rate")
    profit_factor = f("profit_factor")
    max_drawdown = f("max_drawdown")
    expectancy_pct = f("expectancy_pct")

    if win_rate > 1.0:
        win_rate /= 100.0
    if max_drawdown > 1.0:
        max_drawdown /= 100.0
    if expectancy_pct > 1.0:
        expectancy_pct /= 100.0
    if expectancy_pct <= 0.0 and deposit > 0.0 and trades > 0.0:
        expectancy_pct = (net_pnl / trades) / deposit

    return_pct = net_pnl / deposit if deposit > 0 else 0.0
    score = (
        _clip01(return_pct / 1.0) * 25.0
        + _clip01((profit_factor - 1.0) / 2.0) * 20.0
        + _clip01((win_rate - 0.45) / 0.30) * 15.0
        + _clip01(1.0 - (max_drawdown / 0.25)) * 15.0
        + _clip01(trades / 100.0) * 10.0
        + _clip01(expectancy_pct / 0.005) * 10.0
        + 5.0
    )
    if trades < 20:
        score *= _clip01(trades / 20.0)
    if net_pnl <= 0.0:
        score = min(score, 30.0)
    return round(max(0.0, min(score, 100.0)), 2)


# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
# РџРµСЂРµРІС–СЂРєР° С†С–Р»РµР№
# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
def meets_targets(stats: dict, initial_deposit: float) -> tuple[bool, dict]:
    def f(k, d=0.0):
        try:
            v = stats.get(k, d)
            return d if v is None else float(str(v).replace("%", ""))
        except Exception:
            return d

    win_rate    = f("win_rate")
    net_pnl     = f("net_pnl")
    max_dd      = f("max_drawdown")
    deposit     = initial_deposit or 1.0

    if win_rate > 1.0:
        win_rate /= 100.0
    if max_dd > 1.0:
        max_dd /= 100.0

    profit_pct  = net_pnl / deposit if deposit else 0.0
    score       = calculate_backtest_score(stats, deposit)

    checks = {
        "score":       (score,      score       >= TARGET_SCORE),
        "win_rate":    (win_rate,   win_rate    >  TARGET_WIN_RATE),
        "profit_pct":  (profit_pct, profit_pct  >= TARGET_PROFIT_PCT),
        "drawdown_ok": (max_dd,     TARGET_DD_MIN <= max_dd <= TARGET_DD_MAX),
    }
    ok = all(v[1] for v in checks.values())
    return ok, checks


# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
# РџРѕС€СѓРє РЅРѕРІРѕРіРѕ parity summary РїС–СЃР»СЏ Р·Р°РїСѓСЃРєСѓ
# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
def latest_parity_summary(outputs_dir: Path, after: float) -> dict | None:
    """РџРѕРІРµСЂС‚Р°С” СЂРѕР·С–Р±СЂР°РЅРёР№ JSON РЅР°Р№РЅРѕРІС–С€РѕРіРѕ parity summary, Р·Р°РїРёСЃР°РЅРѕРіРѕ РїС–СЃР»СЏ `after` (unix ts)."""
    best: tuple[float, Path] | None = None
    for p in outputs_dir.glob("**/parity_summary_*.json"):
        mtime = p.stat().st_mtime
        if mtime > after:
            if best is None or mtime > best[0]:
                best = (mtime, p)
    if best is None:
        # РЎРїСЂРѕР±СѓС”РјРѕ С‚Р°РєРѕР¶ РїСЂСЏРјРѕ РІ outputs/
        for p in outputs_dir.glob("parity_*_python_backtest.json"):
            mtime = p.stat().st_mtime
            if mtime > after:
                if best is None or mtime > best[0]:
                    best = (mtime, p)
    if best is None:
        return None
    try:
        return json.loads(best[1].read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"  [WARN] Cannot parse {best[1]}: {exc}")
        return None


def parse_stats_from_stdout(stdout: str) -> dict:
    stats: dict = {}
    in_stats = False
    for line in stdout.splitlines():
        if line.strip() == "Backtest stats:":
            in_stats = True
            continue
        if in_stats:
            if not line.startswith("  "):
                break
            match = re.match(r"\s*([A-Za-z0-9_]+):\s*(.+?)\s*$", line)
            if not match:
                continue
            key, raw = match.groups()
            try:
                stats[key] = float(raw.replace("%", ""))
            except Exception:
                stats[key] = raw
    return stats


def choose_grid(profile: str) -> dict[str, list]:
    if profile == "high-winrate":
        return HIGH_WINRATE_GRID
    if profile == "fast-high-winrate":
        return FAST_HIGH_WINRATE_GRID
    return PARAM_GRID


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Auto backtest optimizer")
    parser.add_argument("--config", default=str(ROOT / "config.json"), help="Base config path")
    parser.add_argument("--profile", choices=["default", "high-winrate", "fast-high-winrate"], default="default")
    parser.add_argument("--max-combinations", type=int, default=None)
    parser.add_argument("--timeout", type=int, default=600, help="Timeout per backtest in seconds")
    parser.add_argument("--target-win-rate", type=float, default=TARGET_WIN_RATE)
    parser.add_argument("--target-profit-pct", type=float, default=TARGET_PROFIT_PCT)
    parser.add_argument("--smoke", action="store_true", help="Run only one quick combination")
    return parser.parse_args()


# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
# Р“РµРЅРµСЂР°С‚РѕСЂ РєРѕРјР±С–РЅР°С†С–Р№ (РѕР±РјРµР¶РµРЅРёР№)
# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
def param_combinations(grid: dict[str, list], max_n: int):
    keys = list(grid.keys())
    values = [grid[k] for k in keys]
    combos = list(product(*values))
    # РџСЂС–РѕСЂРёС‚РµС‚: СЂС–РІРЅРѕРјС–СЂРЅРёР№ Р·СЂС–Р· РїРѕ РІСЃСЊРѕРјСѓ РїСЂРѕСЃС‚РѕСЂСѓ
    step = max(1, len(combos) // max_n)
    selected = combos[::step][:max_n]
    for combo in selected:
        yield dict(zip(keys, combo))


# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
# РћСЃРЅРѕРІРЅР° Р»РѕРіС–РєР°
# в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
def main() -> None:
    args = parse_args()
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = ROOT / config_path
    if not config_path.exists():
        print(f"[ERROR] config.json not found at {config_path}")
        sys.exit(1)

    grid = choose_grid(args.profile)
    max_combinations = args.max_combinations if args.max_combinations is not None else MAX_COMBINATIONS
    if args.smoke:
        max_combinations = 1

    base_config: dict = json.loads(config_path.read_text(encoding="utf-8"))
    initial_deposit: float = float(base_config.get("backtest_initial_deposit", 500.0))
    outputs_dir = ROOT / "outputs"
    outputs_dir.mkdir(exist_ok=True)

    results: list[dict] = []
    best_result: dict | None = None
    best_score: float = -1.0

    print("=" * 70)
    print("  AUTO BACKTEST OPTIMIZER")
    print(f"  РЎРёРјРІРѕР»: {base_config.get('symbols', ['?'])[0]}  |  TF: {base_config.get('timeframe','?')}")
    print(f"  Р”РµРїРѕР·РёС‚: {initial_deposit}  |  Р”Р°С‚Рё: {base_config.get('backtest_start_date')} вЂ“ {base_config.get('backtest_end_date')}")
    print(f"  РџСЂРѕС„С–Р»СЊ: {args.profile}  |  timeout/run: {args.timeout}s")
    print(f"  Р¦С–Р»С–: Score>=80, WinRate>{args.target_win_rate*100:.0f}%, Profit>={args.target_profit_pct*100:.0f}%, DD 10-20%")
    print("=" * 70)

    combos = list(param_combinations(grid, max_combinations))
    print(f"  Р‘СѓРґРµ РїРµСЂРµРІС–СЂРµРЅРѕ {len(combos)} РєРѕРјР±С–РЅР°С†С–Р№ РїР°СЂР°РјРµС‚СЂС–РІ\n")

    for idx, params in enumerate(combos, start=1):
        tag = "_".join(f"{k[:3]}{v}" for k, v in params.items())
        print(f"[{idx:02d}/{len(combos)}] {params}")

        # РўРёРјС‡Р°СЃРѕРІРёР№ РєРѕРЅС„С–Рі
        temp_cfg = {**base_config, **params}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", dir=ROOT, delete=False, encoding="utf-8"
        ) as tf:
            json.dump(temp_cfg, tf, indent=2, ensure_ascii=False)
            temp_path = tf.name

        before_ts = time.time()
        try:
            proc = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "--mode", "backtest", "--config", temp_path],
                capture_output=True,
                text=True,
                cwd=str(ROOT),
                timeout=args.timeout,
            )
            elapsed = time.time() - before_ts
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""

            if proc.returncode != 0:
                print(f"  [FAIL] exit={proc.returncode}  elapsed={elapsed:.0f}s")
                logs_dir = ROOT / "logs"
                logs_dir.mkdir(exist_ok=True)
                fail_log = logs_dir / f"auto_backtest_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{idx:03d}.log"
                fail_log.write_text(
                    "COMMAND: " + " ".join([sys.executable, str(ROOT / "main.py"), "--mode", "backtest", "--config", temp_path]) + "\n"
                    + "PARAMS: " + json.dumps(params, ensure_ascii=False) + "\n"
                    + f"EXIT_CODE: {proc.returncode}\n"
                    + f"ELAPSED_SECONDS: {elapsed:.2f}\n\n"
                    + "===== STDOUT =====\n" + stdout + "\n\n"
                    + "===== STDERR =====\n" + stderr + "\n",
                    encoding="utf-8",
                )
                print(f"  Failure log: {fail_log}")
                if stderr:
                    print("  STDERR:", stderr[-400:])
                row = {**params, "status": "error", "score": 0, "win_rate": 0,
                       "profit_pct": 0, "max_drawdown": 0, "trades": 0,
                       "net_pnl": 0, "meets_targets": False, "error": stderr[-200:] or stdout[-200:],
                       "failure_log": str(fail_log)}
                results.append(row)
                continue

            # РџР°СЂСЃРёРјРѕ parity summary
            parity = latest_parity_summary(outputs_dir, before_ts)
            if parity is None:
                stats = parse_stats_from_stdout(stdout)
            else:
                stats = parity.get("stats", parity.get("backtest_stats", {})) or {}
                if not stats:
                    stats = parse_stats_from_stdout(stdout)

            if not stats:
                print(f"  [WARN] РќРµ РІРґР°Р»РѕСЃСЏ Р·С‡РёС‚Р°С‚Рё stats  elapsed={elapsed:.0f}s")
                row = {**params, "status": "no_stats", "score": 0, "win_rate": 0,
                       "profit_pct": 0, "max_drawdown": 0, "trades": 0,
                       "net_pnl": 0, "meets_targets": False, "error": "", "failure_log": ""}
                results.append(row)
                continue

            score  = calculate_backtest_score(stats, initial_deposit)
            ok, checks = meets_targets(stats, initial_deposit)

            wr  = checks["win_rate"][0]
            pp  = checks["profit_pct"][0]
            dd  = checks["drawdown_ok"][0]
            ok = score >= TARGET_SCORE and wr > args.target_win_rate and pp >= args.target_profit_pct and TARGET_DD_MIN <= dd <= TARGET_DD_MAX
            tr  = float(stats.get("trades", 0) or 0)

            status_icon = "вњ…" if ok else "  "
            print(f"  {status_icon}  Score={score:.1f}  WR={wr*100:.1f}%  "
                  f"Profit={pp*100:.1f}%  DD={dd*100:.1f}%  Trades={tr:.0f}  "
                  f"[{elapsed:.0f}s]")

            row = {
                **params,
                "status":       "ok",
                "score":        score,
                "win_rate":     round(wr, 4),
                "profit_pct":   round(pp, 4),
                "max_drawdown": round(dd, 4),
                "trades":       tr,
                "net_pnl":      float(stats.get("net_pnl", 0) or 0),
                "meets_targets": ok,
                "error":        "",
                "failure_log":  "",
            }
            results.append(row)

            if score > best_score:
                best_score = score
                best_result = row.copy()
                best_result["stats"] = stats
                best_result["params"] = params

            if ok:
                print(f"\n  рџЋЇ Р¦Р†Р›Р¬ Р”РћРЎРЇР“РќРЈРўРђ РЅР° РєРѕРјР±С–РЅР°С†С–С— {idx}!\n")
                break

        except subprocess.TimeoutExpired:
            print(f"  [TIMEOUT] > {args.timeout}s, РїСЂРѕРїСѓСЃРєР°С”РјРѕ")
            results.append({**params, "status": "timeout", "score": 0,
                            "win_rate": 0, "profit_pct": 0, "max_drawdown": 0,
                            "trades": 0, "net_pnl": 0, "meets_targets": False, "error": "timeout", "failure_log": ""})
        except Exception as exc:
            print(f"  [ERROR] {exc}")
            results.append({**params, "status": "exception", "score": 0,
                            "win_rate": 0, "profit_pct": 0, "max_drawdown": 0,
                            "trades": 0, "net_pnl": 0, "meets_targets": False, "error": str(exc), "failure_log": ""})
        finally:
            try:
                os.unlink(temp_path)
            except Exception:
                pass

    # в”Ђв”Ђ Р—Р±РµСЂС–РіР°С”РјРѕ CSV в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
    csv_path = ROOT / "backtest_sweep_results.csv"
    if results:
        fieldnames = list(results[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(results)
        print(f"\n  Р РµР·СѓР»СЊС‚Р°С‚Рё Р·Р±РµСЂРµР¶РµРЅРѕ: {csv_path}")

    # в”Ђв”Ђ Р¤С–РЅР°Р»СЊРЅРёР№ Р·РІС–С‚ в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
    print("\n" + "=" * 70)
    winners = [r for r in results if r.get("meets_targets")]
    if winners:
        best = max(winners, key=lambda r: r.get("score", 0))
        print("  рџЏ† РќРђР™РљР РђР©РР™ Р Р•Р—РЈР›Р¬РўРђРў Р©Рћ Р’Р†Р”РџРћР’Р†Р”РђР„ Р¦Р†Р›РЇРњ:")
    elif best_result:
        best = best_result
        print("  вљ пёЏ  Р¦С–Р»С– РЅРµ РґРѕСЃСЏРіРЅСѓС‚Рѕ. РќР°Р№РєСЂР°С‰РёР№ СЂРµР·СѓР»СЊС‚Р°С‚:")
    else:
        print("  вќЊ Р–РѕРґРЅРѕРіРѕ СѓСЃРїС–С€РЅРѕРіРѕ Р·Р°РїСѓСЃРєСѓ.")
        return

    for k, v in best.items():
        if k in ("stats", "params", "error"):
            continue
        print(f"    {k:<30} = {v}")

    # в”Ђв”Ђ Р—Р°РїРёСЃСѓС”РјРѕ РѕРїС‚РёРјР°Р»СЊРЅРёР№ РєРѕРЅС„С–Рі в”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђв”Ђ
    optimal_params = {k: best.get(k) for k in grid.keys()}
    optimal_config = {**base_config, **optimal_params}
    optimal_path = ROOT / "config_optimal.json"
    optimal_path.write_text(json.dumps(optimal_config, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n  РћРїС‚РёРјР°Р»СЊРЅРёР№ РєРѕРЅС„С–Рі Р·Р°РїРёСЃР°РЅРѕ: {optimal_path}")
    print("  РџР°СЂР°РјРµС‚СЂРё:")
    for k, v in optimal_params.items():
        print(f"    {k} = {v}")
    print("=" * 70)


if __name__ == "__main__":
    main()

