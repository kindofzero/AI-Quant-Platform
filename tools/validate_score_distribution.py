from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from quality_gates import score_distribution_gate


DEFAULT_DYNAMIC_MARKERS = (
    "school_ev_score",
    "school_ev_lcb",
    "school_risk_multiplier",
)


def _utc_stamp() -> str:
    return f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"


def _resolve_paths(root: Path, patterns: list[str]) -> list[Path]:
    paths: list[Path] = []
    for pattern in patterns:
        text = str(pattern or "").strip()
        if not text:
            continue
        candidate = Path(text)
        if candidate.is_file():
            paths.append(candidate.resolve())
            continue
        matches = sorted(root.glob(text))
        if matches:
            paths.extend(path.resolve() for path in matches if path.is_file())
            continue
        matches = sorted(Path().glob(text))
        paths.extend(path.resolve() for path in matches if path.is_file())
    seen: set[str] = set()
    unique: list[Path] = []
    for path in paths:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        unique.append(path)
    return unique


def _expected_dynamic_columns(frame: pd.DataFrame, explicit: list[str], *, file_name: str = "") -> list[str]:
    expected = {str(column) for column in explicit if str(column).strip()}
    auto_dynamic = "schoolrisk_on" in str(file_name or "").lower()
    if not auto_dynamic:
        return sorted(expected)
    for column in frame.columns:
        lower = str(column).lower()
        if any(marker in lower for marker in DEFAULT_DYNAMIC_MARKERS):
            expected.add(str(column))
    return sorted(expected)


def _file_report(path: Path, explicit_dynamic: list[str], min_rows: int, min_std: float) -> dict[str, Any]:
    try:
        frame = pd.read_csv(path)
    except Exception as exc:
        return {
            "path": str(path),
            "name": path.name,
            "verdict": "blocked",
            "errors": [f"read_error:{exc.__class__.__name__}:{exc}"],
            "warnings": [],
            "rows": [],
        }
    expected = _expected_dynamic_columns(frame, explicit_dynamic, file_name=path.name)
    gate = score_distribution_gate(
        frame,
        expected_dynamic_columns=expected,
        min_rows=min_rows,
        min_std=min_std,
    )
    return {
        "path": str(path),
        "name": path.name,
        "row_count": int(len(frame)),
        "expected_dynamic_columns": expected,
        **gate,
    }


def _aggregate_status(files: list[dict[str, Any]]) -> str:
    if any(row.get("errors") for row in files):
        return "blocked"
    if any(row.get("warnings") for row in files):
        return "review"
    return "passed"


def _markdown(payload: dict[str, Any]) -> str:
    files = list(payload.get("files", []) or [])
    lines = [
        "# Score Distribution Gate Report",
        "",
        f"- Created: `{payload.get('created_at')}`",
        f"- Verdict: `{payload.get('verdict')}`",
        f"- Files checked: `{len(files)}`",
        "",
        "## File Verdicts",
        "",
        "| File | Rows | Verdict | Expected Dynamic | Errors | Warnings |",
        "|---|---:|---|---:|---|---|",
    ]
    for row in files:
        errors = ", ".join(str(item) for item in list(row.get("errors", []) or [])[:4])
        warnings = ", ".join(str(item) for item in list(row.get("warnings", []) or [])[:4])
        lines.append(
            f"| {row.get('name')} | {int(row.get('row_count', 0) or 0)} | {row.get('verdict')} | "
            f"{len(row.get('expected_dynamic_columns', []) or [])} | {errors} | {warnings} |"
        )
    lines.extend(["", "## Dynamic Column Stats", ""])
    for row in files:
        dynamic_rows = [item for item in list(row.get("rows", []) or []) if item.get("expected_dynamic")]
        if not dynamic_rows:
            continue
        lines.append(f"### {row.get('name')}")
        lines.append("")
        lines.append("| Column | Count | Std | Min | P50 | Max | Unique |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for item in dynamic_rows:
            lines.append(
                f"| {item.get('column')} | {int(item.get('count', 0))} | {float(item.get('std', 0.0)):.10f} | "
                f"{float(item.get('min', 0.0)):.6f} | {float(item.get('p50', 0.0)):.6f} | "
                f"{float(item.get('max', 0.0)):.6f} | {int(item.get('unique_rounded_6', 0))} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate score and risk multiplier distributions in trade outputs.")
    parser.add_argument("patterns", nargs="*", help="File paths or glob patterns. Defaults to outputs/*_trades.csv.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--dynamic-column", action="append", default=[], help="Expected dynamic column name. Can be repeated.")
    parser.add_argument("--min-rows", type=int, default=20)
    parser.add_argument("--min-std", type=float, default=1e-9)
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    patterns = args.patterns or ["outputs/*_trades.csv"]
    paths = _resolve_paths(root, patterns)
    files = [_file_report(path, list(args.dynamic_column or []), args.min_rows, args.min_std) for path in paths]
    payload = {
        "schema_version": "score_distribution_batch_v1",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "root": str(root),
        "verdict": _aggregate_status(files),
        "patterns": patterns,
        "files": files,
    }
    output_dir = Path(args.output_dir).resolve() if args.output_dir else root / "research" / "validation" / f"score_distribution_gate_{_utc_stamp()}"
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "score_distribution_report.json"
    report_path = output_dir / "REPORT.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    report_path.write_text(_markdown(payload), encoding="utf-8")
    print(str(report_path.resolve()))
    print(str(json_path.resolve()))
    return 0 if payload["verdict"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
