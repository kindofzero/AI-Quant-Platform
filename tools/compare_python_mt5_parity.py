from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mt5_tester import MT5StrategyTesterBridge
from quality_gates import parity_gate


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _profit_factor(pnl: pd.Series) -> float:
    values = pd.to_numeric(pnl, errors="coerce").fillna(0.0)
    gains = float(values[values > 0].sum())
    losses = float(-values[values < 0].sum())
    if losses <= 0:
        return float("inf") if gains > 0 else 0.0
    return gains / losses


def _python_stats(trades_path: Path, equity_path: Path | None) -> dict[str, Any]:
    trades = pd.read_csv(trades_path) if trades_path and trades_path.exists() else pd.DataFrame()
    pnl = pd.to_numeric(trades.get("pnl", pd.Series(dtype=float)), errors="coerce").fillna(0.0)
    stats: dict[str, Any] = {
        "trades": int(len(trades)),
        "net_pnl": float(pnl.sum()),
        "win_rate": float((pnl > 0).mean()) if len(pnl) else 0.0,
        "profit_factor": float(_profit_factor(pnl)),
    }
    if equity_path and equity_path.exists():
        equity = pd.read_csv(equity_path)
        if "drawdown" in equity.columns:
            stats["max_drawdown"] = float(pd.to_numeric(equity["drawdown"], errors="coerce").max())
        elif "equity" in equity.columns:
            curve = pd.to_numeric(equity["equity"], errors="coerce").dropna()
            stats["max_drawdown"] = float(((curve.cummax() - curve) / curve.cummax()).max()) if len(curve) else 0.0
    return stats


def _mt5_stats_from_html(path: Path) -> dict[str, Any]:
    html = path.read_text(encoding="utf-16", errors="ignore")
    if "<html" not in html.lower() and "<table" not in html.lower():
        html = path.read_text(encoding="utf-8", errors="ignore")
    label_map = MT5StrategyTesterBridge._extract_report_label_map(html)
    if not label_map:
        raise RuntimeError(f"Could not parse MT5 report labels: {path}")
    profit_trades_text = MT5StrategyTesterBridge._lookup_report_metric(label_map, "profit_trades") or ""
    balance_drawdown_relative_text = MT5StrategyTesterBridge._lookup_report_metric(label_map, "balance_drawdown_relative") or ""
    return {
        "trades": MT5StrategyTesterBridge._parse_report_int(MT5StrategyTesterBridge._lookup_report_metric(label_map, "trades") or ""),
        "net_pnl": MT5StrategyTesterBridge._parse_report_float(MT5StrategyTesterBridge._lookup_report_metric(label_map, "net_pnl") or ""),
        "win_rate": (MT5StrategyTesterBridge._parse_report_percent(profit_trades_text) or 0.0) / 100.0,
        "profit_factor": MT5StrategyTesterBridge._parse_report_float(MT5StrategyTesterBridge._lookup_report_metric(label_map, "profit_factor") or ""),
        "max_drawdown": (MT5StrategyTesterBridge._parse_report_percent(balance_drawdown_relative_text) or 0.0) / 100.0,
        "report_file": str(path.resolve()),
    }


def _markdown(payload: dict[str, Any]) -> str:
    gate = dict(payload.get("parity_gate", {}) or {})
    deltas = dict(gate.get("deltas", {}) or {})
    lines = [
        "# Python vs MT5 Parity Report",
        "",
        f"- Created: `{payload.get('created_at')}`",
        f"- Verdict: `{gate.get('verdict')}`",
        f"- Python trades: `{payload.get('python_trades_path')}`",
        f"- MT5 source: `{payload.get('mt5_source_path')}`",
        "",
        "## Deltas",
        "",
        "| Metric | Delta |",
        "|---|---:|",
    ]
    for key, value in deltas.items():
        try:
            rendered = f"{float(value):.6f}"
        except Exception:
            rendered = str(value)
        lines.append(f"| {key} | {rendered} |")
    lines.extend(["", "## Errors", ""])
    errors = list(gate.get("errors", []) or [])
    lines.extend([f"- {item}" for item in errors] or ["- None"])
    lines.extend(["", "## Warnings", ""])
    warnings = list(gate.get("warnings", []) or [])
    lines.extend([f"- {item}" for item in warnings] or ["- None"])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare Python backtest CSV metrics against MT5 report/stat metrics.")
    parser.add_argument("--python-trades", required=True)
    parser.add_argument("--python-equity", default="")
    parser.add_argument("--mt5-report", default="")
    parser.add_argument("--mt5-json", default="")
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()
    python_trades = Path(args.python_trades).resolve()
    python_equity = Path(args.python_equity).resolve() if args.python_equity else None
    python_stats = _python_stats(python_trades, python_equity)
    mt5_source = ""
    if args.mt5_json:
        mt5_source = str(Path(args.mt5_json).resolve())
        mt5_payload = _read_json(Path(args.mt5_json), {})
        mt5_stats = dict(mt5_payload.get("tester_stats", mt5_payload.get("stats", mt5_payload)) or {})
    elif args.mt5_report:
        mt5_source = str(Path(args.mt5_report).resolve())
        mt5_stats = _mt5_stats_from_html(Path(args.mt5_report))
    else:
        raise ValueError("Pass --mt5-report or --mt5-json.")
    gate = parity_gate({"stats": python_stats}, {"stats": mt5_stats})
    payload = {
        "schema_version": "python_mt5_parity_compare_v1",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python_trades_path": str(python_trades),
        "python_equity_path": str(python_equity) if python_equity else "",
        "mt5_source_path": mt5_source,
        "python_stats": python_stats,
        "mt5_stats": mt5_stats,
        "parity_gate": gate,
    }
    output_dir = Path(args.output_dir).resolve() if args.output_dir else ROOT / "research" / "validation" / f"python_mt5_parity_{_utc_stamp()}"
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "parity_report.json"
    report_path = output_dir / "REPORT.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    report_path.write_text(_markdown(payload), encoding="utf-8")
    print(str(report_path.resolve()))
    print(str(json_path.resolve()))
    return 0 if gate.get("verdict") == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
