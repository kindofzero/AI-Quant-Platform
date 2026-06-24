from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from feature_contract import build_feature_contract
from stack_aliases import (
    LEGACY_MAMBA_STYLE_SETTINGS_KEY,
    MAMBA_STYLE_SETTINGS_KEY,
    canonical_stack_family,
)

_IMPORTANT_LAYER_SET = {
    "feature_pipeline",
    "triple_barrier_labeling",
    "meta_labeling",
    "sample_weighting",
    "sequence_models",
    "xlstm_layer",
    "tcn_layer",
    "patchtst_layer",
    "tft_layer",
    "timesnet_layer",
    "orderflow_tick_ai_layer",
    "ai_scalper_layer",
    "gru_layer",
    "mamba_layer",
    "xgboost_stacker",
    "regime_ml",
    "ai_exit_layer",
    "sentiment_service",
    "unsupervised_regime_service",
    "rl_risk_service",
    "portfolio_optimization_layer",
    "ensemble_layer",
    "finrl_layer",
    "onnx_inference",
}


_RUNTIME_ONLY_LAYERS = {
    "ai_exit_layer",
    "rl_risk_service",
    "finrl_layer",
    "portfolio_optimization_layer",
}


@dataclass(slots=True)
class ModelCompatibilityResult:
    status: str
    severity: str
    summary: str
    issues: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    current_context: dict[str, Any] = field(default_factory=dict)
    model_context: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "severity": self.severity,
            "summary": self.summary,
            "issues": list(self.issues),
            "recommendations": list(self.recommendations),
            "current_context": dict(self.current_context),
            "model_context": dict(self.model_context),
        }


def _clean(value: object, default: str = "") -> str:
    text = str(value if value is not None else "").strip()
    if text in {"-", "None", "none", "null"}:
        return default
    return text


def _settings_payload(status: dict[str, Any], family: str) -> dict[str, Any]:
    direct = dict(status.get("next_gen_settings", {}) or {})
    if family == "mamba_style":
        direct = dict(status.get(MAMBA_STYLE_SETTINGS_KEY, {}) or status.get(LEGACY_MAMBA_STYLE_SETTINGS_KEY, {}) or {})
    elif family == "xlstm_chronos_lab":
        direct = dict(status.get("xlstm_chronos_lab_settings", {}) or {})
    elif family == "mamba2_ssd_lab":
        direct = dict(status.get("mamba2_ssd_lab_settings", {}) or {})
    elif family == "mamba3_lab":
        direct = dict(status.get("mamba3_lab_settings", {}) or {})
    return direct


def _current_context(config: Any) -> dict[str, Any]:
    layer_toggles = getattr(config, "layer_toggles", None)
    active_layers: list[str] = []
    if layer_toggles is not None and hasattr(layer_toggles, "active_layers"):
        try:
            active_layers = list(layer_toggles.active_layers())
        except Exception:
            active_layers = []

    foundation_mode = ""
    if hasattr(config, "normalized_next_gen_foundation_mode"):
        try:
            foundation_mode = _clean(config.normalized_next_gen_foundation_mode())
        except Exception:
            foundation_mode = ""
    if not foundation_mode:
        foundation_mode = _clean(getattr(config, "next_gen_foundation_mode", ""))

    external_runtime = ""
    if hasattr(config, "normalized_experimental_foundation_runtime"):
        try:
            external_runtime = _clean(config.normalized_experimental_foundation_runtime())
        except Exception:
            external_runtime = ""
    if not external_runtime:
        external_runtime = _clean(getattr(config, "experimental_foundation_runtime", ""))

    feature_contract: dict[str, Any] = {}
    try:
        feature_contract = build_feature_contract(
            layer_toggles=getattr(config, "layer_toggles"),
            feature_selection=getattr(config, "feature_selection"),
            gann_config=getattr(config, "gann", None),
        )
    except Exception as exc:
        feature_contract = {"schema_version": "feature_contract_v1", "status": "error", "error": str(exc)}

    return {
        "stack_family": canonical_stack_family(getattr(config, "stack_family", "") or "current"),
        "scenario": _clean(getattr(config, "selected_stack_scenario", "")),
        "layer_preset": _clean(getattr(config, "selected_layer_preset", "")),
        "sequence_backend": _clean(getattr(config, "sequence_backend", "")),
        "foundation_mode": foundation_mode,
        "router_mode": _clean(getattr(config, "next_gen_router_mode", "")),
        "external_runtime": external_runtime,
        "strict_risk": bool(getattr(config, "next_gen_use_strict_risk_layer", False)),
        "active_layers": active_layers,
        "feature_contract": feature_contract,
        "feature_profile_hash": _clean(feature_contract.get("feature_profile_hash", "")),
        "feature_count": feature_contract.get("feature_count", ""),
    }


def _model_context(status: dict[str, Any]) -> dict[str, Any]:
    family = canonical_stack_family(status.get("stack_family", "") or "current")
    settings = _settings_payload(status, family)
    feature_contract = dict(status.get("feature_contract", {}) or {})
    return {
        "stack_family": family,
        "scenario": _clean(status.get("selected_stack_scenario", "")),
        "layer_preset": _clean(status.get("selected_layer_preset", "")),
        "sequence_backend": _clean(status.get("sequence_backend", "")),
        "foundation_mode": _clean(status.get("foundation_mode", settings.get("foundation_mode", ""))),
        "router_mode": _clean(status.get("router_mode", settings.get("router_mode", ""))),
        "external_runtime": _clean(status.get("external_foundation_runtime", "")),
        "strict_risk": bool(status.get("use_strict_risk_layer", settings.get("use_strict_risk_layer", False))),
        "active_layers": list(status.get("active_layers", []) or []),
        "summary_status": _clean(status.get("summary_status", "")),
        "has_core_stack": bool(status.get("has_core_stack", False)),
        "artifact_exists": dict(status.get("artifact_exists", {}) or {}),
        "feature_contract": feature_contract,
        "feature_profile_hash": _clean(
            feature_contract.get("feature_profile_hash", status.get("feature_profile_hash", ""))
        ),
        "feature_count": feature_contract.get("feature_count", status.get("feature_count", "")),
        "feature_set_version_id": _clean(
            feature_contract.get("feature_set_version_id", status.get("feature_set_version_id", ""))
        ),
    }


def _append_mismatch(
    issues: list[str],
    label: str,
    model_value: object,
    current_value: object,
    *,
    severity_hint: str = "warning",
) -> str:
    issues.append(f"{label}: model={model_value or '-'} | current={current_value or '-'}")
    return severity_hint


def evaluate_model_compatibility(status: dict[str, Any], config: Any) -> ModelCompatibilityResult:
    current = _current_context(config)
    model = _model_context(dict(status or {}))
    issues: list[str] = []
    recommendations: list[str] = []
    severity = "good"

    summary_status = str(model.get("summary_status", "") or "").lower()
    if summary_status in {"", "missing", "corrupt", "error"}:
        return ModelCompatibilityResult(
            status="unknown",
            severity="danger" if summary_status in {"corrupt", "error"} else "warning",
            summary="Cannot prove model compatibility because trained model metadata is missing or incomplete.",
            issues=[f"model_status={summary_status or 'unknown'}"],
            recommendations=[
                "Select a trained model with complete metadata or retrain the model with the current scenario."
            ],
            current_context=current,
            model_context=model,
        )

    if model["stack_family"] != current["stack_family"]:
        severity = "danger"
        _append_mismatch(
            issues, "Stack family mismatch", model["stack_family"], current["stack_family"], severity_hint="danger"
        )

    for label, key in (
        ("Scenario mismatch", "scenario"),
        ("Layer preset mismatch", "layer_preset"),
        ("Sequence backend mismatch", "sequence_backend"),
        ("Foundation mode mismatch", "foundation_mode"),
        ("Router mode mismatch", "router_mode"),
    ):
        model_value = _clean(model.get(key, ""))
        current_value = _clean(current.get(key, ""))
        if model_value and current_value and model_value != current_value:
            if severity != "danger":
                severity = "warning"
            _append_mismatch(issues, label, model_value, current_value)

    model_layers = {str(layer).strip().lower() for layer in model.get("active_layers", []) if str(layer).strip()}
    current_layers = {str(layer).strip().lower() for layer in current.get("active_layers", []) if str(layer).strip()}
    model_important = model_layers & _IMPORTANT_LAYER_SET
    current_important = current_layers & _IMPORTANT_LAYER_SET
    missing_in_model = sorted(current_important - model_important)
    missing_in_current = sorted(model_important - current_important)

    if missing_in_model:
        if severity != "danger":
            severity = "warning"
        issues.append("Current GUI enables layers that were not stored in this model: " + ", ".join(missing_in_model))
        if any(layer not in _RUNTIME_ONLY_LAYERS for layer in missing_in_model):
            recommendations.append(
                "For a clean comparison, retrain a new model version with the currently enabled layers."
            )
        else:
            recommendations.append(
                "Runtime-only layers can be tested separately, but compare them on the same dates and model."
            )
    if missing_in_current:
        if severity != "danger":
            severity = "warning"
        issues.append("The model was trained with layers currently disabled in GUI: " + ", ".join(missing_in_current))
        recommendations.append(
            "Use the trained model's saved settings or apply the same scenario before backtesting/live."
        )

    model_feature_hash = _clean(model.get("feature_profile_hash", ""))
    current_feature_hash = _clean(current.get("feature_profile_hash", ""))
    model_feature_count = model.get("feature_count", "")
    current_feature_count = current.get("feature_count", "")
    if model_feature_hash and current_feature_hash and model_feature_hash != current_feature_hash:
        if severity != "danger":
            severity = "warning"
        issues.append(
            "Feature profile mismatch: "
            f"model_hash={model_feature_hash} | current_hash={current_feature_hash} | "
            f"model_features={model_feature_count or '-'} | current_features={current_feature_count or '-'}"
        )
        recommendations.append(
            "For fair results, load the model's saved settings or retrain after changing features/layers."
        )
    elif model_feature_count and current_feature_count and str(model_feature_count) != str(current_feature_count):
        if severity != "danger":
            severity = "warning"
        issues.append(f"Feature count differs: model={model_feature_count} | current={current_feature_count}")
        recommendations.append(
            "Feature count changed; compare carefully and retrain for a clean apples-to-apples test."
        )
    elif not model_feature_hash:
        if severity != "danger":
            severity = "warning"
        issues.append("Model has no stored feature contract; it may be an older model version.")
        recommendations.append(
            "Old models can still be tested, but retrain important candidates to store a full feature contract."
        )

    artifacts = dict(model.get("artifact_exists", {}) or {})
    if artifacts:
        missing_core = [
            key
            for key in ("catboost", "director", "sequence", "trees")
            if key in artifacts and not bool(artifacts.get(key))
        ]
        if "catboost" in missing_core or ("director" in missing_core and "sequence" in missing_core):
            severity = "danger"
            issues.append("Core model artifacts are missing: " + ", ".join(missing_core))
            recommendations.append(
                "Do not use this model for live trading until artifacts are restored or the model is retrained."
            )

    if not issues:
        return ModelCompatibilityResult(
            status="compatible",
            severity="good",
            summary="Selected model metadata matches the current GUI stack settings.",
            issues=[],
            recommendations=[
                "You can backtest or run live with this model; still validate with MT5 parity before real money."
            ],
            current_context=current,
            model_context=model,
        )

    if severity == "danger":
        summary = (
            "Selected model is not aligned with the current GUI setup. Use its saved settings or retrain before live."
        )
        status_text = "mismatch"
    else:
        summary = "Selected model differs from the current GUI setup. Backtest is allowed, but results may not be apples-to-apples."
        status_text = "warning"

    if not recommendations:
        recommendations.append(
            "Load the selected model settings, then rerun Python and MT5 backtests on the same period."
        )

    return ModelCompatibilityResult(
        status=status_text,
        severity=severity,
        summary=summary,
        issues=issues,
        recommendations=recommendations,
        current_context=current,
        model_context=model,
    )
