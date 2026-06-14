from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class QuantumFeatureBlock:
    key: str
    title: str
    target_count: int
    group_keys: tuple[str, ...]
    required_layers: tuple[str, ...] = ()


QUANTUM_FEATURE_BLOCKS: tuple[QuantumFeatureBlock, ...] = (
    QuantumFeatureBlock(
        key="classical",
        title="Classical technical analysis",
        target_count=72,
        group_keys=("core_market_state", "return_stack", "ema_trend_stack", "sma_context", "volatility_atr_stack", "oscillator_stack", "range_breakout_stack", "candle_volume_stack"),
        required_layers=("feature_pipeline",),
    ),
    QuantumFeatureBlock(
        key="microstructure",
        title="Microstructure and order-flow proxy",
        target_count=48,
        group_keys=("microstructure_advanced_stack",),
        required_layers=("orderflow_tick_ai_layer",),
    ),
    QuantumFeatureBlock(
        key="gann",
        title="Gann geometry and cycles",
        target_count=96,
        group_keys=("gann_cycles_advanced_stack",),
        required_layers=("gann_layer",),
    ),
    QuantumFeatureBlock(
        key="cowan",
        title="Bradley Cowan school factors",
        target_count=108,
        group_keys=("cowan_school_factor_stack",),
        required_layers=("gann_layer",),
    ),
    QuantumFeatureBlock(
        key="modern",
        title="Nonlinear dynamics and regime context",
        target_count=108,
        group_keys=("anomaly_inefficiency_stack", "regime_context_stack", "money_flow_stack"),
        required_layers=("unsupervised_regime_service", "regime_ml"),
    ),
    QuantumFeatureBlock(
        key="geometric",
        title="Geometric pattern context",
        target_count=72,
        group_keys=("geometric_pattern_stack", "price_action_geometry_stack"),
        required_layers=("feature_pipeline",),
    ),
)


def _stable_hash(payload: dict[str, Any]) -> str:
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def institutional_profile_enabled(config: object, *, stack_family: str | None = None) -> bool:
    family = str(stack_family or getattr(config, "stack_family", "") or "").strip().lower()
    preset = str(getattr(config, "training_quality_preset", "") or "").strip().lower().replace("-", "_")
    mode = str(getattr(config, "training_quality_mode", "") or "").strip().lower().replace("-", "_")
    scenario = str(getattr(config, "selected_stack_scenario", "") or "").strip().lower().replace("-", "_")
    layer_preset = str(getattr(config, "selected_layer_preset", "") or "").strip().lower().replace("-", "_")
    explicit = bool(getattr(config, "quantum_institutional_profile_enabled", True))
    full_quality = preset == "full_quality" or mode == "full_quality"
    institutional_requested = "institutional" in scenario or "institutional" in layer_preset or "institutional" in mode
    return explicit and full_quality and (
        family == "mamba2_ssd_lab"
        or (family == "mamba3_lab" and institutional_requested)
    )


def build_institutional_feature_contract(
    *,
    feature_columns: list[str],
    active_layers: list[str],
    disabled_groups: list[str] | None = None,
    feature_selection: object | None = None,
    config: object | None = None,
    stack_family: str = "",
) -> dict[str, Any]:
    disabled = set(disabled_groups or [])
    if feature_selection is not None:
        disabled.update(str(item) for item in list(getattr(feature_selection, "disabled_groups", []) or []))
    active = set(active_layers)
    columns = [str(column) for column in feature_columns]
    column_set = set(columns)
    blocks: list[dict[str, Any]] = []
    missing_blocks: list[str] = []
    warnings: list[str] = []
    for block in QUANTUM_FEATURE_BLOCKS:
        disabled_group_hits = [group for group in block.group_keys if group in disabled]
        layer_hits = [layer for layer in block.required_layers if layer in active]
        prefix_hits = [column for column in columns if column.startswith(f"{block.key}_") or f"{block.key}_" in column]
        group_hint_hits = [
            column
            for column in columns
            if any(group.replace("_stack", "").replace("_advanced", "").split("_")[0] in column for group in block.group_keys)
        ]
        present = bool(prefix_hits or group_hint_hits or layer_hits) and not disabled_group_hits
        if not present:
            missing_blocks.append(block.key)
        if present and len(prefix_hits) + len(group_hint_hits) < max(3, block.target_count // 8):
            warnings.append(f"thin_block:{block.key}")
        blocks.append(
            {
                **asdict(block),
                "present": present,
                "disabled_group_hits": disabled_group_hits,
                "active_required_layers": layer_hits,
                "observed_feature_hints": len(set(prefix_hits + group_hint_hits)),
            }
        )
    profile_payload = {
        "schema": "quantum_institutional_v1",
        "stack_family": stack_family,
        "blocks": blocks,
        "active_layers": sorted(active),
        "feature_count": len(columns),
        "disabled_groups": sorted(disabled),
        "required_total_target_count": sum(block.target_count for block in QUANTUM_FEATURE_BLOCKS),
        "mamba2": {
            "d_model": int(getattr(config, "wsl_mamba2_training_d_model", 0) or 0) if config is not None else 0,
            "max_windows": int(getattr(config, "wsl_mamba2_training_max_windows", 0) or 0) if config is not None else 0,
            "max_rows": int(getattr(config, "wsl_mamba2_full_training_max_rows", 0) or 0) if config is not None else 0,
            "full_training": bool(getattr(config, "wsl_mamba2_full_training_enabled", False)) if config is not None else False,
        },
    }
    return {
        **profile_payload,
        "profile_hash": _stable_hash(profile_payload),
        "missing_blocks": missing_blocks,
        "warnings": warnings,
        "status": "passed" if not missing_blocks else "warning",
    }


def apply_institutional_training_profile(config: object, changes: list[str] | None = None) -> dict[str, Any]:
    """Apply the practical institutional profile to an existing training config.

    This function mutates only the supplied config object. It does not write files,
    start processes, or touch live runtime state.
    """

    changes_out = changes if changes is not None else []
    family = str(getattr(config, "stack_family", "") or "").strip().lower()

    def set_attr(name: str, value: object) -> None:
        if hasattr(config, name) and getattr(config, name) != value:
            setattr(config, name, value)
            changes_out.append(f"{name}={value}")

    set_attr("sequence_backend", "multi_arch_stack")
    set_attr("sequence_length", max(int(getattr(config, "sequence_length", 0) or 0), 192))
    set_attr("sequence_hidden_size", max(int(getattr(config, "sequence_hidden_size", 0) or 0), 96))
    set_attr("sequence_epochs", max(int(getattr(config, "sequence_epochs", 0) or 0), 36))
    set_attr("sequence_train_max_samples", max(int(getattr(config, "sequence_train_max_samples", 0) or 0), 120000))
    set_attr("sequence_min_samples", max(int(getattr(config, "sequence_min_samples", 0) or 0), 1000))
    set_attr("next_gen_router_mode", "volatility_balance")
    # Use the stronger Chronos-2 (456M) rather than chronos-bolt-tiny (34M) in the
    # institutional foundation blend: timesfm + chronos2 + moirai.
    set_attr("next_gen_foundation_mode", "timesfm_chronos2_moirai")
    set_attr("next_gen_use_foundation_features", True)
    set_attr("next_gen_use_strict_risk_layer", True)
    if family == "mamba3_lab":
        set_attr("experimental_foundation_runtime", "mamba3_ssm_linux")
        set_attr("wsl_mamba2_bridge_enabled", False)
        set_attr("wsl_mamba2_bridge_auto_start", False)
        set_attr("wsl_mamba2_train_sidecar", False)
        set_attr("linux_mamba3_bridge_enabled", True)
        set_attr("linux_mamba3_bridge_auto_start", True)
        set_attr("linux_mamba3_train_sidecar", True)
        set_attr("linux_mamba3_training_epochs", max(int(getattr(config, "linux_mamba3_training_epochs", 0) or 0), 24))
        set_attr("linux_mamba3_training_d_model", max(int(getattr(config, "linux_mamba3_training_d_model", 0) or 0), 192))
        set_attr("linux_mamba3_training_max_windows", max(int(getattr(config, "linux_mamba3_training_max_windows", 0) or 0), 120000))
        set_attr("linux_mamba3_sidecar_max_rows", max(int(getattr(config, "linux_mamba3_sidecar_max_rows", 0) or 0), 160000))
    else:
        set_attr("experimental_foundation_runtime", "mamba2_ssd_wsl")
        set_attr("wsl_mamba2_bridge_enabled", True)
        set_attr("wsl_mamba2_train_sidecar", True)
        set_attr("wsl_mamba2_full_training_enabled", True)
        set_attr("wsl_mamba2_training_epochs", max(int(getattr(config, "wsl_mamba2_training_epochs", 0) or 0), 32))
        set_attr("wsl_mamba2_training_d_model", max(int(getattr(config, "wsl_mamba2_training_d_model", 0) or 0), 192))
        set_attr("wsl_mamba2_training_max_windows", max(int(getattr(config, "wsl_mamba2_training_max_windows", 0) or 0), 120000))
        set_attr("wsl_mamba2_full_training_max_rows", max(int(getattr(config, "wsl_mamba2_full_training_max_rows", 0) or 0), 160000))
        set_attr("wsl_mamba2_sidecar_max_rows", max(int(getattr(config, "wsl_mamba2_sidecar_max_rows", 0) or 0), 160000))
    set_attr("portfolio_risk_overlay_enabled", True)
    set_attr("bayesian_meta_learner_enabled", True)
    set_attr("pattern_detector_hawkes_enabled", True)
    set_attr("pattern_detector_gnn_enabled", True)
    set_attr("pattern_detector_vit_enabled", False)

    architectures = ["slstm", "tcn", "patchtst", "tft", "orderflow_cnn_transformer", "gru", "mamba", "timesnet"]
    if list(getattr(config, "sequence_architectures", []) or []) != architectures:
        config.sequence_architectures = architectures
        changes_out.append("sequence_architectures=" + ",".join(architectures))
    foundation_sources = ["timesfm", "chronos2", "moirai"]
    if list(getattr(config, "next_gen_foundation_sources", []) or []) != foundation_sources:
        config.next_gen_foundation_sources = foundation_sources
        changes_out.append("foundation_sources=timesfm,chronos2,moirai")
    if list(getattr(config, "sequence_timeframes", []) or []) != ["M15", "M30", "H1", "H4", "D1"]:
        config.sequence_timeframes = ["M15", "M30", "H1", "H4", "D1"]
        changes_out.append("sequence_timeframes=M15,M30,H1,H4,D1")

    toggles = getattr(config, "layer_toggles", None)
    if toggles is not None:
        for name, value in (
            ("enable_feature_pipeline", True),
            ("enable_gann_layer", True),
            ("enable_triple_barrier_labeling", True),
            ("enable_meta_labeling", True),
            ("enable_sample_weighting", True),
            ("enable_model_registry", True),
            ("enable_sequence_models", True),
            ("enable_xlstm_layer", True),
            ("enable_tcn_layer", True),
            ("enable_patchtst_layer", True),
            ("enable_tft_layer", True),
            ("enable_timesnet_layer", True),
            ("enable_orderflow_tick_ai_layer", True),
            ("enable_gru_layer", True),
            ("enable_mamba_layer", True),
            ("enable_xgboost_stacker", True),
            ("enable_regime_ml", True),
            ("enable_unsupervised_regime_service", True),
            ("enable_rl_risk_service", True),
            ("enable_portfolio_optimization_layer", True),
            ("enable_ensemble_layer", True),
            ("enable_finrl_layer", True),
        ):
            if hasattr(toggles, name) and getattr(toggles, name) != value:
                setattr(toggles, name, value)
                changes_out.append(f"layer_toggles.{name}={value}")

    gann = getattr(config, "gann", None)
    if gann is not None:
        for name, value in (
            ("enabled", True),
            ("mode", "stacked"),
            ("apply_in_training", True),
            ("apply_in_backtest", True),
            ("apply_in_live", False),
        ):
            if hasattr(gann, name) and getattr(gann, name) != value:
                setattr(gann, name, value)
                changes_out.append(f"gann.{name}={value}")
        if hasattr(gann, "modules") and list(getattr(gann, "modules", []) or []) != ["time_price", "geometry", "cycles", "events"]:
            gann.modules = ["time_price", "geometry", "cycles", "events"]
            changes_out.append("gann.modules=time_price,geometry,cycles,events")

    feature_selection = getattr(config, "feature_selection", None)
    if feature_selection is not None and hasattr(feature_selection, "disabled_groups"):
        disabled = [str(group) for group in list(getattr(feature_selection, "disabled_groups", []) or [])]
        required_groups = {group for block in QUANTUM_FEATURE_BLOCKS for group in block.group_keys}
        new_disabled = [group for group in disabled if group not in required_groups]
        if new_disabled != disabled:
            feature_selection.disabled_groups = new_disabled
            changes_out.append("feature_selection.disabled_groups=quantum_required_enabled")

    return {
        "profile": "quantum_institutional_v1",
        "changes": list(changes_out),
        "feature_blocks": [asdict(block) for block in QUANTUM_FEATURE_BLOCKS],
    }
