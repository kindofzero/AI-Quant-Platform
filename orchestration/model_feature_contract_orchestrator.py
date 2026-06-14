from __future__ import annotations

from typing import Any

from feature_contract import build_feature_contract, validate_feature_contract
from stack_aliases import MAMBA_STYLE_SETTINGS_KEY, is_mamba_style_family


class ModelFeatureContractOrchestrator:
    """Owns applying saved model feature contracts before inference/backtests."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def _apply_model_feature_contract_for_inference(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
    ) -> dict[str, object]:
        contract = dict(model_status.get("feature_contract", {}) or {})
        if not contract:
            return {"applied": False, "reason": "missing_feature_contract"}
        applied_settings: list[str] = []
        stored_toggles = dict(model_status.get("layer_toggles", {}) or {})
        if stored_toggles:
            for key, value in stored_toggles.items():
                if hasattr(self.config.layer_toggles, key) and getattr(self.config.layer_toggles, key) != value:
                    setattr(self.config.layer_toggles, key, value)
                    applied_settings.append(f"layer_toggles.{key}")
        stored_gann = dict(contract.get("gann", {}) or {})
        if stored_gann:
            for key, value in stored_gann.items():
                if hasattr(self.config.gann, key) and getattr(self.config.gann, key) != value:
                    setattr(self.config.gann, key, value)
                    applied_settings.append(f"gann.{key}")
        family = self._artifact_family(str(model_status.get("stack_family", self.config.stack_family) or self.config.stack_family))
        settings_key = ""
        if family == "next_gen":
            settings_key = "next_gen_settings"
        elif family == "xlstm_chronos_lab":
            settings_key = "xlstm_chronos_lab_settings"
        elif family == "mamba2_ssd_lab":
            settings_key = "mamba2_ssd_lab_settings"
        elif family == "mamba3_lab":
            settings_key = "mamba3_lab_settings"
        elif is_mamba_style_family(family):
            settings_key = MAMBA_STYLE_SETTINGS_KEY
        saved_settings = dict(model_status.get(settings_key, {}) or {}) if settings_key else {}
        if (
            not dict(contract.get("institutional_profile", {}) or {})
            and hasattr(self.config, "quantum_institutional_profile_enabled")
            and bool(getattr(self.config, "quantum_institutional_profile_enabled", False))
        ):
            self.config.quantum_institutional_profile_enabled = False
            applied_settings.append("quantum_institutional_profile_enabled:contract_absent")
        if hasattr(self.config, "stack_family") and str(getattr(self.config, "stack_family", "") or "") != family:
            self.config.stack_family = family
            applied_settings.append("stack_family")
        status_setting_map = {
            "selected_stack_scenario": "selected_stack_scenario",
            "selected_layer_preset": "selected_layer_preset",
        }
        for source_key, config_key in status_setting_map.items():
            if source_key not in model_status or not hasattr(self.config, config_key):
                continue
            value = str(model_status.get(source_key, "") or "").strip()
            if value and str(getattr(self.config, config_key, "") or "") != value:
                setattr(self.config, config_key, value)
                applied_settings.append(config_key)
        runtime_flags = dict(contract.get("runtime_semantic_flags", {}) or {})
        runtime_setting_map = {
            "sequence_backend": "sequence_backend",
            "experimental_foundation_runtime": "experimental_foundation_runtime",
        }
        for source_key, config_key in runtime_setting_map.items():
            if source_key not in runtime_flags or not hasattr(self.config, config_key):
                continue
            value = runtime_flags.get(source_key)
            if getattr(self.config, config_key) != value:
                setattr(self.config, config_key, value)
                applied_settings.append(config_key)
        if "sequence_length" in runtime_flags and hasattr(self.config, "sequence_length"):
            try:
                sequence_length = int(runtime_flags.get("sequence_length") or 0)
            except (TypeError, ValueError):
                sequence_length = 0
            if sequence_length > 0 and int(getattr(self.config, "sequence_length", 0) or 0) != sequence_length:
                self.config.sequence_length = sequence_length
                applied_settings.append("sequence_length")
        sidecar_schema = dict(contract.get("sidecar_schema", {}) or {})
        if sidecar_schema:
            d_model_key = "linux_mamba3_training_d_model" if family == "mamba3_lab" else "wsl_mamba2_training_d_model"
            blend_key = "mamba3_blend_weight" if family == "mamba3_lab" else "wsl_mamba2_blend_weight"
            bridge_key = "linux_mamba3_bridge_distro" if family == "mamba3_lab" else "wsl_mamba2_bridge_distro"
            if "d_model" in sidecar_schema and hasattr(self.config, d_model_key):
                try:
                    d_model = int(sidecar_schema.get("d_model") or 0)
                except (TypeError, ValueError):
                    d_model = 0
                if d_model > 0 and int(getattr(self.config, d_model_key, 0) or 0) != d_model:
                    setattr(self.config, d_model_key, d_model)
                    applied_settings.append(d_model_key)
            if "blend_weight" in sidecar_schema and hasattr(self.config, blend_key):
                try:
                    blend_weight = float(sidecar_schema.get("blend_weight") or 0.0)
                except (TypeError, ValueError):
                    blend_weight = 0.0
                if float(getattr(self.config, blend_key, 0.0) or 0.0) != blend_weight:
                    setattr(self.config, blend_key, blend_weight)
                    applied_settings.append(blend_key)
            if sidecar_schema.get("bridge_distro") and hasattr(self.config, bridge_key):
                bridge_distro = str(sidecar_schema.get("bridge_distro") or "")
                if str(getattr(self.config, bridge_key, "") or "") != bridge_distro:
                    setattr(self.config, bridge_key, bridge_distro)
                    applied_settings.append(bridge_key)
        setting_map = {
            "router_mode": "next_gen_router_mode",
            "foundation_mode": "next_gen_foundation_mode",
            "use_foundation_features": "next_gen_use_foundation_features",
            "use_regime_router": "next_gen_use_regime_router",
            "use_strict_risk_layer": "next_gen_use_strict_risk_layer",
            "regime_ev_filter_enabled": "regime_ev_filter_enabled",
            "regime_ev_min_atr": "regime_ev_min_atr",
            "regime_ev_high_risk_min_atr": "regime_ev_high_risk_min_atr",
            "regime_ev_cost_atr": "regime_ev_cost_atr",
            "enable_school_factor_context": "enable_school_factor_context",
            "school_risk_multiplier_enabled": "school_risk_multiplier_enabled",
            "portfolio_risk_overlay_enabled": "portfolio_risk_overlay_enabled",
            "experimental_foundation_runtime": "experimental_foundation_runtime",
            "wsl_mamba2_bridge_enabled": "wsl_mamba2_bridge_enabled",
            "wsl_mamba2_train_sidecar": "wsl_mamba2_train_sidecar",
            "linux_mamba3_bridge_enabled": "linux_mamba3_bridge_enabled",
            "linux_mamba3_train_sidecar": "linux_mamba3_train_sidecar",
        }
        for source_key, config_key in setting_map.items():
            if source_key not in saved_settings or not hasattr(self.config, config_key):
                continue
            if (
                config_key == "enable_school_factor_context"
                and bool(getattr(self.config, "session_enable_school_factor_context_override", False))
            ):
                continue
            if (
                config_key == "school_risk_multiplier_enabled"
                and bool(getattr(self.config, "session_school_risk_multiplier_override", False))
            ):
                continue
            value = saved_settings.get(source_key)
            if getattr(self.config, config_key) != value:
                setattr(self.config, config_key, value)
                applied_settings.append(config_key)
        legacy_safe_defaults = {
            "regime_ev_filter_enabled": False,
            "enable_school_factor_context": False,
            "school_risk_multiplier_enabled": False,
        }
        for config_key, default_value in legacy_safe_defaults.items():
            if config_key in saved_settings or not hasattr(self.config, config_key):
                continue
            if (
                config_key == "enable_school_factor_context"
                and bool(getattr(self.config, "session_enable_school_factor_context_override", False))
            ):
                continue
            if (
                config_key == "school_risk_multiplier_enabled"
                and bool(getattr(self.config, "session_school_risk_multiplier_override", False))
            ):
                continue
            if getattr(self.config, config_key) != default_value:
                setattr(self.config, config_key, default_value)
                applied_settings.append(f"{config_key}:legacy_default")
        post_score_flags = dict(contract.get("post_score_context_flags", {}) or {})
        for config_key in (
            "regime_ev_filter_enabled",
            "enable_school_factor_context",
            "school_risk_multiplier_enabled",
            "portfolio_risk_overlay_enabled",
        ):
            if config_key not in post_score_flags or not hasattr(self.config, config_key):
                continue
            if (
                config_key == "enable_school_factor_context"
                and bool(getattr(self.config, "session_enable_school_factor_context_override", False))
            ):
                continue
            if (
                config_key == "school_risk_multiplier_enabled"
                and bool(getattr(self.config, "session_school_risk_multiplier_override", False))
            ):
                continue
            value = bool(post_score_flags.get(config_key))
            if bool(getattr(self.config, config_key, False)) != value:
                setattr(self.config, config_key, value)
                applied_settings.append(f"{config_key}:contract")
        saved_sources = saved_settings.get("foundation_sources")
        if isinstance(saved_sources, list) and hasattr(self.config, "next_gen_foundation_sources"):
            normalized_sources = [str(source) for source in saved_sources if str(source).strip()]
            if normalized_sources and list(getattr(self.config, "next_gen_foundation_sources", []) or []) != normalized_sources:
                self.config.next_gen_foundation_sources = normalized_sources
                applied_settings.append("next_gen_foundation_sources")
        if saved_settings.get("foundation_mode") and hasattr(self.config, "next_gen_use_foundation_features"):
            foundation_enabled = str(saved_settings.get("foundation_mode", "") or "").strip().lower() != "disabled"
            if bool(getattr(self.config, "next_gen_use_foundation_features", False)) != foundation_enabled:
                self.config.next_gen_use_foundation_features = foundation_enabled
                applied_settings.append("next_gen_use_foundation_features")
        expected_groups = [str(value) for value in contract.get("disabled_groups", []) or []]
        expected_features = [str(value) for value in contract.get("disabled_features", []) or []]
        current_groups = list(getattr(self.config.feature_selection, "disabled_groups", []) or [])
        current_features = list(getattr(self.config.feature_selection, "disabled_features", []) or [])
        changed = current_groups != expected_groups or current_features != expected_features
        if changed:
            self.config.feature_selection.disabled_groups = list(expected_groups)
            self.config.feature_selection.disabled_features = list(expected_features)
            self.logger.info(
                "Applied saved model feature contract for inference | symbol=%s | timeframe=%s | disabled_groups=%s | disabled_features=%s",
                symbol,
                timeframe,
                expected_groups,
                expected_features,
            )
        expected_columns = [str(value) for value in contract.get("feature_columns", []) or []]
        if expected_columns:
            probe_contract = build_feature_contract(
                layer_toggles=self.config.layer_toggles,
                feature_selection=self.config.feature_selection,
                gann_config=self.config.gann,
                feature_set_version_id=str(contract.get("feature_set_version_id", "") or ""),
                feature_set_manifest_path=str(contract.get("feature_set_manifest_path", "") or ""),
                **self._runtime_semantic_contract_kwargs(family),
            )
            expected_column_set = set(expected_columns)
            extra_features = [
                str(column)
                for column in list(probe_contract.get("feature_columns", []) or [])
                if str(column) not in expected_column_set
            ]
            if extra_features:
                frozen_disabled_features = list(dict.fromkeys([*expected_features, *extra_features]))
                if list(getattr(self.config.feature_selection, "disabled_features", []) or []) != frozen_disabled_features:
                    self.config.feature_selection.disabled_features = frozen_disabled_features
                    expected_features = frozen_disabled_features
                    applied_settings.append(f"feature_selection.disabled_features:auto_freeze_extra:{len(extra_features)}")
                    changed = True
        rebuilt = build_feature_contract(
            layer_toggles=self.config.layer_toggles,
            feature_selection=self.config.feature_selection,
            gann_config=self.config.gann,
            feature_set_version_id=str(contract.get("feature_set_version_id", "") or ""),
            feature_set_manifest_path=str(contract.get("feature_set_manifest_path", "") or ""),
            **self._runtime_semantic_contract_kwargs(family),
        )
        expected_hash = str(contract.get("feature_profile_hash", "") or "")
        rebuilt_hash = str(rebuilt.get("feature_profile_hash", "") or "")
        validation = validate_feature_contract(contract, rebuilt, strict_order=True)
        school_factor_context_enabled = bool(getattr(self.config, "enable_school_factor_context", False))
        if school_factor_context_enabled:
            applied_settings.append("research.school_factor_context")
            self.logger.info(
                "Enabled post-score research school factor context after model feature contract validation | symbol=%s | timeframe=%s",
                symbol,
                timeframe,
            )
        return {
            "applied": bool(changed or applied_settings),
            "expected_feature_profile_hash": expected_hash,
            "runtime_feature_profile_hash": rebuilt_hash,
            "hash_match": bool(validation.get("hash_match", (not expected_hash) or expected_hash == rebuilt_hash)),
            "expected_runtime_semantic_hash": str(validation.get("expected_runtime_semantic_hash", "") or ""),
            "runtime_semantic_hash": str(validation.get("runtime_semantic_hash", "") or ""),
            "runtime_semantic_hash_match": bool(validation.get("runtime_semantic_hash_match", True)),
            "schema_status": str(validation.get("status", "") or "unknown"),
            "schema_errors": list(validation.get("errors", []) or []),
            "schema_warnings": list(validation.get("warnings", []) or []),
            "feature_contract_degraded": bool(validation.get("feature_contract_degraded", False)),
            "feature_contract_degradation_reason": str(validation.get("feature_contract_degradation_reason", "") or ""),
            "expected_feature_count": int(validation.get("expected_feature_count", 0) or 0),
            "runtime_feature_count": int(validation.get("runtime_feature_count", 0) or 0),
            "missing_runtime_features": list(validation.get("missing_runtime_features", []) or []),
            "extra_runtime_features": list(validation.get("extra_runtime_features", []) or []),
            "disabled_groups": expected_groups,
            "disabled_features": expected_features,
            "applied_model_settings": applied_settings,
            "school_factor_context_enabled": school_factor_context_enabled,
        }

