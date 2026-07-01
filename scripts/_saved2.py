# -*- coding: utf-8 -*-
import os, glob, time, io
root=r"D:\MT5_robot\017_CatBoost"
L=[]
dr=os.path.join(root,"outputs","decision_reports")
fs=sorted(glob.glob(os.path.join(dr,"decision_M0063_*XAUUSD_M12_20251101_20260201_*.json")), key=os.path.getmtime, reverse=True)
L.append("=== SAVED DECISION REPORTS  (outputs\\decision_reports\\) — "+str(len(fs))+" files ===")
for p in fs[:12]:
    st=os.stat(p)
    L.append(time.strftime("%H:%M:%S",time.localtime(st.st_mtime))+"  "+str(st.st_size)+"B  "+os.path.basename(p))
lg=sorted(glob.glob(os.path.join(root,"logs","opt_M0063_*.log")), key=os.path.getmtime, reverse=True)
L.append("")
L.append("=== FULL RUN LOGS  (logs\\) — "+str(len(lg))+" files ===")
for p in lg[:8]:
    st=os.stat(p)
    L.append(time.strftime("%H:%M:%S",time.localtime(st.st_mtime))+"  "+str(st.st_size)+"B  logs\\"+os.path.basename(p))
io.open(root+r"\scripts\_saved2.txt","w",encoding="utf-8").write("\n".join(L))
print("done", len(fs), len(lg))
