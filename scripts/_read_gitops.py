# -*- coding: utf-8 -*-
import io, os, re
base=r"D:\MT5_robot\017_CatBoost\tools\Arbor\src"
def funcs(rel):
    fp=os.path.join(base,rel); t=io.open(fp,encoding="utf-8",errors="ignore").read()
    lines=t.split(chr(10))
    res=["#"*60,"# %s  (%d lines)"%(rel,len(lines)),"#"*60]
    for i,l in enumerate(lines):
        if re.match(r'\s*(def |class )', l):
            res.append("%4d| %s"%(i+1,l.strip()[:100]))
    return "\n".join(res)
buf=[]
for f in [r"coordinator\tools\git_ops.py", r"coordinator\convergence.py", r"core\experiment.py"]:
    buf.append(funcs(f))
# Now extract bodies of the most telling functions in git_ops.py
g=io.open(os.path.join(base,r"coordinator\tools\git_ops.py"),encoding="utf-8",errors="ignore").read()
buf.append("\n\n===== git_ops.py: lines mentioning merge/trunk/main/worktree =====")
for i,l in enumerate(g.split(chr(10))):
    if re.search(r'(merge|trunk|main|worktree|protect|branch)', l, re.I) and ('"' in l or "'" in l or "def " in l or "subprocess" in l or "run(" in l):
        buf.append("%4d| %s"%(i+1,l.strip()[:120]))
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_git_ops.txt","w",encoding="utf-8").write("\n".join(buf))
