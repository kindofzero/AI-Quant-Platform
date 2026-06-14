from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _safe_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


@dataclass
class StartupTimer:
    """Tiny best-effort startup profiler for the desktop GUI.

    The timer is intentionally passive: it never imports ML/MT5 code, never raises
    to callers, and writes only small JSON files under `.runtime/startup`.
    """

    project_root: Path
    run_id: str = field(default_factory=lambda: datetime.now().strftime("%Y%m%d_%H%M%S"))
    started_at_perf: float = field(default_factory=time.perf_counter)
    started_at: str = field(default_factory=_utc_now_iso)
    events: list[dict[str, Any]] = field(default_factory=list)
    _last_perf: float = field(default_factory=time.perf_counter)
    _finished: bool = False

    @classmethod
    def from_root(cls, project_root: str | Path | None = None) -> "StartupTimer":
        return cls(Path(project_root or Path.cwd()).resolve())

    @property
    def startup_dir(self) -> Path:
        return self.project_root / ".runtime" / "startup"

    @property
    def output_path(self) -> Path:
        return self.startup_dir / f"startup_{self.run_id}.json"

    @property
    def latest_path(self) -> Path:
        return self.startup_dir / "latest_startup.json"

    def mark(self, phase: str, detail: str = "", **extra: Any) -> None:
        try:
            now = time.perf_counter()
            elapsed_ms = round((now - self.started_at_perf) * 1000.0, 2)
            delta_ms = round((now - self._last_perf) * 1000.0, 2)
            self._last_perf = now
            event: dict[str, Any] = {
                "phase": str(phase or "unknown"),
                "detail": str(detail or ""),
                "elapsed_ms": elapsed_ms,
                "delta_ms": delta_ms,
                "time": _utc_now_iso(),
            }
            if extra:
                event.update(extra)
            self.events.append(event)
        except Exception:
            return

    def snapshot(self, *, status: str = "running") -> dict[str, Any]:
        elapsed_ms = round((time.perf_counter() - self.started_at_perf) * 1000.0, 2)
        slowest = sorted(
            self.events,
            key=lambda item: float(item.get("delta_ms", 0.0) or 0.0),
            reverse=True,
        )[:8]
        return {
            "status": status,
            "run_id": self.run_id,
            "project_root": str(self.project_root),
            "started_at": self.started_at,
            "finished_at": _utc_now_iso() if status != "running" else "",
            "elapsed_ms": elapsed_ms,
            "event_count": len(self.events),
            "events": list(self.events),
            "slowest_phases": slowest,
        }

    def flush(self, *, status: str = "running") -> None:
        try:
            payload = self.snapshot(status=status)
            _safe_write_json(self.output_path, payload)
            _safe_write_json(self.latest_path, payload)
        except Exception:
            return

    def finish(self, *, status: str = "ready", detail: str = "") -> None:
        if self._finished:
            return
        try:
            self.mark("startup_finish", detail)
            self._finished = True
            self.flush(status=status)
        except Exception:
            return


def latest_startup_timing(project_root: str | Path | None = None) -> dict[str, Any]:
    root = Path(project_root or Path.cwd()).resolve()
    path = root / ".runtime" / "startup" / "latest_startup.json"
    try:
        if not path.exists():
            return {"status": "missing", "path": str(path)}
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            payload.setdefault("path", str(path))
            return payload
    except Exception as exc:
        return {"status": "error", "path": str(path), "error": str(exc)}
    return {"status": "error", "path": str(path), "error": "invalid_payload"}
