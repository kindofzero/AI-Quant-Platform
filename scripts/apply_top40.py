
# -*- coding: utf-8 -*-
import os, json, glob, datetime
import pandas as pd
BD=r"D:\MT5_robot\017_CatBoost"; PROC=os.path.join(BD,"datasets","processed")
ART=r"C:\Users\kindo\AppData\Roaming\simular-unified-ui\SimularFiles\artifacts"
STEM="XAUUSD_M15_fs_456c675574a4"

# load latest top40 selection
selp=sorted(glob.glob(os.path.join(ART,"feature_selection_top40_*.json")),key=os.path.getmtime)[-1]
S=json.load(open(selp,encoding="utf-8"))
TOP40=S["top40"]; DROP=S["dropped"]
assert len(TOP40)==40, len(TOP40)
print("Loaded selection:",os.path.basename(selp),"| keep",len(TOP40),"| drop",len(DROP))

# 1) update config.json
cfgp=os.path.join(BD,"config.json")
cfg=json.load(open(cfgp,encoding="utf-8"))
fs=cfg["feature_selection"]
before={k:fs.get(k) for k in ("max_features","min_features","disabled_features")}
fs["max_features"]=40
fs["min_features"]=40
fs["save_selected_features"]=True
# merge disabled (keep any pre-existing), explicit deletion of the other 165
existing=set(fs.get("disabled_features") or [])
fs["disabled_features"]=sorted(existing.union(DROP))
json.dump(cfg,open(cfgp,"w",encoding="utf-8"),indent=2,ensure_ascii=False)
print("CONFIG before:",before)
print("CONFIG after : max_features=40 min_features=40 disabled_features=%d"%len(fs["disabled_features"]))

# 2) write whitelist (configured filename) at project root
wlname=fs.get("selected_features_filename","selected_features.json")
wl={"selected_features":TOP40,"count":40,"method":"stable_shap_corr_top40",
    "generated":datetime.datetime.now().isoformat(timespec="seconds"),
    "dataset":STEM}
json.dump(wl,open(os.path.join(BD,wlname),"w",encoding="utf-8"),indent=2,ensure_ascii=False)
print("WHITELIST written:",os.path.join(BD,wlname))

# 3) reduced dataset (keep originals untouched)
F=pd.read_parquet(os.path.join(PROC,STEM+"_features.parquet"))
keep_cols=(["time"] if "time" in F.columns else [])+[c for c in TOP40 if c in F.columns]
Fr=F[keep_cols]
outp=os.path.join(PROC,STEM+"_top40_features.parquet")
Fr.to_parquet(outp)
print("REDUCED dataset:",outp,"shape",Fr.shape,"(original kept intact)")
print("OK")
