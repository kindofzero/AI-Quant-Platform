# -*- coding: utf-8 -*-
import io, os, time
base=r"D:\MT5_robot\017_CatBoost\.arbor"
lines=[]; nfiles=0
for dp, dn, fns in os.walk(base):
    dn.sort(); fns.sort()
    rel=os.path.relpath(dp,base); depth=0 if rel=="." else rel.count(os.sep)+1
    ind="  "*depth
    lines.append("%s[%s]/"%(ind, ".arbor" if rel=="." else os.path.basename(dp)))
    for fn in fns:
        fp=os.path.join(dp,fn); st=os.stat(fp)
        nfiles+=1
        lines.append("%s  %-44s %9dB  %s"%(ind, fn, st.st_size, time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))))
print("FILES:", nfiles)
print("\n".join(lines))
