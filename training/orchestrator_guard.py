from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from config import AppConfig
from training_fingerprint import training_fingerprint


@dataclass(slots=True)
class TrainingStartDecision:
    allowed: bool
    fingerprint: str
    errors: list[str]
    warnings: list[str]
    details: dict[str, Any]


class TrainingOrchestratorGuard:
    """Small boundary object for checks that must run before heavy training starts."""

    def __init__(self, root: str | Path, config: AppConfig) -> None:
        self.root = Path(root)
        self.config = config

    def _active_recovery_files(self) -> list[str]:
        recovery_dir = self.root / ".runtime" / "training_recovery"
        if not recovery_dir.exists():
            return []
        return [str(path.resolve()) for path in sorted(recovery_dir.glob("*.json"))]

    def validate_start(self, *, manifest_path: str | Path | None = None, allow_manual_resume: bool = False) -> TrainingStartDecision:
        errors: list[str] = []
        warnings: list[str] = []
        active_recovery = self._active_recovery_files()
        if bool(getattr(self.config, "auto_resume_training_after_crash", False)):
            errors.append("auto_resume_training_after_crash_enabled")
        if active_recovery and not allow_manual_resume:
            errors.append("active_recovery_checkpoint_requires_manual_resume")
        if int(getattr(self.config, "sequence_num_workers", 0) or 0) > 4:
            warnings.append("sequence_num_workers_high")
        if int(getattr(self.config, "sequence_gpu_batch_size", 0) or 0) > 256:
            warnings.append("sequence_gpu_batch_size_aggressive")
        fingerprint = training_fingerprint(config=self.config, manifest_path=manifest_path)
        return TrainingStartDecision(
            allowed=not errors,
            fingerprint=str(fingerprint.get("fingerprint", "") or ""),
            errors=errors,
            warnings=warnings,
            details={
                "training_fingerprint": fingerprint,
                "active_recovery_files": active_recovery,
                "allow_manual_resume": bool(allow_manual_resume),
            },
        )
