from __future__ import annotations

import argparse
import csv
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from runtime.diagnostics import DiagnosticsStore
from runtime.system_snapshot import build_system_snapshot
from runtime.startup_timing import latest_startup_timing
from runtime.quality_guard import LocalJobStore
from training.experiment_leaderboard import ExperimentLeaderboard


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(path: Path, default: Any) -> Any:
    try:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _safe_job_id(text: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in str(text)) or "job"


@dataclass(slots=True)
class ApiDataService:
    """Read-only service layer for the desktop app and future web/API clients."""

    project_root: Path

    @classmethod
    def from_root(cls, project_root: str | Path | None = None) -> "ApiDataService":
        return cls(Path(project_root or Path.cwd()).resolve())

    @property
    def experiments_path(self) -> Path:
        return self.project_root / "research" / "experiments" / "experiment_registry.json"

    @property
    def leaderboard_summary_path(self) -> Path:
        return self.project_root / "research" / "leaderboards" / "experiment_leaderboard_summary.json"

    @property
    def jobs_root(self) -> Path:
        return self.project_root / ".runtime" / "jobs"

    @property
    def diagnostics_store(self) -> DiagnosticsStore:
        return DiagnosticsStore.from_root(self.project_root)

    @property
    def job_store(self) -> LocalJobStore:
        return LocalJobStore(self.jobs_root)

    @property
    def model_number_index_path(self) -> Path:
        return self.project_root / "models" / "model_number_index.json"

    @property
    def manifests_root(self) -> Path:
        return self.project_root / "datasets" / "manifests"

    @property
    def legacy_model_registry_path(self) -> Path:
        return self.project_root / "training" / "registry" / "model_registry.json"

    def health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "AI Quant Platform API",
            "time": _utc_now_iso(),
            "project_root": str(self.project_root),
            "paths": {
                "experiments": str(self.experiments_path),
                "leaderboard_summary": str(self.leaderboard_summary_path),
                "jobs": str(self.jobs_root),
                "manifests": str(self.manifests_root),
                "model_number_index": str(self.model_number_index_path),
                "diagnostics": str(self.diagnostics_store.events_path),
                "startup_timing": str(self.project_root / ".runtime" / "startup" / "latest_startup.json"),
            },
        }

    def status(self) -> dict[str, Any]:
        experiments = self._experiment_rows()
        jobs = self.list_jobs(limit=10)
        models = self.list_models(limit=10)
        diagnostics = self.list_diagnostics(limit=1)
        latest_diagnostics = diagnostics.get("items", []) if isinstance(diagnostics, dict) else []
        return {
            "status": "ok",
            "time": _utc_now_iso(),
            "counts": {
                "experiments": len(experiments),
                "models": len(models.get("items", [])),
                "jobs_seen": jobs.get("total", 0),
                "diagnostics_seen": diagnostics.get("total", 0) if isinstance(diagnostics, dict) else 0,
            },
            "latest_job": jobs.get("items", [None])[0] if jobs.get("items") else None,
            "latest_experiment": experiments[0] if experiments else None,
            "latest_diagnostic": latest_diagnostics[0] if latest_diagnostics else None,
        }

    def _experiment_rows(self) -> list[dict[str, Any]]:
        rows = _read_json(self.experiments_path, [])
        if not isinstance(rows, list):
            return []
        normalized = [row for row in rows if isinstance(row, dict)]
        normalized.sort(key=lambda row: str(row.get("created_at", "") or ""), reverse=True)
        return normalized

    def list_experiments(
        self,
        *,
        limit: int = 100,
        run_type: str | None = None,
        symbol: str | None = None,
        status: str | None = None,
        reproducibility_status: str | None = None,
    ) -> dict[str, Any]:
        rows = self._experiment_rows()
        if run_type:
            rows = [row for row in rows if str(row.get("run_type", "") or "").lower() == run_type.lower()]
        if symbol:
            rows = [row for row in rows if str(row.get("symbol", "") or "").lower() == symbol.lower()]
        if status:
            rows = [row for row in rows if str(row.get("status", "") or "").lower() == status.lower()]
        if reproducibility_status:
            rows = [
                row
                for row in rows
                if str(row.get("reproducibility_status", "") or "").lower() == reproducibility_status.lower()
            ]
        total = len(rows)
        return {"total": total, "items": rows[: max(1, min(limit, 1000))]}

    def get_experiment(self, run_id: str) -> dict[str, Any]:
        run_id = str(run_id or "").strip()
        for row in self._experiment_rows():
            if str(row.get("run_id", "") or "") == run_id:
                return row
        return {"error": "experiment_not_found", "run_id": run_id}

    def leaderboard_summary(self) -> dict[str, Any]:
        payload = _read_json(self.leaderboard_summary_path, {})
        return payload if isinstance(payload, dict) else {}

    def list_manifests(self, *, limit: int = 100, category: str | None = None) -> dict[str, Any]:
        root = self.manifests_root
        if not root.exists():
            return {"total": 0, "items": []}
        category_slug = _safe_job_id(category) if category else ""
        base = root / category_slug if category_slug else root
        if not base.exists() or not base.is_dir():
            return {"total": 0, "items": []}
        paths = sorted(base.rglob("*.json"), key=lambda path: path.stat().st_mtime, reverse=True)
        items: list[dict[str, Any]] = []
        for path in paths[: max(1, min(limit, 1000))]:
            rel = path.relative_to(root)
            stat = path.stat()
            item: dict[str, Any] = {
                "path": str(path),
                "relative_path": str(rel),
                "category": rel.parts[0] if rel.parts else "",
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds"),
            }
            preview = _read_json(path, {})
            if isinstance(preview, dict):
                item.update(
                    {
                        "symbol": preview.get("symbol", preview.get("primary_symbol", "")),
                        "timeframe": preview.get("timeframe", preview.get("primary_timeframe", "")),
                        "rows": preview.get("rows", preview.get("total_rows", "")),
                        "source": preview.get("source", preview.get("kind", "")),
                    }
                )
            items.append(item)
        return {"total": len(paths), "items": items}

    def list_models(
        self,
        *,
        limit: int = 100,
        symbol: str | None = None,
        family: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        records_payload = _read_json(self.model_number_index_path, {})
        records = records_payload.get("records") if isinstance(records_payload, dict) else {}
        items: list[dict[str, Any]] = []
        if isinstance(records, dict):
            for record in records.values():
                if isinstance(record, dict):
                    items.append(record)
        legacy = _read_json(self.legacy_model_registry_path, [])
        if isinstance(legacy, list):
            for record in legacy:
                if isinstance(record, dict):
                    item = dict(record)
                    item.setdefault("source", "legacy_model_registry")
                    items.append(item)
        if symbol:
            items = [item for item in items if str(item.get("symbol", "") or "").lower() == symbol.lower()]
        if family:
            items = [
                item
                for item in items
                if str(item.get("stack_family", item.get("model_name", "")) or "").lower() == family.lower()
            ]
        if status:
            items = [item for item in items if str(item.get("status", "") or "").lower() == status.lower()]
        items.sort(key=lambda item: str(item.get("trained_at", item.get("created_at", "")) or ""), reverse=True)
        return {"total": len(items), "items": items[: max(1, min(limit, 1000))]}

    def _read_job_events(self, path: Path, *, tail: int | None = None) -> list[dict[str, Any]]:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except Exception:
            return []
        if tail is not None and tail > 0:
            lines = lines[-tail:]
        events: list[dict[str, Any]] = []
        for line in lines:
            try:
                payload = json.loads(line)
                if isinstance(payload, dict):
                    events.append(payload)
            except Exception:
                continue
        return events

    def list_jobs(self, *, limit: int = 50) -> dict[str, Any]:
        if not self.jobs_root.exists():
            return {"total": 0, "items": []}
        items: list[dict[str, Any]] = []
        for path in self.jobs_root.glob("*.jsonl"):
            job_id = path.stem
            events = self._read_job_events(path, tail=1)
            last_event = events[-1] if events else {}
            result = _read_json(self.jobs_root / f"{job_id}_result.json", {})
            request = _read_json(self.jobs_root / f"{job_id}_request.json", {})
            status = str(
                result.get("status", "")
                or request.get("status", "")
                or last_event.get("status", "")
                or last_event.get("event", "unknown")
            )
            items.append(
                {
                    "job_id": job_id,
                    "status": status,
                    "updated_at": last_event.get("ts", ""),
                    "kind": result.get("kind", request.get("kind", "")),
                    "last_event": last_event,
                    "request_path": str(self.jobs_root / f"{job_id}_request.json")
                    if (self.jobs_root / f"{job_id}_request.json").exists()
                    else "",
                    "result_path": str(self.jobs_root / f"{job_id}_result.json")
                    if (self.jobs_root / f"{job_id}_result.json").exists()
                    else "",
                }
            )
        items.sort(key=lambda item: str(item.get("updated_at", "") or ""), reverse=True)
        return {"total": len(items), "items": items[: max(1, min(limit, 1000))]}

    def list_diagnostics(
        self,
        *,
        limit: int = 100,
        category: str | None = None,
        severity: str | None = None,
    ) -> dict[str, Any]:
        return self.diagnostics_store.list(limit=limit, category=category, severity=severity)

    def clear_diagnostics(self) -> dict[str, Any]:
        return self.diagnostics_store.clear()

    def system_snapshot(self, *, bridge_host: str = "127.0.0.1", bridge_port: int = 8765) -> dict[str, Any]:
        return build_system_snapshot(self.project_root, bridge_host=bridge_host, bridge_port=bridge_port)

    def latest_startup_timing(self) -> dict[str, Any]:
        return latest_startup_timing(self.project_root)

    def get_job(self, job_id: str, *, tail: int = 200) -> dict[str, Any]:
        safe_id = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in str(job_id)) or "job"
        events_path = self.jobs_root / f"{safe_id}.jsonl"
        result_path = self.jobs_root / f"{safe_id}_result.json"
        request_path = self.jobs_root / f"{safe_id}_request.json"
        if not events_path.exists() and not result_path.exists() and not request_path.exists():
            return {"error": "job_not_found", "job_id": safe_id}
        return {
            "job_id": safe_id,
            "events_path": str(events_path),
            "request_path": str(request_path) if request_path.exists() else "",
            "result_path": str(result_path) if result_path.exists() else "",
            "request": _read_json(request_path, {}) if request_path.exists() else {},
            "result": _read_json(result_path, {}) if result_path.exists() else {},
            "events": self._read_job_events(events_path, tail=max(1, min(tail, 5000))) if events_path.exists() else [],
        }

    def get_job_log(self, job_id: str, *, max_chars: int = 20000) -> dict[str, Any]:
        job = self.get_job(job_id, tail=500)
        if job.get("error"):
            return job
        result = job.get("result", {})
        payload = result.get("payload", {}) if isinstance(result, dict) else {}
        process_log_path = payload.get("process_log_path") if isinstance(payload, dict) else None
        source_path = Path(process_log_path) if process_log_path else None
        if source_path and source_path.exists():
            text = source_path.read_text(encoding="utf-8", errors="replace")
            limit = max(1000, min(int(max_chars or 20000), 250000))
            truncated = len(text) > limit
            return {
                "job_id": job.get("job_id", job_id),
                "source": "process_log",
                "path": str(source_path),
                "truncated": truncated,
                "text": text[-limit:] if truncated else text,
            }
        events = job.get("events", [])
        lines = [json.dumps(event, ensure_ascii=False, default=str) for event in events if isinstance(event, dict)]
        text = "\n".join(lines)
        limit = max(1000, min(int(max_chars or 20000), 250000))
        truncated = len(text) > limit
        return {
            "job_id": job.get("job_id", job_id),
            "source": "events",
            "path": str(job.get("events_path", "") or ""),
            "truncated": truncated,
            "text": text[-limit:] if truncated else text,
        }

    def create_queued_job(self, *, kind: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        kind_slug = _safe_job_id(str(kind or "job").lower())
        job_id = f"api_{kind_slug}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        request = {
            "job_id": job_id,
            "kind": kind_slug,
            "status": "queued",
            "created_at": _utc_now_iso(),
            "payload": dict(payload or {}),
            "source": "api",
            "execution": "queued_only",
            "note": "Safe Phase 4 contract: queued only. A dedicated worker must consume this request before heavy execution.",
        }
        request_path = self.jobs_root / f"{job_id}_request.json"
        _write_json(request_path, request)
        self.job_store.write_event(job_id, {"event": "job_queued", "status": "queued", "request": request})
        return {"status": "queued", "job_id": job_id, "request_path": str(request_path), "request": request}

    def cancel_queued_job(self, job_id: str, *, reason: str = "cancelled_by_api") -> dict[str, Any]:
        safe_id = _safe_job_id(job_id)
        request_path = self.jobs_root / f"{safe_id}_request.json"
        request = _read_json(request_path, {})
        if not request:
            return {"error": "job_not_found_or_not_queued", "job_id": safe_id}
        if str(request.get("status", "") or "") not in {"queued", "pending"}:
            return {"status": "not_cancelled", "job_id": safe_id, "reason": f"status={request.get('status', '-')}"}
        request["status"] = "cancelled"
        request["cancelled_at"] = _utc_now_iso()
        request["cancel_reason"] = reason
        _write_json(request_path, request)
        self.job_store.write_event(safe_id, {"event": "job_cancelled", "status": "cancelled", "reason": reason})
        return {"status": "cancelled", "job_id": safe_id, "request_path": str(request_path)}

    def refresh_experiment_registry(self) -> dict[str, Any]:
        leaderboard = ExperimentLeaderboard(self.project_root)
        leaderboard.rebuild()
        rows = self._experiment_rows()
        return {"status": "finished", "entries": len(rows), "time": _utc_now_iso()}

    def export_experiments_csv(self, output_path: str | Path | None = None) -> dict[str, Any]:
        rows = self._experiment_rows()
        target = Path(output_path) if output_path else self.project_root / "research" / "experiments" / "experiment_registry_api_export.csv"
        target.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = sorted({key for row in rows for key in row.keys()})
        with target.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        return {"status": "finished", "path": str(target), "rows": len(rows)}


def create_app(project_root: str | Path | None = None):
    try:
        from fastapi import Body, FastAPI, HTTPException
    except Exception as exc:  # pragma: no cover - exercised when dependency is absent.
        raise RuntimeError("FastAPI is not installed. Install dependencies: pip install fastapi uvicorn") from exc

    service = ApiDataService.from_root(project_root)
    app = FastAPI(title="AI Quant Platform API", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, Any]:
        return service.health()

    @app.get("/status")
    def status() -> dict[str, Any]:
        return service.status()

    @app.get("/experiments")
    def experiments(
        limit: int = 100,
        run_type: str | None = None,
        symbol: str | None = None,
        status: str | None = None,
        reproducibility_status: str | None = None,
    ) -> dict[str, Any]:
        return service.list_experiments(
            limit=limit,
            run_type=run_type,
            symbol=symbol,
            status=status,
            reproducibility_status=reproducibility_status,
        )

    @app.get("/experiments/{run_id}")
    def experiment(run_id: str) -> dict[str, Any]:
        payload = service.get_experiment(run_id)
        if payload.get("error"):
            raise HTTPException(status_code=404, detail=payload)
        return payload

    @app.get("/leaderboard/summary")
    def leaderboard_summary() -> dict[str, Any]:
        return service.leaderboard_summary()

    @app.get("/manifests")
    def manifests(limit: int = 100, category: str | None = None) -> dict[str, Any]:
        return service.list_manifests(limit=limit, category=category)

    @app.get("/models")
    def models(limit: int = 100, symbol: str | None = None, family: str | None = None, status: str | None = None) -> dict[str, Any]:
        return service.list_models(limit=limit, symbol=symbol, family=family, status=status)

    @app.get("/jobs")
    def jobs(limit: int = 50) -> dict[str, Any]:
        return service.list_jobs(limit=limit)

    @app.get("/diagnostics")
    def diagnostics(limit: int = 100, category: str | None = None, severity: str | None = None) -> dict[str, Any]:
        return service.list_diagnostics(limit=limit, category=category, severity=severity)

    @app.get("/system/snapshot")
    def system_snapshot(bridge_host: str = "127.0.0.1", bridge_port: int = 8765) -> dict[str, Any]:
        return service.system_snapshot(bridge_host=bridge_host, bridge_port=bridge_port)

    @app.get("/system/startup/latest")
    def startup_latest() -> dict[str, Any]:
        return service.latest_startup_timing()

    @app.post("/jobs")
    def create_job(request: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
        kind = str(request.get("kind", "job") or "job")
        payload = request.get("payload", {})
        if not isinstance(payload, dict):
            payload = {"value": payload}
        return service.create_queued_job(kind=kind, payload=payload)

    @app.get("/jobs/{job_id}")
    def job(job_id: str, tail: int = 200) -> dict[str, Any]:
        payload = service.get_job(job_id, tail=tail)
        if payload.get("error"):
            raise HTTPException(status_code=404, detail=payload)
        return payload

    @app.get("/jobs/{job_id}/logs")
    def job_logs(job_id: str, max_chars: int = 20000) -> dict[str, Any]:
        payload = service.get_job_log(job_id, max_chars=max_chars)
        if payload.get("error"):
            raise HTTPException(status_code=404, detail=payload)
        return payload

    @app.post("/jobs/{job_id}/cancel")
    def cancel_job(job_id: str, reason: str = "cancelled_by_api") -> dict[str, Any]:
        payload = service.cancel_queued_job(job_id, reason=reason)
        if payload.get("error"):
            raise HTTPException(status_code=404, detail=payload)
        return payload

    @app.post("/jobs/refresh-registry")
    def refresh_registry() -> dict[str, Any]:
        return service.refresh_experiment_registry()

    @app.post("/exports/experiments-csv")
    def export_experiments_csv(output_path: str | None = None) -> dict[str, Any]:
        return service.export_experiments_csv(output_path)

    @app.post("/diagnostics/clear")
    def clear_diagnostics() -> dict[str, Any]:
        return service.clear_diagnostics()

    @app.post("/backtests")
    def queue_backtest(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
        return service.create_queued_job(kind="backtest", payload=payload)

    @app.post("/training-runs")
    def queue_training_run(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
        return service.create_queued_job(kind="training_run", payload=payload)

    return app


def run(project_root: str | Path | None = None, host: str = "127.0.0.1", port: int = 8787) -> None:
    try:
        import uvicorn
    except Exception as exc:
        raise RuntimeError("uvicorn is not installed. Install dependencies: pip install fastapi uvicorn") from exc
    uvicorn.run(create_app(project_root), host=host, port=port, log_level="info")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AI Quant Platform local API service.")
    parser.add_argument("--root", default=str(Path.cwd()), help="Project root. Defaults to current working directory.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host. Keep 127.0.0.1 for local-only access.")
    parser.add_argument("--port", type=int, default=8787, help="Bind port.")
    args = parser.parse_args()
    run(args.root, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
