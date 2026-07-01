# -*- coding: utf-8 -*-
import os, subprocess, io
env=dict(os.environ); env["PYTHONUTF8"]="1"; env["PYTHONIOENCODING"]="utf-8"
arbor=r"D:\MT5_robot\017_CatBoost\tools\Arbor\.venv\Scripts\arbor.exe"
def run(args,t=40):
    try:
        r=subprocess.run([arbor]+args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=t,env=env)
        return ((r.stdout or "")+("\n[stderr]\n"+r.stderr if r.stderr else "")).strip()
    except Exception as e: return "ERR: "+str(e)[:200]
buf=[]
buf.append("===== arbor --help =====")
buf.append(run(["--help"]))
# try common subcommands' help
for sub in ["run","start","research","cycle","report","replay","web","mcp","install","doctor","setup","quickstart"]:
    h=run([sub,"--help"],t=30)
    buf.append("\n===== arbor %s --help ====="%sub)
    buf.append(h[:900])
io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor_cli.txt","w",encoding="utf-8").write("\n".join(buf))
