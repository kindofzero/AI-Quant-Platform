import csv
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(r"D:\MT5_robot\017_CatBoost")
BASE = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
TMP = ROOT / "tmp_cfg"
TMP.mkdir(exist_ok=True)
OUT = ROOT / "mt5_jan_quick_sweep.csv"
REPORT = Path(r"D:\MT5_robot\FPMarketsPortable\reports\CatBoostSignalReplayEA.XAUUSD.M12.htm")

COMBOS = [
    ("wide_tp_50_65_auto_r2", 0.50, 0.65, True, True, 1.80, 3.00, 0.02, "auto", 0.50, False),
    ("tight60_68_auto_r2", 0.60, 0.68, True, True, 1.55, 2.20, 0.02, "auto", 0.50, False),
    ("base55_65_auto_r2", 0.55, 0.65, True, True, 1.55, 2.20, 0.02, "auto", 0.50, False),
    ("tight_stop_55_62_auto_r2", 0.55, 0.62, True, True, 1.20, 2.00, 0.02, "auto", 0.50, False),
    ("wide_tp_50_65_auto_r1", 0.50, 0.65, True, True, 1.80, 3.00, 0.01, "auto", 0.50, False),
    ("tight60_68_auto_r1", 0.60, 0.68, True, True, 1.55, 2.20, 0.01, "auto", 0.50, False),
    ("wide_tp_50_65_fixed001", 0.50, 0.65, True, True, 1.80, 3.00, 0.02, "fixed", 0.01, False),
]


def stop_mt5():
    subprocess.run([
        "powershell", "-NoProfile", "-Command",
        "Stop-Process -Name terminal64,metatester64 -Force -ErrorAction SilentlyContinue"
    ], capture_output=True, text=True, timeout=30)


def numbers(cells):
    out = []
    for cell in cells:
        text = str(cell).replace("\xa0", " ")
        for match in re.finditer(r"[-+]?\d[\d\s]*(?:[.,]\d+)?", text):
            token = match.group(0).replace(" ", "").replace(",", ".")
            try:
                out.append(float(token))
            except ValueError:
                pass
    return out


def parse_report():
    if not REPORT.exists():
        return {"parse_status": "missing_report"}
    raw = REPORT.read_bytes()
    text = raw.decode("utf-16", errors="ignore") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("cp1251", errors="ignore")
    soup = BeautifulSoup(text, "html.parser")
    rows = []
    for row in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
        ns = numbers(cells)
        if ns:
            rows.append({"cells": cells, "nums": ns})
    stats = {"parse_status": "ok", "net_pnl": 0.0, "profit_factor": 0.0, "trades": 0, "deals": 0, "win_rate_pct": 0.0, "max_dd_pct": 0.0}
    # MT5 report has stable metric order even if labels are mojibake.
    for idx, item in enumerate(rows):
        ns = item["nums"]
        if len(ns) >= 3 and stats["net_pnl"] == 0.0:
            # The stats block row after bars/ticks/symbols has net, gross profit, gross loss.
            if idx >= 25 and abs(ns[0]) < 100000 and abs(ns[1]) < 100000 and abs(ns[2]) < 100000:
                # Avoid parameter rows by requiring nearby report stats shape.
                if len(ns) == 3 or len(ns) >= 6:
                    stats["net_pnl"] = ns[0]
                    break
    # More reliable fixed positions in current MT5 report numeric-row list.
    try:
        # Find trades row by pattern: first number total trades, then short count/percent, long count/percent.
        trade_candidates = []
        for item in rows:
            ns = item["nums"]
            if len(ns) >= 5 and 1 <= ns[0] <= 10000 and 0 <= ns[2] <= 100 and 0 <= ns[4] <= 100:
                if int(ns[1] + ns[3]) == int(ns[0]) or abs((ns[1] + ns[3]) - ns[0]) <= 1:
                    trade_candidates.append(ns)
        if trade_candidates:
            t = trade_candidates[0]
            stats["trades"] = int(t[0])
        deal_candidates = []
        for item in rows:
            ns = item["nums"]
            if len(ns) >= 5 and stats["trades"] and int(ns[0]) >= stats["trades"] and 0 <= ns[2] <= 100 and 0 <= ns[4] <= 100:
                if int(ns[1] + ns[3]) == int(stats["trades"]):
                    deal_candidates.append(ns)
        if deal_candidates:
            d = deal_candidates[0]
            stats["deals"] = int(d[0])
            stats["win_rate_pct"] = float(d[2])
        # Profit factor row usually has PF as first number after the gross profit/loss rows.
        for item in rows:
            ns = item["nums"]
            if len(ns) >= 3 and 0 <= ns[0] <= 100 and -1000 <= ns[1] <= 1000 and 0 <= ns[2] <= 1000:
                # Prefer PF rows that appear before trade list and after main money rows.
                if stats["profit_factor"] == 0.0 and ns[0] != 0:
                    stats["profit_factor"] = float(ns[0])
        dd_vals = []
        for item in rows:
            for n in item["nums"]:
                if 0 <= n <= 100:
                    dd_vals.append(n)
        # Use app parser if possible for exact metrics.
        try:
            sys.path.insert(0, str(ROOT))
            from mt5_tester import MT5StrategyTesterBridge
            bridge = MT5StrategyTesterBridge.__new__(MT5StrategyTesterBridge)
            parsed = bridge.parse_report_file(REPORT)
            for k in ("net_pnl", "profit_factor", "trades"):
                if parsed.get(k) is not None:
                    stats[k] = parsed[k]
            if parsed.get("win_rate") is not None:
                stats["win_rate_pct"] = float(parsed["win_rate"]) * 100.0 if float(parsed["win_rate"]) <= 1 else float(parsed["win_rate"])
            if parsed.get("relative_dd") is not None:
                stats["max_dd_pct"] = float(parsed["relative_dd"]) * 100.0 if float(parsed["relative_dd"]) <= 1 else float(parsed["relative_dd"])
            if parsed.get("balance_drawdown_relative") is not None:
                stats["max_dd_pct"] = float(parsed["balance_drawdown_relative"])
        except Exception as exc:
            stats["parser_fallback_error"] = str(exc)[:120]
    except Exception as exc:
        stats["parse_status"] = "error"
        stats["parse_error"] = str(exc)
    return stats


def run_combo(combo):
    label, conf, ml, ctr, bear, sl, tp, risk, lot_mode, fixed_lot, close_flat = combo
    cfg = dict(BASE)
    cfg.update({
        "symbols": ["XAUUSD"],
        "timeframe": "M12",
        "history_bars": 5000,
        "backtest_start_date": "2026-01-01",
        "backtest_end_date": "2026-02-01",
        "backtest_initial_deposit": 500.0,
        "backtest_currency": "EUR",
        "entry_confidence_threshold": conf,
        "ml_probability_threshold": ml,
        "countertrend_buy_filter_enabled": ctr,
        "bearish_reversal_sell_enabled": bear,
        "atr_stop_multiple": sl,
        "take_profit_multiple": tp,
        "risk_per_trade": risk,
        "backtest_lot_mode": lot_mode,
        "backtest_fixed_lot": fixed_lot,
        "backtest_close_on_flat_signal": close_flat,
        "ensemble_uncertainty_filter_enabled": False,
        "wsl_mamba2_blend_weight": 0.15,
        "backtest_wsl_mamba2_blend_weight": 0.15,
    })
    cfg_path = TMP / f"mt5_jan_{label}.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    if REPORT.exists():
        REPORT.unlink()
    stop_mt5()
    t0 = time.time()
    print(f"RUN {label}", flush=True)
    proc = subprocess.run([sys.executable, "main.py", "--mode", "mt5-backtest", "--config", str(cfg_path)], cwd=str(ROOT), capture_output=True, text=True, timeout=900)
    elapsed = round(time.time() - t0, 1)
    stats = parse_report()
    row = {
        "label": label, "conf": conf, "ml": ml, "ctr_buy": ctr, "bear_sell": bear,
        "atr_stop": sl, "tp_mult": tp, "risk": risk, "lot_mode": lot_mode,
        "fixed_lot": fixed_lot, "close_flat": close_flat, "elapsed_s": elapsed,
        "rc": proc.returncode,
    }
    row.update(stats)
    print(row, flush=True)
    return row


def main():
    rows = []
    if OUT.exists():
        with OUT.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    done = {r["label"] for r in rows}
    for combo in COMBOS:
        if combo[0] in done:
            print(f"SKIP {combo[0]}")
            continue
        row = run_combo(combo)
        rows.append(row)
        with OUT.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    print(f"SAVED {OUT}")

if __name__ == "__main__":
    main()
