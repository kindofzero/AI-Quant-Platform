# -*- coding: utf-8 -*-
import io, os
d=r"D:\MT5_robot\017_CatBoost\.arbor\_intake\.arbor\tool_results"
out=[]
for f in sorted(os.listdir(d)):
    fp=os.path.join(d,f)
    txt=io.open(fp,encoding="utf-8",errors="ignore").read()
    out.append("\n"+"="*70)
    out.append("FILE: %s  (%d chars)"%(f,len(txt)))
    out.append("="*70)
    out.append("---- HEAD (1400 chars) ----")
    out.append(txt[:1400])
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor_heads.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out)[:5500])
