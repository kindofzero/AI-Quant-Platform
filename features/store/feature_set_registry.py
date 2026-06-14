from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import FeatureSelectionConfig, LayerToggleConfig
from data_lake import LocalDataLake


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class FeatureSetVersion:
    version_id: str
    symbol: str
    timeframe: str
    created_at: str
    pipeline_mode: str
    feature_count: int
    feature_columns: list[str] = field(default_factory=list)
    active_layers: list[str] = field(default_factory=list)
    disabled_groups: list[str] = field(default_factory=list)
    disabled_features: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class FeatureSetRegistry:
    def __init__(self, project_root: Path, data_lake: LocalDataLake | None = None) -> None:
        self.project_root = Path(project_root)
        self.version_root = self.project_root / "features" / "store" / "versions"
        self.version_root.mkdir(parents=True, exist_ok=True)
        self.data_lake = data_lake

    def _signature_payload(
        self,
        *,
        symbol: str,
        timeframe: str,
        pipeline_mode: str,
        feature_columns: list[str],
        layer_toggles: LayerToggleConfig,
        feature_selection: FeatureSelectionConfig,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "symbol": symbol,
            "timeframe": timeframe.upper(),
            "pipeline_mode": pipeline_mode,
            "feature_columns": list(feature_columns),
            "active_layers": list(layer_toggles.active_layers()),
            "disabled_groups": list(feature_selection.disabled_groups),
            "disabled_features": list(feature_selection.disabled_features),
            "metadata": metadata or {},
        }

    def register(
        self,
        *,
        symbol: str,
        timeframe: str,
        pipeline_mode: str,
        feature_columns: list[str],
        layer_toggles: LayerToggleConfig,
        feature_selection: FeatureSelectionConfig,
        metadata: dict[str, Any] | None = None,
    ) -> tuple[FeatureSetVersion, Path]:
        payload = self._signature_payload(
            symbol=symbol,
            timeframe=timeframe,
            pipeline_mode=pipeline_mode,
            feature_columns=feature_columns,
            layer_toggles=layer_toggles,
            feature_selection=feature_selection,
            metadata=metadata,
        )
        version_hash = hashlib.sha1(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:12]
        version_id = f"fs_{version_hash}"
        record = FeatureSetVersion(
            version_id=version_id,
            symbol=symbol,
            timeframe=timeframe.upper(),
            created_at=_utc_now(),
            pipeline_mode=pipeline_mode,
            feature_count=len(feature_columns),
            feature_columns=list(feature_columns),
            active_layers=list(layer_toggles.active_layers()),
            disabled_groups=list(feature_selection.disabled_groups),
            disabled_features=list(feature_selection.disabled_features),
            metadata=metadata or {},
        )
        target = self.version_root / f"{version_id}.json"
        target.write_text(json.dumps(record.to_dict(), indent=2), encoding="utf-8")
        if self.data_lake is not None:
            self.data_lake.register_feature_set_version(
                version_id=version_id,
                symbol=symbol,
                timeframe=timeframe,
                manifest_path=str(target.resolve()),
                feature_columns=feature_columns,
                metadata={
                    "pipeline_mode": pipeline_mode,
                    "active_layers": record.active_layers,
                    "disabled_groups": record.disabled_groups,
                    "disabled_features": record.disabled_features,
                    **record.metadata,
                },
            )
        return record, target
