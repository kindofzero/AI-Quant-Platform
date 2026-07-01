# -*- coding: utf-8 -*-
import os, subprocess, shutil, io
env=dict(os.environ); env["PYTHONUTF8"]="1"; env["PYTHONIOENCODING"]="utf-8"
venv=r"D:\MT5_robot\017_CatBoost\tools\Arbor\.venv\Scripts"
arbor=os.path.join(venv,"arbor.exe"); vpy=os.path.join(venv,"python.exe")
buf=[]
def w(*a): buf.append(" ".join(str(x) for x in a))
def run(cmd,t=40):
    try:
        r=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=t,env=env)
        return ((r.stdout or "")+("\n[stderr] "+r.stderr if r.stderr else "")).strip()
    except Exception as e: return "ERR: "+str(e)[:200]

w("=== pip list (arbor-related) ===")
for line in run([vpy,"-m","pip","list"]).splitlines():
    if any(k in line.lower() for k in ["arbor","claw","claude","textual","litellm","openai","rich","pydantic"]): w("  "+line)
w("\n=== arbor --help ===")
w(run([arbor,"--help"])[:1200])
w("\n=== arbor --version ===")
w(run([arbor,"--version"]))
w("\n=== ollama presence ===")
w("ollama on PATH:", shutil.which("ollama"))
for p in [r"C:\Users\kindo\AppData\Local\Programs\Ollama\ollama.exe", r"C:\Program Files\Ollama\ollama.exe"]:
    w(" ",p,"->",os.path.exists(p))

io.open(r"D:\MT5_robot\017_CatBoost\scripts\_arbor_env_out.txt","w",encoding="utf-8").write("\n".join(buf))
