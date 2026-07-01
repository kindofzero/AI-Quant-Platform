import csv
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\MT5_robot\017_CatBoost")
sys.path.insert(0, str(ROOT))
from mt5_tester import MT5StrategyTesterBridge

BASE = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
TMP = ROOT / "tmp_cfg"
TMP.mkdir(exist_ok=True)
OUT = ROOT / "mt5_jan_refine_sweep.csv"
REPORT = Path(r"D:\MT5_robot\FPMarketsPortable\reports\CatBoostSignalReplayEA.XAUUSD.M12.htm")

COMBOS = [
    ("c52_ml65_sl155_tp22", 0.52, 0.65, 1.55, 2.20),
    ("c55_ml65_sl155_tp22", 0.55, 0.65, 1.55, 2.20),
    ("c58_ml65_sl155_tp22", 0.58, 0.65, 1.55, 2.20),
    ("c60_ml68_sl155_tp22", 0.60, 0.68, 1.55, 2.20),
    ("c62_ml68_sl155_tp22", 0.62, 0.68, 1.55, 2.20),
    ("c65_ml70_sl155_tp22", 0.65, 0.70, 1.55, 2.20),
    ("c58_ml65_sl155_tp25", 0.58, 0.65, 1.55, 2.50),
    ("c60_ml68_sl155_tp25", 0.60, 0.68, 1.55, 2.50),
    ("c55_ml65_sl180_tp30", 0.55, 0.65, 1.80, 3.00),
    ("c60_ml68_sl180_tp30", 0.60, 0.68, 1.80, 3.00),
]

def stop_mt5():
    subprocess.run(["powershell", "-NoProfile", "-Command", "Stop-Process -Name terminal64,metatester64 -Force -ErrorAction SilentlyContinue"], capture_output=True, text=True, timeout=30)

def parse_stats():
    if not REPORT.exists():
        return {"status": "missing_report"}
    bridge = MT5StrategyTesterBridge.__new__(MT5StrategyTesterBridge)
    s = bridge.parse_report_file(REPORT)
    return {
        "status": "ok",
        "trades": int(s.get("trades") or 0),
        "net_pnl": round(float(s.get("net_pnl") or 0.0), 2),
        "profit_pct": round(float(s.get("profit_pct") or s.get("total_return_pct") or 0.0), 3),
        "win_rate_pct": round(float(s.get("win_rate") or 0.0), 2),
        "profit_factor": round(float(s.get("profit_factor") or 0.0), 3),
        "max_dd_pct": round(float(s.get("max_balance_drawdown_pct") or s.get("relative_dd") or 0.0), 2),
        "max_dd_amount": round(float(s.get("max_balance_drawdown") or s.get("max_drawdown") or 0.0), 2),
        "expected_payoff": round(float(s.get("expected_payoff") or 0.0), 3),
        "quality_status": str(s.get("quality_status") or ""),
        "quality_reason": str(s.get("quality_reason") or "")[:160],
    }

def run(label, conf, ml, sl, tp):
    cfg = dict(BASE)
    cfg.update({
        "symbols": ["XAUUSD"], "timeframe": "M12", "history_bars": 5000,
        "backtest_start_date": "2026-01-01", "backtest_end_date": "2026-02-01",
        "backtest_initial_deposit": 500.0, "backtest_currency": "EUR",
        "entry_confidence_threshold": conf, "ml_probability_threshold": ml,
        "countertrend_buy_filter_enabled": True, "bearish_reversal_sell_enabled": True,
        "atr_stop_multiple": sl, "take_profit_multiple": tp,
        "risk_per_trade": 0.02, "backtest_lot_mode": "auto", "backtest_fixed_lot": 0.5,
        "backtest_close_on_flat_signal": False,
        "ensemble_uncertainty_filter_enabled": False,
        "wsl_mamba2_blend_weight": 0.15, "backtest_wsl_mamba2_blend_weight": 0.15,
    })
    cfg_path = TMP / f"mt5_refine_{label}.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    if REPORT.exists():
        REPORT.unlink()
    stop_mt5()
    t0 = time.time()
    print(f"RUN {label}", flush=True)
    proc = subprocess.run([sys.executable, "main.py", "--mode", "mt5-backtest", "--config", str(cfg_path)], cwd=str(ROOT), capture_output=True, text=True, timeout=900)
    elapsed = round(time.time() - t0, 1)
    row = {"label": label, "conf": conf, "ml": ml, "atr_stop": sl, "tp_mult": tp, "risk": 0.02, "elapsed_s": elapsed, "rc": proc.returncode}
    row.update(parse_stats())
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
            print(f"SKIP {combo[0]}", flush=True)
            continue
        rows.append(run(*combo))
        with OUT.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
    print(f"SAVED {OUT}", flush=True)

if __name__ == "__main__":
    main()
