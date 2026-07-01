# -*- coding: utf-8 -*-
import io, os, re
base=r"D:\MT5_robot\017_CatBoost"
SKIP=["__pycache__","\\scripts","_restore_points","manual_backups",".venv",".wsl_mamba2",".runtime","\\backup",".idea","\\tools","\\tests"]
out=["=== all <<ComboboxSelected>> bindings + their handlers ==="]
heavy_kw=re.compile(r'(refresh|reload|rebuild|_scan|_load|populate|_rank|_render|update_.*table|_apply)', re.I)
debounce_kw=re.compile(r'(_schedule|after_cancel|debounce|after\()', re.I)
total=0; heavy=0
for dp,dn,fn in os.walk(base):
    if any(x.lower() in dp.lower() for x in SKIP): continue
    for f in fn:
        if not f.endswith(".py"): continue
        fp=os.path.join(dp,f); rel=fp.replace(base+chr(92),"")
        try: lines=io.open(fp,encoding="utf-8",errors="ignore").read().splitlines()
        except: continue
        for i,l in enumerate(lines,1):
            if "<<ComboboxSelected>>" in l:
                total+=1
                # the handler is usually on this line or the lambda body
                isheavy = bool(heavy_kw.search(l))
                isdeb = bool(debounce_kw.search(l))
                tag = "HEAVY" if isheavy else "light"
                if isheavy and not isdeb: heavy+=1
                out.append("  [%s%s] %s:%d  %s"%(tag, " DEB" if isdeb else "", rel, i, l.strip()[:78]))
out.insert(1,"  total bindings=%d ; heavy-without-debounce=%d"%(total,heavy))
io.open(base+r"\scripts\_p4b.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out))
