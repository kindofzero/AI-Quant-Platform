from __future__ import annotations

import argparse
import math
import sys
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import AppConfig, load_config
from layer_presets import apply_layer_preset, get_layer_presets
from main import TradingApplication


@dataclass(frozen=True, slots=True)
class AuditWindow:
    label: str
    start: str
    end: str
    horizon: str
    months: int


def default_windows() -> list[AuditWindow]:
    return [
        AuditWindow("2024-01", "2024-01-01", "2024-02-01", "month", 1),
        AuditWindow("2024-07", "2024-07-01", "2024-08-01", "month", 1),
        AuditWindow("2025-01", "2025-01-01", "2025-02-01", "month", 1),
        AuditWindow("2025-07", "2025-07-01", "2025-08-01", "month", 1),
        AuditWindow("2026-01", "2026-01-01", "2026-02-01", "month", 1),
        AuditWindow("2026-03", "2026-03-01", "2026-04-01", "month", 1),
        AuditWindow("2024", "2024-01-01", "2025-01-01", "year", 12),
        AuditWindow("2025", "2025-01-01", "2026-01-01", "year", 12),
        AuditWindow("2024-2025", "2024-01-01", "2026-01-01", "two_year", 24),
    ]


def slope_r2(values: pd.Series) -> float:
    clean = values.dropna()
    if len(clean) < 3 or float(clean.std()) == 0.0:
        return 0.0
    x = np.arange(len(clean), dtype=float)
    y = clean.to_numpy(dtype=float)
    coeffs = np.polyfit(x, y, deg=1)
    fitted = np.polyval(coeffs, x)
    ss_res = float(np.square(y - fitted).sum())
    ss_tot = float(np.square(y - y.mean()).sum())
    if ss_tot <= 0:
        return 0.0
    return max(0.0, min(1.0, 1.0 - ss_res / ss_tot))


def load_equity_metrics(equity_path: str, initial_deposit: float) -> dict[str, float]:
    equity_frame = pd.read_csv(equity_path)
    if equity_frame.empty:
        return {
            "total_return_pct": 0.0,
            "ulcer_index": 0.0,
            "equity_slope_r2": 0.0,
            "positive_step_ratio": 0.0,
            "equity_step_volatility": 0.0,
            "equity_growth_consistency": 0.0,
        }

    equity = equity_frame["equity"].astype(float)
    drawdown = equity_frame["drawdown"].astype(float) if "drawdown" in equity_frame.columns else pd.Series(0.0, index=equity.index)
    step_changes = equity.diff().dropna()
    pct_changes = equity.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    positive_ratio = float((step_changes > 0).mean()) if not step_changes.empty else 0.0
    step_volatility = float(pct_changes.std()) if not pct_changes.empty else 0.0
    ulcer_index = float(math.sqrt(np.square(drawdown).mean())) if not drawdown.empty else 0.0
    total_return_pct = float((equity.iloc[-1] - initial_deposit) / initial_deposit) if initial_deposit else 0.0
    smoothness_consistency = float(max(0.0, 1.0 - min(step_volatility / 0.02, 1.0)))
    return {
        "total_return_pct": total_return_pct,
        "ulcer_index": ulcer_index,
        "equity_slope_r2": slope_r2(equity),
        "positive_step_ratio": positive_ratio,
        "equity_step_volatility": step_volatility,
        "equity_growth_consistency": smoothness_consistency,
    }


def run_single_backtest(
    base_config: AppConfig,
    preset_key: str,
    symbol: str,
    timeframe: str,
    window: AuditWindow,
    initial_deposit: float,
    risk_per_trade: float,
    lot_mode: str,
    fixed_lot: float,
) -> dict[str, object]:
    config = deepcopy(base_config)
    config.symbols = [symbol]
    config.timeframe = timeframe
    config.backtest_initial_deposit = initial_deposit
    config.risk_per_trade = risk_per_trade
    config.backtest_lot_mode = lot_mode
    config.backtest_fixed_lot = fixed_lot
    apply_layer_preset(config, preset_key)

    app = TradingApplication(config)
    outputs = app.run_backtest(
        symbols=[symbol],
        timeframe=timeframe,
        bars=config.history_bars,
        start_date=window.start,
        end_date=window.end,
        initial_deposit=initial_deposit,
        lot_mode=lot_mode,
        fixed_lot=fixed_lot,
        progress_callback=None,
    )
    result = outputs[0]
    stats = dict(result["stats"])
    metrics = load_equity_metrics(result["equity_path"], initial_deposit)
    trade_count = float(stats.get("trades", 0.0))
    minimum_trade_count = max(window.months * 2.0, 1.0)
    trade_adequacy = min(trade_count / minimum_trade_count, 1.0)
    return {
        "preset_key": preset_key,
        "preset_title": result.get("active_layers", []),
        "symbol": symbol,
        "timeframe": timeframe,
        "window_label": window.label,
        "window_start": window.start,
        "window_end": window.end,
        "horizon": window.horizon,
        "months": window.months,
        "initial_deposit": initial_deposit,
        "risk_per_trade": risk_per_trade,
        "lot_mode": lot_mode,
        "fixed_lot": fixed_lot,
        "active_layers": ",".join(result.get("active_layers", [])),
        "trades_path": result.get("trades_path", ""),
        "equity_path": result.get("equity_path", ""),
        "trades": trade_count,
        "win_rate": float(stats.get("win_rate", 0.0)),
        "net_pnl": float(stats.get("net_pnl", 0.0)),
        "max_drawdown": float(stats.get("max_drawdown", 0.0)),
        "profit_factor": float(stats.get("profit_factor", 0.0 if np.isfinite(stats.get("profit_factor", 0.0)) else 999.0)),
        "ending_equity": float(stats.get("ending_equity", initial_deposit)),
        "trade_adequacy": trade_adequacy,
        **metrics,
    }


def rank_runs(raw_frame: pd.DataFrame) -> pd.DataFrame:
    ranked = raw_frame.copy()
    ranked["profit_factor_capped"] = ranked["profit_factor"].replace([np.inf, -np.inf], np.nan).fillna(999.0).clip(upper=999.0)
    for window_label, group in ranked.groupby("window_label"):
        index = group.index
        ranked.loc[index, "return_rank"] = group["total_return_pct"].rank(pct=True, method="average")
        ranked.loc[index, "drawdown_rank"] = group["max_drawdown"].rank(pct=True, ascending=False, method="average")
        ranked.loc[index, "ulcer_rank"] = group["ulcer_index"].rank(pct=True, ascending=False, method="average")
        ranked.loc[index, "slope_rank"] = group["equity_slope_r2"].rank(pct=True, method="average")
        ranked.loc[index, "positive_rank"] = group["positive_step_ratio"].rank(pct=True, method="average")
        ranked.loc[index, "consistency_rank"] = group["equity_growth_consistency"].rank(pct=True, method="average")
        ranked.loc[index, "pf_rank"] = group["profit_factor_capped"].rank(pct=True, method="average")

    ranked["smoothness_score"] = 100.0 * (
        0.18 * ranked["return_rank"]
        + 0.24 * ranked["drawdown_rank"]
        + 0.20 * ranked["ulcer_rank"]
        + 0.14 * ranked["slope_rank"]
        + 0.10 * ranked["positive_rank"]
        + 0.09 * ranked["consistency_rank"]
        + 0.05 * ranked["pf_rank"]
    )
    ranked["robust_score"] = ranked["smoothness_score"] * ranked["trade_adequacy"]
    return ranked


def summarize_rankings(ranked: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    combo = (
        ranked.groupby(["preset_key", "timeframe"], as_index=False)
        .agg(
            runs=("robust_score", "size"),
            avg_robust_score=("robust_score", "mean"),
            median_robust_score=("robust_score", "median"),
            min_robust_score=("robust_score", "min"),
            avg_total_return_pct=("total_return_pct", "mean"),
            avg_net_pnl=("net_pnl", "mean"),
            avg_drawdown=("max_drawdown", "mean"),
            avg_ulcer=("ulcer_index", "mean"),
            avg_slope_r2=("equity_slope_r2", "mean"),
            avg_positive_step_ratio=("positive_step_ratio", "mean"),
            avg_trade_adequacy=("trade_adequacy", "mean"),
            avg_profit_factor=("profit_factor_capped", "mean"),
            profitable_runs=("net_pnl", lambda s: int((s > 0).sum())),
            top3_finishes=("robust_score", lambda s: 0),
        )
    )

    preset = (
        ranked.groupby(["preset_key"], as_index=False)
        .agg(
            runs=("robust_score", "size"),
            avg_robust_score=("robust_score", "mean"),
            median_robust_score=("robust_score", "median"),
            min_robust_score=("robust_score", "min"),
            avg_total_return_pct=("total_return_pct", "mean"),
            avg_net_pnl=("net_pnl", "mean"),
            avg_drawdown=("max_drawdown", "mean"),
            avg_ulcer=("ulcer_index", "mean"),
            avg_slope_r2=("equity_slope_r2", "mean"),
            avg_positive_step_ratio=("positive_step_ratio", "mean"),
            avg_trade_adequacy=("trade_adequacy", "mean"),
            avg_profit_factor=("profit_factor_capped", "mean"),
            profitable_runs=("net_pnl", lambda s: int((s > 0).sum())),
            positive_return_runs=("total_return_pct", lambda s: int((s > 0).sum())),
        )
    )

    weighted_horizon = (
        ranked.groupby(["preset_key", "horizon"], as_index=False)
        .agg(avg_horizon_score=("robust_score", "mean"))
        .pivot(index="preset_key", columns="horizon", values="avg_horizon_score")
        .fillna(0.0)
        .reset_index()
    )
    for column in ("month", "year", "two_year"):
        if column not in weighted_horizon.columns:
            weighted_horizon[column] = 0.0
    weighted_horizon["final_weighted_score"] = (
        0.40 * weighted_horizon["month"]
        + 0.35 * weighted_horizon["year"]
        + 0.25 * weighted_horizon["two_year"]
    )
    preset = preset.merge(weighted_horizon[["preset_key", "month", "year", "two_year", "final_weighted_score"]], on="preset_key", how="left")
    preset = preset.sort_values(["final_weighted_score", "avg_robust_score", "avg_total_return_pct"], ascending=False).reset_index(drop=True)

    window_top3 = (
        ranked.sort_values(["window_label", "robust_score"], ascending=[True, False])
        .groupby("window_label")
        .head(3)
        .groupby(["preset_key", "timeframe"], as_index=False)
        .size()
        .rename(columns={"size": "top3_finishes"})
    )
    combo = combo.drop(columns=["top3_finishes"]).merge(window_top3, on=["preset_key", "timeframe"], how="left").fillna({"top3_finishes": 0})
    combo = combo.sort_values(["avg_robust_score", "avg_total_return_pct"], ascending=False).reset_index(drop=True)
    return combo, preset


def render_report(
    symbol: str,
    monthly_timeframes: list[str],
    long_timeframes: list[str],
    initial_deposit: float,
    risk_per_trade: float,
    lot_mode: str,
    fixed_lot: float,
    ranked: pd.DataFrame,
    combo: pd.DataFrame,
    preset: pd.DataFrame,
    output_dir: Path,
) -> str:
    top_combo_rows = combo.head(5)
    top_preset_rows = preset.head(5)
    best_preset = preset.iloc[0]
    best_combo = combo.iloc[0]

    lines = [
        "# Preset Stability Audit",
        "",
        f"- Symbol: `{symbol}`",
        f"- Monthly timeframes: `{', '.join(monthly_timeframes)}`",
        f"- Long-horizon timeframes: `{', '.join(long_timeframes)}`",
        f"- Initial deposit: `{initial_deposit:.2f}`",
        f"- Risk per trade: `{risk_per_trade:.2%}`",
        f"- Lot mode: `{lot_mode}`",
        f"- Fixed lot: `{fixed_lot:.2f}`",
        "",
        "## Methodology",
        "",
        "- The audit ranks presets by smooth growth, not only by raw PnL.",
        "- Each run gets a `robust_score` built from return, drawdown, ulcer index, equity slope R², positive-step ratio, equity consistency, and a small profit-factor component.",
        "- Results are penalized when the strategy trades too rarely for the horizon, to avoid ranking a one-trade equity curve as 'perfect'.",
        "- Final preset ranking uses horizon weights: 40% monthly windows, 35% yearly windows, 25% two-year window.",
        "",
        "## Best Overall Presets",
        "",
    ]
    for index, row in top_preset_rows.iterrows():
        lines.append(
            f"{index + 1}. `{row['preset_key']}` | final score `{row['final_weighted_score']:.2f}` | avg smooth score `{row['avg_robust_score']:.2f}` | avg return `{row['avg_total_return_pct']:.2%}` | avg DD `{row['avg_drawdown']:.2%}` | avg ulcer `{row['avg_ulcer']:.4f}`"
        )

    lines.extend(
        [
            "",
            "## Best Preset + Timeframe Combinations",
            "",
        ]
    )
    for index, row in top_combo_rows.iterrows():
        lines.append(
            f"{index + 1}. `{row['preset_key']} + {row['timeframe']}` | avg smooth score `{row['avg_robust_score']:.2f}` | avg return `{row['avg_total_return_pct']:.2%}` | avg DD `{row['avg_drawdown']:.2%}` | profitable runs `{int(row['profitable_runs'])}/{int(row['runs'])}`"
        )

    horizon_summary = (
        ranked.groupby(["horizon", "preset_key"], as_index=False)
        .agg(
            avg_robust_score=("robust_score", "mean"),
            avg_total_return_pct=("total_return_pct", "mean"),
            avg_drawdown=("max_drawdown", "mean"),
        )
        .sort_values(["horizon", "avg_robust_score"], ascending=[True, False])
    )
    lines.extend(["", "## Horizon Winners", ""])
    for horizon in ("month", "year", "two_year"):
        horizon_rows = horizon_summary[horizon_summary["horizon"] == horizon].head(3)
        if horizon_rows.empty:
            continue
        lines.append(f"### {horizon}")
        lines.append("")
        for _, row in horizon_rows.iterrows():
            lines.append(
                f"- `{row['preset_key']}` | score `{row['avg_robust_score']:.2f}` | avg return `{row['avg_total_return_pct']:.2%}` | avg DD `{row['avg_drawdown']:.2%}`"
            )
        lines.append("")

    lines.extend(
        [
            "## SL/TP and Risk Review",
            "",
            "- Current engine already uses ATR-based initial stop and regime-aware TP. In `trend` it widens TP, and in `high_volatility` it widens the stop.",
            "- Trailing stop moves to break-even after roughly one ATR and then trails at about `1.25 * ATR`.",
            "- Dynamic TP extends further when the regime stays trending and signal strength is high.",
            "- For smoother equity, the main lever is usually not bigger TP but better stop adaptation: keep stop width proportional to ATR and reduce trading in high-volatility whipsaw windows.",
            "- For live use, the next best upgrade would be regime-specific protection templates: one set for trend, one for mean reversion, one for high-volatility defense.",
            "",
            "### Recommended practical settings",
            "",
            f"- Best overall preset right now: `{best_preset['preset_key']}`",
            f"- Best combo for smoothness: `{best_combo['preset_key']} + {best_combo['timeframe']}`",
            "- Keep risk per trade at `1%` until the preset proves stable over the yearly and two-year windows.",
            "- Prefer `M15` or `M30` when the goal is smoother growth. `M5` can produce strong short bursts, but it usually makes the equity line noisier.",
            "- If the strategy starts clustering losses, reducing daily trade count is often more effective than widening TP.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Multi-horizon preset stability benchmark")
    parser.add_argument("--symbol", default=None, help="Benchmark symbol, defaults to config symbol")
    parser.add_argument("--deposit", type=float, default=None, help="Initial deposit")
    parser.add_argument("--risk", type=float, default=None, help="Risk per trade as decimal, e.g. 0.01")
    parser.add_argument("--lot-mode", choices=["auto", "fixed"], default=None, help="Backtest lot mode")
    parser.add_argument("--fixed-lot", type=float, default=None, help="Fixed lot size")
    parser.add_argument("--config", default=None, help="Optional config path")
    parser.add_argument("--preset-keys", default=None, help="Comma-separated preset keys to benchmark")
    parser.add_argument("--window-labels", default=None, help="Comma-separated window labels to benchmark")
    parser.add_argument("--monthly-timeframes", default="M5,M15,M30,H1", help="Comma-separated monthly timeframes")
    parser.add_argument("--long-timeframes", default="M15,M30,H1", help="Comma-separated long-horizon timeframes")
    args = parser.parse_args()

    config = load_config(args.config)
    symbol = args.symbol or (config.symbols[0] if config.symbols else "XAUUSD.r")
    initial_deposit = float(config.backtest_initial_deposit if args.deposit is None else args.deposit)
    risk_per_trade = float(config.risk_per_trade if args.risk is None else args.risk)
    lot_mode = str(config.backtest_lot_mode if args.lot_mode is None else args.lot_mode).lower()
    fixed_lot = float(config.backtest_fixed_lot if args.fixed_lot is None else args.fixed_lot)
    monthly_timeframes = [item.strip().upper() for item in args.monthly_timeframes.split(",") if item.strip()]
    long_timeframes = [item.strip().upper() for item in args.long_timeframes.split(",") if item.strip()]
    windows = default_windows()
    if args.window_labels:
        requested_windows = {item.strip() for item in args.window_labels.split(",") if item.strip()}
        windows = [window for window in windows if window.label in requested_windows]
    presets = get_layer_presets()
    if args.preset_keys:
        requested_presets = {item.strip() for item in args.preset_keys.split(",") if item.strip()}
        presets = [preset for preset in presets if preset.key in requested_presets]
    if not windows:
        raise ValueError("No windows selected for audit")
    if not presets:
        raise ValueError("No presets selected for audit")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = ROOT / "outputs" / f"preset_stability_audit_{timestamp}"
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = output_dir / "preset_stability_raw.csv"

    rows: list[dict[str, object]] = []
    total_runs = 0
    for window in windows:
        active_timeframes = monthly_timeframes if window.horizon == "month" else long_timeframes
        total_runs += len(active_timeframes) * len(presets)

    run_number = 0
    for window in windows:
        active_timeframes = monthly_timeframes if window.horizon == "month" else long_timeframes
        for timeframe in active_timeframes:
            for preset in presets:
                run_number += 1
                print(
                    f"[{run_number}/{total_runs}] {window.label} | {timeframe} | {preset.title}",
                    flush=True,
                )
                try:
                    row = run_single_backtest(
                        base_config=config,
                        preset_key=preset.key,
                        symbol=symbol,
                        timeframe=timeframe,
                        window=window,
                        initial_deposit=initial_deposit,
                        risk_per_trade=risk_per_trade,
                        lot_mode=lot_mode,
                        fixed_lot=fixed_lot,
                    )
                    row["preset_title"] = preset.title
                    row["preset_description"] = preset.description
                    rows.append(row)
                    pd.DataFrame(rows).to_csv(raw_path, index=False)
                except Exception as exc:
                    rows.append(
                        {
                            "preset_key": preset.key,
                            "preset_title": preset.title,
                            "preset_description": preset.description,
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "window_label": window.label,
                            "window_start": window.start,
                            "window_end": window.end,
                            "horizon": window.horizon,
                            "months": window.months,
                            "initial_deposit": initial_deposit,
                            "risk_per_trade": risk_per_trade,
                            "lot_mode": lot_mode,
                            "fixed_lot": fixed_lot,
                            "error": str(exc),
                        }
                    )
                    pd.DataFrame(rows).to_csv(raw_path, index=False)
                    print(f"  FAILED: {exc}", flush=True)

    raw = pd.DataFrame(rows)
    raw.to_csv(raw_path, index=False)

    success = raw[~raw["error"].notna()] if "error" in raw.columns else raw
    ranked = rank_runs(success.copy())
    ranked_path = output_dir / "preset_stability_ranked.csv"
    ranked.to_csv(ranked_path, index=False)

    combo, preset = summarize_rankings(ranked)
    combo_path = output_dir / "preset_stability_combo_ranking.csv"
    preset_path = output_dir / "preset_stability_preset_ranking.csv"
    combo.to_csv(combo_path, index=False)
    preset.to_csv(preset_path, index=False)

    report = render_report(
        symbol=symbol,
        monthly_timeframes=monthly_timeframes,
        long_timeframes=long_timeframes,
        initial_deposit=initial_deposit,
        risk_per_trade=risk_per_trade,
        lot_mode=lot_mode,
        fixed_lot=fixed_lot,
        ranked=ranked,
        combo=combo,
        preset=preset,
        output_dir=output_dir,
    )
    report_path = output_dir / "preset_stability_report.md"
    report_path.write_text(report, encoding="utf-8")

    print()
    print(f"Saved raw runs to {raw_path}")
    print(f"Saved ranked runs to {ranked_path}")
    print(f"Saved combo ranking to {combo_path}")
    print(f"Saved preset ranking to {preset_path}")
    print(f"Saved report to {report_path}")
    if not preset.empty:
        winner = preset.iloc[0]
        print(
            f"Best preset by weighted smoothness: {winner['preset_key']} | score={winner['final_weighted_score']:.2f} | avg_dd={winner['avg_drawdown']:.2%}",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
