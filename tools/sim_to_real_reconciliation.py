#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
sim_to_real_reconciliation.py -- Sim-to-real gap analyzer + cost stress.

READ-ONLY. Aggregates the pre-computed parity triples in outputs/parity/
(python_backtest_* vs mt5_export_*, summarized in compare_*.json) into a
reconciliation report. NO MT5 run required.

For every config it measures how much of the Python-backtest result actually
survived on MT5 real ticks:
  - PnL capture  = mt5_net_pnl / py_net_pnl          (how much profit survived)
  - sign flip    = py profit  -> mt5 loss            (the killer)
  - fill ratio   = mt5_trades / py_trades            (orders that never filled)
  - dd blow-up   = mt5_dd% - py_dd%
  - cost drag    = py_net_pnl - mt5_net_pnl          (realized $ lost to reality)

Cost stress: apply k x the OBSERVED real cost drag back onto the Python sim and
count how many once-profitable configs still survive (k = 0, 1, 1.5, 2, 3).

Outputs (ASCII-only):
  reports/sim_to_real_reconciliation.csv
  reports/sim_to_real_reconciliation.md
  reports/sim_to_real_window_coverage.csv   (diagnoses the PBO/CSCV grid hole)
"""
import os, re, csv, json, glob, statistics, collections, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARITY = os.path.join(ROOT, "outputs", "parity")
REPORTS = os.path.join(ROOT, "reports")
os.makedirs(REPORTS, exist_ok=True)

# classify decorative vs real if scenario_status is importable
try:
    sys.path.insert(0, ROOT)
    import scenario_status as _ss
    DECOR = set(getattr(_ss, "DECORATIVE_SCENARIOS", []) or getattr(_ss, "DECORATIVE_KEYS", []))
except Exception:
    DECOR = set()

FNAME = re.compile(r"^compare_(?P<label>.+?)_(?P<symbol>[A-Z0-9]{3,12})_(?P<tf>[A-Z]\d+)_(?P<start>\d{8})_(?P<end>\d{8})\.json$")

def num(x):
    try:
        f = float(x)
        return f if f == f else None  # drop NaN
    except Exception:
        return None

def pick(d, *keys):
    for k in keys:
        if k in d and num(d[k]) is not None:
            return num(d[k])
    return None

def scenario_key(label):
    # strip leading model id + common flags to expose the scenario name
    s = re.sub(r"^M\d+_", "", label)
    s = re.sub(r"^(evon|evoff)_", "", s)
    s = re.sub(r"^c\d+_", "", s)
    s = re.sub(r"^schoolrisk_(on|off)_", "", s)
    return s

def is_decor(label):
    sk = scenario_key(label)
    if sk in DECOR:
        return True
    return any(d and d in label for d in DECOR)

rows = []
cov = collections.defaultdict(set)   # scenario_key -> set(window)
for f in sorted(glob.glob(os.path.join(PARITY, "compare_*.json"))):
    m = FNAME.match(os.path.basename(f))
    try:
        d = json.load(open(f, encoding="utf-8"))
    except Exception:
        continue
    ps = d.get("python_stats") or {}
    ms = d.get("mt5_stats") or {}
    if not (ps and ms):
        continue  # need both sides for reconciliation

    label  = d.get("label")  or (m.group("label")  if m else os.path.basename(f))
    symbol = d.get("symbol") or (m.group("symbol") if m else "?")
    tf     = d.get("timeframe") or (m.group("tf") if m else "?")
    window = (m.group("start") + "_" + m.group("end")) if m else "?"

    py_net = pick(ps, "net_pnl")
    ms_net = pick(ms, "net_pnl")
    py_tr  = pick(ps, "trades")
    ms_tr  = pick(ms, "trades")
    py_ret = pick(ps, "total_return_pct")
    ms_ret = pick(ms, "total_return_pct", "profit_pct")
    py_win = pick(ps, "win_rate");  py_win = py_win*100 if (py_win is not None and py_win <= 1.0) else py_win
    ms_win = pick(ms, "win_rate")   # already percent
    py_dd  = pick(ps, "max_drawdown"); py_dd = py_dd*100 if (py_dd is not None and py_dd <= 1.0) else py_dd
    ms_dd  = pick(ms, "max_balance_drawdown_pct", "max_drawdown")
    py_sh  = pick(ps, "sharpe_ratio")
    ms_sh  = pick(ms, "mt5_report_sharpe_ratio", "sharpe_ratio")

    sk = scenario_key(label)
    cov[sk].add(symbol + "|" + tf + "|" + window)

    pnl_capture = (ms_net / py_net) if (py_net not in (None, 0)) else None
    fill_ratio  = (ms_tr / py_tr) if (py_tr not in (None, 0)) else None
    sign_flip   = (py_net is not None and ms_net is not None and py_net > 0 and ms_net <= 0)
    cost_drag   = (py_net - ms_net) if (py_net is not None and ms_net is not None) else None
    dd_blowup   = (ms_dd - py_dd) if (ms_dd is not None and py_dd is not None) else None

    rows.append(dict(
        label=label, scenario=sk, decorative=is_decor(label), symbol=symbol, tf=tf, window=window,
        py_net=py_net, mt5_net=ms_net, pnl_capture=pnl_capture, cost_drag=cost_drag, sign_flip=sign_flip,
        py_trades=py_tr, mt5_trades=ms_tr, fill_ratio=fill_ratio,
        py_ret=py_ret, mt5_ret=ms_ret, py_win=py_win, mt5_win=ms_win,
        py_dd=py_dd, mt5_dd=ms_dd, dd_blowup=dd_blowup, py_sharpe=py_sh, mt5_sharpe=ms_sh,
    ))

def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None

def pct(cond_list):
    n = len(cond_list)
    return (100.0*sum(1 for c in cond_list if c)/n) if n else None

# ---------- write per-config CSV ----------
csv_path = os.path.join(REPORTS, "sim_to_real_reconciliation.csv")
cols = ["label","scenario","decorative","symbol","tf","window","py_net","mt5_net","pnl_capture",
        "cost_drag","sign_flip","py_trades","mt5_trades","fill_ratio","py_ret","mt5_ret",
        "py_win","mt5_win","py_dd","mt5_dd","dd_blowup","py_sharpe","mt5_sharpe"]
with open(csv_path, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader()
    for r in rows: w.writerow(r)

# ---------- cost stress ----------
prof = [r for r in rows if r["py_net"] is not None and r["py_net"] > 0]
def survivors(k):
    if not prof: return None
    s = sum(1 for r in prof if (r["py_net"] - k*(r["cost_drag"] or 0)) > 0)
    return 100.0*s/len(prof)
stress = {k: survivors(k) for k in (0.0, 1.0, 1.5, 2.0, 3.0)}

# ---------- by-family aggregate ----------
byfam = collections.defaultdict(list)
for r in rows: byfam[r["scenario"]].append(r)

def famrow(name, rs):
    return dict(
        scenario=name, n=len(rs), decorative=any(x["decorative"] for x in rs),
        med_pnl_capture=med([x["pnl_capture"] for x in rs]),
        sign_flip_pct=pct([x["sign_flip"] for x in rs]),
        med_fill_ratio=med([x["fill_ratio"] for x in rs]),
        med_py_ret=med([x["py_ret"] for x in rs]),
        med_mt5_ret=med([x["mt5_ret"] for x in rs]),
        med_dd_blowup=med([x["dd_blowup"] for x in rs]),
        med_cost_drag=med([x["cost_drag"] for x in rs]),
    )
fam_rows = sorted((famrow(k,v) for k,v in byfam.items()), key=lambda x:(x["med_pnl_capture"] is None, x["med_pnl_capture"]))

# ---------- window coverage (PBO/CSCV grid diagnosis) ----------
covcsv = os.path.join(REPORTS, "sim_to_real_window_coverage.csv")
all_windows = sorted({w for ws in cov.values() for w in ws})
with open(covcsv, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["scenario","n_windows","windows"])
    for sk in sorted(cov): w.writerow([sk, len(cov[sk]), ";".join(sorted(cov[sk]))])
# largest common window subset
counter = collections.Counter(w for ws in cov.values() for w in ws)
shared_by = {w:c for w,c in counter.items()}
n_scen = len(cov)
fully_shared = [w for w,c in shared_by.items() if c == n_scen]

# ---------- overall ----------
overall = dict(
    configs=len(rows),
    scenarios=len(byfam),
    median_pnl_capture=med([r["pnl_capture"] for r in rows]),
    sign_flip_pct=pct([r["sign_flip"] for r in rows]),
    median_fill_ratio=med([r["fill_ratio"] for r in rows]),
    median_py_ret=med([r["py_ret"] for r in rows]),
    median_mt5_ret=med([r["mt5_ret"] for r in rows]),
    median_dd_blowup=med([r["dd_blowup"] for r in rows]),
    py_profitable=len(prof),
    mt5_profitable=sum(1 for r in rows if r["mt5_net"] is not None and r["mt5_net"]>0),
)

def fmt(x, d=2):
    return "n/a" if x is None else f"{x:.{d}f}"

# ---------- markdown ----------
md = []
md.append("# Sim-to-Real Reconciliation + Cost Stress\n")
md.append("READ-ONLY aggregate over outputs/parity (Python backtest vs MT5 real-tick). No MT5 run.\n")
md.append("## Headline\n")
md.append(f"- Configs reconciled: **{overall['configs']}** across **{overall['scenarios']}** scenarios")
md.append(f"- Python-profitable: **{overall['py_profitable']}** -> MT5-profitable: **{overall['mt5_profitable']}**")
md.append(f"- **Sign-flip rate (py profit -> mt5 loss): {fmt(overall['sign_flip_pct'],1)}%**")
md.append(f"- Median PnL capture (mt5/py): **{fmt(overall['median_pnl_capture'])}**")
md.append(f"- Median fill ratio (mt5/py trades): **{fmt(overall['median_fill_ratio'])}**")
md.append(f"- Median return: Python **{fmt(overall['median_py_ret'])}%** vs MT5 **{fmt(overall['median_mt5_ret'])}%**")
md.append(f"- Median drawdown blow-up (mt5-py): **{fmt(overall['median_dd_blowup'])} pp**\n")
md.append("## Cost stress (apply k x observed real cost drag to the Python sim)\n")
md.append("| k x drag | % of once-profitable configs still profitable |")
md.append("|---|---|")
for k,v in stress.items():
    md.append(f"| {k:g} | {fmt(v,1)}% |")
md.append("")
md.append("## Worst scenarios by surviving PnL (median capture, ascending)\n")
md.append("| scenario | decor | n | PnL capture | sign-flip% | fill ratio | py ret% | mt5 ret% | dd blow-up |")
md.append("|---|---|---|---|---|---|---|---|---|")
for fr in fam_rows[:25]:
    md.append("| {s} | {d} | {n} | {cap} | {sf} | {fr} | {pr} | {mr} | {dd} |".format(
        s=fr["scenario"][:42], d="Y" if fr["decorative"] else "", n=fr["n"],
        cap=fmt(fr["med_pnl_capture"]), sf=fmt(fr["sign_flip_pct"],0), fr=fmt(fr["med_fill_ratio"]),
        pr=fmt(fr["med_py_ret"]), mr=fmt(fr["med_mt5_ret"]), dd=fmt(fr["med_dd_blowup"])))
md.append("")
md.append("## PBO/CSCV grid diagnosis (window coverage)\n")
md.append(f"- Scenarios with parity data: **{n_scen}**")
md.append(f"- Distinct (symbol|tf|window) cells: **{len(all_windows)}**")
md.append(f"- Windows shared by ALL scenarios (usable for CSCV today): **{len(fully_shared)}**")
md.append("- => PBO remains n/a until scenarios are re-run on a COMMON window grid. See sim_to_real_window_coverage.csv.\n")

open(os.path.join(REPORTS, "sim_to_real_reconciliation.md"), "w", encoding="utf-8").write("\n".join(md))

# ---------- console ----------
print("Reconciled", overall["configs"], "configs /", overall["scenarios"], "scenarios")
print("Python-profitable:", overall["py_profitable"], "-> MT5-profitable:", overall["mt5_profitable"])
print("Sign-flip rate:", fmt(overall["sign_flip_pct"],1), "%")
print("Median PnL capture (mt5/py):", fmt(overall["median_pnl_capture"]))
print("Median fill ratio:", fmt(overall["median_fill_ratio"]))
print("Median return py/mt5:", fmt(overall["median_py_ret"]), "/", fmt(overall["median_mt5_ret"]), "%")
print("Median DD blow-up:", fmt(overall["median_dd_blowup"]), "pp")
print("\nCost stress survivors:", {f"{k:g}x": fmt(v,1) for k,v in stress.items()})
print("\nCSCV: windows shared by ALL", n_scen, "scenarios =", len(fully_shared))
print("\nWrote:")
print(" ", csv_path)
print(" ", os.path.join(REPORTS, "sim_to_real_reconciliation.md"))
print(" ", covcsv)
