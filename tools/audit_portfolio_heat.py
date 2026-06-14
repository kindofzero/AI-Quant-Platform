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
        frame["source_path"] = str(path.resolve())
        frames.append(frame)
    if not frames:
        return pd.DataFrame()
    frame = pd.concat(frames, ignore_index=True, sort=False)
    frame["entry_time"] = pd.to_datetime(frame.get("entry_time"), errors="coerce", utc=True)
    frame["exit_time"] = pd.to_datetime(frame.get("exit_time"), errors="coerce", utc=True)
    for column in ("units", "entry_price", "pnl"):
        frame[column] = pd.to_numeric(frame.get(column), errors="coerce").fillna(0.0)
    frame["side_sign"] = frame.get("side", "").astype(str).str.upper().map({"BUY": 1.0, "SELL": -1.0}).fillna(0.0)
    frame["notional"] = frame["units"].abs() * frame["entry_price"].abs()
    return frame.dropna(subset=["entry_time", "exit_time"])


def _heat_timeline(frame: pd.DataFrame) -> pd.DataFrame:
    events: list[dict[str, Any]] = []
    for idx, row in frame.iterrows():
        notional = float(row["notional"])
        signed = float(row["side_sign"]) * notional
        symbol = str(row.get("symbol", "") or "")
        events.append({"time": row["entry_time"], "trade_id": idx, "symbol": symbol, "delta_abs": notional, "delta_signed": signed})
        events.append({"time": row["exit_time"], "trade_id": idx, "symbol": symbol, "delta_abs": -notional, "delta_signed": -signed})
    events_frame = pd.DataFrame(events).sort_values("time")
    if events_frame.empty:
        return events_frame
    rows: list[dict[str, Any]] = []
    active_by_symbol: dict[str, float] = {}
    signed_by_symbol: dict[str, float] = {}
    for time, group in events_frame.groupby("time", sort=True):
        for _, event in group.iterrows():
            symbol = str(event["symbol"])
            active_by_symbol[symbol] = active_by_symbol.get(symbol, 0.0) + float(event["delta_abs"])
            signed_by_symbol[symbol] = signed_by_symbol.get(symbol, 0.0) + float(event["delta_signed"])
            if abs(active_by_symbol[symbol]) < 1e-9:
                active_by_symbol.pop(symbol, None)
            if abs(signed_by_symbol.get(symbol, 0.0)) < 1e-9:
                signed_by_symbol.pop(symbol, None)
        total_abs = sum(abs(value) for value in active_by_symbol.values())
        total_signed = sum(signed_by_symbol.values())
        max_symbol_abs = max([abs(value) for value in active_by_symbol.values()] or [0.0])
        rows.append(
            {
                "time": time,
                "active_symbols": len(active_by_symbol),
                "total_abs_notional": total_abs,
                "total_signed_notional": total_signed,
                "max_symbol_abs_notional": max_symbol_abs,
                "symbol_concentration": float(max_symbol_abs / total_abs) if total_abs else 0.0,
            }
        )
    return pd.DataFrame(rows)


def audit(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    frame = _load(root, args.pattern)
    errors: list[str] = []
    warnings: list[str] = []
    if frame.empty:
        errors.append("no_trade_rows")
    timeline = _heat_timeline(frame) if not frame.empty else pd.DataFrame()
    symbol_pnl = frame.groupby("symbol")["pnl"].sum().sort_values(ascending=False).to_dict() if not frame.empty else {}
    monthly = frame.assign(month=frame["entry_time"].dt.strftime("%Y-%m")).groupby(["month", "symbol"])["pnl"].sum().unstack(fill_value=0.0) if not frame.empty else pd.DataFrame()
    corr = monthly.corr().round(4).to_dict() if len(monthly) >= 2 and monthly.shape[1] >= 2 else {}
    if not timeline.empty:
        if float(timeline["symbol_concentration"].max()) > 0.85:
            warnings.append("high_symbol_concentration")
        if int(timeline["active_symbols"].max()) < 2:
            warnings.append("no_real_multisymbol_overlap")
    run_id = f"portfolio_heat_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)
    timeline_path = output_dir / "portfolio_heat_timeline.csv"
    if not timeline.empty:
        timeline.to_csv(timeline_path, index=False)
    summary = {
        "schema_version": "portfolio_heat_audit_v1",
        "created_at": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        "pattern": args.pattern,
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
        "trade_rows": int(len(frame)),
        "symbols": sorted([str(item) for item in frame.get("symbol", pd.Series(dtype=str)).dropna().unique()]) if not frame.empty else [],
        "symbol_pnl": {str(k): float(v) for k, v in symbol_pnl.items()},
        "monthly_pnl_correlation": corr,
        "heat": {
            "peak_active_symbols": int(timeline["active_symbols"].max()) if not timeline.empty else 0,
            "peak_abs_notional": float(timeline["total_abs_notional"].max()) if not timeline.empty else 0.0,
            "peak_signed_notional": float(timeline["total_signed_notional"].abs().max()) if not timeline.empty else 0.0,
            "peak_symbol_concentration": float(timeline["symbol_concentration"].max()) if not timeline.empty else 0.0,
        },
        "artifact_paths": {"output_dir": str(output_dir.resolve()), "timeline_path": str(timeline_path.resolve()) if not timeline.empty else ""},
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    lines = [
        f"# Portfolio Heat Audit {run_id}",
        "",
        f"- Status: {summary['status']}",
        f"- Trade rows: {summary['trade_rows']}",
        f"- Symbols: {', '.join(summary['symbols'])}",
        f"- Peak active symbols: {summary['heat']['peak_active_symbols']}",
        f"- Peak abs notional: {summary['heat']['peak_abs_notional']:.2f}",
        f"- Peak symbol concentration: {summary['heat']['peak_symbol_concentration']:.4f}",
        "",
        "## Symbol PnL",
        "",
    ]
    for symbol, pnl in summary["symbol_pnl"].items():
        lines.append(f"- {symbol}: {pnl:.6f}")
    lines.extend(["", "## Next Risk Governor Rules", "", "- cap total heat, cap same-side heat, cap per-symbol heat, throttle under correlated drawdown."])
    (output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit portfolio heat and multisymbol exposure from trade CSVs.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--pattern", required=True)
    args = parser.parse_args()
    report = audit(args)
    print(json.dumps({"output_dir": report["artifact_paths"]["output_dir"], "status": report["status"], "warnings": report["warnings"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
