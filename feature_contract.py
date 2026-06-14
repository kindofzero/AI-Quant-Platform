from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Any

from config import FeatureSelectionConfig, GannResearchConfig, LayerToggleConfig
from features.feature_pipeline import FeaturePipeline
from quantum.institutional_profile import build_institutional_feature_contract


LEGACY_OPTIONAL_RUNTIME_FEATURES = {
    "strict_risk_gate",
    "strict_risk_bias",
}


def _safe_asdict(value: object) -> dict[str, Any]:
    try:
        payload = asdict(value)  # type: ignore[arg-type]
        return payload if isinstance(payload, dict) else {}
    except Exception:
        return dict(getattr(value, "__dict__", {}) or {})


def _stable_hash(payload: dict[str, Any]) -> str:
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def build_feature_contract(
    *,
    layer_toggles: LayerToggleConfig,
    feature_selection: FeatureSelectionConfig,
    gann_config: GannResearchConfig | None = None,
    feature_set_version_id: str = "",
    feature_set_manifest_path: str = "",
    runtime_semantic_flags: dict[str, Any] | None = None,
    post_score_context_flags: dict[str, Any] | None = None,
    sidecar_schema: dict[str, Any] | None = None,
    institutional_profile: dict[str, Any] | None = None,
    institutional_config: object | None = None,
) -> dict[str, Any]:
    pipeline = FeaturePipeline(layer_toggles, feature_selection, gann_config)
    feature_columns = list(pipeline.active_feature_columns)
    active_layers = list(layer_toggles.active_layers())
    pipeline_mode = "modular" if bool(getattr(layer_toggles, "enable_feature_pipeline", False)) else "legacy"
    gann_payload = _safe_asdict(gann_config) if gann_config is not None else {}
    signature_payload = {
        "pipeline_mode": pipeline_mode,
        "feature_columns": feature_columns,
        "active_layers": active_layers,
        "disabled_groups": list(feature_selection.disabled_groups),
        "disabled_features": list(feature_selection.disabled_features),
        "gann": gann_payload,
    }
    semantic_payload = {
        "runtime_semantic_flags": dict(runtime_semantic_flags or {}),
        "post_score_context_flags": dict(post_score_context_flags or {}),
        "sidecar_schema": dict(sidecar_schema or {}),
    }
    profile_payload = dict(institutional_profile or {})
    if not profile_payload and institutional_config is not None:
        profile_payload = build_institutional_feature_contract(
            feature_columns=feature_columns,
            active_layers=active_layers,
            disabled_groups=list(feature_selection.disabled_groups),
            feature_selection=feature_selection,
            config=institutional_config,
            stack_family=str((runtime_semantic_flags or {}).get("stack_family", "") or ""),
        )
    if profile_payload:
        signature_payload["institutional_profile"] = profile_payload
        semantic_payload["institutional_profile"] = profile_payload
    return {
        "schema_version": "feature_contract_v2",
        "feature_profile_hash": _stable_hash(signature_payload),
        "runtime_semantic_hash": _stable_hash(semantic_payload),
        "feature_count": len(feature_columns),
        "pipeline_mode": pipeline_mode,
        "feature_columns": feature_columns,
        "active_layers": active_layers,
        "disabled_groups": list(feature_selection.disabled_groups),
        "disabled_features": list(feature_selection.disabled_features),
        "gann": gann_payload,
        **semantic_payload,
        "feature_set_version_id": str(feature_set_version_id or ""),
        "feature_set_manifest_path": str(feature_set_manifest_path or ""),
    }


def feature_contract_summary(contract: dict[str, Any] | None) -> str:
    payload = dict(contract or {})
    if not payload:
        return "missing"
    return (
        f"hash={payload.get('feature_profile_hash', '-') or '-'} | "
        f"runtime={payload.get('runtime_semantic_hash', '-') or '-'} | "
        f"features={payload.get('feature_count', '-') or '-'} | "
        f"mode={payload.get('pipeline_mode', '-') or '-'} | "
        f"feature_set={payload.get('feature_set_version_id', '-') or '-'}"
    )


def validate_feature_contract(
    expected: dict[str, Any] | None,
    runtime: dict[str, Any] | None,
    *,
    strict_order: bool = True,
) -> dict[str, Any]:
    expected_payload = dict(expected or {})
    runtime_payload = dict(runtime or {})
    errors: list[str] = []
    warnings: list[str] = []
    expected_columns = [str(column) for column in expected_payload.get("feature_columns", []) or []]
    runtime_columns = [str(column) for column in runtime_payload.get("feature_columns", []) or []]
    expected_hash = str(expected_payload.get("feature_profile_hash", "") or "")
    runtime_hash = str(runtime_payload.get("feature_profile_hash", "") or "")
    expected_semantic_hash = str(expected_payload.get("runtime_semantic_hash", "") or "")
    runtime_semantic_hash = str(runtime_payload.get("runtime_semantic_hash", "") or "")

    if not expected_columns:
        errors.append("missing_expected_feature_columns")
    if not runtime_columns:
        errors.append("missing_runtime_feature_columns")
    if expected_hash and runtime_hash and expected_hash != runtime_hash:
        errors.append(f"feature_profile_hash_mismatch:{expected_hash}!={runtime_hash}")
    if expected_semantic_hash and runtime_semantic_hash and expected_semantic_hash != runtime_semantic_hash:
        errors.append(f"runtime_semantic_hash_mismatch:{expected_semantic_hash}!={runtime_semantic_hash}")

    missing = [column for column in expected_columns if column not in set(runtime_columns)]
    extra = [column for column in runtime_columns if column not in set(expected_columns)]
    legacy_optional_extra = [
        column
        for column in extra
        if column in LEGACY_OPTIONAL_RUNTIME_FEATURES
    ]
    runtime_columns_without_legacy_optional = [
        column
        for column in runtime_columns
        if column not in LEGACY_OPTIONAL_RUNTIME_FEATURES or column in set(expected_columns)
    ]
    legacy_optional_only_drift = (
        bool(legacy_optional_extra)
        and not missing
        and sorted(extra) == sorted(legacy_optional_extra)
        and expected_columns == runtime_columns_without_legacy_optional
    )
    if missing:
        errors.append(f"missing_runtime_features:{len(missing)}")
    if extra and not legacy_optional_only_drift:
        warnings.append(f"extra_runtime_features:{len(extra)}")
    elif legacy_optional_extra:
        warnings.append(f"legacy_optional_runtime_features:{','.join(legacy_optional_extra)}")
    if (
        strict_order
        and expected_columns
        and runtime_columns
        and expected_columns != runtime_columns
        and not legacy_optional_only_drift
    ):
        errors.append("feature_column_order_mismatch")
    exact_feature_columns = bool(expected_columns and runtime_columns and expected_columns == runtime_columns)
    if expected_hash and runtime_hash and expected_hash != runtime_hash and legacy_optional_only_drift:
        errors = [
            error
            for error in errors
            if not str(error).startswith("feature_profile_hash_mismatch:")
        ]
        warnings.append(f"feature_profile_hash_mismatch_legacy_optional:{expected_hash}!={runtime_hash}")
    elif expected_hash and runtime_hash and expected_hash != runtime_hash and exact_feature_columns:
        errors = [
            error
            for error in errors
            if not str(error).startswith("feature_profile_hash_mismatch:")
        ]
        warnings.append(f"feature_profile_hash_mismatch_exact_columns:{expected_hash}!={runtime_hash}")

    for key in ("runtime_semantic_flags", "post_score_context_flags", "sidecar_schema", "institutional_profile"):
        expected_section = expected_payload.get(key)
        if not isinstance(expected_section, dict) or not expected_section:
            continue
        runtime_section = runtime_payload.get(key)
        if not isinstance(runtime_section, dict):
            errors.append(f"missing_runtime_contract_section:{key}")
            continue
        if expected_section != runtime_section:
            errors.append(f"runtime_contract_section_mismatch:{key}")

    return {
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
        "expected_feature_profile_hash": expected_hash,
        "runtime_feature_profile_hash": runtime_hash,
        "expected_runtime_semantic_hash": expected_semantic_hash,
        "runtime_semantic_hash": runtime_semantic_hash,
        "hash_match": (
            not expected_hash
            or not runtime_hash
            or expected_hash == runtime_hash
            or legacy_optional_only_drift
            or exact_feature_columns
        ),
        "runtime_semantic_hash_match": (
            not expected_semantic_hash
            or not runtime_semantic_hash
            or expected_semantic_hash == runtime_semantic_hash
        ),
        "expected_feature_count": len(expected_columns),
        "runtime_feature_count": len(runtime_columns),
        "missing_runtime_features": missing[:50],
        "extra_runtime_features": extra[:50],
        "feature_contract_degraded": bool(legacy_optional_only_drift or (expected_hash and runtime_hash and expected_hash != runtime_hash and exact_feature_columns)),
        "feature_contract_degradation_reason": (
            "legacy_optional_runtime_features:" + ",".join(legacy_optional_extra)
            if legacy_optional_only_drift
            else f"exact_feature_columns_hash_drift:{expected_hash}!={runtime_hash}"
            if expected_hash and runtime_hash and expected_hash != runtime_hash and exact_feature_columns
            else ""
        ),
        "strict_order": bool(strict_order),
    }
