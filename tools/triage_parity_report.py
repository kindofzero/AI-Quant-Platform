from __future__ import annotations

import argparse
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


def triage(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    source = Path(args.compare_path).resolve()
    payload = _read_json(source)
    gate = dict(payload.get("parity_gate", {}) or {})
    signal_ok = (
        int(dict(payload.get("deltas", {}) or {}).get("row_count", 999999) or 0) == 0
        and all(int(value) == 0 for value in dict(payload.get("final_signal_count_delta", {}) or {}).values())
        and all(int(value) == 0 for value in dict(payload.get("director_signal_count_delta", {}) or {}).values())
    )
    py_stats = dict(payload.get("python_stats", {}) or {})
    mt5_stats = dict(payload.get("mt5_stats", {}) or {})
    execution_deltas = {
        "python_trades": float(py_stats.get("trades", 0.0) or 0.0),
        "mt5_trades": float(mt5_stats.get("trades", 0.0) or 0.0),
        "trade_delta": float(py_stats.get("trades", 0.0) or 0.0) - float(mt5_stats.get("trades", 0.0) or 0.0),
        "python_net_pnl": float(py_stats.get("net_pnl", 0.0) or 0.0),
        "mt5_net_pnl": float(mt5_stats.get("net_pnl", 0.0) or 0.0),
        "python_max_drawdown": float(py_stats.get("max_drawdown", 0.0) or 0.0),
        "mt5_max_drawdown": float(mt5_stats.get("max_drawdown", 0.0) or 0.0),
        "python_profit_factor": float(py_stats.get("profit_factor", 0.0) or 0.0),
        "mt5_profit_factor": float(mt5_stats.get("profit_factor", 0.0) or 0.0),
    }
    execution_ok = str(gate.get("verdict", "") or "").lower() == "passed"
    diagnosis = []
    if signal_ok and not execution_ok:
        diagnosis.append("signal_parity_passed_execution_parity_failed")
    if execution_deltas["mt5_trades"] > execution_deltas["python_trades"]:
        diagnosis.append("mt5_overtrades_relative_to_python")
    if execution_deltas["mt5_net_pnl"] < 0 < execution_deltas["python_net_pnl"]:
        diagnosis.append("pnl_sign_flip")
    if execution_deltas["mt5_max_drawdown"] > 25.0:
        diagnosis.append("mt5_drawdown_danger")
    run_id = f"parity_triage_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": "parity_triage_v1",
        "created_at": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "source_compare_path": str(source),
        "status": "blocked" if not execution_ok else "passed",
        "signal_parity_ok": signal_ok,
        "execution_parity_ok": execution_ok,
        "parity_gate": gate,
        "execution_deltas": execution_deltas,
        "diagnosis": diagnosis,
        "decision": "Do not promote. Investigate MT5 execution model: trade lifecycle, close-on-flat behavior, lot sizing, spread/slippage, EA signal replay semantics.",
        "output_dir": str(output_dir.resolve()),
    }
    (output_dir / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    lines = [
        f"# Parity Triage {run_id}",
        "",
        f"- Status: {report['status']}",
        f"- Signal parity ok: {signal_ok}",
        f"- Execution parity ok: {execution_ok}",
        f"- Diagnosis: {', '.join(diagnosis)}",
        "",
        "## Execution Deltas",
        "",
    ]
    for key, value in execution_deltas.items():
        lines.append(f"- {key}: {value}")
    lines.extend(["", "## Decision", "", f"- {report['decision']}"])
    (output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Classify Python/MT5 parity compare output into signal vs execution failure.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--compare-path", required=True)
    args = parser.parse_args()
    report = triage(args)
    print(json.dumps({"output_dir": report["output_dir"], "status": report["status"], "diagnosis": report["diagnosis"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
