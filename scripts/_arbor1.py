# -*- coding: utf-8 -*-
import io, os
base=r"D:\MT5_robot\017_CatBoost\.arbor"
out=[]
if not os.path.isdir(base):
    out.append("NOT FOUND: "+base)
else:
    out.append("=== .arbor tree (top 3 levels) ===")
    for dp,dn,fn in os.walk(base):
        depth = dp[len(base):].count(os.sep)
        if depth>2: 
            dn[:]=[]; continue
        rel = dp.replace(base, "") or "\\"
        out.append("%s[DIR] %s/"%("  "*depth, rel))
        for f in sorted(fn):
            try: sz=os.path.getsize(os.path.join(dp,f))
            except: sz=-1
            out.append("%s      %s  (%d bytes)"%("  "*depth, f, sz))
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out)[:3000])
