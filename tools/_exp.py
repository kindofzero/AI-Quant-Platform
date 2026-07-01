
import sys, os, runpy, json, subprocess
ROOT=r"D:\MT5_robot\017_CatBoost"
sys.path.insert(0, ROOT); os.chdir(ROOT)
M57=r"D:\MT5_robot\017_CatBoost\models\versions\current\XAUUSD_M15\20260624194028_sai_alpha_apex_foundation\version_status.json"
M61=r"D:\MT5_robot\017_CatBoost\models\versions\current\XAUUSD_M15\20260625084955_antigravity_hybrid_smc_foundation\version_status.json"
def activate(vf, tag):
    sys.argv=["activate_model_version.py", vf, "--output", os.path.join(ROOT,"tools","_act_"+tag+".json")]
    runpy.run_path(os.path.join(ROOT,"tools","activate_model_version.py"), run_name="__main__")
def fresh_check():
    # fresh subprocess == same context as backtest loader
    r=subprocess.run([sys.executable, os.path.join(ROOT,"tools","active_model_consistency.py"),
                      "--symbol","XAUUSD","--timeframe","M15","--family","current"],
                     capture_output=True, text=True, cwd=ROOT,
                     env={**os.environ,"PYTHONUTF8":"1","PYTHONIOENCODING":"utf-8"})
    # extract the json block
    s=r.stdout
    i=s.rfind("{"); j=s.rfind("}")
    try: return json.loads(s[i:j+1])
    except Exception: return {"_raw_tail": s[-400:], "_err": r.stderr[-300:]}
result={}
try:
    print(">>> activating M0057 ...")
    activate(M57,"m0057b")
    chk=fresh_check()
    result["after_activate_M0057"]={k:chk.get(k) for k in ("write_display_id","read_display_id","guard_display_id","paths_match","consistent","read_catboost_fingerprint")}
    print("AFTER M0057:", json.dumps(result["after_activate_M0057"]))
finally:
    print(">>> RESTORING M0061 (finally) ...")
    activate(M61,"m0061b")
    chk2=fresh_check()
    result["after_restore_M0061"]={k:chk2.get(k) for k in ("write_display_id","read_display_id","guard_display_id","paths_match","consistent","read_catboost_fingerprint")}
    print("AFTER RESTORE:", json.dumps(result["after_restore_M0061"]))
json.dump(result, open(os.path.join(ROOT,"tools","_exp.json"),"w",encoding="utf-8"), indent=2)
print("EXPERIMENT DONE")
