from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def _safe_float(value: Any) -> float:
    try:
        if value in {None, ""}:
            return 0.0
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def audit_readiness(matrix_path: Path, output_dir: Path) -> dict[str, Any]:
    matrix = _read_json(matrix_path, {})
    rows = list(matrix.get("rows", []) or [])
    reasons: list[str] = []
    if str(matrix.get("clean_room_verdict", "") or "") != "passed":
        reasons.append("clean_room_verdict_not_passed")
    if matrix.get("active_mutating_processes"):
        reasons.append("active_mutating_processes_present")
    if not rows:
        reasons.append("missing_matrix_rows")
    dirty_rows = [
        row
        for row in rows
        if str(row.get("integrity_verdict", "") or "") != "passed"
        or str(row.get("job_status", "") or "") not in {"finished", "completed"}
        or not bool(row.get("compare_exists", False))
    ]
    if dirty_rows:
        reasons.append(f"dirty_or_incomplete_rows:{len(dirty_rows)}")

    clean_rows = [row for row in rows if row not in dirty_rows]
    by_model: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = f"{row.get('model_id')}:{row.get('symbol')}:{row.get('timeframe')}:{row.get('stack_family')}"
        bucket = by_model.setdefault(
            key,
            {
                "windows": 0,
                "clean_windows": 0,
                "mt5_positive_windows": 0,
                "mt5_pf_ge_1_windows": 0,
                "pnl_sign_flip_windows": 0,
                "max_mt5_drawdown": 0.0,
            },
        )
        bucket["windows"] += 1
        if row in clean_rows:
            bucket["clean_windows"] += 1
        if _safe_float(row.get("mt5_net_pnl")) > 0.0:
            bucket["mt5_positive_windows"] += 1
        if _safe_float(row.get("mt5_profit_factor")) >= 1.0:
            bucket["mt5_pf_ge_1_windows"] += 1
        if "pnl_sign_flip" in list(row.get("risk_reasons", []) or []):
            bucket["pnl_sign_flip_windows"] += 1
        bucket["max_mt5_drawdown"] = max(bucket["max_mt5_drawdown"], _safe_float(row.get("mt5_max_drawdown")))

    weak_models = []
    for key, bucket in by_model.items():
        if bucket["clean_windows"] < 3:
            weak_models.append(f"{key}:clean_windows_lt_3")
        if bucket["mt5_positive_windows"] <= 0:
            weak_models.append(f"{key}:no_positive_mt5_window")
    if weak_models:
        reasons.append(f"insufficient_model_coverage:{len(weak_models)}")

    payload = {
        "schema_version": "regime_ev_filter_readiness_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "matrix_path": str(matrix_path.resolve()),
        "output_dir": str(output_dir.resolve()),
        "verdict": "passed" if not reasons else "blocked",
        "reasons": reasons,
        "dirty_row_count": len(dirty_rows),
        "clean_row_count": len(clean_rows),
        "model_coverage": by_model,
        "weak_models": weak_models,
        "required_next_data": [
            "clean c15 paired MT5 OOS matrix with no active mutating processes",
            "3 clean finished windows per model",
            "broker-realistic MT5 outcomes used as filter labels",
            "trade/session/regime features joined to outcomes before calibration",
        ],
        "proposed_filter_contract": {
            "target": "MT5 EV lower bound after costs, slippage, broker rejection, and drawdown stress",
            "accept_rule": "accept_signal only if EV_LCB_MT5 > 0 and regime drift/portfolio heat gates pass",
            "feature_blocks": [
                "market_regime_and_regime_drift",
                "volatility_spread_session_execution_context",
                "model_confidence_and_signal_direction",
                "Gann_Cowan_school_factor_pack",
                "school_EV_LCB_and_portfolio_heat",
                "recent_MT5_execution_acceptance_rate",
            ],
        },
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "readiness.json"
    report_path = output_dir / "REPORT.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    report_path.write_text(_render_report(payload), encoding="utf-8")
    payload["json_path"] = str(json_path.resolve())
    payload["report_path"] = str(report_path.resolve())
    return payload


def _render_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Regime-Aware EV Filter Readiness",
        "",
        f"- Matrix: `{payload.get('matrix_path')}`",
        f"- Verdict: `{payload.get('verdict')}`",
        f"- Clean rows: `{payload.get('clean_row_count')}`",
        f"- Dirty rows: `{payload.get('dirty_row_count')}`",
        "",
        "## Reasons",
        "",
    ]
    reasons = list(payload.get("reasons", []) or [])
    if reasons:
        lines.extend(f"- `{reason}`" for reason in reasons)
    else:
        lines.append("- none")
    lines.extend(["", "## Model Coverage", "", "| Model | Windows | Clean | MT5 positive | PF>=1 | Sign flips | Max MT5 DD |", "|---|---:|---:|---:|---:|---:|---:|"])
    for key, row in sorted(dict(payload.get("model_coverage", {}) or {}).items()):
        lines.append(
            f"| {key} | {row.get('windows', 0)} | {row.get('clean_windows', 0)} | "
            f"{row.get('mt5_positive_windows', 0)} | {row.get('mt5_pf_ge_1_windows', 0)} | "
            f"{row.get('pnl_sign_flip_windows', 0)} | {_safe_float(row.get('max_mt5_drawdown')):.2f} |"
        )
    lines.extend(
        [
            "",
            "## Filter Contract",
            "",
            f"- Target: `{payload.get('proposed_filter_contract', {}).get('target')}`",
            f"- Accept rule: `{payload.get('proposed_filter_contract', {}).get('accept_rule')}`",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit whether MT5 OOS evidence is ready for regime-aware EV filter calibration.")
    parser.add_argument("--matrix", required=True, help="Path to clean_oos parity summary.json.")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    payload = audit_readiness(Path(args.matrix).resolve(), Path(args.output_dir).resolve())
    print(json.dumps({"verdict": payload["verdict"], "report_path": payload["report_path"], "reasons": payload["reasons"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
