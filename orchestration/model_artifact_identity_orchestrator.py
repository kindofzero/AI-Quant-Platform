from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


class ModelArtifactIdentityOrchestrator:
    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    @staticmethod
    def artifact_fingerprint(path: str | Path) -> dict[str, object]:
        target = Path(path)
        stat = target.stat()
        digest = hashlib.sha256()
        with target.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return {"size": int(stat.st_size), "sha256": digest.hexdigest()}

    def validate_active_model_artifact_identity(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
    ) -> dict[str, object]:
        version_status_ref = str(model_status.get("activated_from_version", "") or "").strip()
        if not version_status_ref:
            return {"checked": False, "reason": "no_activated_version_reference"}
        version_status_path = Path(version_status_ref)
        if not version_status_path.exists() or not version_status_path.is_file():
            raise FileNotFoundError(
                f"Active model {symbol} {timeframe} references a missing version status file: {version_status_path}"
            )
        try:
            version_status = json.loads(version_status_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"Cannot read active model version status file {version_status_path}: {exc}") from exc
        if not isinstance(version_status, dict):
            raise ValueError(f"Active model version status file is invalid: {version_status_path}")

        active_artifacts = dict(model_status.get("artifacts", {}) or {})
        version_artifacts = dict(version_status.get("artifacts", {}) or {})
        required_keys = sorted(self._required_model_artifact_keys(model_status))
        mismatches: list[str] = []
        checked: list[str] = []
        for artifact_key in required_keys:
            active_path_text = str(active_artifacts.get(artifact_key, "") or "").strip()
            version_path_text = str(version_artifacts.get(artifact_key, "") or "").strip()
            if not active_path_text or not version_path_text:
                continue
            active_path = Path(active_path_text)
            version_path = Path(version_path_text)
            if not active_path.exists() or not version_path.exists():
                continue
            try:
                active_fp = self.artifact_fingerprint(active_path)
                version_fp = self.artifact_fingerprint(version_path)
            except OSError as exc:
                raise ValueError(f"Cannot verify model artifact identity for {artifact_key}: {exc}") from exc
            checked.append(artifact_key)
            if active_fp != version_fp:
                mismatches.append(
                    f"{artifact_key}:active={active_fp.get('sha256', '')[:12]}/version={version_fp.get('sha256', '')[:12]}"
                )
        if mismatches:
            raise ValueError(
                f"Active model artifact mismatch for {symbol} {timeframe}. "
                f"Catalog points to version {version_status_path}, but active file(s) differ: "
                + "; ".join(mismatches[:6])
                + ". Activate the intended model version again before running a backtest/live session."
            )
        return {
            "checked": True,
            "version_status_file": str(version_status_path.resolve()),
            "checked_artifacts": checked,
        }
