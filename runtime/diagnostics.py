from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_text(value: Any, *, limit: int = 2000) -> str:
    text = " ".join(str(value or "").strip().split())
    if len(text) > limit:
        return text[: limit - 3] + "..."
    return text


@dataclass(slots=True)
class DiagnosticsStore:
    project_root: Path

    @classmethod
    def from_root(cls, project_root: str | Path | None = None) -> "DiagnosticsStore":
        return cls(Path(project_root or Path.cwd()).resolve())

    @property
    def root(self) -> Path:
        return self.project_root / ".runtime" / "diagnostics"

    @property
    def events_path(self) -> Path:
        return self.root / "events.jsonl"

    def append(self, record: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "ts": record.get("ts") or utc_now_iso(),
            "category": safe_text(record.get("category", "General"), limit=120),
            "severity": safe_text(record.get("severity", "info"), limit=40),
            "source": safe_text(record.get("source", "unknown"), limit=120),
            "message": safe_text(record.get("message", ""), limit=2000),
            "next_step": safe_text(record.get("next_step", ""), limit=2000),
            "job_id": safe_text(record.get("job_id", ""), limit=120),
            "run_id": safe_text(record.get("run_id", ""), limit=120),
            "context": record.get("context", {}) if isinstance(record.get("context", {}), dict) else {},
        }
        self.root.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
        return payload

    def list(self, *, limit: int = 100, category: str | None = None, severity: str | None = None) -> dict[str, Any]:
        if not self.events_path.exists():
            return {"total": 0, "items": [], "path": str(self.events_path)}
        rows: list[dict[str, Any]] = []
        try:
            lines = self.events_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            return {"total": 0, "items": [], "path": str(self.events_path), "error": "cannot_read_diagnostics"}
        for line in reversed(lines):
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
            except Exception:
                continue
            if not isinstance(payload, dict):
                continue
            if category and str(payload.get("category", "") or "").lower() != category.lower():
                continue
            if severity and str(payload.get("severity", "") or "").lower() != severity.lower():
                continue
            rows.append(payload)
            if len(rows) >= max(1, min(int(limit or 100), 1000)):
                break
        return {"total": len(rows), "items": rows, "path": str(self.events_path)}

    def clear(self) -> dict[str, Any]:
        self.root.mkdir(parents=True, exist_ok=True)
        backup_path = ""
        if self.events_path.exists():
            backup = self.root / f"events_cleared_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
            self.events_path.replace(backup)
            backup_path = str(backup)
        self.events_path.write_text("", encoding="utf-8")
        return {"status": "cleared", "path": str(self.events_path), "backup_path": backup_path}
