from __future__ import annotations

import csv
import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "m0054_mamba3_2026_sweep.csv"
START_DATE = "2026-01-01"
END_DATE = date.today().isoformat()

CONFIGS = []
for confidence in [0.10, 0.18, 0.26, 0.35, 0.45, 0.55]:
    for ev in ["off", "on"]:
        for school in ["off", "on"]:
            CONFIGS.append(
                {
                    "entry_confidence_threshold": confidence,
                    "regime_ev_filter": ev,
                    "school_risk_multiplier": school,
                    "backtest_engine": "backtrader",
                    "backtest_execution_mode": "m1_replay",
                    "backtest_execution_timeframe": "M1",
                }
            )


def latest_result_before() -> set[str]:
    jobs = ROOT / ".runtime" / "jobs"
    if not jobs.exists():
        return set()
    return {str(p.resolve()) for p in jobs.glob("*_result.json")}


def newest_result(exclude: set[str]) -> Path | None:
    jobs = ROOT / ".runtime" / "jobs"
    files = [p for p in jobs.glob("*_result.json") if str(p.resolve()) not in exclude]
    if not files:
        return None
    return max(files, key=lambda p: p.stat().st_mtime)


def extract_stats(result_path: Path) -> dict[str, Any]:
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    body = payload.get("payload") or payload
    py = body.get("python_result") or body.get("result") or body
    if isinstance(py, list):
        py = py[0] if py else {}
    stats = py.get("stats") or {}
    return {
        "job_id": payload.get("job_id", ""),
        "result_path": str(result_path),
        "status": payload.get("status", body.get("status", "")),
        "trades": stats.get("trades", 0),
        "win_rate": stats.get("win_rate", 0),
        "net_pnl": stats.get("net_pnl", 0),
        "return_pct": (float(stats.get("net_pnl", 0) or 0) / 500.0),
        "profit_factor": stats.get("profit_factor", 0),
        "score": stats.get("score", 0),
        "max_drawdown": stats.get("max_drawdown", 0),
        "quality_status": stats.get("quality_status", ""),
        "trades_path": py.get("trades_path", ""),
        "equity_path": py.get("equity_path", ""),
    }


def run_one(cfg: dict[str, Any]) -> dict[str, Any]:
    before = latest_result_before()
    cmd = [
        sys.executable,
        "main.py",
        "--mode",
        "backtest",
        "--symbols",
        "XAUEUR",
        "--timeframe",
        "M15",
        "--bars",
        "5000",
        "--start-date",
        START_DATE,
        "--end-date",
        END_DATE,
        "--initial-deposit",
        "500",
        "--stack-family",
        "mamba3_lab",
        "--expected-model-id",
        "M0054",
        "--entry-confidence-threshold",
        str(cfg["entry_confidence_threshold"]),
        "--regime-ev-filter",
        cfg["regime_ev_filter"],
        "--school-risk-multiplier",
        cfg["school_risk_multiplier"],
        "--backtest-engine",
        cfg["backtest_engine"],
        "--backtest-execution-mode",
        cfg["backtest_execution_mode"],
        "--backtest-execution-timeframe",
        cfg["backtest_execution_timeframe"],
    ]
    if cfg["school_risk_multiplier"] == "on":
        cmd.append("--enable-school-factors")
    completed = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
    result_path = newest_result(before)
    row = dict(cfg)
    row.update({"returncode": completed.returncode, "stdout_tail": (completed.stdout or "")[-1200:].replace("\n", " | ")})
    if result_path:
        try:
            row.update(extract_stats(result_path))
        except Exception as exc:
            row.update({"status": "extract_failed", "error": f"{type(exc).__name__}: {exc}", "result_path": str(result_path)})
    else:
        row.update({"status": "no_result", "result_path": ""})
    return row


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, cfg in enumerate(CONFIGS, 1):
        print(f"[{i}/{len(CONFIGS)}] {cfg}", flush=True)
        row = run_one(cfg)
        rows.append(row)
        with OUT.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=sorted({k for r in rows for k in r.keys()}))
            writer.writeheader()
            writer.writerows(rows)
        print({k: row.get(k) for k in ["trades", "win_rate", "net_pnl", "profit_factor", "score", "status"]}, flush=True)
    ranked = sorted(rows, key=lambda r: (float(r.get("score") or 0), float(r.get("profit_factor") or 0), float(r.get("net_pnl") or 0)), reverse=True)
    print("\nTOP RESULTS")
    for row in ranked[:10]:
        print({k: row.get(k) for k in ["entry_confidence_threshold", "regime_ev_filter", "school_risk_multiplier", "trades", "win_rate", "net_pnl", "profit_factor", "score", "quality_status"]})
    print(f"Saved: {OUT}")


if __name__ == "__main__":
    main()
