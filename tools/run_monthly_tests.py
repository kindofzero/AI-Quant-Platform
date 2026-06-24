#!/usr/bin/env python
"""Run monthly backtests for 2026 and collect results."""

import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

import csv
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MONTHS = [
    ("2026-01-01", "2026-02-01", "January"),
    ("2026-02-01", "2026-03-01", "February"),
    ("2026-03-01", "2026-04-01", "March"),
    ("2026-04-01", "2026-05-01", "April"),
    ("2026-05-01", "2026-06-01", "May"),
]

config_path = ROOT / "config.json"
base_config = json.loads(config_path.read_text(encoding="utf-8"))
initial_deposit = float(base_config.get("backtest_initial_deposit", 500.0))
outputs_dir = ROOT / "outputs"
outputs_dir.mkdir(exist_ok=True)

results = []
for start, end, label in MONTHS:
    print(f"\n{'='*60}")
    print(f"  {label} 2026: {start} -> {end}")
    print(f"{'='*60}")

    temp_cfg = {**base_config, "backtest_start_date": start, "backtest_end_date": end}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", dir=ROOT, delete=False, encoding="utf-8") as tf:
        json.dump(temp_cfg, tf, indent=2, ensure_ascii=False)
        temp_path = tf.name

    before_ts = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "--mode", "backtest", "--config", temp_path],
            capture_output=True, text=True, cwd=str(ROOT), timeout=600,
        )
        elapsed = time.time() - before_ts
        stdout = proc.stdout or ""

        # Find parity summary
        best = None
        for p in outputs_dir.glob("**/*.json"):
            if "parity" in str(p) and "compare" not in str(p) and "mt5" not in str(p):
                mtime = p.stat().st_mtime
                if mtime > before_ts:
                    if best is None or mtime > best[0]:
                        best = (mtime, p)

        stats = {}
        if best:
            try:
                data = json.loads(best[1].read_text(encoding="utf-8"))
                stats = data.get("stats", data.get("backtest_stats", {})) or {}
            except Exception:
                pass

        if not stats:
            for line in stdout.split("\n"):
                line = line.strip()
                if line.startswith("{") and "net_pnl" in line:
                    try:
                        stats = json.loads(line)
                    except Exception:
                        pass

        trades = float(stats.get("trades", 0) or 0)
        net_pnl = float(stats.get("net_pnl", 0) or 0)
        win_rate = float(stats.get("win_rate", 0) or 0)
        if win_rate > 1.0:
            win_rate /= 100.0
        max_dd = float(stats.get("max_drawdown", 0) or 0)
        if max_dd > 1.0:
            max_dd /= 100.0
        pf = float(stats.get("profit_factor", 0) or 0)
        score = float(stats.get("score", 0) or 0)

        ret_pct = net_pnl / initial_deposit * 100 if initial_deposit else 0

        row = {
            "month": label,
            "start": start,
            "end": end,
            "trades": int(trades),
            "net_pnl": round(net_pnl, 2),
            "return_pct": round(ret_pct, 2),
            "win_rate": round(win_rate * 100, 1),
            "max_drawdown": round(max_dd * 100, 1),
            "profit_factor": round(pf, 3),
            "score": round(score, 1),
            "elapsed_s": round(elapsed, 1),
        }
        results.append(row)

        status = "OK" if trades > 0 else "NO TRADES"
        print(f"  {status}  Trades={int(trades)}  PnL=${net_pnl:+.2f}  Return={ret_pct:+.1f}%  "
              f"WR={win_rate*100:.1f}%  DD={max_dd*100:.1f}%  PF={pf:.3f}  Score={score:.1f}  [{elapsed:.0f}s]")

    except subprocess.TimeoutExpired:
        print(f"  TIMEOUT > 600s")
        results.append({"month": label, "start": start, "end": end, "trades": 0, "net_pnl": 0,
                         "return_pct": 0, "win_rate": 0, "max_drawdown": 0, "profit_factor": 0,
                         "score": 0, "elapsed_s": 600})
    except Exception as exc:
        print(f"  ERROR: {exc}")
        results.append({"month": label, "start": start, "end": end, "trades": 0, "net_pnl": 0,
                         "return_pct": 0, "win_rate": 0, "max_drawdown": 0, "profit_factor": 0,
                         "score": 0, "elapsed_s": 0})
    finally:
        try:
            os.unlink(temp_path)
        except Exception:
            pass

# Summary
print(f"\n{'='*70}")
print(f"  SUMMARY: WTI M15 | Deposit ${initial_deposit:.0f} | 2026 Monthly Tests")
print(f"{'='*70}")
print(f"  {'Month':<12} {'Trades':>7} {'PnL':>10} {'Return':>8} {'WR':>6} {'DD':>6} {'PF':>6} {'Score':>6}")
print(f"  {'-'*62}")

total_pnl = 0
total_trades = 0
for r in results:
    total_pnl += r["net_pnl"]
    total_trades += r["trades"]
    print(f"  {r['month']:<12} {r['trades']:>7} ${r['net_pnl']:>+9.2f} {r['return_pct']:>+7.1f}% "
          f"{r['win_rate']:>5.1f}% {r['max_drawdown']:>5.1f}% {r['profit_factor']:>6.3f} {r['score']:>6.1f}")

cum_ret = total_pnl / initial_deposit * 100
print(f"  {'-'*62}")
print(f"  {'TOTAL':<12} {total_trades:>7} ${total_pnl:>+9.2f} {cum_ret:>+7.1f}%")
print(f"{'='*70}")

csv_path = ROOT / "monthly_backtest_results_2026.csv"
if results:
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    print(f"\n  Saved: {csv_path}")
