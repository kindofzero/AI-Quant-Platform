from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from model_artifact_health import validate_status_file


SCORE_TOKENS = ("score", "probability", "confidence", "ev", "multiplier")


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _mt5_processes() -> list[dict[str, Any]]:
    if sys.platform != "win32":
        return []
    command = (
        "Get-CimInstance Win32_Process -Filter \"name='terminal64.exe'\" | "
        "Select-Object ProcessId,ExecutablePath,CommandLine | ConvertTo-Json -Depth 3"
    )
    try:
        completed = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", command],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except Exception:
        return []
    if completed.returncode != 0 or not str(completed.stdout or "").strip():
        return []
    payload = _read_json_from_text(completed.stdout, [])
    if isinstance(payload, dict):
        return [payload]
    return list(payload or []) if isinstance(payload, list) else []


def _read_json_from_text(text: str, default: Any) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return default


def _port_open(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=max(0.05, timeout)):
            return True
    except OSError:
        return False


def _mamba2_bridge_snapshot(root: Path) -> dict[str, Any]:
    config = _read_json(root / "config.json", {})
    host = str(config.get("wsl_mamba2_bridge_host", "127.0.0.1") or "127.0.0.1")
    port = int(_safe_float(config.get("wsl_mamba2_bridge_port", 8765), 8765))
    open_port = _port_open(host, port)
    health: dict[str, Any] | None = None
    if open_port:
        try:
            from serving.mamba2_wsl.client import Mamba2BridgeClient

            health = Mamba2BridgeClient(
                host=host,
                port=port,
                distro=str(config.get("wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
                venv_path=str(config.get("wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"),
                workspace=root,
                timeout_seconds=1.25,
            ).health(timeout_seconds=1.25)
        except Exception as exc:
            health = {"ok": False, "error": f"{exc.__class__.__name__}:{exc}"}
    return {
        "host": host,
        "port": port,
        "port_open": open_port,
        "health": health,
    }


def _catalog_snapshot(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted((root / "models" / "catalog").glob("**/*_stack_status.json")):
        status = _read_json(path, {})
        health = {}
        try:
            health = validate_status_file(path)
        except Exception as exc:
            health = {"status": "failed", "readiness_class": "blocked", "errors": [f"health_exception:{exc}"], "warnings": []}
        artifact_exists = dict(status.get("artifact_exists", {}) or {})
        missing_declared = sorted(key for key, exists in artifact_exists.items() if exists is False)
        rows.append(
            {
                "path": str(path.resolve()),
                "family": path.parent.name,
                "symbol": str(status.get("symbol", "") or ""),
                "timeframe": str(status.get("timeframe", "") or ""),
                "model_id": str(status.get("model_display_id", status.get("model_number", "")) or ""),
                "summary_status": str(status.get("summary_status", status.get("status", "")) or ""),
                "health_status": str(health.get("status", "") or ""),
                "readiness_class": str(health.get("readiness_class", "") or ""),
                "health_errors": list(health.get("errors", []) or []),
                "health_warnings": list(health.get("warnings", []) or []),
                "missing_declared_artifacts": missing_declared,
            }
        )
    return rows


def _score_columns(frame: pd.DataFrame) -> list[str]:
    columns: list[str] = []
    for column in frame.columns:
        name = str(column).lower()
        if any(token in name for token in SCORE_TOKENS):
            values = pd.to_numeric(frame[column], errors="coerce")
            if values.notna().any():
                columns.append(str(column))
    return columns


def _trade_output_snapshot(path: Path) -> dict[str, Any]:
    row: dict[str, Any] = {
        "path": str(path.resolve()),
        "name": path.name,
        "bytes": path.stat().st_size,
        "modified_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
        "status": "unknown",
        "flags": [],
    }
    try:
        frame = pd.read_csv(path)
    except Exception as exc:
        row["status"] = "unreadable"
        row["flags"] = [f"read_error:{exc.__class__.__name__}"]
        return row
    row["rows"] = int(len(frame))
    pnl = pd.to_numeric(frame.get("pnl", pd.Series(dtype=float)), errors="coerce").fillna(0.0)
    row["pnl"] = float(pnl.sum())
    row["entry_gann_columns"] = int(sum(str(column).startswith("entry_gann_") for column in frame.columns))
    row["entry_cowan_columns"] = int(sum(str(column).startswith("entry_cowan_") for column in frame.columns))
    row["entry_school_columns"] = int(sum(str(column).startswith("entry_school_") for column in frame.columns))
    score_stats: dict[str, dict[str, float]] = {}
    flags: list[str] = []
    for column in _score_columns(frame):
        values = pd.to_numeric(frame[column], errors="coerce").dropna().astype(float)
        if values.empty:
            continue
        stats = {
            "count": float(len(values)),
            "mean": float(values.mean()),
            "std": float(values.std(ddof=0)),
            "min": float(values.min()),
            "p50": float(values.quantile(0.50)),
            "max": float(values.max()),
            "unique_rounded_6": float(values.round(6).nunique()),
        }
        score_stats[column] = stats
        if len(values) >= 20 and stats["std"] <= 1e-12:
            flags.append(f"constant_score_column:{column}")
    if row["entry_school_columns"] > 0 and not any("school_ev_score" in key for key in score_stats):
        flags.append("school_context_without_school_ev_score")
    row["score_stats"] = score_stats
    row["flags"] = flags
    row["status"] = "review" if flags else "observed"
    return row


def _outputs_snapshot(root: Path, *, max_files: int) -> list[dict[str, Any]]:
    files = sorted((root / "outputs").glob("*_trades.csv"), key=lambda item: item.stat().st_mtime, reverse=True)
    return [_trade_output_snapshot(path) for path in files[: max(1, int(max_files or 1))]]


def _jobs_snapshot(root: Path, *, max_files: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    jobs_root = root / ".runtime" / "jobs"
    for path in sorted(jobs_root.glob("*_request.json"), key=lambda item: item.stat().st_mtime, reverse=True)[:max_files]:
        payload = _read_json(path, {})
        rows.append(
            {
                "path": str(path.resolve()),
                "job_id": str(payload.get("job_id", path.name.removesuffix("_request.json")) or ""),
                "kind": str(payload.get("kind", "") or ""),
                "status": str(payload.get("status", "") or ""),
                "created_at": str(payload.get("created_at", "") or ""),
                "started_at": str(payload.get("started_at", "") or ""),
                "finished_at": str(payload.get("finished_at", "") or ""),
                "error": str(payload.get("error", "") or ""),
            }
        )
    return rows


def _validation_snapshot(root: Path, *, max_files: int) -> list[dict[str, Any]]:
    validation_root = root / "research" / "validation"
    rows: list[dict[str, Any]] = []
    if not validation_root.exists():
        return rows
    for path in sorted(validation_root.iterdir(), key=lambda item: item.stat().st_mtime, reverse=True)[:max_files]:
        rows.append(
            {
                "path": str(path.resolve()),
                "name": path.name,
                "type": "dir" if path.is_dir() else "file",
                "modified_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
            }
        )
    return rows


def _report_markdown(snapshot: dict[str, Any]) -> str:
    catalog = list(snapshot.get("catalog", []) or [])
    outputs = list(snapshot.get("outputs", []) or [])
    jobs = list(snapshot.get("jobs", []) or [])
    blocked = [row for row in catalog if row.get("readiness_class") == "blocked" or row.get("health_status") != "passed"]
    output_flags = [row for row in outputs if row.get("flags")]
    failed_jobs = [row for row in jobs if str(row.get("status", "")).lower() == "failed"]
    lines: list[str] = [
        "# Platform Truth Snapshot",
        "",
        f"- Created: `{snapshot.get('created_at')}`",
        f"- Root: `{snapshot.get('root')}`",
        "",
        "## Executive Flags",
        "",
        f"- Catalog models inspected: `{len(catalog)}`",
        f"- Catalog health blocked/review rows: `{len(blocked)}`",
        f"- Trade outputs inspected: `{len(outputs)}`",
        f"- Trade outputs with score flags: `{len(output_flags)}`",
        f"- Recent failed jobs: `{len(failed_jobs)}`",
        f"- MT5 terminal processes: `{len(snapshot.get('mt5_processes', []) or [])}`",
        f"- Mamba-2 bridge port open: `{bool((snapshot.get('mamba2_bridge') or {}).get('port_open'))}`",
        "",
        "## Catalog Health",
        "",
        "| Family | Symbol | TF | Model | Summary | Health | Readiness | Main Errors |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in catalog:
        errors = ", ".join(str(item) for item in list(row.get("health_errors", []) or [])[:3])
        lines.append(
            f"| {row.get('family','')} | {row.get('symbol','')} | {row.get('timeframe','')} | "
            f"{row.get('model_id','')} | {row.get('summary_status','')} | {row.get('health_status','')} | "
            f"{row.get('readiness_class','')} | {errors} |"
        )
    lines.extend(["", "## Output Score Flags", ""])
    if not output_flags:
        lines.append("- No score distribution flags in inspected outputs.")
    else:
        lines.append("| File | Rows | PnL | Flags |")
        lines.append("|---|---:|---:|---|")
        for row in output_flags:
            flags = ", ".join(str(item) for item in row.get("flags", [])[:5])
            lines.append(f"| {row.get('name')} | {row.get('rows', 0)} | {_safe_float(row.get('pnl')):.2f} | {flags} |")
    lines.extend(["", "## MT5 Processes", ""])
    mt5_rows = list(snapshot.get("mt5_processes", []) or [])
    if not mt5_rows:
        lines.append("- No `terminal64.exe` process detected.")
    else:
        lines.append("| PID | Executable |")
        lines.append("|---:|---|")
        for row in mt5_rows:
            lines.append(f"| {row.get('ProcessId', row.get('processid', ''))} | {row.get('ExecutablePath', '')} |")
    lines.extend(["", "## Next Required Actions", ""])
    lines.extend(
        [
            "1. Fix or explicitly label blocked model artifacts before promotion.",
            "2. Run score distribution gates on every EV/risk overlay output.",
            "3. Treat constant-score outputs as research-only until rerun.",
            "4. Require MT5 preflight before paired OOS jobs.",
        ]
    )
    return "\n".join(lines) + "\n"


def build_snapshot(root: Path, *, max_outputs: int, max_jobs: int, max_validation: int) -> dict[str, Any]:
    return {
        "schema_version": "platform_truth_snapshot_v1",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "root": str(root.resolve()),
        "catalog": _catalog_snapshot(root),
        "outputs": _outputs_snapshot(root, max_files=max_outputs),
        "jobs": _jobs_snapshot(root, max_files=max_jobs),
        "validation": _validation_snapshot(root, max_files=max_validation),
        "mt5_processes": _mt5_processes(),
        "mamba2_bridge": _mamba2_bridge_snapshot(root),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an evidence-first platform truth snapshot.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--max-outputs", type=int, default=80)
    parser.add_argument("--max-jobs", type=int, default=80)
    parser.add_argument("--max-validation", type=int, default=40)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    snapshot = build_snapshot(
        root,
        max_outputs=args.max_outputs,
        max_jobs=args.max_jobs,
        max_validation=args.max_validation,
    )
    run_id = f"platform_truth_snapshot_{_utc_stamp()}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "snapshot.json"
    report_path = output_dir / "REPORT.md"
    json_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    report_path.write_text(_report_markdown(snapshot), encoding="utf-8")
    print(str(report_path.resolve()))
    print(str(json_path.resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
