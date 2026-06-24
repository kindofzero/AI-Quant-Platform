#!/usr/bin/env python
"""Ultra-fast sweep: XAUUSD M0041."""

import sys as _sys
from pathlib import Path as _Path
_ROOT=_Path(__file__).resolve().parents[1]
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))

import csv, json, os, subprocess, sys, tempfile, time
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PARAM_GRID = {
    "ml_probability_threshold":       [0.50, 0.54, 0.58],
    "entry_confidence_threshold":     [0.05, 0.20, 0.35],
    "risk_per_trade":                 [0.01, 0.03],
    "atr_stop_multiple":              [1.0, 2.0],
    "take_profit_multiple":           [1.5, 3.0],
}

MONTHS = [
    ("2026-01-01", "2026-02-01", "Jan"),
    ("2026-02-01", "2026-03-01", "Feb"),
    ("2026-03-01", "2026-04-01", "Mar"),
    ("2026-04-01", "2026-05-01", "Apr"),
    ("2026-05-01", "2026-06-01", "May"),
]

base_config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
initial_deposit = float(base_config.get("backtest_initial_deposit", 500.0))
outputs_dir = ROOT / "outputs"
outputs_dir.mkdir(exist_ok=True)

def run_bt(cfg, start, end):
    tc = {**cfg, "backtest_start_date": start, "backtest_end_date": end}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", dir=ROOT, delete=False, encoding="utf-8") as tf:
        json.dump(tc, tf, indent=2, ensure_ascii=False); tp = tf.name
    bt = time.time()
    try:
        subprocess.run([sys.executable, str(ROOT/"main.py"), "--mode", "backtest", "--config", tp],
                       capture_output=True, text=True, cwd=str(ROOT), timeout=600)
        bf = None
        for p in outputs_dir.glob("**/*.json"):
            if "parity" in str(p) and "compare" not in str(p) and "mt5" not in str(p):
                mt = p.stat().st_mtime
                if mt > bt and (bf is None or mt > bf[0]): bf = (mt, p)
        st = {}
        if bf:
            try: st = json.loads(bf[1].read_text(encoding="utf-8")).get("stats", {}) or {}
            except: pass
        tr = float(st.get("trades",0) or 0); pnl = float(st.get("net_pnl",0) or 0)
        wr = float(st.get("win_rate",0) or 0)
        if wr > 1: wr /= 100
        dd = float(st.get("max_drawdown",0) or 0)
        if dd > 1: dd /= 100
        pf = float(st.get("profit_factor",0) or 0); sc = float(st.get("score",0) or 0)
        return {"trades":int(tr),"pnl":round(pnl,2),"wr":round(wr*100,1),"dd":round(dd*100,1),"pf":round(pf,3),"score":round(sc,1)}
    except: return {"trades":0,"pnl":0,"wr":0,"dd":0,"pf":0,"score":0}
    finally:
        try: os.unlink(tp)
        except: pass

keys = list(PARAM_GRID.keys())
combos = list(product(*PARAM_GRID.values()))
print(f"Phase 1: {len(combos)} combos x Jan = ~{len(combos)*70//60} min")

results = []
for i, c in enumerate(combos):
    p = dict(zip(keys, c))
    s = run_bt({**base_config, **p}, "2026-01-01", "2026-02-01")
    results.append({**p, **s})
    tag = f"[{i+1}/{len(combos)}]"
    if s["score"] >= 40:
        print(f"  {tag} Sc={s['score']:5.1f} PnL=${s['pnl']:+7.0f} WR={s['wr']:4.0f}% DD={s['dd']:4.0f}% PF={s['pf']:5.2f} T={s['trades']:3d} ml={p['ml_probability_threshold']} c={p['entry_confidence_threshold']} r={p['risk_per_trade']} a={p['atr_stop_multiple']} tp={p['take_profit_multiple']}")

# Sort by score, top 3
top = sorted(results, key=lambda r: -r["score"])[:3]
print(f"\nTop 3 Jan candidates:")
for i,r in enumerate(top):
    print(f"  #{i+1} Sc={r['score']:.1f} PnL=${r['pnl']:+.0f} ml={r['ml_probability_threshold']} c={r['entry_confidence_threshold']} r={r['risk_per_trade']} a={r['atr_stop_multiple']} tp={r['take_profit_multiple']}")

print(f"\nPhase 2: 5-month test for top 3...")
final = []
for rank, cand in enumerate(top):
    print(f"\n  #{rank+1}:")
    monthly = []
    for s,e,l in MONTHS:
        ms = run_bt({**base_config, "ml_probability_threshold": cand["ml_probability_threshold"],
                     "entry_confidence_threshold": cand["entry_confidence_threshold"],
                     "risk_per_trade": cand["risk_per_trade"],
                     "atr_stop_multiple": cand["atr_stop_multiple"],
                     "take_profit_multiple": cand["take_profit_multiple"]}, s, e)
        monthly.append({"m": l, **ms})
        print(f"    {l}: T={ms['trades']:3d} PnL=${ms['pnl']:+7.0f} WR={ms['wr']:4.0f}% DD={ms['dd']:4.0f}% PF={ms['pf']:5.2f} Sc={ms['score']:5.1f}")
    tp = sum(m["pnl"] for m in monthly)
    tt = sum(m["trades"] for m in monthly)
    scs = [m["score"] for m in monthly]
    avg = sum(scs)/5; mn = min(scs); prov = sum(1 for m in monthly if m["pnl"]>0)
    final.append({"rank":rank+1, **{k:cand[k] for k in keys}, "total_pnl":round(tp,2),
                  "ret":round(tp/initial_deposit*100,1), "trades":tt, "avg":round(avg,1),
                  "min":round(mn,1), "months":prov})
    print(f"    => Total PnL=${tp:+.0f} Return={tp/initial_deposit*100:+.1f}% AvgSc={avg:.1f} MinSc={mn:.1f} {prov}/5 months")

print(f"\n{'='*75}")
print(f"  FINAL: XAUUSD M0041 | $500 deposit | 2026")
print(f"{'='*75}")
final.sort(key=lambda r: -r["avg"])
for r in final:
    print(f"  #{r['rank']} AvgSc={r['avg']:.1f} MinSc={r['min']:.1f} PnL=${r['total_pnl']:+.0f} Ret={r['ret']:+.1f}% T={r['trades']} {r['months']}/5")
    print(f"      ml={r['ml_probability_threshold']} conf={r['entry_confidence_threshold']} risk={r['risk_per_trade']} atr={r['atr_stop_multiple']} tp={r['take_profit_multiple']}")
