
# -*- coding: utf-8 -*-
"""Honest meta-labeling evaluation + SHAP feature selection.
Purged walk-forward (TimeSeriesSplit with embargo gap), proper trading-relevant metrics.
Author: Sai (diagnostic, non-destructive). Writes JSON + Markdown report to artifacts.
"""
import os, json, warnings, datetime
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from catboost import CatBoostClassifier, Pool
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import roc_auc_score, average_precision_score, precision_score, recall_score, f1_score, accuracy_score, log_loss

BD   = r"D:\MT5_robot\017_CatBoost"
PROC = os.path.join(BD, "datasets", "processed")
STEM = "XAUUSD_M15_fs_456c675574a4"
ART  = r"C:\Users\kindo\AppData\Roaming\simular-unified-ui\SimularFiles\artifacts"
os.makedirs(ART, exist_ok=True)

F = pd.read_parquet(os.path.join(PROC, STEM+"_features.parquet"))
L = pd.read_parquet(os.path.join(PROC, STEM+"_labels.parquet"))
W = pd.read_parquet(os.path.join(PROC, STEM+"_weights.parquet"))

# align by time, sort chronologically
df = F.merge(L, on="time").merge(W, on="time").sort_values("time").reset_index(drop=True)
y = df["meta_label"].astype(int).values
w = df["sample_weight"].astype(float).values
t = df["time"].values
X = df.drop(columns=["time","meta_label","sample_weight"]).copy()

# dtype handling: bool->int, object->categorical
cat_features = []
for c in X.columns:
    if X[c].dtype == bool:
        X[c] = X[c].astype(int)
    elif X[c].dtype == object:
        X[c] = X[c].astype(str); cat_features.append(c)
    else:
        X[c] = pd.to_numeric(X[c], errors="coerce")
num_cols = [c for c in X.columns if c not in cat_features]
X[num_cols] = X[num_cols].replace([np.inf,-np.inf], np.nan).fillna(0.0)
cat_idx = [X.columns.get_loc(c) for c in cat_features]

N, P = X.shape
base_rate = float(y.mean())
print(f"Data: {N} rows x {P} feats | trade base-rate(meta=1)={base_rate:.4f} | cat_feats={len(cat_features)}")

PARAMS = dict(iterations=400, depth=6, learning_rate=0.04, l2_leaf_reg=6.0,
              loss_function="Logloss", eval_metric="AUC", random_seed=42,
              verbose=False, allow_writing_files=False)

THRESH = [0.50,0.55,0.60,0.65,0.70]

def walk_forward(Xd, n_splits=5, embargo=24):
    """Purged WF: TimeSeriesSplit with gap=embargo. Returns OOF proba + per-fold acc + importances pool."""
    tss = TimeSeriesSplit(n_splits=n_splits, gap=embargo)
    oof_p = np.full(N, np.nan); fold_acc=[]; fold_auc=[]
    last_model=None; last_test=None
    for k,(tr,te) in enumerate(tss.split(Xd)):
        m = CatBoostClassifier(**PARAMS)
        m.fit(Pool(Xd.iloc[tr], y[tr], weight=w[tr], cat_features=cat_idx if cat_features else None))
        p = m.predict_proba(Xd.iloc[te])[:,1]
        oof_p[te]=p
        fold_acc.append(accuracy_score(y[te], (p>=0.5).astype(int)))
        try: fold_auc.append(roc_auc_score(y[te], p))
        except: fold_auc.append(float("nan"))
        last_model=m; last_test=te
    return oof_p, fold_acc, fold_auc, last_model, last_test

def metrics_block(yt, p):
    mask = ~np.isnan(p)
    yt, p = yt[mask], p[mask]
    out = {"oof_samples":int(mask.sum()),
           "roc_auc":float(roc_auc_score(yt,p)),
           "pr_auc":float(average_precision_score(yt,p)),
           "logloss":float(log_loss(yt,p)),
           "acc@0.5":float(accuracy_score(yt,(p>=0.5).astype(int)))}
    rows=[]
    for th in THRESH:
        pred=(p>=th).astype(int); cov=float(pred.mean())
        if pred.sum()>0:
            prec=float(precision_score(yt,pred,zero_division=0))
            rec =float(recall_score(yt,pred,zero_division=0))
        else:
            prec=float("nan"); rec=0.0
        ev_proxy = (2*prec-1) if prec==prec else float("nan")  # symmetric-barrier assumption
        rows.append({"threshold":th,"coverage":round(cov,4),"precision":round(prec,4) if prec==prec else None,
                     "recall":round(rec,4),"uplift_vs_base":round(prec-base_rate,4) if prec==prec else None,
                     "ev_proxy_R":round(ev_proxy,4) if ev_proxy==ev_proxy else None})
    out["threshold_table"]=rows
    return out

# ===== 1) BASELINE: all 205 features =====
print("=== Walk-forward on ALL features ===")
oof_all, acc_all, auc_all, model_all, test_all = walk_forward(X)
res_all = metrics_block(y, oof_all)
res_all["fold_acc"]=[round(a,4) for a in acc_all]; res_all["fold_acc_mean"]=round(float(np.nanmean(acc_all)),4)
res_all["fold_auc"]=[round(a,4) for a in auc_all]; res_all["fold_auc_mean"]=round(float(np.nanmean(auc_all)),4)
print("  acc folds:",res_all["fold_acc"]," mean",res_all["fold_acc_mean"])
print("  ROC-AUC",round(res_all["roc_auc"],4)," PR-AUC",round(res_all["pr_auc"],4))

# ===== 2) SHAP feature importance (on last fold model over its test set) =====
print("=== SHAP importances ===")
shap_pool = Pool(X.iloc[test_all], y[test_all], cat_features=cat_idx if cat_features else None)
sv = model_all.get_feature_importance(shap_pool, type="ShapValues")  # (n, P+1)
mean_abs = np.abs(sv[:,:-1]).mean(axis=0)
imp = pd.Series(mean_abs, index=X.columns).sort_values(ascending=False)
TOPN=30
top_feats = list(imp.head(TOPN).index)
print("  top10:", [ (f,round(float(imp[f]),4)) for f in top_feats[:10] ])

# ===== 3) RETRAIN on top-30 =====
print(f"=== Walk-forward on TOP-{TOPN} features ===")
Xt = X[top_feats].copy()
# rebuild cat idx for subset
cat_idx_full = cat_idx
cat_idx = [Xt.columns.get_loc(c) for c in cat_features if c in top_feats]
oof_top, acc_top, auc_top, _, _ = walk_forward(Xt)
res_top = metrics_block(y, oof_top)
res_top["fold_acc"]=[round(a,4) for a in acc_top]; res_top["fold_acc_mean"]=round(float(np.nanmean(acc_top)),4)
res_top["fold_auc"]=[round(a,4) for a in auc_top]; res_top["fold_auc_mean"]=round(float(np.nanmean(auc_top)),4)
print("  acc folds:",res_top["fold_acc"]," mean",res_top["fold_acc_mean"])
print("  ROC-AUC",round(res_top["roc_auc"],4)," PR-AUC",round(res_top["pr_auc"],4))

ts = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
report = {"generated":ts,"dataset":STEM,"n_samples":int(N),"n_features_full":int(P),
          "trade_base_rate":round(base_rate,4),"embargo_gap":24,"n_splits":5,
          "baseline_full":res_all,"top_features":top_feats,
          "top_importances":{f:round(float(imp[f]),5) for f in top_feats},
          "selected_top%d"%TOPN:res_top}
jp = os.path.join(ART, f"honest_metrics_{STEM}_{ts}.json")
json.dump(report, open(jp,"w",encoding="utf-8"), indent=2, ensure_ascii=False)
print("SAVED:", jp)
print("DONE")
