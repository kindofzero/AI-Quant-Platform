from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from training.experiment_leaderboard import ExperimentLeaderboard
from ui_controllers.leaderboard.ui_leaderboard_formatting import leaderboard_text

DELETE_KEY_FIELDS = (
    "created_at",
    "run_type",
    "symbol",
    "timeframe",
    "stack_family",
    "stack_variant",
    "report_path",
    "manifest_path",
    "parity_compare_path",
)


@dataclass(slots=True)
class LeaderboardDeleteResult:
    removed_count: int
    skipped_count: int
    selected_backup: Path
    registry_backup: Path
    csv_backup: Path
    backup_dir: Path


def leaderboard_delete_key(row: dict[str, object]) -> tuple[str, ...]:
    return tuple(leaderboard_text(row.get(field), default="").strip() for field in DELETE_KEY_FIELDS)


def is_deletable_leaderboard_backtest(row: dict[str, object]) -> bool:
    run_type = leaderboard_text(row.get("run_type"), default="").lower()
    return "backtest" in run_type


def split_deletable_rows(rows: list[dict[str, object]]) -> tuple[list[dict[str, object]], int]:
    deletable = [row for row in rows if is_deletable_leaderboard_backtest(row)]
    return deletable, len(rows) - len(deletable)


def delete_leaderboard_backtests(
    *,
    selected_rows: list[dict[str, object]],
    registry_path: Path,
    csv_path: Path,
    project_root: Path,
) -> LeaderboardDeleteResult:
    deletable_rows, skipped_count = split_deletable_rows(selected_rows)
    if not deletable_rows:
        raise ValueError("no_deletable_backtest_rows")
    if not registry_path.exists():
        raise FileNotFoundError(str(registry_path))

    registry_payload = json.loads(registry_path.read_text(encoding="utf-8"))
    if not isinstance(registry_payload, list):
        raise ValueError("experiment_registry_unexpected_format")

    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    backup_dir = csv_path.parent / "deleted_backtests"
    backup_dir.mkdir(parents=True, exist_ok=True)
    selected_backup = backup_dir / f"selected_backtests_{timestamp}.json"
    registry_backup = backup_dir / f"experiment_registry_before_delete_{timestamp}.json"
    csv_backup = backup_dir / f"experiment_leaderboard_before_delete_{timestamp}.csv"

    selected_backup.write_text(json.dumps(deletable_rows, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    registry_backup.write_text(json.dumps(registry_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if csv_path.exists():
        csv_backup.write_bytes(csv_path.read_bytes())

    delete_keys = {leaderboard_delete_key(row) for row in deletable_rows}
    remaining_rows: list[dict[str, Any]] = []
    removed_rows: list[dict[str, Any]] = []
    for row in registry_payload:
        if isinstance(row, dict) and leaderboard_delete_key(row) in delete_keys:
            removed_rows.append(row)
        else:
            remaining_rows.append(row)

    if not removed_rows:
        raise LookupError(str(selected_backup))

    try:
        registry_path.write_text(json.dumps(remaining_rows, indent=2, ensure_ascii=False), encoding="utf-8")
        ExperimentLeaderboard(project_root).rebuild()
    except Exception:
        registry_path.write_text(json.dumps(registry_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            ExperimentLeaderboard(project_root).rebuild()
        except Exception:
            pass
        raise

    return LeaderboardDeleteResult(
        removed_count=len(removed_rows),
        skipped_count=skipped_count,
        selected_backup=selected_backup,
        registry_backup=registry_backup,
        csv_backup=csv_backup,
        backup_dir=backup_dir,
    )
