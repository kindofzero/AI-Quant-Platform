# -*- coding: utf-8 -*-
import os, time
root=r"D:\MT5_robot\017_CatBoost"
now=time.time()
recent=[]; named=[]
SKIP={".git","__pycache__",".venv","venv","node_modules",".mypy_cache"}
for dp, dn, fns in os.walk(root):
    dn[:] = [d for d in dn if d not in SKIP]
    for fn in fns:
        fp=os.path.join(dp,fn)
        try: st=os.stat(fp)
        except: continue
        age_h=(now-st.st_mtime)/3600.0
        low=fn.lower()
        # recently modified (last 24h)
        if age_h <= 24:
            recent.append((st.st_mtime, os.path.relpath(fp,root), st.st_size))
        # name hints
        if any(k in low for k in ["launch","arbor","run_arbor","start_arbor"]) and low.endswith((".py",".bat",".ps1",".cmd",".sh",".md",".yaml",".yml",".json",".txt")):
            named.append((os.path.relpath(fp,root), st.st_size, time.strftime("%m-%d %H:%M",time.localtime(st.st_mtime))))
recent.sort(reverse=True)
print("==== MODIFIED IN LAST 24h ====")
for mt, rp, sz in recent[:40]:
    print("%s  %8dB  %s"%(time.strftime("%Y-%m-%d %H:%M",time.localtime(mt)), sz, rp))
print("\n==== FILES NAMED launch/arbor/start ====")
for rp, sz, t in sorted(named):
    print("%s  %8dB  %s"%(t, sz, rp))
