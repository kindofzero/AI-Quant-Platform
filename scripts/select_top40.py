
# -*- coding: utf-8 -*-
import os, json, warnings, datetime
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from catboost import CatBoostClassifier, Pool
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import roc_auc_score, average_precision_score, accuracy_score

BD=r"D:\MT5_robot\017_CatBoost"; PROC=os.path.join(BD,"datasets","processed")
STEM="XAUUSD_M15_fs_456c675574a4"
ART=r"C:\Users\kindo\AppData\Roaming\simular-unified-ui\SimularFiles\artifacts"
F=pd.read_parquet(os.path.join(PROC,STEM+"_features.parquet"))
L=pd.read_parquet(os.path.join(PROC,STEM+"_labels.parquet"))
W=pd.read_parquet(os.path.join(PROC,STEM+"_weights.parquet"))
df=F.merge(L,on="time").merge(W,on="time").sort_values("time").reset_index(drop=True)
y=df["meta_label"].astype(int).values; wgt=df["sample_weight"].astype(float).values
X=df.drop(columns=["time","meta_label","sample_weight"]).copy()
cat=[]
for c in X.columns:
    if X[c].dtype==bool: X[c]=X[c].astype(int)
    elif X[c].dtype==object: X[c]=X[c].astype(str); cat.append(c)
    else: X[c]=pd.to_numeric(X[c],errors="coerce")
num=[c for c in X.columns if c not in cat]
X[num]=X[num].replace([np.inf,-np.inf],np.nan).fillna(0.0)
catidx=[X.columns.get_loc(c) for c in cat]
N,P=X.shape; FEATS=list(X.columns)
PARAMS=dict(iterations=400,depth=6,learning_rate=0.04,l2_leaf_reg=6.0,loss_function="Logloss",
            eval_metric="AUC",random_seed=42,verbose=False,allow_writing_files=False)

# ---- aggregate SHAP across ALL folds (stability) ----
tss=TimeSeriesSplit(n_splits=5,gap=24)
imp_folds=np.zeros((5,P))
for k,(tr,te) in enumerate(tss.split(X)):
    m=CatBoostClassifier(**PARAMS)
    m.fit(Pool(X.iloc[tr],y[tr],weight=wgt[tr],cat_features=catidx or None))
    sv=m.get_feature_importance(Pool(X.iloc[te],y[te],cat_features=catidx or None),type="ShapValues")
    imp_folds[k]=np.abs(sv[:,:-1]).mean(axis=0)
# normalize per fold then average -> stable rank
norm=imp_folds/(imp_folds.sum(axis=1,keepdims=True)+1e-12)
stable=pd.Series(norm.mean(axis=0),index=FEATS).sort_values(ascending=False)

# ---- correlation filter (drop the weaker of any |corr|>0.95 pair), then take 40 ----
ranked=list(stable.index)
corr=X[num].corr().abs()
kept=[]; dropped_corr=[]
for f in ranked:
    if f in cat: kept.append(f); continue
    redundant=False
    for g in kept:
        if g in num and f in num and corr.loc[f,g]>0.95:
            redundant=True; dropped_corr.append((f,g,round(float(corr.loc[f,g]),3))); break
    if not redundant: kept.append(f)
    if len(kept)>=40: break
TOP40=kept[:40]
DROP=[f for f in FEATS if f not in TOP40]

# ---- evaluate walk-forward on TOP40 ----
def wf(cols):
    Xs=X[cols]; ci=[Xs.columns.get_loc(c) for c in cat if c in cols]
    oof=np.full(N,np.nan); accs=[]; aucs=[]
    for tr,te in TimeSeriesSplit(n_splits=5,gap=24).split(Xs):
        m=CatBoostClassifier(**PARAMS); m.fit(Pool(Xs.iloc[tr],y[tr],weight=wgt[tr],cat_features=ci or None))
        p=m.predict_proba(Xs.iloc[te])[:,1]; oof[te]=p
        accs.append(accuracy_score(y[te],(p>=0.5).astype(int)))
        try: aucs.append(roc_auc_score(y[te],p))
        except: aucs.append(float("nan"))
    mk=~np.isnan(oof)
    return {"roc_auc":round(float(roc_auc_score(y[mk],oof[mk])),4),
            "pr_auc":round(float(average_precision_score(y[mk],oof[mk])),4),
            "acc_mean":round(float(np.nanmean(accs)),4),
            "auc_mean":round(float(np.nanmean(aucs)),4),
            "auc_folds":[round(a,4) for a in aucs]}
res40=wf(TOP40)
print("TOP40 walk-forward:",res40)

ts=datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
out={"generated":ts,"dataset":STEM,"n_total_features":P,"kept":40,
     "top40":TOP40,"dropped_count":len(DROP),"dropped":DROP,
     "dropped_by_correlation":[{"feat":a,"corr_with":b,"r":c} for a,b,c in dropped_corr[:40]],
     "stable_importance":{f:round(float(stable[f]),6) for f in TOP40},
     "walk_forward_top40":res40}
jp=os.path.join(ART,f"feature_selection_top40_{STEM}_{ts}.json")
json.dump(out,open(jp,"w",encoding="utf-8"),indent=2,ensure_ascii=False)
# also a plain whitelist json for the pipeline
json.dump({"selected_features":TOP40,"generated":ts,"source":"stable_shap_corr_top40"},
          open(os.path.join(ART,"selected_features_top40.json"),"w",encoding="utf-8"),indent=2,ensure_ascii=False)
print("SAVED",jp)
print("TOP40:",TOP40)
