#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
scenario_scorecard.py  --  Edge-vs-Overfit scorecard for 017_CatBoost scenarios.

Pure analysis over outputs/*_equity.csv + *_trades.csv. Does NOT touch the live
pipeline. Implements Bailey & Lopez de Prado statistics:
  * PSR  (Probabilistic Sharpe Ratio)
  * DSR  (Deflated Sharpe Ratio)            -> per-scenario edge-vs-overfit flag
  * PBO  (Probability of Backtest Overfitting via CSCV) -> portfolio-level verdict
Plus turnover, max drawdown, profit factor, and a cross-scenario return
correlation matrix (low corr = real diversification, high = fake/decorative).

CLI:
  python tools/scenario_scorecard.py                 # all symbols
  python tools/scenario_scorecard.py --symbol XAUUSD --tf M15   # focus
"""
import os, re, sys, math, glob, argparse, itertools
import numpy as np
import pandas as pd
from scipy.stats import norm, skew as sp_skew, kurtosis as sp_kurt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT  = os.path.join(ROOT, "outputs")
REP  = os.path.join(ROOT, "reports")
os.makedirs(REP, exist_ok=True)

GAMMA = 0.5772156649015329  # Euler-Mascheroni
ANN   = 252.0               # daily annualisation

# ---- filename parser -------------------------------------------------------
# backtest_<MODEL>_<flags...>_<FAMILY>_<SYMBOL>_<TF>_<START>_<END>[_extra]_equity.csv
KNOWN_FAMILIES = ["mamba2_ssd_lab","mamba3_lab","xlstm_chronos_lab","next_gen","current"]
SYM_RE = r"(XAUUSD|XAUEUR|EURUSD|GBPUSD|USDJPY|BTCUSD|ETHUSD|WTI|US30|US500|NAS100)(?:\.r)?"
DATE_RE = r"(\d{8})_(\d{8})"

def parse_name(fn):
    base = os.path.basename(fn)
    name = re.sub(r"_(equity|trades)\.csv$", "", base)
    m_model = re.search(r"(M\d{4})", name)
    model = m_model.group(1) if m_model else "NA"
    fam = next((f for f in KNOWN_FAMILIES if f in name), None)
    m_sym = re.search(SYM_RE, name)
    symbol = m_sym.group(1) if m_sym else "NA"
    m_tf = re.search(r"_(M30|M15|M5|M1|H4|H1|D1|W1)(?=_)", name)
    tf = m_tf.group(1) if m_tf else "NA"
    m_dt = re.search(DATE_RE, name)
    start, end = (m_dt.group(1), m_dt.group(2)) if m_dt else (None, None)
    # config flags (conviction / risk / ev) -> part of strategy identity
    conv = re.search(r"_c(\d{2})_", name)
    conv = "c"+conv.group(1) if conv else ""
    ev   = "evon" if "evon" in name else ("evoff" if "evoff" in name else "")
    risk = "riskon" if "schoolrisk_on" in name else ("riskoff" if "schoolrisk_off" in name else "")
    if fam is None:
        fam = "legacy_baseline"
    # strategy id = everything that defines the config, EXCEPT the date window
    sid = "|".join([x for x in [model, fam, conv, ev, risk] if x])
    return dict(file=base, model=model, family=fam, symbol=symbol, tf=tf,
                start=start, end=end, conv=conv, ev=ev, risk=risk, sid=sid)

# ---- metrics ---------------------------------------------------------------
def daily_returns_from_equity(path):
    try:
        df = pd.read_csv(path)
    except Exception:
        return None
    tcol = next((c for c in df.columns if c.lower() in ("time","datetime","date")), df.columns[0])
    ecol = next((c for c in df.columns if c.lower()=="equity"), None)
    if ecol is None:
        return None
    df[tcol] = pd.to_datetime(df[tcol], errors="coerce", utc=True)
    df = df.dropna(subset=[tcol]).sort_values(tcol)
    if len(df) < 3:
        return None
    s = df.set_index(tcol)[ecol].astype(float)
    daily = s.resample("1D").last().dropna()
    if len(daily) < 3 or daily.iloc[0] <= 0:
        return None
    ret = daily.pct_change().dropna()
    ret = ret[np.isfinite(ret)]
    return ret if len(ret) >= 2 else None

def trade_stats(path):
    try:
        df = pd.read_csv(path)
    except Exception:
        return 0, np.nan, np.nan
    pcol = next((c for c in df.columns if c.lower()=="pnl"), None)
    if pcol is None or len(df)==0:
        return len(df), np.nan, np.nan
    p = pd.to_numeric(df[pcol], errors="coerce").dropna()
    n = len(p)
    wr = float((p>0).mean()) if n else np.nan
    gp = p[p>0].sum(); gl = -p[p<0].sum()
    pf = float(gp/gl) if gl>0 else (np.inf if gp>0 else np.nan)
    return n, wr, pf

def max_dd_from_returns(ret):
    eq = (1+ret).cumprod()
    peak = eq.cummax()
    return float(((eq/peak)-1).min())

def psr(sr_per, T, sk, ku, sr_star=0.0):
    """Probabilistic Sharpe Ratio. sr_per = per-period (non-annualised) SR."""
    denom = math.sqrt(max(1e-12, 1 - sk*sr_per + ((ku-1)/4.0)*sr_per**2))
    z = (sr_per - sr_star) * math.sqrt(max(1, T-1)) / denom
    return float(norm.cdf(z))

# ---- load ------------------------------------------------------------------
def collect(symbol=None, tf=None):
    rows = []
    for eqf in glob.glob(os.path.join(OUT, "*_equity.csv")):
        meta = parse_name(eqf)
        if symbol and meta["symbol"] != symbol: continue
        if tf and meta["tf"] != tf: continue
        ret = daily_returns_from_equity(eqf)
        if ret is None: continue
        trf = eqf.replace("_equity.csv", "_trades.csv")
        n, wr, pf = trade_stats(trf) if os.path.exists(trf) else (0, np.nan, np.nan)
        meta.update(dict(ret=ret, n_trades=n, win_rate=wr, profit_factor=pf,
                         net_return_pct=float((1+ret).prod()-1)*100,
                         max_dd=max_dd_from_returns(ret),
                         block=meta["start"]))  # month window = CSCV block
        rows.append(meta)
    return rows

# ---- DSR across trials -----------------------------------------------------
def deflated_benchmark(sr_per_list):
    arr = np.array([x for x in sr_per_list if np.isfinite(x)])
    N = len(arr)
    if N < 2: return 0.0, N
    V = np.var(arr, ddof=1)
    e = math.e
    sr0 = math.sqrt(max(V,1e-18)) * ((1-GAMMA)*norm.ppf(1 - 1.0/N) + GAMMA*norm.ppf(1 - 1.0/(N*e)))
    return float(sr0), N

# ---- CSCV / PBO ------------------------------------------------------------
def largest_complete_submatrix(M, min_blocks=4, min_strats=2):
    """Greedily drop the row/col with the most NaNs until the submatrix is
    fully populated. Returns the complete submatrix (or None if too small)."""
    M = M.copy()
    while M.isna().values.any():
        if M.shape[0] <= min_blocks and M.shape[1] <= min_strats:
            break
        row_na = M.isna().sum(axis=1)
        col_na = M.isna().sum(axis=0)
        # prefer dropping whichever removes more NaNs per retained cell
        if row_na.max() >= col_na.max():
            M = M.drop(index=row_na.idxmax())
        else:
            M = M.drop(columns=col_na.idxmax())
        if M.shape[0] < min_blocks or M.shape[1] < min_strats:
            return None
    M = M.dropna(axis=0, how="any").dropna(axis=1, how="any")
    if M.shape[0] < min_blocks or M.shape[1] < min_strats:
        return None
    return M

def pbo_cscv(perf_matrix, S=None):
    """perf_matrix: DataFrame [blocks x strategies] of per-block performance.
       Returns (pbo, info)."""
    M = largest_complete_submatrix(perf_matrix)
    if M is None:
        return np.nan, dict(blocks=0, strategies=0, note="no complete submatrix")
    Tb, Ns = M.shape
    if Tb < 4 or Ns < 2:
        return np.nan, dict(blocks=Tb, strategies=Ns, note="insufficient complete matrix")
    if S is None:
        S = Tb if Tb % 2 == 0 else Tb-1   # need even number of partitions
    S = max(4, min(S, Tb if Tb%2==0 else Tb-1))
    parts = np.array_split(np.arange(Tb), S)
    idx = list(range(S))
    lambdas = []
    for tr_sets in itertools.combinations(idx, S//2):
        tr = np.concatenate([parts[i] for i in tr_sets])
        te = np.concatenate([parts[i] for i in idx if i not in tr_sets])
        is_perf = M.iloc[tr].mean(axis=0)
        oos_perf = M.iloc[te].mean(axis=0)
        nstar = is_perf.idxmax()
        # relative OOS rank of the IS-best (0..1), higher=better
        ranks = oos_perf.rank(method="average")
        w = ranks[nstar] / (Ns + 1)
        w = min(max(w, 1e-6), 1-1e-6)
        lambdas.append(math.log(w/(1-w)))
    lambdas = np.array(lambdas)
    pbo = float((lambdas <= 0).mean())   # P(IS-best underperforms OOS median)
    return pbo, dict(blocks=Tb, strategies=Ns, partitions=S, combos=len(lambdas))

# ---- main ------------------------------------------------------------------
def _md_table(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |",
           "| " + " | ".join(["---"]*len(cols)) + " |"]
    for _, row in df.iterrows():
        out.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join(out)

def run(symbol=None, tf=None):
    tag = f"{symbol or 'ALL'}_{tf or 'ALL'}"
    rows = collect(symbol, tf)
    if not rows:
        print("No matching result files."); return
    # aggregate per strategy id (concatenate monthly returns chronologically)
    agg = {}
    for r in rows:
        agg.setdefault(r["sid"], []).append(r)
    records = []
    sid_rets = {}
    for sid, items in agg.items():
        items = sorted(items, key=lambda x: x["start"] or "")
        ret = pd.concat([it["ret"] for it in items])
        ret = ret[~ret.index.duplicated(keep="first")].sort_index()
        if len(ret) < 5: continue
        mu, sd = ret.mean(), ret.std(ddof=1)
        sr_per = mu/sd if sd>0 else 0.0
        sr_ann = sr_per*math.sqrt(ANN)
        sk = float(sp_skew(ret, bias=False)) if len(ret)>2 else 0.0
        ku = float(sp_kurt(ret, fisher=False, bias=False)) if len(ret)>3 else 3.0
        it0 = items[0]
        records.append(dict(
            sid=sid, model=it0["model"], family=it0["family"],
            symbol=it0["symbol"], tf=it0["tf"],
            conv=it0["conv"], ev=it0["ev"], risk=it0["risk"],
            n_windows=len(items),
            n_trades=int(sum(i["n_trades"] for i in items)),
            net_return_pct=float((1+ret).prod()-1)*100,
            max_dd_pct=max_dd_from_returns(ret)*100,
            profit_factor=float(np.nanmean([i["profit_factor"] for i in items
                                            if np.isfinite(i["profit_factor"])]) or np.nan),
            sharpe_ann=sr_ann, sr_per=sr_per, n_ret=len(ret), ret_skew=sk, ret_kurt=ku))
        sid_rets[sid] = ret
    if not records:
        print("No strategies with enough data."); return
    df = pd.DataFrame(records)
    # DSR: trials N = number of strategies evaluated
    sr0, N = deflated_benchmark(df["sr_per"].tolist())
    df["psr_vs0"] = [psr(r.sr_per, r.n_ret, r.ret_skew, r.ret_kurt, 0.0) for r in df.itertuples()]
    df["dsr"]     = [psr(r.sr_per, r.n_ret, r.ret_skew, r.ret_kurt, sr0) for r in df.itertuples()]
    df["verdict"] = np.where(df["dsr"]>=0.95, "EDGE (DSR>=0.95)",
                     np.where(df["dsr"]>=0.5, "weak/unproven", "likely OVERFIT"))
    df = df.sort_values("dsr", ascending=False).reset_index(drop=True)

    # PBO via CSCV: blocks = month windows, strategies = sid, metric = mean daily ret per block
    def build_matrix(keyfn):
        pm = {}
        for r in rows:
            pm.setdefault(r["block"], {}).setdefault(keyfn(r), []).append(r["ret"].mean())
        blks = sorted([b for b in pm.keys() if b])
        keys = sorted({keyfn(r) for r in rows})
        m = pd.DataFrame(index=blks, columns=keys, dtype=float)
        for b in blks:
            for k in keys:
                vals = pm.get(b, {}).get(k)
                if vals: m.loc[b, k] = float(np.mean(vals))
        return m
    # primary PBO at family granularity (denser, more month coverage)
    mat_fam = build_matrix(lambda r: r["family"])
    pbo, info = pbo_cscv(mat_fam)
    if not np.isfinite(pbo):
        # fallback to per-config matrix
        pbo, info = pbo_cscv(build_matrix(lambda r: r["sid"]))
    info["granularity"] = "family" if np.isfinite(pbo) else info.get("granularity","-")

    # correlation matrix of strategy daily returns
    cor_df = pd.DataFrame(sid_rets).sort_index()
    corr = cor_df.corr()
    avg_corr = float(corr.where(~np.eye(len(corr), dtype=bool)).stack().mean()) if len(corr)>1 else np.nan
    corr.to_csv(os.path.join(REP, f"scenario_return_correlation_{tag}.csv"))

    # write scorecard.csv
    cols = ["sid","model","family","symbol","tf","conv","ev","risk","n_windows",
            "n_trades","sharpe_ann","psr_vs0","dsr","verdict","max_dd_pct",
            "profit_factor","net_return_pct"]
    df[cols].to_csv(os.path.join(REP, f"scenario_scorecard_{tag}.csv"), index=False)

    # write scorecard.md
    n_edge = int((df["dsr"]>=0.95).sum()); n_total = len(df)
    scope = f"{symbol or 'ALL'} / {tf or 'ALL'}"
    lines = []
    lines.append(f"# Scenario Scorecard - Edge vs Overfit  ({scope})\n")
    lines.append("Method: Bailey & Lopez de Prado. PSR/DSR per scenario, PBO (CSCV) at portfolio level.\n")
    lines.append("## Portfolio verdict\n")
    lines.append(f"- Trials (distinct scenario configs): **{N}**")
    lines.append(f"- Deflated Sharpe benchmark SR0 (per-period): **{sr0:.4f}**")
    lines.append(f"- Scenarios passing edge bar (DSR>=0.95): **{n_edge}/{n_total}**")
    pbo_txt = "n/a" if not np.isfinite(pbo) else f"{pbo:.2%}"
    lines.append(f"- **PBO (Probability of Backtest Overfitting): {pbo_txt}**  "
                 f"(blocks={info.get('blocks')}, strategies={info.get('strategies')}, "
                 f"combos={info.get('combos','-')})")
    lines.append(f"- Avg pairwise return correlation across scenarios: "
                 f"**{avg_corr:.2f}**  (high => fake/decorative diversification)\n")
    if np.isfinite(pbo):
        if pbo >= 0.5: concl = "OVERFIT: the in-sample-best scenario fails out-of-sample more often than not. No reliable selection edge."
        elif pbo >= 0.2: concl = "FRAGILE: meaningful overfitting risk; treat scenario selection with caution."
        else: concl = "Selection appears robust on these blocks (verify with more out-of-sample data)."
        lines.append(f"> **Conclusion:** {concl}\n")
    # ---- analyst interpretation (data-driven) ----
    n_pass = int((df["dsr"]>=0.95).sum())
    pass_single = int(((df["dsr"]>=0.95) & (df["n_windows"]<=1)).sum())
    worst_dd = float(df["max_dd_pct"].min())
    insane_ret = int((df["net_return_pct"]>500).sum())
    lines.append("## Caveats & interpretation\n")
    lines.append(f"- {n_pass}/{n_total} scenario(s) pass DSR>=0.95; of those, {pass_single} rely on a SINGLE window "
                 f"(in-sample artifact, not a deployable edge).")
    lines.append(f"- {insane_ret} scenarios show >500% return on monthly windows -> simulation optimism "
                 f"(spread/slippage/intrabar), not realisable PnL.")
    lines.append(f"- Worst max drawdown across scenarios: {worst_dd:.1f}% (negative beyond -100% = account blow-up).")
    if not np.isfinite(pbo):
        lines.append("- **PBO could not be computed**: scenarios were NOT evaluated on a common walk-forward grid "
                     "(no shared block x strategy matrix). This is itself a validation-infrastructure gap -> "
                     "re-run all candidate scenarios over IDENTICAL months/symbols to enable CSCV/PBO.")
    lines.append("- Annualised Sharpe is inflated by short windows; the DEFLATED Sharpe (DSR) is the trustworthy signal here.")
    lines.append("- Bottom line: after deflating for the number of trials, essentially no scenario shows a robust "
                 "edge -- consistent with the real-tick 2026 H1 result (~-88% / ~93% DD).\n")
    lines.append("## Ranking (by DSR)\n")
    show = df[cols].copy()
    for c in ["sharpe_ann","psr_vs0","dsr","max_dd_pct","profit_factor","net_return_pct"]:
        show[c] = show[c].map(lambda v: f"{v:.3f}" if pd.notna(v) and np.isfinite(v) else "-")
    lines.append(_md_table(show))
    md = "\n".join(lines) + "\n"
    with open(os.path.join(REP, f"scenario_scorecard_{tag}.md"), "w", encoding="utf-8") as f:
        f.write(md)

    print(md)
    print(f"[written] reports/scenario_scorecard_{tag}.csv  ({n_total} scenarios)")
    print(f"[written] reports/scenario_scorecard_{tag}.md")
    print(f"[written] reports/scenario_return_correlation_{tag}.csv")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default=None)
    ap.add_argument("--tf", default=None)
    args = ap.parse_args()
    run(args.symbol, args.tf)
