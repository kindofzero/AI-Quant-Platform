# -*- coding: utf-8 -*-
import os, io, glob, time, re
root=r"D:\MT5_robot\017_CatBoost"
out=[]
# find decision report files (various naming) referencing model ids like M00xx
pats=["**/*decision*report*","**/*decision_report*","**/decision_reports/**/*","**/reports/**/*M0*","**/*M0*decision*"]
seen=set(); rows=[]
for pat in pats:
    for p in glob.glob(os.path.join(root,pat),recursive=True):
        if os.path.isfile(p) and p not in seen:
            seen.add(p); 
            try: mt=os.stat(p).st_mtime
            except: continue
            rows.append((mt,p))
rows.sort(reverse=True)
out.append("=== files matching decision-report patterns (top 15) ===")
for mt,p in rows[:15]:
    out.append("%s  %s"%(time.strftime("%m-%d %H:%M",time.localtime(mt)), os.path.relpath(p,root)))

# Also: grep filenames anywhere containing M0 + digits, recent
mids={}
for dp,dn,fns in os.walk(root):
    if any(s in dp for s in [".git","__pycache__",".venv","tools\Arbor","node_modules"]): continue
    for fn in fns:
        m=re.search(r'\b(M0\d{2,3})\b',fn)
        if m:
            mid=m.group(1); fp=os.path.join(dp,fn)
            try: mt=os.stat(fp).st_mtime
            except: continue
            if mid not in mids or mt>mids[mid][0]: mids[mid]=(mt,os.path.relpath(fp,root))
out.append("\n=== model IDs seen in filenames (latest file per id) ===")
for mid,(mt,rel) in sorted(mids.items(), key=lambda x:-x[1][0])[:12]:
    out.append("%s  %s  %s"%(mid, time.strftime("%m-%d %H:%M",time.localtime(mt)), rel))
io.open(root+r"\scripts\_modelid.txt","w",encoding="utf-8").write("\n".join(out))
