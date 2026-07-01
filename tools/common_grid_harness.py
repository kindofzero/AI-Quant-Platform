#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
common_grid_harness.py -- Common walk-forward grid runner/planner.

PURPOSE
  PBO/CSCV is currently n/a because scenarios were each backtested on a
  DIFFERENT set of windows (clean_oos uses windows relative to each model's
  train_end). CSCV needs a RECTANGULAR matrix: every candidate evaluated on the
  SAME set of OOS windows. This harness defines ONE fixed grid, applies it to
  ALL candidates, tracks coverage (resumable), and -- only when asked -- queues
  the missing (candidate x window) backtests via the existing LocalJobClient.

SAFETY
  - DRY-RUN by default: writes a plan + coverage report, queues NOTHING.
  - Never queues training. Only backtests of already-active models.
  - --enqueue is opt-in and honors --limit. Leakage guard: a window is only
    queued for a candidate whose train_end_date < window start.

OUTPUTS (ASCII-only)
  reports/common_grid_plan.json
  reports/common_grid_plan.md
  reports/common_grid_coverage.csv      (candidate x window matrix: have/miss)

USAGE
  python tools/common_grid_harness.py                       # dry-run, defaults
  python tools/common_grid_harness.py --symbol XAUUSD --tf M15
  python tools/common_grid_harness.py --grid-start 2026-02 --grid-months 5
  python tools/common_grid_harness.py --include-decorative  # roster = all 80
  python tools/common_grid_harness.py --enqueue --limit 20  # queue 20 missing cells
"""
from __future__ import annotations
import os, re, csv, json, glob, argparse, datetime as dt
from dataclasses import dataclass, asdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS = os.path.join(ROOT, "reports")
OUTPUTS = os.path.join(ROOT, "outputs")
LEADERBOARD = os.path.join(ROOT, "research", "leaderboards", "experiment_leaderboard.csv")
os.makedirs(REPORTS, exist_ok=True)
FENCE = chr(96) * 3

try:
    import sys; sys.path.insert(0, ROOT)
    import scenario_status as _ss
    DECOR = set(getattr(_ss, "DECORATIVE_SCENARIOS", None) or getattr(_ss, "DECORATIVE_KEYS", []) or [])
except Exception:
    DECOR = set()

def _month_start(d): return d.replace(day=1)
def _add_months(d, n):
    m = d.month - 1 + n
    return dt.date(d.year + m // 12, m % 12 + 1, 1)
def _parse_date(s):
    s = (s or "").strip()
    for f in ("%Y-%m-%d", "%Y%m%d", "%Y-%m", "%Y/%m/%d"):
        try: return dt.datetime.strptime(s, f).date()
        except Exception: pass
    return None

@dataclass(frozen=True)
class Window:
    start: str
    end: str
    @property
    def key(self): return self.start.replace("-", "")

def build_grid(grid_start, months, explicit):
    if explicit:
        out = []
        for tok in [t.strip() for t in explicit.split(",") if t.strip()]:
            d = _parse_date(tok)
            if d is None: raise SystemExit("bad --windows token: " + tok)
            ms = _month_start(d)
            out.append(Window(ms.isoformat(), _add_months(ms, 1).isoformat()))
        return out
    d = _parse_date(grid_start)
    if d is None: raise SystemExit("bad --grid-start: " + str(grid_start))
    ms = _month_start(d)
    return [Window(_add_months(ms, i).isoformat(), _add_months(ms, i + 1).isoformat()) for i in range(months)]

@dataclass
class Candidate:
    model_id: str
    symbol: str
    timeframe: str
    stack_family: str
    stack_variant: str
    train_end_date: str
    decorative: bool = False

def _col(headers, *names):
    low = {h.lower(): h for h in headers}
    for n in names:
        if n in low: return low[n]
    return None

def load_candidates(symbol, tf):
    if not os.path.exists(LEADERBOARD):
        raise SystemExit("leaderboard not found: " + LEADERBOARD)
    with open(LEADERBOARD, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows: return []
    H = rows[0].keys()
    c_mid = _col(H, "model_id", "expected_model_id", "model")
    c_sym = _col(H, "symbol")
    c_tf  = _col(H, "timeframe", "tf")
    c_fam = _col(H, "stack_family", "family")
    c_var = _col(H, "stack_variant", "variant", "scenario", "preset", "stack_preset")
    c_te  = _col(H, "train_end_date", "train_end")
    seen, out = set(), []
    for r in rows:
        sym = str(r.get(c_sym, "") or "").strip().upper()
        tfv = str(r.get(c_tf, "") or "").strip().upper()
        if symbol and sym != symbol.upper(): continue
        if tf and tfv != tf.upper(): continue
        mid = str(r.get(c_mid, "") or "").strip()
        fam = str(r.get(c_fam, "") or "").strip()
        var = str(r.get(c_var, "") or "").strip() if c_var else ""
        te  = str(r.get(c_te, "") or "").strip() if c_te else ""
        if not mid: continue
        k = (mid, sym, tfv, fam, var)
        if k in seen: continue
        seen.add(k)
        desc = (fam + "|" + var).lower()
        decob = any(d and d.lower() in desc for d in DECOR)
        out.append(Candidate(mid, sym, tfv, fam, var, te, decob))
    return out

_EQ = re.compile(r"^backtest_(?P<mid>M\d+)_.*_(?P<sym>[A-Z0-9]{3,12})_(?P<tf>[A-Z]\d+)_(?P<start>\d{8})_(?P<end>\d{8})_equity\.csv$")

def existing_cells():
    have = set()
    for p in glob.glob(os.path.join(OUTPUTS, "*_equity.csv")):
        m = _EQ.match(os.path.basename(p))
        if not m: continue
        have.add((m.group("mid"), m.group("sym").upper(), m.group("tf").upper(), m.group("start")))
    return have

def build_payload(cand, w, args):
    srm = str(args.school_risk_multiplier or "config").strip().lower()
    return {
        "ablation": "regime_ev_" + args.regime_ev_mode + "__school_risk_" + srm,
        "expected_model_id": cand.model_id,
        "symbol": cand.symbol,
        "timeframe": cand.timeframe,
        "stack_family": cand.stack_family,
        "train_end_date": cand.train_end_date,
        "start_date": w.start,
        "end_date": w.end,
        "bars": args.bars,
        "entry_confidence_threshold": args.entry_confidence_threshold,
        "backtest_execution_timeframe": args.backtest_execution_timeframe,
        "enable_school_factors": bool(args.enable_school_factors or srm == "on"),
        "school_risk_multiplier": srm,
        "grid": "common_walk_forward_v1",
    }

def main():
    ap = argparse.ArgumentParser(description="Common walk-forward grid harness (dry-run by default).")
    ap.add_argument("--symbol", default="XAUUSD")
    ap.add_argument("--tf", default="M15")
    ap.add_argument("--grid-start", default="2026-02")
    ap.add_argument("--grid-months", type=int, default=5)
    ap.add_argument("--windows", default="")
    ap.add_argument("--include-decorative", action="store_true")
    ap.add_argument("--bars", type=int, default=6000)
    ap.add_argument("--entry-confidence-threshold", type=float, default=None)
    ap.add_argument("--backtest-execution-timeframe", default="M1")
    ap.add_argument("--regime-ev-mode", default="off")
    ap.add_argument("--school-risk-multiplier", choices=["config", "on", "off"], default="config")
    ap.add_argument("--enable-school-factors", action="store_true")
    ap.add_argument("--force", action="store_true", help="Enqueue ALL eligible cells (ignore already-present), for a fresh consistent grid.")
    ap.add_argument("--enqueue", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    grid = build_grid(args.grid_start, args.grid_months, args.windows)
    cands_all = load_candidates(args.symbol, args.tf)
    cands = cands_all if args.include_decorative else [c for c in cands_all if not c.decorative]
    have = existing_cells()

    cells = []
    per_cand_total, per_cand_have = {}, {}
    for c in cands:
        te = _parse_date(c.train_end_date)
        for w in grid:
            ws = _parse_date(w.start)
            eligible = (te is None) or (te < ws)
            present = (c.model_id, c.symbol, c.timeframe, w.key) in have
            cells.append(dict(model_id=c.model_id, symbol=c.symbol, tf=c.timeframe,
                              stack_family=c.stack_family, stack_variant=c.stack_variant,
                              decorative=c.decorative, train_end=c.train_end_date,
                              window_start=w.start, window_end=w.end, window_key=w.key,
                              eligible=eligible, present=present))
            if eligible:
                per_cand_total[c.model_id] = per_cand_total.get(c.model_id, 0) + 1
                if present: per_cand_have[c.model_id] = per_cand_have.get(c.model_id, 0) + 1

    eligible_cells = [x for x in cells if x["eligible"]]
    missing = [x for x in eligible_cells if not x["present"]]
    present_cells = [x for x in eligible_cells if x["present"]]

    full_cov = [mid for mid in per_cand_total
                if per_cand_have.get(mid, 0) == per_cand_total[mid] and per_cand_total[mid] == len(grid)]
    n_cand = len(cands)
    win_full = []
    for w in grid:
        covered = sum(1 for c in cands if (c.model_id, c.symbol, c.timeframe, w.key) in have)
        if n_cand and covered == n_cand: win_full.append(w.start)
    rectangular = (n_cand > 0 and len(full_cov) == n_cand and len(grid) >= 2)

    covcsv = os.path.join(REPORTS, "common_grid_coverage.csv")
    win_keys = [w.start for w in grid]
    with open(covcsv, "w", newline="", encoding="utf-8") as fh:
        wcsv = csv.writer(fh)
        wcsv.writerow(["model_id", "stack_family", "stack_variant", "decorative", "train_end"] + win_keys + ["have", "eligible", "full"])
        for c in cands:
            te = _parse_date(c.train_end_date)
            cellsym, have_n, elig_n = [], 0, 0
            for w in grid:
                ws = _parse_date(w.start)
                elig = (te is None) or (te < ws)
                pres = (c.model_id, c.symbol, c.timeframe, w.key) in have
                elig_n += 1 if elig else 0
                have_n += 1 if (elig and pres) else 0
                cellsym.append("HAVE" if pres else ("MISS" if elig else "n/a"))
            wcsv.writerow([c.model_id, c.stack_family, c.stack_variant, "Y" if c.decorative else "",
                           c.train_end_date] + cellsym + [have_n, elig_n, "Y" if (have_n == len(grid)) else ""])

    plan = dict(
        grid="common_walk_forward_v1", symbol=args.symbol, timeframe=args.tf,
        windows=[asdict(w) for w in grid],
        roster_size=n_cand, include_decorative=bool(args.include_decorative),
        decorative_excluded=(sum(1 for c in cands_all if c.decorative) if not args.include_decorative else 0),
        cells_eligible=len(eligible_cells), cells_present=len(present_cells), cells_missing=len(missing),
        candidates_full_coverage=len(full_cov), windows_full_coverage=len(win_full),
        cscv_ready=rectangular, enqueue=bool(args.enqueue), limit=args.limit,
        missing_cells=[{k: m[k] for k in ("model_id","symbol","tf","stack_family","window_start","window_end")} for m in missing],
    )
    planjson = os.path.join(REPORTS, "common_grid_plan.json")
    json.dump(plan, open(planjson, "w", encoding="utf-8"), indent=2, ensure_ascii=False, default=str)

    md = []
    md.append("# Common Walk-Forward Grid -- Plan & Coverage\n")
    md.append("Grid id: common_walk_forward_v1 | symbol " + args.symbol + " " + args.tf + "\n")
    md.append("## Fixed window grid (identical for every candidate)\n")
    md.append("| # | start | end |")
    md.append("|---|---|---|")
    for i, w in enumerate(grid, 1):
        md.append("| " + str(i) + " | " + w.start + " | " + w.end + " |")
    md.append("")
    md.append("## Roster\n")
    md.append("- Candidates (real, non-decorative): **" + str(n_cand) + "**"
              + ("" if args.include_decorative else " (decorative excluded: " + str(plan["decorative_excluded"]) + ")"))
    md.append("- Eligible cells (train_end < window): **" + str(len(eligible_cells)) + "**")
    md.append("- Already computed: **" + str(len(present_cells)) + "** | Missing: **" + str(len(missing)) + "**\n")
    md.append("## CSCV / PBO readiness\n")
    md.append("- Candidates with FULL grid coverage: **" + str(len(full_cov)) + " / " + str(n_cand) + "**")
    md.append("- Windows covered by ALL candidates: **" + str(len(win_full)) + " / " + str(len(grid)) + "**")
    md.append("- **Rectangular matrix (CSCV-ready): " + ("YES" if rectangular else "NO") + "**")
    if not rectangular:
        md.append("  - => run the " + str(len(missing)) + " missing cells (see coverage CSV), then scorecard PBO will compute.")
    md.append("")
    md.append("## Next action\n")
    if missing:
        md.append("Dry-run only. To queue the " + str(len(missing)) + " missing backtests on the common grid:\n")
        md.append(FENCE)
        md.append("python tools/common_grid_harness.py --symbol " + args.symbol + " --tf " + args.tf
                  + " --grid-start " + args.grid_start + " --grid-months " + str(args.grid_months)
                  + " --enqueue --limit 25")
        md.append(FENCE)
        md.append("Then recompute the scorecard (PBO/CSCV will populate):")
        md.append(FENCE)
        md.append("python tools/scenario_scorecard.py --symbol " + args.symbol + " --tf " + args.tf)
        md.append(FENCE)
    else:
        md.append("Matrix is rectangular. Run: python tools/scenario_scorecard.py --symbol "
                  + args.symbol + " --tf " + args.tf + " to compute PBO/CSCV.")
    md.append("")
    open(os.path.join(REPORTS, "common_grid_plan.md"), "w", encoding="utf-8").write("\n".join(md))

    tag = "" if not args.enqueue else " + ENQUEUE"
    print("=== Common Walk-Forward Grid Harness (DRY-RUN" + tag + ") ===")
    print("symbol/tf       : " + args.symbol + " " + args.tf)
    print("grid windows    : " + str(len(grid)) + " -> " + ", ".join(w.start for w in grid))
    print("roster (real)   : " + str(n_cand) + ("" if args.include_decorative else "  (decorative excluded: " + str(plan["decorative_excluded"]) + ")"))
    print("eligible cells  : " + str(len(eligible_cells)))
    print("already present : " + str(len(present_cells)))
    print("missing cells   : " + str(len(missing)))
    print("full-coverage   : " + str(len(full_cov)) + "/" + str(n_cand) + " candidates | " + str(len(win_full)) + "/" + str(len(grid)) + " windows")
    print("CSCV-ready      : " + ("YES" if rectangular else "NO"))
    print("wrote           : " + planjson)
    print("                  " + os.path.join(REPORTS, "common_grid_plan.md"))
    print("                  " + covcsv)

    if not args.enqueue:
        print("\n(dry-run: nothing queued. add --enqueue [--limit N] to dispatch missing cells.)")
        return

    try:
        from runtime.job_client import LocalJobClient
    except Exception as exc:
        raise SystemExit("--enqueue requested but LocalJobClient import failed: " + str(exc))
    client = LocalJobClient.from_root(ROOT)
    pool = eligible_cells if args.force else missing
    todo = pool if args.limit <= 0 else pool[:args.limit]
    print("\nENQUEUEING " + str(len(todo)) + " backtest jobs (kind=backtest) ...")
    queued = []
    for m in todo:
        cand = next(c for c in cands if c.model_id == m["model_id"] and c.symbol == m["symbol"] and c.timeframe == m["tf"])
        w = next(x for x in grid if x.start == m["window_start"])
        res = client.enqueue("backtest", build_payload(cand, w, args))
        jid = (res or {}).get("job_id") or (res or {}).get("id") or "?"
        queued.append({"model_id": cand.model_id, "window": w.start, "job_id": jid})
        print("  queued " + cand.model_id + " " + w.start + " -> job " + str(jid))
    json.dump(queued, open(os.path.join(REPORTS, "common_grid_enqueued.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False, default=str)
    print("\nqueued " + str(len(queued)) + " jobs. ids in reports/common_grid_enqueued.json")

if __name__ == "__main__":
    main()
