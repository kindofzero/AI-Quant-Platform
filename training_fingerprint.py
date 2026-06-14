from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from config import AppConfig
from stack_aliases import canonical_stack_family


FINGERPRINT_SCHEMA_VERSION = "training_fingerprint_v1"


def _sha1_text(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", errors="replace")).hexdigest()


def _file_digest(path: str | Path) -> str:
    file_path = Path(path)
    if not file_path.is_file():
        return ""
    digest = hashlib.sha1()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def training_fingerprint_payload(
    *,
    config: AppConfig,
    manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    manifest = Path(manifest_path).resolve() if manifest_path else None
    config_payload = asdict(config)
    config_payload["mt5_password"] = ""
    payload = {
        "schema_version": FINGERPRINT_SCHEMA_VERSION,
        "manifest_path": str(manifest) if manifest else "",
        "manifest_sha1": _file_digest(manifest) if manifest else "",
        "symbol": list(getattr(config, "symbols", []) or [""])[0],
        "timeframe": str(getattr(config, "timeframe", "") or "").upper(),
        "stack_family": canonical_stack_family(str(getattr(config, "stack_family", "") or "")),
        "selected_stack_scenario": str(getattr(config, "selected_stack_scenario", "") or ""),
        "selected_layer_preset": str(getattr(config, "selected_layer_preset", "") or ""),
        "sequence_backend": str(getattr(config, "sequence_backend", "") or ""),
        "sequence_timeframes": list(getattr(config, "sequence_timeframes", []) or []),
        "sequence_architectures": list(getattr(config, "sequence_architectures", []) or []),
        "sequence_epochs": int(getattr(config, "sequence_epochs", 0) or 0),
        "sequence_length": int(getattr(config, "sequence_length", 0) or 0),
        "sequence_hidden_size": int(getattr(config, "sequence_hidden_size", 0) or 0),
        "sequence_train_max_samples": int(getattr(config, "sequence_train_max_samples", 0) or 0),
        "next_gen_foundation_mode": str(getattr(config, "next_gen_foundation_mode", "") or ""),
        "next_gen_foundation_sources": list(getattr(config, "next_gen_foundation_sources", []) or []),
        "next_gen_foundation_max_windows": int(getattr(config, "next_gen_foundation_max_windows", 0) or 0),
        "experimental_foundation_runtime": str(getattr(config, "experimental_foundation_runtime", "") or ""),
        "training_device": str(getattr(config, "training_device", "") or ""),
        "sequence_device": str(getattr(config, "sequence_device", "") or ""),
        "sequence_use_amp": bool(getattr(config, "sequence_use_amp", False)),
        "sequence_pin_memory": bool(getattr(config, "sequence_pin_memory", False)),
        "sequence_num_workers": int(getattr(config, "sequence_num_workers", 0) or 0),
        "sequence_prefetch_factor": int(getattr(config, "sequence_prefetch_factor", 0) or 0),
        "sequence_persistent_workers": bool(getattr(config, "sequence_persistent_workers", False)),
        "wsl_mamba2_train_sidecar": bool(getattr(config, "wsl_mamba2_train_sidecar", False)),
        "wsl_mamba2_blend_weight": float(getattr(config, "wsl_mamba2_blend_weight", 0.0) or 0.0),
        "linux_mamba3_train_sidecar": bool(getattr(config, "linux_mamba3_train_sidecar", False)),
        "mamba3_blend_weight": float(getattr(config, "mamba3_blend_weight", 0.0) or 0.0),
    }
    return payload


def training_fingerprint(*, config: AppConfig, manifest_path: str | Path | None = None) -> dict[str, Any]:
    payload = training_fingerprint_payload(config=config, manifest_path=manifest_path)
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return {
        "fingerprint": _sha1_text(text)[:16],
        "payload": payload,
    }
