from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from foundation_validation import calculate_parity_score, validate_backtest_row
from performance_score import calculate_backtest_score


@dataclass(slots=True)
class ExperimentLeaderboardEntry:
    run_type: str
    symbol: str
    timeframe: str
    stack_family: str
    stack_variant: str
    status: str
    run_id: str = ""
    job_id: str = ""
    config_snapshot_path: str = ""
    reproducibility_status: str = ""
    reproducibility_reason: str = ""
    reproducibility_next_step: str = ""
    error_summary: str = ""
    model_id: str = ""
    research_layer: str = "none"
    gann_mode: str = "off"
    created_at: str = ""
    train_start_date: str = ""
    train_end_date: str = ""
    test_start_date: str = ""
    test_end_date: str = ""
    initial_deposit: float = 0.0
    risk_per_trade: float = 0.0
    entry_confidence_threshold: float = 0.0
    max_drawdown_limit: float = 0.0
    profit_lock_trigger: float = 0.0
    profit_lock_giveback: float = 0.0
    lot_mode: str = ""
    fixed_lot: float = 0.0
    backtest_engine: str = ""
    backtest_execution_mode: str = ""
    backtest_execution_timeframe: str = ""
    backtest_close_on_flat_signal: bool = True
    backtest_validation_mode: str = ""
    wsl_mamba2_blend_weight: float = 0.0
    score: float = 0.0
    net_pnl: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    expectancy: float = 0.0
    quality_status: str = ""
    quality_severity: str = ""
    quality_min_trades: float = 0.0
    quality_reason: str = ""
    quality_recommendation: str = ""
    validation_status: str = ""
    validation_score: float = 0.0
    validation_reason: str = ""
    validation_next_step: str = ""
    evidence_grade: str = ""
    evidence_reason: str = ""
    evidence_next_step: str = ""
    parity_score: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_amount: float = 0.0
    ending_equity: float = 0.0
    trades: float = 0.0
    profit_trades: float = 0.0
    loss_trades: float = 0.0
    parity_row_delta: float = 0.0
    parity_probability_delta: float = 0.0
    parity_confidence_delta: float = 0.0
    report_path: str = ""
    manifest_path: str = ""
    parity_compare_path: str = ""
    notes: str = ""
    extra: dict[str, Any] | None = None


class ExperimentLeaderboard:
    def __init__(self, project_root: str | Path) -> None:
        self.project_root = Path(project_root)
        self.experiments_dir = self.project_root / "research" / "experiments"
        self.leaderboard_dir = self.project_root / "research" / "leaderboards"
        self.experiments_dir.mkdir(parents=True, exist_ok=True)
        self.leaderboard_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.experiments_dir / "experiment_registry.json"
        self.table_path = self.leaderboard_dir / "experiment_leaderboard.csv"
        self.summary_path = self.leaderboard_dir / "experiment_leaderboard_summary.json"

    def _load(self) -> list[dict[str, Any]]:
        if not self.index_path.exists():
            return []
        try:
            payload = json.loads(self.index_path.read_text(encoding="utf-8"))
            return payload if isinstance(payload, list) else []
        except Exception:
            return []

    def _save(self, rows: list[dict[str, Any]]) -> None:
        self.index_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    def _read_json(self, path: str | Path) -> dict[str, Any]:
        try:
            candidate = Path(path)
            if not candidate.exists():
                return {}
            payload = json.loads(candidate.read_text(encoding="utf-8"))
            return payload if isinstance(payload, dict) else {}
        except Exception:
            return {}

    def _stable_run_id(self, row: dict[str, Any]) -> str:
        existing = str(row.get("run_id", "") or "").strip()
        if existing:
            return existing
        seed_parts = [
            str(row.get("created_at", "") or ""),
            str(row.get("run_type", "") or ""),
            str(row.get("symbol", "") or ""),
            str(row.get("timeframe", "") or ""),
            str(row.get("stack_family", "") or ""),
            str(row.get("stack_variant", "") or ""),
            str(row.get("model_id", "") or ""),
            str(row.get("manifest_path", "") or ""),
            str(row.get("report_path", "") or ""),
            str(row.get("net_pnl", "") or ""),
            str(row.get("trades", "") or ""),
        ]
        digest = hashlib.sha1("|".join(seed_parts).encode("utf-8", "ignore")).hexdigest()[:12]
        prefix = re.sub(r"[^a-z0-9]+", "_", str(row.get("run_type", "run") or "run").lower()).strip("_") or "run"
        return f"{prefix}_{digest}"

    def _path_exists(self, value: Any) -> bool:
        text = str(value or "").strip()
        if not text or text == "-":
            return False
        try:
            return Path(text).exists()
        except Exception:
            return False

    def _manifest_payload(self, row: dict[str, Any]) -> dict[str, Any]:
        manifest_path = str(row.get("manifest_path", "") or "").strip()
        return self._read_json(manifest_path) if manifest_path else {}

    def _manifest_has_config_snapshot(self, payload: dict[str, Any]) -> bool:
        for key in ("parameters", "notes"):
            source = payload.get(key)
            if isinstance(source, dict) and isinstance(source.get("config_snapshot"), dict) and source.get("config_snapshot"):
                return True
        return isinstance(payload.get("config_snapshot"), dict) and bool(payload.get("config_snapshot"))

    def _with_reproducibility_metadata(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        updated = dict(row)
        changed = False

        run_id = self._stable_run_id(updated)
        if updated.get("run_id") != run_id:
            updated["run_id"] = run_id
            changed = True

        payload = self._manifest_payload(updated)
        parameters = payload.get("parameters") if isinstance(payload.get("parameters"), dict) else {}
        notes = payload.get("notes") if isinstance(payload.get("notes"), dict) else {}
        extra = updated.get("extra") if isinstance(updated.get("extra"), dict) else {}
        run_settings = extra.get("run_settings") if isinstance(extra.get("run_settings"), dict) else {}

        if not str(updated.get("job_id", "") or "").strip():
            for source in (updated, extra, run_settings, parameters, notes, payload):
                if isinstance(source, dict) and str(source.get("job_id", "") or "").strip():
                    updated["job_id"] = str(source.get("job_id", "") or "").strip()
                    changed = True
                    break

        if not str(updated.get("error_summary", "") or "").strip():
            for source in (updated, extra, run_settings, parameters, notes, payload):
                if not isinstance(source, dict):
                    continue
                for key in ("error_summary", "error", "exception", "failure_reason", "message"):
                    value = str(source.get(key, "") or "").strip()
                    if value and str(updated.get("status", "") or "").lower() in {"failed", "error", "crashed"}:
                        updated["error_summary"] = value[:1000]
                        changed = True
                        break
                if str(updated.get("error_summary", "") or "").strip():
                    break

        if not str(updated.get("config_snapshot_path", "") or "").strip():
            for source in (updated, extra, run_settings, parameters, notes, payload):
                if isinstance(source, dict) and str(source.get("config_snapshot_path", "") or "").strip():
                    updated["config_snapshot_path"] = str(source.get("config_snapshot_path", "") or "").strip()
                    changed = True
                    break
            if not str(updated.get("config_snapshot_path", "") or "").strip() and self._manifest_has_config_snapshot(payload):
                # The snapshot is embedded inside the manifest; use that file as the reproducible source.
                updated["config_snapshot_path"] = str(updated.get("manifest_path", "") or "")
                changed = True

        manifest_ok = self._path_exists(updated.get("manifest_path"))
        report_path = str(updated.get("report_path", "") or "").strip()
        report_ok = not report_path or self._path_exists(report_path)
        model_id = str(updated.get("model_id", "") or "").strip()
        run_type = str(updated.get("run_type", "") or "")
        needs_model = run_type in {"python_backtest", "mt5_backtest", "train_stack"}
        model_ok = not needs_model or model_id not in {"", "-"}
        config_ok = self._path_exists(updated.get("config_snapshot_path")) or self._manifest_has_config_snapshot(payload)

        reasons: list[str] = []
        if not manifest_ok:
            reasons.append("manifest_missing")
        if not config_ok:
            reasons.append("config_snapshot_missing")
        if not model_ok:
            reasons.append("model_id_missing")
        if not report_ok:
            reasons.append("report_missing")
        reasons.extend(self._model_id_identity_problems(updated))

        if not reasons:
            status = "complete"
            reason_text = "manifest, config snapshot, model id and available report links are present"
            next_step = "This run can be reproduced from its manifest/config snapshot and compared safely."
        elif manifest_ok and config_ok:
            status = "review"
            reason_text = "; ".join(reasons)
            next_step = "Open details, check the missing report/model reference, then rerun only if the evidence file is required."
        else:
            status = "partial"
            reason_text = "; ".join(reasons)
            if "manifest_missing" in reasons:
                next_step = "Rerun the experiment with manifest logging enabled; old rows without manifests cannot be fully reproduced."
            elif "config_snapshot_missing" in reasons:
                next_step = "Rerun or rebuild this experiment so the full config snapshot is stored inside its manifest."
            else:
                next_step = "Inspect the referenced files and rerun if this result must be promoted to live validation."

        if updated.get("reproducibility_status") != status:
            updated["reproducibility_status"] = status
            changed = True
        if updated.get("reproducibility_reason") != reason_text:
            updated["reproducibility_reason"] = reason_text
            changed = True
        if updated.get("reproducibility_next_step") != next_step:
            updated["reproducibility_next_step"] = next_step
            changed = True
        return updated, changed

    def _parse_datetime(self, value: Any) -> datetime | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            normalized = text.replace("Z", "+00:00")
            parsed = datetime.fromisoformat(normalized)
            return parsed.replace(tzinfo=None)
        except ValueError:
            return None

    def _model_number_records(self) -> list[dict[str, Any]]:
        payload = self._read_json(self.project_root / "models" / "model_number_index.json")
        records = payload.get("records")
        if not isinstance(records, dict):
            return []
        result: list[dict[str, Any]] = []
        for record in records.values():
            if isinstance(record, dict):
                result.append(record)
        return result

    def _model_id_identity_problems(self, row: dict[str, Any]) -> list[str]:
        model_id = str(row.get("model_id", "") or "").strip()
        if not model_id or model_id == "-":
            return []
        row_symbol = str(row.get("symbol", "") or "").strip().lower()
        row_timeframe = str(row.get("timeframe", "") or "").strip().lower()
        row_family = str(row.get("stack_family", "") or "").strip().lower()
        matches = [
            record for record in self._model_number_records()
            if str(record.get("display_id", "") or "").strip().lower() == model_id.lower()
        ]
        if not matches:
            return [f"model_id_not_found_in_index={model_id}"]

        problems: list[str] = []
        if row_symbol and not any(str(record.get("symbol", "") or "").strip().lower() == row_symbol for record in matches):
            symbols = sorted({str(record.get("symbol", "") or "").strip() for record in matches if str(record.get("symbol", "") or "").strip()})
            problems.append(f"model_id_symbol_mismatch={model_id}:index={','.join(symbols) or '-'}")
        if row_timeframe and not any(str(record.get("timeframe", "") or "").strip().lower() == row_timeframe for record in matches):
            timeframes = sorted({str(record.get("timeframe", "") or "").strip() for record in matches if str(record.get("timeframe", "") or "").strip()})
            problems.append(f"model_id_timeframe_mismatch={model_id}:index={','.join(timeframes) or '-'}")
        if row_family and not any(str(record.get("stack_family", "") or "").strip().lower() == row_family for record in matches):
            families = sorted({str(record.get("stack_family", "") or "").strip() for record in matches if str(record.get("stack_family", "") or "").strip()})
            problems.append(f"model_id_family_mismatch={model_id}:index={','.join(families) or '-'}")
        return problems

    def _infer_model_id_from_catalog(self, row: dict[str, Any]) -> str:
        row_family = str(row.get("stack_family", "") or "").strip().lower()
        row_symbol = str(row.get("symbol", "") or "").strip().lower()
        row_timeframe = str(row.get("timeframe", "") or "").strip().lower()
        row_scenario = str(row.get("stack_variant", "") or row.get("scenario", "") or "").strip().lower()
        if not row_family or not row_symbol or not row_timeframe:
            return ""

        created_at = self._parse_datetime(row.get("created_at"))
        candidates: list[tuple[int, datetime | None, str]] = []
        for record in self._model_number_records():
            if str(record.get("stack_family", "") or "").strip().lower() != row_family:
                continue
            if str(record.get("symbol", "") or "").strip().lower() != row_symbol:
                continue
            if str(record.get("timeframe", "") or "").strip().lower() != row_timeframe:
                continue
            record_scenario = str(record.get("scenario", "") or "").strip().lower()
            scenario_score = 1 if row_scenario and record_scenario == row_scenario else 0
            trained_at = self._parse_datetime(record.get("trained_at"))
            if created_at and trained_at and trained_at > created_at:
                continue
            display_id = str(record.get("display_id", "") or "").strip()
            if display_id:
                candidates.append((scenario_score, trained_at, display_id))
        if not candidates:
            return ""
        candidates.sort(key=lambda item: (item[0], item[1] or datetime.min), reverse=True)
        return candidates[0][2]

    def _stats_from_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        stats = payload.get("stats")
        if not isinstance(stats, dict):
            stats = payload.get("tester_stats")
        if not isinstance(stats, dict):
            notes = payload.get("notes")
            if isinstance(notes, dict):
                stats = notes.get("backtest_stats") or notes.get("tester_stats")
        if not isinstance(stats, dict):
            return {}
        extracted: dict[str, Any] = {}
        for source_key, target_key in (
            ("trades", "trades"),
            ("profit_trades", "profit_trades"),
            ("loss_trades", "loss_trades"),
            ("net_pnl", "net_pnl"),
            ("win_rate", "win_rate"),
            ("profit_factor", "profit_factor"),
            ("sortino_ratio", "sortino_ratio"),
            ("calmar_ratio", "calmar_ratio"),
            ("expectancy", "expectancy"),
            ("expectancy_pct", "expectancy_pct"),
            ("score", "score"),
            ("expected_payoff", "expectancy"),
            ("quality_min_trades", "quality_min_trades"),
            ("max_drawdown", "max_drawdown"),
            ("max_drawdown_value", "max_drawdown_amount"),
            ("max_balance_drawdown", "max_drawdown_amount"),
            ("ending_equity", "ending_equity"),
        ):
            try:
                if source_key in stats and stats[source_key] not in {None, ""}:
                    extracted[target_key] = float(stats[source_key])
            except (TypeError, ValueError):
                continue
        for source_key, target_key in (
            ("quality_status", "quality_status"),
            ("quality_severity", "quality_severity"),
            ("quality_reason", "quality_reason"),
            ("quality_recommendation", "quality_recommendation"),
        ):
            if source_key in stats and stats[source_key] not in {None, ""}:
                extracted[target_key] = str(stats[source_key])
        return extracted

    def _settings_from_manifest(self, path: str | Path) -> dict[str, Any]:
        payload = self._read_json(path)
        parameters = payload.get("parameters")
        notes = payload.get("notes")
        artifacts = payload.get("artifacts")
        if not isinstance(parameters, dict):
            parameters = {}
        if not isinstance(notes, dict):
            notes = {}
        if not isinstance(artifacts, dict):
            artifacts = {}
        stats = self._stats_from_payload(payload)
        settings: dict[str, Any] = {
            "test_start_date": payload.get("start_date", ""),
            "test_end_date": payload.get("end_date", ""),
        }
        for key in (
            "run_id",
            "job_id",
            "config_snapshot_path",
            "model_id",
            "initial_deposit",
            "risk_per_trade",
            "entry_confidence_threshold",
            "max_drawdown",
            "profit_lock_trigger",
            "profit_lock_giveback",
            "lot_mode",
            "fixed_lot",
            "backtest_engine",
            "backtest_execution_mode",
            "backtest_execution_timeframe",
            "backtest_close_on_flat_signal",
            "wsl_mamba2_blend_weight",
            "resolved_backtest_engine",
        ):
            if key in parameters:
                settings[key] = parameters[key]
        snapshot = parameters.get("config_snapshot")
        if isinstance(snapshot, dict) and "wsl_mamba2_blend_weight" in snapshot and "wsl_mamba2_blend_weight" not in settings:
            settings["wsl_mamba2_blend_weight"] = snapshot.get("wsl_mamba2_blend_weight")
        if isinstance(snapshot, dict) and snapshot:
            settings["config_snapshot_path"] = str(path)
        if "selected_preset" in notes:
            settings["selected_preset"] = notes.get("selected_preset")
        for source in (notes, parameters, payload):
            model_status = source.get("model_status_snapshot") if isinstance(source, dict) else None
            if not isinstance(model_status, dict):
                model_status = source.get("model_status") if isinstance(source, dict) else None
            if isinstance(model_status, dict):
                model_id = str(model_status.get("model_display_id", "") or "").strip()
                if not model_id:
                    try:
                        model_number = int(model_status.get("model_number", 0) or 0)
                    except (TypeError, ValueError):
                        model_number = 0
                    model_id = f"M{model_number:04d}" if model_number > 0 else ""
                if model_id:
                    settings["model_id"] = model_id
                    break
        if "stack_family" in parameters:
            settings["stack_family"] = parameters.get("stack_family")
        elif "stack_family" in notes:
            settings["stack_family"] = notes.get("stack_family")
        for key in ("trades_path", "equity_path", "signal_file", "report_file", "signal_summary_path", "decision_report_path"):
            if key in artifacts:
                settings[key] = artifacts[key]
        for key, value in stats.items():
            if key == "max_drawdown" and "max_drawdown" in settings:
                settings["observed_max_drawdown"] = value
            else:
                settings[key] = value
        return settings

    def _with_inferred_run_settings(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        updated = dict(row)
        changed = False
        manifest_path = str(updated.get("manifest_path", "") or "").strip()
        settings = self._settings_from_manifest(manifest_path) if manifest_path else {}
        if not settings:
            return updated, False

        field_map = {
            "model_id": "model_id",
            "initial_deposit": "initial_deposit",
            "risk_per_trade": "risk_per_trade",
            "entry_confidence_threshold": "entry_confidence_threshold",
            "max_drawdown": "max_drawdown_limit",
            "profit_lock_trigger": "profit_lock_trigger",
            "profit_lock_giveback": "profit_lock_giveback",
            "lot_mode": "lot_mode",
            "fixed_lot": "fixed_lot",
            "backtest_engine": "backtest_engine",
            "resolved_backtest_engine": "backtest_engine",
            "backtest_execution_mode": "backtest_execution_mode",
            "backtest_execution_timeframe": "backtest_execution_timeframe",
            "backtest_close_on_flat_signal": "backtest_close_on_flat_signal",
            "wsl_mamba2_blend_weight": "wsl_mamba2_blend_weight",
        }
        for source_key, target_key in field_map.items():
            if source_key not in settings:
                continue
            current = updated.get(target_key, "")
            should_replace = current in {None, "", 0, 0.0}
            if target_key == "max_drawdown_limit":
                try:
                    # Older rebuilt rows accidentally copied observed MT5 drawdown percent
                    # into the risk-limit column. Limits are stored as fractions.
                    should_replace = should_replace or float(current) > 1.0
                except (TypeError, ValueError):
                    should_replace = True
            if should_replace:
                updated[target_key] = settings[source_key]
                changed = True

        if settings.get("test_start_date") and not updated.get("test_start_date"):
            updated["test_start_date"] = settings["test_start_date"]
            changed = True
        if settings.get("test_end_date") and not updated.get("test_end_date"):
            updated["test_end_date"] = settings["test_end_date"]
            changed = True
        if settings.get("stack_family") and not updated.get("stack_family"):
            updated["stack_family"] = settings["stack_family"]
            changed = True

        for source_key, target_key in (
            ("trades", "trades"),
            ("profit_trades", "profit_trades"),
            ("loss_trades", "loss_trades"),
            ("max_drawdown_amount", "max_drawdown_amount"),
            ("observed_max_drawdown", "max_drawdown"),
            ("net_pnl", "net_pnl"),
            ("win_rate", "win_rate"),
            ("profit_factor", "profit_factor"),
            ("ending_equity", "ending_equity"),
            ("score", "score"),
        ):
            if source_key in settings and updated.get(target_key) in {None, "", 0, 0.0}:
                updated[target_key] = settings[source_key]
                changed = True

        extra = updated.get("extra") if isinstance(updated.get("extra"), dict) else {}
        if settings and isinstance(extra, dict):
            compact_settings = {
                key: value
                for key, value in settings.items()
                if key
                in {
                    "selected_preset",
                    "trades_path",
                    "equity_path",
                    "signal_file",
                    "report_file",
                    "signal_summary_path",
                    "decision_report_path",
                    "resolved_backtest_engine",
                    "wsl_mamba2_blend_weight",
                }
            }
            if compact_settings:
                extra = dict(extra)
                extra.setdefault("run_settings", compact_settings)
                updated["extra"] = extra
                changed = True

        return updated, changed

    def _stats_match_row(self, row: dict[str, Any], stats: dict[str, float]) -> bool:
        if "net_pnl" not in stats:
            return True
        try:
            row_pnl = float(row.get("net_pnl", 0.0) or 0.0)
            stats_pnl = float(stats.get("net_pnl", 0.0) or 0.0)
        except (TypeError, ValueError):
            return True
        if abs(row_pnl) <= 1e-9 and abs(stats_pnl) <= 1e-9:
            return True
        tolerance = max(1.0, abs(row_pnl) * 0.05)
        return abs(row_pnl - stats_pnl) <= tolerance

    def _stats_from_csv_report(self, path: str | Path) -> dict[str, float]:
        try:
            candidate = Path(path)
            if not candidate.exists() or candidate.suffix.lower() != ".csv":
                return {}
            frame = pd.read_csv(candidate)
            stats: dict[str, float] = {"trades": float(len(frame))}
            if "pnl" in frame.columns and not frame.empty:
                pnl = pd.to_numeric(frame["pnl"], errors="coerce").fillna(0.0)
                stats["profit_trades"] = float((pnl > 0).sum())
                stats["loss_trades"] = float((pnl < 0).sum())
            return stats
        except Exception:
            return {}

    def _infer_trade_stats(self, row: dict[str, Any]) -> dict[str, float]:
        run_type = str(row.get("run_type", ""))
        parity_compare_path = str(row.get("parity_compare_path", "") or "")
        report_path = str(row.get("report_path", "") or "")
        notes = str(row.get("notes", "") or "")

        if parity_compare_path:
            compare_payload = self._read_json(parity_compare_path)
            if compare_payload:
                summary_key = "python_backtest_summary_path" if run_type == "python_backtest" else "mt5_export_summary_path"
                summary_path = str(compare_payload.get(summary_key, "") or "")
                summary_stats = self._stats_from_payload(self._read_json(summary_path))
                if summary_stats and self._stats_match_row(row, summary_stats):
                    return summary_stats

        parity_match = re.search(r"parity=([^|]+)", notes)
        if parity_match:
            summary_stats = self._stats_from_payload(self._read_json(parity_match.group(1).strip()))
            if summary_stats and self._stats_match_row(row, summary_stats):
                return summary_stats

        direct_report_stats = self._stats_from_payload(self._read_json(report_path))
        if direct_report_stats and self._stats_match_row(row, direct_report_stats):
            return direct_report_stats

        return self._stats_from_csv_report(report_path)

    def _with_inferred_trade_stats(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        updated = dict(row)
        changed = False
        if str(updated.get("run_type", "")) not in {"python_backtest", "mt5_backtest", "gann_standalone_backtest"}:
            for key in ("trades", "profit_trades", "loss_trades"):
                if key in updated:
                    updated.pop(key, None)
                    changed = True
            return updated, changed
        needs_trades = updated.get("trades") in {None, ""}
        if not needs_trades:
            try:
                needs_trades = float(updated.get("trades", 0.0)) <= 0.0 and float(updated.get("net_pnl", 0.0) or 0.0) != 0.0
            except (TypeError, ValueError):
                needs_trades = True
        if not needs_trades:
            return updated, False

        inferred = self._infer_trade_stats(updated)
        if not inferred and float(updated.get("net_pnl", 0.0) or 0.0) != 0.0 and float(updated.get("trades", 0.0) or 0.0) <= 0.0:
            for key in ("trades", "profit_trades", "loss_trades"):
                if key in updated:
                    updated.pop(key, None)
                    changed = True
            return updated, changed
        for key in ("trades", "profit_trades", "loss_trades"):
            if key in inferred and updated.get(key) != inferred[key]:
                updated[key] = inferred[key]
                changed = True
        return updated, changed

    def _float_value(self, value: Any, default: float = 0.0) -> float:
        try:
            if value in {None, ""}:
                return default
            return float(value)
        except (TypeError, ValueError):
            return default

    def _with_quality_gate(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        """Fill missing quality fields with a simple advisory run gate.

        The gate is intentionally non-blocking and does not alter ranking or
        metrics. It exists so old and new leaderboard rows explain obvious
        risks such as too few trades, negative expectancy or excessive DD.
        """

        run_type = str(row.get("run_type", "") or "")
        if run_type not in {"python_backtest", "mt5_backtest", "gann_standalone_backtest"}:
            return row, False
        if str(row.get("quality_status", "") or "").strip():
            return row, False

        updated = dict(row)
        trades = self._float_value(updated.get("trades"))
        net_pnl = self._float_value(updated.get("net_pnl"))
        win_rate = self._float_value(updated.get("win_rate"))
        profit_factor = self._float_value(updated.get("profit_factor"))
        max_drawdown = self._float_value(updated.get("max_drawdown"))
        expectancy = self._float_value(updated.get("expectancy"))
        min_trades = 20.0

        reasons: list[str] = []
        recommendation = "Candidate can be compared with the same model/date/risk in MT5 and Python."
        severity = "low"
        status = "pass"

        if trades < min_trades:
            reasons.append(f"too_few_trades={trades:.0f}<min{min_trades:.0f}")
            status = "review"
            severity = "medium"
            recommendation = "Extend test period or reduce filters before trusting this result."
        if net_pnl <= 0:
            reasons.append("non_positive_pnl")
            status = "reject"
            severity = "high"
            recommendation = "Do not use live until profitability is restored on out-of-sample tests."
        if profit_factor and profit_factor < 1.2:
            reasons.append(f"low_profit_factor={profit_factor:.2f}")
            status = "review" if status == "pass" else status
            severity = "medium" if severity == "low" else severity
        if max_drawdown > 0.25:
            reasons.append(f"high_drawdown={max_drawdown:.2%}")
            status = "review" if status == "pass" else status
            severity = "high"
            recommendation = "Lower risk, inspect losing streaks and validate with MT5 before live."
        if win_rate and win_rate < 0.50:
            reasons.append(f"low_win_rate={win_rate:.2%}")
            status = "review" if status == "pass" else status
        if expectancy < 0:
            reasons.append(f"negative_expectancy={expectancy:.4f}")
            status = "reject"
            severity = "high"

        updated["quality_status"] = status
        updated["quality_severity"] = severity
        updated["quality_min_trades"] = min_trades
        updated["quality_reason"] = "; ".join(reasons) if reasons else "basic_quality_gate_passed"
        updated["quality_recommendation"] = recommendation
        return updated, True

    def _with_score(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        if str(row.get("run_type", "") or "") not in {"python_backtest", "mt5_backtest", "gann_standalone_backtest"}:
            return row, False
        updated = dict(row)
        stats = {
            key: updated.get(key)
            for key in (
                "trades",
                "net_pnl",
                "win_rate",
                "profit_factor",
                "max_drawdown",
                "expectancy",
                "expectancy_pct",
                "ending_equity",
                "quality_status",
            )
        }
        score = calculate_backtest_score(stats, initial_deposit=self._float_value(updated.get("initial_deposit")))
        current = self._float_value(updated.get("score"), -1.0)
        if abs(current - score) > 0.005:
            updated["score"] = score
            return updated, True
        return updated, False

    def _with_foundation_validation(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        run_type = str(row.get("run_type", "") or "")
        if run_type not in {"python_backtest", "mt5_backtest", "gann_standalone_backtest", "parity_compare"}:
            return row, False

        updated = dict(row)
        compare_payload: dict[str, Any] = {}
        compare_path = str(updated.get("parity_compare_path", "") or "").strip()
        if compare_path:
            compare_payload = self._read_json(compare_path)

        changed = False
        if run_type == "parity_compare":
            parity_score = calculate_parity_score(compare_payload) if compare_payload else 0.0
            status = "ready" if parity_score >= 80 else "review" if parity_score >= 60 else "weak"
            reason = "python_mt5_parity_explainable" if parity_score >= 80 else "python_mt5_parity_needs_review"
            next_step = (
                "Use this parity evidence as part of frozen model validation."
                if parity_score >= 80
                else "Inspect trade count, PnL, drawdown and signal-count deltas before promotion."
            )
            values = {
                "parity_score": parity_score,
                "validation_status": status,
                "validation_score": parity_score,
                "validation_reason": reason,
                "validation_next_step": next_step,
            }
        else:
            result = validate_backtest_row(updated, parity_payload=compare_payload or None)
            values = result.to_dict()

        for key, value in values.items():
            current = updated.get(key, "")
            if isinstance(value, float):
                try:
                    same = abs(float(current or 0.0) - value) <= 0.005
                except (TypeError, ValueError):
                    same = False
            else:
                same = str(current or "") == str(value or "")
            if not same:
                updated[key] = value
                changed = True
        return updated, changed

    def _with_evidence_gate(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        """Classify whether a leaderboard row is promotable or research-only.

        Score and win rate are performance summaries; they are not proof that a
        result is reproducible or live-safe. This gate keeps those concepts
        separate so high-score rows with weak parity or stale provenance cannot
        masquerade as production candidates.
        """

        run_type = str(row.get("run_type", "") or "").strip().lower()
        if run_type not in {"python_backtest", "mt5_backtest", "gann_standalone_backtest", "parity_compare"}:
            return row, False

        updated = dict(row)
        reasons: list[str] = []

        reproducibility_status = str(updated.get("reproducibility_status", "") or "").strip().lower()
        validation_status = str(updated.get("validation_status", "") or "").strip().lower()
        validation_reason = str(updated.get("validation_reason", "") or "").strip().lower()
        quality_status = str(updated.get("quality_status", "") or "").strip().lower()
        backtest_engine = str(updated.get("backtest_engine", "") or "").strip().lower()
        execution_mode = str(updated.get("backtest_execution_mode", "") or "").strip().lower()
        parity_score = self._float_value(updated.get("parity_score"))
        validation_score = self._float_value(updated.get("validation_score"))

        if reproducibility_status != "complete":
            reasons.append(f"reproducibility={reproducibility_status or 'missing'}")
        for token in (
            "model_id_missing",
            "model_id_not_found",
            "model_id_symbol_mismatch",
            "model_id_timeframe_mismatch",
            "model_id_family_mismatch",
        ):
            if token in str(updated.get("reproducibility_reason", "") or "").lower():
                reasons.append(token)
                break
        if quality_status in {"reject", "danger", "danger_drawdown"}:
            reasons.append(f"quality={quality_status}")

        validation_red_flags = (
            "weak_python_mt5_parity",
            "missing_python_mt5_parity",
            "mt5_non_positive_pnl",
            "mt5_weak_profit_factor",
            "python_mt5_trade_count_delta",
            "python_mt5_profit_factor_ratio",
        )
        if validation_status in {"rejected", "weak"}:
            reasons.append(f"validation={validation_status}")
        elif any(token in validation_reason for token in validation_red_flags):
            reasons.append("validation_parity_review")

        strong_replay = (
            run_type == "python_backtest"
            and backtest_engine.startswith("custom_event")
            and execution_mode in {"m1_replay", "tick_replay"}
        )
        mt5_evidence = run_type == "mt5_backtest"
        parity_evidence = parity_score >= 80.0 or validation_score >= 80.0
        if run_type == "python_backtest" and not strong_replay:
            reasons.append(f"research_engine={backtest_engine or 'missing'}:{execution_mode or 'missing'}")
        if run_type == "mt5_backtest" and parity_score <= 0.0 and "missing_python_mt5_parity" in validation_reason:
            reasons.append("mt5_without_python_parity")

        if quality_status in {"reject", "danger", "danger_drawdown"} or validation_status == "rejected":
            grade = "rejected"
            next_step = "Do not promote. Fix model artifacts or strategy logic, then rerun frozen Python and MT5 validation."
        elif reasons:
            grade = "review"
            next_step = "Treat as research evidence only. Reproduce with frozen custom_event M1/tick replay plus MT5 parity before selection."
        elif strong_replay and parity_evidence:
            grade = "deployable_candidate"
            next_step = "Eligible for forward replay and paper/live promotion gate."
        elif mt5_evidence and parity_evidence:
            grade = "deployable_candidate"
            next_step = "Eligible if the paired Python frozen replay remains within parity limits."
        else:
            grade = "research"
            next_step = "Useful for comparison, not enough for live/backtest winner selection."

        reason_text = "; ".join(dict.fromkeys(reasons)) if reasons else "evidence_gate_passed"
        changed = False
        values = {
            "evidence_grade": grade,
            "evidence_reason": reason_text,
            "evidence_next_step": next_step,
        }
        for key, value in values.items():
            if str(updated.get(key, "") or "") != str(value):
                updated[key] = value
                changed = True
        return updated, changed

    def register(self, entry: ExperimentLeaderboardEntry) -> None:
        payload = asdict(entry)
        if not payload["created_at"]:
            payload["created_at"] = datetime.now(timezone.utc).isoformat()
        payload, _ = self._with_score(payload)
        payload, _ = self._with_reproducibility_metadata(payload)
        payload, _ = self._with_foundation_validation(payload)
        payload, _ = self._with_evidence_gate(payload)
        rows = self._load()
        rows.append(payload)
        self._save(rows)
        self.rebuild()

    def rebuild(self) -> None:
        raw_rows = self._load()
        rows: list[dict[str, Any]] = []
        changed = False
        for row in raw_rows:
            enriched, row_changed = self._with_inferred_trade_stats(row)
            enriched, settings_changed = self._with_inferred_run_settings(enriched)
            enriched, quality_changed = self._with_quality_gate(enriched)
            enriched, score_changed = self._with_score(enriched)
            model_changed = False
            if not str(enriched.get("model_id", "") or "").strip():
                model_id = self._infer_model_id_from_catalog(enriched)
                if model_id:
                    enriched["model_id"] = model_id
                    model_changed = True
            enriched, repro_changed = self._with_reproducibility_metadata(enriched)
            enriched, validation_changed = self._with_foundation_validation(enriched)
            enriched, evidence_changed = self._with_evidence_gate(enriched)
            rows.append(enriched)
            changed = (
                changed
                or row_changed
                or settings_changed
                or quality_changed
                or score_changed
                or validation_changed
                or evidence_changed
                or model_changed
                or repro_changed
            )
        if changed:
            self._save(rows)
        if not rows:
            if self.table_path.exists():
                self.table_path.unlink()
            self.summary_path.write_text(json.dumps({"entries": 0, "best": {}}, indent=2, ensure_ascii=False), encoding="utf-8")
            return

        frame = pd.DataFrame(rows)
        for field in fields(ExperimentLeaderboardEntry):
            if field.name not in frame.columns:
                frame[field.name] = ""
        if "created_at" in frame.columns:
            frame = frame.sort_values(by="created_at", ascending=False, kind="stable")
        frame.to_csv(self.table_path, index=False)

        candidate_run_types = ["python_backtest", "mt5_backtest", "gann_standalone_backtest"]
        leaderboard_candidates = frame.loc[frame["run_type"].isin(candidate_run_types if "run_type" in frame.columns else [])].copy()
        if leaderboard_candidates.empty:
            summary = {"entries": int(len(frame)), "best": {}, "paths": {"table": str(self.table_path.resolve())}}
            self.summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
            return

        for column in ("score", "validation_score", "parity_score", "net_pnl", "profit_factor", "win_rate", "max_drawdown", "max_drawdown_amount", "ending_equity", "trades", "profit_trades", "loss_trades", "risk_per_trade", "initial_deposit", "wsl_mamba2_blend_weight"):
            if column in leaderboard_candidates.columns:
                leaderboard_candidates[column] = pd.to_numeric(leaderboard_candidates[column], errors="coerce").fillna(0.0)
        status_rank = {
            "deployable_candidate": 6.0,
            "paper_live": 5.0,
            "validated": 4.0,
            "candidate": 3.0,
            "research": 2.0,
            "ready": 2.0,
            "review": 1.0,
            "weak": 1.0,
            "rejected": 0.0,
        }
        leaderboard_candidates["promotion_rank"] = (
            leaderboard_candidates.get("validation_status", pd.Series("", index=leaderboard_candidates.index))
            .astype(str)
            .str.lower()
            .map(status_rank)
            .fillna(0.0)
        )
        evidence_rank = {
            "deployable_candidate": 4.0,
            "research": 2.0,
            "review": 1.0,
            "rejected": 0.0,
        }
        leaderboard_candidates["evidence_rank"] = (
            leaderboard_candidates.get("evidence_grade", pd.Series("", index=leaderboard_candidates.index))
            .astype(str)
            .str.lower()
            .map(evidence_rank)
            .fillna(0.0)
        )
        leaderboard_candidates["ranking_score"] = (
            leaderboard_candidates["evidence_rank"] * 10000.0
            + leaderboard_candidates["promotion_rank"] * 1000.0
            + leaderboard_candidates.get("validation_score", 0.0)
            + leaderboard_candidates.get("score", 0.0) * 0.01
        )
        rank_columns = ["evidence_rank", "promotion_rank", "ranking_score", "validation_score", "score", "net_pnl"]
        rank_ascending = [False, False, False, False, False, False]

        best: dict[str, Any] = {
            "overall": leaderboard_candidates.sort_values(by=rank_columns, ascending=rank_ascending).head(1).to_dict(orient="records"),
            "by_family": {},
            "by_symbol": {},
            "by_run_type": {},
            "by_research_layer": {},
        }
        if "stack_family" in leaderboard_candidates.columns:
            for family, group in leaderboard_candidates.groupby("stack_family", dropna=False):
                best["by_family"][str(family)] = group.sort_values(by=rank_columns, ascending=rank_ascending).head(3).to_dict(orient="records")
        if "symbol" in leaderboard_candidates.columns:
            for symbol, group in leaderboard_candidates.groupby("symbol", dropna=False):
                best["by_symbol"][str(symbol)] = group.sort_values(by=rank_columns, ascending=rank_ascending).head(3).to_dict(orient="records")
        if "run_type" in leaderboard_candidates.columns:
            for run_type, group in leaderboard_candidates.groupby("run_type", dropna=False):
                best["by_run_type"][str(run_type)] = group.sort_values(by=rank_columns, ascending=rank_ascending).head(3).to_dict(orient="records")
        if "research_layer" in leaderboard_candidates.columns:
            for research_layer, group in leaderboard_candidates.groupby("research_layer", dropna=False):
                best["by_research_layer"][str(research_layer)] = group.sort_values(by=rank_columns, ascending=rank_ascending).head(3).to_dict(orient="records")

        summary = {
            "entries": int(len(frame)),
            "leaderboard_entries": int(len(leaderboard_candidates)),
            "best": best,
            "paths": {
                "table": str(self.table_path.resolve()),
                "index": str(self.index_path.resolve()),
            },
        }
        self.summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
