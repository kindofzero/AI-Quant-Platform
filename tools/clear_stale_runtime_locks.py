from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INACTIVE_STATUSES = {"completed", "registered", "cleared", "done", "finished"}
ACTIVE_JOB_STATUSES = {"running", "started", "queued", "pending", "in_progress", "progress"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _load_last_jsonl(path: Path) -> dict[str, Any] | None:
    try:
        lines = [line for line in path.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip()]
    except Exception:
        return None
    if not lines:
        return None
    try:
        payload = json.loads(lines[-1])
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _running_pids() -> set[int]:
    if sys.platform != "win32":
        return set()
    try:
        proc = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process | Select-Object -ExpandProperty ProcessId | ConvertTo-Json -Compress",
            ],
            cwd=PROJECT_ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    except Exception:
        return set()
    if proc.returncode != 0 or not proc.stdout.strip():
        return set()
    try:
        parsed = json.loads(proc.stdout)
    except Exception:
        return set()
    if isinstance(parsed, int):
        return {parsed}
    if isinstance(parsed, list):
        return {int(item) for item in parsed if isinstance(item, int | str) and str(item).isdigit()}
    return set()


def _backup_path(backup_root: Path, source: Path, project_root: Path) -> Path:
    try:
        relative = source.resolve().relative_to(project_root.resolve())
    except ValueError:
        relative = Path(source.name)
    return backup_root / relative


def _copy_backup(path: Path, backup_root: Path, project_root: Path) -> None:
    target = _backup_path(backup_root, path, project_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)


def find_stale_recovery_files(project_root: Path, running_pids: set[int]) -> list[dict[str, Any]]:
    recovery_dir = project_root / ".runtime" / "training_recovery"
    rows: list[dict[str, Any]] = []
    if not recovery_dir.exists():
        return rows
    for path in sorted(recovery_dir.glob("*.json")):
        payload = _load_json(path)
        if payload is None:
            continue
        status = str(payload.get("status", "") or "").strip().lower()
        if status in INACTIVE_STATUSES:
            continue
        pid_raw = payload.get("pid")
        try:
            pid = int(pid_raw) if pid_raw not in (None, "") else None
        except (TypeError, ValueError):
            pid = None
        if pid is not None and pid in running_pids:
            continue
        rows.append(
            {
                "path": path,
                "status": status or "unknown",
                "stage": str(payload.get("stage", "") or ""),
                "pid": pid,
                "symbol": str(payload.get("symbol", "") or ""),
                "timeframe": str(payload.get("timeframe", "") or ""),
            }
        )
    return rows


def find_stale_job_files(project_root: Path) -> list[dict[str, Any]]:
    jobs_dir = project_root / ".runtime" / "jobs"
    rows: list[dict[str, Any]] = []
    if not jobs_dir.exists():
        return rows
    for path in sorted(jobs_dir.glob("*.jsonl")):
        last = _load_last_jsonl(path)
        if last is None:
            continue
        status = str(last.get("status", "") or last.get("event", "") or "").strip().lower()
        if status not in ACTIVE_JOB_STATUSES:
            continue
        request = last.get("request", {}) if isinstance(last.get("request"), dict) else {}
        if request.get("execution") != "queued_only":
            continue
        rows.append(
            {
                "path": path,
                "status": status,
                "event": str(last.get("event", "") or ""),
                "job_id": str(request.get("job_id", "") or path.stem),
            }
        )
    return rows


def clear_recovery_file(path: Path, backup_root: Path, project_root: Path, *, reason: str) -> None:
    payload = _load_json(path)
    if payload is None:
        return
    _copy_backup(path, backup_root, project_root)
    previous_status = str(payload.get("status", "") or "")
    previous_stage = str(payload.get("stage", "") or "")
    cleared_at = _utc_now()
    payload["previous_status"] = previous_status
    payload["previous_stage"] = previous_stage
    payload["status"] = "cleared"
    payload["stage"] = "cleared"
    payload["cleared_at"] = cleared_at
    payload["cleared_reason"] = reason
    history = payload.get("cleanup_history")
    if not isinstance(history, list):
        history = []
    history.append(
        {
            "cleared_at": cleared_at,
            "reason": reason,
            "previous_status": previous_status,
            "previous_stage": previous_stage,
        }
    )
    payload["cleanup_history"] = history
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def clear_job_file(path: Path, backup_root: Path, project_root: Path, *, reason: str) -> None:
    last = _load_last_jsonl(path) or {}
    _copy_backup(path, backup_root, project_root)
    event = {
        "ts": _utc_now(),
        "event": "job_cleared",
        "status": "cleared",
        "reason": reason,
        "previous_status": str(last.get("status", "") or last.get("event", "") or ""),
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Clear stale runtime locks left by interrupted local runs.")
    parser.add_argument("--root", default=str(PROJECT_ROOT), help="Project root. Defaults to this repository root.")
    parser.add_argument("--apply", action="store_true", help="Apply changes. Without this flag only a dry-run summary is printed.")
    parser.add_argument(
        "--reason",
        default="stale runtime lock cleanup",
        help="Reason written into cleared checkpoint/job records.",
    )
    args = parser.parse_args()

    project_root = Path(args.root).resolve()
    running_pids = _running_pids()
    recovery_files = find_stale_recovery_files(project_root, running_pids)
    job_files = find_stale_job_files(project_root)

    print(f"Mode: {'apply' if args.apply else 'dry-run'}")
    print(f"Project: {project_root}")
    print(f"Stale recovery checkpoints: {len(recovery_files)}")
    for row in recovery_files:
        print(
            "  - "
            f"{Path(row['path']).name} | status={row['status']} | stage={row['stage']} | "
            f"pid={row['pid']} | {row['symbol']} {row['timeframe']}"
        )
    print(f"Stale queued-only jobs: {len(job_files)}")
    for row in job_files:
        print(f"  - {Path(row['path']).name} | status={row['status']} | event={row['event']} | job_id={row['job_id']}")

    if not args.apply:
        print("No files changed. Re-run with --apply to clear these stale locks.")
        return 0

    backup_root = project_root / ".runtime" / "lock_cleanup" / datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_root.mkdir(parents=True, exist_ok=True)
    for row in recovery_files:
        clear_recovery_file(Path(row["path"]), backup_root, project_root, reason=args.reason)
    for row in job_files:
        clear_job_file(Path(row["path"]), backup_root, project_root, reason=args.reason)
    print(f"Backups written to: {backup_root}")
    print(f"Cleared files: recovery={len(recovery_files)} jobs={len(job_files)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
