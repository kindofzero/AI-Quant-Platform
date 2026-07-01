# -*- coding: utf-8 -*-
import io, os, time, re
d=r"D:\MT5_robot\017_CatBoost\.arbor\_intake\.arbor\tool_results"
root=r"D:\MT5_robot\017_CatBoost"
print("==== TIMESTAMPS (when Arbor ran intake) ====")
for f in sorted(os.listdir(d)):
    fp=os.path.join(d,f); st=os.stat(fp)
    print("%-26s  modified: %s"%(f, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))))

# classify each file
def classify(fp):
    t=io.open(fp,encoding="utf-8",errors="ignore").read()
    head=t[:200]
    if "_default_terminal_path" in t and "canonical_stack_family" in t: return "READ of config.py"
    if "build_app_dependencies" in t and "argparse" in t and "BacktestOrchestrator" in t: return "READ of main.py"
    if re.match(r"^[A-Za-z]:\\", head) and ".py" in head[:120] and ":" not in head[:60]: return "BASH: file listing (ls/find *.py)"
    if re.search(r"\.py:\d+:", head): return "BASH: grep -rn (code search)"
    return "unknown"
print("\n==== FILE CLASSIFICATION ====")
for f in sorted(os.listdir(d)):
    print("%-26s -> %s"%(f, classify(os.path.join(d,f))))

# what term did the grep search for? inspect file2 distinct paths + keyword
g=io.open(os.path.join(d,"Bash_a3ed7ba23f2e.txt"),encoding="utf-8",errors="ignore").read()
kw={}
for m in re.finditer(r":\d+:\s*(.*)", g):
    for k in ["backtest","trades","score","net_pnl","win_rate","drawdown","quality"]:
        if k in m.group(1).lower(): kw[k]=kw.get(k,0)+1
print("\n==== grep hits by keyword (Bash file 2) ====")
print(kw)
# distinct files referenced in grep
files=set(re.findall(r"^([^\n:]+\.py):", g, re.M))
print("distinct files in grep output:", len(files))

# benchmark harness existence
bh=os.path.join(root,".runtime","locked_protocol_validate_candidates.py")
print("\n==== BENCHMARK HARNESS ====")
print("locked_protocol_validate_candidates.py exists:", os.path.exists(bh), "size:", os.path.getsize(bh) if os.path.exists(bh) else "-")
print("backtest_parity_audit.py exists:", os.path.exists(os.path.join(root,".runtime","backtest_parity_audit.py")))
