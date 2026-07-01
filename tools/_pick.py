
import json, os, io
ROOT=r"D:\MT5_robot\017_CatBoost"
d=json.load(open(r"D:\MT5_robot\017_CatBoost\research\validation\clean_oos_20260625T200918_4004a8da.json",encoding="utf-8"))
# find structure holding per-job model+window+job_id
def walk(o,path=""):
    if isinstance(o,dict):
        keys=list(o.keys())
        if ("job_id" in o or "job" in o) and ("model_id" in o or "model" in o):
            yield o
        for k,v in o.items():
            yield from walk(v,path+"/"+k)
    elif isinstance(o,list):
        for x in o: yield from walk(x,path)
jobs=list(walk(d))
print("job records found:", len(jobs))
if jobs:
    print("keys:", sorted(jobs[0].keys()))
# map model->jobs
from collections import defaultdict
mm=defaultdict(list)
for j in jobs:
    jid=j.get("job_id") or j.get("job")
    mid=j.get("model_id") or j.get("model")
    win=j.get("window") or j.get("start_date") or j.get("month") or j.get("oos_month")
    mm[mid].append((jid,win))
for mid in mm:
    print(mid, len(mm[mid]), "e.g.", mm[mid][0])
# emit one M0060 job id
m60=mm.get("M0060") or []
print("PICK_M0060:", m60[0][0] if m60 else "NONE")
