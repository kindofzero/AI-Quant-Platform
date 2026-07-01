
import os, io, glob, json, re, importlib.util, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import pyarrow.parquet as pq
from catboost import CatBoostClassifier
from sklearn.metrics import roc_auc_score
out=io.StringIO()
def P(*a): print(*a,file=out)
ROOT=r"D:\MT5_robot\017_CatBoost"

NUM=re.compile(r'(gann|cowan|lunar|musical|platonic|pentagonal|square9)',re.I)
NONFEAT={"time","timestamp","date","datetime","open","high","low","close","volume",
 "tick_volume","spread","real_volume","weight","sample_weight","t1","ret","strategy_name",
 "triple_barrier_outcome","triple_barrier_return"}
LABELCANDS=["label","meta_label","bin","target","y","y_meta","signal_label"]

# pick a matrix WITH numerology and a usable binary label and enough rows
best=None
for fp in sorted(glob.glob(os.path.join(ROOT,"datasets","processed","*_features.parquet")), key=os.path.getsize, reverse=True):
    try: names=pq.read_schema(fp).names
    except: continue
    if not any(NUM.search(n) for n in names): continue
    lab=next((c for c in names if c.lower() in LABELCANDS), None)
    if lab: best=(fp,lab,names); break
fp,lab,names=best
df=pd.read_parquet(fp)
P("matrix:", os.path.basename(fp), " rows:", len(df), " label:", lab)
# binary-ize label
y=df[lab]
uniq=sorted(pd.unique(y.dropna()))
if set(uniq)<= {-1,0,1} and len(uniq)>2:
    # meta-label: treat nonzero as 1? better: drop 0, map -1/1 -> 0/1
    mask=y!=0; df=df[mask]; y=(df[lab]>0).astype(int)
elif len(uniq)>2:
    y=(y>np.median(y)).astype(int)
else:
    y=(y>0).astype(int) if set(uniq)<= {-1,1} else y.astype(int)
P("label classes:", dict(pd.Series(y).value_counts()))

feats=[c for c in df.columns if c.lower() not in NONFEAT and c!=lab and not c.lower().startswith(("label","target"))]
X=df[feats].select_dtypes(include=[np.number]).copy()
X=X.replace([np.inf,-np.inf],np.nan)
P("numeric features:", X.shape[1])

# load denylist tier1
dl=json.load(open(os.path.join(ROOT,"tools","feature_denylist.json"),encoding="utf-8"))
tier1=set(dl["tier1_auto_remove"])
present_deny=[c for c in X.columns if c in tier1]
P("tier1 denylist features present here:", len(present_deny), "(numerology+phantom)")

# time-ordered split
n=len(X); cut=int(n*0.7)
ytr,yva=y.iloc[:cut],y.iloc[cut:]
def run(cols,tag):
    Xtr=X[cols].iloc[:cut]; Xva=X[cols].iloc[cut:]
    m=CatBoostClassifier(iterations=400,depth=6,learning_rate=0.05,loss_function="Logloss",
        random_seed=42,verbose=False,allow_writing_files=False)
    m.fit(Xtr,ytr)
    p=m.predict_proba(Xva)[:,1]
    try: a=roc_auc_score(yva,p)
    except: a=float("nan")
    return a, len(cols)

a_full,n_full=run(list(X.columns),"full")
keep=[c for c in X.columns if c not in tier1]
a_clean,n_clean=run(keep,"clean")
P(f"\\n=== BEFORE/AFTER (time-ordered 70/30, CatBoost 400it) ===")
P(f"  FULL  : {n_full:3d} feats -> valid AUC = {a_full:.4f}")
P(f"  CLEAN : {n_clean:3d} feats -> valid AUC = {a_clean:.4f}  (removed {n_full-n_clean})")
P(f"  delta : {a_clean-a_full:+.4f}")
P("\\nHonest read: if |delta| is tiny (<~0.01), the 64 removed features carried NO usable signal -> pure noise/bloat. Removing them simplifies the model with no cost.")
io.open(os.path.join(ROOT,"tools","_auc.txt"),"w",encoding="utf-8").write(out.getvalue())
print("ok")
