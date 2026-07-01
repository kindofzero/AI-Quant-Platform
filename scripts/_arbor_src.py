# -*- coding: utf-8 -*-
import os, io, re
base=r"D:\MT5_robot\017_CatBoost\tools\Arbor\src"
out=[]
# 1) survey source layout
out.append("=== src layout (dirs + .py count) ===")
for dp,dn,fns in os.walk(base):
    dn.sort()
    pys=[f for f in fns if f.endswith(".py")]
    rel=os.path.relpath(dp,base)
    if rel==".": rel="src"
    depth=rel.count(os.sep)
    if depth<=2 and (pys or rel=="src"):
        out.append("  "*depth+rel+"/  (%d py)"%len(pys))
# 2) grep for git / worktree / merge / trunk operations
kws=["worktree","merge","trunk","git ","subprocess","checkout","commit","apply_patch","write_file","edit_file","held.?out","test_split","margin"]
counts={k:[] for k in kws}
for dp,dn,fns in os.walk(base):
    for fn in fns:
        if not fn.endswith(".py"): continue
        fp=os.path.join(dp,fn)
        try: t=io.open(fp,encoding="utf-8",errors="ignore").read()
        except: continue
        for k in kws:
            c=len(re.findall(k,t,re.I))
            if c: counts[k].append((c,os.path.relpath(fp,base)))
out.append("\n=== keyword hotspots (top files) ===")
for k in kws:
    files=sorted(counts[k],reverse=True)[:4]
    out.append("%-12s : %s"%(k, " | ".join("%s(%d)"%(f,c) for c,f in files) or "(none)"))
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor_src.txt","w",encoding="utf-8").write("\n".join(out))
