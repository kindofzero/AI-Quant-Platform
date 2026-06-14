from __future__ import annotations

from typing import Any

from models.foundation.external_runtime_registry import describe_external_runtime
from quantum.institutional_profile import institutional_profile_enabled
from stack_aliases import ADVANCED_STACK_FAMILIES, MAMBA_STYLE_FAMILY, canonical_stack_family


class StackContextOrchestrator:
    def __init__(self, app: Any) -> None:
        self.app = app

    @property
    def config(self) -> Any:
        return self.app.config

    def artifact_family(self, stack_family: str | None = None) -> str:
        return canonical_stack_family(stack_family or self.config.stack_family)

    def stack_variant(self, stack_family: str | None = None) -> str:
        family = self.artifact_family(stack_family)
        if family == MAMBA_STYLE_FAMILY:
            return "mamba_style"
        if family == "xlstm_chronos_lab":
            return "xlstm_chronos_track"
        if family == "mamba2_ssd_lab":
            return "mamba2_ssd_wsl"
        if family == "mamba3_lab":
            return "mamba3_ssm_linux"
        if family == "next_gen":
            return "ngse"
        return "mamba1"

    def advanced_stack_settings(self, stack_family: str | None = None) -> dict[str, object]:
        family = self.artifact_family(stack_family)
        external_runtime = self.config.normalized_experimental_foundation_runtime()
        mamba2_ssd_context = family == "mamba2_ssd_lab" or self.is_mamba2_ssd_context()
        mamba3_context = family == "mamba3_lab" or self.is_mamba3_context()
        payload = {
            "router_mode": self.config.next_gen_router_mode,
            "foundation_mode": self.config.normalized_next_gen_foundation_mode(),
            "use_regime_router": bool(self.config.next_gen_use_regime_router),
            "use_strict_risk_layer": bool(self.config.next_gen_use_strict_risk_layer),
            "regime_ev_filter_enabled": bool(getattr(self.config, "regime_ev_filter_enabled", False)),
            "regime_ev_min_atr": float(getattr(self.config, "regime_ev_min_atr", 0.02) or 0.02),
            "regime_ev_high_risk_min_atr": float(getattr(self.config, "regime_ev_high_risk_min_atr", 0.08) or 0.08),
            "regime_ev_cost_atr": float(getattr(self.config, "regime_ev_cost_atr", 0.03) or 0.03),
            "enable_school_factor_context": bool(getattr(self.config, "enable_school_factor_context", False)),
            "school_risk_multiplier_enabled": bool(getattr(self.config, "school_risk_multiplier_enabled", False)),
            "foundation_sources": list(self.config.resolved_next_gen_foundation_sources()),
            "experimental_foundation_runtime": (
                "mamba3_ssm_linux"
                if mamba3_context
                else ("mamba2_ssd_wsl" if mamba2_ssd_context else external_runtime)
            ),
            "wsl_mamba2_bridge_enabled": True if mamba2_ssd_context else bool(getattr(self.config, "wsl_mamba2_bridge_enabled", False)),
            "wsl_mamba2_train_sidecar": True if mamba2_ssd_context else bool(getattr(self.config, "wsl_mamba2_train_sidecar", True)),
            "wsl_mamba2_blend_weight": self.mamba2_ssd_effective_blend_weight(),
            "linux_mamba3_bridge_enabled": True if mamba3_context else bool(getattr(self.config, "linux_mamba3_bridge_enabled", False)),
            "linux_mamba3_train_sidecar": True if mamba3_context else bool(getattr(self.config, "linux_mamba3_train_sidecar", True)),
            "mamba3_blend_weight": self.mamba3_effective_blend_weight(),
        }
        runtime_spec = describe_external_runtime(str(payload["experimental_foundation_runtime"]))
        if runtime_spec is not None:
            payload["experimental_foundation_runtime_title"] = runtime_spec.title
            payload["experimental_foundation_integration_mode"] = runtime_spec.integration_mode
        if family == "next_gen":
            payload["lab_profile"] = "next_gen"
        elif family == MAMBA_STYLE_FAMILY:
            payload["lab_profile"] = "institutional_mamba_style"
        elif family == "xlstm_chronos_lab":
            payload["lab_profile"] = "parallel_xlstm_chronos_track"
        elif family == "mamba2_ssd_lab":
            payload["lab_profile"] = "real_mamba2_ssd_wsl_sidecar"
        elif family == "mamba3_lab":
            payload["lab_profile"] = "real_mamba3_linux_sidecar"
        return payload if family in ADVANCED_STACK_FAMILIES else {}

    def runtime_semantic_contract_kwargs(self, stack_family: str | None = None) -> dict[str, object]:
        family = self.artifact_family(stack_family)
        if stack_family:
            mamba2_ssd_context = family == "mamba2_ssd_lab"
            mamba3_context = family == "mamba3_lab"
        else:
            mamba2_ssd_context = family == "mamba2_ssd_lab" or self.is_mamba2_ssd_context()
            mamba3_context = family == "mamba3_lab" or self.is_mamba3_context()
        runtime_key = (
            "mamba3_ssm_linux"
            if mamba3_context
            else ("mamba2_ssd_wsl" if mamba2_ssd_context else str(self.config.normalized_experimental_foundation_runtime()))
        )
        payload: dict[str, object] = {
            "runtime_semantic_flags": {
                "stack_family": family,
                "sequence_backend": str(getattr(self.config, "sequence_backend", "") or ""),
                "sequence_length": int(getattr(self.config, "sequence_length", 0) or 0),
                "experimental_foundation_runtime": runtime_key,
            },
            "post_score_context_flags": {
                "regime_ev_filter_enabled": bool(getattr(self.config, "regime_ev_filter_enabled", False)),
                "enable_school_factor_context": bool(getattr(self.config, "enable_school_factor_context", False)),
                "school_risk_multiplier_enabled": bool(getattr(self.config, "school_risk_multiplier_enabled", False)),
                "portfolio_risk_overlay_enabled": bool(getattr(self.config, "portfolio_risk_overlay_enabled", False)),
            },
            "sidecar_schema": {
                "schema": "mamba3_sidecar_v1" if mamba3_context else "mamba2_sidecar_v1",
                "enabled": bool(
                    mamba3_context
                    or mamba2_ssd_context
                    or getattr(self.config, "linux_mamba3_bridge_enabled", False)
                    or getattr(self.config, "wsl_mamba2_bridge_enabled", False)
                ),
                "sequence_length": int(getattr(self.config, "sequence_length", 0) or 0),
                "d_model": int(
                    (getattr(self.config, "linux_mamba3_training_d_model", 0) or 0)
                    if mamba3_context
                    else (getattr(self.config, "wsl_mamba2_training_d_model", 0) or 0)
                ),
                "blend_weight": float(
                    self.mamba3_effective_blend_weight()
                    if mamba3_context
                    else (
                        self.mamba2_ssd_effective_blend_weight()
                        if mamba2_ssd_context
                        else getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0
                    )
                ),
                "bridge_distro": str(
                    (getattr(self.config, "linux_mamba3_bridge_distro", "") or "")
                    if mamba3_context
                    else (getattr(self.config, "wsl_mamba2_bridge_distro", "") or "")
                ),
            },
        }
        if institutional_profile_enabled(self.config, stack_family=family):
            payload["institutional_config"] = self.config
        return payload

    def is_mamba2_ssd_context(self) -> bool:
        family = self.config.normalized_stack_family()
        scenario = str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower()
        runtime = self.config.normalized_experimental_foundation_runtime()
        return family == "mamba2_ssd_lab" or runtime == "mamba2_ssd_wsl" or "mamba2_ssd" in scenario

    def is_mamba3_context(self) -> bool:
        family = self.config.normalized_stack_family()
        scenario = str(getattr(self.config, "selected_stack_scenario", "") or "").strip().lower()
        runtime = self.config.normalized_experimental_foundation_runtime()
        return family == "mamba3_lab" or runtime == "mamba3_ssm_linux" or "mamba3" in scenario

    def mamba2_ssd_effective_blend_weight(self) -> float:
        configured = float(getattr(self.config, "wsl_mamba2_blend_weight", 0.0) or 0.0)
        return max(0.0, min(configured, 1.0))

    def mamba3_effective_blend_weight(self) -> float:
        configured = float(getattr(self.config, "mamba3_blend_weight", 0.30) or 0.30)
        return max(0.0, min(configured, 1.0))
