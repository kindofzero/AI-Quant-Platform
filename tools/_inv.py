
import os, io, glob, re
import pandas as pd
from collections import Counter, defaultdict
out=io.StringIO()
def P(*a): print(*a,file=out)
ROOT=r"D:\MT5_robot\017_CatBoost"
NONFEAT={"time","timestamp","date","datetime","open","high","low","close","volume",
 "tick_volume","spread","real_volume","label","target","y","weight","sample_weight",
 "t1","ret","bin","meta_label","primary_signal","triple_barrier_outcome","triple_barrier_return","strategy_name"}

# pick the richest matrix (most features) to inventory the live feature space
files=sorted(glob.glob(os.path.join(ROOT,"datasets","processed","*_features.parquet")))
best=None;bn=-1
for fp in files:
    n=len(pd.read_parquet(fp, columns=None).columns)
    if n>bn: bn=n; best=fp
df=pd.read_parquet(best)
feats=[c for c in df.columns if c.lower() not in NONFEAT and not c.lower().startswith(("label","target"))]
P("richest matrix:", os.path.basename(best), " total feats:", len(feats))

# categorize by prefix/keyword
cats=defaultdict(list)
def cat(c):
    l=c.lower()
    if l.startswith("alt_"): return "alt_external(phantom)"
    if l.startswith("inst_"): return "institutional/cross-asset"
    if l.startswith("of_") or "order_flow" in l or "tick_rule" in l or "imbalance" in l: return "order-flow/microstructure"
    if l.startswith("smc") or "fvg" in l or "order_block" in l or "liquidity" in l or "bos" in l or "choch" in l: return "SMC/structure"
    if any(k in l for k in ("rsi","macd","stoch","cci","williams","adx","atr","bollinger","bb_","ema","sma","wma","kama","tema","ichimoku","psar","keltner","donchian","vwap","obv","mfi","roc","trix","aroon")): return "classic-TA"
    if any(k in l for k in ("ret","log_ret","return","momentum","mom_")): return "returns/momentum"
    if any(k in l for k in ("zscore","skew","kurt","std","var","vol","realized","rolling_")): return "statistical/vol"
    if any(k in l for k in ("hour","minute","day","week","month","session","sin","cos","time")): return "time/seasonality"
    if any(k in l for k in ("regime","hmm","cluster","state")): return "regime"
    if any(k in l for k in ("frac","hurst","entropy","fractal","wavelet","fourier","fft","spectral")): return "nonlinear/spectral"
    return "other"
for c in feats: cats[cat(c)].append(c)

P("\n=== feature inventory by category ===")
for k in sorted(cats, key=lambda x:-len(cats[x])):
    P(f"\n[{k}]  ({len(cats[k])})")
    P("   "+", ".join(sorted(cats[k])[:30]) + (" ..." if len(cats[k])>30 else ""))
io.open(os.path.join(ROOT,"tools","_inv.txt"),"w",encoding="utf-8").write(out.getvalue())
print("ok")
