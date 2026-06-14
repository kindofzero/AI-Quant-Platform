from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from quality_gates import score_distribution_gate
from runtime.mt5_preflight import mt5_preflight
from runtime.quality_guard import JobResult, LocalJobStore, utc_now_iso
from training.experiment_leaderboard import ExperimentLeaderboard


OUTPUT_AUDIT_PATTERNS = ("*.csv", "*.json", "*.html", "*.md")
EXPECTED_DYNAMIC_SCORE_MARKERS = ("school_ev_score", "school_ev_lcb", "school_risk_multiplier")


def _read_json(path: Path, default: Any) -> Any:
    try:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _output_file_snapshot(root: Path) -> dict[str, dict[str, Any]]:
    outputs = root / "outputs"
    if not outputs.exists():
        return {}
    rows: dict[str, dict[str, Any]] = {}
    for pattern in OUTPUT_AUDIT_PATTERNS:
        for path in outputs.rglob(pattern):
            if not path.is_file():
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            rows[str(path.resolve())] = {"mtime_ns": int(stat.st_mtime_ns), "size": int(stat.st_size)}
    return rows


def _changed_output_files(before: dict[str, dict[str, Any]], after: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path, current in sorted(after.items()):
        previous = before.get(path)
        if previous == current:
            continue
        change = "created" if previous is None else "modified"
        rows.append({"path": path, "change": change, "before": previous, "after": current})
    return rows


def _norm_date_token(value: Any) -> str:
    return str(value or "").replace("-", "").replace("/", "").strip()


def _expected_output_tokens(payload: dict[str, Any]) -> list[str]:
    tokens: list[str] = []
    for key in ("expected_model_id", "symbol", "timeframe"):
        value = str(payload.get(key, "") or "").strip()
        if value:
            tokens.append(value)
    for key in ("start_date", "end_date"):
        value = _norm_date_token(payload.get(key))
        if value:
            tokens.append(value)
    school_risk = str(payload.get("school_risk_multiplier", "") or "").strip().lower()
    if school_risk in {"on", "off"}:
        tokens.append(f"schoolrisk_{school_risk}")
    regime_ev = str(payload.get("regime_ev_filter", "") or "").strip().lower()
    if regime_ev in {"on", "off"}:
        tokens.append(f"ev{regime_ev}")
    return tokens


def _unexpected_changed_outputs(changed_outputs: list[dict[str, Any]], payload: dict[str, Any]) -> list[str]:
    tokens = [token.lower() for token in _expected_output_tokens(payload)]
    if not tokens:
        return []
    unexpected: list[str] = []
    for row in changed_outputs:
        path = Path(str(row.get("path", "") or ""))
        name = path.name.lower()
        if name.startswith("deployable_m1_history_warmup_") or name.startswith("locked_protocol_validation_"):
            continue
        if not all(token in name for token in tokens):
            unexpected.append(path.name)
    return unexpected


def _expected_dynamic_score_columns(frame: pd.DataFrame, *, file_name: str = "") -> list[str]:
    if "schoolrisk_on" not in str(file_name or "").lower():
        return []
    columns: list[str] = []
    for column in frame.columns:
        lower = str(column).lower()
        if any(marker in lower for marker in EXPECTED_DYNAMIC_SCORE_MARKERS):
            columns.append(str(column))
    return columns


def _score_distribution_reports(changed_outputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    for row in changed_outputs:
        path = Path(str(row.get("path", "") or ""))
        if not path.name.endswith("_trades.csv") or not path.is_file():
            continue
        try:
            frame = pd.read_csv(path)
            expected = _expected_dynamic_score_columns(frame, file_name=path.name)
            report = score_distribution_gate(frame, expected_dynamic_columns=expected)
            report["path"] = str(path)
            report["name"] = path.name
            report["expected_dynamic_columns"] = expected
        except Exception as exc:
            report = {
                "schema_version": "score_distribution_gate_v1",
                "verdict": "blocked",
                "deployable": False,
                "review_required": True,
                "errors": [f"score_distribution_exception:{exc.__class__.__name__}:{exc}"],
                "warnings": [],
                "path": str(path),
                "name": path.name,
                "expected_dynamic_columns": [],
            }
        reports.append(report)
    return reports


@dataclass(slots=True)
class JobWorker:
    """Small local worker for queued API jobs.

    Phase 4 intentionally keeps heavy trading operations behind explicit
    adapters. This worker can already execute safe maintenance jobs and gives
    backtest/training requests a clear status instead of silently doing nothing.
    """

    project_root: Path

    @classmethod
    def from_root(cls, project_root: str | Path | None = None) -> "JobWorker":
        return cls(Path(project_root or Path.cwd()).resolve())

    @property
    def jobs_root(self) -> Path:
        return self.project_root / ".runtime" / "jobs"

    @property
    def store(self) -> LocalJobStore:
        return LocalJobStore(self.jobs_root)

    def _queued_requests(self) -> list[tuple[str, Path, dict[str, Any]]]:
        if not self.jobs_root.exists():
            return []
        rows: list[tuple[str, Path, dict[str, Any]]] = []
        for path in sorted(self.jobs_root.glob("*_request.json")):
            request = _read_json(path, {})
            if not isinstance(request, dict):
                continue
            if str(request.get("status", "") or "").lower() not in {"queued", "pending"}:
                continue
            job_id = str(request.get("job_id", "") or path.name.removesuffix("_request.json"))
            rows.append((job_id, path, request))
        rows.sort(key=lambda item: str(item[2].get("created_at", "") or ""))
        return rows

    def process_once(self, *, limit: int = 1) -> dict[str, Any]:
        processed: list[dict[str, Any]] = []
        for job_id, request_path, request in self._queued_requests()[: max(1, int(limit or 1))]:
            processed.append(self._process_request(job_id, request_path, request))
        return {"status": "idle" if not processed else "processed", "processed": processed, "count": len(processed)}

    def process_job(self, job_id: str) -> dict[str, Any]:
        safe_id = str(job_id or "").strip()
        if not safe_id:
            return {"status": "missing_job_id", "processed": [], "count": 0}
        request_path = self.jobs_root / f"{safe_id}_request.json"
        request = _read_json(request_path, {})
        if not isinstance(request, dict) or not request:
            return {"status": "job_not_found", "job_id": safe_id, "processed": [], "count": 0}
        if str(request.get("status", "") or "").lower() not in {"queued", "pending"}:
            return {
                "status": "job_not_queued",
                "job_id": safe_id,
                "job_status": str(request.get("status", "") or ""),
                "processed": [],
                "count": 0,
            }
        processed = self._process_request(safe_id, request_path, request)
        return {"status": "processed", "processed": [processed], "count": 1}

    def run_forever(self, *, poll_seconds: float = 2.0, limit_per_tick: int = 1) -> None:
        while True:
            self.process_once(limit=limit_per_tick)
            time.sleep(max(0.25, float(poll_seconds or 2.0)))

    def _process_request(self, job_id: str, request_path: Path, request: dict[str, Any]) -> dict[str, Any]:
        kind = str(request.get("kind", "job") or "job").lower()
        started_at = utc_now_iso()
        request["status"] = "running"
        request["started_at"] = started_at
        _write_json(request_path, request)
        self.store.write_event(job_id, {"event": "job_start", "status": "running", "kind": kind})
        try:
            payload = self._execute_kind(job_id=job_id, kind=kind, request=request)
            status = str(payload.pop("status", "finished") or "finished")
            result = JobResult(
                job_id=job_id,
                kind=kind,
                status=status,
                started_at=started_at,
                finished_at=utc_now_iso(),
                payload=payload,
            )
            request["status"] = status
            request["finished_at"] = result.finished_at
            _write_json(request_path, request)
            self.store.write_event(job_id, {"event": "job_finish", "status": status, "kind": kind})
            self.store.write_result(result)
            return {"job_id": job_id, "kind": kind, "status": status}
        except Exception as exc:
            finished_at = utc_now_iso()
            request["status"] = "failed"
            request["finished_at"] = finished_at
            request["error"] = str(exc)
            _write_json(request_path, request)
            self.store.write_event(job_id, {"event": "job_error", "status": "failed", "kind": kind, "error": str(exc)})
            self.store.write_result(
                JobResult(
                    job_id=job_id,
                    kind=kind,
                    status="failed",
                    started_at=started_at,
                    finished_at=finished_at,
                    payload={},
                    error=str(exc),
                )
            )
            return {"job_id": job_id, "kind": kind, "status": "failed", "error": str(exc)}

    def _execute_kind(self, *, job_id: str, kind: str, request: dict[str, Any]) -> dict[str, Any]:
        if kind in {"noop", "ping"}:
            return {"status": "finished", "message": "Worker smoke job completed.", "request": request}
        if kind == "refresh_registry":
            ExperimentLeaderboard(self.project_root).rebuild()
            return {"status": "finished", "message": "Experiment registry rebuilt."}
        if kind == "backtest":
            return self._run_python_backtest_subprocess(job_id=job_id, request=request)
        if kind == "mt5_backtest":
            return self._run_mt5_backtest_subprocess(job_id=job_id, request=request)
        if kind == "training_run":
            return self._run_training_subprocess(job_id=job_id, request=request)
        return {"status": "unsupported_kind", "message": f"No worker adapter registered for kind={kind!r}.", "request": request}

    def _run_command_subprocess(
        self,
        *,
        job_id: str,
        command: list[str],
        payload: dict[str, Any],
        request: dict[str, Any],
    ) -> dict[str, Any]:
        if not bool(payload.get("allow_concurrent_project_processes", False)):
            external_processes = self._active_project_mutating_processes()
            if external_processes:
                cleanroom_required = bool(payload.get("cleanroom_required") or payload.get("cleanroom_rerun_of_plan"))
                self.store.write_event(
                    job_id,
                    {
                        "event": "process_isolation_block",
                        "status": "queued" if cleanroom_required else "failed",
                        "external_process_count": len(external_processes),
                    },
                )
                return {
                    "status": "queued" if cleanroom_required else "failed",
                    "message": "Project mutating process is already running; job was not launched to protect output integrity.",
                    "external_project_processes": external_processes,
                    "request": request,
                }
        log_path = self.jobs_root / f"{job_id}_process.log"
        self.store.write_event(job_id, {"event": "process_start", "status": "running", "command": command})
        timeout = payload.get("timeout_seconds", payload.get("timeout-seconds"))
        timeout_value = float(timeout) if timeout not in (None, "") else None
        if timeout_value is not None and timeout_value <= 0:
            timeout_value = None
        before_outputs = _output_file_snapshot(self.project_root)
        completed = subprocess.run(
            command,
            cwd=self.project_root,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout_value,
            check=False,
        )
        after_outputs = _output_file_snapshot(self.project_root)
        changed_outputs = _changed_output_files(before_outputs, after_outputs)
        contamination_warnings: list[str] = []
        unexpected_outputs = _unexpected_changed_outputs(changed_outputs, payload)
        if unexpected_outputs:
            contamination_warnings.append(f"unexpected_output_changed:{len(unexpected_outputs)}")
        if completed.returncode != 0 and changed_outputs:
            contamination_warnings.append(f"failed_process_changed_outputs:{len(changed_outputs)}")
        log_path.write_text(completed.stdout or "", encoding="utf-8")
        score_reports = _score_distribution_reports(changed_outputs)
        score_errors = [
            str(error)
            for report in score_reports
            for error in list(report.get("errors", []) or [])
        ]
        process_status = "finished" if completed.returncode == 0 else "failed"
        if process_status == "finished" and unexpected_outputs:
            process_status = "failed"
        if process_status == "finished" and score_errors:
            process_status = "failed"
            contamination_warnings.append(f"score_distribution_gate_failed:{len(score_errors)}")
        self.store.write_event(
            job_id,
            {
                "event": "process_finish",
                "status": process_status,
                "returncode": completed.returncode,
                "log_path": str(log_path),
                "changed_output_count": len(changed_outputs),
                "contamination_warnings": contamination_warnings,
                "unexpected_outputs": unexpected_outputs,
                "score_distribution_error_count": len(score_errors),
            },
        )
        return {
            "status": process_status,
            "returncode": completed.returncode,
            "command": command,
            "process_log_path": str(log_path),
            "changed_outputs": changed_outputs,
            "contamination_warnings": contamination_warnings,
            "unexpected_outputs": unexpected_outputs,
            "score_distribution_reports": score_reports,
            "request": request,
        }

    def _run_python_backtest_subprocess(self, *, job_id: str, request: dict[str, Any]) -> dict[str, Any]:
        payload = request.get("payload", {})
        if not isinstance(payload, dict):
            payload = {}
        command = [sys.executable, "main.py", "--mode", "backtest"]

        def add_option(name: str, value: Any) -> None:
            if value is None or value == "":
                return
            command.extend([name, str(value)])

        def add_flag(name: str, value: Any) -> None:
            if bool(value):
                command.append(name)

        symbol = payload.get("symbol", payload.get("symbols"))
        if isinstance(symbol, list):
            symbol = ",".join(str(item) for item in symbol if str(item).strip())
        add_option("--symbols", symbol)
        add_option("--stack-family", payload.get("stack_family", payload.get("stack-family")))
        add_option("--timeframe", payload.get("timeframe"))
        add_option("--bars", payload.get("bars"))
        add_option("--start-date", payload.get("start_date", payload.get("start-date")))
        add_option("--end-date", payload.get("end_date", payload.get("end-date")))
        add_option("--initial-deposit", payload.get("initial_deposit", payload.get("initial-deposit")))
        add_option("--backtest-engine", payload.get("backtest_engine", payload.get("backtest-engine")))
        add_option("--backtest-execution-mode", payload.get("backtest_execution_mode", payload.get("backtest-execution-mode")))
        add_option(
            "--backtest-execution-timeframe",
            payload.get("backtest_execution_timeframe", payload.get("backtest-execution-timeframe")),
        )
        add_option("--lot-mode", payload.get("lot_mode", payload.get("lot-mode")))
        add_option("--fixed-lot", payload.get("fixed_lot", payload.get("fixed-lot")))
        add_option("--entry-confidence-threshold", payload.get("entry_confidence_threshold", payload.get("entry-confidence-threshold")))
        add_option("--expected-model-id", payload.get("expected_model_id", payload.get("expected-model-id")))
        add_option("--regime-ev-filter", payload.get("regime_ev_filter", payload.get("regime-ev-filter")))
        add_flag("--enable-school-factors", payload.get("enable_school_factors", payload.get("enable-school-factors")))
        add_option("--school-risk-multiplier", payload.get("school_risk_multiplier", payload.get("school-risk-multiplier")))
        add_option("--school-ev-model-path", payload.get("school_ev_model_path", payload.get("school-ev-model-path")))
        add_option("--school-ev-residual-quantile", payload.get("school_ev_residual_quantile", payload.get("school-ev-residual-quantile")))
        add_option("--school-ev-cost-stress-atr", payload.get("school_ev_cost_stress_atr", payload.get("school-ev-cost-stress-atr")))
        add_option("--config", payload.get("config"))

        return self._run_command_subprocess(job_id=job_id, command=command, payload=payload, request=request)

    def _run_mt5_backtest_subprocess(self, *, job_id: str, request: dict[str, Any]) -> dict[str, Any]:
        payload = request.get("payload", {})
        if not isinstance(payload, dict):
            payload = {}
        if not bool(payload.get("skip_mt5_preflight", False)):
            preflight = mt5_preflight(
                project_root=self.project_root,
                terminal_path=str(payload.get("terminal_path", "") or ""),
                config_path=str(payload.get("config", "") or "config.json"),
                strict_for_job=True,
                ipc_probe=bool(payload.get("mt5_preflight_ipc_probe", False)),
                ipc_probe_timeout_seconds=float(payload.get("mt5_ipc_probe_timeout_seconds", 90.0) or 90.0),
            )
            self.store.write_event(job_id, {"event": "mt5_preflight", "status": preflight.get("verdict"), "report": preflight})
            if str(preflight.get("verdict", "") or "").lower() != "passed":
                errors = [str(item) for item in list(preflight.get("errors", []) or [])]
                if any("target_terminal_has_running_config_process" in item for item in errors):
                    cleanup = self._cleanup_mt5_target_terminal_processes(payload=payload)
                    self.store.write_event(
                        job_id,
                        {"event": "mt5_preflight_cleanup_retry", "status": cleanup.get("status"), "report": cleanup},
                    )
                    preflight = mt5_preflight(
                        project_root=self.project_root,
                        terminal_path=str(payload.get("terminal_path", "") or ""),
                        config_path=str(payload.get("config", "") or "config.json"),
                        strict_for_job=True,
                        ipc_probe=bool(payload.get("mt5_preflight_ipc_probe", False)),
                        ipc_probe_timeout_seconds=float(payload.get("mt5_ipc_probe_timeout_seconds", 90.0) or 90.0),
                    )
                    self.store.write_event(job_id, {"event": "mt5_preflight_retry", "status": preflight.get("verdict"), "report": preflight})
                if str(preflight.get("verdict", "") or "").lower() == "passed":
                    pass
                else:
                    cleanup = self._cleanup_mt5_target_terminal_processes(payload=payload)
                    self.store.write_event(job_id, {"event": "mt5_terminal_cleanup", "status": cleanup.get("status"), "report": cleanup})
                    return {
                        "status": "failed",
                        "message": "MT5 preflight failed; Strategy Tester was not launched.",
                        "mt5_preflight": preflight,
                        "mt5_terminal_cleanup": cleanup,
                        "request": request,
                    }
            if str(preflight.get("verdict", "") or "").lower() != "passed":
                return {
                    "status": "failed",
                    "message": "MT5 preflight failed; Strategy Tester was not launched.",
                    "mt5_preflight": preflight,
                    "request": request,
                }
        pre_command_cleanup = self._cleanup_mt5_target_terminal_processes(payload=payload)
        self.store.write_event(
            job_id,
            {"event": "mt5_pre_command_cleanup", "status": pre_command_cleanup.get("status"), "report": pre_command_cleanup},
        )
        command = [sys.executable, "main.py", "--mode", "mt5-backtest"]

        def add_option(name: str, value: Any) -> None:
            if value is None or value == "":
                return
            command.extend([name, str(value)])

        def add_flag(name: str, value: Any) -> None:
            if bool(value):
                command.append(name)

        symbol = payload.get("symbol", payload.get("symbols"))
        if isinstance(symbol, list):
            symbol = ",".join(str(item) for item in symbol if str(item).strip())
        add_option("--symbols", symbol)
        add_option("--stack-family", payload.get("stack_family", payload.get("stack-family")))
        add_option("--timeframe", payload.get("timeframe"))
        add_option("--bars", payload.get("bars"))
        add_option("--start-date", payload.get("start_date", payload.get("start-date")))
        add_option("--end-date", payload.get("end_date", payload.get("end-date")))
        add_option("--initial-deposit", payload.get("initial_deposit", payload.get("initial-deposit")))
        add_option("--lot-mode", payload.get("lot_mode", payload.get("lot-mode")))
        add_option("--fixed-lot", payload.get("fixed_lot", payload.get("fixed-lot")))
        add_option("--entry-confidence-threshold", payload.get("entry_confidence_threshold", payload.get("entry-confidence-threshold")))
        add_option("--expected-model-id", payload.get("expected_model_id", payload.get("expected-model-id")))
        add_option("--regime-ev-filter", payload.get("regime_ev_filter", payload.get("regime-ev-filter")))
        add_flag("--enable-school-factors", payload.get("enable_school_factors", payload.get("enable-school-factors")))
        add_option("--school-risk-multiplier", payload.get("school_risk_multiplier", payload.get("school-risk-multiplier")))
        add_option("--school-ev-model-path", payload.get("school_ev_model_path", payload.get("school-ev-model-path")))
        add_option("--school-ev-residual-quantile", payload.get("school_ev_residual_quantile", payload.get("school-ev-residual-quantile")))
        add_option("--school-ev-cost-stress-atr", payload.get("school_ev_cost_stress_atr", payload.get("school-ev-cost-stress-atr")))
        add_option("--config", payload.get("config"))

        result = self._run_command_subprocess(job_id=job_id, command=command, payload=payload, request=request)
        cleanup = self._cleanup_mt5_target_terminal_processes(payload=payload)
        result["mt5_terminal_cleanup"] = cleanup
        self.store.write_event(job_id, {"event": "mt5_terminal_cleanup", "status": cleanup.get("status"), "report": cleanup})
        return result

    def _cleanup_mt5_target_terminal_processes(self, *, payload: dict[str, Any]) -> dict[str, Any]:
        if sys.platform != "win32":
            return {"status": "skipped", "reason": "non_windows"}
        terminal_path = str(payload.get("terminal_path", "") or "").strip()
        if not terminal_path:
            try:
                config = json.loads((self.project_root / "config.json").read_text(encoding="utf-8"))
                terminal_path = str(config.get("terminal_path", "") or "").strip()
            except Exception:
                terminal_path = ""
        if not terminal_path:
            return {"status": "skipped", "reason": "terminal_path_missing"}
        escaped = terminal_path.replace("'", "''")
        command = f"""
$closed = @()
$killed = @()
$target = '{escaped}'
$targetRoot = Split-Path -Parent $target
$deadline = (Get-Date).AddSeconds(30)
$quiet = 0
$remaining = @()
while ((Get-Date) -lt $deadline -and $quiet -lt 2) {{
  $procs = @(Get-CimInstance Win32_Process | Where-Object {{
    $_.Name -in @('terminal64.exe','metatester64.exe') -and
    $_.ExecutablePath -and
    (Split-Path -Parent $_.ExecutablePath) -eq $targetRoot
  }})
  if ($procs.Count -eq 0) {{
    $quiet += 1
    Start-Sleep -Seconds 2
    continue
  }}
  $quiet = 0
  foreach ($proc in $procs) {{
    $p = Get-Process -Id $proc.ProcessId -ErrorAction SilentlyContinue
    if ($p) {{
      $null = $p.CloseMainWindow()
      $closed += [int]$proc.ProcessId
    }}
  }}
  Start-Sleep -Seconds 3
  $remaining = @(Get-CimInstance Win32_Process | Where-Object {{
    $_.Name -in @('terminal64.exe','metatester64.exe') -and
    $_.ExecutablePath -and
    (Split-Path -Parent $_.ExecutablePath) -eq $targetRoot
  }})
  foreach ($proc in $remaining) {{
    Stop-Process -Id $proc.ProcessId -ErrorAction Stop
    $killed += [int]$proc.ProcessId
  }}
  Start-Sleep -Seconds 2
}}
$remaining = @(Get-CimInstance Win32_Process | Where-Object {{
  $_.Name -in @('terminal64.exe','metatester64.exe') -and
  $_.ExecutablePath -and
  (Split-Path -Parent $_.ExecutablePath) -eq $targetRoot
}})
[PSCustomObject]@{{
  closed=$closed
  killed=$killed
  remaining_count=$remaining.Count
  remaining_process_ids=@($remaining | ForEach-Object {{ [int]$_.ProcessId }})
}} | ConvertTo-Json -Depth 3
"""
        try:
            completed = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", command],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        except Exception as exc:
            return {"status": "failed", "reason": f"cleanup_exception:{exc.__class__.__name__}:{exc}"}
        try:
            payload_out = json.loads(str(completed.stdout or "{}"))
        except Exception:
            payload_out = {}
        return {
            "status": "finished" if completed.returncode == 0 else "failed",
            "terminal_path": terminal_path,
            "returncode": completed.returncode,
            "stdout": str(completed.stdout or "").strip()[:1000],
            "stderr": str(completed.stderr or "").strip()[:1000],
            "closed": payload_out.get("closed", []),
            "killed": payload_out.get("killed", []),
        }

    def _active_project_mutating_processes(self) -> list[dict[str, Any]]:
        if sys.platform != "win32":
            return []
        root_token = str(self.project_root).replace("'", "''")
        current_pid = int(os.getpid())
        command = f"""
$root = '{root_token}'
$current = {current_pid}
Get-CimInstance Win32_Process | Where-Object {{
  $_.ProcessId -ne $current -and
  $_.Name -in @('python.exe','pythonw.exe') -and
  $_.CommandLine -and
  (
    (
      $_.CommandLine.Contains($root) -and
      (
        $_.CommandLine.Contains('main.py') -or
        $_.CommandLine.Contains('tools\\run_job_worker.py') -or
        $_.CommandLine.Contains('tools/run_job_worker.py')
      )
    ) -or
    (
      $_.CommandLine.Contains('main.py') -and
      (
        $_.CommandLine.Contains('--mode backtest') -or
        $_.CommandLine.Contains('--mode mt5-backtest') -or
        $_.CommandLine.Contains('--mode train-stack') -or
        $_.CommandLine.Contains('--mode train-manifest') -or
        $_.CommandLine.Contains('--mode build-training-dataset')
      )
    )
  ) -and
  -not $_.CommandLine.Contains('--mode ui')
}} | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Depth 3
"""
        try:
            completed = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", command],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        except Exception:
            return []
        try:
            payload = json.loads(str(completed.stdout or "[]"))
        except Exception:
            return []
        rows = payload if isinstance(payload, list) else [payload]
        normalized: list[dict[str, Any]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            command_line = str(row.get("CommandLine", "") or "")
            if not command_line.strip():
                continue
            normalized.append(
                {
                    "process_id": row.get("ProcessId"),
                    "name": row.get("Name"),
                    "command_line": command_line[:1000],
                }
            )
        return normalized

    def _run_training_subprocess(self, *, job_id: str, request: dict[str, Any]) -> dict[str, Any]:
        payload = request.get("payload", {})
        if not isinstance(payload, dict):
            payload = {}
        manifest_path = payload.get("manifest_path", payload.get("manifest-path"))
        if not manifest_path:
            return {
                "status": "needs_manifest",
                "message": "Training worker adapter needs payload.manifest_path. No training was started.",
                "request": request,
            }
        mode = str(payload.get("training_mode", payload.get("mode", "train-stack")) or "train-stack").strip()
        if mode not in {"train-stack", "train-manifest", "build-training-dataset"}:
            return {
                "status": "unsupported_training_mode",
                "message": f"Unsupported training_mode={mode!r}. Use train-stack, train-manifest or build-training-dataset.",
                "request": request,
            }
        command = [sys.executable, "main.py", "--mode", mode, "--manifest-path", str(manifest_path)]

        def add_option(name: str, value: Any) -> None:
            if value is None or value == "":
                return
            command.extend([name, str(value)])

        symbol = payload.get("symbol", payload.get("symbols"))
        if isinstance(symbol, list):
            symbol = ",".join(str(item) for item in symbol if str(item).strip())
        add_option("--symbols", symbol)
        add_option("--timeframe", payload.get("timeframe"))
        add_option("--config", payload.get("config"))
        add_option("--training-quality-preset", payload.get("training_quality_preset", payload.get("training-quality-preset")))
        add_option("--training-quality-mode", payload.get("training_quality_mode", payload.get("training-quality-mode")))
        return self._run_command_subprocess(job_id=job_id, command=command, payload=payload, request=request)


def main() -> None:
    parser = argparse.ArgumentParser(description="Process AI Quant Platform queued local jobs.")
    parser.add_argument("--root", default=str(Path.cwd()), help="Project root. Defaults to current working directory.")
    parser.add_argument("--once", action="store_true", help="Process one polling tick and exit.")
    parser.add_argument("--limit", type=int, default=1, help="Max queued jobs to process per tick.")
    parser.add_argument("--job-id", default="", help="Process one specific queued job id and exit.")
    parser.add_argument("--poll-seconds", type=float, default=2.0, help="Polling interval for daemon mode.")
    args = parser.parse_args()
    worker = JobWorker.from_root(args.root)
    if args.job_id:
        print(json.dumps(worker.process_job(args.job_id), indent=2, ensure_ascii=False, default=str))
        return
    if args.once:
        print(json.dumps(worker.process_once(limit=args.limit), indent=2, ensure_ascii=False, default=str))
        return
    worker.run_forever(poll_seconds=args.poll_seconds, limit_per_tick=args.limit)


if __name__ == "__main__":
    main()
