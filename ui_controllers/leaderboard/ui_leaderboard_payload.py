from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import pandas as pd
from ui_controllers.leaderboard.leaderboard_csv_cache import read_leaderboard_csv

from stack_aliases import LEGACY_MAMBA_STYLE_FAMILY, MAMBA_STYLE_FAMILY, canonical_stack_family
from ui_controllers.leaderboard.ui_leaderboard_formatting import (
    build_leaderboard_tree_record,
    format_leaderboard_best,
    leaderboard_zero_filter_reason,
)


def load_leaderboard_payload(
    *,
    summary_path: Path,
    table_path: Path,
    filters: dict[str, object],
    max_visible_rows: int = 800,
    model_display_id: Callable[[dict[str, object]], str],
    variant_display_name: Callable[[object], str],
    blend_text: Callable[[dict[str, object]], str],
) -> dict[str, object]:
    family_filter = str(filters.get("family", "all") or "all")
    run_type_filter = str(filters.get("run_type", "all") or "all")
    symbol_filter = str(filters.get("symbol", "") or "")
    show_python = bool(filters.get("show_python", True))
    show_mt5 = bool(filters.get("show_mt5", True))
    if not table_path.exists():
        return {
            "missing": True,
            "silent": bool(filters.get("silent", False)),
            "rows": [],
            "hidden_rows": [],
            "status": "Leaderboard files do not exist yet. Run training or backtests first.",
        }

    frame = read_leaderboard_csv(table_path)
    filtered = frame.copy()
    if family_filter != "all" and "stack_family" in filtered.columns:
        filtered = filtered.loc[filtered["stack_family"].astype(str).map(canonical_stack_family) == family_filter]
    if run_type_filter != "all" and "run_type" in filtered.columns:
        filtered = filtered.loc[filtered["run_type"].astype(str).str.lower() == run_type_filter]
    apply_backtest_type_filter = run_type_filter == "all"
    if apply_backtest_type_filter and (show_python or show_mt5) and "run_type" in filtered.columns:
        allowed_run_types: set[str] = set()
        if show_python:
            allowed_run_types.add("python_backtest")
        if show_mt5:
            allowed_run_types.add("mt5_backtest")
        filtered = filtered.loc[filtered["run_type"].astype(str).str.lower().isin(allowed_run_types)]
    if symbol_filter and "symbol" in filtered.columns:
        filtered = filtered.loc[filtered["symbol"].astype(str).str.upper().str.contains(symbol_filter, na=False)]
    if "created_at" in filtered.columns:
        filtered = filtered.sort_values(by="created_at", ascending=False, kind="stable")

    rows: list[dict[str, object]] = []
    hidden_rows: list[dict[str, object]] = []
    row_errors: list[str] = []
    visible_total = 0
    for _, row in filtered.iterrows():
        row_payload = {
            key: (value.item() if hasattr(value, "item") else value)
            for key, value in row.to_dict().items()
        }
        hidden_reason = leaderboard_zero_filter_reason(row_payload)
        if hidden_reason:
            row_payload["_hidden_reason"] = hidden_reason
            hidden_rows.append(row_payload)
            continue

        visible_total += 1
        if len(rows) >= max_visible_rows:
            continue
        try:
            display_model_id = model_display_id(row_payload)
        except Exception as exc:
            display_model_id = str(row_payload.get("model_id") or row_payload.get("model_version_id") or "-")
            row_errors.append(f"model_id fallback: {exc}")
        try:
            display_variant = variant_display_name(row_payload.get("stack_variant", "-"))
        except Exception as exc:
            display_variant = str(row_payload.get("stack_variant") or "-")
            row_errors.append(f"variant fallback: {exc}")
        try:
            display_blend = blend_text(row_payload)
        except Exception as exc:
            display_blend = str(row_payload.get("blend_weight") or "-")
            row_errors.append(f"blend fallback: {exc}")
        try:
            rows.append(
                build_leaderboard_tree_record(
                    row_payload,
                    model_display_id=display_model_id,
                    variant_display_name=display_variant,
                    blend_text=display_blend,
                )
            )
        except Exception as exc:
            row_errors.append(f"row skipped: {exc}")

    summary_payload: dict[str, object] = {}
    if summary_path.exists():
        try:
            summary_payload = pd.read_json(summary_path, typ="series").to_dict()  # type: ignore[assignment]
        except Exception:
            try:
                summary_payload = json.loads(summary_path.read_text(encoding="utf-8"))
            except Exception:
                summary_payload = {}
    best_block = dict(summary_payload.get("best", {}) or {})
    by_family = dict(best_block.get("by_family", {}) or {})
    mode_label = f"{'Python' if show_python else ''}{'+' if show_python and show_mt5 else ''}{'MT5' if show_mt5 else ''}{'all' if not show_python and not show_mt5 else ''}"
    if not apply_backtest_type_filter:
        mode_label = "ignored for selected run type"
    shown_note = f"{len(rows)}/{visible_total}" if visible_total > len(rows) else str(visible_total)
    status = (
        f"Leaderboard loaded: {shown_note} visible rows | hidden zero tests={len(hidden_rows)} | "
        f"family={family_filter} | run_type={run_type_filter} | backtests={mode_label} | symbol filter={symbol_filter or '-'}"
    )
    if row_errors:
        status += f" | row warnings={len(row_errors)}"
    return {
        "missing": False,
        "silent": bool(filters.get("silent", False)),
        "rows": rows,
        "hidden_rows": hidden_rows,
        "status": status,
        "row_errors": row_errors[:25],
        "log": (
            f"Leaderboard refreshed | visible={visible_total} | shown={len(rows)} | hidden_zero={len(hidden_rows)} | "
            f"family={family_filter} | run_type={run_type_filter} | show_python={show_python} | show_mt5={show_mt5} | "
            f"row_warnings={len(row_errors)}"
        ),
        "best_overall": format_leaderboard_best("Best Overall", best_block.get("overall")),
        "best_current": format_leaderboard_best("Best Current", by_family.get("current")),
        "best_next_gen": format_leaderboard_best("Best Next Gen", by_family.get("next_gen")),
        "best_mamba_style": format_leaderboard_best(
            "Best Mamba Style",
            by_family.get(MAMBA_STYLE_FAMILY) or by_family.get(LEGACY_MAMBA_STYLE_FAMILY),
        ),
        "best_xlstm_chronos": format_leaderboard_best("Best xLSTM + Chronos", by_family.get("xlstm_chronos_lab")),
    }
