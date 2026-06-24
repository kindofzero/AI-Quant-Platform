from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from copy import deepcopy
from datetime import date
from pathlib import Path
from threading import Event

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from runtime.bootstrap import acquire_ui_single_instance_mutex, setup_environment

setup_environment(ROOT_DIR)

import numpy as np
import pandas as pd

from config import AppConfig, MT5Credentials, load_config, save_default_config
from data_lake import MarketDataSnapshot
from ml_model import CatBoostMetaModel
from model_artifact_health import required_model_artifact_keys
from models.foundation.external_runtime_registry import probe_external_runtime
from models.sequence.multi_arch_stack import MultiArchitectureSequenceStack
from models.version_manager import ModelVersionManager
from mt5_connector import MT5ConnectorError
from orchestration import (
    BacktestOrchestrator,
    DatasetLoader,
    DatasetManifestOrchestrator,
    DirectorStackFactory,
    ExperimentReportingOrchestrator,
    LiveOrchestrator,
    ModelArtifactIdentityOrchestrator,
    ModelCatalogOrchestrator,
    ModelFeatureContractOrchestrator,
    ModelMaintenanceOrchestrator,
    ModelQualityOrchestrator,
    MT5ConnectionOrchestrator,
    MT5SessionOrchestrator,
    ParityArtifactOrchestrator,
    SignalStackFactory,
    StackContextOrchestrator,
    SymbolScannerOrchestrator,
    TrainingOrchestrator,
)
from runtime.app_container import build_app_dependencies
from runtime.mt5_terminal_config import (
    erase_legacy_password_file,
    file_sha256,
    read_text_with_detected_encoding,
    sync_terminal_runtime_credentials,
    upsert_ini_key,
    write_mt5_unicode_file,
)
from signal_engine import SignalEngine
from stack_aliases import (
    MAMBA_STYLE_SETTINGS_KEY,
    is_mamba_style_family,
)
from training.pipelines.mamba2_trainer import Mamba2Trainer
from ui import TradingCLI, TradingGUI

PROJECT_ROOT = Path(__file__).resolve().parent


def setup_logging(log_dir: str) -> None:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(Path(log_dir) / "app.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def json_dumps_pretty(payload: object) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False)


class TradingApplication:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.config.stack_family = self.config.normalized_stack_family()
        self.root = PROJECT_ROOT
        self.config.ensure_runtime_dirs(self.root)
        setup_logging(config.log_dir)
        self.logger = logging.getLogger(self.__class__.__name__)
        self.model_catalog_orchestrator = ModelCatalogOrchestrator(self)
        self.model_artifact_identity_orchestrator = ModelArtifactIdentityOrchestrator(self)
        self.model_quality_orchestrator = ModelQualityOrchestrator(self)
        self.model_feature_contract_orchestrator = ModelFeatureContractOrchestrator(self)
        self.dataset_manifest_orchestrator = DatasetManifestOrchestrator(self)
        self.mt5_connection_orchestrator = MT5ConnectionOrchestrator(self)
        self.signal_stack_factory = SignalStackFactory(self)
        self.director_stack_factory = DirectorStackFactory(self)
        self.mt5_session_orchestrator = MT5SessionOrchestrator(self)
        self.parity_artifact_orchestrator = ParityArtifactOrchestrator(self)
        self.stack_context_orchestrator = StackContextOrchestrator(self)
        self.symbol_scanner_orchestrator = SymbolScannerOrchestrator(self)
        self.model_version_manager = ModelVersionManager(
            root=self.root,
            config=self.config,
            logger=self.logger,
            artifact_family=self._artifact_family,
            symbol_key=self._symbol_key,
            get_symbol_model_status=self.get_symbol_model_status,
            require_trained_artifacts=lambda status: self._raise_if_trained_stack_missing_required_artifacts(
                status,
                context="model version",
            ),
            symbol_model_artifact_paths=self._symbol_model_artifact_paths,
        )
        dependencies = build_app_dependencies(
            root=self.root,
            config=config,
            signal_stack_factory=self._signal_stack,
            director_stack_factory=self._director_stack,
            mamba2_trainer_factory=self._mamba2_trainer,
        )
        for name in dependencies.__dataclass_fields__:
            setattr(self, name, getattr(dependencies, name))
        self.dataset_loader = DatasetLoader(self)
        self.backtest_orchestrator = BacktestOrchestrator(self)
        self.live_orchestrator = LiveOrchestrator(self)
        self.experiment_reporting_orchestrator = ExperimentReportingOrchestrator(self)
        self.training_orchestrator = TrainingOrchestrator(self)
        self.model_maintenance_orchestrator = ModelMaintenanceOrchestrator(self)
        self._training_progress_callback: object | None = None
        self._training_stop_event: Event | None = None
        self.cli = TradingCLI()
        self.logger.info(
            "Active layer stack: %s | family=%s",
            ", ".join(self.config.layer_toggles.active_layers()) or "none",
            self.config.stack_family,
        )

    def _get_training_orchestrator(self) -> TrainingOrchestrator:
        orchestrator = getattr(self, "training_orchestrator", None)
        if orchestrator is None:
            orchestrator = TrainingOrchestrator(self)
            self.training_orchestrator = orchestrator
        return orchestrator

    def _get_experiment_reporting_orchestrator(self) -> ExperimentReportingOrchestrator:
        orchestrator = getattr(self, "experiment_reporting_orchestrator", None)
        if orchestrator is None:
            orchestrator = ExperimentReportingOrchestrator(self)
            self.experiment_reporting_orchestrator = orchestrator
        return orchestrator

    def _get_model_catalog_orchestrator(self) -> ModelCatalogOrchestrator:
        orchestrator = getattr(self, "model_catalog_orchestrator", None)
        if orchestrator is None:
            orchestrator = ModelCatalogOrchestrator(self)
            self.model_catalog_orchestrator = orchestrator
        return orchestrator

    def _get_model_quality_orchestrator(self) -> ModelQualityOrchestrator:
        orchestrator = getattr(self, "model_quality_orchestrator", None)
        if orchestrator is None:
            orchestrator = ModelQualityOrchestrator(self)
            self.model_quality_orchestrator = orchestrator
        return orchestrator

    def _get_model_feature_contract_orchestrator(self) -> ModelFeatureContractOrchestrator:
        orchestrator = getattr(self, "model_feature_contract_orchestrator", None)
        if orchestrator is None:
            orchestrator = ModelFeatureContractOrchestrator(self)
            self.model_feature_contract_orchestrator = orchestrator
        return orchestrator

    def _get_model_maintenance_orchestrator(self) -> ModelMaintenanceOrchestrator:
        orchestrator = getattr(self, "model_maintenance_orchestrator", None)
        if orchestrator is None:
            orchestrator = ModelMaintenanceOrchestrator(self)
            self.model_maintenance_orchestrator = orchestrator
        return orchestrator

    def _erase_legacy_password_file(self) -> None:
        erase_legacy_password_file(getattr(self.config, "password_file", ""), logger=self.logger)

    def _read_text_with_detected_encoding(self, path: Path) -> tuple[str, str]:
        return read_text_with_detected_encoding(path)

    @staticmethod
    def _write_mt5_unicode_file(path: Path, text: str) -> None:
        write_mt5_unicode_file(path, text)

    def _upsert_ini_key(self, text: str, section: str, key: str, value: str) -> str:
        return upsert_ini_key(text, section, key, value)

    def _sync_terminal_runtime_credentials(self, terminal_path: str, credentials: MT5Credentials, purge_state: bool = False) -> None:
        sync_terminal_runtime_credentials(
            terminal_path,
            credentials,
            purge_state=purge_state,
            logger=self.logger,
        )

    def _symbol_key(self, symbol: str) -> str:
        return symbol.replace("/", "_")

    def _symbol_alias_candidates(self, symbol: str) -> list[str]:
        raw = str(symbol or "").strip()
        candidates: list[str] = []
        if not raw:
            return candidates

        def add(value: str) -> None:
            cleaned = str(value or "").strip()
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)

        add(raw)
        if "." in raw:
            add(raw.split(".", 1)[0])
        else:
            add(f"{raw}.r")
        return candidates

    def _parse_iso_date(self, value: str | None) -> date | None:
        raw = str(value or "").strip()
        if not raw:
            return None
        try:
            return date.fromisoformat(raw)
        except ValueError:
            return None

    def _normalize_path_key(self, value: str | Path) -> str:
        return self._get_model_catalog_orchestrator()._normalize_path_key(value)

    def _root_relative_path(self, path: str | Path) -> Path:
        resolved = Path(path).resolve()
        try:
            return resolved.relative_to(self.root.resolve())
        except Exception as exc:
            raise ValueError(f"Path is outside project root and cannot be bundled: {resolved}") from exc

    def _file_sha256(self, path: str | Path) -> str:
        return file_sha256(path)

    def refresh_news_feed(self, symbols: list[str] | None = None, force: bool = True) -> dict[str, object]:
        target_symbols = list(symbols or self.config.symbols)
        summary = self.news_ingest_service.refresh(target_symbols, force=force)
        self.logger.info("News ingest summary: %s", summary)
        return summary

    def _collect_model_bundle_files(self, status: dict[str, object]) -> list[dict[str, object]]:
        return self._get_model_catalog_orchestrator()._collect_model_bundle_files(status)

    def _model_version_root(self, symbol: str, timeframe: str, stack_family: str, version_id: str) -> Path:
        return self.model_version_manager.model_version_root(symbol, timeframe, stack_family, version_id)

    def _build_model_version_id(self, status: dict[str, object]) -> str:
        return self.model_version_manager.build_model_version_id(status)

    def _model_number_index_path(self) -> Path:
        return self.model_version_manager.model_number_index_path()

    def _load_model_number_index(self) -> dict[str, object]:
        return self.model_version_manager.load_model_number_index()

    def _save_model_number_index(self, index: dict[str, object]) -> None:
        self.model_version_manager.save_model_number_index(index)

    def _model_number_key(self, status_path: str | Path) -> str:
        return self.model_version_manager.model_number_key(status_path)

    def _model_display_id(self, number: int) -> str:
        return self.model_version_manager.model_display_id(number)

    def _assign_model_number_in_index(
        self,
        index: dict[str, object],
        status_path: str | Path,
        status: dict[str, object],
        *,
        preferred_number: int | None = None,
    ) -> dict[str, object]:
        return self.model_version_manager.assign_model_number_in_index(
            index,
            status_path,
            status,
            preferred_number=preferred_number,
        )

    def _write_model_numbered_status(self, status_path: str | Path, status: dict[str, object]) -> None:
        self.model_version_manager.write_model_numbered_status(status_path, status)

    def _set_model_number_record(
        self,
        index: dict[str, object],
        status_path: str | Path,
        status: dict[str, object],
        number: int,
    ) -> None:
        self.model_version_manager.set_model_number_record(index, status_path, status, number)

    def _model_snapshot_signature(self, status: dict[str, object]) -> tuple[str, ...]:
        return self.model_version_manager.model_snapshot_signature(status)

    def _sync_active_status_to_model_version(
        self,
        *,
        index: dict[str, object],
        active_status_path: str | Path,
        active_status: dict[str, object],
        version_status_path: str | Path,
        version_status: dict[str, object],
    ) -> None:
        self.model_version_manager.sync_active_status_to_model_version(
            index=index,
            active_status_path=active_status_path,
            active_status=active_status,
            version_status_path=version_status_path,
            version_status=version_status,
        )

    def _ensure_all_model_numbers(self) -> None:
        self.model_version_manager.ensure_all_model_numbers()

    def _snapshot_model_stack_version(
        self,
        *,
        symbol: str,
        timeframe: str,
        stack_family: str,
        status_path: str | Path,
    ) -> Path:
        return self.model_version_manager.snapshot_model_stack_version(
            symbol=symbol,
            timeframe=timeframe,
            stack_family=stack_family,
            status_path=status_path,
        )

    def activate_model_stack_version(self, status_file: str | Path) -> dict[str, object]:
        return self.model_version_manager.activate_model_stack_version(status_file)

    def _capture_previous_active_model_version(self, symbol: str, timeframe: str) -> str:
        try:
            previous_active_status = self.get_symbol_model_status(symbol, timeframe)
            previous_summary_status = str(
                previous_active_status.get(
                    "summary_status",
                    previous_active_status.get("status", ""),
                )
                or ""
            ).strip().lower()
            previous_candidate = str(previous_active_status.get("activated_from_version", "") or "").strip()
            if previous_summary_status == "trained" and previous_candidate and Path(previous_candidate).is_file():
                return str(Path(previous_candidate).resolve())
        except Exception as exc:
            self.logger.warning("Could not capture previous active model version before training: %s", exc)
        return ""

    def _restore_previous_active_model_version(
        self,
        previous_active_version_status_path: str | Path,
        summary: dict[str, object],
        progress_callback: object | None = None,
        *,
        reason: str,
        message: str,
    ) -> bool:
        previous_path = str(previous_active_version_status_path or "").strip()
        summary["active_model_preserved"] = bool(previous_path)
        if previous_path:
            summary["previous_active_version_status_path"] = previous_path
        if not previous_path:
            return False
        try:
            restored = self.activate_model_stack_version(previous_path)
            summary["restored_previous_active_version"] = restored
            summary["restore_previous_active_reason"] = reason
            self._emit(progress_callback, {"type": "status", "message": message})
            return True
        except Exception as exc:
            summary["restore_previous_active_version_error"] = str(exc)
            self.logger.warning("Could not restore previous active model version after %s: %s", reason, exc)
            return False

    def _required_model_artifact_keys(self, status: dict[str, object]) -> set[str]:
        return required_model_artifact_keys(status)

    def _raise_if_trained_stack_missing_required_artifacts(self, status: dict[str, object], *, context: str) -> None:
        summary_status = str(status.get("summary_status", status.get("status", "")) or "").strip().lower()
        if summary_status != "trained":
            return
        artifacts = dict(status.get("artifacts", {}) or {})
        missing = []
        non_self_contained: list[str] = []
        version_root: Path | None = None
        if bool(status.get("is_model_version", False)):
            status_file = str(status.get("status_file", "") or "").strip()
            if status_file:
                version_root = Path(status_file).resolve().parent
        for key in sorted(self._required_model_artifact_keys(status)):
            artifact_path = str(artifacts.get(key, "") or "").strip()
            if not artifact_path or not Path(artifact_path).is_file():
                missing.append(key)
                continue
            if version_root is not None:
                try:
                    Path(artifact_path).resolve().relative_to(version_root)
                except ValueError:
                    non_self_contained.append(key)
        if missing:
            raise FileNotFoundError(
                "Cannot mark model stack as trained during "
                f"{context}: missing required artifact(s): {', '.join(missing)}"
            )
        if non_self_contained:
            raise FileNotFoundError(
                "Cannot use trained model version during "
                f"{context}: required artifact(s) are not self-contained in the version snapshot: "
                f"{', '.join(non_self_contained)}"
            )

    @staticmethod
    def _component_payload_by_name(status: dict[str, object], component_name: str) -> dict[str, object] | None:
        target = component_name.strip().lower()
        for component in list(status.get("components", []) or []):
            if not isinstance(component, dict):
                continue
            if str(component.get("component", "") or "").strip().lower() == target:
                return component
        return None

    @staticmethod
    def _walk_forward_accuracy_values(metrics: object) -> list[float]:
        if isinstance(metrics, dict) and "walk_forward_metrics" in metrics:
            metrics = metrics.get("walk_forward_metrics")
        values: list[float] = []
        if isinstance(metrics, dict):
            iterable = metrics.values()
        elif isinstance(metrics, list):
            iterable = metrics
        else:
            iterable = []
        for item in iterable:
            value: object
            if isinstance(item, dict):
                value = (
                    item.get("accuracy")
                    if "accuracy" in item
                    else item.get("directional_accuracy", item.get("score", item.get("value")))
                )
            else:
                value = item
            try:
                numeric = float(value)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                continue
            if np.isfinite(numeric):
                values.append(numeric)
        return values

    def _training_quality_preset_key(self) -> str:
        mode = str(getattr(self.config, "training_quality_mode", "") or "").strip().lower()
        preset = str(getattr(self.config, "training_quality_preset", "") or "").strip().lower()
        key = mode or preset or "full_quality"
        aliases = {
            "full-quality": "full_quality",
            "quality_full": "full_quality",
            "high_quality": "full_quality",
            "top-replay": "top_replay",
            "replay": "top_replay",
            "quick": "fast",
            "smoke": "fast",
        }
        return aliases.get(key, key)

    def _is_full_quality_training_mode(self) -> bool:
        mode = str(getattr(self.config, "training_quality_mode", "") or "").strip().lower()
        scenario = str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower()
        layer_preset = str(getattr(self.config, "selected_layer_preset", "") or "").strip().lower()
        return self._training_quality_preset_key() == "full_quality" or mode in {"full_quality", "full-quality", "quality_full"} or "full_quality" in {scenario, layer_preset}

    def _should_restore_manifest_contract_for_training(self) -> bool:
        preset = self._training_quality_preset_key()
        if preset == "top_replay":
            return True
        if self._is_full_quality_training_mode():
            return bool(getattr(self.config, "full_quality_respect_manifest_contract", False))
        return True

    def _full_quality_float(self, attr: str, default: float) -> float:
        try:
            return float(getattr(self.config, attr, default) or default)
        except (TypeError, ValueError):
            return default

    def _validate_model_stack_quality_gates(self, status: dict[str, object]) -> dict[str, object]:
        return self._get_model_quality_orchestrator()._validate_model_stack_quality_gates(status)

    def _full_quality_float_from_mapping(self, payload: dict[str, object], keys: tuple[str, ...], default: float) -> float:
        return self._get_model_quality_orchestrator()._full_quality_float_from_mapping(payload, keys, default)

    def _apply_model_stack_quality_gate(self, payload: dict[str, object]) -> dict[str, object]:
        return self._get_model_quality_orchestrator()._apply_model_stack_quality_gate(payload)

    def delete_model_stack_version(self, status_file: str | Path) -> dict[str, object]:
        version_status_path = Path(status_file).resolve()
        versions_root = (self.root / "models" / "versions").resolve()
        if not version_status_path.exists():
            raise FileNotFoundError(f"Model version status file does not exist: {version_status_path}")
        try:
            version_status = json.loads(version_status_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"Cannot read model version status file: {exc}") from exc
        if not isinstance(version_status, dict) or not bool(version_status.get("is_model_version", False)):
            raise ValueError("Only archived model versions can be deleted. Active model stacks are protected.")
        version_root = version_status_path.parent.resolve()
        if versions_root not in version_root.parents:
            raise ValueError(f"Refusing to delete path outside models/versions: {version_root}")
        symbol = str(version_status.get("symbol", "") or "")
        timeframe = str(version_status.get("timeframe", "") or "")
        family = str(version_status.get("stack_family", "") or "")
        version_id = str(version_status.get("model_version_id", "") or version_root.name)
        shutil.rmtree(version_root)
        self.logger.info(
            "Deleted model version | symbol=%s | timeframe=%s | family=%s | version=%s | path=%s",
            symbol,
            timeframe,
            family,
            version_id,
            version_root,
        )
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "stack_family": family,
            "model_version_id": version_id,
            "deleted_path": str(version_root),
        }

    def _remap_bundle_paths(self, payload: object, path_map: dict[str, str]) -> object:
        return self._get_model_catalog_orchestrator()._remap_bundle_paths(payload, path_map)

    def _get_stack_context_orchestrator(self) -> StackContextOrchestrator:
        orchestrator = getattr(self, "stack_context_orchestrator", None)
        if orchestrator is None:
            orchestrator = StackContextOrchestrator(self)
            self.stack_context_orchestrator = orchestrator
        return orchestrator

    def _artifact_family(self, stack_family: str | None = None) -> str:
        return self._get_stack_context_orchestrator().artifact_family(stack_family)

    def _stack_variant(self, stack_family: str | None = None) -> str:
        return self._get_stack_context_orchestrator().stack_variant(stack_family)

    def _advanced_stack_settings(self, stack_family: str | None = None) -> dict[str, object]:
        return self._get_stack_context_orchestrator().advanced_stack_settings(stack_family)

    def _runtime_semantic_contract_kwargs(self, stack_family: str | None = None) -> dict[str, object]:
        return self._get_stack_context_orchestrator().runtime_semantic_contract_kwargs(stack_family)

    def _is_mamba2_ssd_context(self) -> bool:
        return self._get_stack_context_orchestrator().is_mamba2_ssd_context()

    def _is_mamba3_context(self) -> bool:
        return self._get_stack_context_orchestrator().is_mamba3_context()

    def _mamba2_ssd_effective_blend_weight(self) -> float:
        return self._get_stack_context_orchestrator().mamba2_ssd_effective_blend_weight()

    def _mamba3_effective_blend_weight(self) -> float:
        return self._get_stack_context_orchestrator().mamba3_effective_blend_weight()

    def _should_train_wsl_mamba2_sidecar(self) -> bool:
        if str(getattr(self.config, "training_quality_preset", "")).lower() == "production_fast":
            return False
        if self._is_mamba2_ssd_context():
            return True
        return (
            self.config.normalized_experimental_foundation_runtime() == "mamba2_ssd_wsl"
            and bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False))
            and bool(getattr(self.config, "wsl_mamba2_train_sidecar", True))
        )

    def _should_train_linux_mamba3_sidecar(self) -> bool:
        if str(getattr(self.config, "training_quality_preset", "")).lower() == "production_fast":
            return False
        if self._is_mamba3_context():
            return True
        return (
            self.config.normalized_experimental_foundation_runtime() == "mamba3_ssm_linux"
            and bool(getattr(self.config, "linux_mamba3_bridge_enabled", False))
            and bool(getattr(self.config, "linux_mamba3_train_sidecar", True))
        )

    def get_external_foundation_runtime_status(self, runtime_key: str | None = None) -> dict[str, object]:
        selected_runtime = str(runtime_key or self.config.normalized_experimental_foundation_runtime()).strip().lower()
        status = probe_external_runtime(selected_runtime, self.config.external_model_env_root)
        return {
            "key": status.key,
            "title": status.title,
            "integration_mode": status.integration_mode,
            "recommended_foundation_mode": status.recommended_foundation_mode,
            "env_path": status.env_path,
            "python_path": status.python_path,
            "ready": bool(status.ready),
            "status": status.status,
            "message": status.message,
            "import_results": dict(status.import_results),
        }

    def _legacy_current_artifact_paths(self, symbol: str, timeframe: str) -> dict[str, Path]:
        return self._get_model_catalog_orchestrator()._legacy_current_artifact_paths(symbol, timeframe)

    def _symbol_model_artifact_paths(self, symbol: str, timeframe: str, stack_family: str | None = None) -> dict[str, Path]:
        return self._get_model_catalog_orchestrator()._symbol_model_artifact_paths(symbol, timeframe, stack_family)

    def _component_artifact_path_overrides(self, components: object) -> dict[str, Path]:
        return self._get_model_catalog_orchestrator()._component_artifact_path_overrides(components)

    def _migrate_legacy_current_artifacts(self, symbol: str, timeframe: str) -> dict[str, Path]:
        return self._get_model_catalog_orchestrator()._migrate_legacy_current_artifacts(symbol, timeframe)

    def _resolved_symbol_model_artifact_paths(self, symbol: str, timeframe: str, stack_family: str | None = None) -> dict[str, Path]:
        return self._get_model_catalog_orchestrator()._resolved_symbol_model_artifact_paths(symbol, timeframe, stack_family)

    def _write_symbol_model_status(
        self,
        *,
        symbol: str,
        timeframe: str,
        summary: dict[str, object],
    ) -> Path:
        return self._get_model_catalog_orchestrator()._write_symbol_model_status(
            symbol=symbol,
            timeframe=timeframe,
            summary=summary,
        )

    def get_symbol_model_status(self, symbol: str, timeframe: str, stack_family: str | None = None) -> dict[str, object]:
        return self._get_model_catalog_orchestrator().get_symbol_model_status(symbol, timeframe, stack_family)

    def list_trained_model_stacks(self) -> list[dict[str, object]]:
        return self._get_model_catalog_orchestrator().list_trained_model_stacks()

    def export_model_stack_bundle(
        self,
        *,
        symbol: str,
        timeframe: str,
        stack_family: str,
        destination_path: str | Path | None = None,
        status_file: str | Path | None = None,
    ) -> dict[str, object]:
        return self._get_model_catalog_orchestrator().export_model_stack_bundle(
            symbol=symbol,
            timeframe=timeframe,
            stack_family=stack_family,
            destination_path=destination_path,
            status_file=status_file,
        )

    def import_model_stack_bundle(self, bundle_path: str | Path) -> dict[str, object]:
        return self._get_model_catalog_orchestrator().import_model_stack_bundle(bundle_path)

    def _enforce_forward_boundary(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
        start_date: str | None,
        end_date: str | None,
        mode_label: str,
    ) -> None:
        self.backtest_orchestrator._enforce_forward_boundary(
            symbol=symbol,
            timeframe=timeframe,
            model_status=model_status,
            start_date=start_date,
            end_date=end_date,
            mode_label=mode_label,
        )

    def _enforce_expected_model_id(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
        expected_model_id: str | None,
        mode_label: str,
    ) -> None:
        expected = str(expected_model_id or "").strip()
        if not expected:
            return
        actual = str(model_status.get("model_display_id", "") or "").strip()
        if actual != expected:
            raise ValueError(
                f"{mode_label} expected active model {expected} for {symbol} {timeframe}, "
                f"but found {actual or '-'}. Activate the intended model before running clean OOS."
            )

    def _capture_market_snapshot(
        self,
        *,
        symbol: str,
        timeframe: str,
        frame: pd.DataFrame,
        source: str,
        role: str,
        metadata: dict[str, object] | None = None,
    ) -> MarketDataSnapshot:
        return self.data_lake.store_market_frame(
            frame=frame,
            symbol=symbol,
            timeframe=timeframe,
            source=source,
            role=role,
            metadata=metadata or {},
        )

    def _capture_backtest_snapshots(
        self,
        *,
        symbol: str,
        timeframe: str,
        dataset: pd.DataFrame,
        timeframe_context: dict[str, pd.DataFrame],
        source: str,
        start_date: str | None,
        end_date: str | None,
    ) -> list[MarketDataSnapshot]:
        snapshots: list[MarketDataSnapshot] = []
        snapshot_meta = {
            "start_date": start_date or "",
            "end_date": end_date or "",
        }
        snapshots.append(
            self._capture_market_snapshot(
                symbol=symbol,
                timeframe=timeframe,
                frame=dataset,
                source=source,
                role="primary",
                metadata=snapshot_meta | {"context": "backtest_primary"},
            )
        )
        for context_tf, context_frame in sorted(timeframe_context.items()):
            if context_tf.upper() == timeframe.upper() or context_frame.empty:
                continue
            snapshots.append(
                self._capture_market_snapshot(
                    symbol=symbol,
                    timeframe=context_tf,
                    frame=context_frame,
                    source=source,
                    role="context",
                    metadata=snapshot_meta | {"context": "backtest_context"},
                )
            )
        return snapshots

    def _get_dataset_manifest_orchestrator(self) -> DatasetManifestOrchestrator:
        orchestrator = getattr(self, "dataset_manifest_orchestrator", None)
        if orchestrator is None:
            orchestrator = DatasetManifestOrchestrator(self)
            self.dataset_manifest_orchestrator = orchestrator
        return orchestrator

    def _persist_dataset_manifest(
        self,
        *,
        manifest_type: str,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
        snapshots: list[MarketDataSnapshot] | None = None,
        parameters: dict[str, object] | None = None,
        artifacts: dict[str, object] | None = None,
        notes: dict[str, object] | None = None,
    ) -> Path:
        return self._get_dataset_manifest_orchestrator().persist_dataset_manifest(
            manifest_type=manifest_type,
            symbol=symbol,
            timeframe=timeframe,
            bars=bars,
            start_date=start_date,
            end_date=end_date,
            snapshots=snapshots,
            parameters=parameters,
            artifacts=artifacts,
            notes=notes,
        )

    def _safe_config_snapshot(self) -> dict[str, object]:
        return self._get_dataset_manifest_orchestrator().safe_config_snapshot()

    def _compact_model_status_snapshot(self, status: dict[str, object]) -> dict[str, object]:
        allowed_keys = {
            "symbol",
            "requested_symbol",
            "timeframe",
            "stack_family",
            "stack_variant",
            "mamba_variant",
            "selected_stack_scenario",
            "selected_layer_preset",
            "sequence_backend",
            "training_start_date",
            "training_end_date",
            "trained_at",
            "summary_status",
            "summary_message",
            "model_number",
            "model_display_id",
            "model_version_id",
            "is_model_version",
            "is_active_model",
            "status_file",
            "active_status_file",
            "activated_from_version",
            "version_created_at",
            "source_manifest_path",
            "training_manifest_path",
            "report_path",
            "artifacts",
            "artifact_exists",
            "active_layers",
            "feature_contract",
            "feature_profile_hash",
            "feature_set_version_id",
            "feature_set_manifest_path",
            "layer_toggles",
            "next_gen_settings",
            MAMBA_STYLE_SETTINGS_KEY,
            "xlstm_chronos_lab_settings",
            "mamba2_ssd_lab_settings",
            "mamba3_lab_settings",
            "external_foundation_runtime",
            "external_foundation_runtime_status",
            "components",
        }
        return {key: deepcopy(value) for key, value in status.items() if key in allowed_keys}

    def _get_signal_stack_factory(self) -> SignalStackFactory:
        factory = getattr(self, "signal_stack_factory", None)
        if factory is None:
            factory = SignalStackFactory(self)
            self.signal_stack_factory = factory
        return factory

    def _signal_stack(self, symbol: str, timeframe: str) -> tuple[CatBoostMetaModel, SignalEngine]:
        return self._get_signal_stack_factory().build_signal_stack(symbol, timeframe)

    def _get_director_stack_factory(self) -> DirectorStackFactory:
        factory = getattr(self, "director_stack_factory", None)
        if factory is None:
            factory = DirectorStackFactory(self)
            self.director_stack_factory = factory
        return factory

    def _director_stack(self, symbol: str, timeframe: str) -> MultiArchitectureSequenceStack:
        return self._get_director_stack_factory().build_director_stack(symbol, timeframe)

    def _mamba2_trainer(self, symbol: str, timeframe: str) -> Mamba2Trainer | None:
        if str(getattr(self.config, "training_quality_preset", "")).lower() == "production_fast":
            return None
        family = self._artifact_family(self.config.stack_family)
        if not is_mamba_style_family(family):
            return None
        artifacts = self._resolved_symbol_model_artifact_paths(symbol, timeframe, family)
        artifact_path = artifacts.get("mamba2_core")
        if not isinstance(artifact_path, Path):
            return None
        return Mamba2Trainer(artifact_path=artifact_path)

    def _emit(self, callback: object | None, payload: dict[str, object]) -> None:
        if callback is not None:
            callback(payload)

    def _emit_progress(
        self,
        callback: object | None,
        mode: str,
        percent: float,
        message: str,
        indeterminate: bool = False,
    ) -> None:
        self._emit(
            callback,
            {
                "type": "progress",
                "mode": mode,
                "percent": max(0.0, min(float(percent), 100.0)),
                "message": message,
                "indeterminate": bool(indeterminate),
            },
        )

    def _training_stop_requested(self, stop_event: Event | None = None) -> bool:
        event = stop_event or self._training_stop_event
        return bool(event is not None and event.is_set())

    def _raise_if_training_stopped(
        self,
        stop_event: Event | None = None,
        progress_callback: object | None = None,
        *,
        stage_key: str = "user_stop",
        percent: float = 0.0,
        detail: str = "",
    ) -> None:
        if not self._training_stop_requested(stop_event):
            return
        message = "Training stopped by user. Saved manifests/artifacts remain available for Resume / continue."
        self._emit(
            progress_callback,
            {
                "type": "train_stage",
                "stage_key": stage_key,
                "title": "User Stop",
                "status": "stopped",
                "percent": percent,
                "message": message,
                "detail": detail,
                "component": stage_key,
            },
        )
        self._emit(progress_callback, {"type": "status", "message": message})
        raise InterruptedError(message)

    def _validate_backtest_period(self, start_date: str | None, end_date: str | None) -> tuple[str | None, str | None]:
        start = start_date.strip() if start_date else None
        end = end_date.strip() if end_date else None
        if bool(start) != bool(end):
            raise ValueError("Backtest period requires both start date and end date in YYYY-MM-DD format")
        if start and end:
            start_value = date.fromisoformat(start)
            end_value = date.fromisoformat(end)
            if end_value < start_value:
                raise ValueError("Backtest end date must be on or after start date")
        return start, end

    def _validate_backtest_primary_dataset(
        self,
        *,
        symbol: str,
        timeframe: str,
        frame: pd.DataFrame,
        start_date: str | None,
        end_date: str | None,
    ) -> None:
        self.dataset_loader._validate_backtest_primary_dataset(
            symbol=symbol,
            timeframe=timeframe,
            frame=frame,
            start_date=start_date,
            end_date=end_date,
        )

    def _history_unavailable_message(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str | None = None,
        end_date: str | None = None,
        bars: int | None = None,
    ) -> str:
        return self.dataset_loader._history_unavailable_message(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            bars=bars,
        )

    def _warm_up_python_backtest_history(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str | None,
        end_date: str | None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        return self.dataset_loader._warm_up_python_backtest_history(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            progress_callback=progress_callback,
        )

    def _is_mt5_history_fetch_error(self, exc: Exception) -> bool:
        return self._get_mt5_session_orchestrator().is_history_fetch_error(exc)

    def _get_mt5_session_orchestrator(self) -> MT5SessionOrchestrator:
        orchestrator = getattr(self, "mt5_session_orchestrator", None)
        if orchestrator is None:
            orchestrator = MT5SessionOrchestrator(self)
            self.mt5_session_orchestrator = orchestrator
        return orchestrator

    def _prepare_mt5_history_session(self, symbol: str, timeframe: str) -> None:
        self._get_mt5_session_orchestrator().prepare_history_session(symbol, timeframe)

    def _recover_mt5_history_session(self, symbol: str, timeframe: str, exc: Exception) -> None:
        self._get_mt5_session_orchestrator().recover_history_session(symbol, timeframe, exc)

    def _parity_label(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str | None,
        end_date: str | None,
        model_status: dict[str, object] | None = None,
    ) -> str:
        return self._get_parity_artifact_orchestrator().build_label(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            model_status=model_status,
        )

    def _get_parity_artifact_orchestrator(self) -> ParityArtifactOrchestrator:
        orchestrator = getattr(self, "parity_artifact_orchestrator", None)
        if orchestrator is None:
            orchestrator = ParityArtifactOrchestrator(self)
            self.parity_artifact_orchestrator = orchestrator
        return orchestrator

    def _write_parity_summary(self, *, mode: str, payload: dict[str, object], label: str) -> str:
        return self._get_parity_artifact_orchestrator().write_summary(mode=mode, payload=payload, label=label)

    def _model_readiness_gate_report(self, model_status: dict[str, object]) -> dict[str, object]:
        return self.backtest_orchestrator._model_readiness_gate_report(model_status)

    def _write_source_snapshot_drift_report(
        self,
        *,
        label: str,
        model_status: dict[str, object],
        backtest_manifest_path: Path,
    ) -> tuple[dict[str, object], str]:
        return self.backtest_orchestrator._write_source_snapshot_drift_report(
            label=label,
            model_status=model_status,
            backtest_manifest_path=backtest_manifest_path,
        )

    def _write_decision_report(
        self,
        *,
        target: Path,
        symbol: str,
        timeframe: str,
        start_date: str | None,
        end_date: str | None,
        model_status: dict[str, object],
        stats: dict[str, object],
        signal_summary: dict[str, object],
        manifest_path: Path | None,
        trades_path: Path,
        equity_path: Path,
        parity_summary_path: str,
        parity_compare_path: str,
    ) -> str:
        return self._get_experiment_reporting_orchestrator()._write_decision_report(
            target=target,
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            model_status=model_status,
            stats=stats,
            signal_summary=signal_summary,
            manifest_path=manifest_path,
            trades_path=trades_path,
            equity_path=equity_path,
            parity_summary_path=parity_summary_path,
            parity_compare_path=parity_compare_path,
        )

    def _write_parity_compare_if_ready(self, *, label: str) -> str:
        return self._get_experiment_reporting_orchestrator()._write_parity_compare_if_ready(label=label)

    def _register_training_experiment(
        self,
        *,
        symbol: str,
        timeframe: str,
        summary: dict[str, object],
        manifest_path: str,
        start_date: str | None,
        end_date: str | None,
    ) -> None:
        self._get_experiment_reporting_orchestrator()._register_training_experiment(
            symbol=symbol,
            timeframe=timeframe,
            summary=summary,
            manifest_path=manifest_path,
            start_date=start_date,
            end_date=end_date,
        )

    def _register_backtest_experiment(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
        payload: dict[str, object],
    ) -> None:
        self._get_experiment_reporting_orchestrator()._register_backtest_experiment(
            symbol=symbol,
            timeframe=timeframe,
            model_status=model_status,
            payload=payload,
        )

    def _register_mt5_experiment(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
        payload: dict[str, object],
    ) -> None:
        self._get_experiment_reporting_orchestrator()._register_mt5_experiment(
            symbol=symbol,
            timeframe=timeframe,
            model_status=model_status,
            payload=payload,
        )

    def _register_gann_backtest_experiment(
        self,
        *,
        symbol: str,
        timeframe: str,
        payload: dict[str, object],
    ) -> None:
        self._get_experiment_reporting_orchestrator()._register_gann_backtest_experiment(
            symbol=symbol,
            timeframe=timeframe,
            payload=payload,
        )

    def _load_backtest_dataset(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
        history_warmup: dict[str, object] | None = None,
    ) -> object:
        return self.dataset_loader._load_backtest_dataset(
            symbol,
            timeframe,
            bars,
            start_date,
            end_date,
            history_warmup=history_warmup,
        )

    def _load_backtest_execution_dataset(
        self,
        symbol: str,
        primary_timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
    ) -> pd.DataFrame | None:
        return self.dataset_loader._load_backtest_execution_dataset(symbol, primary_timeframe, bars, start_date, end_date)

    def _timeframe_minutes(self, timeframe: str) -> int:
        token = str(timeframe or "").strip().upper()
        mapping = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}
        return mapping.get(token, 0)

    def _context_warmup_start_date(self, start_date: str | None, timeframe: str) -> str | None:
        if not start_date:
            return start_date
        minutes = self._timeframe_minutes(timeframe)
        if minutes <= 0:
            return start_date
        try:
            start = pd.Timestamp(start_date)
        except Exception:
            return start_date
        required_bars = max(int(getattr(self.config, "sequence_length", 0) or 0) + 128, 512)
        warmup = pd.Timedelta(minutes=minutes * required_bars)
        return (start - warmup).strftime("%Y-%m-%d")

    def _minimum_sequence_context_rows(self) -> int:
        sequence_length = int(getattr(self.config, "sequence_length", 0) or 0)
        return max(sequence_length + 8, 64)

    def _validate_backtest_execution_replay_dataset(
        self,
        *,
        symbol: str,
        primary_timeframe: str,
        execution_timeframe: str,
        frame: pd.DataFrame,
        start_date: str | None,
        end_date: str | None,
        strict: bool,
    ) -> None:
        self.dataset_loader._validate_backtest_execution_replay_dataset(
            symbol=symbol,
            primary_timeframe=primary_timeframe,
            execution_timeframe=execution_timeframe,
            frame=frame,
            start_date=start_date,
            end_date=end_date,
            strict=strict,
        )

    def _load_multi_timeframe_datasets(
        self,
        symbol: str,
        primary_timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
        primary_dataset: pd.DataFrame | None = None,
    ) -> dict[str, pd.DataFrame]:
        return self.dataset_loader._load_multi_timeframe_datasets(
            symbol,
            primary_timeframe,
            bars,
            start_date,
            end_date,
            primary_dataset=primary_dataset,
        )

    def _trim_live_frame(self, frame: pd.DataFrame, limit: int) -> pd.DataFrame:
        return self.live_orchestrator._trim_live_frame(frame, limit)
    def _trim_live_context(self, frames: dict[str, pd.DataFrame], limit: int) -> dict[str, pd.DataFrame]:
        return self.live_orchestrator._trim_live_context(frames, limit)
    def _recover_live_connection(
        self,
        symbols: list[str],
        timeframe: str,
        event_callback: object | None,
        stop_event: Event,
    ) -> bool:
        return self.live_orchestrator._recover_live_connection(
            symbols=symbols,
            timeframe=timeframe,
            event_callback=event_callback,
            stop_event=stop_event,
        )
    def _serialize_decision(self, decision: object) -> dict[str, object]:
        return self.live_orchestrator._serialize_decision(decision)
    def _build_model_health_rows(
        self,
        symbol: str,
        timeframe: str,
        signal_engine: SignalEngine,
    ) -> list[dict[str, object]]:
        return self.live_orchestrator._build_model_health_rows(symbol, timeframe, signal_engine)
    def _serialize_actions(self, actions: list[object]) -> list[dict[str, object]]:
        return self.live_orchestrator._serialize_actions(actions)
    def _get_symbol_scanner_orchestrator(self) -> SymbolScannerOrchestrator:
        orchestrator = getattr(self, "symbol_scanner_orchestrator", None)
        if orchestrator is None:
            orchestrator = SymbolScannerOrchestrator(self)
            self.symbol_scanner_orchestrator = orchestrator
        return orchestrator

    def get_symbol_catalog(self, search: str | None = None) -> list[dict[str, str]]:
        return self._get_symbol_scanner_orchestrator().get_symbol_catalog(search=search)

    def get_available_symbols(self, search: str | None = None) -> list[str]:
        return self._get_symbol_scanner_orchestrator().get_available_symbols(search=search)

    def _scanner_trade_mode_name(self, trade_mode: int | None) -> str:
        return self._get_symbol_scanner_orchestrator().scanner_trade_mode_name(trade_mode)

    def _scanner_linreg_slope_r2(self, series: pd.Series, lookback: int = 40) -> tuple[float, float]:
        return self._get_symbol_scanner_orchestrator().scanner_linreg_slope_r2(series, lookback)

    def _scanner_adx(self, frame: pd.DataFrame, window: int = 14) -> tuple[float, float, float]:
        return self._get_symbol_scanner_orchestrator().scanner_adx(frame, window)

    def _score_trend_symbol(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        symbol_path: str,
        description: str,
    ) -> dict[str, object] | None:
        return self._get_symbol_scanner_orchestrator().score_trend_symbol(
            symbol=symbol,
            timeframe=timeframe,
            bars=bars,
            symbol_path=symbol_path,
            description=description,
        )

    def scan_symbol_trends(
        self,
        *,
        timeframe: str,
        bars: int = 320,
        search: str | None = None,
        top_n: int = 100,
        progress_callback: object | None = None,
    ) -> list[dict[str, object]]:
        return self._get_symbol_scanner_orchestrator().scan_symbol_trends(
            timeframe=timeframe,
            bars=bars,
            search=search,
            top_n=top_n,
            progress_callback=progress_callback,
        )

    def _get_mt5_connection_orchestrator(self) -> MT5ConnectionOrchestrator:
        orchestrator = getattr(self, "mt5_connection_orchestrator", None)
        if orchestrator is None:
            orchestrator = MT5ConnectionOrchestrator(self)
            self.mt5_connection_orchestrator = orchestrator
        return orchestrator

    def update_mt5_connection_settings(
        self,
        *,
        login: int,
        password: str,
        server: str,
        terminal_path: str | None = None,
        tester_terminal_path: str | None = None,
        persist: bool = True,
    ) -> dict[str, object]:
        return self._get_mt5_connection_orchestrator().update_connection_settings(
            login=login,
            password=password,
            server=server,
            terminal_path=terminal_path,
            tester_terminal_path=tester_terminal_path,
            persist=persist,
        )

    def disconnect_mt5(self) -> dict[str, object]:
        return self._get_mt5_connection_orchestrator().disconnect()

    def _object_to_dict(self, value: object) -> dict[str, object]:
        return self._get_mt5_connection_orchestrator().object_to_dict(value)

    def get_mt5_connection_snapshot(self, symbol: str | None = None) -> dict[str, object]:
        return self._get_mt5_connection_orchestrator().connection_snapshot(symbol)

    def list_symbols(self, search: str | None = None) -> None:
        symbols = self.get_available_symbols(search=search)
        for symbol in symbols[:250]:
            print(symbol)
        print(f"\nTotal symbols: {len(symbols)}")

    def _apply_model_feature_contract_for_inference(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
    ) -> dict[str, object]:
        return self._get_model_feature_contract_orchestrator()._apply_model_feature_contract_for_inference(
            symbol=symbol,
            timeframe=timeframe,
            model_status=model_status,
        )

    def _validate_backtest_signal_integrity(
        self,
        *,
        symbol: str,
        timeframe: str,
        result,
        feature_contract_check: dict[str, object],
    ) -> None:
        self.backtest_orchestrator._validate_backtest_signal_integrity(
            symbol=symbol,
            timeframe=timeframe,
            result=result,
            feature_contract_check=feature_contract_check,
        )

    def _get_model_artifact_identity_orchestrator(self) -> ModelArtifactIdentityOrchestrator:
        orchestrator = getattr(self, "model_artifact_identity_orchestrator", None)
        if orchestrator is None:
            orchestrator = ModelArtifactIdentityOrchestrator(self)
            self.model_artifact_identity_orchestrator = orchestrator
        return orchestrator

    def _artifact_fingerprint(self, path: str | Path) -> dict[str, object]:
        return self._get_model_artifact_identity_orchestrator().artifact_fingerprint(path)

    def _validate_active_model_artifact_identity(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
    ) -> dict[str, object]:
        return self._get_model_artifact_identity_orchestrator().validate_active_model_artifact_identity(
            symbol=symbol,
            timeframe=timeframe,
            model_status=model_status,
        )

    def _apply_backtest_sidecar_policy(self, model_status: dict[str, object]) -> dict[str, object]:
        return self.backtest_orchestrator._apply_backtest_sidecar_policy(model_status)

    def run_backtest(
        self,
        symbols: list[str],
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float | None = None,
        entry_confidence_threshold: float | None = None,
        expected_model_id: str | None = None,
        progress_callback: object | None = None,
    ) -> list[dict[str, object]]:
        return self.backtest_orchestrator.run_backtest(
            symbols=symbols,
            timeframe=timeframe,
            bars=bars,
            start_date=start_date,
            end_date=end_date,
            initial_deposit=initial_deposit,
            lot_mode=lot_mode,
            fixed_lot=fixed_lot,
            entry_confidence_threshold=entry_confidence_threshold,
            expected_model_id=expected_model_id,
            progress_callback=progress_callback,
        )

    def run_gann_backtest(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float | None = None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        return self.backtest_orchestrator.run_gann_backtest(
            symbol=symbol,
            timeframe=timeframe,
            bars=bars,
            start_date=start_date,
            end_date=end_date,
            initial_deposit=initial_deposit,
            lot_mode=lot_mode,
            fixed_lot=fixed_lot,
            progress_callback=progress_callback,
        )

    def run_mt5_backtest(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float | None = None,
        visual: bool = True,
        shutdown_terminal: bool = False,
        entry_confidence_threshold: float | None = None,
        expected_model_id: str | None = None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        return self.backtest_orchestrator.run_mt5_backtest(
            symbol=symbol,
            timeframe=timeframe,
            bars=bars,
            start_date=start_date,
            end_date=end_date,
            initial_deposit=initial_deposit,
            lot_mode=lot_mode,
            fixed_lot=fixed_lot,
            visual=visual,
            shutdown_terminal=shutdown_terminal,
            entry_confidence_threshold=entry_confidence_threshold,
            expected_model_id=expected_model_id,
            progress_callback=progress_callback,
        )

    def run_preset_backtests(
        self,
        symbols: list[str],
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float | None = None,
        preset_keys: list[str] | None = None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        return self.backtest_orchestrator.run_preset_backtests(
            symbols=symbols,
            timeframe=timeframe,
            bars=bars,
            start_date=start_date,
            end_date=end_date,
            initial_deposit=initial_deposit,
            lot_mode=lot_mode,
            fixed_lot=fixed_lot,
            preset_keys=preset_keys,
            progress_callback=progress_callback,
        )

    def build_research_dataset_from_lake(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str | None = None,
        end_date: str | None = None,
        source: str | None = None,
        role: str | None = None,
        zone: str = "raw",
        limit_snapshots: int | None = None,
        dataset_name: str = "research_dataset",
    ) -> dict[str, object]:
        result = self.market_dataset_builder.build_from_lake(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            source=source,
            role=role,
            zone=zone,
            limit_snapshots=limit_snapshots,
            dataset_name=dataset_name,
            parameters={
                "selected_preset": self.config.selected_layer_preset,
                "stack_family": self.config.stack_family,
                "active_layers": list(self.config.layer_toggles.active_layers()),
            },
            notes={
                "builder": "market_dataset_builder",
            },
        )
        summary = self.market_dataset_builder.build_summary(result)
        self.logger.info(
            "Built research dataset for %s %s rows=%s manifest=%s",
            symbol,
            timeframe,
            summary["rows"],
            summary["manifest_path"],
        )
        return summary

    def build_training_dataset_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        symbol: str,
        timeframe: str,
    ) -> dict[str, object]:
        meta_model, signal_engine = self._signal_stack(symbol, timeframe)
        result = self.training_dataset_builder.build_from_manifest(
            manifest_path=manifest_path,
            meta_model=meta_model,
            signal_engine=signal_engine,
            layer_toggles=self.config.layer_toggles,
            feature_selection=self.config.feature_selection,
        )
        summary = {
            "status": result.status,
            "message": result.message,
            "feature_set_version_id": result.feature_set_version_id,
            "feature_set_manifest_path": result.feature_set_manifest_path,
            "training_manifest_path": result.training_manifest_path,
            "features_path": result.features_path,
            "labels_path": result.labels_path,
            "weights_path": result.weights_path,
            "sample_count": result.sample_count,
            "feature_count": result.feature_count,
        }
        self.logger.info(
            "Built training dataset from manifest %s status=%s samples=%s features=%s",
            manifest_path,
            result.status,
            result.sample_count,
            result.feature_count,
        )
        return summary

    def train_catboost_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        symbol: str,
        timeframe: str,
    ) -> dict[str, object]:
        meta_model, signal_engine = self._signal_stack(symbol, timeframe)
        result = self.training_pipeline.train_catboost_from_manifest(
            manifest_path=manifest_path,
            meta_model=meta_model,
            signal_engine=signal_engine,
        )
        summary = {
            "status": result.status,
            "message": result.message,
            "manifest_path": result.manifest_path,
            "model_path": result.model_path,
            "split_manifest_path": result.split_manifest_path,
            "training_report_path": result.training_report_path,
            "sample_count": result.sample_count,
            "feature_count": result.feature_count,
            "metrics": result.metrics,
        }
        self.logger.info(
            "Trained CatBoost from manifest %s samples=%s features=%s",
            result.manifest_path,
            result.sample_count,
            result.feature_count,
        )
        return summary

    def _enforce_commodity_nextgen_quality_baseline(
        self,
        *,
        symbol: str,
        timeframe: str,
        progress_callback: object | None = None,
    ) -> None:
        self._get_training_orchestrator()._enforce_commodity_nextgen_quality_baseline(
            symbol=symbol,
            timeframe=timeframe,
            progress_callback=progress_callback,
        )

    def _training_quality_snapshot(self) -> dict[str, object]:
        return self._get_training_orchestrator()._training_quality_snapshot()

    def _set_training_config_value(self, changes: list[str], attr: str, value: object, label: str | None = None) -> None:
        self._get_training_orchestrator()._set_training_config_value(changes, attr, value, label)

    def _set_training_layer_toggle(self, changes: list[str], attr: str, value: bool, label: str | None = None) -> None:
        self._get_training_orchestrator()._set_training_layer_toggle(changes, attr, value, label)

    def _set_training_feature_groups(self, changes: list[str], disabled_groups: list[str]) -> None:
        self._get_training_orchestrator()._set_training_feature_groups(changes, disabled_groups)

    def _restore_training_contract_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        changes: list[str],
        warnings: list[str],
    ) -> None:
        self._get_training_orchestrator()._restore_training_contract_from_manifest(
            manifest_path=manifest_path,
            changes=changes,
            warnings=warnings,
        )

    def _prepare_training_quality_profile(
        self,
        *,
        symbol: str,
        timeframe: str,
        manifest_path: str | Path,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        return self._get_training_orchestrator()._prepare_training_quality_profile(
            symbol=symbol,
            timeframe=timeframe,
            manifest_path=manifest_path,
            progress_callback=progress_callback,
        )

    def train_model_stack_from_manifest(self, *args, **kwargs):
        return self._get_training_orchestrator().train_model_stack_from_manifest(*args, **kwargs)

    def _lock_training_to_local_artifacts(self) -> None:
        self._get_training_orchestrator()._lock_training_to_local_artifacts()

    def _activate_training_offline_snapshot_mode(
        self,
        *,
        symbol: str,
        timeframe: str,
        source_manifest_path: Path,
        progress_callback: object | None = None,
    ) -> None:
        self._get_training_orchestrator()._activate_training_offline_snapshot_mode(
            symbol=symbol,
            timeframe=timeframe,
            source_manifest_path=source_manifest_path,
            progress_callback=progress_callback,
        )

    def _coerce_training_labels(self, labels: object) -> pd.Series:
        return self._get_training_orchestrator()._coerce_training_labels(labels)

    def _replace_component_payload(self, components: list[dict[str, object]], payload: dict[str, object]) -> None:
        self._get_training_orchestrator()._replace_component_payload(components, payload)

    def _summarize_component_payloads(self, components: list[dict[str, object]]) -> tuple[str, str]:
        return self._get_training_orchestrator()._summarize_component_payloads(components)

    @staticmethod
    def _format_duration(seconds: float) -> str:
        return TrainingOrchestrator._format_duration(seconds)

    def _repair_auxiliary_ai_layers_from_source(self, *args, **kwargs):
        return self._get_model_maintenance_orchestrator()._repair_auxiliary_ai_layers_from_source(*args, **kwargs)

    def _write_multi_model_training_report(
        self,
        *,
        report_path: str | Path,
        status: str,
        source_manifest_path: str,
        training_manifest_path: str,
        components: list[dict[str, object]],
        started_at: str = "",
        finished_at: str = "",
        duration_seconds: float | None = None,
    ) -> Path:
        return self._get_training_orchestrator()._write_multi_model_training_report(
            report_path=report_path,
            status=status,
            source_manifest_path=source_manifest_path,
            training_manifest_path=training_manifest_path,
            components=components,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=duration_seconds,
        )

    def _training_recovery_dir(self, *args, **kwargs):
        return self._get_training_orchestrator()._training_recovery_dir(*args, **kwargs)

    def _training_recovery_key(self, *args, **kwargs):
        return self._get_training_orchestrator()._training_recovery_key(*args, **kwargs)

    def _write_training_recovery_checkpoint(self, *args, **kwargs):
        return self._get_training_orchestrator()._write_training_recovery_checkpoint(*args, **kwargs)

    def _read_training_recovery_checkpoint(self, *args, **kwargs):
        return self._get_training_orchestrator()._read_training_recovery_checkpoint(*args, **kwargs)

    def list_interrupted_training_checkpoints(self, *args, **kwargs):
        return self._get_training_orchestrator().list_interrupted_training_checkpoints(*args, **kwargs)

    def latest_interrupted_training_checkpoint(self, *args, **kwargs):
        return self._get_training_orchestrator().latest_interrupted_training_checkpoint(*args, **kwargs)

    def _complete_training_recovery_checkpoint(self, *args, **kwargs):
        return self._get_training_orchestrator()._complete_training_recovery_checkpoint(*args, **kwargs)

    def recover_interrupted_training(self, *args, **kwargs):
        return self._get_training_orchestrator().recover_interrupted_training(*args, **kwargs)

    def _manifest_has_sidecar_training_artifacts(self, *args, **kwargs):
        return self._get_training_orchestrator()._manifest_has_sidecar_training_artifacts(*args, **kwargs)

    def _should_use_full_wsl_mamba2_training(self, *args, **kwargs):
        return self._get_training_orchestrator()._should_use_full_wsl_mamba2_training(*args, **kwargs)

    def _manifest_has_source_snapshots(self, *args, **kwargs):
        return self._get_training_orchestrator()._manifest_has_source_snapshots(*args, **kwargs)

    def _resolve_wsl_mamba2_sidecar_manifest_path(self, *args, **kwargs):
        return self._get_training_orchestrator()._resolve_wsl_mamba2_sidecar_manifest_path(*args, **kwargs)

    def _sidecar_python_executable(self, *args, **kwargs):
        return self._get_training_orchestrator()._sidecar_python_executable(*args, **kwargs)

    def _run_wsl_mamba2_sidecar_in_subprocess(self, *args, **kwargs):
        return self._get_training_orchestrator()._run_wsl_mamba2_sidecar_in_subprocess(*args, **kwargs)

    def _run_linux_mamba3_sidecar_in_subprocess(self, *args, **kwargs):
        return self._get_training_orchestrator()._run_linux_mamba3_sidecar_in_subprocess(*args, **kwargs)

    def _train_linux_mamba3_sidecar_from_manifest(self, *args, **kwargs):
        return self._get_training_orchestrator()._train_linux_mamba3_sidecar_from_manifest(*args, **kwargs)

    def _train_wsl_mamba2_sidecar_from_manifest(self, *args, **kwargs):
        return self._get_training_orchestrator()._train_wsl_mamba2_sidecar_from_manifest(*args, **kwargs)

    def repair_model_stack_failed_components(
        self,
        *,
        symbol: str,
        timeframe: str,
        progress_callback: object | None = None,
        stop_event: Event | None = None,
    ) -> dict[str, object]:
        return self._get_model_maintenance_orchestrator().repair_model_stack_failed_components(
            symbol=symbol,
            timeframe=timeframe,
            progress_callback=progress_callback,
            stop_event=stop_event,
        )

    def train_model_stack(self, *args, **kwargs):
        return self._get_training_orchestrator().train_model_stack(*args, **kwargs)

    def run_live(
        self,
        symbols: list[str],
        timeframe: str,
        bars: int,
        refresh_seconds: int,
        dry_run: bool = True,
        event_callback: object | None = None,
        stop_event: Event | None = None,
    ) -> None:
        self.live_orchestrator.run_live(
            symbols=symbols,
            timeframe=timeframe,
            bars=bars,
            refresh_seconds=refresh_seconds,
            dry_run=dry_run,
            event_callback=event_callback,
            stop_event=stop_event,
        )

    def interactive(self) -> None:
        TradingGUI(self, self.config).run()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AI Quant Platform trading application")
    parser.add_argument("--mode", choices=["ui", "cli", "symbols", "backtest", "mt5-backtest", "live", "news-ingest", "research-dataset", "build-training-dataset", "train-manifest", "train-stack", "recover-training"], default="ui")
    parser.add_argument("--config", default=None, help="Path to JSON config")
    parser.add_argument("--symbols", default=None, help="Comma-separated symbols")
    parser.add_argument("--stack-family", default=None, help="Model stack family, e.g. mamba2_ssd_lab or next_gen")
    parser.add_argument("--timeframe", default=None, help="M1/M2/M3/M4/M5/M6/M10/M12/M15/M20/M30/H1/H2/H3/H4/H6/H8/H12/D1/W1/MN1")
    parser.add_argument("--bars", type=int, default=None, help="History bars")
    parser.add_argument("--start-date", default=None, help="Backtest/tester start date YYYY-MM-DD")
    parser.add_argument("--end-date", default=None, help="Backtest/tester end date YYYY-MM-DD")
    parser.add_argument("--training-quality-preset", choices=["fast", "standard", "full_quality", "top_replay"], default=None, help="Training preset: fast, standard, full_quality, or top_replay.")
    parser.add_argument("--training-quality-mode", choices=["standard", "full_quality"], default=None, help="Compatibility override for training quality; prefer --training-quality-preset.")
    parser.add_argument("--initial-deposit", type=float, default=None, help="Backtest/tester initial deposit")
    parser.add_argument("--backtest-engine", choices=["custom_event", "vectorbt", "backtrader"], default=None, help="Python backtest engine")
    parser.add_argument("--backtest-execution-mode", choices=["m1_replay", "primary_tf", "tick_replay"], default=None, help="Execution replay mode for Python backtest")
    parser.add_argument("--backtest-execution-timeframe", default=None, help="Lower timeframe used for execution replay, default M1")
    parser.add_argument("--lot-mode", choices=["auto", "fixed"], default=None, help="Backtest lot sizing mode")
    parser.add_argument("--fixed-lot", type=float, default=None, help="Fixed lot size for backtest/tester")
    parser.add_argument("--entry-confidence-threshold", type=float, default=None, help="Override entry confidence gate for backtest/tester research runs")
    parser.add_argument("--expected-model-id", default=None, help="Fail if the active model id differs from this value")
    parser.add_argument("--regime-ev-filter", choices=["config", "on", "off"], default="config", help="Override regime-aware EV entry filter")
    parser.add_argument("--enable-school-factors", action="store_true", help="Enable Gann/Cowan school factor pack for research backtests.")
    parser.add_argument("--school-risk-multiplier", choices=["config", "on", "off"], default="config", help="Override school-factor risk multiplier overlay.")
    parser.add_argument("--school-ev-model-path", default=None, help="Path to calibrated school-factor EV joblib model.")
    parser.add_argument("--school-ev-residual-quantile", type=float, default=None, help="Residual quantile used for school EV lower-bound risk policy, e.g. 0.50, 0.65, 0.80.")
    parser.add_argument("--school-ev-cost-stress-atr", type=float, default=None, help="Additional ATR cost stress subtracted from school EV lower bound.")
    parser.add_argument("--refresh-seconds", type=int, default=None, help="Live refresh period")
    parser.add_argument("--search", default=None, help="Filter for symbol list")
    parser.add_argument("--source", default=None, help="Lake source filter for research-dataset mode")
    parser.add_argument("--role", default=None, help="Lake role filter for research-dataset mode")
    parser.add_argument("--zone", default="raw", help="Lake zone for research-dataset mode")
    parser.add_argument("--limit-snapshots", type=int, default=None, help="Limit number of snapshots used in research-dataset mode")
    parser.add_argument("--dataset-name", default="research_dataset", help="Dataset manifest type/name for research-dataset mode")
    parser.add_argument("--manifest-path", default=None, help="Manifest path for train-manifest/train-stack mode")
    parser.add_argument("--dry-run", action="store_true", help="Simulate live orders without sending to MT5")
    parser.add_argument("--write-config", action="store_true", help="Create default config.json and exit")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.mode == "ui" and not acquire_ui_single_instance_mutex():
        print("AI Quant Platform is already running or starting. Duplicate GUI launch skipped.")
        return 0

    if args.write_config:
        target = save_default_config()
        print(f"Created default config at {target}")
        return 0

    config = load_config(args.config or PROJECT_ROOT / "config.json")
    if args.symbols:
        config.symbols = [symbol.strip() for symbol in args.symbols.split(",") if symbol.strip()]
    if args.stack_family:
        config.stack_family = args.stack_family
    if args.timeframe:
        config.timeframe = args.timeframe.upper()
    if args.bars is not None:
        config.history_bars = args.bars
    if args.start_date:
        config.backtest_start_date = args.start_date
    if args.end_date:
        config.backtest_end_date = args.end_date
    if args.training_quality_preset:
        config.training_quality_preset = args.training_quality_preset
        config.training_quality_mode = ""
    if args.training_quality_mode:
        config.training_quality_mode = args.training_quality_mode
    if args.initial_deposit is not None:
        config.backtest_initial_deposit = args.initial_deposit
    if args.backtest_engine:
        config.backtest_engine = args.backtest_engine
    if args.backtest_execution_mode:
        config.backtest_execution_mode = args.backtest_execution_mode
    if args.backtest_execution_timeframe:
        config.backtest_execution_timeframe = args.backtest_execution_timeframe.upper()
    if args.lot_mode:
        config.backtest_lot_mode = args.lot_mode
    if args.fixed_lot is not None:
        config.backtest_fixed_lot = args.fixed_lot
    if args.entry_confidence_threshold is not None:
        config.entry_confidence_threshold = max(0.0, min(float(args.entry_confidence_threshold), 1.0))
    if args.regime_ev_filter == "on":
        config.regime_ev_filter_enabled = True
    elif args.regime_ev_filter == "off":
        config.regime_ev_filter_enabled = False
    if args.enable_school_factors:
        config.enable_school_factor_context = True
        config.session_enable_school_factor_context_override = True
    if args.school_risk_multiplier == "on":
        config.school_risk_multiplier_enabled = True
        config.enable_school_factor_context = True
        config.session_enable_school_factor_context_override = True
        config.session_school_risk_multiplier_override = True
    elif args.school_risk_multiplier == "off":
        config.school_risk_multiplier_enabled = False
        config.session_school_risk_multiplier_override = True
    if args.school_ev_model_path:
        config.school_ev_model_path = args.school_ev_model_path
    if args.school_ev_residual_quantile is not None:
        config.school_ev_residual_quantile = max(0.0, min(float(args.school_ev_residual_quantile), 1.0))
    if args.school_ev_cost_stress_atr is not None:
        config.school_ev_cost_stress_atr = max(0.0, float(args.school_ev_cost_stress_atr))
    if args.refresh_seconds:
        config.refresh_seconds = args.refresh_seconds
    if args.dry_run:
        config.dry_run = True

    app = TradingApplication(config)

    try:
        if args.mode == "symbols":
            app.list_symbols(search=args.search)
        elif args.mode == "research-dataset":
            symbol = config.symbols[0]
            summary = app.build_research_dataset_from_lake(
                symbol=symbol,
                timeframe=config.timeframe,
                start_date=config.backtest_start_date or None,
                end_date=config.backtest_end_date or None,
                source=args.source,
                role=args.role,
                zone=args.zone,
                limit_snapshots=args.limit_snapshots,
                dataset_name=args.dataset_name,
            )
            print(pd.Series(summary).to_string())
        elif args.mode == "build-training-dataset":
            if not args.manifest_path:
                raise ValueError("--manifest-path is required for build-training-dataset mode")
            symbol = config.symbols[0]
            summary = app.build_training_dataset_from_manifest(
                manifest_path=args.manifest_path,
                symbol=symbol,
                timeframe=config.timeframe,
            )
            print(pd.Series(summary).to_string())
        elif args.mode == "train-manifest":
            if not args.manifest_path:
                raise ValueError("--manifest-path is required for train-manifest mode")
            symbol = config.symbols[0]
            summary = app.train_catboost_from_manifest(
                manifest_path=args.manifest_path,
                symbol=symbol,
                timeframe=config.timeframe,
            )
            print(pd.Series(summary).to_string())
        elif args.mode == "train-stack":
            if not args.manifest_path:
                raise ValueError("--manifest-path is required for train-stack mode")
            cli_symbol = str(config.symbols[0] if config.symbols else "").strip()
            cli_timeframe = str(config.timeframe or "").strip().upper()
            try:
                cli_manifest = app.dataset_manifest_store.load(args.manifest_path)
                cli_symbol = str(getattr(cli_manifest, "symbol", "") or cli_symbol).strip()
                cli_timeframe = str(getattr(cli_manifest, "timeframe", "") or cli_timeframe).strip().upper()
            except Exception:
                pass
            previous_active_version_status_path = app._capture_previous_active_model_version(cli_symbol, cli_timeframe)
            try:
                summary = app.train_model_stack_from_manifest(
                    manifest_path=args.manifest_path,
                )
            except BaseException as exc:
                interrupted = isinstance(exc, (InterruptedError, KeyboardInterrupt))
                failure_summary: dict[str, object] = {
                    "status": "interrupted" if interrupted else "error",
                    "message": str(exc) or ("interrupted" if interrupted else "error"),
                    "source_manifest_path": str(Path(args.manifest_path).resolve()),
                    "promotion_status": "not_promoted",
                }
                app._restore_previous_active_model_version(
                    previous_active_version_status_path,
                    failure_summary,
                    None,
                    reason="cli_train_stack_interrupted" if interrupted else "cli_train_stack_error",
                    message=(
                        "CLI train-stack was interrupted; restored previous trained model version."
                        if interrupted
                        else "CLI train-stack failed; restored previous trained model version."
                    ),
                )
                print(json_dumps_pretty(failure_summary))
                raise
            if str(summary.get("status", "") or "").strip().lower() != "trained":
                summary["promotion_status"] = "not_promoted"
                app._restore_previous_active_model_version(
                    previous_active_version_status_path,
                    summary,
                    None,
                    reason="cli_train_stack_not_promoted",
                    message="CLI train-stack candidate was not promoted; restored previous trained model version.",
                )
            print(json_dumps_pretty(summary))
        elif args.mode == "recover-training":
            summary = app.recover_interrupted_training(checkpoint_path=args.manifest_path or None)
            print(json_dumps_pretty(summary))
        elif args.mode == "backtest":
            app.run_backtest(
                config.symbols,
                config.timeframe,
                config.history_bars,
                start_date=config.backtest_start_date,
                end_date=config.backtest_end_date,
                initial_deposit=config.backtest_initial_deposit,
                lot_mode=config.backtest_lot_mode,
                fixed_lot=config.backtest_fixed_lot,
                entry_confidence_threshold=args.entry_confidence_threshold,
                expected_model_id=args.expected_model_id,
            )
        elif args.mode == "mt5-backtest":
            for symbol in config.symbols:
                app.run_mt5_backtest(
                    symbol,
                    config.timeframe,
                    config.history_bars,
                    start_date=config.backtest_start_date,
                    end_date=config.backtest_end_date,
                    initial_deposit=config.backtest_initial_deposit,
                    lot_mode=config.backtest_lot_mode,
                    fixed_lot=config.backtest_fixed_lot,
                    visual=False,
                    shutdown_terminal=True,
                    entry_confidence_threshold=args.entry_confidence_threshold,
                    expected_model_id=args.expected_model_id,
                )
        elif args.mode == "live":
            app.run_live(config.symbols, config.timeframe, config.history_bars, config.refresh_seconds, config.dry_run)
        elif args.mode == "news-ingest":
            summary = app.refresh_news_feed(config.symbols, force=True)
            print(json_dumps_pretty(summary))
        elif args.mode == "cli":
            symbols = app.cli.choose_symbols(app.get_available_symbols(), config.symbols)
            timeframe = app.cli.choose_timeframe(config.timeframe)
            mode = app.cli.choose_mode()
            if mode == "live":
                app.run_live(symbols, timeframe, config.history_bars, config.refresh_seconds, config.dry_run)
            else:
                app.run_backtest(
                    symbols,
                    timeframe,
                    config.history_bars,
                    start_date=config.backtest_start_date,
                    end_date=config.backtest_end_date,
                    initial_deposit=config.backtest_initial_deposit,
                    lot_mode=config.backtest_lot_mode,
                    fixed_lot=config.backtest_fixed_lot,
                    entry_confidence_threshold=args.entry_confidence_threshold,
                )
        else:
            app.interactive()
    except MT5ConnectorError as exc:
        print(f"MT5 error: {exc}")
        return 1
    except Exception as exc:
        logging.getLogger("main").exception("Unhandled application error")
        print(f"Application error: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
