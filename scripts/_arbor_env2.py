# -*- coding: utf-8 -*-
import os, subprocess, shutil
env=dict(os.environ); env["PYTHONUTF8"]="1"; env["PYTHONIOENCODING"]="utf-8"
venv=r"D:\MT5_robot\017_CatBoost\tools\Arbor\.venv\Scripts"
arbor=os.path.join(venv,"arbor.exe"); vpy=os.path.join(venv,"python.exe")

def run(cmd,t=40):
    try:
        r=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=t,env=env)
        return ((r.stdout or "")+("\n[stderr] "+r.stderr if r.stderr else "")).strip()
    except Exception as e: return "ERR: "+str(e)[:160]

print("=== pip list | arbor-related ===")
out=run([vpy,"-m","pip","list"])
for line in out.splitlines():
    if any(k in line.lower() for k in ["arbor","claw","claude","textual","litellm","openai","rich"]): print(" ",line)

print("\n=== arbor --help (first 900) ===")
print(run([arbor,"--help"])[:900])

print("\n=== arbor --version ===")
print(run([arbor,"--version"]))

print("\n=== is ollama.exe installed? ===")
print("ollama on PATH:", shutil.which("ollama"))
for p in [r"C:\Users\kindo\AppData\Local\Programs\Ollama\ollama.exe",
          r"C:\Program Files\Ollama\ollama.exe"]:
    print(p, "->", os.path.exists(p))
