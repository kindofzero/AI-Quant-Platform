# -*- coding: utf-8 -*-
import os, glob, json, io, time
root=r"D:\MT5_robot\017_CatBoost"
dr=os.path.join(root,"outputs","decision_reports")
L=[]
def show(conf):
    fs=sorted(glob.glob(os.path.join(dr,"decision_M0063_*c%s_*XAUUSD_M12_*.json"%conf)), key=os.path.getmtime, reverse=True)
    L.append("### c%s — %d файлів усього"%(conf,len(fs)))
    for p in fs[:4]:
        st=os.stat(p); name=os.path.basename(p)
        # extract window from filename: ..._XAUUSD_M12_<start>_<end>_<ts>.json
        try:
            d=json.load(io.open(p,encoding="utf-8"))
            s=d.get("stats",{})
            win=str(s.get("backtest_start_date") or d.get("start_date") or "")+" .. "+str(s.get("backtest_end_date") or d.get("end_date") or "")
            meta="trades=%s win=%.1f%% net=$%.2f DD=%.1f%% score=%s %s"%(s.get("trades"),(s.get("win_rate") or 0)*100,s.get("net_pnl") or 0,(s.get("max_drawdown") or 0)*100,s.get("score"),s.get("quality_status"))
        except Exception as e:
            win="?"; meta="(err %s)"%str(e)[:40]
        L.append("  %s  saved %s"%(name, time.strftime("%m-%d %H:%M",time.localtime(st.st_mtime))))
        L.append("      window(from-file): %s"%win)
        L.append("      %s"%meta)
    L.append("")
show("55"); show("50")
io.open(root+r"\scripts\_period.txt","w",encoding="utf-8").write("\n".join(L))
print("ok")
