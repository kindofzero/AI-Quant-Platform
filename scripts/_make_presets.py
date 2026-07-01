# -*- coding: utf-8 -*-
import os, glob, json, io
root=r"D:\MT5_robot\017_CatBoost"
dr=os.path.join(root,"outputs","decision_reports")
def latest(conf):
    fs=sorted(glob.glob(os.path.join(dr,"decision_M0063_*c%s_*XAUUSD_M12_20251101_20260201_*.json"%conf)), key=os.path.getmtime, reverse=True)
    return fs[0] if fs else None
def stats(conf):
    p=latest(conf); d=json.load(io.open(p,encoding="utf-8")); s=d.get("stats",{})
    return p, {
        "trades": int(s.get("trades") or 0),
        "win": round((s.get("win_rate") or 0)*100,1),
        "net": round(s.get("net_pnl") or 0,2),
        "dd": round((s.get("max_drawdown") or 0)*100,1),
        "pf": round(s.get("profit_factor") or 0,2),
        "exp": round(s.get("expectancy") or 0,2),
        "score": s.get("score"),
        "quality": s.get("quality_status"),
    }
res={}
for c in ["55","50"]:
    p,st=stats(c); res[c]={"file":os.path.basename(p),"st":st}

def preset(conf_str, st):
    return {
      "description": ("M0063 XAUUSD M12 (mamba2_ssd_lab) — optimized. Backtest 2025-11-01..2026-02-01, deposit $500: "
        "%d trades, win %.1f%%, net $%.2f, profit factor %.2f, max DD %.1f%%, expectancy %.2f, score %s, quality=%s. "
        "Settings: confidence %s + auto lot.") % (st["trades"],st["win"],st["net"],st["pf"],st["dd"],st["exp"],st["score"],st["quality"],conf_str),
      "model_id": "M0063",
      "symbols": ["XAUUSD"],
      "symbol": "XAUUSD",
      "timeframe": "M12",
      "stack_family": "mamba2_ssd_lab",
      "entry_confidence_threshold": float(conf_str),
      "backtest_lot_mode": "auto",
      "backtest_engine": "backtrader",
      "backtest_execution_timeframe": "M1",
      "backtest_initial_deposit": 500,
      "backtest_start_date": "2025-11-01",
      "backtest_end_date": "2026-02-01",
      "backtest_results": {
        "trades": st["trades"], "win_rate_pct": st["win"], "net_pnl": st["net"],
        "max_drawdown_pct": st["dd"], "profit_factor": st["pf"], "expectancy": st["exp"],
        "score": st["score"], "quality_status": st["quality"]
      }
    }

out=[]
for conf_str,key in [("0.55","55"),("0.50","50")]:
    pr=preset(conf_str, res[key]["st"])
    fn="settings_preset_m0063_xauusd_m12_c%s.json"%key
    fp=os.path.join(root,fn)
    io.open(fp,"w",encoding="utf-8").write(json.dumps(pr,ensure_ascii=False,indent=2))
    out.append("WROTE %s  (from %s)"%(fn,res[key]["file"]))
    out.append("   "+pr["description"])
io.open(root+r"\scripts\_presets_done.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out))
