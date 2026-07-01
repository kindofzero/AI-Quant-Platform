# -*- coding: utf-8 -*-
import json, subprocess, sys, os, datetime
ROOT = r"D:\MT5_robot\017_CatBoost"
ids = [j["job_id"] for j in json.load(open(os.path.join(ROOT,"reports","common_grid_enqueued.json"), encoding="utf-8"))]
logf = open(os.path.join(ROOT,"tools","_grid_drain.log"),"w",encoding="utf-8")
status = {"total":len(ids),"done":0,"ok":0,"fail":0,"current":None,
          "started":str(datetime.datetime.now()),"finished":None,"results":[]}
def save():
    json.dump(status, open(os.path.join(ROOT,"tools","_grid_drain_status.json"),"w",encoding="utf-8"), indent=2, default=str)
def P(*a):
    print(*a, file=logf, flush=True)
env = {**os.environ, "PYTHONUTF8":"1","PYTHONIOENCODING":"utf-8"}
save()
for i,jid in enumerate(ids,1):
    status["current"]=jid; save()
    P(f"[{i}/{len(ids)}] {jid} start {datetime.datetime.now()}")
    res = {"job_id":jid,"status":"error","rc":None}
    try:
        r = subprocess.run([sys.executable, os.path.join(ROOT,"tools","run_job_worker.py"),
                            "--root", ROOT, "--job-id", jid],
                           cwd=ROOT, capture_output=True, text=True, errors="replace",
                           timeout=600, env=env)
        out = (r.stdout or "") + (r.stderr or "")
        ok = (r.returncode==0) and ('"status": "finished"' in out or "finished" in out.lower())
        res["rc"]=r.returncode
        res["status"]="finished" if ok else "failed"
        tail = out.strip().splitlines()[-1][:120] if out.strip() else ""
        P(f"    -> {res['status']} rc={r.returncode} | {tail}")
    except subprocess.TimeoutExpired:
        res["status"]="timeout"; P("    -> TIMEOUT")
    except Exception as ex:
        res["status"]="error"; res["err"]=str(ex)[:120]; P(f"    -> ERROR {ex}")
    status["results"].append(res)
    status["done"]+=1
    status["ok"]+= 1 if res["status"]=="finished" else 0
    status["fail"]+= 1 if res["status"]!="finished" else 0
    save()
status["current"]=None
status["finished"]=str(datetime.datetime.now())
save()
P(f"DONE ok={status['ok']} fail={status['fail']}")
logf.close()
