"""Coarse parameter sweep for M0056 XAUEUR M15 - Phase 1."""
from __future__ import annotations

import csv
import itertools
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "outputs" / "m0056_sweep"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ENTRY_CONFIDENCE = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75]
ML_PROB_THRESHOLD = [0.70, 0.75, 0.78, 0.82]
ATR_STOP = [1.0, 1.3, 1.5, 1.8]
TAKE_PROFIT = [2.0, 2.5, 3.0, 3.5, 4.0]
MAMBA2_BLEND = [0.10, 0.20, 0.30, 0.40]

SYMBOL = "XAUEUR"
TIMEFRAME = "M15"
BARS = 5000
START = "2026-01-01"
END = "2026-02-01"
DEPOSIT = 500.0


def calc_score(wr, pf, pnl_pct, dd, trades):
    return (
        min(wr * 100, 100) * 0.3
        + min(pf * 30, 100) * 0.25
        + min(max(pnl_pct, 0), 100) * 0.25
        + max(0, 100 - max(0, (dd - 20) * 2)) * 0.1
        + min(trades / 50 * 100, 100) * 0.1
    )


def main():
    combos = list(itertools.product(
        ENTRY_CONFIDENCE, ML_PROB_THRESHOLD, ATR_STOP, TAKE_PROFIT, MAMBA2_BLEND
    ))
    total = len(combos)
    print("COARSE SWEEP: {} combinations".format(total))
    print("=" * 70)

    config_path = ROOT / "config.json"
    backup_path = ROOT / ".runtime" / "m0056_config_backup.json"
    original = json.loads(config_path.read_text(encoding="utf-8"))
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    backup_path.write_text(json.dumps(original, indent=2), encoding="utf-8")

    results = []
    best_score = 0
    best_params = None
    t0 = time.time()

    for i, (ec, ml, atr, tp, mb) in enumerate(combos, 1):
        print("[{}/{}] ec={} ml={} atr={} tp={} mb={} ... ".format(i, total, ec, ml, atr, tp, mb), end="", flush=True)

        cfg = dict(original)
        cfg["entry_confidence_threshold"] = ec
        cfg["ml_probability_threshold"] = ml
        cfg["atr_stop_multiple"] = atr
        cfg["take_profit_multiple"] = tp
        cfg["wsl_mamba2_blend_weight"] = mb
        cfg["risk_per_trade"] = 0.012
        cfg["max_drawdown"] = 0.15
        cfg["profit_lock_trigger"] = 0.08
        cfg["profit_lock_giveback"] = 0.03
        cfg["max_trades_per_day"] = 4
        cfg["regime_ev_filter_enabled"] = True
        config_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        try:
            r = subprocess.run(
                [sys.executable, str(ROOT / "main.py"),
                 "--mode", "backtest", "--symbols", SYMBOL, "--timeframe", TIMEFRAME,
                 "--bars", str(BARS), "--start-date", START, "--end-date", END,
                 "--initial-deposit", str(DEPOSIT), "--lot-mode", "auto",
                 "--entry-confidence-threshold", str(ec)],
                capture_output=True, text=True, timeout=600, cwd=str(ROOT),
            )
            out = r.stdout + r.stderr

            stats = {}
            in_s = False
            for line in out.split("\n"):
                s = line.strip()
                if s.startswith("Backtest stats:"):
                    in_s = True
                    continue
                if in_s:
                    if s.startswith("Walk-forward") or s.startswith("Sample trade:") or s.startswith("Saved "):
                        in_s = False
                        continue
                    if ":" in s:
                        k, _, v = s.partition(":")
                        try:
                            stats[k.strip()] = float(v.strip())
                        except (ValueError, TypeError):
                            pass

            if stats:
                wr = stats.get("win_rate", 0)
                pnl = stats.get("net_pnl", 0)
                dd = stats.get("max_drawdown", 0)
                pf = stats.get("profit_factor", 0)
                trades = int(stats.get("trades", 0))
                pnl_pct = pnl / DEPOSIT * 100
                sc = calc_score(wr, pf, pnl_pct, dd * 100, trades)

                row = {
                    "ec": ec, "ml": ml, "atr": atr, "tp": tp, "mb": mb,
                    "trades": trades, "wr": round(wr * 100, 1), "pnl": round(pnl_pct, 1),
                    "pf": round(pf, 2), "dd": round(dd * 100, 1), "score": round(sc, 1),
                }
                results.append(row)
                elapsed = time.time() - t0
                eta = (elapsed / i) * (total - i) if i > 0 else 0
                print("WR={}% PF={} PnL={}% DD={}% Score={} [{:.0f}s, ETA {:.0f}min]".format(
                    row["wr"], row["pf"], row["pnl"], row["dd"], row["score"], elapsed, eta / 60))
                if sc > best_score:
                    best_score = sc
                    best_params = row
            else:
                print("NO RESULT")
        except Exception as e:
            print("ERROR: {}".format(e))

        # Save every 20 combos
        if len(results) > 0 and i % 20 == 0:
            results.sort(key=lambda r: r["score"], reverse=True)
            csv_path = OUTPUT_DIR / "m0056_coarse_sweep.csv"
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=results[0].keys())
                w.writeheader()
                w.writerows(results)
            print("  [saved {} results]".format(len(results)))

    # Restore original config
    config_path.write_text(json.dumps(original, indent=2), encoding="utf-8")

    # Final save
    if results:
        results.sort(key=lambda r: r["score"], reverse=True)
        csv_path = OUTPUT_DIR / "m0056_coarse_sweep.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=results[0].keys())
            w.writeheader()
            w.writerows(results)

        elapsed = time.time() - t0
        print("\n" + "=" * 70)
        print("COARSE DONE in {:.1f}min. {}/{} valid.".format(elapsed / 60, len(results), total))
        print("TOP 15:")
        for r in results[:15]:
            print("  Score={} WR={}% PF={} PnL={}% DD={}% | ec={} ml={} atr={} tp={} mb={}".format(
                r["score"], r["wr"], r["pf"], r["pnl"], r["dd"], r["ec"], r["ml"], r["atr"], r["tp"], r["mb"]))

        if best_params:
            print("\nBEST: Score={} WR={}% PnL={}% DD={}%".format(
                best_params["score"], best_params["wr"], best_params["pnl"], best_params["dd"]))

            out_path = OUTPUT_DIR / "m0056_coarse_best.json"
            out_path.write_text(json.dumps(best_params, indent=2), encoding="utf-8")
            print("Best params saved to {}".format(out_path))
    else:
        print("No results collected.")

    print("\nFull results: {}".format(OUTPUT_DIR / "m0056_coarse_sweep.csv"))


if __name__ == "__main__":
    main()
