from __future__ import annotations

import argparse
import json
import py_compile
import re
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {
    ".git",
    ".runtime",
    "__pycache__",
    ".pytest_cache",
    ".wsl_mamba2_env",
    "_restore_points",
    "external_model_envs",
    "catboost_info",
}
LOG_PATTERNS = {
    "traceback": re.compile(r"Traceback", re.IGNORECASE),
    "oom": re.compile(r"out of memory|cuda oom|memoryerror", re.IGNORECASE),
    "mt5_disconnect": re.compile(r"disconnected|IPC send failed", re.IGNORECASE),
    "empty_data": re.compile(r"Received empty OHLCV|M1 data is unavailable|MT5 не повернув історію", re.IGNORECASE),
    "feature_mismatch": re.compile(r"feature set mismatch|missing .*feature|neutral default", re.IGNORECASE),
}


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def iter_project_files(pattern: str) -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob(pattern):
        if any(part in EXCLUDED_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path.is_file():
            files.append(path)
    return files


def relative(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def file_stats(paths: list[Path], *, top_n: int = 20) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        lines = text.splitlines()
        rows.append(
            {
                "path": relative(path),
                "bytes": path.stat().st_size,
                "lines": len(lines),
                "functions": len(re.findall(r"^\s*def\s+\w+", text, flags=re.MULTILINE)),
                "classes": len(re.findall(r"^\s*class\s+\w+", text, flags=re.MULTILINE)),
                "broad_excepts": len(re.findall(r"except\s+Exception", text)),
            }
        )
    rows.sort(key=lambda item: (int(item["lines"]), int(item["bytes"])), reverse=True)
    return rows[:top_n]


def compile_critical_files() -> list[dict[str, Any]]:
    critical = [
        "config.py",
        "signal_engine.py",
        "backtester.py",
        "main.py",
        "ui.py",
        "training/runtime/device.py",
        "tools/audit_top_down_gate_impact.py",
        "tools/project_diagnostics.py",
        "tools/smoke_runtime_guards.py",
        "tools/smoke_training_recovery.py",
        "orchestration/backtest_orchestrator.py",
        "orchestration/dataset_loader.py",
        "orchestration/training_orchestrator.py",
        "ui_panels/backtest_panel.py",
        "ui_panels/training_panel.py",
        "ui_panels/live_panel.py",
        "ui_panels/winrate_filters_panel.py",
    ]
    rows: list[dict[str, Any]] = []
    for rel_path in critical:
        path = ROOT / rel_path
        if not path.exists():
            rows.append({"path": rel_path, "status": "missing"})
            continue
        try:
            py_compile.compile(str(path), doraise=True)
            rows.append({"path": rel_path, "status": "ok"})
        except Exception as exc:
            rows.append({"path": rel_path, "status": "failed", "error": str(exc).splitlines()[0]})
    return rows


def scan_logs(max_files: int = 24, tail_lines: int = 700) -> dict[str, Any]:
    log_roots = [ROOT / "logs", ROOT / ".runtime" / "jobs", ROOT / ".runtime" / "training_recovery"]
    candidates: list[Path] = []
    for root in log_roots:
        if root.exists():
            candidates.extend(path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in {".log", ".jsonl", ".json"})
    candidates.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    counts: Counter[str] = Counter()
    samples: dict[str, list[str]] = {key: [] for key in LOG_PATTERNS}
    for path in candidates[:max_files]:
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-tail_lines:]
        except Exception:
            continue
        for line in lines:
            clean = " ".join(line.strip().split())
            if not clean:
                continue
            for key, pattern in LOG_PATTERNS.items():
                if pattern.search(clean):
                    counts[key] += 1
                    if len(samples[key]) < 5:
                        samples[key].append(f"{relative(path)}: {clean[:260]}")
    return {"counts": dict(counts), "samples": samples, "files_scanned": min(len(candidates), max_files)}


def active_runtime_processes() -> list[dict[str, Any]]:
    command = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -in @('python.exe','pythonw.exe','terminal64.exe') } | "
        "Select-Object ProcessId,Name,CreationDate,CommandLine | ConvertTo-Json -Depth 3"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except Exception as exc:
        return [{"status": "unavailable", "error": str(exc).splitlines()[0]}]
    if result.returncode != 0:
        return [{"status": "failed", "error": (result.stderr or result.stdout).splitlines()[0] if (result.stderr or result.stdout) else "unknown"}]
    text = result.stdout.strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
    except Exception as exc:
        return [{"status": "invalid_json", "error": str(exc).splitlines()[0], "raw": text[:300]}]
    rows = parsed if isinstance(parsed, list) else [parsed]
    normalized: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        command_line = str(row.get("CommandLine", "") or "")
        normalized.append(
            {
                "pid": row.get("ProcessId"),
                "name": row.get("Name"),
                "created": row.get("CreationDate"),
                "mode": _extract_arg(command_line, "--mode"),
                "symbol": _extract_arg(command_line, "--symbols"),
                "timeframe": _extract_arg(command_line, "--timeframe"),
                "stack_family": _extract_arg(command_line, "--stack-family"),
                "manifest_path": _extract_arg(command_line, "--manifest-path"),
                "command_line": command_line,
            }
        )
    return normalized


def _extract_arg(command_line: str, flag: str) -> str:
    if not command_line:
        return ""
    match = re.search(rf"{re.escape(flag)}(?:=|\s+)(\"[^\"]+\"|'[^']+'|\S+)", command_line)
    if not match:
        return ""
    return match.group(1).strip("\"'")


def training_recovery_snapshot(max_items: int = 12) -> list[dict[str, Any]]:
    recovery_dir = ROOT / ".runtime" / "training_recovery"
    if not recovery_dir.exists():
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(recovery_dir.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)[:max_items]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            rows.append({"path": relative(path), "status": "invalid", "error": str(exc).splitlines()[0]})
            continue
        summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
        progress = summary.get("progress_snapshot") if isinstance(summary.get("progress_snapshot"), dict) else {}
        rows.append(
            {
                "path": relative(path),
                "status": payload.get("status", ""),
                "stage": payload.get("stage", ""),
                "symbol": payload.get("symbol", ""),
                "timeframe": payload.get("timeframe", ""),
                "stack_family": payload.get("stack_family", ""),
                "pid": payload.get("pid", ""),
                "updated_at": payload.get("updated_at", ""),
                "source_manifest_path": payload.get("source_manifest_path", ""),
                "progress": progress,
            }
        )
    return rows


def latest_jobs(max_items: int = 10) -> list[dict[str, Any]]:
    jobs_dir = ROOT / ".runtime" / "jobs"
    if not jobs_dir.exists():
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(jobs_dir.glob("*.jsonl"), key=lambda item: item.stat().st_mtime, reverse=True)[:max_items]:
        last_event: dict[str, Any] = {}
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-80:]:
                try:
                    event = json.loads(line)
                except Exception:
                    continue
                if isinstance(event, dict):
                    last_event = event
        except Exception as exc:
            last_event = {"error": str(exc).splitlines()[0]}
        rows.append(
            {
                "path": relative(path),
                "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
                "bytes": path.stat().st_size,
                "last_event": last_event,
            }
        )
    return rows


def config_snapshot() -> dict[str, Any]:
    path = ROOT / "config.json"
    if not path.exists():
        return {"status": "missing"}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"status": "invalid", "error": str(exc).splitlines()[0]}
    keys = [
        "symbols",
        "timeframe",
        "stack_family",
        "selected_stack_scenario",
        "selected_layer_preset",
        "backtest_start_date",
        "backtest_end_date",
        "backtest_initial_deposit",
        "entry_confidence_threshold",
        "backtest_close_on_flat_signal",
        "top_down_gate_enabled",
        "top_down_gate_mode",
        "top_down_gate_timeframes",
        "top_down_gate_min_agreement",
        "ensemble_uncertainty_filter_enabled",
        "sequence_num_workers",
        "sequence_use_amp",
        "wsl_mamba2_train_sidecar",
        "wsl_mamba2_training_max_windows",
    ]
    return {key: payload.get(key) for key in keys if key in payload}


def latest_artifacts() -> list[dict[str, Any]]:
    roots = [
        ROOT / "models" / "catalog",
        ROOT / "research" / "reports",
        ROOT / "research" / "validation",
        ROOT / "datasets" / "manifests",
    ]
    paths: list[Path] = []
    for root in roots:
        if root.exists():
            paths.extend(path for path in root.rglob("*") if path.is_file())
    paths.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    return [
        {
            "path": relative(path),
            "bytes": path.stat().st_size,
            "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
        }
        for path in paths[:20]
    ]


def build_payload() -> dict[str, Any]:
    py_files = iter_project_files("*.py")
    test_files = [
        path for path in py_files
        if path.name.startswith("test_") or path.name.endswith("_test.py") or "\\tests\\" in str(path)
    ]
    return {
        "schema_version": "project_diagnostics_v1",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "root": str(ROOT),
        "counts": {
            "python_files": len(py_files),
            "test_files": len(test_files),
            "json_files": len(iter_project_files("*.json")),
            "markdown_files": len(iter_project_files("*.md")),
        },
        "largest_python_files": file_stats(py_files),
        "compile": compile_critical_files(),
        "logs": scan_logs(),
        "runtime_processes": active_runtime_processes(),
        "training_recovery": training_recovery_snapshot(),
        "latest_jobs": latest_jobs(),
        "config": config_snapshot(),
        "latest_artifacts": latest_artifacts(),
    }


def markdown(payload: dict[str, Any]) -> str:
    counts = dict(payload.get("counts", {}) or {})
    lines = [
        "# Project Diagnostics",
        "",
        f"- Created: `{payload.get('created_at')}`",
        f"- Python files: `{counts.get('python_files', 0)}`",
        f"- Test files: `{counts.get('test_files', 0)}`",
        "",
        "## Compile",
        "",
        "| File | Status |",
        "|---|---|",
    ]
    for row in payload.get("compile", []):
        status = row.get("status", "")
        if row.get("error"):
            status = f"{status}: {row.get('error')}"
        lines.append(f"| `{row.get('path')}` | `{status}` |")

    lines.extend(["", "## Largest Python Files", "", "| File | Lines | Functions | Broad excepts |", "|---|---:|---:|---:|"])
    for row in payload.get("largest_python_files", [])[:12]:
        lines.append(f"| `{row['path']}` | {row['lines']} | {row['functions']} | {row['broad_excepts']} |")

    log_counts = dict(dict(payload.get("logs", {}) or {}).get("counts", {}) or {})
    lines.extend(["", "## Recent Log Signals", "", "| Signal | Count |", "|---|---:|"])
    for key in sorted(LOG_PATTERNS):
        lines.append(f"| `{key}` | {int(log_counts.get(key, 0) or 0)} |")
    log_samples = dict(dict(payload.get("logs", {}) or {}).get("samples", {}) or {})
    sample_lines = [
        (key, sample)
        for key, samples in log_samples.items()
        for sample in list(samples or [])[:2]
    ]
    if sample_lines:
        lines.extend(["", "### Log Samples", ""])
        for key, sample in sample_lines[:10]:
            lines.append(f"- `{key}`: {sample}")

    lines.extend(["", "## Runtime Processes", "", "| PID | Name | Mode | Symbol | Timeframe | Stack |", "|---:|---|---|---|---|---|"])
    for row in payload.get("runtime_processes", [])[:12]:
        lines.append(
            f"| {row.get('pid', '')} | `{row.get('name', '')}` | `{row.get('mode', '')}` | "
            f"`{row.get('symbol', '')}` | `{row.get('timeframe', '')}` | `{row.get('stack_family', '')}` |"
        )

    lines.extend(["", "## Training Recovery", "", "| Status | Stage | Symbol | TF | Stack | Updated |", "|---|---|---|---|---|---|"])
    for row in payload.get("training_recovery", [])[:10]:
        lines.append(
            f"| `{row.get('status', '')}` | `{row.get('stage', '')}` | `{row.get('symbol', '')}` | "
            f"`{row.get('timeframe', '')}` | `{row.get('stack_family', '')}` | `{row.get('updated_at', '')}` |"
        )

    lines.extend(["", "## Latest Jobs", "", "| Job | Modified | Last event |", "|---|---|---|"])
    for row in payload.get("latest_jobs", [])[:8]:
        last_event = dict(row.get("last_event", {}) or {})
        event_label = str(last_event.get("event") or last_event.get("type") or last_event.get("status") or last_event.get("message") or "")[:90]
        lines.append(f"| `{row.get('path', '')}` | `{row.get('modified', '')}` | `{event_label}` |")

    lines.extend(["", "## Strengths", ""])
    lines.extend(
        [
            "- Rich model stack: CatBoost/meta, multi-architecture sequence layer, regime/context services, MT5/Python parity tooling.",
            "- Good operational artifacts: manifests, model catalog, leaderboard, validation reports, data lake snapshots.",
            "- Existing safety gates: feature contract checks, model artifact health, close-on-flat parity, uncertainty/top-down gates are configurable.",
        ]
    )
    lines.extend(["", "## Weak Spots", ""])
    lines.extend(
        [
            "- Core modules are still too large, especially `ui.py` and `main.py`; this slows review and raises regression risk.",
            "- Main bot test coverage is thin; most protection comes from smoke scripts rather than deterministic unit tests.",
            "- Logs show Windows DataLoader multiprocessing failures and WSL Mamba-2 OOM/retry failures during deep training.",
            "- Feature-contract drift appears in inference logs; neutral default filling is safe, but can silently dilute model edge.",
            "- MT5 data availability is a frequent blocker for older M1 replay periods.",
        ]
    )
    lines.extend(["", "## Recommended Next Moves", ""])
    lines.extend(
        [
            "- Split UI/backtest/training controls from `ui.py` into panel controllers after each green smoke test.",
            "- Add deterministic tests for config load/save, gate behavior, backtester close-on-flat, and feature-contract compatibility.",
            "- Add a WSL sidecar memory preflight before large Mamba-2 jobs and auto-downgrade rows/windows/batch on low free VRAM.",
            "- Promote feature-contract mismatch counts into backtest/leaderboard output so weak artifacts are visible immediately.",
            "- Maintain a small canonical OOS smoke period with known data availability for every model family.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a compact project diagnostics report.")
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()
    output_dir = Path(args.output_dir).resolve() if args.output_dir else ROOT / "research" / "diagnostics" / f"project_{utc_stamp()}"
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = build_payload()
    json_path = output_dir / "project_diagnostics.json"
    report_path = output_dir / "REPORT.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    report_path.write_text(markdown(payload), encoding="utf-8")
    print(str(report_path))
    print(str(json_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
