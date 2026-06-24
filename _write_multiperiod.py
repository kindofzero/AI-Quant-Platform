import pathlib

content = r"""
"""Multi-period validation for M0047 next_gen XAUEUR M15.

Tests Case #11 (ec=0.05) and Case #14 (ec=0.20) across 6 periods.
Loads data + scores model ONCE per period, runs 2 cases in memory.
"""
from __future__ import annotations
import json, math, os, sys, time, warnings
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backtester import Backtester
from config import load_config
from main import TradingApplication

OUTPUT_DIR = ROOT / "outputs" / "m0047_multiperiod"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SYMBOL = "XAUEUR"
TIMEFRAME = "M15"
DEPOSIT = 2000.0
BARS = 5000

PERIODS = [
    ("2026-01-01", "2026-02-01"),
    ("2026-02-01", "2026-03-01"),
    ("2026-03-01", "2026-04-01"),
    ("2026-04-01", "2026-05-01"),
    ("2026-05-01", "2026-06-01"),
    ("2026-06-01", "2026-06-18"),
]

CASES = [
    dict(id="C11", label="ec005_school_on",  entry_confidence=0.05, atr_stop_multiple=1.50,
         take_profit_multiple=2.80, regime_ev_filter_enabled=False,
         school_risk_multiplier_enabled=True, wsl_mamba2_blend_weight=0.25,
         bearish_min_score=4, ct_confidence_ceiling=0.30,
         ct_m15_drop_atr=0.65, ct_h1_drop_atr=0.40,
         bearish_m15_drop_atr=0.85, bearish_h1_drop_atr=0.50),
    dict(id="C14", label="ec020_school_on",  entry_confidence=0.20, atr_stop_multiple=1.50,
         take_profit_multiple=2.80, regime_ev_filter_enabled=False,
         school_risk_multiplier_enabled=True, wsl_mamba2_blend_weight=0.25,
         bearish_min_score=5, ct_confidence_ceiling=0.35,
         ct_m15_drop_atr=0.65, ct_h1_drop_atr=0.40,
         bearish_m15_drop_atr=0.85, bearish_h1_drop_atr=0.50),
]


def apply_signal(frame, c):
    fs = pd.to_numeric(frame.get("director_signal", frame.get("final_signal", 0)), errors="coerce").fillna(0).astype(int)
    gate = pd.to_numeric(frame.get("strict_risk_gate", 1.0), errors="coerce").fillna(1.0)
    conf = pd.to_numeric(frame.get("model_confidence", 0.0), errors="coerce").fillna(0.0)
    fs = pd.Series(np.where(gate < 0.35, 0, fs), index=frame.index).astype(int)
    fs = pd.Series(np.where(conf < c["entry_confidence"], 0, fs), index=frame.index).astype(int)
    m15d = pd.to_numeric(frame.get("countertrend_m15_drop_atr", 0.0), errors="coerce").fillna(0.0)
    h1d  = pd.to_numeric(frame.get("countertrend_h1_drop_atr",  0.0), errors="coerce").fillna(0.0)
    atr_exp = pd.to_numeric(frame.get("countertrend_atr_expansion", 1.0), errors="coerce").fillna(1.0)
    atr = pd.to_numeric(frame.get("atr", 0.0), errors="coerce").replace(0.0, np.nan)
    atr_base = atr.rolling(20, min_periods=8).median()
    atr_rise = (atr_exp >= 1.10) | ((atr.diff(4) > 0) & (atr >= atr_base.fillna(atr)))
    low_conf   = conf < max(c["ct_confidence_ceiling"], c["entry_confidence"] + 0.03)
    m15_dn     = m15d <= -abs(c["ct_m15_drop_atr"])
    h1_dn      = h1d  <= -abs(c["ct_h1_drop_atr"])
    m15_strong = m15d <= -(abs(c["ct_m15_drop_atr"]) * 1.75)
    h1_sharp   = h1d  <= -(abs(c["ct_h1_drop_atr"]) * 2.0)
    ct_block = ((fs > 0) & low_conf & m15_dn & ((h1_dn & atr_rise) | m15_strong | (h1_sharp & atr_rise))).fillna(False)
    fs = pd.Series(np.where(ct_block, 0, fs), index=frame.index).astype(int)
    close = pd.to_numeric(frame.get("close"), errors="coerce")
    low   = pd.to_numeric(frame.get("low"),   errors="coerce")
    ema21 = pd.to_numeric(frame.get("ema_21", close.ewm(span=21, adjust=False).mean()), errors="coerce")
    ema55 = pd.to_numeric(frame.get("ema_55", close.ewm(span=55, adjust=False).mean()), errors="coerce")
    rl_brk = close < low.rolling(12, min_periods=4).min().shift(1)
    bscore = pd.DataFrame({
        "m15_dn":  m15d <= -abs(c["bearish_m15_drop_atr"]),
        "h1_dn":   h1d  <= -abs(c["bearish_h1_drop_atr"]),
        "atr":    (atr_exp >= 1.05) | ((atr.diff(4) > 0) & (atr >= atr_base.fillna(atr))),
        "e21":    close < ema21, "e55": close < ema55,
        "ef21":   ema21.diff(4) < 0, "brk": rl_brk.fillna(False),
    }, index=frame.index).fillna(False).astype(int).sum(axis=1)
    bear = ((fs >= 0) & (bscore >= max(c["bearish_min_score"], 3)) & (m15d <= -abs(c["bearish_m15_drop_atr"])) & (h1d <= -abs(c["bearish_h1_drop_atr"]))).fillna(False)
    fs = pd.Series(np.where(bear, -1, fs), index=frame.index).astype(int)
    if c["regime_ev_filter_enabled"]:
        ev = pd.to_numeric(frame.get("regime_ev_estimate_atr", 0.0), errors="coerce").fillna(0.0)
        ev_blk = ((fs != 0) & (ev < 0.02)).fillna(False)
        fs = pd.Series(np.where(ev_blk, 0, fs), index=frame.index).astype(int)
    else:
        ev_blk = pd.Series(False, index=frame.index)
    return fs, ct_block.astype(bool), bear.astype(bool), ev_blk.astype(bool)


def run_case(app, bt, frame, c, sym):
    app.config.entry_confidence_threshold     = c["entry_confidence"]
    app.config.atr_stop_multiple              = c["atr_stop_multiple"]
    app.config.take_profit_multiple           = c["take_profit_multiple"]
    app.config.regime_ev_filter_enabled       = c["regime_ev_filter_enabled"]
    app.config.school_risk_multiplier_enabled = c["school_risk_multiplier_enabled"]
    app.config.wsl_mamba2_blend_weight        = c["wsl_mamba2_blend_weight"]
    app.risk_manager.entry_confidence_threshold = c["entry_confidence"]
    app.risk_manager.atr_stop_multiple          = c["atr_stop_multiple"]
    app.risk_manager.take_profit_multiple       = c["take_profit_multiple"]
    cand = frame.copy()
    fs, ct, bear, ev = apply_signal(cand, c)
    cand["final_signal"] = fs
    cand["countertrend_buy_blocked"] = ct
    cand["bearish_reversal_sell_active"] = bear
    cand["regime_ev_blocked"] = ev
    trades, equity = bt._simulate(sym, cand)
    s = bt._stats(trades, equity)
    pf = float(s.get("profit_factor", 0) or 0)
    if math.isinf(pf): pf = 999.0
    return {
        "trades":           float(s.get("trades", 0) or 0),
        "win_rate_pct":     round(float(s.get("win_rate", 0) or 0) * 100, 2),
        "profit_factor":    round(pf, 3),
        "net_pnl":          round(float(s.get("net_pnl", 0) or 0), 2),
        "return_pct":       round(float(s.get("net_pnl", 0) or 0) / DEPOSIT * 100, 2),
        "max_drawdown_pct": round(float(s.get("max_drawdown", 0) or 0) * 100, 2),
        "expectancy":       round(float(s.get("expectancy", 0) or 0), 3),
        "sharpe":           round(float(s.get("sharpe_ratio", 0) or 0), 3),
    }


def main():
    t0 = time.time()
    cfg = load_config(ROOT / "config.json")
    cfg.symbols = [SYMBOL]
    cfg.timeframe = TIMEFRAME
    cfg.history_bars = BARS
    cfg.backtest_initial_deposit = DEPOSIT
    cfg.backtest_lot_mode = "auto"
    cfg.backtest_forward_mode = False
    cfg.backtest_execution_mode = "m1_replay"
    cfg.backtest_execution_timeframe = "M1"
    cfg.risk_per_trade = 0.01
    cfg.countertrend_buy_filter_enabled = True
    cfg.bearish_reversal_sell_enabled = True
    cfg.stack_family = "next_gen"
    cfg.selected_stack_scenario = "hybrid_quant_smc_lab"
    cfg.next_gen_router_mode = "volatility_balance"
    cfg.next_gen_foundation_mode = "disabled"
    cfg.next_gen_use_foundation_features = False
    cfg.next_gen_foundation_sources = []
    cfg.next_gen_use_regime_router = True
    cfg.next_gen_use_strict_risk_layer = True
    cfg.layer_toggles.enable_finrl_layer = False
    cfg.layer_toggles.enable_rl_risk_service = False
    cfg.layer_toggles.enable_portfolio_optimization_layer = False
    cfg.layer_toggles.enable_sentiment_service = False
    cfg.layer_toggles.enable_ai_exit_layer = False
    cfg.finrl_runtime = "disabled"
    cfg.wsl_mamba2_bridge_enabled = False
    cfg.wsl_mamba2_bridge_auto_start = False
    cfg.linux_mamba3_bridge_enabled = False
    cfg.linux_mamba3_bridge_auto_start = False

    print("M0047 next_gen multi-period validation")
    print("Symbol={} TF={} Deposit={} Periods={} Cases={}".format(SYMBOL, TIMEFRAME, DEPOSIT, len(PERIODS), len(CASES)))
    app = TradingApplication(cfg)
    app.connector.connect()

    rows = []
    try:
        si = app.connector.symbol_info(SYMBOL)
        meta, se = app._signal_stack(SYMBOL, TIMEFRAME)
        bt = Backtester(
            signal_engine=se, meta_model=meta, risk_manager=app.risk_manager,
            spread_points=cfg.spread_points_backtest, slippage_points=cfg.backtest_slippage_points,
            commission_per_lot=cfg.commission_per_lot, initial_equity=DEPOSIT,
            contract_size=float(getattr(si, "trade_contract_size", 100000.0) or 100000.0),
            lot_mode="auto", fixed_lot=cfg.backtest_fixed_lot,
            point_size=float(getattr(si, "point", 0.0001) or 0.0001),
            use_historical_spread=bool(cfg.backtest_use_historical_spread),
            intrabar_mode=cfg.backtest_intrabar_mode,
            close_open_positions_at_end=True, symbol_info=si,
            mt5_parity_mode=True, use_model_risk_multiplier=bool(cfg.backtest_use_model_risk_multiplier),
        )
        for pi, (start, end) in enumerate(PERIODS, 1):
            print("\nPeriod {}/{}: {} -> {}".format(pi, len(PERIODS), start, end))
            ds = app._load_backtest_dataset(SYMBOL, TIMEFRAME, BARS, start, end)
            ctx = app._load_multi_timeframe_datasets(SYMBOL, TIMEFRAME, BARS, start, end, primary_dataset=ds)
            se.set_multi_timeframe_context(SYMBOL, TIMEFRAME, ctx)
            frame = se.prepare_market_data(ds)
            frame.attrs["symbol"] = SYMBOL
            frame = se.score_frame(frame, train_meta_model=False, walk_forward=False, frozen_inference=True)
            print("  Scored {} bars".format(len(frame)))
            for c in CASES:
                st = run_case(app, bt, frame, c, SYMBOL)
                tag = "OK" if st["net_pnl"] > 0 else "LOSS"
                print("  {:3s} {:20s} | T={:.0f} WR={:.1f}% PF={:.3f} PnL={:+.2f} DD={:.2f}% [{}]".format(
                    c["id"], c["label"], st["trades"], st["win_rate_pct"],
                    st["profit_factor"], st["net_pnl"], st["max_drawdown_pct"], tag))
                rows.append({"period": "{}/{}".format(start, end), "case_id": c["id"], "label": c["label"], **st})
    finally:
        try: app.connector.shutdown()
        except Exception: pass

    df = pd.DataFrame(rows)
    csv_path = OUTPUT_DIR / "m0047_multiperiod_results.csv"
    df.to_csv(csv_path, index=False)
    print("\nSaved: {}".format(csv_path))

    print("\n=== SUMMARY ===")
    for cid in df["case_id"].unique():
        sub = df[df["case_id"] == cid]
        lbl = sub.iloc[0]["label"]
        profitable = (sub.net_pnl > 0).sum()
        print("[{}] {} | profit_months={}/{} avg_PF={:.3f} avg_PnL={:+.2f} total_PnL={:+.2f} avg_DD={:.2f}%".format(
            cid, lbl, profitable, len(sub),
            sub.profit_factor.mean(), sub.net_pnl.mean(), sub.net_pnl.sum(), sub.max_drawdown_pct.mean()))
        for _, r in sub.iterrows():
            tag = "OK" if r.net_pnl > 0 else "LOSS"
            print("  {:23s} T={:.0f} WR={:.1f}% PF={:.3f} PnL={:+.2f} DD={:.2f}% [{}]".format(
                r.period, r.trades, r.win_rate_pct, r.profit_factor, r.net_pnl, r.max_drawdown_pct, tag))

    summary = {"model": "M0047", "family": "next_gen", "symbol": SYMBOL, "timeframe": TIMEFRAME,
               "deposit": DEPOSIT, "periods": len(PERIODS), "elapsed": round(time.time()-t0,2),
               "cases": CASES, "rows": rows}
    (OUTPUT_DIR / "m0047_multiperiod_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""

pathlib.Path("tools/m0047_multiperiod_validation.py").write_text(content.lstrip(), encoding="utf-8")
print("written")
