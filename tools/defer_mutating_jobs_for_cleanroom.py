from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _write_event(jobs_root: Path, job_id: str, event: dict[str, Any]) -> None:
    safe_id = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in str(job_id)) or "job"
    row = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **event}
    with (jobs_root / f"{safe_id}.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def _is_mutating_kind(kind: str, include_training: bool, include_backtest: bool) -> bool:
    normalized = str(kind or "").strip().lower()
    if include_training and normalized in {"training_run", "train", "train_stack"}:
        return True
    if include_backtest and normalized in {"backtest", "mt5_backtest"}:
        return True
    return False


def run(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    jobs_root = root / ".runtime" / "jobs"
    action = str(args.action or "defer").lower()
    changed: list[dict[str, Any]] = []
    scanned = 0
    for request_path in sorted(jobs_root.glob("*_request.json")):
        request = _read_json(request_path, {})
        if not isinstance(request, dict):
            continue
        scanned += 1
        job_id = str(request.get("job_id", "") or request_path.name.removesuffix("_request.json"))
        kind = str(request.get("kind", "") or "")
        status = str(request.get("status", "") or "").lower()
        payload = dict(request.get("payload", {}) or {})
        if bool(payload.get("cleanroom_required") or payload.get("cleanroom_rerun_of_plan")) and not bool(args.include_cleanroom):
            continue
        if not _is_mutating_kind(kind, bool(args.include_training), bool(args.include_backtests)):
            continue
        if action == "defer":
            if status not in {"queued", "pending"}:
                continue
            request["status"] = "deferred_cleanroom"
            request["deferred_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            request["defer_reason"] = str(args.reason or "cleanroom_oos_validation")
            if not bool(args.dry_run):
                _write_json(request_path, request)
                _write_event(
                    jobs_root,
                    job_id,
                    {"event": "job_deferred_for_cleanroom", "status": "deferred_cleanroom", "kind": kind, "reason": request["defer_reason"]},
                )
            changed.append({"job_id": job_id, "kind": kind, "from": status, "to": "deferred_cleanroom"})
        elif action == "resume":
            if status != "deferred_cleanroom":
                continue
            request["status"] = "queued"
            request["resumed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            request["resume_reason"] = str(args.reason or "cleanroom_oos_validation_done")
            if not bool(args.dry_run):
                _write_json(request_path, request)
                _write_event(
                    jobs_root,
                    job_id,
                    {"event": "job_resumed_after_cleanroom", "status": "queued", "kind": kind, "reason": request["resume_reason"]},
                )
            changed.append({"job_id": job_id, "kind": kind, "from": status, "to": "queued"})
        else:
            raise ValueError(f"Unsupported action: {action}")
    payload = {
        "schema_version": "defer_mutating_jobs_for_cleanroom_v1",
        "action": action,
        "dry_run": bool(args.dry_run),
        "scanned": scanned,
        "changed_count": len(changed),
        "changed": changed,
    }
    if args.output:
        output_path = Path(args.output).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        payload["output_path"] = str(output_path)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Temporarily defer queued mutating jobs to open a clean-room validation window.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--action", choices=["defer", "resume"], default="defer")
    parser.add_argument("--include-training", action="store_true", default=True)
    parser.add_argument("--include-backtests", action="store_true")
    parser.add_argument("--include-cleanroom", action="store_true", help="Also defer/resume jobs that were created by cleanroom_oos_rerun.py.")
    parser.add_argument("--reason", default="")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    payload = run(args)
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
