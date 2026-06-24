from __future__ import annotations
import json
import glob
import os
from pathlib import Path
from typing import Any

from .config import settings
from .schemas import ModelRecord, ModelDetail


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def load_model_index() -> dict[str, Any]:
    return _read_json(settings.models_index_path)


def list_models() -> list[ModelRecord]:
    index = load_model_index()
    records = index.get("records", {})
    models: list[ModelRecord] = []
    seen_display_ids: dict[str, ModelRecord] = {}
    for key, rec in records.items():
        if not isinstance(rec, dict):
            continue
        display_id = rec.get("display_id", "")
        number = int(rec.get("number", 0) or 0)
        status_file = rec.get("status_file", "")
        is_catalog = "catalog" in key.lower()
        model = ModelRecord(
            number=number,
            display_id=display_id,
            status_file=str(status_file),
            symbol=rec.get("symbol", ""),
            timeframe=rec.get("timeframe", ""),
            stack_family=rec.get("stack_family", ""),
            scenario=rec.get("scenario", ""),
            trained_at=rec.get("trained_at", ""),
            is_active=is_catalog,
            kind="active" if is_catalog else "archived",
        )
        if is_catalog and display_id in seen_display_ids:
            seen_display_ids[display_id].is_active = True
            seen_display_ids[display_id].kind = "active"
            continue
        models.append(model)
        if display_id:
            seen_display_ids.setdefault(display_id, model)
    return models


def get_model_detail(display_id: str) -> ModelDetail | None:
    index = load_model_index()
    records = index.get("records", {})
    for key, rec in records.items():
        if not isinstance(rec, dict):
            continue
        if rec.get("display_id") != display_id:
            continue
        status_file = Path(rec.get("status_file", ""))
        if not status_file.exists():
            continue
        data = _read_json(status_file)
        components = data.get("components", [])
        artifacts_raw = data.get("artifact_exists", data.get("artifacts", {}))
        if isinstance(artifacts_raw, dict):
            artifacts = {k: bool(v) for k, v in artifacts_raw.items()}
        else:
            artifacts = {}
        catboost_metrics = {}
        for comp in components:
            if comp.get("component") == "catboost_meta":
                catboost_metrics = comp.get("metrics", {})
                break
        director_metrics = {}
        for comp in components:
            if comp.get("component") == "deep_director_stack":
                director_metrics = comp.get("metrics", {})
                break
        total_samples = 0
        for comp in components:
            total_samples = max(total_samples, int(comp.get("sample_count", 0) or 0))
        feature_count = 0
        for comp in components:
            feature_count = max(feature_count, int(comp.get("feature_count", 0) or 0))
        return ModelDetail(
            display_id=display_id,
            symbol=rec.get("symbol", ""),
            timeframe=rec.get("timeframe", ""),
            stack_family=rec.get("stack_family", ""),
            scenario=rec.get("scenario", ""),
            trained_at=rec.get("trained_at", ""),
            status=data.get("summary_status", "unknown"),
            summary_message=data.get("summary_message", ""),
            duration_human=data.get("duration_human", ""),
            components=components,
            artifacts=artifacts,
            metrics={
                "catboost": catboost_metrics,
                "director": director_metrics,
            },
            feature_count=feature_count,
            sample_count=total_samples,
        )
    return None


def get_system_status() -> dict[str, Any]:
    index = load_model_index()
    records = index.get("records", {})
    active = sum(1 for k, r in records.items() if isinstance(r, dict) and "catalog" in k)
    archived = sum(1 for k, r in records.items() if isinstance(r, dict) and "catalog" not in k)
    gpu_name = "N/A"
    gpu_available = False
    try:
        import subprocess
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            gpu_name = result.stdout.strip().split("\n")[0]
            gpu_available = True
    except Exception:
        pass
    disk_free = 0.0
    try:
        import shutil
        disk_free = round(shutil.disk_usage(str(settings.project_root)).free / (1024**3), 1)
    except Exception:
        pass
    mt5_connected = False
    try:
        mt5_path = settings.project_root / "models"
        mt5_connected = mt5_path.exists()
    except Exception:
        pass
    return {
        "mt5_connected": mt5_connected,
        "wsl_bridge": (settings.project_root / ".runtime" / "mamba2_sidecar").exists(),
        "gpu_available": gpu_available,
        "gpu_name": gpu_name,
        "disk_free_gb": disk_free,
        "active_models": active,
        "archived_versions": archived,
    }


def list_log_files() -> list[dict[str, str]]:
    logs_dir = settings.logs_dir
    if not logs_dir.exists():
        return []
    files = sorted(logs_dir.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
    result = []
    for f in files[:50]:
        result.append({
            "name": f.name,
            "path": str(f),
            "size_kb": str(round(f.stat().st_size / 1024, 1)),
            "modified": f.stat().st_mtime,
        })
    return result


def read_log_tail(filename: str, lines: int = 200) -> str:
    log_path = settings.logs_dir / filename
    if not log_path.exists():
        return ""
    try:
        content = log_path.read_text(encoding="utf-8", errors="replace")
        all_lines = content.splitlines()
        return "\n".join(all_lines[-lines:])
    except Exception:
        return ""
