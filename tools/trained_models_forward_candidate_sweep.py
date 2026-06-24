from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import traceback
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backtester import Backtester  # noqa: E402
from config import load_config  # noqa: E402
from layer_presets import apply_stack_scenario  # noqa: E402
from main import TradingApplication  # noqa: E402


@dataclass(slots=True)
class SweepCase:
    case: int
    risk_per_trade: float
    entry_confidence: float
    filter_mode: str
    countertrend_confidence_ceiling: float
    countertrend_m15_drop_atr: float
    countertrend_h1_drop_atr: float
    bearish_min_score: int
    bearish_m15_drop_atr: float
    bearish_h1_drop_atr: float
    atr_stop_multiple: float
    take_profit_multiple: float


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _status_files(include_m0041: bool) -> list[Path]:
    rows: list[Path] = []
    for path in ROOT.glob("models/versions/**/version_status.json"):
        try:
            status = _read_json(path)
        except Exception:
            continue
        if str(status.get("summary_status") or status.get("status") or "").lower() != "trained":
            continue
        if not include_m0041 and str(status.get("model_display_id") or "") == "M0041":
            continue
        rows.append(path)
    return sorted(rows, key=lambda p: str(p).lower())


def build_cases() -> list[SweepCase]:
    rows: list[SweepCase] = []
    case_id = 1
    for risk in (0.02, 0.04, 0.06):
        for entry in (0.10, 0.20, 0.30):
            rows.append(
                SweepCase(
                    case=case_id,
                    risk_per_trade=risk,
                    entry_confidence=entry,
                    filter_mode="bearish_score4",
                    countertrend_confidence_ceiling=0.35,
                    countertrend_m15_drop_atr=0.65,
                    countertrend_h1_drop_atr=0.45,
                    bearish_min_score=4,
                    bearish_m15_drop_atr=0.85,
                    bearish_h1_drop_atr=0.55,
                    atr_stop_multiple=1.50,
                    take_profit_multiple=2.50,
                )
            )
            case_id += 1
    for risk in (0.02, 0.04, 0.06):
        for entry in (0.10, 0.20, 0.30):
            rows.append(
                SweepCase(
                    case=case_id,
                    risk_per_trade=risk,
                    entry_confidence=entry,
                    filter_mode="base",
                    countertrend_confidence_ceiling=0.35,
                    countertrend_m15_drop_atr=0.65,
                    countertrend_h1_drop_atr=0.45,
                    bearish_min_score=99,
                    bearish_m15_drop_atr=99.0,
                    bearish_h1_drop_atr=99.0,
                    atr_stop_multiple=1.50,
                    take_profit_multiple=2.50,
                )
            )
            case_id += 1
    return rows


def _apply_status_config(config: Any, status: dict[str, Any]) -> None:
    scenario = str(status.get("selected_stack_scenario") or status.get("scenario") or "")
    if scenario:
        try:
            apply_stack_scenario(config, scenario)
        except Exception as exc:
            print(f"[warn] scenario apply failed for {scenario}: {exc}", flush=True)

    for key in (
        "stack_family",
        "selected_layer_preset",
        "sequence_backend",
        "experimental_foundation_runtime",
    ):
        value = status.get(key)
        if value not in (None, "") and hasattr(config, key):
            setattr(config, key, value)
    if scenario and hasattr(config, "selected_stack_scenario"):
        setattr(config, "selected_stack_scenario", scenario)

    for key, value in dict(status.get("layer_toggles") or {}).items():
        if hasattr(config.layer_toggles, key):
            setattr(config.layer_toggles, key, bool(value))

    feature_contract = dict(status.get("feature_contract") or {})
    disabled_groups = feature_contract.get("disabled_groups")
    if isinstance(disabled_groups, list):
        config.feature_selection.disabled_groups = [str(group) for group in disabled_groups]
    disabled_features = feature_contract.get("disabled_features")
    if isinstance(disabled_features, list):
        config.feature_selection.disabled_features = [str(feature) for feature in disabled_features]
    gann_payload = feature_contract.get("gann")
    if isinstance(gann_payload, dict):
        config.gann.enabled = bool(gann_payload.get("enabled", False))
        config.gann.mode = str(gann_payload.get("mode", "off") or "off")
        if hasattr(config.layer_toggles, "enable_gann_layer"):
            config.layer_toggles.enable_gann_layer = bool(gann_payload.get("enabled", False))

    for settings_key in (
        "mamba2_ssd_lab_settings",
        "xlstm_chronos_lab_settings",
        "mamba_style_settings",
        "next_gen_settings",
    ):
        settings = dict(status.get(settings_key) or {})
        mapping = {
            "router_mode": "next_gen_router_mode",
            "foundation_mode": "next_gen_foundation_mode",
            "foundation_sources": "next_gen_foundation_sources",
            "use_regime_router": "next_gen_use_regime_router",
            "use_strict_risk_layer": "next_gen_use_strict_risk_layer",
            "experimental_foundation_runtime": "experimental_foundation_runtime",
            "wsl_mamba2_bridge_enabled": "wsl_mamba2_bridge_enabled",
            "wsl_mamba2_bridge_auto_start": "wsl_mamba2_bridge_auto_start",
            "wsl_mamba2_train_sidecar": "wsl_mamba2_train_sidecar",
            "wsl_mamba2_blend_weight": "wsl_mamba2_blend_weight",
        }
        for source_key, target_key in mapping.items():
            if source_key in settings and hasattr(config, target_key):
                setattr(config, target_key, settings[source_key])

    for key, value in {
        "backtest_forward_mode": False,
        "backtest_mt5_parity_mode": True,
        "backtest_execution_mode": "m1_replay",
        "backtest_execution_timeframe": "M1",
        "backtest_initial_deposit": 500.0,
        "backtest_lot_mode": "auto",
        "backtest_fixed_lot": 0.1,
        "backtest_freeze_wsl_mamba2_sidecar": False,
        "backtest_wsl_mamba2_blend_weight": 0.0,
        "wsl_mamba2_blend_weight": 0.0,
        "wsl_mamba2_bridge_auto_start": False,
        "linux_mamba3_bridge_auto_start": False,
        "regime_ev_filter_enabled": False,
        "countertrend_buy_filter_enabled": True,
        "bearish_reversal_sell_enabled": True,
        "school_risk_multiplier_enabled": False,
    }.items():
        if hasattr(config, key):
            setattr(config, key, value)


def _apply_case(app: TradingApplication, case: SweepCase) -> None:
    cfg = app.config
    cfg.risk_per_trade = case.risk_per_trade
    cfg.entry_confidence_threshold = case.entry_confidence
    cfg.atr_stop_multiple = case.atr_stop_multiple
    cfg.take_profit_multiple = case.take_profit_multiple
    cfg.countertrend_buy_confidence_ceiling = case.countertrend_confidence_ceiling
    cfg.countertrend_buy_m15_drop_atr = case.countertrend_m15_drop_atr
    cfg.countertrend_buy_h1_drop_atr = case.countertrend_h1_drop_atr
    cfg.bearish_reversal_sell_min_score = case.bearish_min_score
    cfg.bearish_reversal_sell_m15_drop_atr = case.bearish_m15_drop_atr
    cfg.bearish_reversal_sell_h1_drop_atr = case.bearish_h1_drop_atr
    app.risk_manager.risk_per_trade = case.risk_per_trade
    app.risk_manager.entry_confidence_threshold = case.entry_confidence
    app.risk_manager.atr_stop_multiple = case.atr_stop_multiple
    app.risk_manager.take_profit_multiple = case.take_profit_multiple


def _candidate_signal(frame: pd.DataFrame, case: SweepCase) -> tuple[pd.Series, pd.Series, pd.Series]:
    final_signal = pd.to_numeric(frame.get("director_signal", frame.get("final_signal", 0)), errors="coerce").fillna(0).astype(int)
    strict_gate = pd.to_numeric(frame.get("strict_risk_gate", 1.0), errors="coerce").fillna(1.0)
    confidence = pd.to_numeric(frame.get("model_confidence", 0.0), errors="coerce").fillna(0.0)
    final_signal = pd.Series(np.where(strict_gate < 0.35, 0, final_signal), index=frame.index).astype(int)
    final_signal = pd.Series(np.where(confidence < case.entry_confidence, 0, final_signal), index=frame.index).astype(int)

    m15_drop = pd.to_numeric(frame.get("countertrend_m15_drop_atr", 0.0), errors="coerce").fillna(0.0)
    h1_drop = pd.to_numeric(frame.get("countertrend_h1_drop_atr", 0.0), errors="coerce").fillna(0.0)
    atr_expansion = pd.to_numeric(frame.get("countertrend_atr_expansion", 1.0), errors="coerce").fillna(1.0)
    atr = pd.to_numeric(frame.get("atr", 0.0), errors="coerce").replace(0.0, np.nan)
    atr_baseline = atr.rolling(20, min_periods=8).median()
    atr_rising = (atr_expansion >= 1.10) | ((atr.diff(4) > 0) & (atr >= atr_baseline.fillna(atr)))

    m15_down = m15_drop <= -abs(case.countertrend_m15_drop_atr)
    h1_down = h1_drop <= -abs(case.countertrend_h1_drop_atr)
    low_confidence = confidence < max(case.countertrend_confidence_ceiling, case.entry_confidence + 0.03)
    countertrend_block = (
        (final_signal > 0)
        & low_confidence
        & m15_down
        & ((h1_down & atr_rising) | (m15_drop <= -(abs(case.countertrend_m15_drop_atr) * 1.75)))
    ).fillna(False)
    final_signal = pd.Series(np.where(countertrend_block, 0, final_signal), index=frame.index).astype(int)

    bearish_active = pd.Series(False, index=frame.index)
    if case.filter_mode == "bearish_score4":
        close = pd.to_numeric(frame.get("close"), errors="coerce")
        low = pd.to_numeric(frame.get("low"), errors="coerce")
        ema_21 = pd.to_numeric(frame.get("ema_21", close.ewm(span=21, adjust=False).mean()), errors="coerce")
        ema_55 = pd.to_numeric(frame.get("ema_55", close.ewm(span=55, adjust=False).mean()), errors="coerce")
        breakdown = close < low.rolling(12, min_periods=4).min().shift(1)
        score_parts = pd.DataFrame(
            {
                "m15_down": m15_drop <= -abs(case.bearish_m15_drop_atr),
                "h1_down": h1_drop <= -abs(case.bearish_h1_drop_atr),
                "atr_rising": (atr_expansion >= 1.05) | ((atr.diff(4) > 0) & (atr >= atr_baseline.fillna(atr))),
                "below_ema21": close < ema_21,
                "below_ema55": close < ema_55,
                "ema21_falling": ema_21.diff(4) < 0,
                "breakdown": breakdown.fillna(False),
            },
            index=frame.index,
        ).fillna(False)
        bearish_score = score_parts.astype(int).sum(axis=1)
        bearish_active = (
            (final_signal >= 0)
            & (bearish_score >= case.bearish_min_score)
            & (m15_drop <= -abs(case.bearish_m15_drop_atr))
            & (h1_drop <= -abs(case.bearish_h1_drop_atr))
        ).fillna(False)
        final_signal = pd.Series(np.where(bearish_active, -1, final_signal), index=frame.index).astype(int)
    return final_signal, countertrend_block.astype(bool), bearish_active.astype(bool)


def _quality_score(stats: dict[str, Any], deposit: float) -> float:
    trades = float(stats.get("trades", 0.0) or 0.0)
    pnl = float(stats.get("net_pnl", 0.0) or 0.0)
    win = float(stats.get("win_rate", 0.0) or 0.0)
    pf = float(stats.get("profit_factor", 0.0) or 0.0)
    if math.isinf(pf):
        pf = 10.0
    dd = float(stats.get("max_drawdown", 0.0) or 0.0)
    if trades < 10 or pf < 1.0:
        return -10000.0 + pnl + trades + pf * 100.0
    return min(pnl / deposit * 100.0, 300.0) * 0.30 + win * 25.0 + min(pf, 5.0) * 12.0 + min(trades, 150.0) * 0.08 - dd * 130.0


def _model_label(status: dict[str, Any]) -> str:
    return str(status.get("model_display_id") or Path(str(status.get("status_file") or "")).parent.name or "model")


def sweep_model(status_path: Path, args: argparse.Namespace, out_dir: Path) -> dict[str, Any]:
    status = _read_json(status_path)
    symbol = str(status.get("symbol") or "").strip().upper()
    timeframe = str(status.get("timeframe") or args.timeframe or "M15").strip().upper()
    model_id = _model_label(status)
    result: dict[str, Any] = {
        "model_id": model_id,
        "symbol": symbol,
        "timeframe": timeframe,
        "family": status.get("stack_family"),
        "scenario": status.get("selected_stack_scenario"),
        "preset": status.get("selected_layer_preset"),
        "status_file": str(status_path),
        "start_date": args.start_date,
        "end_date": args.end_date,
        "deposit": args.deposit,
        "cases": [],
        "errors": [],
    }
    print(f"[model] {model_id} {symbol} {timeframe} {result['family']} {result['scenario']}", flush=True)
    if not symbol:
        result["errors"].append("missing symbol")
        return result

    cfg = load_config(ROOT / "config.json")
    _apply_status_config(cfg, status)
    cfg.symbols = [symbol]
    cfg.timeframe = timeframe
    cfg.history_bars = int(args.bars)
    cfg.backtest_initial_deposit = float(args.deposit)
    app = TradingApplication(cfg)
    try:
        app.activate_model_stack_version(status_path)
        app.connector.connect()
        meta_model, signal_engine = app._signal_stack(symbol, timeframe)
        dataset = app._load_backtest_dataset(symbol, timeframe, int(args.bars), args.start_date, args.end_date)
        timeframe_context = app._load_multi_timeframe_datasets(
            symbol,
            timeframe,
            int(args.bars),
            args.start_date,
            args.end_date,
            primary_dataset=dataset,
        )
        signal_engine.set_multi_timeframe_context(symbol, timeframe, timeframe_context)
        frame = signal_engine.prepare_market_data(dataset)
        frame.attrs["symbol"] = symbol
        frame = signal_engine.score_frame(frame, train_meta_model=False, walk_forward=False, frozen_inference=True)
        symbol_info = app.connector.symbol_info(symbol)
        backtester = Backtester(
            signal_engine=signal_engine,
            meta_model=meta_model,
            risk_manager=app.risk_manager,
            spread_points=cfg.spread_points_backtest,
            slippage_points=cfg.backtest_slippage_points,
            commission_per_lot=cfg.commission_per_lot,
            initial_equity=float(args.deposit),
            contract_size=float(getattr(symbol_info, "trade_contract_size", 100000.0) or 100000.0),
            lot_mode="auto",
            fixed_lot=cfg.backtest_fixed_lot,
            point_size=float(getattr(symbol_info, "point", 0.0001) or 0.0001),
            use_historical_spread=bool(cfg.backtest_use_historical_spread),
            intrabar_mode=cfg.backtest_intrabar_mode,
            close_open_positions_at_end=True,
            symbol_info=symbol_info,
            mt5_parity_mode=True,
            use_model_risk_multiplier=False,
        )
        for case in build_cases():
            _apply_case(app, case)
            candidate = frame.copy()
            final_signal, countertrend_block, bearish_active = _candidate_signal(candidate, case)
            candidate["final_signal"] = final_signal
            candidate["countertrend_buy_blocked"] = countertrend_block
            candidate["bearish_reversal_sell_active"] = bearish_active
            trades, equity = backtester._simulate(symbol, candidate)
            stats = backtester._stats(trades, equity)
            row = asdict(case)
            row.update(
                {
                    "model_id": model_id,
                    "symbol": symbol,
                    "family": result["family"],
                    "scenario": result["scenario"],
                    "trades": float(stats.get("trades", 0.0) or 0.0),
                    "win_rate": float(stats.get("win_rate", 0.0) or 0.0),
                    "win_rate_pct": round(float(stats.get("win_rate", 0.0) or 0.0) * 100.0, 2),
                    "profit_factor": float(stats.get("profit_factor", 0.0) if not math.isinf(float(stats.get("profit_factor", 0.0) or 0.0)) else 999.0),
                    "max_drawdown": float(stats.get("max_drawdown", 0.0) or 0.0),
                    "max_drawdown_pct": round(float(stats.get("max_drawdown", 0.0) or 0.0) * 100.0, 2),
                    "net_pnl": float(stats.get("net_pnl", 0.0) or 0.0),
                    "ending_equity": float(stats.get("ending_equity", float(args.deposit)) or float(args.deposit)),
                    "expectancy": float(stats.get("expectancy", 0.0) or 0.0),
                    "quality_score": _quality_score(stats, float(args.deposit)),
                    "countertrend_blocks": int(countertrend_block.sum()),
                    "bearish_overrides": int(bearish_active.sum()),
                    "trades_path": "",
                    "equity_path": "",
                }
            )
            result["cases"].append(row)
            print(
                f"  case={case.case:02d} risk={case.risk_per_trade:.2f} ec={case.entry_confidence:.2f} {case.filter_mode} "
                f"pnl={row['net_pnl']:.2f} wr={row['win_rate_pct']:.1f}% pf={row['profit_factor']:.2f} "
                f"dd={row['max_drawdown_pct']:.1f}% tr={row['trades']:.0f}",
                flush=True,
            )
        if result["cases"]:
            best = max(result["cases"], key=lambda row: (row["quality_score"], row["net_pnl"]))
            result["best_case"] = best
            if best["net_pnl"] > 300:
                best_case = SweepCase(
                    case=int(best["case"]),
                    risk_per_trade=float(best["risk_per_trade"]),
                    entry_confidence=float(best["entry_confidence"]),
                    filter_mode=str(best["filter_mode"]),
                    countertrend_confidence_ceiling=float(best["countertrend_confidence_ceiling"]),
                    countertrend_m15_drop_atr=float(best["countertrend_m15_drop_atr"]),
                    countertrend_h1_drop_atr=float(best["countertrend_h1_drop_atr"]),
                    bearish_min_score=int(best["bearish_min_score"]),
                    bearish_m15_drop_atr=float(best["bearish_m15_drop_atr"]),
                    bearish_h1_drop_atr=float(best["bearish_h1_drop_atr"]),
                    atr_stop_multiple=float(best["atr_stop_multiple"]),
                    take_profit_multiple=float(best["take_profit_multiple"]),
                )
                _apply_case(app, best_case)
                best_frame = frame.copy()
                final_signal, countertrend_block, bearish_active = _candidate_signal(best_frame, best_case)
                best_frame["final_signal"] = final_signal
                best_frame["countertrend_buy_blocked"] = countertrend_block
                best_frame["bearish_reversal_sell_active"] = bearish_active
                trades, equity = backtester._simulate(symbol, best_frame)
                slug = f"{model_id}_{symbol}_{timeframe}_{args.start_date}_{args.end_date}".replace(":", "").replace("/", "_")
                trades_path = out_dir / f"{slug}_best_trades.csv"
                equity_path = out_dir / f"{slug}_best_equity.csv"
                trades.to_csv(trades_path, index=False)
                equity.to_csv(equity_path, index=False)
                best["trades_path"] = str(trades_path)
                best["equity_path"] = str(equity_path)
    except Exception as exc:
        result["errors"].append(str(exc))
        result["trace"] = traceback.format_exc()
        print(f"  ERROR {model_id}: {exc}", flush=True)
    finally:
        try:
            app.connector.shutdown()
        except Exception:
            pass
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Sweep already-trained model versions on one forward month.")
    parser.add_argument("--start-date", default="2026-03-01")
    parser.add_argument("--end-date", default="2026-04-01")
    parser.add_argument("--timeframe", default="M15")
    parser.add_argument("--bars", type=int, default=5000)
    parser.add_argument("--deposit", type=float, default=500.0)
    parser.add_argument("--include-m0041", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    ts = time.strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "research" / "diagnostics" / "trained_model_forward_candidates_20260618" / ts
    out_dir.mkdir(parents=True, exist_ok=True)
    status_files = _status_files(include_m0041=bool(args.include_m0041))
    if args.limit > 0:
        status_files = status_files[: args.limit]
    summary = {
        "schema_version": "trained_model_forward_candidate_sweep_v1",
        "start_date": args.start_date,
        "end_date": args.end_date,
        "deposit": args.deposit,
        "bars": args.bars,
        "status_files": [str(path) for path in status_files],
        "models": [],
        "created_at": ts,
    }
    summary_path = out_dir / "summary.json"
    _write_json(summary_path, summary)
    for status_path in status_files:
        result = sweep_model(status_path, args, out_dir)
        summary["models"].append(result)
        all_cases = [case for model in summary["models"] for case in model.get("cases", [])]
        good_cases = [case for case in all_cases if float(case.get("net_pnl", 0.0) or 0.0) > 300.0]
        summary["good_cases_count"] = len(good_cases)
        summary["best_cases"] = sorted(
            (model.get("best_case") for model in summary["models"] if isinstance(model.get("best_case"), dict)),
            key=lambda row: (float(row.get("quality_score", -999999.0)), float(row.get("net_pnl", 0.0))),
            reverse=True,
        )
        _write_json(summary_path, summary)
    rows = [case for model in summary["models"] for case in model.get("cases", [])]
    if rows:
        pd.DataFrame(rows).to_csv(out_dir / "grid_results.csv", index=False)
    print(f"WROTE {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
