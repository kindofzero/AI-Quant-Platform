from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from runtime.job_client import LocalJobClient
from runtime.job_worker import JobWorker


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _mt5_processes(root: Path) -> list[dict[str, Any]]:
    config = _read_json(root / "config.json", {})
    terminal_path = Path(str(config.get("terminal_path", "") or "")).resolve()
    terminal_root = terminal_path.parent if str(terminal_path) else Path()
    if not terminal_root:
        return []
    escaped_root = str(terminal_root).replace("'", "''")
    command = f"""
$root = '{escaped_root}'
Get-CimInstance Win32_Process | Where-Object {{
  $_.Name -in @('terminal64.exe','metatester64.exe') -and
  $_.ExecutablePath -and
  (Split-Path -Parent $_.ExecutablePath) -eq $root
}} | Select-Object ProcessId,Name,ExecutablePath,CommandLine | ConvertTo-Json -Depth 3
"""
    import subprocess

    completed = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    try:
        payload = json.loads(completed.stdout or "[]")
    except Exception:
        return []
    rows = payload if isinstance(payload, list) else [payload]
    normalized: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        normalized.append(
            {
                "process_id": row.get("ProcessId"),
                "name": row.get("Name"),
                "executable_path": row.get("ExecutablePath"),
                "command_line": str(row.get("CommandLine", "") or "")[:1000],
            }
        )
    return normalized


def _job_status(job_id: str) -> str:
    request = _read_json(ROOT / ".runtime" / "jobs" / f"{job_id}_request.json", {})
    result = _read_json(ROOT / ".runtime" / "jobs" / f"{job_id}_result.json", {})
    return str(result.get("status", request.get("status", "")) or "")


def _selected_jobs(plan: dict[str, Any], scope: str) -> list[dict[str, Any]]:
    jobs = [job for job in list(plan.get("jobs", []) or []) if isinstance(job, dict)]
    if scope == "all":
        return jobs
    selected: list[dict[str, Any]] = []
    for job in jobs:
        status = _job_status(str(job.get("job_id", "") or ""))
        if scope == "incomplete" and status not in {"finished", "completed"}:
            selected.append(job)
        elif scope == "blocked" and status in {"", "queued", "running", "failed", "blocked"}:
            selected.append(job)
    return selected


def wait_for_cleanroom(*, worker: JobWorker, wait_seconds: float, poll_seconds: float, cleanup_mt5: bool) -> dict[str, Any]:
    deadline = time.time() + max(0.0, wait_seconds)
    last: dict[str, Any] = {}
    while True:
        active = worker._active_project_mutating_processes()
        if cleanup_mt5 and not active:
            worker._cleanup_mt5_target_terminal_processes(payload={})
        mt5 = _mt5_processes(worker.project_root)
        last = {
            "active_mutating_processes": active,
            "mt5_processes": mt5,
            "clean": not active and not mt5,
        }
        if last["clean"]:
            return last
        if time.time() >= deadline:
            return last
        time.sleep(max(1.0, poll_seconds))


def build_rerun(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    source_plan_path = Path(args.source_plan).resolve()
    source_plan = _read_json(source_plan_path, {})
    if not isinstance(source_plan, dict):
        raise ValueError(f"Could not read source plan: {source_plan_path}")
    worker = JobWorker.from_root(root)
    cleanroom = wait_for_cleanroom(
        worker=worker,
        wait_seconds=float(args.wait_seconds or 0.0),
        poll_seconds=float(args.poll_seconds or 5.0),
        cleanup_mt5=bool(args.cleanup_mt5),
    )
    selected = _selected_jobs(source_plan, str(args.scope or "all"))
    plan_id = f"cleanroom_rerun_{datetime.now().strftime('%Y%m%dT%H%M%S')}"
    client = LocalJobClient.from_root(root)
    jobs: list[dict[str, Any]] = []
    if cleanroom["clean"] and bool(args.enqueue):
        for source_job in selected:
            source_payload = dict(source_job.get("payload", {}) or {})
            source_payload["cleanroom_rerun_of_plan"] = str(source_plan.get("plan_id", source_plan_path.stem))
            source_payload["cleanroom_source_job_id"] = source_job.get("job_id", "")
            source_payload["cleanroom_required"] = True
            result = client.enqueue(str(source_job.get("kind", "mt5_backtest") or "mt5_backtest"), source_payload)
            jobs.append(
                {
                    "source_job_id": source_job.get("job_id", ""),
                    "job_id": result.get("job_id", ""),
                    "request_path": result.get("request_path", ""),
                    "status": result.get("status", ""),
                    "payload": source_payload,
                }
            )
    else:
        for source_job in selected:
            jobs.append(
                {
                    "source_job_id": source_job.get("job_id", ""),
                    "job_id": "",
                    "status": "not_enqueued",
                    "reason": "cleanroom_blocked" if not cleanroom["clean"] else "enqueue_disabled",
                    "payload": dict(source_job.get("payload", {}) or {}),
                }
            )
    output_dir = Path(args.output_dir).resolve() if args.output_dir else root / "research" / "validation" / plan_id
    payload = {
        "schema_version": "cleanroom_oos_rerun_v1",
        "plan_id": plan_id,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_plan_path": str(source_plan_path),
        "source_plan_id": source_plan.get("plan_id", source_plan_path.stem),
        "scope": args.scope,
        "enqueue": bool(args.enqueue),
        "cleanroom": cleanroom,
        "jobs": jobs,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    plan_path = output_dir / "plan.json"
    report_path = output_dir / "REPORT.md"
    payload["plan_path"] = str(plan_path.resolve())
    payload["report_path"] = str(report_path.resolve())
    _write_json(plan_path, payload)
    report_path.write_text(_render_report(payload), encoding="utf-8")
    return payload


def _render_report(payload: dict[str, Any]) -> str:
    cleanroom = dict(payload.get("cleanroom", {}) or {})
    lines = [
        "# Clean-Room OOS Rerun Plan",
        "",
        f"- Source plan: `{payload.get('source_plan_path')}`",
        f"- Scope: `{payload.get('scope')}`",
        f"- Enqueue requested: `{payload.get('enqueue')}`",
        f"- Clean room: `{cleanroom.get('clean')}`",
        f"- Jobs selected: `{len(payload.get('jobs', []) or [])}`",
        "",
    ]
    if cleanroom.get("active_mutating_processes"):
        lines.extend(["## Active Mutating Processes", ""])
        for row in cleanroom.get("active_mutating_processes", []) or []:
            lines.append(f"- PID `{row.get('process_id')}` `{row.get('name')}`: `{row.get('command_line')}`")
        lines.append("")
    if cleanroom.get("mt5_processes"):
        lines.extend(["## MT5 Processes", ""])
        for row in cleanroom.get("mt5_processes", []) or []:
            lines.append(f"- PID `{row.get('process_id')}` `{row.get('name')}`: `{row.get('command_line')}`")
        lines.append("")
    lines.extend(["## Jobs", "", "| Source Job | New Job | Status | Reason |", "|---|---|---|---|"])
    for row in payload.get("jobs", []) or []:
        lines.append(
            f"| {row.get('source_job_id', '')} | {row.get('job_id', '') or '-'} | "
            f"{row.get('status', '')} | {row.get('reason', '-')} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create/enqueue clean-room OOS reruns only when no mutating process is active.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--source-plan", required=True)
    parser.add_argument("--scope", choices=["all", "incomplete", "blocked"], default="all")
    parser.add_argument("--wait-seconds", type=float, default=0.0)
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    parser.add_argument("--cleanup-mt5", action="store_true")
    parser.add_argument("--enqueue", action="store_true")
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()
    payload = build_rerun(args)
    print(json.dumps({"plan_path": payload["plan_path"], "report_path": payload["report_path"], "clean": payload["cleanroom"].get("clean"), "jobs": len(payload["jobs"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
