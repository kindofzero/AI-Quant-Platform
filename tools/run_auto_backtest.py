#!/usr/bin/env python
"""
run_auto_backtest.py
====================
Автоматичний перебір параметрів бектесту для досягнення цільових метрик:
  - Score  >= 80
  - Win Rate > 70%
  - Profit  >= 100% від початкового депозиту
  - Max Drawdown між 10% і 20%

Запуск:
    python run_auto_backtest.py

Скрипт:
  1. Читає config.json
  2. Перебирає комбінації параметрів
  3. Для кожної комбінації записує тимчасовий config і запускає
     python main.py --mode backtest --config <temp_config>
  4. Аналізує результат з parity summary JSON
  5. Зберігає зведену таблицю у backtest_sweep_results.csv
  6. Виводить найкращу знайдену конфігурацію
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))


import csv
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from itertools import product
from pathlib import Path

# ─────────────────────────────────────────────
# Цілі
# ─────────────────────────────────────────────
TARGET_SCORE       = 80.0
TARGET_WIN_RATE    = 0.70   # > 70 %
TARGET_PROFIT_PCT  = 1.00   # >= 100 % від депозиту
TARGET_DD_MIN      = 0.10   # >= 10 %
TARGET_DD_MAX      = 0.20   # <= 20 %

ROOT = Path(__file__).resolve().parent

# ─────────────────────────────────────────────
# Параметри пошуку
# ─────────────────────────────────────────────
PARAM_GRID: dict[str, list] = {
    # TP/SL ratio (take_profit_multiple / atr_stop_multiple)
    "take_profit_multiple":       [1.5, 2.0, 2.5, 3.0],
    "atr_stop_multiple":          [0.8, 1.0, 1.2, 1.5],
    # Ризик на угоду
    "risk_per_trade":             [0.008, 0.010, 0.012, 0.015],
    # Поріг впевненості входу
    "entry_confidence_threshold": [0.45, 0.50, 0.55, 0.60],
}

# Максимум комбінацій для перевірки (щоб не бігти нескінченно)
MAX_COMBINATIONS = 40


# ─────────────────────────────────────────────
# Score helper (дублює performance_score.py)
# ─────────────────────────────────────────────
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


# ─────────────────────────────────────────────
# Перевірка цілей
# ─────────────────────────────────────────────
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


# ─────────────────────────────────────────────
# Пошук нового parity summary після запуску
# ─────────────────────────────────────────────
def latest_parity_summary(outputs_dir: Path, after: float) -> dict | None:
    """Повертає розібраний JSON найновішого parity summary, записаного після `after` (unix ts)."""
    best: tuple[float, Path] | None = None
    for p in outputs_dir.glob("**/parity_summary_*.json"):
        mtime = p.stat().st_mtime
        if mtime > after:
            if best is None or mtime > best[0]:
                best = (mtime, p)
    if best is None:
        # Спробуємо також прямо в outputs/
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


# ─────────────────────────────────────────────
# Генератор комбінацій (обмежений)
# ─────────────────────────────────────────────
def param_combinations(grid: dict[str, list], max_n: int):
    keys = list(grid.keys())
    values = [grid[k] for k in keys]
    combos = list(product(*values))
    # Пріоритет: рівномірний зріз по всьому простору
    step = max(1, len(combos) // max_n)
    selected = combos[::step][:max_n]
    for combo in selected:
        yield dict(zip(keys, combo))


# ─────────────────────────────────────────────
# Основна логіка
# ─────────────────────────────────────────────
def main() -> None:
    config_path = ROOT / "config.json"
    if not config_path.exists():
        print(f"[ERROR] config.json not found at {config_path}")
        sys.exit(1)

    base_config: dict = json.loads(config_path.read_text(encoding="utf-8"))
    initial_deposit: float = float(base_config.get("backtest_initial_deposit", 500.0))
    outputs_dir = ROOT / "outputs"
    outputs_dir.mkdir(exist_ok=True)

    results: list[dict] = []
    best_result: dict | None = None
    best_score: float = -1.0

    print("=" * 70)
    print("  AUTO BACKTEST OPTIMIZER")
    print(f"  Символ: {base_config.get('symbols', ['?'])[0]}  |  TF: {base_config.get('timeframe','?')}")
    print(f"  Депозит: {initial_deposit}  |  Дати: {base_config.get('backtest_start_date')} – {base_config.get('backtest_end_date')}")
    print("  Цілі: Score>=80, WinRate>70%, Profit>=100%, DD 10-20%")
    print("=" * 70)

    combos = list(param_combinations(PARAM_GRID, MAX_COMBINATIONS))
    print(f"  Буде перевірено {len(combos)} комбінацій параметрів\n")

    for idx, params in enumerate(combos, start=1):
        tag = "_".join(f"{k[:3]}{v}" for k, v in params.items())
        print(f"[{idx:02d}/{len(combos)}] {params}")

        # Тимчасовий конфіг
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
                timeout=600,
            )
            elapsed = time.time() - before_ts
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""

            if proc.returncode != 0:
                print(f"  [FAIL] exit={proc.returncode}  elapsed={elapsed:.0f}s")
                if stderr:
                    print("  STDERR:", stderr[-400:])
                row = {**params, "status": "error", "score": 0, "win_rate": 0,
                       "profit_pct": 0, "max_drawdown": 0, "trades": 0,
                       "net_pnl": 0, "meets_targets": False, "error": stderr[-200:]}
                results.append(row)
                continue

            # Парсимо parity summary
            parity = latest_parity_summary(outputs_dir, before_ts)
            if parity is None:
                # Fallback: спробувати парсити stdout як JSON
                stats: dict = {}
                for line in stdout.split("\n"):
                    line = line.strip()
                    if line.startswith("{") and "net_pnl" in line:
                        try:
                            stats = json.loads(line)
                        except Exception:
                            pass
            else:
                stats = parity.get("stats", parity.get("backtest_stats", {})) or {}

            if not stats:
                print(f"  [WARN] Не вдалося зчитати stats  elapsed={elapsed:.0f}s")
                row = {**params, "status": "no_stats", "score": 0, "win_rate": 0,
                       "profit_pct": 0, "max_drawdown": 0, "trades": 0,
                       "net_pnl": 0, "meets_targets": False, "error": ""}
                results.append(row)
                continue

            score  = calculate_backtest_score(stats, initial_deposit)
            ok, checks = meets_targets(stats, initial_deposit)

            wr  = checks["win_rate"][0]
            pp  = checks["profit_pct"][0]
            dd  = checks["drawdown_ok"][0]
            tr  = float(stats.get("trades", 0) or 0)

            status_icon = "✅" if ok else "  "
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
            }
            results.append(row)

            if score > best_score:
                best_score = score
                best_result = row.copy()
                best_result["stats"] = stats
                best_result["params"] = params

            if ok:
                print(f"\n  🎯 ЦІЛЬ ДОСЯГНУТА на комбінації {idx}!\n")
                break

        except subprocess.TimeoutExpired:
            print(f"  [TIMEOUT] > 600s, пропускаємо")
            results.append({**params, "status": "timeout", "score": 0,
                            "win_rate": 0, "profit_pct": 0, "max_drawdown": 0,
                            "trades": 0, "net_pnl": 0, "meets_targets": False, "error": "timeout"})
        except Exception as exc:
            print(f"  [ERROR] {exc}")
            results.append({**params, "status": "exception", "score": 0,
                            "win_rate": 0, "profit_pct": 0, "max_drawdown": 0,
                            "trades": 0, "net_pnl": 0, "meets_targets": False, "error": str(exc)})
        finally:
            try:
                os.unlink(temp_path)
            except Exception:
                pass

    # ── Зберігаємо CSV ──────────────────────────────────────────────────────
    csv_path = ROOT / "backtest_sweep_results.csv"
    if results:
        fieldnames = list(results[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(results)
        print(f"\n  Результати збережено: {csv_path}")

    # ── Фінальний звіт ───────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    winners = [r for r in results if r.get("meets_targets")]
    if winners:
        best = max(winners, key=lambda r: r.get("score", 0))
        print("  🏆 НАЙКРАЩИЙ РЕЗУЛЬТАТ ЩО ВІДПОВІДАЄ ЦІЛЯМ:")
    elif best_result:
        best = best_result
        print("  ⚠️  Цілі не досягнуто. Найкращий результат:")
    else:
        print("  ❌ Жодного успішного запуску.")
        return

    for k, v in best.items():
        if k in ("stats", "params", "error"):
            continue
        print(f"    {k:<30} = {v}")

    # ── Записуємо оптимальний конфіг ────────────────────────────────────────
    optimal_params = {k: best.get(k) for k in PARAM_GRID.keys()}
    optimal_config = {**base_config, **optimal_params}
    optimal_path = ROOT / "config_optimal.json"
    optimal_path.write_text(json.dumps(optimal_config, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n  Оптимальний конфіг записано: {optimal_path}")
    print("  Параметри:")
    for k, v in optimal_params.items():
        print(f"    {k} = {v}")
    print("=" * 70)


if __name__ == "__main__":
    main()
