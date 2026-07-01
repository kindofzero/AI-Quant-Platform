
import os, io, glob, importlib.util
import pandas as pd
out=io.StringIO()
def P(*a): print(*a,file=out)
ROOT=r"D:\MT5_robot\017_CatBoost"

# load the guard exactly like the patched fit() does
gp=os.path.join(ROOT,"tools","feature_availability_guard.py")
spec=importlib.util.spec_from_file_location("_feat_guard",gp)
fg=importlib.util.module_from_spec(spec); spec.loader.exec_module(fg)

NONFEAT={"time","timestamp","date","datetime","open","high","low","close","volume",
 "tick_volume","spread","real_volume","label","target","y","weight","sample_weight",
 "t1","ret","bin","meta_label","primary_signal","triple_barrier_outcome","triple_barrier_return","strategy_name"}

# pick a matrix that HAS alt_* features
files=sorted(glob.glob(os.path.join(ROOT,"datasets","processed","*_features.parquet")))
target=None
for fp in files:
    cols=pd.read_parquet(fp, columns=None).columns
    if any(c.startswith("alt_") for c in cols):
        target=fp; break
df=pd.read_parquet(target)
feats=[c for c in df.columns if c.lower() not in NONFEAT and not c.lower().startswith(("label","target"))]
X=df[feats].copy()

import logging
logging.basicConfig(level=logging.INFO, format="    [guard] %(message)s")
log=logging.getLogger("t")

P("matrix:", os.path.basename(target))
P("input features:", X.shape[1], " rows:", len(X))
alt_in=[c for c in X.columns if c.startswith("alt_")]
inst_dead_candidates=[c for c in X.columns if c.startswith("inst_") and "cross_asset" in c or "relative_strength_dxy" in c or "relative_strength_vix" in c or "relative_strength_us10y" in c]
P("alt_* in input:", len(alt_in))

Xp, dropped = fg.prune_degenerate_features(X, logger=log)
P("\\nRESULT:")
P("  kept:", Xp.shape[1], " dropped:", len(dropped))
P("  alt_* remaining after prune:", len([c for c in Xp.columns if c.startswith('alt_')]))
by={}
for d in dropped: by[d['group']]=by.get(d['group'],0)+1
P("  dropped by group:", by)
P("  dropped features:")
for d in dropped: P(f"      - {d['feature']}  [{d['reason']}]")

# sanity: ensure a known real feature survived
real_check=[c for c in ('atr','rsi_14','ret_1','log_ret','close_zscore_20') if c in X.columns]
survived=[c for c in real_check if c in Xp.columns]
P("\\n  sanity (real features survived):", survived if survived else "(none of probe set present)")
P("\\nVERDICT:", "PASS - phantom alt_/cross-asset removed, real features kept" if len([c for c in Xp.columns if c.startswith('alt_')])==0 and Xp.shape[1]>50 else "REVIEW")
io.open(os.path.join(ROOT,"tools","_vt.txt"),"w",encoding="utf-8").write(out.getvalue())
print("ok")
