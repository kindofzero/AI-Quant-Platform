from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def _load(root: Path, pattern: str) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in sorted((root / "outputs").glob(pattern)):
        frame = pd.read_csv(path)
        if frame.empty:
            continue
        frame["source_name"] = path.name
        frames.append(frame)
    if not frames:
        return pd.DataFrame()
    frame = pd.concat(frames, ignore_index=True, sort=False)
    frame["entry_time"] = pd.to_datetime(frame.get("entry_time"), errors="coerce", utc=True)
    frame["month"] = frame["entry_time"].dt.strftime("%Y-%m")
    for column in ("pnl", "entry_ml_probability", "entry_model_confidence", "entry_school_ev_score_atr", "entry_school_ev_lcb_atr"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def _distribution_drift(current: pd.Series, reference: pd.Series) -> float:
    cur = current.value_counts(normalize=True)
    ref = reference.value_counts(normalize=True)
    keys = set(cur.index.astype(str)) | set(ref.index.astype(str))
    return float(sum(abs(float(cur.get(key, 0.0)) - float(ref.get(key, 0.0))) for key in keys) / 2.0)


def audit(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    frame = _load(root, args.pattern)
    errors: list[str] = []
    warnings: list[str] = []
    if frame.empty:
        errors.append("no_observation_rows")
    monthly_rows: list[dict[str, Any]] = []
    drift: dict[str, Any] = {}
    if not frame.empty:
        months = sorted(frame["month"].dropna().unique())
        for month, group in frame.groupby("month", dropna=False):
            row = {
                "month": str(month),
                "rows": int(len(group)),
                "net_pnl": float(pd.to_numeric(group.get("pnl"), errors="coerce").fillna(0.0).sum()),
            }
            for column in ("entry_ml_probability", "entry_model_confidence", "entry_school_ev_score_atr", "entry_school_ev_lcb_atr"):
                if column in group.columns:
                    row[f"{column}_mean"] = float(group[column].mean(skipna=True))
                    row[f"{column}_std"] = float(group[column].std(skipna=True) or 0.0)
            monthly_rows.append(row)
        if len(months) >= 2:
            latest = frame.loc[frame["month"] == months[-1]]
            reference = frame.loc[frame["month"] != months[-1]]
            if "entry_market_regime" in frame.columns:
                drift["market_regime_l1"] = _distribution_drift(latest["entry_market_regime"].astype(str), reference["entry_market_regime"].astype(str))
            for column in ("entry_ml_probability", "entry_model_confidence", "entry_school_ev_score_atr"):
                if column in frame.columns:
                    ref_std = float(reference[column].std(skipna=True) or 0.0)
                    drift[f"{column}_mean_z"] = (
                        float((latest[column].mean(skipna=True) - reference[column].mean(skipna=True)) / ref_std)
                        if ref_std > 1e-12
                        else 0.0
                    )
        if abs(float(drift.get("entry_school_ev_score_atr_mean_z", 0.0))) > 2.0:
            warnings.append("school_ev_score_mean_drift")
        if float(drift.get("market_regime_l1", 0.0)) > 0.30:
            warnings.append("market_regime_distribution_drift")
    run_id = f"production_observation_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    policy = {
        "pause_rules": [
            "MT5 parity drift unexplained -> pause deployment",
            "score mean z-score > 2 or score std collapse -> reduce risk/review",
            "market regime L1 drift > 0.30 -> reduce risk until fresh OOS",
            "daily loss or consecutive-loss threshold hit -> kill-switch",
            "unexpected output contamination or artifact health blocked -> no promotion",
        ],
        "weekly_review": ["PnL by regime", "EV residual drift", "execution slippage", "feature/score distribution", "model downgrade decision"],
    }
    report = {
        "schema_version": "production_observation_loop_audit_v1",
        "created_at": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "pattern": args.pattern,
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
        "monthly": monthly_rows,
        "drift": drift,
        "policy": policy,
        "output_dir": str(output_dir.resolve()),
    }
    (output_dir / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    lines = [
        f"# Production Observation Loop Audit {run_id}",
        "",
        f"- Status: {report['status']}",
        f"- Warnings: {', '.join(warnings) if warnings else 'none'}",
        "",
        "## Drift",
        "",
    ]
    for key, value in drift.items():
        lines.append(f"- {key}: {value:.6f}")
    lines.extend(["", "## Pause Rules", "", *[f"- {item}" for item in policy["pause_rules"]]])
    (output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit production observation loop signals from paper/live-style trade rows.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--pattern", required=True)
    args = parser.parse_args()
    report = audit(args)
    print(json.dumps({"output_dir": report["output_dir"], "status": report["status"], "warnings": report["warnings"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
