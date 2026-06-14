from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _hash_payload(payload: dict[str, Any]) -> str:
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def _latest_results(root: Path, limit: int) -> list[Path]:
    sidecar_root = root / ".runtime" / "mamba2_sidecar"
    return sorted(sidecar_root.glob("result_*_primary.json"), key=lambda item: item.stat().st_mtime_ns, reverse=True)[:limit]


def _artifact_exists(root: Path, artifact_path: str) -> bool:
    if not artifact_path:
        return False
    path = Path(artifact_path)
    if path.exists():
        return path.is_file()
    if artifact_path.startswith("/mnt/"):
        parts = artifact_path.split("/")
        if len(parts) > 3 and len(parts[2]) == 1:
            win_path = Path(parts[2].upper() + ":\\" + "\\".join(parts[3:]))
            return win_path.is_file()
    candidate = root / artifact_path
    return candidate.is_file()


def _row(root: Path, result_path: Path) -> dict[str, Any]:
    result = _read_json(result_path)
    runner = dict(result.get("runner", {}) or {})
    request_path = Path(str(runner.get("request_path", "") or ""))
    request = _read_json(request_path) if request_path.exists() else {}
    feature_columns = [str(item) for item in list(request.get("feature_columns", []) or [])]
    latent_schema = {
        "schema": "mamba2_latent_state_contract_v1",
        "feature_columns": feature_columns,
        "feature_count": len(feature_columns),
        "target_column": str(request.get("target_column", "") or ""),
        "sequence_length": int(request.get("sequence_length", 0) or 0),
        "d_model": int(request.get("d_model", 0) or 0),
        "max_windows": int(request.get("max_windows", 0) or 0),
        "output_contract": [
            "mamba2_state_0..N",
            "mamba2_trend_prob",
            "mamba2_chop_prob",
            "mamba2_vol_expansion_prob",
            "mamba2_uncertainty",
            "mamba2_embedding_norm",
        ],
    }
    errors: list[str] = []
    warnings: list[str] = []
    result_feature_count = int(result.get("feature_count", 0) or 0)
    if not result.get("ok"):
        errors.append("sidecar_result_not_ok")
    if result_feature_count and result_feature_count != len(feature_columns):
        errors.append(f"feature_count_mismatch:request={len(feature_columns)}:result={result_feature_count}")
    if not _artifact_exists(root, str(result.get("artifact_path", "") or request.get("artifact_path", "") or "")):
        errors.append("missing_sidecar_artifact")
    metrics = dict(result.get("metrics", {}) or {})
    if int(metrics.get("window_count", 0) or 0) < 1000:
        warnings.append("low_window_count")
    if str(result.get("device", "") or "").lower() != "cuda":
        warnings.append("not_cuda_trained")
    if len(feature_columns) < 20:
        errors.append("too_few_sidecar_features")
    return {
        "result_path": str(result_path.resolve()),
        "request_path": str(request_path.resolve()) if request_path else "",
        "artifact_path": str(result.get("artifact_path", "") or request.get("artifact_path", "") or ""),
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
        "device": result.get("device"),
        "metrics": metrics,
        "latent_schema_hash": _hash_payload(latent_schema),
        "latent_schema": latent_schema,
    }


def audit(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    rows = [_row(root, path) for path in _latest_results(root, int(args.limit))]
    run_id = f"mamba2_latent_contract_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": "mamba2_latent_state_contract_audit_v1",
        "created_at": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "status": "passed" if rows and all(row["status"] == "passed" for row in rows) else "review",
        "rows": rows,
        "output_dir": str(output_dir.resolve()),
    }
    (output_dir / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    lines = [
        f"# Mamba2 Latent State Contract Audit {run_id}",
        "",
        f"- Status: {report['status']}",
        f"- Results inspected: {len(rows)}",
        "",
        "| Status | Device | Features | Sequence | d_model | Windows | Schema Hash |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        schema = row["latent_schema"]
        metrics = row["metrics"]
        lines.append(
            f"| {row['status']} | {row.get('device','')} | {schema['feature_count']} | {schema['sequence_length']} | "
            f"{schema['d_model']} | {int(metrics.get('window_count', 0) or 0)} | `{row['latent_schema_hash']}` |"
        )
    lines.extend(["", "## Required Runtime Outputs", "", "- `mamba2_state_0..N`, trend/chop/vol-expansion probabilities, uncertainty, embedding norm.", "- This audit defines the contract; a separate ablation must prove trading utility before promotion."])
    (output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Mamba2 SSD latent state schema from sidecar requests/results.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    report = audit(args)
    print(json.dumps({"output_dir": report["output_dir"], "status": report["status"], "rows": len(report["rows"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
