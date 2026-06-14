from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from runtime.job_worker import JobWorker
except Exception:  # pragma: no cover - audit still works without process scan.
    JobWorker = None  # type: ignore[assignment]


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def _safe_float(value: Any) -> float:
    try:
        if value in {None, ""}:
            return 0.0
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _threshold_token(value: Any) -> str:
    threshold = max(0.0, min(_safe_float(value), 1.0))
    return f"c{int(round(threshold * 100)):02d}"


def _date_token(value: Any) -> str:
    return str(value or "").replace("-", "")[:8]


def _label_from_payload(payload: dict[str, Any]) -> str:
    model_id = str(payload.get("expected_model_id", "") or "").strip()
    symbol = str(payload.get("symbol", "") or "").replace("/", "_").replace(".", "_")
    timeframe = str(payload.get("timeframe", "") or "").strip()
    family = str(payload.get("stack_family", "") or "").strip()
    ev_mode = str(payload.get("regime_ev_filter", "") or "").strip().lower()
    ev_token = "evon" if ev_mode == "on" else "evoff"
    threshold = payload.get("entry_confidence_threshold")
    if threshold in {None, ""}:
        threshold = payload.get("entry-confidence-threshold", 0.0)
    school_mode = str(payload.get("school_risk_multiplier", "") or "").strip().lower()
    school_token = "schoolrisk_on" if school_mode == "on" else "schoolrisk_off"
    return (
        f"{model_id}_{ev_token}_{_threshold_token(threshold)}_{school_token}_"
        f"{family}_{symbol}_{timeframe}_{_date_token(payload.get('start_date'))}_{_date_token(payload.get('end_date'))}"
    )


def _metrics_from_compare(compare_path: Path) -> dict[str, Any]:
    compare = _read_json(compare_path, {})
    py = dict(compare.get("python_stats", {}) or {})
    mt5 = dict(compare.get("mt5_stats", {}) or {})
    py_trades = _safe_float(py.get("trades"))
    mt5_trades = _safe_float(mt5.get("trades"))
    py_pnl = _safe_float(py.get("net_pnl"))
    mt5_pnl = _safe_float(mt5.get("net_pnl"))
    trade_gap_pct = 0.0 if py_trades <= 0 else (py_trades - mt5_trades) / py_trades
    reasons: list[str] = []
    if py_pnl > 0 and mt5_pnl < 0:
        reasons.append("pnl_sign_flip")
    if abs(trade_gap_pct) > 0.15:
        reasons.append("trade_count_gap_gt_15pct")
    if _safe_float(mt5.get("profit_factor")) < 1.0:
        reasons.append("mt5_profit_factor_below_1")
    if _safe_float(mt5.get("max_drawdown")) > 25.0:
        reasons.append("mt5_drawdown_above_25pct")
    if mt5_pnl <= 0:
        reasons.append("mt5_non_positive_pnl")
    return {
        "compare_path": str(compare_path.resolve()),
        "python_summary_path": compare.get("python_backtest_summary_path", ""),
        "mt5_summary_path": compare.get("mt5_export_summary_path", ""),
        "python_trades": py_trades,
        "mt5_trades": mt5_trades,
        "trade_gap": py_trades - mt5_trades,
        "trade_gap_pct": trade_gap_pct,
        "python_net_pnl": py_pnl,
        "mt5_net_pnl": mt5_pnl,
        "pnl_gap": py_pnl - mt5_pnl,
        "python_profit_factor": _safe_float(py.get("profit_factor")),
        "mt5_profit_factor": _safe_float(mt5.get("profit_factor")),
        "python_max_drawdown": _safe_float(py.get("max_drawdown")),
        "mt5_max_drawdown": _safe_float(mt5.get("max_drawdown")),
        "python_win_rate": _safe_float(py.get("win_rate")),
        "mt5_win_rate": _safe_float(mt5.get("win_rate")),
        "final_signal_count_delta": compare.get("final_signal_count_delta"),
        "director_signal_count_delta": compare.get("director_signal_count_delta"),
        "risk_reasons": reasons,
        "execution_verdict": "passed" if not reasons else "blocked",
    }


def build_summary(plan_path: Path, output_dir: Path) -> dict[str, Any]:
    plan = _read_json(plan_path, {})
    rows: list[dict[str, Any]] = []
    parity_dir = ROOT / "outputs" / "parity"
    jobs_root = ROOT / ".runtime" / "jobs"

    for job in list(plan.get("jobs", []) or []):
        payload = dict(job.get("payload", {}) or {})
        job_id = str(job.get("job_id", "") or "")
        request = _read_json(jobs_root / f"{job_id}_request.json", {})
        result = _read_json(jobs_root / f"{job_id}_result.json", {})
        if isinstance(request.get("payload"), dict):
            payload = dict(request.get("payload") or payload)
        result_payload = dict(result.get("payload", {}) or {})
        label = _label_from_payload(payload)
        compare_path = parity_dir / f"compare_{label}.json"
        metrics = _metrics_from_compare(compare_path) if compare_path.exists() else {}
        unexpected = list(result_payload.get("unexpected_outputs", []) or [])
        status = str(result.get("status", request.get("status", job.get("status", ""))) or "")
        integrity_reasons: list[str] = []
        if not compare_path.exists():
            integrity_reasons.append("missing_compare_artifact")
        if unexpected:
            integrity_reasons.append("unexpected_outputs_changed")
        if status not in {"finished", "completed"}:
            integrity_reasons.append(f"job_status_{status or 'unknown'}")
        row = {
            "job_id": job_id,
            "job_status": status,
            "kind": job.get("kind", request.get("kind", "")),
            "model_id": payload.get("expected_model_id", ""),
            "symbol": payload.get("symbol", ""),
            "timeframe": payload.get("timeframe", ""),
            "stack_family": payload.get("stack_family", ""),
            "start_date": payload.get("start_date", ""),
            "end_date": payload.get("end_date", ""),
            "entry_confidence_threshold": payload.get("entry_confidence_threshold", ""),
            "label": label,
            "compare_exists": compare_path.exists(),
            "unexpected_outputs": unexpected,
            "integrity_verdict": "passed" if not integrity_reasons else "blocked",
            "integrity_reasons": integrity_reasons,
            **metrics,
        }
        rows.append(row)

    active_processes: list[dict[str, Any]] = []
    if JobWorker is not None:
        try:
            active_processes = JobWorker.from_root(ROOT)._active_project_mutating_processes()
        except Exception:
            active_processes = []

    by_model: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = f"{row.get('model_id')}:{row.get('symbol')}:{row.get('timeframe')}:{row.get('stack_family')}"
        bucket = by_model.setdefault(
            key,
            {
                "windows": 0,
                "clean_finished_windows": 0,
                "mt5_positive_windows": 0,
                "execution_blocked_windows": 0,
                "integrity_blocked_windows": 0,
                "risk_reasons": {},
            },
        )
        bucket["windows"] += 1
        if row.get("integrity_verdict") == "passed":
            bucket["clean_finished_windows"] += 1
        if _safe_float(row.get("mt5_net_pnl")) > 0:
            bucket["mt5_positive_windows"] += 1
        if row.get("execution_verdict") == "blocked":
            bucket["execution_blocked_windows"] += 1
        if row.get("integrity_verdict") == "blocked":
            bucket["integrity_blocked_windows"] += 1
        for reason in list(row.get("risk_reasons", []) or []) + list(row.get("integrity_reasons", []) or []):
            bucket["risk_reasons"][reason] = int(bucket["risk_reasons"].get(reason, 0)) + 1

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "matrix.csv"
    fieldnames = sorted({key for row in rows for key in row.keys()})
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value for key, value in row.items()})

    summary = {
        "schema_version": "clean_oos_parity_matrix_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "plan_path": str(plan_path.resolve()),
        "output_dir": str(output_dir.resolve()),
        "csv_path": str(csv_path.resolve()),
        "rows": rows,
        "by_model": by_model,
        "active_mutating_processes": active_processes,
        "clean_room_verdict": "blocked" if active_processes or any(row.get("integrity_verdict") == "blocked" for row in rows) else "passed",
    }
    json_path = output_dir / "summary.json"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    report_path = output_dir / "REPORT.md"
    report_path.write_text(_render_report(summary), encoding="utf-8")
    summary["json_path"] = str(json_path.resolve())
    summary["report_path"] = str(report_path.resolve())
    return summary


def _render_report(summary: dict[str, Any]) -> str:
    lines = [
        "# Clean OOS Python vs MT5 Parity Matrix",
        "",
        f"- Plan: `{summary.get('plan_path')}`",
        f"- Clean-room verdict: `{summary.get('clean_room_verdict')}`",
        f"- Active mutating processes: `{len(summary.get('active_mutating_processes', []) or [])}`",
        "",
        "## Model Summary",
        "",
        "| Model | Windows | Clean finished | MT5 positive | Execution blocked | Integrity blocked | Main reasons |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for model, row in sorted(dict(summary.get("by_model", {}) or {}).items()):
        reasons = ", ".join(f"{key}:{value}" for key, value in sorted(dict(row.get("risk_reasons", {}) or {}).items()))
        lines.append(
            f"| {model} | {row.get('windows', 0)} | {row.get('clean_finished_windows', 0)} | "
            f"{row.get('mt5_positive_windows', 0)} | {row.get('execution_blocked_windows', 0)} | "
            f"{row.get('integrity_blocked_windows', 0)} | {reasons or '-'} |"
        )
    lines.extend(
        [
            "",
            "## Window Matrix",
            "",
            "| Model | Window | Job | Integrity | Execution | Py PnL | MT5 PnL | Py PF | MT5 PF | MT5 DD | Reasons |",
            "|---|---|---|---|---|---:|---:|---:|---:|---:|---|",
        ]
    )
    for row in sorted(summary.get("rows", []) or [], key=lambda item: (str(item.get("model_id")), str(item.get("start_date")))):
        reasons = ", ".join(list(row.get("integrity_reasons", []) or []) + list(row.get("risk_reasons", []) or []))
        lines.append(
            f"| {row.get('model_id')} {row.get('symbol')} | {row.get('start_date')}..{row.get('end_date')} | "
            f"{row.get('job_status')} | {row.get('integrity_verdict')} | {row.get('execution_verdict', '-')} | "
            f"{_safe_float(row.get('python_net_pnl')):.2f} | {_safe_float(row.get('mt5_net_pnl')):.2f} | "
            f"{_safe_float(row.get('python_profit_factor')):.3f} | {_safe_float(row.get('mt5_profit_factor')):.3f} | "
            f"{_safe_float(row.get('mt5_max_drawdown')):.2f} | {reasons or '-'} |"
        )
    if summary.get("active_mutating_processes"):
        lines.extend(["", "## Active Mutating Processes", ""])
        for row in summary.get("active_mutating_processes", []) or []:
            lines.append(f"- PID `{row.get('process_id')}` `{row.get('name')}`: `{row.get('command_line')}`")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize clean OOS Python vs MT5 parity jobs.")
    parser.add_argument("--plan", required=True, help="Path to clean_oos plan JSON.")
    parser.add_argument("--output-dir", default="", help="Output directory. Defaults to research/validation/clean_oos_parity_matrix_<timestamp>.")
    args = parser.parse_args()
    plan_path = Path(args.plan).resolve()
    output_dir = Path(args.output_dir).resolve() if args.output_dir else ROOT / "research" / "validation" / f"clean_oos_parity_matrix_{datetime.now().strftime('%Y%m%dT%H%M%S')}"
    summary = build_summary(plan_path, output_dir)
    print(json.dumps({"report_path": summary["report_path"], "csv_path": summary["csv_path"], "clean_room_verdict": summary["clean_room_verdict"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
