from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from data_lake import MarketDataSnapshot


class DatasetManifestOrchestrator:
    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def persist_dataset_manifest(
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
        config_snapshot = self.safe_config_snapshot()
        model_status_snapshot: dict[str, object] = {}
        try:
            model_status_snapshot = self._compact_model_status_snapshot(
                self.get_symbol_model_status(symbol, timeframe, self.config.stack_family)
            )
            if "backtest" in manifest_type and model_status_snapshot and not model_status_snapshot.get("activated_from_version"):
                status_file = str(model_status_snapshot.get("status_file", "") or "").strip()
                summary_status = str(model_status_snapshot.get("summary_status", "") or "").strip().lower()
                if status_file and Path(status_file).exists() and summary_status not in {"", "missing", "corrupt", "error"}:
                    version_status_path = self._snapshot_model_stack_version(
                        symbol=symbol,
                        timeframe=timeframe,
                        stack_family=self.config.stack_family,
                        status_path=status_file,
                    )
                    model_status_snapshot["activated_from_version"] = str(version_status_path.resolve())
                    model_status_snapshot["backtest_model_version_status_file"] = str(version_status_path.resolve())
        except Exception as exc:
            self.logger.warning("Could not attach model status snapshot to manifest: %s", exc)

        enriched_parameters = dict(parameters or {})
        enriched_parameters.setdefault("selected_stack_scenario", str(getattr(self.config, "selected_stack_scenario", "") or ""))
        enriched_parameters.setdefault("selected_layer_preset", str(getattr(self.config, "selected_layer_preset", "") or ""))
        enriched_parameters.setdefault("sequence_backend", str(getattr(self.config, "sequence_backend", "") or ""))
        enriched_parameters.setdefault("stack_family", str(getattr(self.config, "stack_family", "") or "current"))
        enriched_parameters.setdefault("next_gen_router_mode", str(getattr(self.config, "next_gen_router_mode", "") or ""))
        enriched_parameters.setdefault("next_gen_foundation_mode", str(getattr(self.config, "next_gen_foundation_mode", "") or ""))
        enriched_parameters.setdefault("experimental_foundation_runtime", str(getattr(self.config, "experimental_foundation_runtime", "") or ""))
        enriched_parameters.setdefault("layer_toggles", asdict(self.config.layer_toggles))
        enriched_parameters.setdefault(
            "feature_selection",
            {
                "disabled_groups": list(self.config.feature_selection.disabled_groups),
                "disabled_features": list(self.config.feature_selection.disabled_features),
            },
        )
        enriched_parameters.setdefault("config_snapshot", config_snapshot)

        enriched_notes = dict(notes or {})
        enriched_notes.setdefault("selected_scenario", str(getattr(self.config, "selected_stack_scenario", "") or ""))
        enriched_notes.setdefault("selected_preset", str(getattr(self.config, "selected_layer_preset", "") or ""))
        enriched_notes.setdefault("stack_family", str(getattr(self.config, "stack_family", "") or "current"))
        enriched_notes.setdefault("config_snapshot", config_snapshot)
        if model_status_snapshot:
            enriched_notes.setdefault("model_status_snapshot", model_status_snapshot)

        manifest = self.dataset_manifest_store.build_manifest(
            manifest_type=manifest_type,
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date or "",
            end_date=end_date or "",
            bars=bars,
            snapshots=snapshots or [],
            active_layers=list(self.config.layer_toggles.active_layers()),
            feature_selection={
                "disabled_groups": list(self.config.feature_selection.disabled_groups),
                "disabled_features": list(self.config.feature_selection.disabled_features),
            },
            parameters=enriched_parameters,
            artifacts=artifacts or {},
            notes=enriched_notes,
        )
        manifest_path = self.dataset_manifest_store.save(manifest)
        self.logger.info("Saved dataset manifest %s", manifest_path)
        return manifest_path

    def safe_config_snapshot(self) -> dict[str, object]:
        def scrub(value: object, key_name: str = "") -> object:
            lowered_key = key_name.lower()
            if any(secret in lowered_key for secret in ("password", "token", "secret", "api_key", "private_key")):
                return "***"
            if isinstance(value, dict):
                return {str(key): scrub(item, str(key)) for key, item in value.items()}
            if isinstance(value, (list, tuple)):
                return [scrub(item, key_name) for item in value]
            if isinstance(value, Path):
                return str(value)
            return value

        try:
            snapshot = asdict(self.config)
        except Exception:
            snapshot = dict(getattr(self.config, "__dict__", {}) or {})
        return scrub(snapshot) if isinstance(snapshot, dict) else {}
