# -*- coding: utf-8 -*-
import io, os, re
d=r"D:\MT5_robot\017_CatBoost\.arbor\_intake\.arbor\tool_results"
out=[]
for f in sorted(os.listdir(d)):
    fp=os.path.join(d,f)
    txt=io.open(fp,encoding="utf-8",errors="ignore").read()
    out.append("\n"+"#"*72)
    out.append("# FILE: %s  (%d chars, %d lines)"%(f,len(txt),txt.count(chr(10))+1))
    out.append("#"*72)
    # show first 600 chars (header / command), and try to detect what it is
    out.append(txt[:600])
    out.append("   ... [TAIL 500] ...")
    out.append(txt[-500:])
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor_detail.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out)[:6000])
