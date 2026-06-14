from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from config import FeatureSelectionConfig, GannResearchConfig, LayerToggleConfig
from features.builders import FeatureBuilderSpec, get_default_feature_builders
from features.cowan import COWAN_FEATURE_COLUMNS
from features.gann import GannEngine
from features.orderflow_tick_ai import ORDER_FLOW_FEATURE_COLUMNS, build_orderflow_bar_proxy_features
from quantum.patterns import add_chart_pattern_proxy_features, add_hawkes_proxy_features, add_market_graph_proxy_features
from regime import RegimeDetector
from strategies import compute_indicators, mean_reversion_signals, momentum_signals


LEGACY_FEATURE_COLUMNS = [
    "return_1",
    "return_3",
    "log_return",
    "ema_diff",
    "atr",
    "rsi",
    "zscore_50",
    "volatility_20",
    "range_position",
    "trend_strength",
    "fracdiff_close",
    "primary_signal",
    "signal_strength",
    "regime_score",
    "regime_code",
]


def available_feature_builders() -> list[FeatureBuilderSpec]:
    return get_default_feature_builders()


def available_feature_groups() -> list[dict[str, object]]:
    groups: list[dict[str, object]] = []
    for spec in available_feature_builders():
        groups.append(
            {
                "key": spec.key,
                "title": spec.title,
                "description": spec.description,
                "columns": list(spec.columns),
            }
        )
    return groups


def all_modular_feature_columns() -> list[str]:
    columns: list[str] = []
    seen: set[str] = set()
    for spec in available_feature_builders():
        for column in spec.columns:
            if column in seen:
                continue
            seen.add(column)
            columns.append(column)
    return columns


MODULAR_FEATURE_COLUMNS = all_modular_feature_columns()

QUANTUM_PATTERN_FEATURE_COLUMNS = [
    "hawkes_event_intensity",
    "hawkes_next_event_probability",
    "hawkes_direction",
    "market_graph_centrality",
    "market_graph_signal",
    "market_graph_correlation_pressure",
    "chart_pattern_range_position",
    "chart_pattern_compression_score",
    "chart_pattern_breakout_bias",
]


@dataclass(slots=True)
class FeaturePipelineArtifacts:
    frame: pd.DataFrame
    metadata: dict[str, str]


def modular_feature_count() -> int:
    return len(MODULAR_FEATURE_COLUMNS)


class FeaturePipeline:
    def __init__(
        self,
        layer_toggles: LayerToggleConfig | None = None,
        feature_selection: FeatureSelectionConfig | None = None,
        gann_config: GannResearchConfig | None = None,
    ) -> None:
        self.layer_toggles = layer_toggles or LayerToggleConfig()
        self.feature_selection = feature_selection or FeatureSelectionConfig()
        self.gann_config = gann_config or GannResearchConfig()
        self.regime_detector = RegimeDetector()
        self.builder_specs = available_feature_builders()
        self.gann_engine = GannEngine(self.gann_config)

    def _builder_enabled_by_layers(self, spec: FeatureBuilderSpec) -> bool:
        key = spec.key
        if key in {"gann_cycles_advanced_stack", "cowan_school_factor_stack"}:
            return bool(getattr(self.layer_toggles, "enable_gann_layer", False))
        if key == "microstructure_advanced_stack":
            return bool(getattr(self.layer_toggles, "enable_orderflow_tick_ai_layer", False))
        if key == "ai_scalper_edge_stack":
            return bool(getattr(self.layer_toggles, "enable_ai_scalper_layer", False))
        if key == "alternative_data_context_stack":
            return bool(getattr(self.layer_toggles, "enable_sentiment_service", False))
        if key == "anomaly_inefficiency_stack":
            return bool(
                getattr(self.layer_toggles, "enable_unsupervised_regime_service", False)
                or getattr(self.layer_toggles, "enable_regime_ml", False)
            )
        return True

    @property
    def enabled_builder_specs(self) -> list[FeatureBuilderSpec]:
        disabled = set(self.feature_selection.disabled_groups)
        enabled = [
            spec
            for spec in self.builder_specs
            if spec.key not in disabled
            and not (
                # Backward compatibility: older feature contracts predate the
                # Cowan pack and used gann_cycles_advanced_stack as the single
                # switch for advanced Gann-school geometry.
                spec.key == "cowan_school_factor_stack"
                and "gann_cycles_advanced_stack" in disabled
            )
            and self._builder_enabled_by_layers(spec)
        ]
        return enabled or [spec for spec in self.builder_specs if spec.key == "core_market_state"]

    @property
    def active_feature_columns(self) -> list[str]:
        if not self.layer_toggles.enable_feature_pipeline:
            return LEGACY_FEATURE_COLUMNS

        disabled_features = set(self.feature_selection.disabled_features)
        columns: list[str] = []
        seen: set[str] = set()
        for spec in self.enabled_builder_specs:
            for column in spec.columns:
                if column in disabled_features or column in seen:
                    continue
                seen.add(column)
                columns.append(column)
        if getattr(self.layer_toggles, "enable_gann_layer", False):
            for column in self.gann_engine.expected_feature_columns():
                if column in disabled_features or column in seen:
                    continue
                seen.add(column)
                columns.append(column)
        if getattr(self.layer_toggles, "enable_orderflow_tick_ai_layer", False):
            for column in ORDER_FLOW_FEATURE_COLUMNS:
                if column in disabled_features or column in seen:
                    continue
                seen.add(column)
                columns.append(column)
        if getattr(self.layer_toggles, "enable_ensemble_layer", False):
            for column in QUANTUM_PATTERN_FEATURE_COLUMNS:
                if column in disabled_features or column in seen:
                    continue
                seen.add(column)
                columns.append(column)
        return columns or all_modular_feature_columns()

    def build(self, df: pd.DataFrame) -> FeaturePipelineArtifacts:
        frame = compute_indicators(df.copy())
        for builder in self.enabled_builder_specs:
            frame = builder.apply(frame)
        if getattr(self.layer_toggles, "enable_orderflow_tick_ai_layer", False):
            frame = build_orderflow_bar_proxy_features(frame)
        if getattr(self.layer_toggles, "enable_ensemble_layer", False):
            frame = add_hawkes_proxy_features(frame)
            frame = add_market_graph_proxy_features(frame)
            frame = add_chart_pattern_proxy_features(frame)

        frame = momentum_signals(frame)
        frame = mean_reversion_signals(frame)
        frame = self.regime_detector.detect(frame)

        regime_map = {
            "neutral": 0,
            "trend": 1,
            "mean_reversion": -1,
            "high_volatility": 2,
            "volatility_expansion": 2,
            "accumulation": 3,
            "manipulation": -2,
            "news_regime": 4,
        }
        frame["regime_code"] = frame["market_regime"].map(regime_map).fillna(0)

        trend_mask = frame["market_regime"] == "trend"
        mean_reversion_mask = frame["market_regime"] == "mean_reversion"
        high_vol_mask = frame["market_regime"].isin(["high_volatility", "volatility_expansion", "manipulation", "news_regime"])

        frame["strategy_name"] = np.select(
            [trend_mask, mean_reversion_mask, high_vol_mask],
            ["momentum", "mean_reversion", "risk_off"],
            default="blended",
        )
        frame["primary_signal"] = np.select(
            [trend_mask, mean_reversion_mask, high_vol_mask],
            [frame["momentum_signal"], frame["mean_reversion_signal"], 0],
            default=np.where(
                frame["momentum_score"].abs() >= frame["mean_reversion_score"].abs(),
                frame["momentum_signal"],
                frame["mean_reversion_signal"],
            ),
        )
        frame["signal_strength"] = np.select(
            [trend_mask, mean_reversion_mask],
            [frame["momentum_score"], frame["mean_reversion_score"]],
            default=(frame["momentum_score"] + frame["mean_reversion_score"]) / 2.0,
        )
        frame["signal_strength"] = frame["signal_strength"].fillna(0.0).clip(-1.0, 1.0)
        # The modular builders add many columns; compact once before downstream model inference.
        frame = frame.copy()

        gann_result = (
            self.gann_engine.build_feature_frame(frame, mode_override="stacked")
            if getattr(self.layer_toggles, "enable_gann_layer", False)
            else None
        )
        if gann_result is not None and gann_result.enabled and isinstance(gann_result.frame, pd.DataFrame) and not gann_result.frame.empty:
            new_gann_columns = [column for column in gann_result.frame.columns if column not in frame.columns]
            if new_gann_columns:
                frame = frame.join(gann_result.frame.loc[:, new_gann_columns], how="left").copy()

        metadata = {
            "pipeline_mode": "modular" if self.layer_toggles.enable_feature_pipeline else "legacy",
            "feature_count": str(len(self.active_feature_columns)),
            "enabled_groups": ",".join(spec.key for spec in self.enabled_builder_specs),
            "legacy_compatible": str(self.layer_toggles.use_legacy_signal_pipeline),
            "gann_enabled": str(bool(gann_result and gann_result.enabled)),
            "gann_mode": str(gann_result.mode if gann_result is not None else "off"),
            "gann_feature_count": str(gann_result.metadata.get("feature_count", 0) if gann_result is not None else 0),
            "gann_modules": ",".join(gann_result.modules if gann_result is not None else []),
            "cowan_enabled": str(bool(getattr(self.layer_toggles, "enable_gann_layer", False)) and "cowan_school_factor_stack" in {spec.key for spec in self.enabled_builder_specs}),
            "cowan_feature_count": str(len(COWAN_FEATURE_COLUMNS) if bool(getattr(self.layer_toggles, "enable_gann_layer", False)) else 0),
            "orderflow_tick_ai": str(getattr(self.layer_toggles, "enable_orderflow_tick_ai_layer", False)),
            "orderflow_feature_count": str(len(ORDER_FLOW_FEATURE_COLUMNS) if getattr(self.layer_toggles, "enable_orderflow_tick_ai_layer", False) else 0),
            "quantum_pattern_detectors": str(getattr(self.layer_toggles, "enable_ensemble_layer", False)),
            "quantum_pattern_feature_count": str(len(QUANTUM_PATTERN_FEATURE_COLUMNS) if getattr(self.layer_toggles, "enable_ensemble_layer", False) else 0),
        }
        return FeaturePipelineArtifacts(frame=frame, metadata=metadata)
