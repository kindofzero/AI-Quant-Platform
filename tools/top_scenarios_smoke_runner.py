
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
md = (ROOT / "TOP_SCENARIOS_2026.md").read_text(encoding="utf-8")
scenarios = re.findall(r"## Ранг \d+: `([^`]+)`", md)[:10]
stack = {}
for key in scenarios:
    m = re.search(r"## Ранг \d+: `" + re.escape(key) + r"`[\s\S]*?\*\*Stack Family:\*\* `([^`]+)`", md)
    stack[key] = m.group(1) if m else "next_gen"
out = ROOT / "research" / "reports" / "top_scenarios_smoke"
out.mkdir(parents=True, exist_ok=True)
rows = []
for i, key in enumerate(scenarios, 1):
    started = datetime.now().isoformat(timespec="seconds")
    cmd = [
        sys.executable,
        "main.py",
        "--mode",
        "backtest",
        "--symbols",
        "XAUUSD.r",
        "--timeframe",
        "M15",
        "--bars",
        "500",
        "--start-date",
        "2026-04-01",
        "--end-date",
        "2026-05-01",
        "--stack-family",
        stack[key],
        "--training-quality-preset",
        "fast",
    ]
    t = time.perf_counter()
    log = out / f"{i:02d}_{key}.log"
    with log.open("w", encoding="utf-8", errors="replace") as f:
        f.write("SCENARIO=" + key + "\nCMD=" + " ".join(cmd) + "\nSTART=" + started + "\n\n")
        try:
            r = subprocess.run(cmd, cwd=ROOT, text=True, stdout=f, stderr=subprocess.STDOUT, timeout=240)
            code = r.returncode
            err = ""
        except Exception as e:
            code = 999
            err = repr(e)
            f.write("\nERROR: " + err + "\n")
    elapsed = round(time.perf_counter() - t, 2)
    rows.append(
        {
            "rank": i,
            "scenario": key,
            "stack_family": stack[key],
            "exit_code": code,
            "ok": code == 0,
            "seconds": elapsed,
            "started": started,
            "log": str(log),
        }
    )
    done = i
    avg = sum(row["seconds"] for row in rows) / len(rows)
    eta = round(avg * (len(scenarios) - done), 2)
    print(f"[{done}/{len(scenarios)}] {key} code={code} seconds={elapsed} ETA={eta}s", flush=True)
(Path(out / "summary.json")).write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
with (out / "summary.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(out / "summary.json")
