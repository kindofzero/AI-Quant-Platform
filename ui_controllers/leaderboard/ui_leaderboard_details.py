from __future__ import annotations

from typing import Any

from ui_controllers.leaderboard.ui_leaderboard_formatting import (
    leaderboard_drawdown_amount,
    leaderboard_drawdown_fraction,
    leaderboard_float,
    leaderboard_is_missing,
    leaderboard_text,
)


def format_leaderboard_run_details(
    *,
    row: dict[str, object],
    manifest: dict[str, Any],
    parameters: dict[str, Any],
    notes: dict[str, Any],
    artifacts: dict[str, Any],
    stats: dict[str, Any],
    signal_summary_lines: list[str],
    model_id: str,
    stack_variant_display: str,
    blend_text: str,
) -> str:
    symbol = leaderboard_text(row.get("symbol"), manifest.get("symbol"), parameters.get("symbol"), default="-")
    timeframe = leaderboard_text(row.get("timeframe"), manifest.get("timeframe"), parameters.get("timeframe"), default="-")
    deposit = leaderboard_float(row.get("initial_deposit"), parameters.get("initial_deposit"))
    risk = leaderboard_float(row.get("risk_per_trade"), parameters.get("risk_per_trade"))
    entry_confidence = leaderboard_float(row.get("entry_confidence_threshold"), parameters.get("entry_confidence_threshold"))
    max_dd_limit = leaderboard_float(row.get("max_drawdown_limit"), parameters.get("max_drawdown"))
    drawdown_source = row.get("max_drawdown")
    if leaderboard_is_missing(drawdown_source):
        drawdown_source = stats.get("max_drawdown")
    drawdown_pct = leaderboard_drawdown_fraction(drawdown_source)
    drawdown_money = leaderboard_drawdown_amount(row, stats=stats)
    trades = leaderboard_float(row.get("trades"), stats.get("trades"))
    wins = leaderboard_float(row.get("profit_trades"), stats.get("profit_trades"))
    losses = leaderboard_float(row.get("loss_trades"), stats.get("loss_trades"))
    net_pnl = leaderboard_float(row.get("net_pnl"), stats.get("net_pnl"))
    win_rate = leaderboard_float(row.get("win_rate"), stats.get("win_rate"))
    profit_factor = leaderboard_float(row.get("profit_factor"), stats.get("profit_factor"))
    ending_equity = leaderboard_float(row.get("ending_equity"), stats.get("ending_equity"))
    sharpe_ratio = leaderboard_float(stats.get("sharpe_ratio"))
    sharpe_status = str(stats.get("sharpe_status", "") or "-")
    sharpe_source = leaderboard_text(stats.get("sharpe_source"), default="-")
    mt5_raw_sharpe = leaderboard_float(stats.get("mt5_report_sharpe_ratio"))
    sharpe_periods = leaderboard_float(stats.get("sharpe_periods"))
    sharpe_factor = leaderboard_float(stats.get("sharpe_annualization_factor"))
    sortino_ratio = leaderboard_float(stats.get("sortino_ratio"))
    sortino_status = str(stats.get("sortino_status", "") or "-")
    calmar_ratio = leaderboard_float(stats.get("calmar_ratio"))
    calmar_status = str(stats.get("calmar_status", "") or "-")
    expectancy = leaderboard_float(stats.get("expectancy"), stats.get("expected_payoff"))
    expectancy_pct = leaderboard_float(stats.get("expectancy_pct"))
    annualized_return_pct = leaderboard_float(stats.get("annualized_return_pct"))
    quality_status = leaderboard_text(stats.get("quality_status"), row.get("quality_status"), default="-")
    quality_severity = leaderboard_text(stats.get("quality_severity"), row.get("quality_severity"), default="-")
    quality_min_trades = leaderboard_float(stats.get("quality_min_trades"), row.get("quality_min_trades"))
    quality_reason = leaderboard_text(stats.get("quality_reason"), row.get("quality_reason"), default="-")
    quality_recommendation = leaderboard_text(
        stats.get("quality_recommendation"),
        row.get("quality_recommendation"),
        default="-",
    )
    if win_rate > 1.0:
        win_rate /= 100.0
    profit_pct = (net_pnl / deposit * 100.0) if deposit > 0 else 0.0
    total_return_pct = leaderboard_float(stats.get("total_return_pct"), profit_pct)
    run_id = leaderboard_text(row.get("run_id"), manifest.get("run_id"), parameters.get("run_id"), default="-")
    job_id = leaderboard_text(row.get("job_id"), manifest.get("job_id"), parameters.get("job_id"), default="-")
    config_snapshot_path = leaderboard_text(
        row.get("config_snapshot_path"),
        parameters.get("config_snapshot_path"),
        notes.get("config_snapshot_path"),
        default="-",
    )
    reproducibility_status = leaderboard_text(row.get("reproducibility_status"), default="-")
    reproducibility_reason = leaderboard_text(row.get("reproducibility_reason"), default="-")
    reproducibility_next_step = leaderboard_text(row.get("reproducibility_next_step"), default="-")
    validation_status = leaderboard_text(row.get("validation_status"), default="-")
    validation_score = leaderboard_float(row.get("validation_score"))
    validation_reason = leaderboard_text(row.get("validation_reason"), default="-")
    validation_next_step = leaderboard_text(row.get("validation_next_step"), default="-")
    parity_score = leaderboard_float(row.get("parity_score"))
    error_summary = leaderboard_text(row.get("error_summary"), stats.get("error_summary"), default="")

    lines = [
        "Leaderboard run details",
        "",
        f"Run: {leaderboard_text(row.get('created_at'), default='-')} | {leaderboard_text(row.get('run_type'), default='-')} | status={leaderboard_text(row.get('status'), default='-')}",
        f"Run Id: {run_id}",
        f"Job Id: {job_id}",
        f"Model Id: {model_id}",
        f"Symbol: {symbol} | timeframe={timeframe}",
        f"Stack: family={leaderboard_text(row.get('stack_family'), parameters.get('stack_family'), default='-')} | variant={stack_variant_display}",
        f"Scenario/preset: scenario={leaderboard_text(notes.get('selected_scenario'), parameters.get('selected_stack_scenario'), default='-')} | preset={leaderboard_text(notes.get('selected_preset'), default='-')}",
        "",
        "Reproducibility passport",
        f"Status: {reproducibility_status}",
        f"Reason: {reproducibility_reason}",
        f"Next step: {reproducibility_next_step}",
        f"Error summary: {error_summary or '-'}",
        "",
        "Foundation validation",
        f"Status: {validation_status} | score={validation_score:.2f}/100 | parity={parity_score:.2f}/100",
        f"Reason: {validation_reason}",
        f"Next step: {validation_next_step}",
        "",
        "Periods",
        f"Training: {leaderboard_text(row.get('train_start_date'), parameters.get('train_start_date'), default='-')} .. {leaderboard_text(row.get('train_end_date'), parameters.get('train_end_date'), default='-')}",
        f"Backtest: {leaderboard_text(row.get('test_start_date'), manifest.get('start_date'), parameters.get('start_date'), default='-')} .. {leaderboard_text(row.get('test_end_date'), manifest.get('end_date'), parameters.get('end_date'), default='-')}",
        "",
        "Risk and execution",
        f"Initial deposit: {deposit:.2f}",
        f"Risk per trade: {risk * 100:.2f}%",
        f"Entry confidence: {entry_confidence:.2f}",
        f"Mamba-2 Blend: {blend_text}",
        f"Max DD limit: {max_dd_limit * 100:.2f}%",
        f"Profit-lock trigger/giveback: {leaderboard_float(row.get('profit_lock_trigger'), parameters.get('profit_lock_trigger')) * 100:.2f}% / {leaderboard_float(row.get('profit_lock_giveback'), parameters.get('profit_lock_giveback')) * 100:.2f}%",
        f"Lot: {leaderboard_text(row.get('lot_mode'), parameters.get('lot_mode'), default='-')} / {leaderboard_float(row.get('fixed_lot'), parameters.get('fixed_lot')):.2f}",
        f"Engine: {leaderboard_text(row.get('backtest_engine'), parameters.get('backtest_engine'), default='-')} | execution={leaderboard_text(row.get('backtest_execution_mode'), parameters.get('backtest_execution_mode'), default='-')}/{leaderboard_text(row.get('backtest_execution_timeframe'), parameters.get('backtest_execution_timeframe'), default='-')}",
        f"Close on flat signal: {leaderboard_text(row.get('backtest_close_on_flat_signal'), parameters.get('backtest_close_on_flat_signal'), default='-')}",
        "",
        "Result metrics",
        f"Trades: {trades:.0f} | profitable={wins:.0f} | losing={losses:.0f}",
        f"Win rate: {win_rate:.2%}",
        f"Net PnL: {net_pnl:.2f} | profit pct: {profit_pct:.2f}% | total return: {total_return_pct:.2f}%",
        f"Annualized Sharpe: {sharpe_ratio:.2f} | status={sharpe_status}",
        f"Sharpe source: {sharpe_source} | periods={sharpe_periods:.0f} | annualization={sharpe_factor:.2f} | MT5 raw={mt5_raw_sharpe:.2f}",
        f"Sortino: {sortino_ratio:.2f} | status={sortino_status}",
        f"Calmar: {calmar_ratio:.2f} | status={calmar_status} | annualized return={annualized_return_pct:.2f}%",
        f"Expectancy: {expectancy:.2f} per trade | expectancy pct={expectancy_pct:.4%}",
        f"Profit factor: {profit_factor:.2f}",
        f"Ending equity: {ending_equity:.2f}",
        f"Drawdown: amount={drawdown_money:.2f} | relative={drawdown_pct:.2%}",
        "",
        "Evidence quality gate",
        f"Quality: {quality_status} | severity={quality_severity} | min trades={quality_min_trades:.0f}",
        f"Reason: {quality_reason}",
        f"Recommended next step: {quality_recommendation}",
        "",
        "Files",
        f"Manifest: {leaderboard_text(row.get('manifest_path'), default='-')}",
        f"Config snapshot: {config_snapshot_path}",
        f"Report: {leaderboard_text(row.get('report_path'), default='-')}",
        f"Parity compare: {leaderboard_text(row.get('parity_compare_path'), default='-')}",
    ]
    lines.extend(signal_summary_lines)
    for label, key in (
        ("Trades", "trades_path"),
        ("Equity", "equity_path"),
        ("Signal file", "signal_file"),
        ("Signal summary", "signal_summary_path"),
        ("Decision report", "decision_report_path"),
        ("MT5 report", "report_file"),
    ):
        value = leaderboard_text(artifacts.get(key))
        if value:
            lines.append(f"{label}: {value}")
    return "\n".join(lines)
