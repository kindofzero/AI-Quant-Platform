# -*- coding: utf-8 -*-
import io, os, re
base=r"D:\MT5_robot\017_CatBoost"
SKIP=["__pycache__","\\scripts","_restore_points","manual_backups",".venv",".wsl_mamba2",".runtime","\\backup",".idea","\\tools","\\tests"]
# 1) chunked insert patterns: after(<ms>, ... insert_chunk) and explicit chunk sizes
chunk_pat=re.compile(r'(insert_chunk|chunk_size|CHUNK|after\(\s*\d+\s*,|\[\s*i\s*:\s*i\s*\+|batch_size|rows\[.*:.*\])')
out=["=== chunked-insert / batching sites ==="]
for dp,dn,fn in os.walk(base):
    if any(x.lower() in dp.lower() for x in SKIP): continue
    for f in fn:
        if not f.endswith(".py"): continue
        fp=os.path.join(dp,f); rel=fp.replace(base+chr(92),"")
        try: lines=io.open(fp,encoding="utf-8",errors="ignore").read().splitlines()
        except: continue
        for i,l in enumerate(lines,1):
            if re.search(r'(insert_chunk|chunk_size|CHUNK_|_CHUNK|after\(\s*1\s*,.*insert)', l):
                out.append("  %s:%d  %s"%(rel,i,l.strip()[:80]))
io.open(base+r"\scripts\_p4a.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out))
