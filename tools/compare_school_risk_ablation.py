from __future__ import annotations

import argparse
import json
import math
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _utc_now() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _max_drawdown(equity: pd.Series) -> float:
    values = pd.to_numeric(equity, errors="coerce").dropna()
    if values.empty:
        return 0.0
    peak = values.cummax()
    dd = (peak - values) / peak.replace(0, pd.NA)
    return float(dd.max(skipna=True) or 0.0)


def _profit_factor(pnl: pd.Series) -> float:
    values = pd.to_numeric(pnl, errors="coerce").fillna(0.0)
    gross_profit = float(values[values > 0].sum())
    gross_loss = abs(float(values[values < 0].sum()))
    if gross_loss <= 0:
        return math.inf if gross_profit > 0 else 0.0
    return gross_profit / gross_loss


def _trade_metrics(path: Path) -> dict[str, Any]:
    frame = pd.read_csv(path)
    pnl = pd.to_numeric(frame.get("pnl", pd.Series(dtype=float)), errors="coerce").fillna(0.0)
    equity = pd.to_numeric(frame.get("equity", pd.Series(dtype=float)), errors="coerce")
    school_score = pd.to_numeric(frame.get("entry_school_ev_score_atr", pd.Series(dtype=float)), errors="coerce")
    school_lcb = pd.to_numeric(frame.get("entry_school_ev_lcb_atr", pd.Series(dtype=float)), errors="coerce")
    multiplier = pd.to_numeric(frame.get("entry_school_risk_multiplier", pd.Series(dtype=float)), errors="coerce")
    non_zero_lot = pd.to_numeric(frame.get("lot_size", pd.Series(dtype=float)), errors="coerce").fillna(0.0) > 0

    return {
        "path": str(path.resolve()),
        "trades": int(len(frame)),
        "active_trades": int(non_zero_lot.sum()),
        "net_pnl": float(pnl.sum()),
        "final_equity": float(equity.dropna().iloc[-1]) if not equity.dropna().empty else float("nan"),
        "max_drawdown": _max_drawdown(equity),
        "profit_factor": _profit_factor(pnl),
        "win_rate": float((pnl > 0).sum() / len(pnl)) if len(pnl) else 0.0,
        "school_score_std": float(school_score.std(skipna=True) or 0.0),
        "school_lcb_std": float(school_lcb.std(skipna=True) or 0.0),
        "school_multiplier_std": float(multiplier.std(skipna=True) or 0.0),
        "school_multiplier_counts": {
            str(key): int(value)
            for key, value in multiplier.round(6).value_counts(dropna=False).sort_index().items()
        },
    }


def _result_payload(result: dict[str, Any]) -> dict[str, Any]:
    payload = result.get("payload")
    return payload if isinstance(payload, dict) else {}


def _expected_trade_path(root: Path, payload: dict[str, Any]) -> Path:
    return root / "outputs" / (
        f"backtest_{payload.get('expected_model_id')}_"
        f"evoff_c10_schoolrisk_{payload.get('school_risk_multiplier')}_"
        f"{payload.get('stack_family')}_{payload.get('symbol')}_{payload.get('timeframe')}_"
        f"{str(payload.get('start_date')).replace('-', '')}_{str(payload.get('end_date')).replace('-', '')}_trades.csv"
    )


def _expected_trade_candidates(root: Path, payload: dict[str, Any]) -> list[Path]:
    exact = _expected_trade_path(root, payload)
    mode = str(payload.get("school_risk_multiplier", "") or "")
    if mode == "on":
        pattern = (
            f"backtest_{payload.get('expected_model_id')}_"
            f"evoff_c10_schoolrisk_on*_{payload.get('stack_family')}_{payload.get('symbol')}_{payload.get('timeframe')}_"
            f"{str(payload.get('start_date')).replace('-', '')}_{str(payload.get('end_date')).replace('-', '')}_trades.csv"
        )
        return [exact, *sorted((root / "outputs").glob(pattern), key=lambda item: item.stat().st_mtime_ns if item.exists() else 0, reverse=True)]
    return [exact]


def _request_payload(result: dict[str, Any], request_path: Path) -> dict[str, Any]:
    nested = _result_payload(result).get("request")
    if isinstance(nested, dict) and isinstance(nested.get("payload"), dict):
        return nested["payload"]
    request = _read_json(request_path)
    payload = request.get("payload")
    return payload if isinstance(payload, dict) else {}


def build_report(*, root: Path, plan_path: Path) -> dict[str, Any]:
    plan = _read_json(plan_path)
    jobs_root = root / ".runtime" / "jobs"
    rows: list[dict[str, Any]] = []

    for job in plan.get("jobs", []):
        if not isinstance(job, dict):
            continue
        job_id = str(job.get("job_id", "") or "")
        if not job_id:
            continue
        result_path = jobs_root / f"{job_id}_result.json"
        request_path = jobs_root / f"{job_id}_request.json"
        result = _read_json(result_path)
        process_payload = _result_payload(result)
        request_payload = _request_payload(result, request_path)
        changed_outputs = process_payload.get("changed_outputs") or []
        score_reports = process_payload.get("score_distribution_reports") or []
        expected_candidates = _expected_trade_candidates(root, request_payload)
        expected_names = {path.name for path in expected_candidates}
        trade_paths = [
            Path(item.get("path", ""))
            for item in changed_outputs
            if (
                isinstance(item, dict)
                and str(item.get("path", "")).endswith("_trades.csv")
                and Path(str(item.get("path", ""))).name in expected_names
            )
        ]
        if not trade_paths:
            trade_paths = [path for path in expected_candidates if path.exists()][:1]
        metrics = _trade_metrics(trade_paths[0]) if trade_paths and trade_paths[0].exists() else {}
        rows.append(
            {
                "job_id": job_id,
                "status": result.get("status"),
                "process_returncode": process_payload.get("returncode"),
                "model_id": request_payload.get("expected_model_id"),
                "symbol": request_payload.get("symbol"),
                "timeframe": request_payload.get("timeframe"),
                "stack_family": request_payload.get("stack_family"),
                "start_date": request_payload.get("start_date"),
                "end_date": request_payload.get("end_date"),
                "regime_ev_filter": request_payload.get("regime_ev_filter"),
                "school_risk_multiplier": request_payload.get("school_risk_multiplier"),
                "ablation": request_payload.get("ablation"),
                "score_gate_verdicts": [item.get("verdict") for item in score_reports if isinstance(item, dict)],
                "score_gate_errors": [
                    error
                    for item in score_reports
                    if isinstance(item, dict)
                    for error in (item.get("errors") or [])
                ],
                "contamination_warnings": process_payload.get("contamination_warnings") or [],
                "unexpected_outputs": process_payload.get("unexpected_outputs") or [],
                **metrics,
            }
        )

    frame = pd.DataFrame(rows)
    comparisons: list[dict[str, Any]] = []
    if not frame.empty:
        key_cols = ["model_id", "symbol", "timeframe", "start_date", "end_date", "regime_ev_filter"]
        for key, group in frame.groupby(key_cols, dropna=False):
            by_mode = {str(row["school_risk_multiplier"]): row for _, row in group.iterrows()}
            if "on" not in by_mode or "off" not in by_mode:
                continue
            on = by_mode["on"]
            off = by_mode["off"]
            comparisons.append(
                {
                    **dict(zip(key_cols, key)),
                    "on_net_pnl": float(on.get("net_pnl", float("nan"))),
                    "off_net_pnl": float(off.get("net_pnl", float("nan"))),
                    "delta_net_pnl": float(on.get("net_pnl", float("nan")) - off.get("net_pnl", float("nan"))),
                    "on_profit_factor": float(on.get("profit_factor", float("nan"))),
                    "off_profit_factor": float(off.get("profit_factor", float("nan"))),
                    "delta_profit_factor": float(on.get("profit_factor", float("nan")) - off.get("profit_factor", float("nan"))),
                    "on_max_drawdown": float(on.get("max_drawdown", float("nan"))),
                    "off_max_drawdown": float(off.get("max_drawdown", float("nan"))),
                    "delta_max_drawdown": float(on.get("max_drawdown", float("nan")) - off.get("max_drawdown", float("nan"))),
                    "on_score_std": float(on.get("school_score_std", float("nan"))),
                    "off_score_std": float(off.get("school_score_std", float("nan"))),
                }
            )

    output_dir = root / "research" / "validation" / f"school_risk_ablation_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": "school_risk_ablation_report_v1",
        "created_at": _utc_now(),
        "plan_path": str(plan_path.resolve()),
        "job_count": len(rows),
        "rows": rows,
        "comparisons": comparisons,
        "output_dir": str(output_dir.resolve()),
    }
    (output_dir / "school_risk_ablation_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    md = [
        "# School Risk Ablation Report",
        "",
        f"- Plan: `{plan_path}`",
        f"- Jobs summarized: {len(rows)}",
        f"- Paired comparisons: {len(comparisons)}",
        "",
        "## Comparisons",
        "",
        "| Model | Symbol | Window | dPnL ON-OFF | dPF ON-OFF | dDD ON-OFF | ON score std |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for item in comparisons:
        md.append(
            "| {model_id} | {symbol} | {start_date}..{end_date} | {delta_net_pnl:.6f} | "
            "{delta_profit_factor:.6f} | {delta_max_drawdown:.6f} | {on_score_std:.6f} |".format(**item)
        )
    md.extend(["", "## Notes", "", "- Negative dDD means school-risk ON reduced drawdown.", "- This report is Python-only unless MT5 parity is attached separately."])
    (output_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize clean OOS school-risk ON/OFF ablation jobs.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--plan-path", required=True)
    args = parser.parse_args()
    report = build_report(root=Path(args.root).resolve(), plan_path=Path(args.plan_path).resolve())
    print(json.dumps({"output_dir": report["output_dir"], "job_count": report["job_count"], "comparisons": len(report["comparisons"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
