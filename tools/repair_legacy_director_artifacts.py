from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG_ROOT = ROOT / "models" / "catalog"


def _load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


def _candidate_feature_sets(status: dict[str, Any]) -> list[list[str]]:
    candidates: list[list[str]] = []
    contract = dict(status.get("feature_contract", {}) or {})
    contract_columns = [str(column) for column in list(contract.get("feature_columns", []) or [])]
    if contract_columns:
        candidates.append(contract_columns)

    feature_set_version_id = str(status.get("feature_set_version_id", "") or contract.get("feature_set_version_id", "")).strip()
    manifest_path = str(status.get("feature_set_manifest_path", "") or contract.get("feature_set_manifest_path", "")).strip()
    manifest_candidates: list[Path] = []
    if manifest_path:
        manifest_candidates.append(Path(manifest_path))
    if feature_set_version_id:
        manifest_candidates.append(ROOT / "features" / "store" / "versions" / f"{feature_set_version_id}.json")

    dataset_builder = None
    for component in list(status.get("components", []) or []):
        if isinstance(component, dict) and str(component.get("component", "") or "") == "training_dataset_builder":
            dataset_builder = component
            break
    if isinstance(dataset_builder, dict):
        report_path = str(dataset_builder.get("report_path", "") or "").strip()
        if report_path:
            manifest_candidates.append(Path(report_path))

    seen: set[tuple[str, ...]] = set()
    for candidate in manifest_candidates:
        try:
            payload = json.loads(candidate.read_text(encoding="utf-8"))
        except Exception:
            continue
        columns = [str(column) for column in list(payload.get("feature_columns", []) or [])]
        key = tuple(columns)
        if columns and key not in seen:
            seen.add(key)
            candidates.append(columns)
    return candidates


def _best_feature_projection(candidates: list[list[str]], input_size: int) -> list[str]:
    for columns in candidates:
        if len(columns) == input_size:
            return list(columns)
    for columns in candidates:
        if len(columns) > input_size:
            return list(columns[:input_size])
    return []


def _repair_director_bundle(status_path: Path) -> tuple[bool, str]:
    status = _load_json(status_path)
    artifacts = dict(status.get("artifacts", {}) or {})
    director_path = Path(str(artifacts.get("director", "") or ""))
    if not director_path.is_file():
        return False, f"missing_director:{director_path}"
    feature_contract = dict(status.get("feature_contract", {}) or {})
    contract_columns = [str(column) for column in list(feature_contract.get("feature_columns", []) or [])]
    candidate_feature_sets = _candidate_feature_sets(status)
    if not candidate_feature_sets:
        return False, "missing_feature_contract_columns"
    with director_path.open("rb") as handle:
        payload = pickle.load(handle)
    if not isinstance(payload, dict):
        return False, "director_payload_not_dict"
    trained_models = payload.get("trained_models")
    if not isinstance(trained_models, dict) or not trained_models:
        return False, "trained_models_missing"

    repaired = 0
    skipped = 0
    for timeframe, bundles in trained_models.items():
        if not isinstance(bundles, dict):
            continue
        for architecture, bundle in bundles.items():
            if not isinstance(bundle, dict):
                continue
            input_size = int(bundle.get("input_size", 0) or 0)
            feature_columns = bundle.get("feature_columns")
            if isinstance(feature_columns, list) and len(feature_columns) == input_size and input_size > 0:
                skipped += 1
                continue
            if input_size <= 0:
                skipped += 1
                continue
            projected_columns = _best_feature_projection(candidate_feature_sets, input_size)
            if not projected_columns:
                return False, f"input_size_exceeds_contract:{timeframe}/{architecture}:{input_size}>max_candidate_width"
            bundle["feature_columns"] = projected_columns
            runtime_info = dict(bundle.get("runtime_info", {}) or {})
            runtime_info["legacy_feature_columns_repaired"] = True
            runtime_info["legacy_feature_columns_source"] = str(status_path)
            runtime_info["legacy_feature_columns_contract_width"] = len(contract_columns)
            runtime_info["legacy_feature_columns_input_size"] = input_size
            runtime_info["legacy_feature_columns_candidate_widths"] = [len(columns) for columns in candidate_feature_sets]
            runtime_info["legacy_feature_columns_relaxed_projection"] = len(projected_columns) != len(contract_columns) or input_size > len(contract_columns)
            bundle["runtime_info"] = runtime_info
            repaired += 1
            continue
            bundle["feature_columns"] = list(contract_columns[:input_size])
            runtime_info = dict(bundle.get("runtime_info", {}) or {})
            runtime_info["legacy_feature_columns_repaired"] = True
            runtime_info["legacy_feature_columns_source"] = str(status_path)
            runtime_info["legacy_feature_columns_contract_width"] = len(contract_columns)
            runtime_info["legacy_feature_columns_input_size"] = input_size
            bundle["runtime_info"] = runtime_info
            repaired += 1

    if repaired <= 0:
        return False, f"nothing_to_repair:skipped={skipped}"

    backup_path = director_path.with_suffix(director_path.suffix + ".bak")
    if not backup_path.exists():
        backup_path.write_bytes(director_path.read_bytes())
    with director_path.open("wb") as handle:
        pickle.dump(payload, handle)
    return True, f"repaired={repaired};skipped={skipped};backup={backup_path.name}"


def main() -> int:
    repaired_any = False
    for status_path in sorted(CATALOG_ROOT.rglob("*_stack_status.json")):
        try:
            status = _load_json(status_path)
        except Exception as exc:
            print(f"SKIP {status_path}: json_error:{exc}")
            continue
        director_path = Path(str((status.get("artifacts", {}) or {}).get("director", "") or ""))
        if not director_path.is_file():
            continue
        try:
            ok, message = _repair_director_bundle(status_path)
        except Exception as exc:
            print(f"FAIL {status_path}: {exc.__class__.__name__}:{exc}")
            continue
        if ok:
            repaired_any = True
            print(f"REPAIRED {status_path}: {message}")
        elif not message.startswith("nothing_to_repair"):
            print(f"SKIP {status_path}: {message}")
    return 0 if repaired_any else 0


if __name__ == "__main__":
    raise SystemExit(main())
