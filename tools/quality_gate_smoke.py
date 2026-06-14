from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from quality_gates import model_readiness_gate, parity_gate
from training.experiment_leaderboard import ExperimentLeaderboard


def _latest_version_status() -> Path | None:
    paths = sorted(
        ROOT.glob("models/versions/*/*/*/version_status.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    return paths[0] if paths else None


def _prompt_files_ok() -> dict[str, object]:
    prompt_root = ROOT / "research" / "supervisor" / "prompts"
    required = {
        "model_failure_forensics.md",
        "scenario_contract_auditor.md",
        "feature_candidate_researcher.md",
        "oos_validation_gate.md",
        "live_promotion_gate.md",
        "mamba2_bridge_evidence.md",
    }
    existing = {path.name for path in prompt_root.glob("*.md")}
    missing = sorted(required - existing)
    return {"status": "passed" if not missing else "failed", "missing": missing}


def _evidence_gate_ok() -> dict[str, object]:
    leaderboard = ExperimentLeaderboard(ROOT)
    review_row, _ = leaderboard._with_evidence_gate(
        {
            "run_type": "python_backtest",
            "reproducibility_status": "complete",
            "reproducibility_reason": "manifest, config snapshot, model id and available report links are present",
            "quality_status": "healthy",
            "validation_status": "candidate",
            "validation_score": 98.0,
            "validation_reason": "weak_python_mt5_parity=55.0",
            "parity_score": 55.0,
            "backtest_engine": "backtrader",
            "backtest_execution_mode": "m1_replay",
        }
    )
    deployable_row, _ = leaderboard._with_evidence_gate(
        {
            "run_type": "python_backtest",
            "reproducibility_status": "complete",
            "reproducibility_reason": "manifest, config snapshot, model id and available report links are present",
            "quality_status": "healthy",
            "validation_status": "validated",
            "validation_score": 85.0,
            "validation_reason": "basic_foundation_evidence_passed",
            "parity_score": 90.0,
            "backtest_engine": "custom_event",
            "backtest_execution_mode": "m1_replay",
        }
    )
    errors: list[str] = []
    if review_row.get("evidence_grade") != "review":
        errors.append(f"research_row_not_review:{review_row.get('evidence_grade')}")
    if deployable_row.get("evidence_grade") != "deployable_candidate":
        errors.append(f"deployable_row_not_candidate:{deployable_row.get('evidence_grade')}")
    return {
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "review_grade": review_row.get("evidence_grade"),
        "deployable_grade": deployable_row.get("evidence_grade"),
    }


def main() -> int:
    version_path = _latest_version_status()
    readiness: dict[str, object]
    if version_path:
        payload = json.loads(version_path.read_text(encoding="utf-8"))
        readiness = model_readiness_gate(payload, status_file=version_path)
    else:
        readiness = {"verdict": "skipped", "warnings": ["no_version_status_files_found"]}

    parity = parity_gate(
        {"signal_summary": {"row_count": 100, "mean_ml_probability": 0.5}, "stats": {"trades": 2, "win_rate": 0.5}},
        {"signal_summary": {"row_count": 100, "mean_ml_probability": 0.5}, "stats": {"trades": 2, "win_rate": 0.5}},
    )
    prompts = _prompt_files_ok()
    evidence = _evidence_gate_ok()
    report = {
        "readiness_verdict": readiness.get("verdict"),
        "readiness_errors": list(readiness.get("errors", []) or [])[:5],
        "readiness_warnings": list(readiness.get("warnings", []) or [])[:5],
        "latest_version_status": str(version_path) if version_path else "",
        "parity_verdict": parity.get("verdict"),
        "prompts": prompts,
        "evidence_gate": evidence,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return (
        0
        if parity.get("verdict") == "passed"
        and prompts.get("status") == "passed"
        and evidence.get("status") == "passed"
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
