import csv,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(r"D:\MT5_robot\017_CatBoost"); sys.path.insert(0,str(ROOT))
from mt5_tester import MT5StrategyTesterBridge
BASE=json.loads((ROOT/'config.json').read_text(encoding='utf-8'))
TMP=ROOT/'tmp_cfg'; TMP.mkdir(exist_ok=True)
OUT=ROOT/'mt5_jan_conf_refine.csv'
REPORT=Path(r"D:\MT5_robot\FPMarketsPortable\reports\CatBoostSignalReplayEA.XAUUSD.M12.htm")
FIELDS=['label','conf','ml','atr_stop','tp_mult','risk','elapsed_s','rc','status','trades','net_pnl','profit_pct','win_rate_pct','profit_factor','max_dd_pct','max_dd_amount','expected_payoff','quality_status','quality_reason']
COMBOS=[('c510_ml65_sl155_tp22',0.510,0.65,1.55,2.2),('c515_ml65_sl155_tp22',0.515,0.65,1.55,2.2),('c520_ml65_sl155_tp22',0.520,0.65,1.55,2.2),('c525_ml65_sl155_tp22',0.525,0.65,1.55,2.2),('c530_ml65_sl155_tp22',0.530,0.65,1.55,2.2),('c540_ml65_sl155_tp22',0.540,0.65,1.55,2.2)]
def stop(): subprocess.run(['powershell','-NoProfile','-Command','Stop-Process -Name terminal64,metatester64 -Force -ErrorAction SilentlyContinue'],capture_output=True,text=True,timeout=30)
def parse():
    if not REPORT.exists(): return {'status':'missing_report'}
    b=MT5StrategyTesterBridge.__new__(MT5StrategyTesterBridge); s=b.parse_report_file(REPORT)
    return {'status':'ok','trades':int(s.get('trades') or 0),'net_pnl':round(float(s.get('net_pnl') or 0),2),'profit_pct':round(float(s.get('profit_pct') or 0),3),'win_rate_pct':round(float(s.get('win_rate') or 0),2),'profit_factor':round(float(s.get('profit_factor') or 0),3),'max_dd_pct':round(float(s.get('max_balance_drawdown_pct') or 0),2),'max_dd_amount':round(float(s.get('max_balance_drawdown') or 0),2),'expected_payoff':round(float(s.get('expected_payoff') or 0),3),'quality_status':str(s.get('quality_status') or ''),'quality_reason':str(s.get('quality_reason') or '')[:160]}
def run(label,conf,ml,sl,tp):
    cfg=dict(BASE); cfg.update({'symbols':['XAUUSD'],'timeframe':'M12','history_bars':5000,'backtest_start_date':'2026-01-01','backtest_end_date':'2026-02-01','backtest_initial_deposit':500.0,'backtest_currency':'EUR','entry_confidence_threshold':conf,'ml_probability_threshold':ml,'countertrend_buy_filter_enabled':True,'bearish_reversal_sell_enabled':True,'atr_stop_multiple':sl,'take_profit_multiple':tp,'risk_per_trade':0.02,'backtest_lot_mode':'auto','backtest_fixed_lot':0.5,'backtest_close_on_flat_signal':False,'ensemble_uncertainty_filter_enabled':False,'wsl_mamba2_blend_weight':0.15,'backtest_wsl_mamba2_blend_weight':0.15})
    cp=TMP/f'mt5_conf_{label}.json'; cp.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    if REPORT.exists(): REPORT.unlink()
    stop(); t=time.time(); print('RUN',label,flush=True)
    p=subprocess.run([sys.executable,'main.py','--mode','mt5-backtest','--config',str(cp)],cwd=str(ROOT),capture_output=True,text=True,timeout=900)
    row={'label':label,'conf':conf,'ml':ml,'atr_stop':sl,'tp_mult':tp,'risk':0.02,'elapsed_s':round(time.time()-t,1),'rc':p.returncode}; row.update(parse()); print(row,flush=True); return row
rows=[]
if OUT.exists() and OUT.stat().st_size>0:
    rows=list(csv.DictReader(OUT.open('r',encoding='utf-8',newline='')))
done={r['label'] for r in rows}
for c in COMBOS:
    if c[0] in done: continue
    r=run(*c); rows.append({k:r.get(k,'') for k in FIELDS})
    with OUT.open('w',encoding='utf-8',newline='') as f: w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
print('SAVED',OUT,flush=True)
