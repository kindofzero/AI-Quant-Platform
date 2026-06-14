from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from config import AppConfig
from config import GannResearchConfig
from features.gann.cycles import build_cycle_features
from features.gann.cycles import CYCLE_FEATURE_COLUMNS
from features.gann.events import build_event_features
from features.gann.events import EVENT_FEATURE_COLUMNS
from features.gann.geometry import build_geometry_features
from features.gann.geometry import GEOMETRY_FEATURE_COLUMNS
from features.gann.standalone_signal import GannStandaloneSignal
from features.gann.time_price import build_time_price_features
from features.gann.time_price import TIME_PRICE_FEATURE_COLUMNS


@dataclass(slots=True)
class GannFeatureResult:
    enabled: bool
    mode: str
    modules: list[str] = field(default_factory=list)
    frame: pd.DataFrame = field(default_factory=pd.DataFrame)
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(slots=True)
class GannStandaloneSignalResult:
    enabled: bool
    mode: str
    modules: list[str] = field(default_factory=list)
    payload: dict[str, object] = field(default_factory=dict)


class GannEngine:
    def __init__(self, config: AppConfig | GannResearchConfig) -> None:
        self.config = config

    def _module_builders(self) -> dict[str, object]:
        return {
            "time_price": build_time_price_features,
            "geometry": build_geometry_features,
            "cycles": build_cycle_features,
            "events": build_event_features,
        }

    def _gann_config(self) -> GannResearchConfig:
        return self.config.gann if isinstance(self.config, AppConfig) else self.config

    def _is_enabled(self, *, mode_override: str | None = None) -> bool:
        cfg = self._gann_config()
        mode = (mode_override or cfg.normalized_mode()).strip().lower()
        return bool(cfg.enabled) and mode != "off"

    def _resolved_mode(self) -> str:
        cfg = self._gann_config()
        return cfg.normalized_mode()

    def _resolved_modules(self) -> list[str]:
        cfg = self._gann_config()
        return cfg.normalized_modules()

    def expected_feature_columns(self, *, mode_override: str | None = None) -> list[str]:
        cfg = self._gann_config()
        mode = (mode_override or cfg.normalized_mode()).strip().lower()
        if not self._is_enabled(mode_override=mode_override) or mode != "stacked":
            return []
        mapping = {
            "time_price": TIME_PRICE_FEATURE_COLUMNS,
            "geometry": GEOMETRY_FEATURE_COLUMNS,
            "cycles": CYCLE_FEATURE_COLUMNS,
            "events": EVENT_FEATURE_COLUMNS,
        }
        columns: list[str] = []
        seen: set[str] = set()
        for module_name in self._resolved_modules():
            for column in mapping.get(module_name, []):
                if column in seen:
                    continue
                seen.add(column)
                columns.append(column)
        return columns

    def build_feature_frame(
        self,
        frame: pd.DataFrame,
        *,
        mode_override: str | None = None,
    ) -> GannFeatureResult:
        cfg = self._gann_config()
        mode = (mode_override or cfg.normalized_mode()).strip().lower()
        if not self._is_enabled(mode_override=mode_override):
            return GannFeatureResult(
                enabled=False,
                mode="off",
                modules=[],
                frame=pd.DataFrame(index=frame.index),
                metadata={"reason": "gann_disabled"},
            )
        if mode not in {"stacked", "standalone"}:
            return GannFeatureResult(
                enabled=False,
                mode=mode,
                modules=[],
                frame=pd.DataFrame(index=frame.index),
                metadata={"reason": "gann_mode_off"},
            )

        active_modules = self._resolved_modules()
        features = pd.DataFrame(index=frame.index)
        for module_name in active_modules:
            builder = self._module_builders().get(module_name)
            if builder is None:
                continue
            module_frame = builder(frame, prefix=cfg.feature_prefix)
            if isinstance(module_frame, pd.DataFrame) and not module_frame.empty:
                features = features.join(module_frame, how="left")

        return GannFeatureResult(
            enabled=True,
            mode=mode,
            modules=active_modules,
            frame=features,
            metadata={
                "mode": mode,
                "module_count": len(active_modules),
                "feature_count": int(features.shape[1]) if not features.empty else 0,
                "weight": float(cfg.weight),
                "feature_prefix": cfg.feature_prefix,
            },
        )

    def build_standalone_signal(self, frame: pd.DataFrame) -> GannStandaloneSignalResult:
        cfg = self._gann_config()
        feature_result = self.build_feature_frame(frame, mode_override="standalone")
        signal = GannStandaloneSignal(
            threshold=float(cfg.standalone_threshold),
            weight=float(cfg.weight),
            require_confluence=bool(cfg.require_confluence),
        )
        payload = signal.generate(feature_result.frame, active_modules=feature_result.modules)
        payload["enabled"] = feature_result.enabled
        payload["mode"] = "standalone"
        return GannStandaloneSignalResult(
            enabled=feature_result.enabled,
            mode="standalone",
            modules=feature_result.modules,
            payload=payload,
        )
