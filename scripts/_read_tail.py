# -*- coding: utf-8 -*-
import io, os
root=r"D:\MT5_robot\017_CatBoost"
fp=os.path.join(root,r"ui_controllers\research_supervisor_controller.py")
t=io.open(fp,encoding="utf-8",errors="ignore").read().split(chr(10))
out=["%4d| %s"%(i+1,t[i]) for i in range(150,len(t))]
io.open(root+r"\scripts\_ctrl_tail.txt","w",encoding="utf-8").write("\n".join(out))

# also find how the tab is registered + what subprocess/codex methods exist in the gui
import re
SKIP={".git","__pycache__",".venv","venv","node_modules","tools",".arbor"}
methods=["_run_research_supervisor_cycle","_create_research_supervisor_codex_request","_open_research_supervisor_codex_request","subprocess","Popen","arbor"]
found={m:[] for m in methods}
for dp,dn,fns in os.walk(root):
    dn[:]=[d for d in dn if d not in SKIP]
    for fn in fns:
        if not fn.endswith(".py"): continue
        f=os.path.join(dp,fn)
        try: txt=io.open(f,encoding="utf-8",errors="ignore").read()
        except: continue
        for m in methods:
            if ("def "+m) in txt:
                found[m].append("DEF  "+os.path.relpath(f,root))
            elif m in txt and m in ("subprocess","Popen","arbor"):
                cnt=txt.count(m)
                if cnt: found[m].append("use(%d) %s"%(cnt,os.path.relpath(f,root)))
io.open(root+r"\scripts\_ctrl_meta.txt","w",encoding="utf-8").write(
   "\n".join("### %s\n  %s"%(k," | ".join(v[:6]) if v else "(none)") for k,v in found.items()))
