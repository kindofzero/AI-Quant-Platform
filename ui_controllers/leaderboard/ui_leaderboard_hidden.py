from __future__ import annotations

from ui_controllers.leaderboard.ui_leaderboard_formatting import (
    leaderboard_drawdown_amount,
    leaderboard_drawdown_fraction,
    leaderboard_float,
    leaderboard_text,
)

HIDDEN_LEADERBOARD_COLUMNS = [
    "reason",
    "time",
    "run_type",
    "model_id",
    "symbol",
    "tf",
    "family",
    "variant",
    "deposit",
    "risk",
    "trades",
    "win_rate",
    "net_pnl",
    "dd_amount",
    "dd_pct",
    "report",
]

HIDDEN_LEADERBOARD_COLUMN_WIDTHS = {
    "reason": 120,
    "time": 170,
    "run_type": 150,
    "model_id": 85,
    "symbol": 95,
    "tf": 70,
    "family": 130,
    "variant": 130,
    "deposit": 95,
    "risk": 80,
    "trades": 80,
    "win_rate": 90,
    "net_pnl": 100,
    "dd_amount": 95,
    "dd_pct": 90,
    "report": 420,
}


def build_hidden_leaderboard_values(
    row: dict[str, object],
    *,
    model_display_id: str,
    variant_display_name: str,
) -> tuple[object, ...]:
    report_path = leaderboard_text(
        row.get("report_path"),
        row.get("parity_compare_path"),
        row.get("manifest_path"),
        default="-",
    )
    drawdown = leaderboard_drawdown_fraction(row.get("max_drawdown"))
    drawdown_amount = leaderboard_drawdown_amount(row)
    return (
        leaderboard_text(row.get("_hidden_reason"), default="-"),
        leaderboard_text(row.get("created_at"), default="-"),
        leaderboard_text(row.get("run_type"), default="-"),
        model_display_id,
        leaderboard_text(row.get("symbol"), default="-"),
        leaderboard_text(row.get("timeframe"), default="-"),
        leaderboard_text(row.get("stack_family"), default="-"),
        variant_display_name,
        f"{leaderboard_float(row.get('initial_deposit')):.2f}",
        f"{leaderboard_float(row.get('risk_per_trade')) * 100:.2f}%",
        f"{leaderboard_float(row.get('trades')):.0f}",
        f"{leaderboard_float(row.get('win_rate')):.2%}",
        f"{leaderboard_float(row.get('net_pnl')):.2f}",
        f"{drawdown_amount:.2f}",
        f"{drawdown:.2%}",
        report_path,
    )
