from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(slots=True)
class ModelRegistryEntry:
    model_name: str
    version: str
    artifact_path: str
    status: str
    metrics: dict[str, float]
    train_window: str = ""
    valid_window: str = ""
    features_version: str = "legacy_v1"
    created_at: str = ""
    notes: str = ""


class FileModelRegistry:
    def __init__(self, registry_dir: str | Path) -> None:
        self.registry_dir = Path(registry_dir)
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.registry_dir / "model_registry.json"

    def _load_index(self) -> list[dict[str, object]]:
        if not self.index_path.exists():
            return []
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _save_index(self, entries: list[dict[str, object]]) -> None:
        self.index_path.write_text(json.dumps(entries, indent=2), encoding="utf-8")

    def register(self, entry: ModelRegistryEntry) -> None:
        payload = asdict(entry)
        if not payload["created_at"]:
            payload["created_at"] = datetime.now(timezone.utc).isoformat()
        entries = self._load_index()
        entries.append(payload)
        self._save_index(entries)

    def list_entries(self, model_name: str | None = None) -> list[ModelRegistryEntry]:
        entries = self._load_index()
        if model_name:
            entries = [entry for entry in entries if entry.get("model_name") == model_name]
        return [ModelRegistryEntry(**entry) for entry in entries]

    def latest(self, model_name: str) -> ModelRegistryEntry | None:
        entries = self.list_entries(model_name=model_name)
        if not entries:
            return None
        return entries[-1]
