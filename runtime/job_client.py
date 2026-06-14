from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from runtime.api_server import ApiDataService


@dataclass(slots=True)
class LocalJobClient:
    """Tiny local queue client used by GUI/CLI without starting HTTP API."""

    project_root: Path

    @classmethod
    def from_root(cls, project_root: str | Path | None = None) -> "LocalJobClient":
        return cls(Path(project_root or Path.cwd()).resolve())

    @property
    def service(self) -> ApiDataService:
        return ApiDataService.from_root(self.project_root)

    def enqueue(self, kind: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.service.create_queued_job(kind=kind, payload=payload or {})

    def enqueue_backtest(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.enqueue("backtest", payload or {})

    def enqueue_training_run(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.enqueue("training_run", payload or {})

    def list_jobs(self, *, limit: int = 50) -> dict[str, Any]:
        return self.service.list_jobs(limit=limit)

    def get_job(self, job_id: str, *, tail: int = 200) -> dict[str, Any]:
        return self.service.get_job(job_id, tail=tail)

    def get_job_log(self, job_id: str, *, max_chars: int = 20000) -> dict[str, Any]:
        return self.service.get_job_log(job_id, max_chars=max_chars)

    def list_manifests(self, *, limit: int = 100, category: str | None = None) -> dict[str, Any]:
        return self.service.list_manifests(limit=limit, category=category)

    def list_diagnostics(self, *, limit: int = 100, category: str | None = None, severity: str | None = None) -> dict[str, Any]:
        return self.service.list_diagnostics(limit=limit, category=category, severity=severity)

    def clear_diagnostics(self) -> dict[str, Any]:
        return self.service.clear_diagnostics()

    def system_snapshot(self, *, bridge_host: str = "127.0.0.1", bridge_port: int = 8765) -> dict[str, Any]:
        return self.service.system_snapshot(bridge_host=bridge_host, bridge_port=bridge_port)

    def latest_startup_timing(self) -> dict[str, Any]:
        return self.service.latest_startup_timing()

    def cancel(self, job_id: str, *, reason: str = "cancelled_by_local_client") -> dict[str, Any]:
        return self.service.cancel_queued_job(job_id, reason=reason)
