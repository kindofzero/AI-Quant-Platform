from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any


def required_model_artifact_keys(status: dict[str, Any]) -> set[str]:
    sequence_backend = str(status.get("sequence_backend", "") or "").strip().lower()
    stack_family = str(status.get("stack_family", "") or "").strip().lower()
    selected_stack_scenario = str(status.get("selected_stack_scenario", "") or "").strip().lower()
    components = [component for component in list(status.get("components", []) or []) if isinstance(component, dict)]
    component_by_name = {
        str(component.get("component", "") or "").strip().lower(): component
        for component in components
    }

    has_deep_director = sequence_backend == "multi_arch_stack" or "deep_director_stack" in component_by_name
    is_mamba3_research_stack = stack_family == "mamba3_lab" or "mamba3" in selected_stack_scenario

    # Mamba-3 research stacks can be pure director/foundation stacks. Do not block
    # activation when CatBoost meta is intentionally absent, otherwise the final
    # status write fails with "missing required artifact(s): catboost" despite a
    # successful deep-stack training run.
    required = set()
    if not (is_mamba3_research_stack and has_deep_director):
        required.add("catboost")

    if has_deep_director:
        required.add("director")
    tree_component = component_by_name.get("tree_ensemble")
    if tree_component and str(tree_component.get("status", "") or "").strip().lower() in {"trained", "fallback"}:
        required.add("trees")
    return required


def _version_root(status: dict[str, Any], status_file: str | Path | None = None) -> Path | None:
    if bool(status.get("is_model_version", False)):
        if status_file:
            return Path(status_file).resolve().parent
        embedded = str(status.get("status_file", "") or "").strip()
        if embedded:
            return Path(embedded).resolve().parent
    return None


def _load_pickle(path: Path) -> Any:
    with path.open("rb") as handle:
        return pickle.load(handle)


def _deep_bundle_metadata_findings(status: dict[str, Any]) -> list[str]:
    artifacts = dict(status.get("artifacts", {}) or {})
    director_path = Path(str(artifacts.get("director", "") or ""))
    if not director_path.is_file() or director_path.suffix.lower() not in {".pkl", ".pickle"}:
        return []
    try:
        payload = _load_pickle(director_path)
    except Exception as exc:
        return [f"director_unreadable:{exc.__class__.__name__}"]
    if not isinstance(payload, dict):
        return []
    trained_models = payload.get("trained_models")
    if not isinstance(trained_models, dict) or not trained_models:
        return []
    contract = dict(status.get("feature_contract", {}) or {})
    contract_columns = [str(column) for column in list(contract.get("feature_columns", []) or [])]
    contract_width = len(contract_columns)
    missing: list[str] = []
    width_legacy_only = True
    for timeframe, bundles in trained_models.items():
        if not isinstance(bundles, dict):
            continue
        for architecture, bundle in bundles.items():
            if not isinstance(bundle, dict):
                continue
            input_size = int(bundle.get("input_size", 0) or 0)
            feature_columns = bundle.get("feature_columns")
            has_exact_columns = isinstance(feature_columns, list) and len(feature_columns) == input_size and input_size > 0
            if has_exact_columns:
                width_legacy_only = False
                continue
            if input_size > 0 and contract_width > 0 and input_size == contract_width:
                continue
            if input_size > 0:
                missing.append(f"{timeframe}/{architecture}")
    if missing:
        preview = ",".join(missing[:12])
        suffix = "..." if len(missing) > 12 else ""
        return [f"deep_bundle_feature_columns_missing:{len(missing)}:{preview}{suffix}"]
    if width_legacy_only and contract_width > 0:
        return [f"deep_bundle_feature_columns_legacy_repairable:contract_width={contract_width}"]
    return []


def validate_model_artifact_health(
    status: dict[str, Any],
    *,
    status_file: str | Path | None = None,
    strict_deep_metadata: bool = True,
) -> dict[str, Any]:
    artifacts = dict(status.get("artifacts", {}) or {})
    version_root = _version_root(status, status_file)
    errors: list[str] = []
    warnings: list[str] = []
    artifact_rows: list[dict[str, Any]] = []
    summary_status = str(status.get("summary_status", status.get("status", "")) or "").strip().lower()
    if summary_status in {"quality_failed", "failed", "error", "trained_with_fallback", "fallback"}:
        errors.append(f"non_deployable_status:{summary_status or 'unknown'}")
    elif summary_status == "trained_with_warnings":
        warnings.append("status_trained_with_warnings")
    elif summary_status and summary_status != "trained":
        warnings.append(f"non_clean_status:{summary_status}")

    if bool(status.get("is_model_version", False)) and not status.get("model_number"):
        errors.append("missing_model_number")

    report_path = str(status.get("report_path", "") or "").strip()
    if report_path and not Path(report_path).is_file():
        warnings.append("missing_report_path")

    for key in sorted(required_model_artifact_keys(status)):
        raw_path = str(artifacts.get(key, "") or "").strip()
        path = Path(raw_path) if raw_path else None
        exists = bool(path and path.is_file())
        self_contained = True
        if exists and version_root is not None:
            try:
                path.resolve().relative_to(version_root)
            except ValueError:
                self_contained = False
        if not exists:
            errors.append(f"missing_required_artifact:{key}")
        elif not self_contained:
            errors.append(f"non_self_contained_artifact:{key}")
        artifact_rows.append(
            {
                "key": key,
                "path": raw_path,
                "exists": exists,
                "self_contained": self_contained,
            }
        )

    feature_contract = status.get("feature_contract")
    has_feature_contract = isinstance(feature_contract, dict) and bool(feature_contract.get("feature_columns"))
    has_deep_director = "director" in required_model_artifact_keys(status)
    if not has_feature_contract:
        if has_deep_director:
            errors.append("missing_feature_contract")
        else:
            warnings.append("missing_feature_contract")
    elif not str(feature_contract.get("runtime_semantic_hash", "") or ""):
        warnings.append("missing_runtime_semantic_contract")

    if strict_deep_metadata:
        deep_findings = _deep_bundle_metadata_findings(status)
        if has_feature_contract:
            warnings.extend(deep_findings)
        else:
            errors.extend(deep_findings)

    return {
        "status": "passed" if not errors else "failed",
        "readiness_class": (
            "deployable"
            if not errors and not any(str(warning).startswith("status_trained_with_warnings") for warning in warnings)
            else ("review_required" if not errors else "blocked")
        ),
        "errors": errors,
        "warnings": warnings,
        "artifact_rows": artifact_rows,
        "feature_contract_present": has_feature_contract,
    }


def validate_status_file(path: str | Path, *, strict_deep_metadata: bool = True) -> dict[str, Any]:
    status_path = Path(path)
    status = json.loads(status_path.read_text(encoding="utf-8"))
    if not isinstance(status, dict):
        raise ValueError(f"Status file does not contain a JSON object: {status_path}")
    return validate_model_artifact_health(status, status_file=status_path, strict_deep_metadata=strict_deep_metadata)
