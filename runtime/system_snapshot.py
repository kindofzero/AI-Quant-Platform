from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
import socket
import subprocess
from typing import Any
from urllib.request import urlopen


NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(path: Path, default: Any) -> Any:
    try:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return default


def _run_command(command: list[str], *, timeout_seconds: float = 3.0) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=max(0.5, float(timeout_seconds)),
            creationflags=NO_WINDOW,
        )
        return {
            "ok": completed.returncode == 0,
            "returncode": completed.returncode,
            "stdout": completed.stdout.strip(),
            "stderr": completed.stderr.strip(),
        }
    except FileNotFoundError:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": "command_not_found"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "returncode": -2, "stdout": "", "stderr": "timeout"}
    except Exception as exc:
        return {"ok": False, "returncode": -3, "stdout": "", "stderr": str(exc)}


def _wsl_executable() -> str:
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    for candidate in (
        windir / "System32" / "wsl.exe",
        windir / "Sysnative" / "wsl.exe",
        Path("wsl.exe"),
    ):
        if candidate.parent == Path(".") or candidate.exists():
            return str(candidate)
    return "wsl.exe"


def _port_open(host: str, port: int, *, timeout_seconds: float = 0.35) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=max(0.05, timeout_seconds)):
            return True
    except OSError:
        return False


def _tasklist_processes(image_names: list[str]) -> dict[str, Any]:
    processes: list[dict[str, Any]] = []
    for image in image_names:
        result = _run_command(["tasklist", "/FO", "CSV", "/NH", "/FI", f"IMAGENAME eq {image}"], timeout_seconds=2.0)
        if not result.get("ok"):
            continue
        rows = csv.reader(result.get("stdout", "").splitlines())
        for row in rows:
            if len(row) < 5 or row[0].upper() == "INFO:":
                continue
            memory_raw = "".join(re.findall(r"\d+", row[4]))
            try:
                memory_mb = round(float(memory_raw) / 1024.0, 1)
            except ValueError:
                memory_mb = 0.0
            processes.append(
                {
                    "image": row[0],
                    "pid": row[1],
                    "session": row[2],
                    "session_number": row[3],
                    "memory_mb": memory_mb,
                }
            )
    return {
        "count": len(processes),
        "memory_mb": round(sum(float(item.get("memory_mb", 0.0) or 0.0) for item in processes), 1),
        "items": processes[:30],
    }


def _wsl_status() -> dict[str, Any]:
    result = _run_command([_wsl_executable(), "-l", "-v"], timeout_seconds=3.0)
    distros: list[dict[str, str]] = []
    if result.get("stdout"):
        for line in str(result["stdout"]).splitlines():
            clean = " ".join(line.replace("\x00", "").strip().split())
            if not clean or clean.upper().startswith("NAME "):
                continue
            active = clean.startswith("*")
            if active:
                clean = clean[1:].strip()
            parts = clean.split()
            if len(parts) >= 3:
                distros.append({"name": parts[0], "state": parts[1], "version": parts[2], "default": str(active).lower()})
    return {
        "ok": bool(result.get("ok")),
        "distros": distros,
        "running": [item for item in distros if item.get("state", "").lower() == "running"],
        "error": "" if result.get("ok") else result.get("stderr", ""),
    }


def _bridge_status(host: str, port: int) -> dict[str, Any]:
    open_now = _port_open(host, port)
    payload: dict[str, Any] = {"host": host, "port": port, "port_open": open_now, "ready": False}
    if not open_now:
        return payload
    try:
        with urlopen(f"http://{host}:{port}/health", timeout=1.25) as response:
            health = json.loads(response.read().decode("utf-8"))
        if isinstance(health, dict):
            payload.update({"ready": bool(health.get("ready") or health.get("service")), "health": health})
    except Exception as exc:
        payload.update({"error": str(exc)})
    return payload


def _bridge_launcher_processes(port: int) -> dict[str, Any]:
    if os.name != "nt":
        return {"count": 0, "items": []}
    port_pattern = f"--port {int(port)}"
    ps_script = (
        "$ErrorActionPreference='SilentlyContinue'; "
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -eq 'wsl.exe' -and $_.CommandLine -like '*serving.mamba2_wsl.server*' "
        f"-and $_.CommandLine -like '*{port_pattern}*' }} | "
        "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
    )
    result = _run_command(["powershell.exe", "-NoProfile", "-Command", ps_script], timeout_seconds=3.0)
    if not result.get("ok") or not str(result.get("stdout", "")).strip():
        return {"count": 0, "items": []}
    try:
        parsed = json.loads(str(result.get("stdout", "")).strip())
    except Exception:
        return {"count": 0, "items": []}
    rows = parsed if isinstance(parsed, list) else [parsed]
    items: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        command_line = str(row.get("CommandLine", "") or "")
        if len(command_line) > 220:
            command_line = command_line[:217] + "..."
        items.append(
            {
                "pid": row.get("ProcessId", ""),
                "name": row.get("Name", ""),
                "command_line": command_line,
            }
        )
    return {"count": len(items), "items": items[:10]}


def _gpu_status() -> dict[str, Any]:
    result = _run_command(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu",
            "--format=csv,noheader,nounits",
        ],
        timeout_seconds=3.0,
    )
    if not result.get("ok"):
        return {"available": False, "error": result.get("stderr", "")}
    gpus: list[dict[str, Any]] = []
    for line in str(result.get("stdout", "")).splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 5:
            continue
        try:
            used = float(parts[1])
            total = float(parts[2])
            util = float(parts[3])
            temp = float(parts[4])
        except ValueError:
            continue
        gpus.append(
            {
                "name": parts[0],
                "memory_used_mb": used,
                "memory_total_mb": total,
                "memory_used_pct": round((used / total * 100.0), 1) if total else 0.0,
                "utilization_pct": util,
                "temperature_c": temp,
            }
        )
    return {"available": bool(gpus), "gpus": gpus}


def _latest_job(project_root: Path) -> dict[str, Any] | None:
    jobs_root = project_root / ".runtime" / "jobs"
    if not jobs_root.exists():
        return None
    paths = sorted(jobs_root.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not paths:
        return None
    path = paths[0]
    last_line = ""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        last_line = lines[-1] if lines else ""
    except Exception:
        last_line = ""
    event: dict[str, Any] = {}
    if last_line:
        try:
            parsed = json.loads(last_line)
            if isinstance(parsed, dict):
                event = parsed
        except Exception:
            event = {}
    return {"job_id": path.stem, "path": str(path), "last_event": event}


def _active_model(project_root: Path) -> dict[str, Any]:
    session = _read_json(project_root / "ui_session_state.json", {})
    config = _read_json(project_root / "config.json", {})
    variables = session.get("variables", {}) if isinstance(session, dict) else {}
    if not isinstance(variables, dict):
        variables = {}
    symbol = str((config.get("symbols") or [""])[0] if isinstance(config, dict) and config.get("symbols") else variables.get("selected_symbol_var", "") or "").strip()
    timeframe = str(config.get("timeframe", "") if isinstance(config, dict) else variables.get("timeframe_var", "") or "").strip()
    family = str(config.get("stack_family", "") if isinstance(config, dict) else variables.get("stack_family_var", "") or "").strip()
    scenario = str(config.get("selected_stack_scenario", "") if isinstance(config, dict) else variables.get("stack_scenario_var", "") or "").strip()
    status_path = project_root / "models" / "catalog" / family / f"{symbol}_{timeframe}_stack_status.json"
    status = _read_json(status_path, {}) if family and symbol and timeframe else {}
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "family": family,
        "scenario": scenario,
        "status_path": str(status_path) if status_path.exists() else "",
        "status": status.get("status", "") if isinstance(status, dict) else "",
        "trained_at": status.get("trained_at", "") if isinstance(status, dict) else "",
        "model_id": status.get("model_id", status.get("model_number", "")) if isinstance(status, dict) else "",
    }


def build_system_snapshot(project_root: str | Path | None = None, *, bridge_host: str = "127.0.0.1", bridge_port: int = 8765) -> dict[str, Any]:
    root = Path(project_root or Path.cwd()).resolve()
    python_processes = _tasklist_processes(["python.exe", "pythonw.exe", "py.exe"])
    wsl_processes = _tasklist_processes(["wsl.exe", "wslhost.exe", "vmmemWSL.exe"])
    bridge_status = _bridge_status(bridge_host, int(bridge_port))
    bridge_status["launchers"] = _bridge_launcher_processes(int(bridge_port))
    return {
        "status": "ok",
        "time": utc_now_iso(),
        "project_root": str(root),
        "processes": {
            "python": python_processes,
            "wsl": wsl_processes,
        },
        "wsl": _wsl_status(),
        "mamba2_bridge": bridge_status,
        "gpu": _gpu_status(),
        "active_model": _active_model(root),
        "latest_job": _latest_job(root),
    }
