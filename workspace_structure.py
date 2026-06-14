"""Workspace layout policy for maintenance scripts.

This module is intentionally conservative. Training data, trained models,
reports, logs, outputs, and recovery artifacts are protected by default.
Only disposable Python runtime caches and explicitly listed temporary files
are eligible for automated cleanup.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WorkspaceArea:
    name: str
    purpose: str
    protected: bool


WORKSPACE_AREAS: tuple[WorkspaceArea, ...] = (
    WorkspaceArea("models", "Trained model families, versions, catalogs, and model numbers.", True),
    WorkspaceArea("datasets", "Training source manifests and dataset snapshots.", True),
    WorkspaceArea("data", "Market data and local data lake inputs.", True),
    WorkspaceArea("research", "Training reports and research outputs.", True),
    WorkspaceArea("outputs", "Backtest outputs, parity files, and generated result artifacts.", True),
    WorkspaceArea("logs", "Application and training logs used for diagnostics.", True),
    WorkspaceArea(".runtime", "Job runners, audits, recovery metadata, and operational tooling.", True),
    WorkspaceArea("_restore_points", "Manual restore snapshots and rollback material.", True),
    WorkspaceArea("external_models", "Downloaded or locally staged foundation/model assets.", True),
    WorkspaceArea("external_model_envs", "External model runtime descriptors/environments.", True),
    WorkspaceArea("cache", "Reusable feature/model cache; clean only with a domain-specific tool.", True),
    WorkspaceArea("features", "Feature engineering package.", False),
    WorkspaceArea("training", "Training orchestration and pipeline package.", False),
    WorkspaceArea("orchestration", "Application-level orchestration extracted from legacy main.py.", False),
    WorkspaceArea("monitoring", "Runtime audits, drift checks, and monitor helpers.", False),
    WorkspaceArea("serving", "Serving, sidecar, and runtime integration package.", False),
    WorkspaceArea("ui_controllers", "GUI controller slices extracted from legacy ui.py.", False),
    WorkspaceArea("ui_panels", "Reusable GUI panel builders with minimal callback logic.", False),
    WorkspaceArea("portfolio", "Portfolio/risk helpers.", False),
    WorkspaceArea("labeling", "Label generation helpers.", False),
    WorkspaceArea("tools", "Developer and maintenance tooling.", False),
    WorkspaceArea("runtime", "Application runtime utilities.", False),
    WorkspaceArea("mql5", "MT5 integration assets.", False),
    WorkspaceArea("assets", "UI/static assets.", False),
)


PROTECTED_DIR_NAMES: frozenset[str] = frozenset(
    area.name for area in WORKSPACE_AREAS if area.protected
)

ENV_OR_VENDOR_DIR_NAMES: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".wsl_mamba2_env",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "__pypackages__",
    }
)

DISPOSABLE_DIR_NAMES: frozenset[str] = frozenset({"__pycache__"})
DISPOSABLE_FILE_SUFFIXES: tuple[str, ...] = (".pyc", ".pyo")

EXPLICIT_TEMP_FILES: tuple[Path, ...] = (
    Path(".runtime") / "tmp_feature_causality_dummy.cbm",
    Path(".runtime") / "tmp_strict_features.cbm",
)


def area_table() -> list[dict[str, object]]:
    """Return a JSON-serializable view of the workspace layout policy."""

    return [
        {"name": area.name, "purpose": area.purpose, "protected": area.protected}
        for area in WORKSPACE_AREAS
    ]
