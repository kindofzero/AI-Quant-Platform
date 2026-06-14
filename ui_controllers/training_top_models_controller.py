from __future__ import annotations

import json
import math
import threading
import time
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any
import tkinter as tk

import pandas as pd

from stack_aliases import canonical_stack_family


class TrainingTopModelsController:
    """AI Top 10 trained-model ranking and selection actions."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _is_current_top_model_candidate(self, candidate: dict[str, object], identity: dict[str, str]) -> bool:
            record = dict(candidate.get("trained_record", {}) or {})
            if record and self._is_current_trained_model_record(record, identity):
                return True

            has_record_identity = any(
                str(record.get(key, "") or "").strip()
                for key in ("status_file", "activated_from_version", "model_version_id", "trained_at")
            )
            if has_record_identity:
                return False

            return (
                str(candidate.get("symbol", "") or "").strip().upper() == identity.get("symbol", "")
                and str(candidate.get("timeframe", "") or "").strip().upper() == identity.get("timeframe", "")
                and canonical_stack_family(candidate.get("family", "") or "") == identity.get("stack_family", "")
            )
    def _retag_current_top_model_row(self) -> str:
            if self.top_models_tree is None:
                return ""
            identity = self._current_trained_model_identity()
            current_item_id = ""
            for item_id, candidate in self.top_model_records.items():
                if self._is_current_top_model_candidate(candidate, identity):
                    current_item_id = item_id
                    break

            for item_id in self.top_model_records:
                tags = ("current_model",) if item_id == current_item_id else ("top_model",)
                self.top_models_tree.item(item_id, tags=tags)
            return current_item_id
    def _schedule_top_models_refresh(self, delay_ms: int | None = None) -> None:
            delay_ms = self._coalesced_background_delay_ms(delay_ms, "_background_refresh_interval_ms")
            existing_job = getattr(self, "_top_models_refresh_job", None)
            if existing_job:
                try:
                    self.root.after_cancel(existing_job)
                except tk.TclError:
                    pass
            self._top_models_refresh_job = self.root.after(delay_ms, self._run_scheduled_top_models_refresh)
    def _run_scheduled_top_models_refresh(self) -> None:
            self._top_models_refresh_job = None
            try:
                self._refresh_top_models_panel()
            except Exception as exc:
                self._append_log(f"Scheduled AI Top refresh failed: {exc}")
    def _top_models_source_signature(self) -> tuple[float, float, float, float]:
            leaderboard_mtime = 0.0
            model_registry_mtime = 0.0
            parity_mtime = 0.0
            decision_mtime = 0.0
            try:
                leaderboard_mtime = float(self.leaderboard_csv_path.stat().st_mtime)
            except Exception:
                leaderboard_mtime = 0.0
            try:
                models_root = Path(getattr(self.app, "root", Path.cwd())) / "models"
                candidates = list(models_root.rglob("*_stack_status.json")) if models_root.exists() else []
                model_registry_mtime = max((float(path.stat().st_mtime) for path in candidates), default=0.0)
            except Exception:
                model_registry_mtime = 0.0
            try:
                parity_root = Path("outputs") / "parity"
                parity_reports = list(parity_root.glob("python_backtest_*.json")) if parity_root.exists() else []
                parity_mtime = max((float(path.stat().st_mtime) for path in parity_reports), default=0.0)
            except Exception:
                parity_mtime = 0.0
            try:
                decision_root = Path("outputs") / "decision_reports"
                decision_reports = list(decision_root.glob("decision_*.json")) if decision_root.exists() else []
                decision_mtime = max((float(path.stat().st_mtime) for path in decision_reports), default=0.0)
            except Exception:
                decision_mtime = 0.0
            return leaderboard_mtime, model_registry_mtime, parity_mtime, decision_mtime
    def _configure_top_models_tree_sorting(self) -> None:
            if self.top_models_tree is None:
                return
            for column in self.top_models_tree["columns"]:
                self.top_models_tree.heading(
                    column,
                    text=self._top_models_heading_text(str(column)),
                    command=lambda col=str(column): self._sort_top_models_tree_by(col),
                )
    def _top_models_heading_text(self, column: str) -> str:
            label = self._tree_heading_label(column)
            if column != self.top_models_sort_column:
                return label
            arrow = "↓" if self.top_models_sort_descending else "↑"
            return f"{label} {arrow}"
    def _top_models_sort_key(self, column: str, value: object) -> object:
            if column in {"rank", "ai_score", "best_pnl", "net_pnl", "monthly", "win", "pf", "dd", "trades", "risk"}:
                return self._parse_tree_number(value)
            return str(value or "").strip().lower()
    def _sort_top_models_tree_by(self, column: str) -> None:
            if self.top_models_tree is None:
                return
            if self.top_models_sort_column == column:
                self.top_models_sort_descending = not self.top_models_sort_descending
            else:
                self.top_models_sort_column = column
                self.top_models_sort_descending = column in {"ai_score", "best_pnl", "net_pnl", "monthly", "win", "pf", "trades"}

            columns = list(self.top_models_tree["columns"])
            column_index = columns.index(column)
            rows: list[tuple[object, str]] = []
            for item_id in self.top_models_tree.get_children(""):
                values = self.top_models_tree.item(item_id, "values")
                raw_value = values[column_index] if column_index < len(values) else ""
                rows.append((self._top_models_sort_key(column, raw_value), item_id))
            rows.sort(key=lambda item: item[0], reverse=self.top_models_sort_descending)
            for new_index, (_key, item_id) in enumerate(rows):
                self.top_models_tree.move(item_id, "", new_index)
            self._configure_top_models_tree_sorting()
            direction = "desc" if self.top_models_sort_descending else "asc"
            self.top_models_status_var.set(f"AI Top 10 sorted by {column.replace('_', ' ')} ({direction})")
    def _top_model_static_verdict(self, family: str, variant: str, symbol: str, timeframe: str) -> str:
            key = (canonical_stack_family(family), self._canonical_stack_variant_key(variant), symbol.upper(), timeframe.upper())
            verdicts = {
                ("mamba_style", "mamba_style", "XAUUSD", "M15"): (
                    "Поточний фаворит для золота: найбільше перевірок, висока повторюваність, але агресивні прогони треба запускати тільки з risk cap."
                ),
                ("next_gen", "ngse", "BTCUSD", "M15"): (
                    "Найсильніший BTC-кандидат: NGSE (Next-Gen Sequence Ensemble) дає сильний win rate і PF на M1/backtrader replay, потребує ще forward-перевірки."
                ),
                ("mamba2_ssd_lab", "mamba2_ssd_wsl", "XAUUSD", "M15"): (
                    "Нова Mamba-2 SSD гілка: дуже перспективна, всі наявні прогони позитивні, але історії ще менше ніж у mamba_style."
                ),
                ("mamba_style", "mamba_style", "EURUSD", "M15"): (
                    "Робоча EURUSD модель, але неоднорідна: краще тільки risk 1%, strict risk і додаткова MT5-перевірка."
                ),
                ("xlstm_chronos_lab", "xlstm_chronos_track", "XAUUSD", "M15"): (
                    "Спокійний backup/benchmark для XAUUSD: менше прибутку, зате корисна як контрольний стек."
                ),
                ("mamba_style", "mamba_style", "USDJPY", "M15"): (
                    "USDJPY має один сильний прогін, але є великі мінуси; не піднімати в live без повторного forward/MT5 тесту."
                ),
            }
            return verdicts.get(key, "Автоматично оцінена модель: перевірити останній forward-період і MT5 parity перед live.")
    def _top_model_candidate_details(self, candidate: dict[str, object]) -> str:
            runs = int(candidate.get("runs", 0) or 0)
            trade_runs = int(candidate.get("trade_runs", 0) or 0)
            positive_runs = int(candidate.get("positive_runs", 0) or 0)
            negative_runs = int(candidate.get("negative_runs", 0) or 0)
            best = dict(candidate.get("best_row", {}) or {})
            record = dict(candidate.get("trained_record", {}) or {})
            scenario_key = self._top_model_scenario_label(candidate)
            lines = [
                f"AI rank #{candidate.get('rank', '-')}: {candidate.get('family', '-')} / {self._display_stack_variant_name(candidate.get('variant', '-'))} | {candidate.get('symbol', '-')} {candidate.get('timeframe', '-')}",
                f"AI score: {float(candidate.get('score', 0.0) or 0.0):.1f}/100",
                f"Scenario used for these metrics: {scenario_key}",
                "",
                "Чому модель у топі:",
                str(candidate.get("verdict", "-") or "-"),
                "",
                "Статистика по leaderboard:",
                f"- runs: {runs} | trade runs: {trade_runs} | positive: {positive_runs} | negative: {negative_runs}",
                f"- best win: {float(candidate.get('median_win', 0.0) or 0.0):.2%}",
                f"- best monthly profit: {float(candidate.get('median_monthly_return', 0.0) or 0.0):.2%}/month",
                f"- best profit factor: {float(candidate.get('median_pf', 0.0) or 0.0):.2f}",
                f"- best drawdown: {float(candidate.get('median_dd', 0.0) or 0.0):.2%}",
                f"- ranking weights use the best valid backtest only: win rate 34%, monthly profit 28%, drawdown 24%, PF 8%, trade depth 4%, artifact readiness 2%",
                "",
                "Найкращий торговий прогін у leaderboard:",
                f"- period: {best.get('test_start_date', '-') or '-'} .. {best.get('test_end_date', '-') or '-'}",
                f"- run type: {best.get('run_type', '-') or '-'} | engine: {best.get('backtest_engine', '-') or '-'} | execution: {best.get('backtest_execution_mode', '-') or '-'} / {best.get('backtest_execution_timeframe', '-') or '-'}",
                f"- PnL: {self._leaderboard_float(best.get('net_pnl')):.2f} | win: {self._leaderboard_float(best.get('win_rate')):.2%} | PF: {self._leaderboard_float(best.get('profit_factor')):.2f}",
                f"- Net PnL used in Top 10: {float(candidate.get('total_net_pnl', 0.0) or 0.0):.2f}",
                f"- monthly profit: {self._leaderboard_monthly_profit_label(best)}",
                f"- DD: {self._leaderboard_drawdown_fraction(best.get('max_drawdown')):.2%} | trades: {self._leaderboard_float(best.get('trades')):.0f} | risk: {self._top_model_risk_label(best, is_catalog_rank=str(candidate.get('ranking_source', '') or '') == 'trained_catalog')}",
                "",
                "Стан натренованої моделі:",
                f"- trained_at: {record.get('trained_at', '-') or '-'}",
                f"- status: {record.get('summary_status', '-') or '-'}",
                f"- scenario: {scenario_key}",
                f"- status file: {record.get('status_file', '-') or '-'}",
                "",
                "Рекомендація:",
                "Перед live використовуй однаковий risk/deposit у Python backtest, MT5 tester і dry-run. Не обирай модель лише по максимальному PnL, якщо DD високий або було мало прогонів.",
            ]
            if str(candidate.get("ranking_source", "") or "") == "trained_catalog":
                insert_at = 19
                lines[insert_at:insert_at] = [
                    "",
                    "Fallback training evidence:",
                    f"- Backtest PnL: {best.get('display_best_pnl', 'No BT')} | risk: {best.get('display_risk', 'BT req')}",
                    f"- Mamba-2 sidecar accuracy: {best.get('display_monthly', '-')}",
                    f"- Evidence accuracy shown in Win column: {best.get('display_win', '-')}",
                    f"- CatBoost walk-forward shown in PF column: {best.get('display_pf', '-')}",
                    f"- Deep Director walk-forward shown in DD column: {best.get('display_dd', '-')}",
                    f"- Sidecar windows/rows shown in Trades column: {best.get('display_trades', '-')}",
                    f"- Sidecar train loss: {best.get('display_training_loss', '-')}",
                ]
            return "\n".join(lines)
    def _top_model_scenario_label(self, candidate: dict[str, object]) -> str:
            best = dict(candidate.get("best_row", {}) or {})
            record = dict(candidate.get("trained_record", {}) or {})
            for source in (best, record):
                for key in (
                    "scenario",
                    "selected_scenario",
                    "selected_stack_scenario",
                    "stack_scenario",
                    "scenario_key",
                ):
                    value = str(source.get(key, "") or "").strip()
                    if value and value.lower() not in {"-", "none", "nan", "null"}:
                        return value
            if record:
                guessed = str(self._suggest_scenario_for_model(record) or "").strip()
                if guessed:
                    return guessed
            family = str(candidate.get("family", best.get("stack_family", "")) or "")
            variant = str(candidate.get("variant", best.get("stack_variant", "")) or "")
            symbol = str(candidate.get("symbol", best.get("symbol", "")) or "")
            timeframe = str(candidate.get("timeframe", best.get("timeframe", "")) or "")
            pseudo_record = {
                "stack_family": family,
                "stack_variant": variant,
                "symbol": symbol,
                "timeframe": timeframe,
            }
            guessed = str(self._suggest_scenario_for_model(pseudo_record) or "").strip()
            return guessed or "-"
    def _top_model_risk_label(self, best_row: dict[str, object], *, is_catalog_rank: bool) -> str:
            if is_catalog_rank:
                return str(best_row.get("display_risk", "") or "BT req")
            raw_value = best_row.get("risk_per_trade")
            if raw_value is None or str(raw_value).strip().lower() in {"", "-", "none", "nan", "null"}:
                return "n/a"
            try:
                value = float(raw_value)
            except (TypeError, ValueError):
                return "n/a"
            if not math.isfinite(value) or value <= 0:
                return "n/a"
            return f"{value:.2%}"
    def _rank_top_trained_models(self) -> list[dict[str, object]]:
            records = list(self.trained_model_catalog)
            if not records:
                try:
                    records = list(self.app.list_trained_model_stacks())
                except Exception:
                    records = []

            def orphan_backtest_rows() -> list[dict[str, object]]:
                rows: list[dict[str, object]] = []
                decision_cache: dict[tuple[str, str, str, str, str], dict[str, object]] = {}

                def matching_decision_report(
                    family: str,
                    symbol: str,
                    timeframe: str,
                    start_date: str,
                    end_date: str,
                ) -> dict[str, object]:
                    key = (family, symbol, timeframe, start_date, end_date)
                    if key in decision_cache:
                        return decision_cache[key]
                    start_token = str(start_date or "").replace("-", "")[:8]
                    end_token = str(end_date or "").replace("-", "")[:8]
                    if not start_token or not end_token:
                        decision_cache[key] = {}
                        return {}
                    pattern = f"decision_{family}_{symbol}_{timeframe}_{start_token}_{end_token}_*.json"
                    candidates = sorted(
                        (Path("outputs") / "decision_reports").glob(pattern),
                        key=lambda candidate: candidate.stat().st_mtime,
                        reverse=True,
                    )
                    for candidate in candidates:
                        try:
                            payload = json.loads(candidate.read_text(encoding="utf-8"))
                        except Exception:
                            continue
                        if isinstance(payload, dict):
                            decision_cache[key] = payload
                            return payload
                    decision_cache[key] = {}
                    return {}

                def nested_dict(payload: dict[str, object], key: str) -> dict[str, object]:
                    value = payload.get(key, {})
                    return value if isinstance(value, dict) else {}

                def first_text(*values: object) -> str:
                    for value in values:
                        text = str(value or "").strip()
                        if text and text.lower() not in {"-", "none", "nan", "null"}:
                            return text
                    return ""

                def first_float(*values: object, default: float = 0.0) -> float:
                    for value in values:
                        try:
                            number = float(value)
                        except (TypeError, ValueError):
                            continue
                        if math.isfinite(number):
                            return number
                    return default

                for path in (Path("outputs") / "parity").glob("python_backtest_*.json"):
                    try:
                        payload = json.loads(path.read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    stats = payload.get("stats", {})
                    if not isinstance(stats, dict):
                        continue
                    signal_summary = payload.get("signal_summary", {})
                    if not isinstance(signal_summary, dict):
                        signal_summary = {}
                    symbol = str(payload.get("symbol", signal_summary.get("symbol", "")) or "").strip().upper()
                    timeframe = str(payload.get("timeframe", signal_summary.get("timeframe", "")) or "").strip().upper()
                    family = canonical_stack_family(payload.get("stack_family", signal_summary.get("stack_family", "")) or "")
                    variant = self._canonical_stack_variant_key(payload.get("stack_variant", signal_summary.get("stack_variant", "")))
                    if not symbol or not timeframe or not family:
                        continue
                    trades = self._leaderboard_float(stats.get("trades"))
                    if trades <= 0:
                        continue
                    test_period = payload.get("test_period", {})
                    if not isinstance(test_period, dict):
                        test_period = {}
                    train_period = payload.get("training_period", {})
                    if not isinstance(train_period, dict):
                        train_period = {}
                    decision_report = matching_decision_report(
                        family,
                        symbol,
                        timeframe,
                        str(test_period.get("start_date", "") or ""),
                        str(test_period.get("end_date", "") or ""),
                    )
                    decision_stack = nested_dict(decision_report, "stack")
                    decision_model = nested_dict(decision_report, "model")
                    decision_risk = nested_dict(decision_report, "risk_and_execution")
                    decision_artifacts = nested_dict(decision_report, "artifacts")
                    try:
                        created_at = datetime.fromtimestamp(path.stat().st_mtime).isoformat()
                    except Exception:
                        created_at = ""
                    initial_deposit = first_float(
                        stats.get("initial_deposit"),
                        decision_risk.get("initial_deposit"),
                        default=500.0,
                    ) or 500.0
                    risk_per_trade = first_float(
                        stats.get("risk_per_trade"),
                        payload.get("risk_per_trade"),
                        decision_risk.get("risk_per_trade"),
                        default=0.0,
                    )
                    rows.append(
                        {
                            "run_type": str(payload.get("mode", "") or "python_backtest"),
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "stack_family": family,
                            "stack_variant": variant,
                            "scenario": first_text(
                                payload.get("selected_stack_scenario"),
                                payload.get("selected_scenario"),
                                payload.get("scenario"),
                                signal_summary.get("selected_stack_scenario"),
                                decision_stack.get("scenario"),
                                decision_model.get("selected_stack_scenario"),
                            ),
                            "status": "finished",
                            "run_id": path.stem,
                            "job_id": "",
                            "model_id": "",
                            "created_at": created_at,
                            "train_start_date": train_period.get("start_date", ""),
                            "train_end_date": train_period.get("end_date", ""),
                            "test_start_date": test_period.get("start_date", ""),
                            "test_end_date": test_period.get("end_date", ""),
                            "initial_deposit": initial_deposit,
                            "risk_per_trade": risk_per_trade,
                            "entry_confidence_threshold": 0.0,
                            "max_drawdown_limit": 0.0,
                            "profit_lock_trigger": 0.0,
                            "profit_lock_giveback": 0.0,
                            "lot_mode": "",
                            "fixed_lot": 0.0,
                            "backtest_engine": str(signal_summary.get("resolved_backtest_engine", "")),
                            "backtest_execution_mode": "m1_replay" if bool(payload.get("mt5_parity_mode")) else "",
                            "backtest_execution_timeframe": str(signal_summary.get("execution_timeframe", "")),
                            "wsl_mamba2_blend_weight": 0.0,
                            "score": self._leaderboard_float(stats.get("score")),
                            "net_pnl": self._leaderboard_float(stats.get("net_pnl")),
                            "win_rate": self._leaderboard_float(stats.get("win_rate")),
                            "profit_factor": self._leaderboard_float(stats.get("profit_factor")),
                            "sortino_ratio": self._leaderboard_float(stats.get("sortino_ratio")),
                            "calmar_ratio": self._leaderboard_float(stats.get("calmar_ratio")),
                            "expectancy": self._leaderboard_float(stats.get("expectancy")),
                            "quality_status": str(stats.get("quality_status", "") or ""),
                            "quality_severity": str(stats.get("quality_severity", "") or ""),
                            "quality_min_trades": self._leaderboard_float(stats.get("quality_min_trades")),
                            "quality_reason": str(stats.get("quality_reason", "") or ""),
                            "quality_recommendation": str(stats.get("quality_recommendation", "") or ""),
                            "max_drawdown": self._leaderboard_float(stats.get("max_drawdown")),
                            "max_drawdown_amount": self._leaderboard_float(stats.get("max_drawdown_amount")),
                            "ending_equity": self._leaderboard_float(stats.get("ending_equity")),
                            "report_path": str(path),
                            "manifest_path": str(decision_artifacts.get("manifest_path", "") or ""),
                            "notes": "Loaded from saved parity backtest report not present in current leaderboard CSV.",
                            "trades": trades,
                            "profit_trades": self._leaderboard_float(stats.get("profit_trades")),
                            "loss_trades": self._leaderboard_float(stats.get("loss_trades")),
                        }
                    )
                return rows

            def fallback_from_trained_catalog() -> list[dict[str, object]]:
                def full_status_record(record: dict[str, object]) -> dict[str, object]:
                    status_file = str(record.get("status_file", "") or "").strip()
                    if not status_file:
                        return dict(record)
                    try:
                        path = Path(status_file)
                        if path.exists():
                            loaded = json.loads(path.read_text(encoding="utf-8"))
                            if isinstance(loaded, dict):
                                merged = dict(record)
                                merged.update(loaded)
                                return merged
                    except Exception:
                        return dict(record)
                    return dict(record)

                def component_named(record: dict[str, object], name: str) -> dict[str, object]:
                    for component in list(record.get("components", []) or []):
                        if str(component.get("component", "") or "").strip().lower() == name:
                            return dict(component)
                    return {}

                def walk_forward_average(component: dict[str, object]) -> float:
                    metrics = component.get("metrics", {})
                    if not isinstance(metrics, dict):
                        return 0.0
                    rows = metrics.get("walk_forward_metrics", [])
                    values: list[float] = []
                    if isinstance(rows, list):
                        for row in rows:
                            if not isinstance(row, dict):
                                continue
                            try:
                                values.append(float(row.get("accuracy", 0.0) or 0.0))
                            except (TypeError, ValueError):
                                continue
                    return float(sum(values) / len(values)) if values else 0.0

                def sidecar_metric(record: dict[str, object], key: str, default: float = 0.0) -> float:
                    component = component_named(record, "wsl_mamba2_sidecar")
                    metrics = component.get("metrics", {})
                    if not isinstance(metrics, dict):
                        return default
                    try:
                        return float(metrics.get(key, default) or default)
                    except (TypeError, ValueError):
                        return default

                candidates: list[dict[str, object]] = []
                seen_status_files: set[str] = set()
                for raw_record in records:
                    record = full_status_record(dict(raw_record))
                    status = str(record.get("summary_status", record.get("status", "")) or "").strip().lower()
                    if status not in {"trained", "trained_with_warnings"}:
                        continue
                    status_file = str(record.get("status_file", "") or "").strip().lower()
                    if status_file and status_file in seen_status_files:
                        continue
                    if status_file:
                        seen_status_files.add(status_file)

                    family = canonical_stack_family(record.get("stack_family", "") or "")
                    variant = self._canonical_stack_variant_key(record.get("stack_variant", record.get("mamba_variant", "")))
                    symbol = str(record.get("symbol", "") or "").strip().upper()
                    timeframe = str(record.get("timeframe", "") or "").strip().upper()
                    if not family or not symbol or not timeframe:
                        continue

                    components = list(record.get("components", []) or [])
                    trained_components = [
                        component
                        for component in components
                        if str(component.get("status", "") or "").strip().lower() in {"trained", "ready"}
                    ]
                    component_score = (len(trained_components) / max(len(components), 1)) if components else 0.55

                    artifact_values = []
                    artifacts = record.get("artifacts", {})
                    if isinstance(artifacts, dict):
                        artifact_values.extend(str(path or "") for path in artifacts.values())
                    artifact_exists = record.get("artifact_exists", {})
                    if isinstance(artifact_exists, dict) and artifact_exists:
                        artifact_score = sum(1 for exists in artifact_exists.values() if bool(exists)) / max(len(artifact_exists), 1)
                    else:
                        checked_paths = [path for path in artifact_values if path]
                        if checked_paths:
                            artifact_score = sum(1 for path in checked_paths if Path(path).exists()) / max(len(checked_paths), 1)
                        else:
                            artifact_score = 0.45

                    scenario_key = self._suggest_scenario_for_model(record)
                    try:
                        scenario_info = scenario_rating(scenario_key)
                        scenario_score = float(scenario_info.get("score", 50.0) or 50.0) / 100.0
                    except Exception:
                        scenario_score = 0.5

                    has_wsl_sidecar = any(
                        str(component.get("component", "") or "").strip().lower() == "wsl_mamba2_sidecar"
                        and str(component.get("status", "") or "").strip().lower() == "trained"
                        for component in components
                    ) or any("mamba2" in path.lower() and path.lower().endswith(".pt") for path in artifact_values)
                    catboost_wf = walk_forward_average(component_named(record, "catboost_meta"))
                    director_wf = walk_forward_average(component_named(record, "deep_director_stack"))
                    sidecar_acc = sidecar_metric(record, "train_accuracy")
                    sidecar_loss = sidecar_metric(record, "train_loss")
                    sidecar_windows = sidecar_metric(record, "window_count")
                    sidecar_rows = sidecar_metric(record, "row_count")
                    component_count = len(components)
                    trained_component_count = len(trained_components)
                    dataset_samples = 0.0
                    for component in components:
                        try:
                            dataset_samples = max(dataset_samples, float(component.get("sample_count", 0.0) or 0.0))
                        except (TypeError, ValueError):
                            continue
                    evidence_accuracy = sidecar_acc or catboost_wf or director_wf
                    evidence_samples = sidecar_windows or sidecar_rows
                    status_score = 1.0 if status == "trained" else 0.72
                    family_bonus = 1.0 if family == "mamba2_ssd_lab" else 0.72
                    score = 100.0 * (
                        0.30 * status_score
                        + 0.24 * component_score
                        + 0.20 * artifact_score
                        + 0.12 * scenario_score
                        + 0.08 * family_bonus
                        + 0.06 * (1.0 if has_wsl_sidecar else 0.0)
                    )

                    best_row = {
                        "run_type": "trained_model",
                        "status": status,
                        "model_id": self._model_display_id_from_sources(record),
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "stack_family": family,
                        "stack_variant": variant,
                        "test_start_date": record.get("training_start_date", ""),
                        "test_end_date": record.get("training_end_date", ""),
                        "initial_deposit": 500.0,
                        "net_pnl": 0.0,
                        "win_rate": 0.0,
                        "profit_factor": 0.0,
                        "max_drawdown": 0.0,
                        "trades": 0.0,
                        "risk_per_trade": 0.0,
                        "manifest_path": record.get("source_manifest_path", record.get("training_manifest_path", "")),
                        "display_best_pnl": "No BT",
                        "display_net_pnl": "No BT",
                        "display_monthly": f"M2 {sidecar_acc:.1%}" if sidecar_acc > 0 else f"{status}",
                        "display_win": f"{evidence_accuracy:.2%}" if evidence_accuracy > 0 else f"{trained_component_count}/{max(component_count, 1)} ok",
                        "display_pf": f"Cat {catboost_wf:.1%}" if catboost_wf > 0 else f"Art {artifact_score:.0%}",
                        "display_dd": f"Dir {director_wf:.1%}" if director_wf > 0 else f"Comp {component_score:.0%}",
                        "display_trades": f"{evidence_samples:.0f}w" if evidence_samples > 0 else f"{dataset_samples:.0f}s",
                        "display_risk": "BT req",
                        "display_training_loss": f"{sidecar_loss:.4f}" if sidecar_loss > 0 else "-",
                    }
                    verdict = self._top_model_static_verdict(family, variant, symbol, timeframe)
                    if not has_wsl_sidecar and family == "mamba2_ssd_lab":
                        verdict = f"{verdict} Увага: Mamba-2 sidecar не підтверджений у components."
                    else:
                        verdict = f"{verdict} Needs backtest: рейтинг по артефактах, ще не по торговому forward score."

                    candidates.append(
                        {
                            "family": family,
                            "variant": variant,
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "score": max(0.0, min(100.0, score)),
                            "runs": 0,
                            "trade_runs": 0,
                            "positive_runs": 0,
                            "negative_runs": 0,
                            "median_win": 0.0,
                            "median_pf": 0.0,
                            "median_dd": 0.0,
                            "median_monthly_return": 0.0,
                            "total_net_pnl": 0.0,
                            "best_row": best_row,
                            "trained_record": dict(record),
                            "verdict": verdict,
                            "ranking_source": "trained_catalog",
                            "trained_at": str(record.get("trained_at", "") or ""),
                        }
                    )

                ranked_raw = sorted(
                    candidates,
                    key=lambda item: (
                        float(item.get("score", 0.0) or 0.0),
                        str(item.get("trained_at", "") or ""),
                    ),
                    reverse=True,
                )
                ranked: list[dict[str, object]] = []
                seen_model_keys: set[tuple[str, str, str, str]] = set()
                for candidate in ranked_raw:
                    model_key = (
                        str(candidate.get("family", "") or "").lower(),
                        str(candidate.get("variant", "") or "").lower(),
                        str(candidate.get("symbol", "") or "").upper(),
                        str(candidate.get("timeframe", "") or "").upper(),
                    )
                    if model_key in seen_model_keys:
                        continue
                    seen_model_keys.add(model_key)
                    ranked.append(candidate)
                for idx, candidate in enumerate(ranked, start=1):
                    candidate["rank"] = idx
                return ranked[:10]

            if not self.leaderboard_csv_path.exists():
                orphan_rows = orphan_backtest_rows()
                frame = pd.DataFrame(orphan_rows) if orphan_rows else pd.DataFrame()
                if frame.empty:
                    return fallback_from_trained_catalog()
            else:
                try:
                    frame = pd.read_csv(self.leaderboard_csv_path)
                except Exception:
                    orphan_rows = orphan_backtest_rows()
                    frame = pd.DataFrame(orphan_rows) if orphan_rows else pd.DataFrame()
                    if frame.empty:
                        return fallback_from_trained_catalog()
                else:
                    orphan_rows = orphan_backtest_rows()
                    if orphan_rows:
                        frame = pd.concat([frame, pd.DataFrame(orphan_rows)], ignore_index=True, sort=False)
            if frame.empty:
                return fallback_from_trained_catalog()
            trained_lookup: dict[tuple[str, str, str], dict[str, object]] = {}
            trained_lookup_by_variant: dict[tuple[str, str, str, str], dict[str, object]] = {}
            for record in records:
                family = canonical_stack_family(record.get("stack_family", "") or "")
                variant = self._canonical_stack_variant_key(record.get("stack_variant", record.get("mamba_variant", "")))
                symbol = str(record.get("symbol", "") or "").strip().upper()
                timeframe = str(record.get("timeframe", "") or "").strip().upper()
                if not family or not symbol or not timeframe:
                    continue
                key = (family, symbol, timeframe)
                existing = trained_lookup.get(key)
                if existing is None or str(record.get("trained_at", "") or "") > str(existing.get("trained_at", "") or ""):
                    trained_lookup[key] = record
                if variant:
                    variant_key = (family, variant, symbol, timeframe)
                    existing_variant = trained_lookup_by_variant.get(variant_key)
                    if existing_variant is None or str(record.get("trained_at", "") or "") > str(existing_variant.get("trained_at", "") or ""):
                        trained_lookup_by_variant[variant_key] = record

            required = {"stack_family", "stack_variant", "symbol", "timeframe", "status"}
            if not required.issubset(set(frame.columns)):
                return fallback_from_trained_catalog()
            filtered = frame.loc[frame["status"].astype(str).str.lower() == "finished"].copy()
            if filtered.empty:
                return fallback_from_trained_catalog()

            candidates: list[dict[str, object]] = []
            group_columns = ["stack_family", "stack_variant", "symbol", "timeframe"]
            for (family_raw, variant_raw, symbol_raw, timeframe_raw), group in filtered.groupby(group_columns, dropna=False):
                family = canonical_stack_family(family_raw)
                variant = self._canonical_stack_variant_key(variant_raw)
                symbol = str(symbol_raw or "").strip().upper()
                timeframe = str(timeframe_raw or "").strip().upper()
                trained_record = trained_lookup_by_variant.get((family, variant, symbol, timeframe)) or trained_lookup.get((family, symbol, timeframe))
                if trained_lookup and trained_record is None:
                    continue

                trade_rows: list[dict[str, object]] = []
                for _, row in group.iterrows():
                    row_dict = {key: (value.item() if hasattr(value, "item") else value) for key, value in row.to_dict().items()}
                    if self._leaderboard_float(row_dict.get("trades")) > 0:
                        trade_rows.append(row_dict)
                if not trade_rows:
                    continue

                positive_rows = [row for row in trade_rows if self._leaderboard_float(row.get("net_pnl")) > 0]
                negative_rows = [row for row in trade_rows if self._leaderboard_float(row.get("net_pnl")) < 0]
                best_tradeable_rows = [
                    row
                    for row in positive_rows
                    if self._leaderboard_float(row.get("trades")) >= 20
                    and self._leaderboard_float(row.get("profit_factor")) > 1.2
                    and self._leaderboard_drawdown_fraction(row.get("max_drawdown")) < 0.5
                ]
                best_pool = best_tradeable_rows or positive_rows or trade_rows
                has_strong_backtest = bool(best_tradeable_rows)

                def row_quality(row: dict[str, object]) -> float:
                    win_rate = self._leaderboard_float(row.get("win_rate"))
                    profit_factor = self._leaderboard_float(row.get("profit_factor"))
                    drawdown = self._leaderboard_drawdown_fraction(row.get("max_drawdown"))
                    trade_count = self._leaderboard_float(row.get("trades"))
                    monthly_profit_score = self._leaderboard_monthly_profit_score(row)
                    pf_row_score = min(math.log(max(profit_factor, 0.0) + 1.0) / math.log(8.0), 1.0)
                    dd_row_score = max(0.0, 1.0 - min(drawdown, 0.4) / 0.4)
                    trade_row_score = min(1.0, trade_count / 120.0)
                    return (
                        0.34 * win_rate
                        + 0.28 * monthly_profit_score
                        + 0.24 * dd_row_score
                        + 0.08 * pf_row_score
                        + 0.06 * trade_row_score
                    )

                best_row = max(best_pool, key=row_quality)

                best_win = self._leaderboard_float(best_row.get("win_rate"))
                best_pf = self._leaderboard_float(best_row.get("profit_factor"))
                best_dd = self._leaderboard_drawdown_fraction(best_row.get("max_drawdown"))
                best_monthly_return = self._leaderboard_monthly_return(best_row)
                best_net_pnl = self._leaderboard_float(best_row.get("net_pnl"))
                ready_score = 1.0 if trained_record and str(trained_record.get("summary_status", "") or "").lower() in {"trained", "trained_with_warnings"} else 0.4
                score = 100.0 * (0.98 * row_quality(best_row) + 0.02 * ready_score)
                if not has_strong_backtest:
                    score -= 18.0
                if best_net_pnl <= 0:
                    score -= 16.0
                if self._leaderboard_float(best_row.get("trades")) < 20:
                    score -= 10.0
                if self._leaderboard_float(best_row.get("profit_factor")) <= 1.2:
                    score -= 8.0
                if best_dd > 0.5:
                    score -= 8.0

                candidates.append(
                    {
                        "family": family,
                        "variant": variant,
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "score": max(0.0, min(100.0, score)),
                        "runs": int(len(group)),
                        "trade_runs": int(len(trade_rows)),
                        "positive_runs": int(len(positive_rows)),
                        "negative_runs": int(len(negative_rows)),
                        "median_win": best_win,
                        "median_pf": best_pf,
                        "median_dd": best_dd,
                        "median_monthly_return": best_monthly_return,
                        "total_net_pnl": best_net_pnl,
                        "best_row": best_row,
                        "trained_record": trained_record or {},
                        "verdict": self._top_model_static_verdict(family, variant, symbol, timeframe),
                    }
                )

            ranked_raw = sorted(candidates, key=lambda item: float(item.get("score", 0.0) or 0.0), reverse=True)
            ranked: list[dict[str, object]] = []
            seen_model_keys: set[tuple[str, str, str, str]] = set()
            for candidate in ranked_raw:
                model_key = (
                    str(candidate.get("family", "") or "").lower(),
                    str(candidate.get("variant", "") or "").lower(),
                    str(candidate.get("symbol", "") or "").upper(),
                    str(candidate.get("timeframe", "") or "").upper(),
                )
                if model_key in seen_model_keys:
                    continue
                seen_model_keys.add(model_key)
                ranked.append(candidate)
            if len(ranked) < 10:
                for fallback_candidate in fallback_from_trained_catalog():
                    model_key = (
                        str(fallback_candidate.get("family", "") or "").lower(),
                        str(fallback_candidate.get("variant", "") or "").lower(),
                        str(fallback_candidate.get("symbol", "") or "").upper(),
                        str(fallback_candidate.get("timeframe", "") or "").upper(),
                    )
                    if model_key in seen_model_keys:
                        continue
                    seen_model_keys.add(model_key)
                    ranked.append(fallback_candidate)
                    if len(ranked) >= 10:
                        break
            for idx, candidate in enumerate(ranked, start=1):
                candidate["rank"] = idx
            return ranked[:10] or fallback_from_trained_catalog()
    def _refresh_top_models_panel(self, *, force: bool = False) -> None:
            if self.top_models_tree is None:
                return
            if self._top_models_refresh_running:
                self.top_models_status_var.set("AI Top 10 Models: ranking is already loading in the background...")
                self._start_small_loader("top_models", "AI Top 10 вже рахується...")
                return
            signature = self._top_models_source_signature()
            if self._top_models_cache_signature == signature and self._top_models_cache_ranked:
                self._apply_top_models_panel(list(self._top_models_cache_ranked), from_cache=True)
                return
            if self._top_models_cache_ranked and not self._refresh_gate.should_run("top_models", signature, force=force):
                remaining = self._refresh_gate.remaining("top_models")
                self.top_models_status_var.set(
                    f"AI Top 10 Models: cache is fresh ({remaining:.0f}s). Use Refresh AI Top 10 to force."
                )
                return
            self._top_models_refresh_running = True
            self._start_small_loader("top_models", "Підвантажую AI Top 10: рейтинг, backtest-метрики і сценарії...")
            for item_id in self.top_models_tree.get_children():
                self.top_models_tree.delete(item_id)
            self.top_model_records.clear()
            self.top_models_status_var.set("AI Top 10 Models: ranking in background...")

            def worker() -> None:
                try:
                    ranked = self._rank_top_trained_models()
                    self.event_queue.put({"type": "top_models_loaded", "ranked": ranked})
                except Exception as exc:
                    self.event_queue.put({"type": "top_models_error", "message": str(exc)})

            threading.Thread(target=worker, daemon=True, name="top-models-refresh").start()
    def _apply_top_models_panel(self, ranked: list[dict[str, object]], *, from_cache: bool = False) -> None:
            self._top_models_refresh_running = False
            self._stop_small_loader("top_models", "AI Top 10 оновлено.")
            if self.top_models_tree is None:
                return
            if not from_cache:
                self._top_models_cache_signature = self._top_models_source_signature()
                self._top_models_cache_ranked = list(ranked)
            for item_id in self.top_models_tree.get_children():
                self.top_models_tree.delete(item_id)
            self.top_model_records.clear()

            if not ranked:
                self.top_models_status_var.set("AI Top 10 Models: no trained models found yet. Run training first.")
                return

            for candidate in ranked:
                best = dict(candidate.get("best_row", {}) or {})
                model_label = f"{candidate.get('family', '-')} / {self._display_stack_variant_name(candidate.get('variant', '-'))}"
                is_catalog_rank = str(candidate.get("ranking_source", "") or "") == "trained_catalog"
                values = (
                    f"#{int(candidate.get('rank', 0) or 0)}",
                    f"{float(candidate.get('score', 0.0) or 0.0):.1f}",
                    model_label,
                    self._top_model_scenario_label(candidate),
                    str(candidate.get("symbol", "-") or "-"),
                    str(candidate.get("timeframe", "-") or "-"),
                    str(best.get("display_best_pnl", "")) if is_catalog_rank else f"{self._leaderboard_float(best.get('net_pnl')):.2f}",
                    str(best.get("display_net_pnl", "")) if is_catalog_rank else f"{self._leaderboard_float(best.get('net_pnl')):.2f}",
                    str(best.get("display_monthly", "")) if is_catalog_rank else self._leaderboard_monthly_profit_label(best),
                    str(best.get("display_win", "")) if is_catalog_rank else f"{self._leaderboard_float(best.get('win_rate')):.2%}",
                    str(best.get("display_pf", "")) if is_catalog_rank else f"{self._leaderboard_float(best.get('profit_factor')):.2f}",
                    str(best.get("display_dd", "")) if is_catalog_rank else f"{self._leaderboard_drawdown_fraction(best.get('max_drawdown')):.2%}",
                    str(best.get("display_trades", "")) if is_catalog_rank else f"{self._leaderboard_float(best.get('trades')):.0f}",
                    self._top_model_risk_label(best, is_catalog_rank=is_catalog_rank),
                    str(candidate.get("verdict", "-") or "-"),
                )
                item_id = self.top_models_tree.insert("", tk.END, values=values, tags=("top_model",))
                self.top_model_records[item_id] = candidate

            self._configure_top_models_tree_sorting()
            current_top_item = self._retag_current_top_model_row()
            top = ranked[0]
            self.top_models_status_var.set(
                f"AI Top 10 Models: #{top.get('rank')} {top.get('family')} / {self._display_stack_variant_name(top.get('variant'))} "
                f"{top.get('symbol')} {top.get('timeframe')} | score={float(top.get('score', 0.0) or 0.0):.1f}/100"
                + (" | artifact ranking, run backtests for trading score" if str(top.get("ranking_source", "") or "") == "trained_catalog" else "")
            )
            first_item = self.top_models_tree.get_children("")
            if first_item:
                selected_item = current_top_item or first_item[0]
                self.top_models_tree.selection_set((selected_item,))
                self.top_models_tree.focus(selected_item)
    def _handle_top_models_error(self, message: str) -> None:
            self._top_models_refresh_running = False
            self._stop_small_loader("top_models", "AI Top 10: помилка оновлення.")
            self.top_models_status_var.set(f"AI Top 10 Models: cannot refresh ranking ({message})")
            self._append_log(f"AI Top 10 refresh failed: {message}")
            self._record_diagnostic(message, source="AI Top 10")
    def _selected_top_model_candidate(self) -> dict[str, object] | None:
            if self.top_models_tree is None:
                return None
            selection = self.top_models_tree.selection()
            if not selection:
                return None
            return self.top_model_records.get(selection[0])
    def _on_top_model_tree_select(self, _event: object | None = None) -> None:
            candidate = self._selected_top_model_candidate()
            if candidate is None:
                return
            self.top_models_status_var.set(
                f"Selected AI Top model: #{candidate.get('rank')} | {candidate.get('family')} / {self._display_stack_variant_name(candidate.get('variant'))} "
                f"{candidate.get('symbol')} {candidate.get('timeframe')} | scenario={self._top_model_scenario_label(candidate)} "
                f"| score={float(candidate.get('score', 0.0) or 0.0):.1f}/100"
            )
    def _show_selected_top_model_details(self) -> None:
            candidate = self._selected_top_model_candidate()
            if candidate is None:
                messagebox.showwarning("AI Top 10 Models", "Select one AI Top model first.")
                return
            top = tk.Toplevel(self.root)
            top.title("AI Top 10 Model Explanation")
            self._mark_auxiliary_window(top)
            top.geometry("980x680")
            top.minsize(820, 520)
            top.configure(bg="#f4f7fb")
            top.grid_columnconfigure(0, weight=1)
            top.grid_rowconfigure(1, weight=1)
            ttk.Label(top, text="AI Top 10 Model Explanation", style="Heading.TLabel").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))
            text = tk.Text(top, wrap="word", bg="#ffffff", fg="#0b1f3a", relief="flat", padx=14, pady=12)
            text.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))
            text.insert("1.0", self._top_model_candidate_details(candidate))
            text.configure(state="normal")
    def _use_selected_top_model(self) -> None:
            candidate = self._selected_top_model_candidate()
            if candidate is None:
                messagebox.showwarning("AI Top 10 Models", "Select one AI Top model first.")
                return
            best_row = dict(candidate.get("best_row", {}) or {})
            if best_row and self._leaderboard_text(best_row.get("manifest_path")):
                manifest, parameters, notes, _artifacts, _stats = self._leaderboard_manifest_blocks(best_row)
                has_exact_snapshot = bool(
                    self._leaderboard_config_snapshot(manifest, parameters, notes)
                    or self._leaderboard_model_status_snapshot(manifest, parameters, notes)
                )
                if has_exact_snapshot and self._apply_leaderboard_run_payload(best_row):
                    self._retag_current_trained_model_row()
                    self._retag_current_top_model_row()
                    self.top_models_status_var.set(
                        f"Applied exact AI Top model/run: #{candidate.get('rank')} | "
                        f"{candidate.get('family')} / {self._display_stack_variant_name(candidate.get('variant'))} {candidate.get('symbol')} {candidate.get('timeframe')}"
                    )
                    return

            record = dict(candidate.get("trained_record", {}) or {})
            if not record:
                messagebox.showwarning("AI Top 10 Models", "This Top model has no matching trained model record.")
                return
            focused = self._focus_trained_model_record(
                symbol=str(record.get("symbol", "") or candidate.get("symbol", "")),
                timeframe=str(record.get("timeframe", "") or candidate.get("timeframe", "")),
                stack_family=str(record.get("stack_family", "") or candidate.get("family", "")),
                status_file=str(record.get("status_file", "") or ""),
            )
            if focused is None:
                messagebox.showwarning("AI Top 10 Models", "Cannot focus the matching trained model in the Trained Models table.")
                return
            self._use_selected_trained_model()
    def _model_display_id_from_sources(self, *sources: object) -> str:
            def from_mapping(source: dict[str, object]) -> str:
                for key in ("model_id", "model_display_id"):
                    value = str(source.get(key, "") or "").strip()
                    if value and value.lower() not in {"nan", "none", "-"}:
                        return value
                try:
                    number = int(source.get("model_number", 0) or 0)
                except (TypeError, ValueError):
                    number = 0
                return f"M{number:04d}" if number > 0 else ""

            for source in sources:
                if not isinstance(source, dict):
                    continue
                direct = from_mapping(source)
                if direct:
                    return direct
                for nested_key in ("model_status", "model_status_snapshot"):
                    nested = source.get(nested_key)
                    if isinstance(nested, dict):
                        nested_id = from_mapping(nested)
                        if nested_id:
                            return nested_id
                for nested_key in ("parameters", "notes", "config_snapshot"):
                    nested = source.get(nested_key)
                    if isinstance(nested, dict):
                        nested_id = self._model_display_id_from_sources(nested)
                        if nested_id:
                            return nested_id
            return "-"
