from __future__ import annotations

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import load_config  # noqa: E402
from runtime.system_snapshot import build_system_snapshot  # noqa: E402
from stack_aliases import canonical_stack_family  # noqa: E402
from training_fingerprint import training_fingerprint  # noqa: E402


def _issue(severity: str, code: str, message: str, **extra: Any) -> dict[str, Any]:
    payload = {"severity": severity, "code": code, "message": message}
    payload.update(extra)
    return payload


def _run_powershell_json(script: str, *, timeout: float = 10.0) -> Any:
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", script],
            cwd=PROJECT_ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=max(1.0, timeout),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return None
    if proc.returncode != 0:
        return None
    raw = proc.stdout.strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def _wsl_executable() -> str:
    windir = Path(str(Path.home().drive or "C:") + "\\Windows")
    for candidate in (
        Path(str(Path.cwd().drive or "C:") + "\\Windows\\System32\\wsl.exe"),
        Path(str(Path.cwd().drive or "C:") + "\\Windows\\Sysnative\\wsl.exe"),
        windir / "System32" / "wsl.exe",
        windir / "Sysnative" / "wsl.exe",
        Path("wsl.exe"),
    ):
        if candidate.parent == Path(".") or candidate.exists():
            return str(candidate)
    return "wsl.exe"


def _active_training_processes() -> list[dict[str, Any]]:
    script = (
        "$ErrorActionPreference='SilentlyContinue'; "
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match '^(python|pythonw)\\.exe$' -and "
        "($_.CommandLine -match 'train_stack|train_model|manifest_train|recover-training|sidecar_recovery|mamba2|autonomous_auto_trainer') } | "
        "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
    )
    parsed = _run_powershell_json(script)
    if isinstance(parsed, dict):
        parsed = [parsed]
    rows: list[dict[str, Any]] = []
    for row in parsed if isinstance(parsed, list) else []:
        if not isinstance(row, dict):
            continue
        command_line = str(row.get("CommandLine", "") or "")
        if "training_readiness_check.py" in command_line or "training_preflight.py" in command_line:
            continue
        rows.append({"pid": row.get("ProcessId"), "name": row.get("Name"), "command_line": command_line[:600]})
    return rows


def _active_mt5_processes() -> list[dict[str, Any]]:
    script = (
        "$ErrorActionPreference='SilentlyContinue'; "
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -eq 'terminal64.exe' } | "
        "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
    )
    parsed = _run_powershell_json(script, timeout=5.0)
    if isinstance(parsed, dict):
        parsed = [parsed]
    rows: list[dict[str, Any]] = []
    for row in parsed if isinstance(parsed, list) else []:
        if not isinstance(row, dict):
            continue
        rows.append(
            {
                "pid": row.get("ProcessId"),
                "name": row.get("Name"),
                "command_line": str(row.get("CommandLine", "") or "")[:600],
            }
        )
    return rows


def _venv_shell_path(venv_path: str) -> str:
    venv = str(venv_path or "").replace("\\", "/").rstrip("/")
    if venv.startswith("~/"):
        venv = "$HOME/" + venv[2:]
    return venv


def _shell_path_arg(path: str) -> str:
    return f'"{path}"' if str(path).startswith("$HOME/") else shlex.quote(str(path))


def _wsl_mamba3_env_status(distro: str, venv_path: str) -> dict[str, Any]:
    venv = _venv_shell_path(venv_path)
    python_arg = _shell_path_arg(f"{venv}/bin/python")
    activate_arg = _shell_path_arg(f"{venv}/bin/activate")
    script = (
        f"test -x {python_arg} && "
        f"source {activate_arg} && "
        "python - <<'PY'\n"
        "import importlib, json, sys\n"
        "payload = {'ok': True, 'modules': {}, 'mamba3_available': False}\n"
        "for name in ('torch', 'mamba_ssm'):\n"
        "    try:\n"
        "        module = importlib.import_module(name)\n"
        "        payload['modules'][name] = {'ok': True, 'version': getattr(module, '__version__', 'installed')}\n"
        "    except Exception as exc:\n"
        "        payload['ok'] = False\n"
        "        payload['modules'][name] = {'ok': False, 'error': str(exc)}\n"
        "try:\n"
        "    mamba_ssm = importlib.import_module('mamba_ssm')\n"
        "    payload['mamba3_available'] = any(hasattr(mamba_ssm, attr) for attr in ('Mamba3',))\n"
        "    payload['ok'] = bool(payload['ok'] and payload['mamba3_available'])\n"
        "except Exception as exc:\n"
        "    payload['ok'] = False\n"
        "    payload['mamba3_error'] = str(exc)\n"
        "print(json.dumps(payload))\n"
        "sys.exit(0 if payload['ok'] else 5)\n"
        "PY"
    )
    try:
        proc = subprocess.run(
            [_wsl_executable(), "-d", str(distro or "Ubuntu-24.04"), "bash", "-lc", script],
            cwd=PROJECT_ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=25.0,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    except Exception as exc:
        return {"ok": False, "venv_path": venv_path, "error": str(exc)}
    parsed: dict[str, Any] = {}
    for line in reversed(str(proc.stdout or "").splitlines()):
        try:
            loaded = json.loads(line)
            if isinstance(loaded, dict):
                parsed = loaded
                break
        except Exception:
            continue
    return {
        "ok": bool(parsed.get("ok", False)) and proc.returncode == 0,
        "venv_path": venv_path,
        "returncode": int(proc.returncode or 0),
        "stdout_tail": str(proc.stdout or "").splitlines()[-8:],
        "stderr_tail": str(proc.stderr or "").splitlines()[-8:],
        **parsed,
    }


def _active_recovery_files(root: Path) -> list[dict[str, Any]]:
    recovery_dir = root / ".runtime" / "training_recovery"
    rows: list[dict[str, Any]] = []
    for path in sorted(recovery_dir.glob("*.json")) if recovery_dir.exists() else []:
        try:
            payload = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            payload = {}
        status = str(payload.get("status", "") or "").strip().lower()
        if status in {"completed", "registered", "cleared", "done", "finished"}:
            continue
        rows.append(
            {
                "path": str(path.resolve()),
                "status": status or "unknown",
                "stage": str(payload.get("stage", "") or ""),
                "symbol": str(payload.get("symbol", "") or ""),
                "timeframe": str(payload.get("timeframe", "") or ""),
                "updated_at": str(payload.get("updated_at", "") or ""),
            }
        )
    return rows


def _recent_running_jobs(root: Path) -> list[dict[str, Any]]:
    jobs_dir = root / ".runtime" / "jobs"
    rows: list[dict[str, Any]] = []
    if not jobs_dir.exists():
        return rows
    active_statuses = {"running", "started", "queued", "pending", "in_progress", "progress"}
    for path in sorted(jobs_dir.glob("*.jsonl"), key=lambda item: item.stat().st_mtime, reverse=True)[:40]:
        try:
            lines = [line for line in path.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip()]
            last = json.loads(lines[-1]) if lines else {}
        except Exception:
            last = {}
        status = str(last.get("status", "") or last.get("event", "") or "").strip().lower()
        if status in active_statuses:
            rows.append({"path": str(path.resolve()), "status": status, "updated_at": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")})
    return rows


def _latest_stack_manifest(root: Path, symbol: str, timeframe: str) -> str:
    manifest_dir = root / "datasets" / "manifests" / "stack_training_source"
    if not manifest_dir.exists() or not symbol or not timeframe:
        return ""
    pattern = f"{symbol}_{timeframe.upper()}_*.json"
    candidates = sorted(manifest_dir.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
    return str(candidates[0].resolve()) if candidates else ""


def _validate_date(value: str) -> bool:
    if not value:
        return True
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def _config_payload(config: Any) -> dict[str, Any]:
    try:
        payload = asdict(config)
    except TypeError:
        payload = dict(getattr(config, "__dict__", {}) or {})
    for sensitive_key in ("mt5_password", "password", "token", "api_key"):
        if sensitive_key in payload:
            payload[sensitive_key] = ""
    return payload


def run_readiness_check(root: str | Path | None = None, *, write_report: bool = True) -> dict[str, Any]:
    project_root = Path(root or PROJECT_ROOT).resolve()
    config = load_config(project_root / "config.json")

    symbols = [str(item).strip().upper() for item in list(getattr(config, "symbols", []) or []) if str(item).strip()]
    symbol = symbols[0] if symbols else ""
    timeframe = str(getattr(config, "timeframe", "") or "").strip().upper()
    family = canonical_stack_family(str(getattr(config, "stack_family", "") or ""))
    training_start = str(getattr(config, "training_start_date", "") or "").strip()
    training_end = str(getattr(config, "training_end_date", "") or "").strip()
    manifest_path = _latest_stack_manifest(project_root, symbol, timeframe)
    fingerprint = training_fingerprint(config=config, manifest_path=manifest_path or None)

    issues: list[dict[str, Any]] = []
    active_recovery = _active_recovery_files(project_root)
    active_jobs = _recent_running_jobs(project_root)
    active_training = _active_training_processes()
    active_mt5 = _active_mt5_processes()
    snapshot = build_system_snapshot(project_root)

    if not symbol:
        issues.append(_issue("error", "no_symbol_selected", "No training symbol is selected. Select exactly one symbol before training."))
    if len(symbols) > 1:
        issues.append(_issue("error", "multiple_symbols_selected", "Training stack launch expects exactly one symbol.", symbols=symbols))
    if not timeframe:
        issues.append(_issue("error", "missing_timeframe", "Timeframe is empty."))
    if not family:
        issues.append(_issue("error", "missing_stack_family", "Stack family is empty."))
    if not _validate_date(training_start) or not _validate_date(training_end):
        issues.append(_issue("error", "invalid_training_dates", "Training dates must use YYYY-MM-DD format.", start=training_start, end=training_end))
    elif training_start and training_end and date.fromisoformat(training_end) < date.fromisoformat(training_start):
        issues.append(_issue("error", "training_end_before_start", "Training end date is earlier than training start date.", start=training_start, end=training_end))
    if not manifest_path:
        issues.append(
            _issue(
                "warning",
                "no_cached_stack_manifest",
                "No cached stack-training source manifest was found for the selected symbol/timeframe. Training can create one, but startup will take longer.",
                symbol=symbol,
                timeframe=timeframe,
            )
        )
    if bool(getattr(config, "auto_resume_training_after_crash", False)):
        issues.append(_issue("error", "auto_resume_training_enabled", "Training auto-resume is enabled. Use explicit resume/recovery before starting a fresh run."))
    if active_recovery:
        issues.append(
            _issue(
                "error",
                "active_training_recovery_checkpoint",
                "An interrupted training checkpoint exists. Resume/repair or clear it before starting a fresh run.",
                checkpoints=active_recovery,
            )
        )
    if active_jobs:
        issues.append(_issue("warning", "recent_running_job_file", "A recent job JSONL still looks active. Verify the worker before starting another run.", jobs=active_jobs))
    if active_training:
        issues.append(_issue("warning", "active_training_process", "A Python training-like process is already running.", processes=active_training))

    quality = {
        "sequence_length": int(getattr(config, "sequence_length", 0) or 0),
        "hidden_size": int(getattr(config, "sequence_hidden_size", 0) or 0),
        "epochs": int(getattr(config, "sequence_epochs", 0) or 0),
        "sequence_train_max_samples": int(getattr(config, "sequence_train_max_samples", 0) or 0),
        "foundation_max_windows": int(getattr(config, "next_gen_foundation_max_windows", 0) or 0),
        "gpu_batch": int(getattr(config, "sequence_gpu_batch_size", 0) or 0),
        "cpu_batch": int(getattr(config, "sequence_cpu_batch_size", 0) or 0),
        "batch": int(getattr(config, "sequence_batch_size", 0) or 0),
        "amp": bool(getattr(config, "sequence_use_amp", False)),
        "pin_memory": bool(getattr(config, "sequence_pin_memory", False)),
        "num_workers": int(getattr(config, "sequence_num_workers", 0) or 0),
        "prefetch_factor": int(getattr(config, "sequence_prefetch_factor", 0) or 0),
        "persistent_workers": bool(getattr(config, "sequence_persistent_workers", False)),
    }
    if quality["epochs"] < 4:
        issues.append(_issue("warning", "epochs_low", "Epoch count is very low for a quality run.", epochs=quality["epochs"]))
    if not quality["amp"]:
        issues.append(_issue("warning", "amp_disabled", "AMP is disabled; CUDA training will usually be slower."))
    if not quality["pin_memory"]:
        issues.append(_issue("warning", "pin_memory_disabled", "pin_memory is disabled; CUDA input transfer may be slower."))
    if quality["num_workers"] < 1:
        issues.append(_issue("warning", "dataloader_workers_zero", "DataLoader workers are 0; GPU may wait on CPU loading."))
    if quality["num_workers"] > 4:
        issues.append(_issue("warning", "dataloader_workers_high", "DataLoader workers above 4 can destabilize desktop runs."))
    if quality["num_workers"] > 0 and quality["prefetch_factor"] < 2:
        issues.append(_issue("warning", "prefetch_low", "prefetch_factor should be at least 2 when workers are enabled."))
    if quality["num_workers"] > 0 and not quality["persistent_workers"]:
        issues.append(_issue("warning", "persistent_workers_disabled", "persistent_workers should stay enabled for repeated epochs."))
    if quality["gpu_batch"] < quality["batch"]:
        issues.append(_issue("warning", "gpu_batch_smaller_than_batch", "GPU batch is smaller than base batch."))
    if quality["gpu_batch"] > 256:
        issues.append(_issue("warning", "gpu_batch_aggressive", "GPU batch above 256 can cause OOM on desktop GPUs."))
    if quality["sequence_length"] < 96:
        issues.append(_issue("warning", "sequence_length_short", "Sequence length below 96 may weaken M15 multi-timeframe context."))
    if quality["sequence_train_max_samples"] and quality["sequence_train_max_samples"] < 30000:
        issues.append(_issue("warning", "max_samples_low", "sequence_train_max_samples below 30000 is usually thin for quality."))
    if quality["foundation_max_windows"] < 96:
        issues.append(_issue("warning", "foundation_windows_low", "foundation_max_windows below 96 can underuse foundation context."))
    if quality["foundation_max_windows"] > 512:
        issues.append(_issue("warning", "foundation_windows_high", "foundation_max_windows above 512 can add time with limited benefit."))

    gpu = snapshot.get("gpu", {}) if isinstance(snapshot.get("gpu"), dict) else {}
    if not gpu.get("available"):
        issues.append(_issue("warning", "gpu_unavailable", "nvidia-smi did not report an available NVIDIA GPU.", detail=str(gpu.get("error", "") or "")))
    else:
        for index, gpu_item in enumerate(gpu.get("gpus", []) if isinstance(gpu.get("gpus"), list) else []):
            if not isinstance(gpu_item, dict):
                continue
            memory_used_pct = float(gpu_item.get("memory_used_pct", 0.0) or 0.0)
            utilization = float(gpu_item.get("utilization_pct", 0.0) or 0.0)
            if memory_used_pct >= 80.0:
                issues.append(_issue("error", "gpu_memory_busy", "GPU memory is already heavily used.", gpu_index=index, memory_used_pct=memory_used_pct))
            elif memory_used_pct >= 55.0 or utilization >= 80.0:
                issues.append(_issue("warning", "gpu_busy", "GPU is already busy; training may be slow or unstable.", gpu_index=index, memory_used_pct=memory_used_pct, utilization_pct=utilization))

    mamba2_context = family == "mamba2_ssd_lab" or "mamba2" in str(getattr(config, "experimental_foundation_runtime", "") or "").lower()
    bridge = snapshot.get("mamba2_bridge", {}) if isinstance(snapshot.get("mamba2_bridge"), dict) else {}
    if mamba2_context and not bool(getattr(config, "wsl_mamba2_bridge_enabled", False)):
        issues.append(_issue("error", "mamba2_bridge_disabled", "Mamba-2 family/runtime requires WSL bridge enabled."))
    if mamba2_context and bool(getattr(config, "wsl_mamba2_bridge_enabled", False)) and bridge.get("port_open") and not bridge.get("ready"):
        issues.append(_issue("warning", "mamba2_bridge_not_ready", "Mamba-2 bridge port is open but health is not ready."))
    if family != "mamba2_ssd_lab" and bool(getattr(config, "wsl_mamba2_train_sidecar", False)):
        issues.append(_issue("warning", "mamba2_sidecar_on_for_non_mamba2", "Mamba-2 training sidecar is enabled outside mamba2_ssd_lab."))

    mamba3_context = (
        family == "mamba3_lab"
        or "mamba3" in str(getattr(config, "experimental_foundation_runtime", "") or "").lower()
        or "mamba3" in str(getattr(config, "selected_stack_scenario", "") or "").lower()
    )
    mamba3_env: dict[str, Any] = {}
    if mamba3_context:
        if not bool(getattr(config, "linux_mamba3_bridge_enabled", False)):
            issues.append(_issue("error", "mamba3_bridge_disabled", "Mamba-3 scenarios require Linux Mamba-3 bridge enabled."))
        configured_venv = str(getattr(config, "linux_mamba3_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot")
        distro = str(getattr(config, "linux_mamba3_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04")
        configured_status = _wsl_mamba3_env_status(distro, configured_venv)
        fallback_status: dict[str, Any] = {}
        if not bool(configured_status.get("ok", False)) and configured_venv.replace("\\", "/").rstrip("/") != "~/.venvs/mamba2_bot":
            fallback_status = _wsl_mamba3_env_status(distro, "~/.venvs/mamba2_bot")
        mamba3_env = {"configured": configured_status}
        if fallback_status:
            mamba3_env["fallback"] = fallback_status
        if bool(configured_status.get("ok", False)):
            pass
        elif bool(fallback_status.get("ok", False)):
            issues.append(
                _issue(
                    "warning",
                    "mamba3_configured_venv_missing_using_fallback",
                    "Configured Mamba-3 venv is not usable, but ~/.venvs/mamba2_bot has torch/mamba_ssm/Mamba3 and can be used as fallback.",
                    configured_venv=configured_venv,
                    fallback_venv="~/.venvs/mamba2_bot",
                )
            )
        else:
            issues.append(
                _issue(
                    "error",
                    "mamba3_runtime_unavailable",
                    "Mamba-3 WSL runtime is not ready. The venv must contain torch, mamba_ssm and Mamba3.",
                    configured_venv=configured_venv,
                    configured_status=configured_status,
                    fallback_status=fallback_status,
                )
            )

    free = shutil.disk_usage(project_root).free
    free_gb = round(free / (1024 ** 3), 2)
    if free_gb < 5:
        issues.append(_issue("error", "disk_space_low", "Less than 5 GB free on the project drive.", free_gb=free_gb))
    elif free_gb < 15:
        issues.append(_issue("warning", "disk_space_tight", "Less than 15 GB free on the project drive.", free_gb=free_gb))

    error_count = sum(1 for item in issues if item["severity"] == "error")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")
    status = "blocked" if error_count else ("review" if warning_count else "ready")
    report_path = project_root / ".runtime" / "audits" / "training_readiness_latest.json"
    payload = {
        "schema_version": "training_readiness_v1",
        "status": status,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "project_root": str(project_root),
        "symbol": symbol,
        "timeframe": timeframe,
        "family": family,
        "training_period": {"start": training_start, "end": training_end},
        "source_manifest_path": manifest_path,
        "training_fingerprint": fingerprint,
        "quality_parameters": quality,
        "gpu": gpu,
        "active_mt5_processes": active_mt5,
        "active_training_processes": active_training,
        "active_running_jobs": active_jobs,
        "active_recovery_checkpoints": active_recovery,
        "system_snapshot": snapshot,
        "mamba3_runtime": mamba3_env,
        "config": _config_payload(config),
        "issues": issues,
        "error_count": error_count,
        "warning_count": warning_count,
        "report_path": str(report_path.resolve()),
    }
    if write_report:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return payload


def format_readiness_summary(payload: dict[str, Any], *, max_issues: int = 8) -> str:
    status = str(payload.get("status", "unknown") or "unknown").upper()
    symbol = payload.get("symbol", "-") or "-"
    timeframe = payload.get("timeframe", "-") or "-"
    family = payload.get("family", "-") or "-"
    period = payload.get("training_period", {}) if isinstance(payload.get("training_period"), dict) else {}
    lines = [
        f"Training readiness: {status}",
        f"Target: {symbol} {timeframe} | family={family} | period={period.get('start', '-') or '-'}..{period.get('end', '-') or '-'}",
        f"Issues: errors={payload.get('error_count', 0)} | warnings={payload.get('warning_count', 0)}",
    ]
    gpu = payload.get("gpu", {}) if isinstance(payload.get("gpu"), dict) else {}
    if gpu.get("available"):
        for gpu_item in gpu.get("gpus", []) if isinstance(gpu.get("gpus"), list) else []:
            if isinstance(gpu_item, dict):
                lines.append(
                    "GPU: "
                    f"{gpu_item.get('name', '-')} | util={gpu_item.get('utilization_pct', '-')}% | "
                    f"mem={gpu_item.get('memory_used_mb', '-')}/{gpu_item.get('memory_total_mb', '-')} MB "
                    f"({gpu_item.get('memory_used_pct', '-')}%)"
                )
    else:
        lines.append(f"GPU: unavailable | {gpu.get('error', '-')}")
    if payload.get("source_manifest_path"):
        lines.append(f"Latest source manifest: {payload.get('source_manifest_path')}")
    issues = [item for item in payload.get("issues", []) if isinstance(item, dict)]
    for item in issues[:max_issues]:
        lines.append(f"- {str(item.get('severity', '')).upper()}: {item.get('code', '-')} | {item.get('message', '-')}")
    if len(issues) > max_issues:
        lines.append(f"- ... {len(issues) - max_issues} more issue(s) in JSON report")
    if payload.get("report_path"):
        lines.append(f"Report: {payload.get('report_path')}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check whether the platform is ready to start a new training run.")
    parser.add_argument("--root", default=str(PROJECT_ROOT), help="Project root. Defaults to this repository root.")
    parser.add_argument("--json", action="store_true", help="Print full JSON payload.")
    parser.add_argument("--fail-on-warning", action="store_true", help="Return non-zero when warnings are present.")
    args = parser.parse_args()
    payload = run_readiness_check(Path(args.root), write_report=True)
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        print(format_readiness_summary(payload))
    if int(payload.get("error_count", 0) or 0) > 0:
        return 2
    if args.fail_on_warning and int(payload.get("warning_count", 0) or 0) > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
