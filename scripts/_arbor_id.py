# -*- coding: utf-8 -*-
import io, os, re
d=r"D:\MT5_robot\017_CatBoost\.arbor\_intake\.arbor\tool_results"
out=[]
for f in sorted(os.listdir(d)):
    fp=os.path.join(d,f); txt=io.open(fp,encoding="utf-8",errors="ignore").read()
    out.append("="*78)
    out.append("FILE: %s   (%d chars, %d lines)"%(f,len(txt),txt.count(chr(10))+1))
    out.append("="*78)
    out.append("---- FIRST 25 LINES ----")
    out.append("\n".join(txt.splitlines()[:25]))
    out.append("")
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor_id.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out)[:6500])
