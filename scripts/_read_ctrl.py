# -*- coding: utf-8 -*-
import io, os
root=r"D:\MT5_robot\017_CatBoost"
def head(rel,n=120):
    fp=os.path.join(root,rel)
    if not os.path.exists(fp): return "(missing) "+rel
    t=io.open(fp,encoding="utf-8",errors="ignore").read()
    lines=t.split(chr(10))
    out=["="*70,"FILE: %s  (%d lines, %d chars)"%(rel,len(lines),len(t)),"="*70]
    out+= ["%4d| %s"%(i+1,lines[i]) for i in range(min(n,len(lines)))]
    return "\n".join(out)
buf=[]
buf.append(head(r"ui_controllers\research_supervisor_controller.py",150))
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_research_ctrl.txt","w",encoding="utf-8").write("\n".join(buf))
