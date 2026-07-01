# -*- coding: utf-8 -*-
import io, os
base=r"D:\MT5_robot\017_CatBoost\.arbor"
out=["=== FULL .arbor tree ==="]
nfiles=0
allfiles=[]
for dp,dn,fn in os.walk(base):
    depth = dp[len(base):].count(os.sep)
    rel = dp.replace(base, "") or "\\"
    out.append("%s[DIR] %s/"%("  "*depth, rel))
    for f in sorted(fn):
        fp=os.path.join(dp,f)
        try: sz=os.path.getsize(fp)
        except: sz=-1
        out.append("%s      %s  (%d bytes)"%("  "*depth, f, sz))
        allfiles.append((fp,sz)); nfiles+=1
out.append("\nTOTAL FILES: %d"%nfiles)
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out)[:4000])
