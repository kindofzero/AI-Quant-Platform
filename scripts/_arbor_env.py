# -*- coding: utf-8 -*-
import os, json, subprocess, urllib.request
venvpy=r"D:\MT5_robot\017_CatBoost\tools\Arbor\.venv\Scripts\python.exe"

print("=== arbor-agent version (in venv) ===")
try:
    r=subprocess.run([venvpy,"-c","import importlib.metadata as m;print(m.version('arbor-agent'))"],
                     capture_output=True,text=True,timeout=30)
    print("version:", (r.stdout or r.stderr).strip()[:200])
except Exception as e: print("ERR",e)

print("\n=== arbor CLI help (smoke test) ===")
try:
    arbor=r"D:\MT5_robot\017_CatBoost\tools\Arbor\.venv\Scripts\arbor.exe"
    r=subprocess.run([arbor,"--help"],capture_output=True,text=True,timeout=40)
    print((r.stdout or r.stderr)[:700])
except Exception as e: print("ERR",e)

print("\n=== Ollama on :11434 ? ===")
try:
    with urllib.request.urlopen("http://localhost:11434/api/tags",timeout=4) as resp:
        data=json.loads(resp.read().decode())
        models=[m.get("name") for m in data.get("models",[])]
        print("RUNNING. models pulled:", models)
except Exception as e:
    print("NOT RUNNING / no models:", str(e)[:120])

print("\n=== ~/.arbor/config.yaml ===")
home=os.path.expanduser("~")
cfg=os.path.join(home,".arbor","config.yaml")
print("path:", cfg)
print("exists:", os.path.exists(cfg))
if os.path.exists(cfg):
    print("---- content ----")
    print(open(cfg,encoding="utf-8",errors="ignore").read()[:1500])
