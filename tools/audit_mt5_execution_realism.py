from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text(path: Path) -> str:
    candidates: list[str] = []
    for encoding in ("utf-16", "utf-8", "cp1251"):
        try:
            text = path.read_text(encoding=encoding, errors="ignore")
            candidates.append(text)
        except Exception:
            continue
    if not candidates:
        return path.read_text(encoding="utf-8", errors="ignore")
    return max(candidates, key=lambda item: (item.count("SignalReplayEA"), item.count("Tester"), len(item)))


def _latest_signal_chunk(text: str) -> str:
    marker = "SignalReplayEA: loaded "
    position = text.rfind(marker)
    return text[position:] if position >= 0 else text


def _count_log_events(log_path: Path | None) -> dict[str, Any]:
    if not log_path or not log_path.exists():
        return {
            "log_path": str(log_path) if log_path else "",
            "opened": 0,
            "closed_on_flip": 0,
            "fixed_lot_reduced": 0,
            "failed_market_orders": 0,
            "market_closed_events": 0,
            "margin_min_lot_skips": 0,
            "entry_blocked": 0,
            "sample_failures": [],
            "sample_volume_reductions": [],
        }
    chunk = _latest_signal_chunk(_read_text(log_path))
    lines = chunk.splitlines()
    failures = [
        line.strip()
        for line in lines
        if "failed market" in line or "market closed" in line or "entry skipped" in line or "entry blocked" in line
    ]
    reductions = [line.strip() for line in lines if "fixed lot reduced" in line]
    return {
        "log_path": str(log_path.resolve()),
        "opened": sum("SignalReplayEA: opened" in line for line in lines),
        "closed_on_flip": sum("closed position" in line and "signal flip" in line for line in lines),
        "fixed_lot_reduced": len(reductions),
        "failed_market_orders": sum("failed market" in line for line in lines),
        "market_closed_events": sum("Market closed" in line or "market closed" in line for line in lines),
        "margin_min_lot_skips": sum("entry skipped because minimum lot" in line for line in lines),
        "entry_blocked": sum("entry blocked" in line for line in lines),
        "sample_failures": failures[:12],
        "sample_volume_reductions": reductions[:12],
    }


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _metric_block(compare: dict[str, Any]) -> dict[str, Any]:
    py = dict(compare.get("python_stats", {}) or {})
    mt5 = dict(compare.get("mt5_stats", {}) or {})
    deltas = dict(compare.get("deltas", {}) or compare.get("parity_gate", {}).get("deltas", {}) or {})
    py_pnl = _safe_float(py.get("net_pnl"))
    mt5_pnl = _safe_float(mt5.get("net_pnl"))
    py_trades = _safe_float(py.get("trades"))
    mt5_trades = _safe_float(mt5.get("trades"))
    return {
        "label": str(compare.get("label", "")),
        "symbol": str(compare.get("symbol", "")),
        "timeframe": str(compare.get("timeframe", "")),
        "python_trades": py_trades,
        "mt5_trades": mt5_trades,
        "trade_gap": py_trades - mt5_trades,
        "python_net_pnl": py_pnl,
        "mt5_net_pnl": mt5_pnl,
        "pnl_gap": py_pnl - mt5_pnl,
        "pnl_sign_flip": py_pnl > 0.0 and mt5_pnl < 0.0,
        "python_profit_factor": _safe_float(py.get("profit_factor")),
        "mt5_profit_factor": _safe_float(mt5.get("profit_factor")),
        "python_max_drawdown": _safe_float(py.get("max_drawdown")),
        "mt5_max_drawdown": _safe_float(mt5.get("max_drawdown")),
        "signal_count_delta": compare.get("final_signal_count_delta", {}),
        "director_signal_count_delta": compare.get("director_signal_count_delta", {}),
        "parity_verdict": compare.get("parity_gate", {}).get("verdict", ""),
        "parity_warnings": compare.get("parity_gate", {}).get("warnings", []),
        "raw_deltas": deltas,
    }


def _verdict(metrics: dict[str, Any], log_events: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    if metrics["signal_count_delta"] and any(int(v) != 0 for v in metrics["signal_count_delta"].values()):
        reasons.append("signal_count_mismatch")
    if abs(_safe_float(metrics["trade_gap"])) > 3.0:
        reasons.append("execution_trade_count_gap")
    if metrics["pnl_sign_flip"]:
        reasons.append("pnl_sign_flip_after_broker_execution")
    if _safe_float(log_events.get("fixed_lot_reduced")) > 0:
        reasons.append("margin_volume_reductions")
    if _safe_float(log_events.get("market_closed_events")) > 0:
        reasons.append("market_closed_rejected_entries")
    if _safe_float(metrics.get("mt5_max_drawdown")) > 25.0 or _safe_float(metrics.get("mt5_max_drawdown")) > 0.25:
        reasons.append("mt5_drawdown_danger")
    if not reasons:
        return {"status": "passed", "deployable": True, "reasons": []}
    return {"status": "blocked", "deployable": False, "reasons": reasons}


def _markdown(payload: dict[str, Any]) -> str:
    metrics = payload["metrics"]
    log_events = payload["log_events"]
    verdict = payload["verdict"]
    lines = [
        "# MT5 Execution Realism Audit",
        "",
        f"- Created: `{payload['created_at']}`",
        f"- Status: `{verdict['status']}`",
        f"- Label: `{metrics['label']}`",
        f"- Compare: `{payload['compare_path']}`",
        f"- Tester log: `{log_events.get('log_path', '')}`",
        "",
        "## Core Gap",
        "",
        "| Metric | Python | MT5 | Gap |",
        "|---|---:|---:|---:|",
        f"| Trades | {metrics['python_trades']:.0f} | {metrics['mt5_trades']:.0f} | {metrics['trade_gap']:.0f} |",
        f"| Net PnL | {metrics['python_net_pnl']:.6f} | {metrics['mt5_net_pnl']:.6f} | {metrics['pnl_gap']:.6f} |",
        f"| Profit factor | {metrics['python_profit_factor']:.6f} | {metrics['mt5_profit_factor']:.6f} | {(metrics['python_profit_factor'] - metrics['mt5_profit_factor']):.6f} |",
        f"| Max drawdown | {metrics['python_max_drawdown']:.6f} | {metrics['mt5_max_drawdown']:.6f} | {(metrics['python_max_drawdown'] - metrics['mt5_max_drawdown']):.6f} |",
        "",
        "## Broker Events",
        "",
        f"- Opened trades in EA log: `{log_events.get('opened')}`",
        f"- Closed on flip: `{log_events.get('closed_on_flip')}`",
        f"- Volume reductions: `{log_events.get('fixed_lot_reduced')}`",
        f"- Failed market orders: `{log_events.get('failed_market_orders')}`",
        f"- Market closed events: `{log_events.get('market_closed_events')}`",
        f"- Margin min-lot skips: `{log_events.get('margin_min_lot_skips')}`",
        "",
        "## Verdict Reasons",
        "",
    ]
    lines.extend([f"- {reason}" for reason in verdict.get("reasons", [])] or ["- None"])
    if log_events.get("sample_failures"):
        lines.extend(["", "## Failure Samples", ""])
        lines.extend([f"- `{line[:240]}`" for line in log_events["sample_failures"]])
    if log_events.get("sample_volume_reductions"):
        lines.extend(["", "## Volume Reduction Samples", ""])
        lines.extend([f"- `{line[:240]}`" for line in log_events["sample_volume_reductions"]])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit why Python signal replay and MT5 tester execution diverge.")
    parser.add_argument("--compare-path", required=True)
    parser.add_argument("--tester-log", default="")
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()

    compare_path = Path(args.compare_path).resolve()
    log_path = Path(args.tester_log).resolve() if args.tester_log else None
    compare = _read_json(compare_path)
    metrics = _metric_block(compare)
    log_events = _count_log_events(log_path)
    payload = {
        "schema_version": "mt5_execution_realism_audit_v1",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "compare_path": str(compare_path),
        "metrics": metrics,
        "log_events": log_events,
        "verdict": _verdict(metrics, log_events),
    }
    output_dir = Path(args.output_dir).resolve() if args.output_dir else ROOT / "research" / "validation" / f"mt5_execution_realism_{_utc_stamp()}"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "audit.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    (output_dir / "REPORT.md").write_text(_markdown(payload), encoding="utf-8")
    print(json.dumps({"output_dir": str(output_dir), "status": payload["verdict"]["status"], "reasons": payload["verdict"]["reasons"]}, indent=2))
    return 0 if payload["verdict"]["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
