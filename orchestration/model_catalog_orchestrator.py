from __future__ import annotations

import json
import re
import shutil
import zipfile
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any
import threading as _threading
import time as _time

# --- P3: short-TTL cache for the expensive recursive model-catalog scan ---
# list_trained_model_stacks() does a double rglob (~27ms) over the models tree
# and is called from several UI-thread sites; multiple panels can call it in
# one refresh cycle. A short TTL coalesces those bursts without risking
# staleness (any change is reflected within _CATALOG_LIST_TTL seconds).
_CATALOG_LIST_CACHE: dict = {}  # resolved catalog_root -> (monotonic_ts, records)
_CATALOG_LIST_TTL = 2.0
_CATALOG_LIST_LOCK = _threading.Lock()


def invalidate_catalog_list_cache(path=None) -> None:
    """Drop cached catalog listing(s). None clears the whole cache."""
    with _CATALOG_LIST_LOCK:
        if path is None:
            _CATALOG_LIST_CACHE.clear()
        else:
            from pathlib import Path as _P
            _CATALOG_LIST_CACHE.pop(str(_P(path).resolve()), None)

from feature_contract import build_feature_contract
from stack_aliases import (
    LEGACY_MAMBA_STYLE_SETTINGS_KEY,
    MAMBA_STYLE_FAMILY,
    MAMBA_STYLE_SETTINGS_KEY,
    canonical_stack_family,
    is_mamba_style_family,
    stack_family_storage_name,
)


class ModelCatalogOrchestrator:
    """Owns model artifact paths, status files, and trained-stack catalog views."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def _legacy_current_artifact_paths(self, symbol: str, timeframe: str) -> dict[str, Path]:
        symbol_key = self._symbol_key(symbol)
        family_root = self.root / self.config.model_dir
        sequence_root = family_root / "sequence"
        onnx_root = family_root / "onnx"
        tabular_root = family_root / "tabular"
        rl_root = family_root / "rl"
        status_root = self.root / self.config.model_catalog_dir
        return {
            "catboost": family_root / f"{symbol_key}_{timeframe}.cbm",
            "sequence": sequence_root / f"{symbol_key}_{timeframe}_sequence.pkl",
            "director": sequence_root / f"{symbol_key}_{timeframe}_multi_arch_stack.pkl",
            "onnx": onnx_root / f"{symbol_key}_{timeframe}_sequence.onnx",
            "trees": tabular_root / f"{symbol_key}_{timeframe}_trees.pkl",
            "finrl": rl_root / f"{symbol_key}_{timeframe}_finrl.zip",
            "status": status_root / f"{symbol_key}_{timeframe}_stack_status.json",
        }

    def _symbol_model_artifact_paths(
        self, symbol: str, timeframe: str, stack_family: str | None = None
    ) -> dict[str, Path]:
        symbol_key = self._symbol_key(symbol)
        family = self._artifact_family(stack_family)
        storage_family = stack_family_storage_name(family)
        family_root = self.root / self.config.model_dir / "families" / storage_family
        sequence_root = family_root / "sequence"
        onnx_root = family_root / "onnx"
        tabular_root = family_root / "tabular"
        rl_root = family_root / "rl"
        regime_root = family_root / "regime"
        exit_root = family_root / "exit"
        intelligence_root = family_root / "intelligence"
        status_root = self.root / self.config.model_catalog_dir / storage_family
        for directory in (
            family_root,
            sequence_root,
            onnx_root,
            tabular_root,
            rl_root,
            regime_root,
            exit_root,
            intelligence_root,
            status_root,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        artifacts = {
            "catboost": family_root / f"{symbol_key}_{timeframe}.cbm",
            "sequence": sequence_root / f"{symbol_key}_{timeframe}_sequence.pkl",
            "director": sequence_root / f"{symbol_key}_{timeframe}_multi_arch_stack.pkl",
            "onnx": onnx_root / f"{symbol_key}_{timeframe}_sequence.onnx",
            "trees": tabular_root / f"{symbol_key}_{timeframe}_trees.pkl",
            "finrl": rl_root / f"{symbol_key}_{timeframe}_finrl.zip",
            "regime_ml": regime_root / f"{symbol_key}_{timeframe}_regime_ml.pkl",
            "ai_exit": exit_root / f"{symbol_key}_{timeframe}_ai_exit.pkl",
            "unsupervised_regime": intelligence_root / f"{symbol_key}_{timeframe}_unsupervised_regime.pkl",
            "rl_risk": intelligence_root / f"{symbol_key}_{timeframe}_rl_risk.zip",
            "wsl_mamba2": sequence_root / f"{symbol_key}_{timeframe}_mamba2_ssd_wsl.pt",
            "linux_mamba3": sequence_root / f"{symbol_key}_{timeframe}_mamba3_ssm_linux.pt",
            "status": status_root / f"{symbol_key}_{timeframe}_stack_status.json",
        }
        if is_mamba_style_family(family):
            artifacts["mamba2_core"] = sequence_root / f"{symbol_key}_{timeframe}_mamba2_core.pkl"
        return artifacts

    def _component_artifact_path_overrides(self, components: object) -> dict[str, Path]:
        component_artifact_map = {
            "catboost_meta": "catboost",
            "tree_ensemble": "trees",
            "deep_director_stack": "director",
            "unsupervised_regime_service": "unsupervised_regime",
            "rl_risk_service": "rl_risk",
            "ai_exit_layer": "ai_exit",
            "regime_ml": "regime_ml",
            "finrl_layer": "finrl",
            "wsl_mamba2_sidecar": "wsl_mamba2",
            "linux_mamba3_sidecar": "linux_mamba3",
        }
        overrides: dict[str, Path] = {}
        for component in list(components or []):
            if not isinstance(component, dict):
                continue
            artifact_key = component_artifact_map.get(str(component.get("component", "") or ""))
            if not artifact_key:
                continue
            artifact_path = str(component.get("artifact_path", "") or "").strip()
            if not artifact_path:
                continue
            path = Path(artifact_path)
            if path.exists() and path.is_file():
                overrides[artifact_key] = path
                continue
            if path.suffix.lower() == ".zip":
                unsuffixed = path.with_suffix("")
                if unsuffixed.exists() and unsuffixed.is_file():
                    overrides[artifact_key] = unsuffixed
        return overrides

    def _migrate_legacy_current_artifacts(self, symbol: str, timeframe: str) -> dict[str, Path]:
        family = self._artifact_family("current")
        target_paths = self._symbol_model_artifact_paths(symbol, timeframe, family)
        legacy_paths = self._legacy_current_artifact_paths(symbol, timeframe)
        migrated: dict[str, Path] = {}
        for key, legacy_path in legacy_paths.items():
            target_path = target_paths[key]
            if target_path.exists() or not legacy_path.exists():
                continue
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(legacy_path, target_path)
            migrated[key] = target_path
        return migrated

    def _resolved_symbol_model_artifact_paths(
        self, symbol: str, timeframe: str, stack_family: str | None = None
    ) -> dict[str, Path]:
        family = self._artifact_family(stack_family)
        candidate_symbols = self._symbol_alias_candidates(symbol)
        if not candidate_symbols:
            candidate_symbols = [symbol]
        selected_paths: dict[str, Path] | None = None
        for candidate_symbol in candidate_symbols:
            candidate_paths = self._symbol_model_artifact_paths(candidate_symbol, timeframe, family)
            if family == "current":
                self._migrate_legacy_current_artifacts(candidate_symbol, timeframe)
                resolved_candidate = dict(candidate_paths)
                legacy_paths = self._legacy_current_artifact_paths(candidate_symbol, timeframe)
                for key, path in resolved_candidate.items():
                    if path.exists():
                        continue
                    legacy_path = legacy_paths.get(key)
                    if legacy_path is not None and legacy_path.exists():
                        resolved_candidate[key] = legacy_path
            else:
                resolved_candidate = dict(candidate_paths)
            if selected_paths is None:
                selected_paths = resolved_candidate
            elif not selected_paths["status"].exists() and resolved_candidate["status"].exists():
                selected_paths["status"] = resolved_candidate["status"]
            for key, path in resolved_candidate.items():
                if key == "status":
                    continue
                selected_path = selected_paths.get(key)
                if path.exists() and (selected_path is None or not selected_path.exists()):
                    selected_paths[key] = path
            selected_backend = ""
            if selected_paths["status"].exists():
                try:
                    selected_status = json.loads(selected_paths["status"].read_text(encoding="utf-8"))
                    if isinstance(selected_status, dict):
                        selected_backend = str(selected_status.get("sequence_backend", "") or "").strip().lower()
                except Exception:
                    selected_backend = ""
            requires_director = family == "next_gen" or selected_backend == "multi_arch_stack"
            has_sequence_core = (
                selected_paths.get("director", Path()).exists()
                if requires_director
                else (
                    selected_paths.get("director", Path()).exists() or selected_paths.get("sequence", Path()).exists()
                )
            )
            if (
                selected_paths["status"].exists()
                and selected_paths.get("catboost", Path()).exists()
                and has_sequence_core
            ):
                break
        return selected_paths or self._symbol_model_artifact_paths(symbol, timeframe, family)

    def _write_symbol_model_status(
        self,
        *,
        symbol: str,
        timeframe: str,
        summary: dict[str, object],
    ) -> Path:
        family = self._artifact_family()
        stack_variant = self._stack_variant(family)
        paths = self._symbol_model_artifact_paths(symbol, timeframe, family)
        target = paths["status"]
        target.parent.mkdir(parents=True, exist_ok=True)
        artifacts = self._symbol_model_artifact_paths(symbol, timeframe, family)
        artifacts.update(self._component_artifact_path_overrides(summary.get("components", [])))
        training_start_date = ""
        training_end_date = ""
        source_manifest_path = str(summary.get("source_manifest_path", "") or "")
        if source_manifest_path:
            try:
                source_manifest = self.dataset_manifest_store.load(source_manifest_path)
                training_start_date = str(source_manifest.start_date or "")
                training_end_date = str(source_manifest.end_date or "")
            except Exception:
                training_start_date = str(summary.get("training_start_date", "") or "")
                training_end_date = str(summary.get("training_end_date", "") or "")
        else:
            training_start_date = str(summary.get("training_start_date", "") or "")
            training_end_date = str(summary.get("training_end_date", "") or "")
        feature_set_version_id = ""
        feature_set_manifest_path = ""
        for component in list(summary.get("components", []) or []):
            if not isinstance(component, dict):
                continue
            if str(component.get("component", "") or "") != "training_dataset_builder":
                continue
            metrics = dict(component.get("metrics", {}) or {})
            feature_set_version_id = str(metrics.get("feature_set_version_id", "") or "")
            feature_set_manifest_path = str(component.get("report_path", "") or "")
            break
        feature_contract = build_feature_contract(
            layer_toggles=self.config.layer_toggles,
            feature_selection=self.config.feature_selection,
            gann_config=self.config.gann,
            feature_set_version_id=feature_set_version_id,
            feature_set_manifest_path=feature_set_manifest_path,
            **self._runtime_semantic_contract_kwargs(family),
        )
        payload = {
            "symbol": symbol,
            "timeframe": timeframe,
            "stack_family": family,
            "stack_variant": stack_variant,
            "mamba_variant": stack_variant,
            "training_start_date": training_start_date,
            "training_end_date": training_end_date,
            "next_gen_settings": self._advanced_stack_settings("next_gen") if family == "next_gen" else {},
            MAMBA_STYLE_SETTINGS_KEY: self._advanced_stack_settings(MAMBA_STYLE_FAMILY)
            if is_mamba_style_family(family)
            else {},
            "xlstm_chronos_lab_settings": self._advanced_stack_settings("xlstm_chronos_lab")
            if family == "xlstm_chronos_lab"
            else {},
            "mamba2_ssd_lab_settings": self._advanced_stack_settings("mamba2_ssd_lab")
            if family == "mamba2_ssd_lab"
            else {},
            "mamba3_lab_settings": self._advanced_stack_settings("mamba3_lab") if family == "mamba3_lab" else {},
            "trained_at": datetime.now().isoformat(timespec="seconds"),
            "mode": "dedicated_symbol_stack",
            "summary_status": str(summary.get("status", "")),
            "summary_message": str(summary.get("message", "")),
            "started_at": str(summary.get("started_at", "")),
            "finished_at": str(summary.get("finished_at", "")),
            "duration_seconds": summary.get("duration_seconds", None),
            "duration_human": str(summary.get("duration_human", "")),
            "source_manifest_path": str(summary.get("source_manifest_path", "")),
            "training_manifest_path": str(summary.get("training_manifest_path", "")),
            "report_path": str(summary.get("report_path", "")),
            "selected_stack_scenario": str(getattr(self.config, "selected_stack_scenario", "") or ""),
            "selected_layer_preset": str(getattr(self.config, "selected_layer_preset", "") or ""),
            "clean_retrain": {
                "enabled": bool(getattr(self.config, "clean_retrain_enabled", False)),
                "force_new_version": bool(getattr(self.config, "clean_retrain_force_new_version", True)),
                "ignore_existing_artifacts": bool(
                    getattr(self.config, "clean_retrain_ignore_existing_artifacts", False)
                ),
                "rebuild_feature_contract": bool(getattr(self.config, "clean_retrain_rebuild_feature_contract", False)),
                "block_activation_until_gates": bool(
                    getattr(self.config, "clean_retrain_block_activation_until_gates", False)
                ),
            },
            "layer_toggles": asdict(self.config.layer_toggles),
            "active_layers": list(self.config.layer_toggles.active_layers()),
            "feature_contract": feature_contract,
            "feature_profile_hash": str(feature_contract.get("feature_profile_hash", "") or ""),
            "feature_set_version_id": str(feature_contract.get("feature_set_version_id", "") or ""),
            "feature_set_manifest_path": str(feature_contract.get("feature_set_manifest_path", "") or ""),
            "sequence_backend": self.config.sequence_backend,
            "artifacts": {key: str(path.resolve()) for key, path in artifacts.items() if key != "status"},
            "artifact_exists": {key: bool(path.exists()) for key, path in artifacts.items() if key != "status"},
            "components": list(summary.get("components", [])),
        }
        payload = self._apply_model_stack_quality_gate(payload)
        self._raise_if_trained_stack_missing_required_artifacts(payload, context="write active status")
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return target

    def get_symbol_model_status(
        self, symbol: str, timeframe: str, stack_family: str | None = None
    ) -> dict[str, object]:
        family = self._artifact_family(stack_family)
        stack_variant = self._stack_variant(family)
        paths = self._resolved_symbol_model_artifact_paths(symbol, timeframe, family)
        status_path = paths["status"]
        payload: dict[str, object] = {
            "symbol": symbol,
            "requested_symbol": symbol,
            "timeframe": timeframe,
            "stack_family": family,
            "stack_variant": stack_variant,
            "mamba_variant": stack_variant,
            "training_start_date": "",
            "training_end_date": "",
            "next_gen_settings": self._advanced_stack_settings("next_gen") if family == "next_gen" else {},
            MAMBA_STYLE_SETTINGS_KEY: self._advanced_stack_settings(MAMBA_STYLE_FAMILY)
            if is_mamba_style_family(family)
            else {},
            "xlstm_chronos_lab_settings": self._advanced_stack_settings("xlstm_chronos_lab")
            if family == "xlstm_chronos_lab"
            else {},
            "mamba2_ssd_lab_settings": self._advanced_stack_settings("mamba2_ssd_lab")
            if family == "mamba2_ssd_lab"
            else {},
            "mamba3_lab_settings": self._advanced_stack_settings("mamba3_lab") if family == "mamba3_lab" else {},
            "status_file": str(status_path.resolve()),
            "has_status_file": status_path.exists(),
            "mode": "dedicated_symbol_stack",
            "trained_at": "",
            "summary_status": "missing",
            "summary_message": "No dedicated model stack metadata found for this symbol/timeframe.",
            "artifacts": {key: str(path.resolve()) for key, path in paths.items() if key != "status"},
            "artifact_exists": {key: bool(path.exists()) for key, path in paths.items() if key != "status"},
            "components": [],
            "feature_contract": {},
            "feature_profile_hash": "",
            "feature_set_version_id": "",
            "feature_set_manifest_path": "",
            "external_foundation_runtime": self.config.normalized_experimental_foundation_runtime(),
            "external_foundation_runtime_status": self.get_external_foundation_runtime_status(),
        }
        if status_path.exists():
            try:
                stored = json.loads(status_path.read_text(encoding="utf-8"))
                if isinstance(stored, dict):
                    payload.update(stored)
                    payload["requested_symbol"] = symbol
                    payload["stack_family"] = canonical_stack_family(payload.get("stack_family", family))
                    payload.setdefault("stack_variant", stack_variant)
                    payload.setdefault("mamba_variant", stack_variant)
                    if is_mamba_style_family(payload.get("stack_family")):
                        payload["stack_variant"] = self._stack_variant(payload.get("stack_family"))
                        payload["mamba_variant"] = payload["stack_variant"]
                    payload["has_status_file"] = True
            except Exception as exc:
                payload["summary_status"] = "corrupt"
                payload["summary_message"] = f"Cannot read status file: {exc}"
        payload["artifacts"] = {key: str(path.resolve()) for key, path in paths.items() if key != "status"}
        payload["artifact_exists"] = {key: bool(path.exists()) for key, path in paths.items() if key != "status"}
        if not str(payload.get("training_end_date", "") or "").strip():
            source_manifest_path = str(payload.get("source_manifest_path", "") or "").strip()
            if source_manifest_path:
                try:
                    source_manifest = self.dataset_manifest_store.load(source_manifest_path)
                    payload["training_start_date"] = str(source_manifest.start_date or "")
                    payload["training_end_date"] = str(source_manifest.end_date or "")
                except Exception:
                    pass
        # Optional sidecars: failures in these components are NOT treated as
        # blocking errors that downgrade the overall status to trained_with_warnings.
        _optional_sidecars: set[str] = {"wsl_mamba2_sidecar", "linux_mamba3_sidecar"}
        components = list(payload.get("components", []))
        core_component_statuses = [
            str(component.get("status", "")).strip().lower()
            for component in components
            if isinstance(component, dict)
            and str(component.get("component", "") or "").strip().lower() not in _optional_sidecars
        ]
        summary_status = str(payload.get("summary_status", "missing")).strip().lower()
        if "error" in core_component_statuses:
            if summary_status == "trained":
                payload["summary_status"] = "trained_with_warnings"
                base_message = str(payload.get("summary_message", "")).strip()
                payload["summary_message"] = (
                    f"{base_message} Deep component warnings detected."
                    if base_message
                    else "Model stack trained with component warnings."
                )
            elif summary_status == "missing":
                payload["summary_status"] = "error"
        elif "fallback" in core_component_statuses and summary_status == "trained":
            payload["summary_status"] = "trained_with_fallback"
            base_message = str(payload.get("summary_message", "")).strip()
            payload["summary_message"] = (
                f"{base_message} CPU fallback was used for at least one deep component."
                if base_message
                else "Model stack trained with CPU fallback."
            )
        feature_contract = dict(payload.get("feature_contract", {}) or {})
        payload["feature_profile_hash"] = str(
            feature_contract.get("feature_profile_hash", payload.get("feature_profile_hash", "")) or ""
        )
        payload["feature_set_version_id"] = str(
            feature_contract.get("feature_set_version_id", payload.get("feature_set_version_id", "")) or ""
        )
        payload["feature_set_manifest_path"] = str(
            feature_contract.get("feature_set_manifest_path", payload.get("feature_set_manifest_path", "")) or ""
        )
        artifact_exists = dict(payload.get("artifact_exists", {}))
        payload["has_any_model"] = any(bool(value) for value in artifact_exists.values())
        sequence_backend = str(payload.get("sequence_backend", "") or "").strip().lower()
        if sequence_backend == "multi_arch_stack":
            payload["has_core_stack"] = bool(artifact_exists.get("catboost")) and bool(artifact_exists.get("director"))
        else:
            payload["has_core_stack"] = bool(artifact_exists.get("catboost")) and (
                bool(artifact_exists.get("director")) or bool(artifact_exists.get("sequence"))
            )
        return payload

    def list_trained_model_stacks(self) -> list[dict[str, object]]:
        catalog_root = self.root / self.config.model_catalog_dir
        if not catalog_root.exists():
            return []
        _ck = str(catalog_root.resolve())
        with _CATALOG_LIST_LOCK:
            _hit = _CATALOG_LIST_CACHE.get(_ck)
        if _hit is not None and (_time.monotonic() - _hit[0]) < _CATALOG_LIST_TTL:
            return deepcopy(_hit[1])
        self._ensure_all_model_numbers()

        records: list[dict[str, object]] = []
        for status_path in sorted(catalog_root.rglob("*_stack_status.json")):
            try:
                stored = json.loads(status_path.read_text(encoding="utf-8"))
            except Exception as exc:
                records.append(
                    {
                        "symbol": "",
                        "timeframe": "",
                        "stack_family": status_path.parent.name,
                        "summary_status": "corrupt",
                        "summary_message": f"Cannot read status file: {exc}",
                        "trained_at": "",
                        "status_file": str(status_path.resolve()),
                        "report_path": "",
                        "stack_variant": "",
                        "sequence_backend": "",
                        "training_start_date": "",
                        "training_end_date": "",
                        "active_layers": [],
                        "feature_contract": {},
                        "feature_profile_hash": "",
                        "feature_set_version_id": "",
                        "feature_set_manifest_path": "",
                        "selected_stack_scenario": "",
                        "selected_layer_preset": "",
                        "model_number": "",
                        "model_display_id": "",
                    }
                )
                continue

            if not isinstance(stored, dict):
                continue
            symbol = str(stored.get("symbol", "") or "").strip()
            timeframe = str(stored.get("timeframe", "") or "").strip().upper()
            stack_family = canonical_stack_family(stored.get("stack_family", "") or status_path.parent.name)
            if not symbol or not timeframe:
                continue

            status = self.get_symbol_model_status(symbol, timeframe, stack_family)
            active_layers = list(status.get("active_layers", []))
            if not active_layers and isinstance(stored.get("layer_toggles"), dict):
                layer_toggle_payload = dict(stored.get("layer_toggles", {}) or {})
                toggle_config = deepcopy(self.config.layer_toggles)
                for key, value in layer_toggle_payload.items():
                    if hasattr(toggle_config, key):
                        setattr(toggle_config, key, bool(value))
                active_layers = toggle_config.active_layers()

            training_start = str(status.get("training_start_date", "") or "").strip()
            training_end = str(status.get("training_end_date", "") or "").strip()
            next_gen_settings = dict(status.get("next_gen_settings", {}) or {})
            mamba_style_settings = dict(
                status.get(MAMBA_STYLE_SETTINGS_KEY, {}) or status.get(LEGACY_MAMBA_STYLE_SETTINGS_KEY, {}) or {}
            )
            xlstm_chronos_lab_settings = dict(status.get("xlstm_chronos_lab_settings", {}) or {})
            mamba2_ssd_lab_settings = dict(status.get("mamba2_ssd_lab_settings", {}) or {})
            feature_contract = dict(status.get("feature_contract", stored.get("feature_contract", {})) or {})
            records.append(
                {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "stack_family": stack_family,
                    "summary_status": str(status.get("summary_status", "") or "missing"),
                    "summary_message": str(status.get("summary_message", "") or ""),
                    "trained_at": str(status.get("trained_at", "") or ""),
                    "status_file": str(status.get("status_file", "") or status_path.resolve()),
                    "report_path": str(status.get("report_path", "") or ""),
                    "stack_variant": str(status.get("stack_variant", status.get("mamba_variant", "")) or ""),
                    "sequence_backend": str(status.get("sequence_backend", stored.get("sequence_backend", "")) or ""),
                    "training_start_date": training_start,
                    "training_end_date": training_end,
                    "training_period": f"{training_start or '-'} .. {training_end or '-'}",
                    "active_layers": active_layers,
                    "feature_contract": feature_contract,
                    "feature_profile_hash": str(
                        feature_contract.get("feature_profile_hash", status.get("feature_profile_hash", "")) or ""
                    ),
                    "feature_set_version_id": str(
                        feature_contract.get("feature_set_version_id", status.get("feature_set_version_id", "")) or ""
                    ),
                    "feature_set_manifest_path": str(
                        feature_contract.get("feature_set_manifest_path", status.get("feature_set_manifest_path", ""))
                        or ""
                    ),
                    "artifacts": dict(status.get("artifacts", {}) or {}),
                    "artifact_exists": dict(status.get("artifact_exists", {}) or {}),
                    "has_core_stack": bool(status.get("has_core_stack", False)),
                    "selected_stack_scenario": str(
                        status.get("selected_stack_scenario", stored.get("selected_stack_scenario", "")) or ""
                    ),
                    "selected_layer_preset": str(
                        status.get("selected_layer_preset", stored.get("selected_layer_preset", "")) or ""
                    ),
                    "model_number": status.get("model_number", ""),
                    "model_display_id": str(status.get("model_display_id", "") or ""),
                    "model_version_id": str(status.get("model_version_id", "") or ""),
                    "activated_from_version": str(status.get("activated_from_version", "") or ""),
                    "is_active_model": True,
                    "layer_toggles": dict(status.get("layer_toggles", stored.get("layer_toggles", {})) or {}),
                    "next_gen_settings": next_gen_settings,
                    MAMBA_STYLE_SETTINGS_KEY: mamba_style_settings,
                    "xlstm_chronos_lab_settings": xlstm_chronos_lab_settings,
                    "mamba2_ssd_lab_settings": mamba2_ssd_lab_settings,
                    "foundation_mode": str(
                        next_gen_settings.get(
                            "foundation_mode",
                            mamba_style_settings.get(
                                "foundation_mode",
                                xlstm_chronos_lab_settings.get(
                                    "foundation_mode", mamba2_ssd_lab_settings.get("foundation_mode", "")
                                ),
                            ),
                        )
                        or ""
                    ),
                    "router_mode": str(
                        next_gen_settings.get(
                            "router_mode",
                            mamba_style_settings.get(
                                "router_mode",
                                xlstm_chronos_lab_settings.get(
                                    "router_mode", mamba2_ssd_lab_settings.get("router_mode", "")
                                ),
                            ),
                        )
                        or ""
                    ),
                    "use_strict_risk_layer": bool(
                        next_gen_settings.get(
                            "use_strict_risk_layer",
                            mamba_style_settings.get(
                                "use_strict_risk_layer",
                                xlstm_chronos_lab_settings.get(
                                    "use_strict_risk_layer",
                                    mamba2_ssd_lab_settings.get("use_strict_risk_layer", False),
                                ),
                            ),
                        )
                    ),
                }
            )

        versions_root = self.root / "models" / "versions"
        if versions_root.exists():
            for status_path in sorted(versions_root.rglob("version_status.json")):
                try:
                    status = json.loads(status_path.read_text(encoding="utf-8"))
                except Exception as exc:
                    records.append(
                        {
                            "symbol": "",
                            "timeframe": "",
                            "stack_family": status_path.parent.parent.parent.name
                            if len(status_path.parts) >= 4
                            else "",
                            "summary_status": "corrupt",
                            "summary_message": f"Cannot read version status file: {exc}",
                            "trained_at": "",
                            "status_file": str(status_path.resolve()),
                            "report_path": "",
                            "stack_variant": "",
                            "sequence_backend": "",
                            "training_start_date": "",
                            "training_end_date": "",
                            "training_period": "- .. -",
                            "active_layers": [],
                            "feature_contract": {},
                            "feature_profile_hash": "",
                            "feature_set_version_id": "",
                            "feature_set_manifest_path": "",
                            "artifacts": {},
                            "artifact_exists": {},
                            "has_core_stack": False,
                            "selected_stack_scenario": "",
                            "selected_layer_preset": "",
                            "model_number": "",
                            "model_display_id": "",
                            "model_version_id": "",
                            "is_model_version": True,
                        }
                    )
                    continue
                if not isinstance(status, dict):
                    continue
                symbol = str(status.get("symbol", "") or "").strip()
                timeframe = str(status.get("timeframe", "") or "").strip().upper()
                stack_family = canonical_stack_family(status.get("stack_family", "") or status_path.parents[2].name)
                if not symbol or not timeframe:
                    continue
                artifacts = dict(status.get("artifacts", {}) or {})
                artifact_exists = {
                    key: Path(str(path)).exists() for key, path in artifacts.items() if str(path or "").strip()
                }
                active_layers = list(status.get("active_layers", []))
                training_start = str(status.get("training_start_date", "") or "").strip()
                training_end = str(status.get("training_end_date", "") or "").strip()
                next_gen_settings = dict(status.get("next_gen_settings", {}) or {})
                mamba_style_settings = dict(
                    status.get(MAMBA_STYLE_SETTINGS_KEY, {}) or status.get(LEGACY_MAMBA_STYLE_SETTINGS_KEY, {}) or {}
                )
                xlstm_chronos_lab_settings = dict(status.get("xlstm_chronos_lab_settings", {}) or {})
                mamba2_ssd_lab_settings = dict(status.get("mamba2_ssd_lab_settings", {}) or {})
                feature_contract = dict(status.get("feature_contract", {}) or {})
                records.append(
                    {
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "stack_family": stack_family,
                        "summary_status": str(status.get("summary_status", "") or "missing"),
                        "summary_message": str(status.get("summary_message", "") or ""),
                        "trained_at": str(status.get("trained_at", "") or ""),
                        "status_file": str(status_path.resolve()),
                        "report_path": str(status.get("report_path", "") or ""),
                        "stack_variant": str(status.get("stack_variant", status.get("mamba_variant", "")) or ""),
                        "sequence_backend": str(status.get("sequence_backend", "") or ""),
                        "training_start_date": training_start,
                        "training_end_date": training_end,
                        "training_period": f"{training_start or '-'} .. {training_end or '-'}",
                        "active_layers": active_layers,
                        "feature_contract": feature_contract,
                        "feature_profile_hash": str(
                            feature_contract.get("feature_profile_hash", status.get("feature_profile_hash", "")) or ""
                        ),
                        "feature_set_version_id": str(
                            feature_contract.get("feature_set_version_id", status.get("feature_set_version_id", ""))
                            or ""
                        ),
                        "feature_set_manifest_path": str(
                            feature_contract.get(
                                "feature_set_manifest_path", status.get("feature_set_manifest_path", "")
                            )
                            or ""
                        ),
                        "artifacts": artifacts,
                        "artifact_exists": artifact_exists,
                        "has_core_stack": bool(artifact_exists.get("catboost"))
                        and (
                            bool(artifact_exists.get("director"))
                            if str(status.get("sequence_backend", "") or "").strip().lower() == "multi_arch_stack"
                            else (bool(artifact_exists.get("director")) or bool(artifact_exists.get("sequence")))
                        ),
                        "selected_stack_scenario": str(status.get("selected_stack_scenario", "") or ""),
                        "selected_layer_preset": str(status.get("selected_layer_preset", "") or ""),
                        "model_number": status.get("model_number", ""),
                        "model_display_id": str(status.get("model_display_id", "") or ""),
                        "layer_toggles": dict(status.get("layer_toggles", {}) or {}),
                        "next_gen_settings": next_gen_settings,
                        MAMBA_STYLE_SETTINGS_KEY: mamba_style_settings,
                        "xlstm_chronos_lab_settings": xlstm_chronos_lab_settings,
                        "mamba2_ssd_lab_settings": mamba2_ssd_lab_settings,
                        "foundation_mode": str(
                            next_gen_settings.get(
                                "foundation_mode",
                                mamba_style_settings.get(
                                    "foundation_mode",
                                    xlstm_chronos_lab_settings.get(
                                        "foundation_mode", mamba2_ssd_lab_settings.get("foundation_mode", "")
                                    ),
                                ),
                            )
                            or ""
                        ),
                        "router_mode": str(
                            next_gen_settings.get(
                                "router_mode",
                                mamba_style_settings.get(
                                    "router_mode",
                                    xlstm_chronos_lab_settings.get(
                                        "router_mode", mamba2_ssd_lab_settings.get("router_mode", "")
                                    ),
                                ),
                            )
                            or ""
                        ),
                        "use_strict_risk_layer": bool(
                            next_gen_settings.get(
                                "use_strict_risk_layer",
                                mamba_style_settings.get(
                                    "use_strict_risk_layer",
                                    xlstm_chronos_lab_settings.get(
                                        "use_strict_risk_layer",
                                        mamba2_ssd_lab_settings.get("use_strict_risk_layer", False),
                                    ),
                                ),
                            )
                        ),
                        "model_version_id": str(status.get("model_version_id", "") or status_path.parent.name),
                        "is_model_version": True,
                        "active_status_file": str(status.get("active_status_file", "") or ""),
                    }
                )

        active_version_paths = {
            str(item.get("activated_from_version", "") or "").strip().lower()
            for item in records
            if not bool(item.get("is_model_version", False))
            and str(item.get("activated_from_version", "") or "").strip()
        }
        active_signatures = {
            self._model_snapshot_signature(item) for item in records if not bool(item.get("is_model_version", False))
        }
        deduped_records: list[dict[str, object]] = []
        seen_version_signatures: set[tuple[str, ...]] = set()
        for item in records:
            if bool(item.get("is_model_version", False)):
                status_file_key = str(item.get("status_file", "") or "").strip().lower()
                signature = self._model_snapshot_signature(item)
                if status_file_key in active_version_paths or signature in active_signatures:
                    continue
                if signature in seen_version_signatures:
                    continue
                seen_version_signatures.add(signature)
            deduped_records.append(item)
        records = deduped_records

        def sort_key(item: dict[str, object]) -> tuple[str, str, str, str]:
            return (
                str(item.get("trained_at", "") or ""),
                str(item.get("stack_family", "") or ""),
                str(item.get("symbol", "") or ""),
                str(item.get("timeframe", "") or ""),
            )

        records.sort(key=sort_key, reverse=True)
        with _CATALOG_LIST_LOCK:
            _CATALOG_LIST_CACHE[_ck] = (_time.monotonic(), deepcopy(records))
        return records

    def export_model_stack_bundle(
        self,
        *,
        symbol: str,
        timeframe: str,
        stack_family: str,
        destination_path: str | Path | None = None,
        status_file: str | Path | None = None,
    ) -> dict[str, object]:
        family = self._artifact_family(stack_family)
        if status_file:
            status = json.loads(Path(status_file).read_text(encoding="utf-8"))
            if not isinstance(status, dict):
                raise ValueError(f"Selected status file is invalid: {status_file}")
            symbol = str(status.get("symbol", symbol) or symbol)
            timeframe = str(status.get("timeframe", timeframe) or timeframe).upper()
            family = self._artifact_family(str(status.get("stack_family", family) or family))
        else:
            status = self.get_symbol_model_status(symbol, timeframe, family)
        if not bool(status.get("has_any_model", False)):
            artifact_exists = dict(status.get("artifact_exists", {}) or {})
            if not any(bool(value) for value in artifact_exists.values()):
                raise ValueError(f"No saved model artifacts found for {symbol} {timeframe} [{family}].")

        bundle_root = self.root / "exports" / "model_bundles"
        bundle_root.mkdir(parents=True, exist_ok=True)
        trained_stamp = re.sub(r"[^0-9]", "", str(status.get("trained_at", "") or "")) or datetime.now().strftime(
            "%Y%m%d%H%M%S"
        )
        version_suffix = str(status.get("model_version_id", "") or "").strip()
        version_suffix = f"_{re.sub(r'[^A-Za-z0-9_]+', '_', version_suffix)}" if version_suffix else ""
        default_name = f"{family}_{self._symbol_key(symbol)}_{timeframe}_{trained_stamp}{version_suffix}.zip"
        target = Path(destination_path).expanduser() if destination_path else (bundle_root / default_name)
        if target.suffix.lower() != ".zip":
            target = target.with_suffix(".zip")
        target.parent.mkdir(parents=True, exist_ok=True)

        files = self._collect_model_bundle_files(status)
        if not files:
            raise ValueError(f"Portable export has no files to bundle for {symbol} {timeframe} [{family}].")

        bundle_manifest = {
            "bundle_type": "trained_model_stack_export",
            "format_version": 1,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "exported_from_root": str(self.root.resolve()),
            "model": {
                "symbol": symbol,
                "timeframe": timeframe,
                "stack_family": family,
                "stack_variant": str(status.get("stack_variant", "") or ""),
                "summary_status": str(status.get("summary_status", "") or ""),
                "summary_message": str(status.get("summary_message", "") or ""),
                "trained_at": str(status.get("trained_at", "") or ""),
                "training_start_date": str(status.get("training_start_date", "") or ""),
                "training_end_date": str(status.get("training_end_date", "") or ""),
                "selected_stack_scenario": str(status.get("selected_stack_scenario", "") or ""),
                "selected_layer_preset": str(status.get("selected_layer_preset", "") or ""),
                "sequence_backend": str(status.get("sequence_backend", "") or ""),
            },
            "files": files,
            "notes": {
                "external_models_not_included": True,
                "description": "This bundle contains the trained stack artifacts, status metadata, reports, and related manifests needed to move one model stack between computers.",
            },
        }

        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("bundle_manifest.json", json.dumps(bundle_manifest, indent=2, ensure_ascii=False))
            for item in files:
                archive.write(item["source_absolute"], arcname=item["archive_member"])

        self.logger.info(
            "Exported model bundle | symbol=%s | timeframe=%s | family=%s | files=%s | bundle=%s",
            symbol,
            timeframe,
            family,
            len(files),
            target,
        )
        return {
            "bundle_path": str(target.resolve()),
            "bundle_manifest_path": "bundle_manifest.json",
            "symbol": symbol,
            "timeframe": timeframe,
            "stack_family": family,
            "file_count": len(files),
        }

    def import_model_stack_bundle(self, bundle_path: str | Path) -> dict[str, object]:
        source = Path(bundle_path).expanduser()
        if not source.exists():
            raise FileNotFoundError(f"Bundle file does not exist: {source}")
        if source.suffix.lower() != ".zip":
            raise ValueError("Model import expects a .zip bundle.")

        imports_root = self.root / "imports" / "model_bundles"
        imports_root.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(source, "r") as archive:
            try:
                bundle_manifest = json.loads(archive.read("bundle_manifest.json").decode("utf-8"))
            except KeyError as exc:
                raise ValueError("Bundle manifest is missing. This is not a valid model export bundle.") from exc

            if str(bundle_manifest.get("bundle_type", "") or "") != "trained_model_stack_export":
                raise ValueError("Unsupported bundle type.")

            files = list(bundle_manifest.get("files", []) or [])
            if not files:
                raise ValueError("Bundle contains no model files.")

            imported_paths: list[str] = []
            path_map: dict[str, str] = {}
            extracted_status_path: Path | None = None

            for item in files:
                if not isinstance(item, dict):
                    continue
                archive_member = str(item.get("archive_member", "") or "").strip()
                target_relative = str(item.get("target_relative", "") or "").strip()
                source_absolute = str(item.get("source_absolute", "") or "").strip()
                if not archive_member or not target_relative:
                    continue
                target = (self.root / Path(target_relative)).resolve()
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(archive_member, "r") as source_handle, target.open("wb") as target_handle:
                    shutil.copyfileobj(source_handle, target_handle)
                imported_paths.append(str(target))
                if source_absolute:
                    path_map[self._normalize_path_key(source_absolute)] = str(target.resolve())
                if str(item.get("kind", "") or "") == "status":
                    extracted_status_path = target

            if extracted_status_path is None or not extracted_status_path.exists():
                raise ValueError("Bundle did not contain a status file.")

            status_payload = json.loads(extracted_status_path.read_text(encoding="utf-8"))
            remapped_payload = self._remap_bundle_paths(status_payload, path_map)
            if not isinstance(remapped_payload, dict):
                raise ValueError("Imported status payload is invalid.")
            remapped_payload["status_file"] = str(extracted_status_path.resolve())
            remapped_payload["imported_at"] = datetime.now().isoformat(timespec="seconds")
            remapped_payload["imported_from_bundle"] = str(source.resolve())

            artifacts = dict(remapped_payload.get("artifacts", {}) or {})
            artifact_exists = {key: Path(path).exists() for key, path in artifacts.items() if str(path or "").strip()}
            remapped_payload["artifact_exists"] = artifact_exists
            extracted_status_path.write_text(
                json.dumps(remapped_payload, indent=2, ensure_ascii=False), encoding="utf-8"
            )

        symbol = str(bundle_manifest.get("model", {}).get("symbol", "") or "")
        timeframe = str(bundle_manifest.get("model", {}).get("timeframe", "") or "")
        family = self._artifact_family(str(bundle_manifest.get("model", {}).get("stack_family", "") or "current"))
        self.logger.info(
            "Imported model bundle | symbol=%s | timeframe=%s | family=%s | files=%s | bundle=%s",
            symbol,
            timeframe,
            family,
            len(imported_paths),
            source,
        )
        return {
            "bundle_path": str(source.resolve()),
            "symbol": symbol,
            "timeframe": timeframe,
            "stack_family": family,
            "imported_files": imported_paths,
            "imported_count": len(imported_paths),
            "status_file": str(extracted_status_path.resolve()),
        }

    def _normalize_path_key(self, value: str | Path) -> str:
        return str(Path(value).resolve()).strip().lower()

    def _collect_model_bundle_files(self, status: dict[str, object]) -> list[dict[str, object]]:
        files: list[dict[str, object]] = []
        seen_relatives: set[str] = set()

        def add_file(path_value: str | Path | None, *, kind: str, label: str, artifact_key: str | None = None) -> None:
            raw = str(path_value or "").strip()
            if not raw:
                return
            target = Path(raw)
            if not target.exists() or not target.is_file():
                return
            relative = self._root_relative_path(target)
            relative_key = str(relative).replace("\\", "/")
            if relative_key in seen_relatives:
                return
            seen_relatives.add(relative_key)
            files.append(
                {
                    "kind": kind,
                    "label": label,
                    "artifact_key": artifact_key or "",
                    "source_absolute": str(target.resolve()),
                    "target_relative": relative_key,
                    "archive_member": f"payload/{relative_key}",
                    "size_bytes": int(target.stat().st_size),
                    "sha256": self._file_sha256(target),
                }
            )
            if target.suffix.lower() == ".zip":
                sidecar = target.with_suffix(".meta.pkl")
                if sidecar.exists() and sidecar.is_file():
                    add_file(sidecar, kind=f"{kind}_sidecar", label=f"{label}_meta", artifact_key=artifact_key)

        add_file(status.get("status_file", ""), kind="status", label="status_file")
        for artifact_key, artifact_path in dict(status.get("artifacts", {}) or {}).items():
            add_file(artifact_path, kind="artifact", label=str(artifact_key), artifact_key=str(artifact_key))
        add_file(status.get("report_path", ""), kind="report", label="report_path")
        add_file(status.get("source_manifest_path", ""), kind="manifest", label="source_manifest_path")
        add_file(status.get("training_manifest_path", ""), kind="manifest", label="training_manifest_path")
        for component in list(status.get("components", []) or []):
            if not isinstance(component, dict):
                continue
            component_key = str(component.get("component_key", component.get("name", "component")) or "component")
            add_file(component.get("report_path", ""), kind="component_report", label=f"{component_key}_report")
            add_file(component.get("model_path", ""), kind="component_model", label=f"{component_key}_model")
        return files

    def _remap_bundle_paths(self, payload: object, path_map: dict[str, str]) -> object:
        if isinstance(payload, str):
            normalized = self._normalize_path_key(payload)
            return path_map.get(normalized, payload)
        if isinstance(payload, list):
            return [self._remap_bundle_paths(item, path_map) for item in payload]
        if isinstance(payload, dict):
            return {key: self._remap_bundle_paths(value, path_map) for key, value in payload.items()}
        return payload
