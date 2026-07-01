# -*- coding: utf-8 -*-
import os, io, json, time, glob, re
root=r"D:\MT5_robot\017_CatBoost"
out=[]

# 1) find model version dirs
cands=[]
for pat in [r"models\versions",r"models",r".runtime\models\versions"]:
    base=os.path.join(root,pat)
    if os.path.isdir(base):
        for vs in glob.glob(os.path.join(base,"**","version_status.json"),recursive=True):
            try: st=os.stat(vs)
            except: continue
            cands.append((st.st_mtime, vs))
cands.sort(reverse=True)
out.append("=== latest version_status.json (top 8 by mtime) ===")
for mt,vs in cands[:8]:
    rel=os.path.relpath(vs,root)
    try:
        d=json.load(io.open(vs,encoding="utf-8",errors="ignore"))
        mid=d.get("model_id") or d.get("model") or d.get("id") or "?"
        sym=d.get("symbol","?"); tf=d.get("timeframe") or d.get("tf","?")
        fam=d.get("stack_family") or d.get("stack") or "?"
        out.append("%s | %s | %s %s %s"%(time.strftime("%Y-%m-%d %H:%M",time.localtime(mt)), rel, mid, sym, tf))
        out.append("      stack=%s keys=%s"%(fam, list(d.keys())[:12]))
    except Exception as e:
        out.append("%s | %s | (parse err %s)"%(time.strftime("%Y-%m-%d %H:%M",time.localtime(mt)), rel, str(e)[:50]))

# 2) recent decision reports (they encode model id + symbol + tf in filename)
out.append("\n=== recent decision report filenames (top 10) ===")
drs=[]
for p in glob.glob(os.path.join(root,"**","*ecision*report*"),recursive=True)[:2000]:
    if os.path.isfile(p):
        drs.append((os.stat(p).st_mtime,p))
for d in glob.glob(os.path.join(root,"**","M0*"),recursive=True)[:0]: pass
drs.sort(reverse=True)
for mt,p in drs[:10]:
    out.append("%s  %s"%(time.strftime("%m-%d %H:%M",time.localtime(mt)), os.path.basename(p)))

io.open(root+r"\scripts\_latest_model.txt","w",encoding="utf-8").write("\n".join(out))
