from __future__ import annotations

from typing import Any


def apply_leaderboard_payload(ui: Any, payload: dict[str, object]) -> None:
    ui._leaderboard_refresh_running = False
    ui._leaderboard_refresh_thread = None
    ui._leaderboard_refresh_started_at = 0.0
    loading_bar = getattr(ui, "leaderboard_loading_bar", None)
    if loading_bar is not None:
        try:
            loading_bar.stop()
        except Exception:
            pass
    if not hasattr(ui, "leaderboard_tree"):
        return
    signature = payload.get("refresh_signature")
    if isinstance(signature, tuple):
        ui._leaderboard_last_refresh_signature = signature
    render_token = object()
    ui._leaderboard_render_token = render_token
    for item_id in ui.leaderboard_tree.get_children():
        ui.leaderboard_tree.delete(item_id)
    ui.leaderboard_rows.clear()
    ui.leaderboard_row_payloads.clear()
    ui.hidden_zero_leaderboard_rows = list(payload.get("hidden_rows", []) or [])
    ui._update_hidden_zero_leaderboard_button()

    if bool(payload.get("missing", False)):
        if hasattr(ui, "_stop_small_loader"):
            ui._stop_small_loader("leaderboard", "Leaderboard: даних ще немає.")
        ui.leaderboard_status_var.set(str(payload.get("status", "Leaderboard files do not exist yet.")))
        ui.leaderboard_best_overall_var.set("Best Overall: -")
        ui.leaderboard_best_current_var.set("Best Current: -")
        ui.leaderboard_best_next_gen_var.set("Best Next Gen: -")
        ui.leaderboard_best_mamba_style_var.set("Best Mamba Style: -")
        ui.leaderboard_best_xlstm_chronos_var.set("Best xLSTM + Chronos: -")
        return

    ui.leaderboard_best_overall_var.set(str(payload.get("best_overall", "Best Overall: -")))
    ui.leaderboard_best_current_var.set(str(payload.get("best_current", "Best Current: -")))
    ui.leaderboard_best_next_gen_var.set(str(payload.get("best_next_gen", "Best Next Gen: -")))
    ui.leaderboard_best_mamba_style_var.set(str(payload.get("best_mamba_style", "Best Mamba Style: -")))
    ui.leaderboard_best_xlstm_chronos_var.set(str(payload.get("best_xlstm_chronos", "Best xLSTM + Chronos: -")))
    rows = [row for row in list(payload.get("rows", []) or []) if isinstance(row, dict)]
    total = len(rows)
    chunk_size = 120
    ui.leaderboard_status_var.set(f"Rendering leaderboard rows: 0/{total}")

    def insert_chunk(start_index: int = 0) -> None:
        if ui._leaderboard_render_token is not render_token or not hasattr(ui, "leaderboard_tree"):
            return
        end_index = min(start_index + chunk_size, total)
        for row in rows[start_index:end_index]:
            item_id = ui.leaderboard_tree.insert("", "end", values=tuple(row.get("values", ())))
            ui.leaderboard_rows[str(row.get("key", item_id))] = item_id
            ui.leaderboard_row_payloads[item_id] = dict(row.get("payload", {}) or {})
        if end_index < total:
            ui.leaderboard_status_var.set(f"Rendering leaderboard rows: {end_index}/{total}")
            ui.root.after(1, lambda: insert_chunk(end_index))
            return
        ui._configure_leaderboard_tree_sorting()
        ui._update_hidden_zero_leaderboard_button()
        ui.leaderboard_status_var.set(str(payload.get("status", "Leaderboard loaded.")))
        if hasattr(ui, "_stop_small_loader"):
            ui._stop_small_loader("leaderboard", "Leaderboard оновлено.")
        ui.status_var.set("Leaderboard готовий: таблиця оновлена без блокування UI.")
        if not bool(payload.get("silent", False)):
            ui._append_log(str(payload.get("log", "Leaderboard refreshed")))
            ui._refresh_top_models_panel()

    insert_chunk()
