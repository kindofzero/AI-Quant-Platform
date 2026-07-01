# -*- coding: utf-8 -*-
import io, os
base=r"D:\MT5_robot\017_CatBoost\.arbor"
lines=[]
total=0; nfiles=0; ndirs=0
for dirpath, dirnames, filenames in os.walk(base):
    dirnames.sort(); filenames.sort()
    rel=os.path.relpath(dirpath, base)
    depth=0 if rel=="." else rel.count(os.sep)+1
    ind="  "*depth
    lines.append("%s[%s]/"%(ind, os.path.basename(dirpath) if rel!="." else ".arbor"))
    ndirs+=1
    for fn in filenames:
        fp=os.path.join(dirpath,fn)
        try: sz=os.path.getsize(fp)
        except: sz=-1
        total+=max(sz,0); nfiles+=1
        lines.append("%s  %-45s %10d B"%(ind, fn, sz))
hdr="TOTAL: %d files, %d dirs, %.1f KB\n"%(nfiles, ndirs, total/1024.0)
out=hdr+"\n".join(lines)
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor_tree.txt","w",encoding="utf-8").write(out)
print(out[:6000])
