from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_COLUMNS = [
    "entry_final_signal",
    "entry_director_signal",
    "entry_ml_probability",
    "entry_model_confidence",
    "entry_model_agreement",
    "entry_market_regime",
    "entry_portfolio_risk_multiplier",
]

OPTIONAL_SPECIALISTS = [
    "entry_catboost_probability",
    "entry_tree_probability",
    "entry_sequence_probability",
    "entry_sequence_aligned_probability",
    "entry_finrl_probability",
    "entry_regime_ev_estimate_atr",
    "entry_school_ev_lcb_atr",
    "entry_school_risk_multiplier",
]


def _load(root: Path, pattern: str) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in sorted((root / "outputs").glob(pattern)):
        frame = pd.read_csv(path)
        if frame.empty:
            continue
        frame["source_path"] = str(path.resolve())
        frame["source_name"] = path.name
        frames.append(frame)
    return pd.concat(frames, ignore_index=True, sort=False) if frames else pd.DataFrame()


def audit(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    frame = _load(root, args.pattern)
    errors: list[str] = []
    warnings: list[str] = []
    if frame.empty:
        errors.append("no_trade_rows")
    missing_required = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing_required:
        errors.append(f"missing_required_director_columns:{len(missing_required)}")
    present_optional = [column for column in OPTIONAL_SPECIALISTS if column in frame.columns]
    if len(present_optional) < 4:
        warnings.append(f"low_specialist_column_count:{len(present_optional)}")

    diagnostics: dict[str, Any] = {}
    if not frame.empty and not missing_required:
        final_signal = pd.to_numeric(frame["entry_final_signal"], errors="coerce").fillna(0.0)
        director_signal = pd.to_numeric(frame["entry_director_signal"], errors="coerce").fillna(0.0)
        agreement = pd.to_numeric(frame["entry_model_agreement"], errors="coerce").clip(0.0, 1.0)
        disagreement = 1.0 - agreement
        confidence = pd.to_numeric(frame["entry_model_confidence"], errors="coerce").clip(0.0, 1.0)
        active = final_signal != 0
        diagnostics = {
            "rows": int(len(frame)),
            "active_trade_rows": int(active.sum()),
            "final_signal_counts": {str(k): int(v) for k, v in final_signal.value_counts(dropna=False).sort_index().items()},
            "director_signal_counts": {str(k): int(v) for k, v in director_signal.value_counts(dropna=False).sort_index().items()},
            "director_final_mismatch_rate": float((director_signal != final_signal).mean()),
            "mean_model_agreement": float(agreement.mean()),
            "mean_model_disagreement": float(disagreement.mean()),
            "p90_model_disagreement": float(disagreement.quantile(0.90)),
            "mean_model_confidence": float(confidence.mean()),
            "optional_specialist_columns_present": present_optional,
        }
        if diagnostics["director_final_mismatch_rate"] > 0.35:
            warnings.append("high_director_final_mismatch_rate")
        if diagnostics["mean_model_agreement"] < 0.50:
            warnings.append("low_mean_model_agreement")

    run_id = f"director_contract_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": "director_decision_contract_audit_v1",
        "created_at": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "pattern": args.pattern,
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
        "required_columns": REQUIRED_COLUMNS,
        "optional_specialists": OPTIONAL_SPECIALISTS,
        "diagnostics": diagnostics,
        "output_dir": str(output_dir.resolve()),
    }
    (output_dir / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    lines = [
        f"# Director Decision Contract Audit {run_id}",
        "",
        f"- Status: {report['status']}",
        f"- Pattern: `{args.pattern}`",
        f"- Errors: {len(errors)}",
        f"- Warnings: {len(warnings)}",
        "",
        "## Diagnostics",
        "",
    ]
    for key, value in diagnostics.items():
        if key == "optional_specialist_columns_present":
            lines.append(f"- {key}: {len(value)}")
        else:
            lines.append(f"- {key}: {value}")
    lines.extend(["", "## Director V2 Contract", "", "- Inputs: specialist probabilities, agreement/disagreement, regime, EV LCB, portfolio/school risk.", "- Outputs to add next: `trade_allowed`, `risk_profile`, `decision_reason`, `director_uncertainty`."])
    (output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Director/Ensemble decision contract from backtest trades.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--pattern", required=True)
    args = parser.parse_args()
    report = audit(args)
    print(json.dumps({"output_dir": report["output_dir"], "status": report["status"], "warnings": report["warnings"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
