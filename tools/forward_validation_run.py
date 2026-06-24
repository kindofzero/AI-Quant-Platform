"""Full-cycle forward (out-of-sample) validation driver.

For one symbol/timeframe/preset:
  1. Train a full model stack on [train_start, train_end].
  2. Run a clean walk-forward: for each complete month >= train_end, run a
     Python backtest and (optionally) an MT5 backtest. All test windows are
     strictly after train_end, so this is genuine out-of-sample evidence.
  3. Write a JSON summary with per-month metrics and an aggregate verdict.

Risk is held fixed (config.risk_per_trade, default 1%) so the comparison is
about model QUALITY (win-rate / profit-factor / drawdown / Python<->MT5 parity),
not about lot inflation.

Usage (full run):
  py -3 tools/forward_validation_run.py \
      --symbol EURUSD --timeframe M15 \
      --preset mamba2_state_space_rl_stack \
      --train-start 2021-01-01 --train-end 2026-01-01 \
      --forward-start 2026-01 --forward-months 5 \
      --deposit 2000 --risk 0.01 --engines both

Smoke (cheap pipeline check, no promotion intent):
  py -3 tools/forward_validation_run.py --symbol EURUSD --timeframe M15 \
      --preset mamba2_state_space_rl_stack --smoke
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import load_config  # noqa: E402
from main import TradingApplication  # noqa: E402


def _month_windows(start_ym: str, count: int) -> list[tuple[str, str]]:
    """Return [(month_start, next_month_start), ...] as YYYY-MM-DD strings."""
    y, m = (int(x) for x in (start_ym.split("-")[0], start_ym.split("-")[1]))
    out: list[tuple[str, str]] = []
    for _ in range(count):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        out.append((f"{y:04d}-{m:02d}-01", f"{ny:04d}-{nm:02d}-01"))
        y, m = ny, nm
    return out


def _f(x, default=0.0) -> float:
    try:
        return float(x)
    except Exception:
        return default


def _extract_stats(result: object) -> dict:
    """Best-effort pull of metrics from a backtest result dict."""
    if not isinstance(result, dict):
        return {}
    stats = result.get("stats") if isinstance(result.get("stats"), dict) else result
    return {
        "net_pnl": _f(stats.get("net_pnl")),
        "win_rate": _f(stats.get("win_rate")),
        "profit_factor": _f(stats.get("profit_factor")),
        "max_drawdown": _f(stats.get("max_drawdown")),
        "trades": _f(stats.get("trades")),
        "sortino_ratio": _f(stats.get("sortino_ratio")),
        "ending_equity": _f(stats.get("ending_equity")),
        "run_id": result.get("run_id", ""),
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--symbol", required=True)
    p.add_argument("--timeframe", default="M15")
    p.add_argument("--preset", required=True, help="config.selected_layer_preset key")
    p.add_argument("--train-start", default="2022-07-01",
                   help="Broker M15 history starts ~2022-06; earlier dates just clip to available data.")
    p.add_argument("--train-end", default="2026-01-01")
    p.add_argument("--forward-start", default="2026-01", help="First OOS month YYYY-MM")
    p.add_argument("--forward-months", type=int, default=5)
    p.add_argument("--bars", type=int, default=300000)
    p.add_argument("--deposit", type=float, default=2000.0)
    p.add_argument("--risk", type=float, default=0.01)
    p.add_argument("--lot-mode", choices=["auto", "fixed"], default="auto")
    p.add_argument("--fixed-lot", type=float, default=0.1)
    p.add_argument("--engines", choices=["both", "python", "mt5"], default="both")
    p.add_argument("--config", default="")
    p.add_argument("--seq-epochs", type=int, default=0,
                   help="Override full_quality sequence epochs (floored to 20 by the orchestrator; "
                        "keeps all 8 architectures). 0 = leave default 36.")
    p.add_argument("--sidecar-epochs", type=int, default=0,
                   help="Override WSL mamba2 sidecar training epochs (default 32). 0 = leave default.")
    p.add_argument("--institutional", action="store_true",
                   help="Enable foundation blend (TimesFM/Chronos-2/Moirai) via quantum institutional profile. "
                        "Default off = the proven M0039/M0041 lineage; heavier + higher OOM risk when on.")
    p.add_argument("--skip-train", action="store_true", help="Reuse the active trained model; only run forward.")
    p.add_argument("--smoke", action="store_true", help="Tiny cheap run to validate the pipeline.")
    args = p.parse_args()

    if args.smoke:
        args.bars = 6000
        args.train_start = "2025-10-01"
        args.train_end = "2025-12-01"
        args.forward_start = "2025-12"
        args.forward_months = 1

    symbol = args.symbol.upper()
    timeframe = args.timeframe.upper()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = ROOT / ".runtime" / "forward_validation"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{symbol}_{timeframe}_{args.preset}_{ts}.json"

    config = load_config(Path(args.config) if args.config else ROOT / "config.json")
    config.symbols = [symbol]
    config.timeframe = timeframe
    config.history_bars = args.bars
    config.selected_layer_preset = args.preset
    config.training_quality_preset = "full_quality"
    config.training_quality_mode = ""
    config.risk_per_trade = args.risk
    config.backtest_initial_deposit = args.deposit
    config.backtest_lot_mode = args.lot_mode
    config.backtest_fixed_lot = args.fixed_lot
    config.quantum_institutional_profile_enabled = bool(args.institutional)
    if args.seq_epochs > 0:
        config.full_quality_sequence_epochs = args.seq_epochs
    if args.sidecar_epochs > 0:
        config.full_quality_wsl_mamba2_training_epochs = args.sidecar_epochs
        config.wsl_mamba2_training_epochs = args.sidecar_epochs

    summary: dict = {
        "symbol": symbol,
        "timeframe": timeframe,
        "preset": args.preset,
        "train_start": args.train_start,
        "train_end": args.train_end,
        "forward_start": args.forward_start,
        "forward_months": args.forward_months,
        "risk_per_trade": args.risk,
        "lot_mode": args.lot_mode,
        "deposit": args.deposit,
        "smoke": bool(args.smoke),
        "started_at": ts,
        "training": {},
        "months": [],
        "errors": [],
    }

    def flush():
        out_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    def log(msg: str):
        print(f"[fwd-val] {msg}", flush=True)

    flush()
    log(f"output -> {out_path}")

    app = TradingApplication(config)

    # ---- Phase 1: train ----
    if not args.skip_train:
        log(f"TRAIN {symbol} {timeframe} preset={args.preset} {args.train_start}..{args.train_end} (full_quality)")
        try:
            tr = app.train_model_stack(
                symbol=symbol,
                timeframe=timeframe,
                bars=args.bars,
                start_date=args.train_start,
                end_date=args.train_end,
                progress_callback=lambda e: log(f"train: {e.get('message') or e.get('stage_key') or ''}")
                if isinstance(e, dict) else None,
            )
            summary["training"] = {
                "status": tr.get("status"),
                "model_id": tr.get("model_display_id") or tr.get("model_id"),
                "message": tr.get("message"),
                "promotion_status": tr.get("promotion_status"),
            }
            log(f"train status={tr.get('status')} model={summary['training'].get('model_id')}")
        except Exception as exc:
            summary["errors"].append(f"train: {exc}")
            summary["training"] = {"status": "error", "message": str(exc), "trace": traceback.format_exc()}
            flush()
            log(f"TRAIN FAILED: {exc}")
            return 1
        flush()
        if str(summary["training"].get("status", "")).lower() != "trained":
            log("training did not reach 'trained' status; stopping before forward.")
            return 1
    else:
        summary["training"] = {"status": "skipped"}

    expected_model = summary["training"].get("model_id") or None

    # ---- Phase 2: forward walk ----
    do_py = args.engines in ("both", "python")
    do_mt5 = args.engines in ("both", "mt5")
    for (m_start, m_end) in _month_windows(args.forward_start, args.forward_months):
        rec: dict = {"month_start": m_start, "month_end": m_end}
        log(f"FORWARD {symbol} {m_start}..{m_end}")
        if do_py:
            try:
                res = app.run_backtest(
                    [symbol], timeframe, args.bars,
                    start_date=m_start, end_date=m_end,
                    initial_deposit=args.deposit,
                    lot_mode=args.lot_mode, fixed_lot=args.fixed_lot,
                    expected_model_id=expected_model,
                )
                first = res[0] if isinstance(res, list) and res else res
                rec["python"] = _extract_stats(first)
                s = rec["python"]
                log(f"  python: pnl={s['net_pnl']:.2f} wr={s['win_rate']*100:.1f}% "
                    f"pf={s['profit_factor']:.2f} dd={s['max_drawdown']*100:.1f}% tr={int(s['trades'])}")
            except Exception as exc:
                rec["python_error"] = str(exc)
                summary["errors"].append(f"py {m_start}: {exc}")
                log(f"  python FAILED: {exc}")
        if do_mt5:
            try:
                mres = app.run_mt5_backtest(
                    symbol, timeframe, args.bars,
                    start_date=m_start, end_date=m_end,
                    initial_deposit=args.deposit,
                    lot_mode=args.lot_mode, fixed_lot=args.fixed_lot,
                    visual=False, shutdown_terminal=False,
                    expected_model_id=expected_model,
                )
                rec["mt5"] = _extract_stats(mres)
                s = rec["mt5"]
                log(f"  mt5:    pnl={s['net_pnl']:.2f} wr={s['win_rate']*100:.1f}% "
                    f"pf={s['profit_factor']:.2f} dd={s['max_drawdown']*100:.1f}% tr={int(s['trades'])}")
            except Exception as exc:
                rec["mt5_error"] = str(exc)
                summary["errors"].append(f"mt5 {m_start}: {exc}")
                log(f"  mt5 FAILED: {exc}")
        summary["months"].append(rec)
        flush()

    # ---- Phase 3: aggregate verdict (python engine) ----
    py_months = [m["python"] for m in summary["months"] if isinstance(m.get("python"), dict) and m["python"].get("trades")]
    if py_months:
        n = len(py_months)
        wr = sum(m["win_rate"] for m in py_months) / n
        pf = sum(m["profit_factor"] for m in py_months) / n
        max_dd = max(m["max_drawdown"] for m in py_months)
        total_pnl = sum(m["net_pnl"] for m in py_months)
        profitable = sum(1 for m in py_months if m["net_pnl"] > 0)
        agg = {
            "months_evaluated": n,
            "avg_win_rate": wr,
            "avg_profit_factor": pf,
            "worst_month_drawdown": max_dd,
            "total_net_pnl": total_pnl,
            "total_return_pct": 100.0 * total_pnl / args.deposit,
            "profitable_months": profitable,
            "pass_criteria": bool(wr > 0.70 and max_dd <= 0.15 and pf > 1.5 and profitable >= max(1, n - 1)),
        }
        summary["aggregate"] = agg
        log(f"AGG wr={wr*100:.1f}% pf={pf:.2f} worstDD={max_dd*100:.1f}% "
            f"ret={agg['total_return_pct']:.1f}% prof_months={profitable}/{n} PASS={agg['pass_criteria']}")
    summary["finished_at"] = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    flush()
    log(f"DONE -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
