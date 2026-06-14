from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backtester import Backtester
from config import load_config
from main import TradingApplication


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
        if np.isfinite(number):
            return number
    except Exception:
        pass
    return default


def _safe_stat(stats: dict[str, Any], key: str) -> float:
    return _safe_float(stats.get(key), 0.0)


def _direction_from_prepared(frame: pd.DataFrame) -> pd.Series:
    if frame.empty:
        return pd.Series(dtype=int)
    if "primary_signal" in frame.columns:
        signal = pd.to_numeric(frame["primary_signal"], errors="coerce").fillna(0.0)
        direction = np.sign(signal).astype(int)
    else:
        close = pd.to_numeric(frame.get("close", pd.Series(0.0, index=frame.index)), errors="coerce").fillna(0.0)
        ema_fast = pd.to_numeric(frame.get("ema_21", close.ewm(span=21, adjust=False).mean()), errors="coerce")
        ema_slow = pd.to_numeric(frame.get("ema_55", close.ewm(span=55, adjust=False).mean()), errors="coerce")
        direction = np.sign(ema_fast - ema_slow).astype(int)
    return pd.Series(direction, index=frame.index, dtype=int)


def _align_direction(source: pd.Series, target_index: pd.Index) -> pd.Series:
    if source.empty:
        return pd.Series(0, index=target_index, dtype=int)
    aligned = source.sort_index().reindex(target_index, method="ffill").fillna(0)
    return pd.to_numeric(aligned, errors="coerce").fillna(0).astype(int)


def apply_top_down_gate(
    scored: pd.DataFrame,
    context_frames: dict[str, pd.DataFrame],
    signal_engine: Any,
    *,
    required_timeframes: tuple[str, ...] = ("D1", "H4", "H1"),
    enabled: bool = True,
    mode: str = "soft",
    min_agreement: int = 2,
) -> pd.DataFrame:
    gated = scored.copy()
    mode = str(mode or "soft").strip().lower()
    if mode not in {"audit", "soft", "strict", "disabled", "off"}:
        mode = "soft"
    if mode in {"disabled", "off"}:
        enabled = False
    min_agreement = max(1, min(int(min_agreement or 1), max(len(required_timeframes), 1)))
    final_signal = pd.to_numeric(gated.get("final_signal", pd.Series(0, index=gated.index)), errors="coerce").fillna(0).astype(int)
    active = final_signal != 0
    aligned_columns: list[str] = []
    available_count = pd.Series(0, index=gated.index, dtype=int)
    agreement_count = pd.Series(0, index=gated.index, dtype=int)

    for timeframe in required_timeframes:
        raw = context_frames.get(timeframe.upper())
        column = f"top_down_{timeframe.upper()}_direction"
        if raw is None or raw.empty:
            gated[column] = 0
        else:
            try:
                prepared = signal_engine.prepare_market_data(raw.copy())
                gated[column] = _align_direction(_direction_from_prepared(prepared), gated.index)
                available_count = available_count + 1
            except Exception:
                gated[column] = 0
        aligned_columns.append(column)

    for column in aligned_columns:
        agreement_count = agreement_count + pd.to_numeric(gated[column], errors="coerce").fillna(0).astype(int).eq(final_signal).astype(int)

    required_count = len(required_timeframes)
    if mode == "strict":
        agreement = (available_count >= required_count) & (agreement_count >= required_count)
    else:
        agreement = (available_count >= min_agreement) & (agreement_count >= min_agreement)
    insufficient_context = active & (available_count < (required_count if mode == "strict" else min_agreement))
    disagreement = active & ~agreement & ~insufficient_context
    blocked = bool(enabled) & active & (disagreement | (insufficient_context & (mode == "strict")))
    reason = pd.Series("", index=gated.index, dtype=object).mask(insufficient_context, "insufficient_top_down_context").mask(disagreement, "top_down_disagreement")
    gated["top_down_gate_enabled"] = bool(enabled)
    gated["top_down_gate_mode"] = mode
    gated["top_down_gate_required_timeframes"] = ",".join(required_timeframes)
    gated["top_down_gate_min_agreement"] = min_agreement
    gated["top_down_gate_available_count"] = available_count.astype(int)
    gated["top_down_gate_agreement_count"] = agreement_count.astype(int)
    gated["top_down_gate_aligned"] = agreement.astype(bool)
    gated["top_down_gate_blocked"] = blocked.astype(bool)
    gated["top_down_gate_reason"] = np.where((reason.astype(str) != "") & active, reason, "")
    gated["top_down_gate_original_signal"] = final_signal.astype(int)
    if bool(enabled) and mode != "audit":
        gated["final_signal"] = np.where(blocked, 0, final_signal).astype(int)
    return gated


def _summarize(name: str, stats: dict[str, Any], signal_frame: pd.DataFrame) -> dict[str, Any]:
    active = pd.to_numeric(signal_frame.get("final_signal", pd.Series(dtype=float)), errors="coerce").fillna(0).astype(int) != 0
    blocked = signal_frame.get("top_down_gate_blocked", pd.Series(False, index=signal_frame.index))
    return {
        "scenario": name,
        "signals": int(active.sum()),
        "top_down_blocked_signals": int(pd.Series(blocked).astype(bool).sum()),
        "trades": int(_safe_stat(stats, "trades")),
        "win_rate": _safe_stat(stats, "win_rate"),
        "win_rate_pct": round(_safe_stat(stats, "win_rate") * 100.0, 2),
        "net_pnl": round(_safe_stat(stats, "net_pnl"), 2),
        "profit_factor": round(_safe_stat(stats, "profit_factor"), 4),
        "max_drawdown": _safe_stat(stats, "max_drawdown"),
        "max_drawdown_pct": round(_safe_stat(stats, "max_drawdown") * 100.0, 2),
        "score": round(_safe_stat(stats, "score"), 2),
    }


def _markdown(payload: dict[str, Any]) -> str:
    rows = list(payload.get("rows", []) or [])
    lines = [
        "# Top-Down Gate Impact Audit",
        "",
        f"- Created: `{payload.get('created_at')}`",
        f"- Symbol/timeframe: `{payload.get('symbol')} {payload.get('timeframe')}`",
        f"- Period: `{payload.get('start_date') or '-'}..{payload.get('end_date') or '-'}`",
        f"- Model status: `{payload.get('model_status_path') or '-'}`",
        f"- Gate: `{dict(payload.get('settings', {}) or {}).get('top_down_gate_enabled')}` | mode `{dict(payload.get('settings', {}) or {}).get('top_down_gate_mode')}` | TFs `{','.join(dict(payload.get('settings', {}) or {}).get('required_timeframes', []) or [])}`",
        "",
        "| Scenario | Signals | Blocked | Trades | WR | PF | DD | Net PnL | Score |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {scenario} | {signals} | {top_down_blocked_signals} | {trades} | "
            "{win_rate_pct:.2f}% | {profit_factor:.4f} | {max_drawdown_pct:.2f}% | "
            "{net_pnl:.2f} | {score:.2f} |".format(**row)
        )
    delta = dict(payload.get("delta", {}) or {})
    lines.extend(
        [
            "",
            "## Delta gated - baseline",
            "",
            f"- Trades: `{delta.get('trades', 0)}`",
            f"- Win rate pct: `{delta.get('win_rate_pct', 0.0)}`",
            f"- Profit factor: `{delta.get('profit_factor', 0.0)}`",
            f"- Max drawdown pct: `{delta.get('max_drawdown_pct', 0.0)}`",
            f"- Net PnL: `{delta.get('net_pnl', 0.0)}`",
            f"- Score: `{delta.get('score', 0.0)}`",
        ]
    )
    return "\n".join(lines) + "\n"


def _resolve_model_status(args: argparse.Namespace, config: Any) -> Path | None:
    if args.model_status:
        return Path(args.model_status).resolve()
    symbol = str(args.symbol or (config.symbols[0] if config.symbols else "")).replace(".", "_").replace("/", "_")
    timeframe = str(args.timeframe or config.timeframe).upper()
    preferred = ROOT / "models" / "catalog" / str(config.stack_family) / f"{symbol}_{timeframe}_stack_status.json"
    if preferred.exists():
        return preferred
    candidates = sorted(
        (ROOT / "models" / "catalog").glob(f"*/{symbol}_{timeframe}_stack_status.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit strict D1/H4/H1 top-down gate impact on the active model.")
    parser.add_argument("--symbol", default="")
    parser.add_argument("--timeframe", default="")
    parser.add_argument("--start-date", default="")
    parser.add_argument("--end-date", default="")
    parser.add_argument("--model-status", default="")
    parser.add_argument("--initial-deposit", type=float, default=0.0)
    parser.add_argument("--lot-mode", default="")
    parser.add_argument("--fixed-lot", type=float, default=-1.0)
    parser.add_argument("--gate-state", choices=("config", "on", "off"), default="config")
    parser.add_argument("--gate-mode", choices=("audit", "soft", "strict", "disabled"), default="")
    parser.add_argument("--gate-timeframes", default="")
    parser.add_argument("--min-agreement", type=int, default=0)
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()

    config = load_config(ROOT / "config.json")
    symbol = str(args.symbol or (config.symbols[0] if config.symbols else "")).strip()
    timeframe = str(args.timeframe or config.timeframe).strip().upper()
    start_date = str(args.start_date or config.backtest_start_date or "").strip() or None
    end_date = str(args.end_date or config.backtest_end_date or "").strip() or None
    initial_deposit = float(args.initial_deposit or config.backtest_initial_deposit)
    lot_mode = str(args.lot_mode or config.backtest_lot_mode or "auto")
    fixed_lot = config.backtest_fixed_lot if args.fixed_lot < 0 else args.fixed_lot
    gate_enabled = bool(getattr(config, "top_down_gate_enabled", False))
    if args.gate_state == "on":
        gate_enabled = True
    elif args.gate_state == "off":
        gate_enabled = False
    gate_mode = str(args.gate_mode or getattr(config, "top_down_gate_mode", "soft") or "soft").strip().lower()
    raw_gate_timeframes = args.gate_timeframes or ",".join(str(item) for item in list(getattr(config, "top_down_gate_timeframes", ["D1", "H4", "H1"]) or []))
    gate_timeframes = tuple(part.strip().upper() for part in raw_gate_timeframes.replace(";", ",").split(",") if part.strip()) or ("D1", "H4", "H1")
    gate_min_agreement = int(args.min_agreement or getattr(config, "top_down_gate_min_agreement", 2) or 2)

    # Keep the baseline clean; the controlled gate variant is applied below on a copy.
    config.top_down_gate_enabled = False
    app = TradingApplication(config)
    model_status = _resolve_model_status(args, config)
    if model_status and model_status.exists():
        app.activate_model_stack_version(model_status)

    output_dir = Path(args.output_dir).resolve() if args.output_dir else ROOT / "research" / "validation" / f"top_down_gate_{_stamp()}"
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        app.connector.connect()
        dataset = app._load_backtest_dataset(symbol, timeframe, config.history_bars, start_date, end_date)
        execution_dataset = (
            app._load_backtest_execution_dataset(symbol, timeframe, config.history_bars, start_date, end_date)
            if str(getattr(config, "backtest_engine", "custom_event") or "custom_event").strip().lower()
            in {"custom_event", "custom", "event", "custom_event_engine"}
            else None
        )
        context = app._load_multi_timeframe_datasets(symbol, timeframe, config.history_bars, start_date, end_date, primary_dataset=dataset)
        meta_model, signal_engine = app._signal_stack(symbol, timeframe)
        signal_engine.set_multi_timeframe_context(symbol, timeframe, context)

        symbol_info = app.connector.symbol_info(symbol)
        contract_size = float(getattr(symbol_info, "trade_contract_size", 100000.0) or 100000.0)
        normalized_fixed_lot = app.risk_manager.normalize_volume(symbol_info, fixed_lot) if lot_mode.lower() == "fixed" else fixed_lot
        backtester = Backtester(
            signal_engine=signal_engine,
            meta_model=meta_model,
            risk_manager=app.risk_manager,
            spread_points=config.spread_points_backtest,
            slippage_points=config.backtest_slippage_points,
            commission_per_lot=config.commission_per_lot,
            initial_equity=initial_deposit,
            contract_size=contract_size,
            lot_mode=lot_mode,
            fixed_lot=normalized_fixed_lot,
            point_size=float(getattr(symbol_info, "point", 0.0001) or 0.0001),
            use_historical_spread=bool(config.backtest_use_historical_spread),
            intrabar_mode=config.backtest_intrabar_mode,
            close_open_positions_at_end=bool(config.backtest_close_open_positions_at_end),
            close_on_flat_signal=bool(getattr(config, "backtest_close_on_flat_signal", True)),
            symbol_info=symbol_info,
            mt5_parity_mode=bool(config.backtest_mt5_parity_mode),
            allow_walk_forward_refit=False,
            use_model_risk_multiplier=bool(config.backtest_use_model_risk_multiplier),
            engine=str(getattr(config, "backtest_engine", "custom_event") or "custom_event"),
            execution_timeframe=str(getattr(config, "backtest_execution_timeframe", "M1") or "M1"),
        )

        prepared = signal_engine.prepare_market_data(dataset)
        prepared.attrs["symbol"] = symbol
        scored = signal_engine.score_frame(prepared, train_meta_model=False, walk_forward=False, frozen_inference=True)
        scored = backtester._enrich_school_factor_context(scored)
        baseline_trades, baseline_equity = backtester._simulate_with_selected_engine(symbol, scored, execution_df=execution_dataset)
        baseline_stats = backtester._stats(baseline_trades, baseline_equity)
        backtester._attach_risk_stats(baseline_stats, baseline_equity, trades=baseline_trades, timeframe=backtester.execution_timeframe)

        gated = apply_top_down_gate(
            scored,
            context,
            signal_engine,
            required_timeframes=gate_timeframes,
            enabled=gate_enabled,
            mode=gate_mode,
            min_agreement=gate_min_agreement,
        )
        gated_trades, gated_equity = backtester._simulate_with_selected_engine(symbol, gated, execution_df=execution_dataset)
        gated_stats = backtester._stats(gated_trades, gated_equity)
        backtester._attach_risk_stats(gated_stats, gated_equity, trades=gated_trades, timeframe=backtester.execution_timeframe)

        rows = [
            _summarize("baseline", baseline_stats, scored),
            _summarize("top_down_gated", gated_stats, gated),
        ]
        delta = {
            key: round(float(rows[1].get(key, 0.0) or 0.0) - float(rows[0].get(key, 0.0) or 0.0), 4)
            for key in ("signals", "trades", "win_rate_pct", "net_pnl", "profit_factor", "max_drawdown_pct", "score")
        }
        payload = {
            "schema_version": "top_down_gate_impact_audit_v1",
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "symbol": symbol,
            "timeframe": timeframe,
            "start_date": start_date,
            "end_date": end_date,
            "model_status_path": str(model_status) if model_status else "",
            "settings": {
                "initial_deposit": initial_deposit,
                "lot_mode": lot_mode,
                "fixed_lot": normalized_fixed_lot,
                "engine": backtester.engine,
                "execution_timeframe": backtester.execution_timeframe,
                "top_down_gate_enabled": gate_enabled,
                "top_down_gate_mode": gate_mode,
                "required_timeframes": list(gate_timeframes),
                "min_agreement": gate_min_agreement,
            },
            "rows": rows,
            "delta": delta,
        }

        json_path = output_dir / "top_down_gate_impact.json"
        csv_path = output_dir / "top_down_gate_impact.csv"
        report_path = output_dir / "REPORT.md"
        signals_path = output_dir / "top_down_gate_signals.csv"
        json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        pd.DataFrame(rows).to_csv(csv_path, index=False)
        report_path.write_text(_markdown(payload), encoding="utf-8")
        gated.reset_index().to_csv(signals_path, index=False)
        print(str(report_path.resolve()))
        print(str(json_path.resolve()))
        print(str(csv_path.resolve()))
        return 0
    finally:
        try:
            app.connector.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
