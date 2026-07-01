#!/usr/bin/env python
"""Grid-search M0063 across months and parameter combinations.

Goal: find a configuration with high WR, low DD, strong PF, and good monthly profit
on XAUUSD M12. The director model only meaningfully differentiated when
ensemble_uncertainty_filter is OFF, so we keep it off and sweep:
  - month windows (2025-11 .. 2026-03)
  - entry_confidence_threshold
  - ml_probability_threshold
  - countertrend / bearish_reversal toggles
  - atr_stop_multiple / take_profit_multiple
"""

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

import json
import os
import subprocess
import sys
import tempfile
import time
import csv

ROOT = _Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.json"
OUT_DIR = ROOT / "outputs"
RESULTS_CSV = ROOT / "m0063_grid_results.csv"

MONTHS = [
    ("2025-11-01", "2025-12-01", "Nov2025"),
    ("2025-12-01", "2026-01-01", "Dec2025"),
    ("2026-01-01", "2026-02-01", "Jan2026"),
    ("2026-02-01", "2026-03-01", "Feb2026"),
]

# Grid: keep things compact (parallelism handled at process level later if needed)
PARAM_GRID = [
    # (conf_thr, ml_thr, ctr_buy, bear_sell, atr_stop, tp_mult, label)
    (0.55, 0.65, True,  True,  1.55, 2.2, "base55_65_strict"),
    (0.60, 0.68, True,  True,  1.55, 2.2, "tight60_68"),
    (0.55, 0.68, False, False, 1.55, 2.5, "noctrbear_55_68_tp25"),
    (0.55, 0.62, True,  True,  1.20, 2.0, "tight_stop_55_62"),
    (0.50, 0.65, True,  True,  1.80, 3.0, "wide_tp_50_65"),
    (0.62, 0.70, True,  True,  1.55, 2.2, "veryTight_62_70"),
]


def patch_cfg(base, start, end, conf_thr, ml_thr, ctr_buy, bear_sell, atr_stop, tp_mult):
    c = dict(base)
    c["backtest_start_date"] = start
    c["backtest_end_date"] = end
    c["entry_confidence_threshold"] = conf_thr
    c["ml_probability_threshold"] = ml_thr
    c["countertrend_buy_filter_enabled"] = ctr_buy
    c["bearish_reversal_sell_enabled"] = bear_sell
    c["atr_stop_multiple"] = atr_stop
    c["take_profit_multiple"] = tp_mult
    # ensure our fixes stay in
    c["ensemble_uncertainty_filter_enabled"] = False
    c["wsl_mamba2_blend_weight"] = 0.15
    c["backtest_wsl_mamba2_blend_weight"] = 0.15
    return c


def parse_stats_from_stdout(stdout):
    in_block = False
    stats = {}
    for raw in stdout.splitlines():
        line = raw.strip()
        if line.startswith("Backtest stats:"):
            in_block = True
            continue
        if not in_block:
            continue
        if line == "" or line.startswith("Sample trade"):
            break
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            try:
                stats[k] = float(v)
            except ValueError:
                stats[k] = v
    return stats


def run_once(temp_cfg_path):
    cmd = [sys.executable, str(ROOT / "main.py"), "--mode", "backtest", "--config", str(temp_cfg_path)]
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=540)
        elapsed = time.time() - t0
        stats = parse_stats_from_stdout(proc.stdout or "")
        return stats, elapsed, proc.returncode
    except subprocess.TimeoutExpired:
        return {}, 540.0, -1


def main():
    base = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    deposit = float(base.get("backtest_initial_deposit", 500.0))

    # Resume from existing CSV: skip (month, preset) pairs already done.
    rows = []
    done = set()
    if RESULTS_CSV.exists():
        with open(RESULTS_CSV, "r", encoding="utf-8") as f:
            rd = csv.DictReader(f)
            for r in rd:
                rows.append(r)
                done.add((r["month"], r["preset"]))
        if done:
            print(f"Resuming: {len(done)} combos already in CSV")

    total = len(MONTHS) * len(PARAM_GRID)
    i = 0
    for (start, end, mlabel) in MONTHS:
        for (conf_thr, ml_thr, ctr_buy, bear_sell, atr_stop, tp_mult, plabel) in PARAM_GRID:
            i += 1
            if (mlabel, plabel) in done:
                print(f"[{i}/{total}] {mlabel}/{plabel} SKIP (cached)")
                continue
            cfg = patch_cfg(base, start, end, conf_thr, ml_thr, ctr_buy, bear_sell, atr_stop, tp_mult)
            with tempfile.NamedTemporaryFile(mode="w", suffix=".json", dir=str(ROOT / "tmp_cfg"),
                                              delete=False, encoding="utf-8") as tf:
                json.dump(cfg, tf, indent=2)
                tp = tf.name
            print(f"[{i}/{total}] {mlabel}/{plabel} conf={conf_thr} ml={ml_thr} ctr={ctr_buy} bear={bear_sell} "
                  f"sl={atr_stop} tp={tp_mult}")
            stats, elapsed, rc = run_once(tp)
            try:
                os.unlink(tp)
            except OSError:
                pass

            def _num(key):
                v = stats.get(key)
                if v is None or v == "None" or v == "":
                    return 0.0
                try:
                    return float(v)
                except (TypeError, ValueError):
                    return 0.0

            trades = _num("trades")
            pnl = _num("net_pnl")
            wr = _num("win_rate")
            if wr > 1: wr /= 100
            dd = _num("max_drawdown")
            if dd > 1: dd /= 100
            pf = _num("profit_factor")
            score = _num("score")
            sharpe = _num("sharpe_ratio")
            ret_pct = pnl / deposit * 100 if deposit else 0
            row = {
                "month": mlabel, "preset": plabel, "start": start, "end": end,
                "conf_thr": conf_thr, "ml_thr": ml_thr,
                "ctr_buy": ctr_buy, "bear_sell": bear_sell,
                "atr_stop": atr_stop, "tp_mult": tp_mult,
                "trades": int(trades), "net_pnl": round(pnl, 2),
                "return_pct": round(ret_pct, 2),
                "win_rate_pct": round(wr * 100, 1),
                "max_dd_pct": round(dd * 100, 1),
                "profit_factor": round(pf, 3),
                "sharpe": round(sharpe, 3),
                "score": round(score, 2),
                "elapsed_s": round(elapsed, 1),
                "rc": rc,
            }
            rows.append(row)
            status = "OK" if trades > 0 else "0T"
            print(f"   {status}  trades={int(trades)}  pnl=${pnl:+.2f}  WR={wr*100:.1f}%  DD={dd*100:.1f}%  PF={pf:.2f}  Score={score:.1f}  [{elapsed:.0f}s]")

            # Incremental write so we see results as they come
            if rows:
                with open(RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                    w.writeheader()
                    w.writerows(rows)

    print(f"\nSaved: {RESULTS_CSV}")

    # Top picks (by combo of score + profit_factor + return)
    def rank(r):
        if r["trades"] < 3:
            return -1e9
        return r["score"] + r["profit_factor"] * 10 + r["return_pct"] * 0.5 - r["max_dd_pct"] * 0.3
    rows_sorted = sorted(rows, key=rank, reverse=True)
    print("\nTop 10 by composite rank:")
    print(f"{'month':<8} {'preset':<24} {'tr':>3} {'pnl':>8} {'ret%':>6} {'WR%':>5} {'DD%':>5} {'PF':>5} {'Sc':>5}")
    for r in rows_sorted[:10]:
        print(f"{r['month']:<8} {r['preset']:<24} {r['trades']:>3} {r['net_pnl']:>+8.2f} {r['return_pct']:>+6.1f} "
              f"{r['win_rate_pct']:>5.1f} {r['max_dd_pct']:>5.1f} {r['profit_factor']:>5.2f} {r['score']:>5.1f}")


if __name__ == "__main__":
    main()
