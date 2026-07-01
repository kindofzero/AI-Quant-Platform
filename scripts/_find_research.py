# -*- coding: utf-8 -*-
import os, io, re
root=r"D:\MT5_robot\017_CatBoost"
SKIP={".git","__pycache__",".venv","venv","node_modules",".mypy_cache","tools",".arbor"}
hits=[]
for dp,dn,fns in os.walk(root):
    dn[:]=[d for d in dn if d not in SKIP]
    for fn in fns:
        if not fn.endswith(".py"): continue
        low=fn.lower()
        if "research" in low:
            hits.append(os.path.relpath(os.path.join(dp,fn),root)+"  [filename match]")
# also grep for tab registration 'Researcher'
grep=[]
for dp,dn,fns in os.walk(root):
    dn[:]=[d for d in dn if d not in SKIP]
    for fn in fns:
        if not fn.endswith(".py"): continue
        fp=os.path.join(dp,fn)
        try: t=io.open(fp,encoding="utf-8",errors="ignore").read()
        except: continue
        for m in re.finditer(r'.{0,40}[Rr]esearcher.{0,40}', t):
            grep.append(os.path.relpath(fp,root)+" :: "+m.group(0).replace(chr(10)," "))
            if len(grep)>40: break
print("=== filename matches ===")
print("\n".join(hits) or "(none)")
print("\n=== 'Researcher' string occurrences (first 40) ===")
print("\n".join(grep[:40]) or "(none)")
