from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


def _read_json(path: Path, default: Any) -> Any:
    try:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _read_json_text(text: str, default: Any) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return default


def terminal_processes() -> list[dict[str, Any]]:
    if sys.platform != "win32":
        return []
    command = (
        "Get-CimInstance Win32_Process -Filter \"name='terminal64.exe'\" | "
        "Select-Object ProcessId,ExecutablePath,CommandLine | ConvertTo-Json -Depth 3"
    )
    try:
        completed = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except Exception:
        return []
    if completed.returncode != 0 or not str(completed.stdout or "").strip():
        return []
    payload = _read_json_text(completed.stdout, [])
    if isinstance(payload, dict):
        return [payload]
    return list(payload or []) if isinstance(payload, list) else []


def _root_of_executable(path: str) -> str:
    text = str(path or "").strip()
    if not text:
        return ""
    try:
        return str(Path(text).resolve().parent)
    except Exception:
        return str(Path(text).parent)


def _verdict(errors: list[str], warnings: list[str]) -> str:
    if errors:
        return "blocked"
    if warnings:
        return "review"
    return "passed"


def mt5_ipc_probe(*, terminal_path: str, timeout_seconds: float = 90.0) -> dict[str, Any]:
    script = f"""
import json
import MetaTrader5 as mt5
path = {terminal_path!r}
payload = {{"ok": False, "last_error": None, "terminal_connected": None, "terminal_path": ""}}
try:
    try:
        mt5.shutdown()
    except Exception:
        pass
    ok = bool(mt5.initialize(path=path))
    payload["ok"] = ok
    payload["last_error"] = mt5.last_error()
    if ok:
        info = mt5.terminal_info()
        payload["terminal_connected"] = bool(getattr(info, "connected", False)) if info is not None else None
        payload["terminal_path"] = str(getattr(info, "path", "") or "") if info is not None else ""
finally:
    try:
        mt5.shutdown()
    except Exception:
        pass
print(json.dumps(payload, ensure_ascii=False, default=str))
"""
    try:
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(Path(__file__).resolve().parents[1]),
            capture_output=True,
            text=True,
            timeout=max(5.0, float(timeout_seconds or 90.0)),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "ipc_probe_timeout", "timeout_seconds": timeout_seconds}
    except Exception as exc:
        return {"ok": False, "error": f"ipc_probe_exception:{exc.__class__.__name__}:{exc}"}
    payload = _read_json_text(str(completed.stdout or "").strip(), {})
    if not isinstance(payload, dict):
        payload = {}
    payload["returncode"] = completed.returncode
    if completed.returncode != 0:
        payload["stderr"] = str(completed.stderr or "").strip()[:1000]
    return payload


def mt5_preflight(
    *,
    project_root: str | Path,
    terminal_path: str = "",
    config_path: str | Path = "config.json",
    strict_for_job: bool = True,
    ipc_probe: bool = False,
    ipc_probe_timeout_seconds: float = 90.0,
) -> dict[str, Any]:
    root = Path(project_root).resolve()
    config = _read_json(root / str(config_path), {})
    configured_terminal = str(terminal_path or config.get("terminal_path", "") or "").strip()
    target = Path(configured_terminal) if configured_terminal else Path()
    target_root = _root_of_executable(str(target))
    processes = terminal_processes()
    errors: list[str] = []
    warnings: list[str] = []
    if not configured_terminal:
        errors.append("terminal_path_missing")
    elif not target.is_file():
        errors.append(f"terminal_executable_missing:{configured_terminal}")
    root_counts: dict[str, int] = {}
    for process in processes:
        process_root = _root_of_executable(str(process.get("ExecutablePath", "") or ""))
        if process_root:
            root_counts[process_root] = root_counts.get(process_root, 0) + 1
    target_processes = [
        process
        for process in processes
        if _root_of_executable(str(process.get("ExecutablePath", "") or "")).lower() == target_root.lower()
    ]
    config_processes = [
        process
        for process in target_processes
        if "/config:" in str(process.get("CommandLine", "") or "").lower()
    ]
    if len(processes) > 1:
        warnings.append(f"multiple_terminal_processes:{len(processes)}")
    duplicate_roots = {root_path: count for root_path, count in root_counts.items() if count > 1}
    if duplicate_roots:
        warnings.append(f"duplicate_terminal_roots:{len(duplicate_roots)}")
    if strict_for_job and len(target_processes) > 1:
        errors.append(f"target_terminal_root_has_multiple_processes:{len(target_processes)}")
    elif len(target_processes) > 1:
        warnings.append(f"target_terminal_root_has_multiple_processes:{len(target_processes)}")
    if strict_for_job and config_processes:
        errors.append(f"target_terminal_has_running_config_process:{len(config_processes)}")
    elif config_processes:
        warnings.append(f"target_terminal_has_running_config_process:{len(config_processes)}")
    ipc_report: dict[str, Any] = {}
    if ipc_probe and configured_terminal and target.is_file() and not errors:
        ipc_report = mt5_ipc_probe(terminal_path=configured_terminal, timeout_seconds=ipc_probe_timeout_seconds)
        if not bool(ipc_report.get("ok", False)):
            errors.append(f"mt5_ipc_probe_failed:{ipc_report.get('last_error', ipc_report.get('error', 'unknown'))}")
        elif ipc_report.get("terminal_connected") is False:
            warnings.append("mt5_ipc_probe_terminal_not_connected")
    return {
        "schema_version": "mt5_preflight_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "verdict": _verdict(errors, warnings),
        "strict_for_job": bool(strict_for_job),
        "terminal_path": configured_terminal,
        "target_root": target_root,
        "process_count": len(processes),
        "target_process_count": len(target_processes),
        "target_config_process_count": len(config_processes),
        "root_counts": root_counts,
        "errors": errors,
        "warnings": warnings,
        "ipc_probe": ipc_report,
        "processes": processes,
    }
