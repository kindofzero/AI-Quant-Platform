from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def _profit_factor(pnl: pd.Series) -> float:
    values = pd.to_numeric(pnl, errors="coerce").fillna(0.0)
    gross_profit = float(values[values > 0].sum())
    gross_loss = abs(float(values[values < 0].sum()))
    if gross_loss <= 0:
        return float("inf") if gross_profit > 0 else 0.0
    return gross_profit / gross_loss


def _load_trades(root: Path, pattern: str, score_column: str) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in sorted((root / "outputs").glob(pattern)):
        frame = pd.read_csv(path)
        if frame.empty or score_column not in frame.columns:
            continue
        frame["source_path"] = str(path.resolve())
        frame["source_name"] = path.name
        frames.append(frame)
    if not frames:
        return pd.DataFrame()
    dataset = pd.concat(frames, ignore_index=True, sort=False)
    for column in ("pnl", "units", "entry_atr"):
        dataset[column] = pd.to_numeric(dataset.get(column), errors="coerce")
    dataset[score_column] = pd.to_numeric(dataset[score_column], errors="coerce")
    atr_dollar = dataset["units"].abs() * dataset["entry_atr"].abs()
    dataset["target_return_atr"] = np.where(atr_dollar > 0, dataset["pnl"] / atr_dollar, np.nan)
    dataset["month"] = pd.to_datetime(dataset.get("entry_time"), errors="coerce", utc=True).dt.strftime("%Y-%m")
    dataset = dataset.replace([np.inf, -np.inf], np.nan).dropna(subset=["target_return_atr", score_column])
    return dataset


def _group_residual_quantile(dataset: pd.DataFrame, *, score_column: str, group_column: str, q: float, min_group_rows: int) -> pd.Series:
    residual = (dataset["target_return_atr"].astype(float) - dataset[score_column].astype(float)).abs()
    global_q = float(residual.quantile(q)) if residual.notna().any() else 0.0
    groups = dataset[group_column].astype(str).fillna("unknown") if group_column in dataset.columns else pd.Series("global", index=dataset.index)
    result = pd.Series(global_q, index=dataset.index, dtype=float)
    for value, idx in groups.groupby(groups).groups.items():
        group_residual = residual.loc[idx].dropna()
        if len(group_residual) < min_group_rows:
            continue
        result.loc[idx] = float(group_residual.quantile(q))
    return result.fillna(global_q)


def _gate_metrics(frame: pd.DataFrame, gate: pd.Series) -> dict[str, Any]:
    subset = frame.loc[gate].copy()
    pnl = pd.to_numeric(subset.get("pnl", pd.Series(dtype=float)), errors="coerce").fillna(0.0)
    return {
        "coverage": float(gate.mean()) if len(gate) else 0.0,
        "rows": int(len(subset)),
        "net_pnl": float(pnl.sum()),
        "mean_return_atr": float(subset["target_return_atr"].mean()) if len(subset) else 0.0,
        "profit_factor": _profit_factor(pnl),
        "win_rate": float((pnl > 0).mean()) if len(pnl) else 0.0,
    }


def audit(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    score_column = str(args.score_column)
    dataset = _load_trades(root, args.pattern, score_column)
    if dataset.empty:
        raise ValueError("No trade rows found with the requested score column.")

    group_column = str(args.group_column)
    residual_q = _group_residual_quantile(
        dataset,
        score_column=score_column,
        group_column=group_column,
        q=float(args.residual_quantile),
        min_group_rows=int(args.min_group_rows),
    )
    for stress in args.cost_stress_atr:
        token = str(stress).replace(".", "_")
        dataset[f"ev_lcb_q{int(float(args.residual_quantile)*100)}_cost_{token}"] = (
            dataset[score_column].astype(float) - residual_q - float(stress)
        )

    base_pnl = pd.to_numeric(dataset["pnl"], errors="coerce").fillna(0.0)
    baseline = {
        "rows": int(len(dataset)),
        "net_pnl": float(base_pnl.sum()),
        "mean_return_atr": float(dataset["target_return_atr"].mean()),
        "profit_factor": _profit_factor(base_pnl),
        "win_rate": float((base_pnl > 0).mean()) if len(base_pnl) else 0.0,
    }
    stress_reports: list[dict[str, Any]] = []
    for stress in args.cost_stress_atr:
        token = str(stress).replace(".", "_")
        column = f"ev_lcb_q{int(float(args.residual_quantile)*100)}_cost_{token}"
        gate = dataset[column] > 0.0
        monthly = []
        for month, group in dataset.groupby("month", dropna=False):
            month_gate = gate.loc[group.index]
            metrics = _gate_metrics(group, month_gate)
            metrics["month"] = str(month)
            monthly.append(metrics)
        stress_reports.append(
            {
                "cost_stress_atr": float(stress),
                "lcb_column": column,
                "gate": _gate_metrics(dataset, gate),
                "monthly": monthly,
            }
        )

    run_id = f"ev_lcb_audit_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    dataset_path = output_dir / "ev_lcb_dataset.csv"
    report_path = output_dir / "REPORT.md"
    summary_path = output_dir / "summary.json"
    dataset.to_csv(dataset_path, index=False)
    report = {
        "schema_version": "ev_lower_bound_audit_v1",
        "created_at": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "pattern": args.pattern,
        "score_column": score_column,
        "group_column": group_column,
        "residual_quantile": float(args.residual_quantile),
        "min_group_rows": int(args.min_group_rows),
        "baseline": baseline,
        "stress_reports": stress_reports,
        "artifact_paths": {
            "output_dir": str(output_dir.resolve()),
            "dataset_path": str(dataset_path.resolve()),
            "report_path": str(report_path.resolve()),
            "summary_path": str(summary_path.resolve()),
        },
    }
    summary_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    lines = [
        f"# EV Lower-Bound Audit {run_id}",
        "",
        f"- Pattern: `{args.pattern}`",
        f"- Score: `{score_column}`",
        f"- Residual group: `{group_column}`",
        f"- Residual quantile: {float(args.residual_quantile):.2f}",
        "",
        "## Baseline",
        "",
        f"- Rows: {baseline['rows']}",
        f"- Net PnL: {baseline['net_pnl']:.6f}",
        f"- PF: {baseline['profit_factor']:.6f}",
        f"- Mean return ATR: {baseline['mean_return_atr']:.6f}",
        "",
        "## LCB Stress Gates",
        "",
        "| Cost ATR | Coverage | Rows | Net PnL | PF | Win Rate | Mean Return ATR |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in stress_reports:
        gate = item["gate"]
        lines.append(
            f"| {item['cost_stress_atr']:.4f} | {gate['coverage']:.4f} | {gate['rows']} | "
            f"{gate['net_pnl']:.6f} | {gate['profit_factor']:.6f} | {gate['win_rate']:.4f} | {gate['mean_return_atr']:.6f} |"
        )
    lines.extend(["", "## Interpretation", "", "- The gate is deployable only if coverage is not degenerate and stressed PF/mean return remain robust across months.", "- This is an audit layer; it does not alter live risk until wired into the runtime policy."])
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit EV lower-bound gates with residual quantiles and cost stress.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--pattern", required=True)
    parser.add_argument("--score-column", default="entry_school_ev_score_atr")
    parser.add_argument("--group-column", default="entry_market_regime")
    parser.add_argument("--residual-quantile", type=float, default=0.80)
    parser.add_argument("--min-group-rows", type=int, default=50)
    parser.add_argument("--cost-stress-atr", type=float, nargs="+", default=[0.0, 0.02, 0.05, 0.10])
    args = parser.parse_args()
    report = audit(args)
    print(json.dumps({"output_dir": report["artifact_paths"]["output_dir"], "rows": report["baseline"]["rows"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
