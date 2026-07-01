# -*- coding: utf-8 -*-
import os, io, re
root=r"D:\MT5_robot\017_CatBoost"
SKIP={".git","__pycache__",".venv","venv","node_modules",".mypy_cache","tools",".arbor"}
out=[]
hits=[]
for dp,dn,fns in os.walk(root):
    dn[:]=[d for d in dn if d not in SKIP]
    for fn in fns:
        if fn.endswith(".py") and "research" in fn.lower():
            hits.append(os.path.relpath(os.path.join(dp,fn),root))
out.append("=== filename matches ===")
out.extend(hits or ["(none)"])
# grep occurrences with file + count
filecount={}
samples=[]
for dp,dn,fns in os.walk(root):
    dn[:]=[d for d in dn if d not in SKIP]
    for fn in fns:
        if not fn.endswith(".py"): continue
        fp=os.path.join(dp,fn)
        try: t=io.open(fp,encoding="utf-8",errors="ignore").read()
        except: continue
        c=len(re.findall(r'[Rr]esearcher', t))
        if c:
            rel=os.path.relpath(fp,root); filecount[rel]=c
out.append("\n=== files containing 'Researcher' (count) ===")
for rel,c in sorted(filecount.items(), key=lambda x:-x[1]):
    out.append("%4d  %s"%(c,rel))
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_research_out.txt","w",encoding="utf-8").write("\n".join(out))
