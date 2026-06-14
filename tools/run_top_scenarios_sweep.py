from __future__ import annotations

import copy
import csv
import json
import shutil
from datetime import datetime
from pathlib import Path

from config import AppConfig, load_config
from layer_presets import apply_stack_scenario, get_stack_scenarios
from main import TradingApplication


SCENARIOS = [scenario.key for scenario in get_stack_scenarios()]

SYMBOL = "XAUUSD"
TIMEFRAME = "M15"
START_DATE = "2026-04-27"
END_DATE = "2026-05-27"
INITIAL_DEPOSIT = 500.0
RISK_PER_TRADE = 0.01
LOT_MODE = "auto"
BARS = 5000


def _safe_float(value: object, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _scenario_config(base: AppConfig, scenario_key: str) -> AppConfig:
    cfg = copy.deepcopy(base)
    apply_stack_scenario(cfg, scenario_key)
    cfg.symbols = [SYMBOL]
    cfg.timeframe = TIMEFRAME
    cfg.history_bars = BARS
    cfg.backtest_start_date = START_DATE
    cfg.backtest_end_date = END_DATE
    cfg.backtest_initial_deposit = INITIAL_DEPOSIT
    cfg.backtest_lot_mode = LOT_MODE
    cfg.risk_per_trade = RISK_PER_TRADE
    cfg.max_drawdown = 0.0
    cfg.profit_lock_trigger = 0.0
    cfg.profit_lock_giveback = 0.0
    return cfg


def _copy_artifact(source: str | None, target_dir: Path, scenario_key: str, suffix: str) -> str:
    if not source:
        return ""
    src = Path(source)
    if not src.exists():
        return ""
    target_dir.mkdir(parents=True, exist_ok=True)
    dst = target_dir / f"{scenario_key}_{suffix}{src.suffix}"
    shutil.copy2(src, dst)
    return str(dst.resolve())


def _model_ready_for_backtest(app: TradingApplication, symbol: str, timeframe: str, stack_family: str) -> tuple[bool, str, dict[str, object]]:
    status = app.get_symbol_model_status(symbol, timeframe, stack_family)
    artifacts = dict(status.get("artifact_exists", {}) or {})
    if not bool(artifacts.get("catboost", False)):
        return False, "missing_catboost_artifact", status
    if stack_family in {"next_gen", "mamba_style", "xlstm_chronos_lab"} and not bool(artifacts.get("director", False)):
        return False, "missing_director_artifact", status
    return True, "ready", status


def _diagnose_zero_trades(payload: dict[str, object], readiness_reason: str = "") -> str:
    if readiness_reason and readiness_reason != "ready":
        return readiness_reason
    stats = dict(payload.get("stats") or {})
    if int(float(stats.get("trades", 0) or 0)) > 0:
        return "trades_ok"
    signal_summary = dict(payload.get("signal_summary") or {})
    final_counts = dict(signal_summary.get("final_signal_counts") or {})
    director_counts = dict(signal_summary.get("director_signal_counts") or {})
    directional_final = sum(int(value) for key, value in final_counts.items() if str(key) not in {"0", "0.0"})
    directional_director = sum(int(value) for key, value in director_counts.items() if str(key) not in {"0", "0.0"})
    if directional_final <= 0 and directional_director > 0:
        return "director_signals_filtered_before_entry"
    if directional_final <= 0:
        return "all_hold_no_entry_signal"
    return "entry_or_execution_filter_blocked_trades"


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    outputs_dir = project_root / "outputs" / "scenario_sweeps"
    outputs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary_rows: list[dict[str, object]] = []

    base_config = load_config(project_root / "config.json")

    for scenario_key in SCENARIOS:
        row: dict[str, object] = {
            "scenario": scenario_key,
            "symbol": SYMBOL,
            "timeframe": TIMEFRAME,
            "start_date": START_DATE,
            "end_date": END_DATE,
            "initial_deposit": INITIAL_DEPOSIT,
            "risk_per_trade": RISK_PER_TRADE,
            "status": "pending",
        }
        try:
            cfg = _scenario_config(base_config, scenario_key)
            app = TradingApplication(cfg)
            ready, readiness_reason, model_status = _model_ready_for_backtest(app, SYMBOL, TIMEFRAME, cfg.stack_family)
            if not ready:
                row.update(
                    {
                        "status": "skipped",
                        "stack_family": cfg.stack_family,
                        "preset": cfg.selected_layer_preset,
                        "net_pnl": "",
                        "profit_factor": "",
                        "win_rate": "",
                        "drawdown_pct": "",
                        "trades": "",
                        "ending_balance": "",
                        "scenario_layers": ",".join(cfg.layer_toggles.active_layers()),
                        "trades_csv": "",
                        "equity_csv": "",
                        "manifest_path": "",
                        "parity_summary_path": "",
                        "diagnostic": _diagnose_zero_trades({}, readiness_reason),
                        "error": "",
                    }
                )
                summary_rows.append(row)
                continue
            payloads = app.run_backtest(
                cfg.symbols,
                cfg.timeframe,
                cfg.history_bars,
                start_date=cfg.backtest_start_date,
                end_date=cfg.backtest_end_date,
                initial_deposit=cfg.backtest_initial_deposit,
                lot_mode=cfg.backtest_lot_mode,
                fixed_lot=cfg.backtest_fixed_lot,
            )
            payload = payloads[0] if payloads else {}
            stats = dict(payload.get("stats") or {})
            row.update(
                {
                    "status": "ok",
                    "stack_family": cfg.stack_family,
                    "preset": cfg.selected_layer_preset,
                    "net_pnl": _safe_float(stats.get("net_pnl")),
                    "profit_factor": _safe_float(stats.get("profit_factor")),
                    "win_rate": _safe_float(stats.get("win_rate")),
                    "drawdown_pct": _safe_float(stats.get("max_drawdown")) * 100.0,
                    "trades": int(float(stats.get("trades", 0) or 0)),
                    "ending_balance": _safe_float(stats.get("ending_equity")),
                    "scenario_layers": ",".join(cfg.layer_toggles.active_layers()),
                    "trades_csv": _copy_artifact(payload.get("trades_path"), outputs_dir, scenario_key, "trades"),
                    "equity_csv": _copy_artifact(payload.get("equity_path"), outputs_dir, scenario_key, "equity"),
                    "manifest_path": str(payload.get("manifest_path") or ""),
                    "parity_summary_path": str(payload.get("parity_summary_path") or ""),
                    "diagnostic": _diagnose_zero_trades(payload, readiness_reason),
                }
            )
        except Exception as exc:
            row.update(
                {
                    "status": "error",
                    "stack_family": "",
                    "preset": "",
                    "net_pnl": "",
                    "profit_factor": "",
                    "win_rate": "",
                    "drawdown_pct": "",
                    "trades": "",
                    "ending_balance": "",
                    "scenario_layers": "",
                    "trades_csv": "",
                    "equity_csv": "",
                    "manifest_path": "",
                    "parity_summary_path": "",
                    "diagnostic": "exception",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
        summary_rows.append(row)

    summary_rows.sort(key=lambda item: (_safe_float(item.get("net_pnl"), -10**18)), reverse=True)

    csv_path = outputs_dir / f"top_scenarios_xauusd_last_month_{stamp}.csv"
    json_path = outputs_dir / f"top_scenarios_xauusd_last_month_{stamp}.json"
    fieldnames = [
        "scenario",
        "status",
        "stack_family",
        "preset",
        "symbol",
        "timeframe",
        "start_date",
        "end_date",
        "initial_deposit",
        "risk_per_trade",
        "net_pnl",
        "profit_factor",
        "win_rate",
        "drawdown_pct",
        "trades",
        "ending_balance",
        "scenario_layers",
        "trades_csv",
        "equity_csv",
        "manifest_path",
        "parity_summary_path",
        "diagnostic",
        "error",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in summary_rows:
            writer.writerow(row)

    json_path.write_text(json.dumps(summary_rows, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Saved CSV: {csv_path}")
    print(f"Saved JSON: {json_path}")
    for row in summary_rows:
        print(
            f"{row['scenario']}: status={row['status']} "
            f"net_pnl={row.get('net_pnl', '')} win_rate={row.get('win_rate', '')} "
            f"pf={row.get('profit_factor', '')} dd={row.get('drawdown_pct', '')}"
        )
        if row.get("error"):
            print(f"  error: {row['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
