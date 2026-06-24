from __future__ import annotations

from typing import Any

from ui_controllers.leaderboard.ui_leaderboard_formatting import (
    leaderboard_drawdown_amount,
    leaderboard_drawdown_fraction,
    leaderboard_float,
    leaderboard_is_missing,
    leaderboard_text,
)


def _optional_bool(value: object) -> bool | None:
    if value in {None, ""}:
        return None
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def build_leaderboard_run_restore_plan(
    *,
    row: dict[str, object],
    manifest: dict[str, Any],
    parameters: dict[str, Any],
    notes: dict[str, Any],
    stats: dict[str, Any],
    config_snapshot: dict[str, Any],
    model_status_snapshot: dict[str, Any],
) -> dict[str, object]:
    snapshot_symbols = config_snapshot.get("symbols", []) if isinstance(config_snapshot.get("symbols"), list) else []
    symbol = leaderboard_text(
        row.get("symbol"),
        manifest.get("symbol"),
        parameters.get("symbol"),
        snapshot_symbols[0] if snapshot_symbols else "",
    )
    timeframe = leaderboard_text(
        row.get("timeframe"),
        manifest.get("timeframe"),
        parameters.get("timeframe"),
        config_snapshot.get("timeframe"),
    )
    stack_family = leaderboard_text(
        config_snapshot.get("stack_family"),
        row.get("stack_family"),
        parameters.get("stack_family"),
        notes.get("stack_family"),
        model_status_snapshot.get("stack_family"),
        default="current",
    ).lower()
    scenario_key = leaderboard_text(
        config_snapshot.get("selected_stack_scenario"),
        notes.get("selected_scenario"),
        parameters.get("selected_stack_scenario"),
        model_status_snapshot.get("selected_stack_scenario"),
    )

    drawdown_source = row.get("max_drawdown")
    if leaderboard_is_missing(drawdown_source):
        drawdown_source = stats.get("max_drawdown")

    close_on_flat_raw = parameters.get("backtest_close_on_flat_signal", row.get("backtest_close_on_flat_signal"))
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "stack_family": stack_family,
        "scenario_key": scenario_key,
        "start_date": leaderboard_text(row.get("test_start_date"), manifest.get("start_date"), parameters.get("start_date")),
        "end_date": leaderboard_text(row.get("test_end_date"), manifest.get("end_date"), parameters.get("end_date")),
        "training_start_date": leaderboard_text(row.get("train_start_date"), parameters.get("train_start_date")),
        "training_end_date": leaderboard_text(row.get("train_end_date"), parameters.get("train_end_date")),
        "bars": leaderboard_text(parameters.get("bars")),
        "deposit": leaderboard_float(row.get("initial_deposit"), parameters.get("initial_deposit")),
        "risk_fraction": leaderboard_float(row.get("risk_per_trade"), parameters.get("risk_per_trade")),
        "entry_confidence": leaderboard_float(row.get("entry_confidence_threshold"), parameters.get("entry_confidence_threshold")),
        "ml_probability_threshold": leaderboard_float(
            row.get("ml_probability_threshold"),
            parameters.get("ml_probability_threshold"),
            config_snapshot.get("ml_probability_threshold"),
        ),
        "blend_value": leaderboard_float(
            row.get("wsl_mamba2_blend_weight"),
            parameters.get("wsl_mamba2_blend_weight"),
            config_snapshot.get("wsl_mamba2_blend_weight"),
        ),
        "max_dd_limit": leaderboard_float(row.get("max_drawdown_limit"), parameters.get("max_drawdown")),
        "profit_lock_trigger": leaderboard_float(row.get("profit_lock_trigger"), parameters.get("profit_lock_trigger")),
        "profit_lock_giveback": leaderboard_float(row.get("profit_lock_giveback"), parameters.get("profit_lock_giveback")),
        "lot_mode": leaderboard_text(row.get("lot_mode"), parameters.get("lot_mode")).lower(),
        "fixed_lot": leaderboard_float(row.get("fixed_lot"), parameters.get("fixed_lot")),
        "engine": leaderboard_text(row.get("backtest_engine"), parameters.get("backtest_engine"), parameters.get("resolved_backtest_engine")),
        "execution_mode": leaderboard_text(row.get("backtest_execution_mode"), parameters.get("backtest_execution_mode")),
        "execution_timeframe": leaderboard_text(row.get("backtest_execution_timeframe"), parameters.get("backtest_execution_timeframe")),
        "close_on_flat": _optional_bool(close_on_flat_raw),
        "selected_preset": leaderboard_text(notes.get("selected_preset")),
        "trades": leaderboard_float(row.get("trades"), stats.get("trades")),
        "wins": leaderboard_float(row.get("profit_trades"), stats.get("profit_trades")),
        "losses": leaderboard_float(row.get("loss_trades"), stats.get("loss_trades")),
        "drawdown_pct": leaderboard_drawdown_fraction(drawdown_source),
        "drawdown_money": leaderboard_drawdown_amount(row, stats=stats),
    }
