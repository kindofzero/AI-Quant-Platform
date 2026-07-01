from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from quality_gates import parity_gate
from training.experiment_leaderboard import ExperimentLeaderboardEntry


class ExperimentReportingOrchestrator:
    """Owns backtest reporting, parity comparison, and leaderboard registration."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def _write_decision_report(
        self,
        *,
        target: Path,
        symbol: str,
        timeframe: str,
        start_date: str | None,
        end_date: str | None,
        model_status: dict[str, object],
        stats: dict[str, object],
        signal_summary: dict[str, object],
        manifest_path: Path | None,
        trades_path: Path,
        equity_path: Path,
        parity_summary_path: str,
        parity_compare_path: str,
    ) -> str:
        """Persist a readable audit of why a backtest traded or skipped trades."""
        target.parent.mkdir(parents=True, exist_ok=True)
        diagnostics = dict(signal_summary.get("decision_diagnostics", {}) or {})
        payload: dict[str, object] = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "report_type": "decision_chain_and_skipped_signals",
            "symbol": symbol,
            "timeframe": timeframe,
            "period": {"start_date": start_date or "", "end_date": end_date or ""},
            "stack": {
                "family": self.config.stack_family,
                "scenario": self.config.selected_stack_scenario,
                "variant": str(model_status.get("stack_variant", "") or ""),
                "layer_preset": self.config.selected_layer_preset,
                "sequence_backend": self.config.sequence_backend,
                "foundation_mode": self.config.next_gen_foundation_mode,
                "external_runtime": self.config.experimental_foundation_runtime,
            },
            "model": self._compact_model_status_snapshot(model_status),
            "risk_and_execution": {
                "initial_deposit": float(self.config.backtest_initial_deposit),
                "risk_per_trade": float(self.risk_manager.risk_per_trade),
                "entry_confidence_threshold": float(self.risk_manager.entry_confidence_threshold),
                "max_drawdown": float(self.risk_manager.max_drawdown),
                "profit_lock_trigger": float(self.risk_manager.profit_lock_trigger),
                "profit_lock_giveback": float(self.risk_manager.profit_lock_giveback),
                "wsl_mamba2_blend_weight": self._mamba2_ssd_effective_blend_weight(),
                "backtest_engine": str(getattr(self.config, "backtest_engine", "custom_event") or "custom_event"),
                "resolved_backtest_engine": signal_summary.get("resolved_backtest_engine", ""),
                "execution_timeframe": signal_summary.get("execution_timeframe", ""),
                "close_on_flat_signal": signal_summary.get("close_on_flat_signal", ""),
            },
            "decision_diagnostics": diagnostics,
            "signal_summary": signal_summary,
            "quality_gates": {
                "model_readiness_gate": signal_summary.get("model_readiness_gate", {}),
                "feature_contract_check": signal_summary.get("feature_contract_check", {}),
                "backtest_sidecar_policy": signal_summary.get("backtest_sidecar_policy", {}),
            },
            "stats": stats,
            "artifacts": {
                "manifest_path": str(manifest_path.resolve()) if manifest_path else "",
                "trades_path": str(trades_path.resolve()),
                "equity_path": str(equity_path.resolve()),
                "parity_summary_path": parity_summary_path,
                "parity_compare_path": parity_compare_path,
                "source_snapshot_drift_report_path": str(signal_summary.get("source_snapshot_drift_report_path", "") or ""),
            },
            "how_to_read": {
                "decision_chain": "Показує, скільки барів/сигналів пройшли кожен фільтр до фактичних угод.",
                "skipped_signals": "Показує, який фільтр найчастіше не пустив сигнал у ринок.",
                "risk_ratios": "Sharpe/Sortino/Calmar/Expectancy допомагають відрізнити красивий PnL від реально стабільної моделі.",
            },
        }
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return str(target.resolve())


    def _write_parity_compare_if_ready(self, *, label: str) -> str:
        parity_dir = self.root / "outputs" / "parity"
        python_path = parity_dir / f"python_backtest_{label}.json"
        mt5_path = parity_dir / f"mt5_export_{label}.json"
        if not python_path.exists() or not mt5_path.exists():
            return ""
        try:
            python_payload = json.loads(python_path.read_text(encoding="utf-8"))
            mt5_payload = json.loads(mt5_path.read_text(encoding="utf-8"))
        except Exception:
            return ""

        python_summary = dict(python_payload.get("signal_summary", {}) or {})
        mt5_summary = dict(mt5_payload.get("signal_summary", {}) or {})
        python_stats = dict(python_payload.get("stats", {}) or {})
        mt5_stats = dict(mt5_payload.get("tester_stats", {}) or mt5_payload.get("stats", {}) or {})

        def _metric(payload: dict[str, object], *keys: str) -> float:
            for key in keys:
                try:
                    value = payload.get(key)
                    if value not in {None, ""}:
                        return float(value)
                except (TypeError, ValueError):
                    continue
            return 0.0

        def _win_rate(payload: dict[str, object]) -> float:
            value = _metric(payload, "win_rate")
            return value / 100.0 if value > 1.0 else value

        compare_payload = {
            "label": label,
            "symbol": python_payload.get("symbol", mt5_payload.get("symbol", "")),
            "timeframe": python_payload.get("timeframe", mt5_payload.get("timeframe", "")),
            "stack_family": python_payload.get("stack_family", mt5_payload.get("stack_family", "")),
            "stack_variant": python_payload.get("stack_variant", mt5_payload.get("stack_variant", "")),
            "python_backtest_summary_path": str(python_path.resolve()),
            "mt5_export_summary_path": str(mt5_path.resolve()),
            "python_signal_summary": python_summary,
            "mt5_signal_summary": mt5_summary,
            "python_stats": python_stats,
            "mt5_stats": mt5_stats,
            "parity_gate": parity_gate(python_payload, mt5_payload),
            "deltas": {
                "row_count": int(python_summary.get("row_count", 0)) - int(mt5_summary.get("row_count", 0)),
                "mean_ml_probability": float(python_summary.get("mean_ml_probability", 0.0)) - float(mt5_summary.get("mean_ml_probability", 0.0)),
                "mean_model_confidence": float(python_summary.get("mean_model_confidence", 0.0)) - float(mt5_summary.get("mean_model_confidence", 0.0)),
                "trades": _metric(python_stats, "trades", "total_trades") - _metric(mt5_stats, "trades", "total_trades"),
                "win_rate": _win_rate(python_stats) - _win_rate(mt5_stats),
                "net_pnl": _metric(python_stats, "net_pnl", "profit", "total_profit") - _metric(mt5_stats, "net_pnl", "profit", "total_profit"),
                "profit_factor": _metric(python_stats, "profit_factor") - _metric(mt5_stats, "profit_factor"),
                "drawdown": _metric(python_stats, "max_drawdown", "drawdown", "max_balance_drawdown") - _metric(
                    mt5_stats, "max_drawdown", "drawdown", "max_balance_drawdown"
                ),
            },
            "final_signal_count_delta": {
                key: int(dict(python_summary.get("final_signal_counts", {})).get(key, 0)) - int(dict(mt5_summary.get("final_signal_counts", {})).get(key, 0))
                for key in sorted(
                    set(dict(python_summary.get("final_signal_counts", {})).keys())
                    | set(dict(mt5_summary.get("final_signal_counts", {})).keys())
                )
            },
            "director_signal_count_delta": {
                key: int(dict(python_summary.get("director_signal_counts", {})).get(key, 0)) - int(dict(mt5_summary.get("director_signal_counts", {})).get(key, 0))
                for key in sorted(
                    set(dict(python_summary.get("director_signal_counts", {})).keys())
                    | set(dict(mt5_summary.get("director_signal_counts", {})).keys())
                )
            },
        }
        compare_path = parity_dir / f"compare_{label}.json"
        compare_path.write_text(json.dumps(compare_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        # Keep parity comparisons as diagnostic JSON artifacts, not leaderboard rows.
        # Otherwise the UI shows technical compare entries as score=0 "backtests".
        return str(compare_path.resolve())


    def _register_training_experiment(
        self,
        *,
        symbol: str,
        timeframe: str,
        summary: dict[str, object],
        manifest_path: str,
        start_date: str | None,
        end_date: str | None,
    ) -> None:
        job_id = str(summary.get("job_id", "") or getattr(self, "current_job_id", "") or "")
        self.experiment_leaderboard.register(
            ExperimentLeaderboardEntry(
                run_type="train_stack",
                symbol=symbol,
                timeframe=timeframe,
                stack_family=self.config.stack_family,
                stack_variant=self._stack_variant(self.config.stack_family),
                status=str(summary.get("status", "")),
                run_id=str(summary.get("run_id", "") or ""),
                job_id=job_id,
                config_snapshot_path=manifest_path,
                model_id=str(summary.get("model_display_id", "") or ""),
                research_layer="gann_stacked" if self.config.gann_enabled and self.config.normalized_gann_mode() == "stacked" else "none",
                gann_mode=self.config.normalized_gann_mode() if self.config.gann_enabled else "off",
                train_start_date=start_date or "",
                train_end_date=end_date or "",
                report_path=str(summary.get("report_path", "") or ""),
                manifest_path=manifest_path,
                notes=str(summary.get("message", "") or ""),
                extra={
                    "component_statuses": {
                        str(component.get("component", "")): str(component.get("status", ""))
                        for component in list(summary.get("components", []))
                        if isinstance(component, dict)
                    }
                },
            )
        )


    def _register_backtest_experiment(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
        payload: dict[str, object],
    ) -> None:
        stats = dict(payload.get("stats", {}) or {})
        job_id = str(payload.get("job_id", "") or getattr(self, "current_job_id", "") or "")
        config_snapshot_path = str(payload.get("config_snapshot_path", "") or payload.get("manifest_path", "") or "")
        try:
            self.experiment_leaderboard.register(
                ExperimentLeaderboardEntry(
                    run_type="python_backtest",
                    symbol=symbol,
                    timeframe=timeframe,
                    stack_family=self.config.stack_family,
                    stack_variant=str(model_status.get("stack_variant", "")),
                    status="finished",
                    run_id=str(payload.get("run_id", "") or ""),
                    job_id=job_id,
                    config_snapshot_path=config_snapshot_path,
                    model_id=str(model_status.get("model_display_id", "") or ""),
                    research_layer="gann_stacked" if self.config.gann_enabled and self.config.normalized_gann_mode() == "stacked" else "none",
                    gann_mode=self.config.normalized_gann_mode() if self.config.gann_enabled else "off",
                    train_start_date=str(model_status.get("training_start_date", "") or ""),
                    train_end_date=str(model_status.get("training_end_date", "") or ""),
                    test_start_date=str(payload.get("start_date", "") or ""),
                    test_end_date=str(payload.get("end_date", "") or ""),
                    initial_deposit=float(payload.get("initial_deposit", 0.0) or 0.0),
                    risk_per_trade=float(payload.get("risk_per_trade", 0.0) or 0.0),
                    entry_confidence_threshold=float(payload.get("entry_confidence_threshold", 0.0) or 0.0),
                    max_drawdown_limit=float(payload.get("max_drawdown", 0.0) or 0.0),
                    profit_lock_trigger=float(payload.get("profit_lock_trigger", 0.0) or 0.0),
                    profit_lock_giveback=float(payload.get("profit_lock_giveback", 0.0) or 0.0),
                    lot_mode=str(payload.get("lot_mode", "") or ""),
                    fixed_lot=float(payload.get("fixed_lot", 0.0) or 0.0),
                    backtest_engine=str(payload.get("resolved_backtest_engine", payload.get("backtest_engine", "")) or ""),
                    backtest_execution_mode=str(payload.get("backtest_execution_mode", "") or ""),
                    backtest_execution_timeframe=str(payload.get("backtest_execution_timeframe", "") or ""),
                    backtest_close_on_flat_signal=bool(payload.get("backtest_close_on_flat_signal", True)),
                    backtest_validation_mode=str(payload.get("backtest_validation_mode", "") or ""),
                    wsl_mamba2_blend_weight=float(payload.get("wsl_mamba2_blend_weight", 0.0) or 0.0),
                    net_pnl=float(stats.get("net_pnl", 0.0) or 0.0),
                    win_rate=float(stats.get("win_rate", 0.0) or 0.0),
                    profit_factor=float(stats.get("profit_factor", 0.0) or 0.0),
                    sortino_ratio=float(stats.get("sortino_ratio", 0.0) or 0.0),
                    calmar_ratio=float(stats.get("calmar_ratio", 0.0) or 0.0),
                    expectancy=float(stats.get("expectancy", stats.get("expected_payoff", 0.0)) or 0.0),
                    quality_status=str(stats.get("quality_status", "") or ""),
                    quality_severity=str(stats.get("quality_severity", "") or ""),
                    quality_min_trades=float(stats.get("quality_min_trades", 0.0) or 0.0),
                    quality_reason=str(stats.get("quality_reason", "") or ""),
                    quality_recommendation=str(stats.get("quality_recommendation", "") or ""),
                    max_drawdown=float(stats.get("max_drawdown", 0.0) or 0.0),
                    max_drawdown_amount=float(stats.get("max_drawdown_amount", 0.0) or 0.0),
                    ending_equity=float(stats.get("ending_equity", 0.0) or 0.0),
                    trades=float(stats.get("trades", 0.0) or 0.0),
                    profit_trades=float(stats.get("profit_trades", 0.0) or 0.0),
                    loss_trades=float(stats.get("loss_trades", 0.0) or 0.0),
                    report_path=str(payload.get("trades_path", "") or ""),
                    manifest_path=str(payload.get("manifest_path", "") or ""),
                    parity_compare_path=str(payload.get("parity_compare_path", "") or ""),
                    notes=f"Python backtest | parity={payload.get('parity_summary_path', '')}",
                    extra={
                        "job_id": job_id,
                        "config_snapshot_path": config_snapshot_path,
                        "decision_report_path": str(payload.get("decision_report_path", "") or ""),
                    },
                )
            )
        except OSError as exc:
            self.logger.warning("Experiment leaderboard register skipped for python backtest due to filesystem error: %s", exc)


    def _register_mt5_experiment(
        self,
        *,
        symbol: str,
        timeframe: str,
        model_status: dict[str, object],
        payload: dict[str, object],
    ) -> None:
        stats = dict(payload.get("stats", {}) or {})
        job_id = str(payload.get("job_id", "") or getattr(self, "current_job_id", "") or "")
        config_snapshot_path = str(payload.get("config_snapshot_path", "") or payload.get("manifest_path", "") or "")
        self.experiment_leaderboard.register(
            ExperimentLeaderboardEntry(
                run_type="mt5_backtest",
                symbol=symbol,
                timeframe=timeframe,
                stack_family=self.config.stack_family,
                stack_variant=str(model_status.get("stack_variant", "")),
                status="finished" if stats else "launched",
                run_id=str(payload.get("run_id", "") or ""),
                job_id=job_id,
                config_snapshot_path=config_snapshot_path,
                model_id=str(model_status.get("model_display_id", "") or ""),
                research_layer="gann_stacked" if self.config.gann_enabled and self.config.normalized_gann_mode() == "stacked" else "none",
                gann_mode=self.config.normalized_gann_mode() if self.config.gann_enabled else "off",
                train_start_date=str(model_status.get("training_start_date", "") or ""),
                train_end_date=str(model_status.get("training_end_date", "") or ""),
                test_start_date=str(payload.get("start_date", "") or ""),
                test_end_date=str(payload.get("end_date", "") or ""),
                initial_deposit=float(payload.get("initial_deposit", 0.0) or 0.0),
                risk_per_trade=float(payload.get("risk_per_trade", 0.0) or 0.0),
                entry_confidence_threshold=float(payload.get("entry_confidence_threshold", 0.0) or 0.0),
                max_drawdown_limit=float(payload.get("max_drawdown", 0.0) or 0.0),
                profit_lock_trigger=float(payload.get("profit_lock_trigger", 0.0) or 0.0),
                profit_lock_giveback=float(payload.get("profit_lock_giveback", 0.0) or 0.0),
                lot_mode=str(payload.get("lot_mode", "") or ""),
                fixed_lot=float(payload.get("fixed_lot", 0.0) or 0.0),
                backtest_close_on_flat_signal=bool(payload.get("backtest_close_on_flat_signal", True)),
                wsl_mamba2_blend_weight=float(payload.get("wsl_mamba2_blend_weight", 0.0) or 0.0),
                net_pnl=float(stats.get("net_pnl", 0.0) or 0.0),
                win_rate=(float(stats.get("win_rate", 0.0) or 0.0) / 100.0) if stats.get("win_rate") is not None else 0.0,
                profit_factor=float(stats.get("profit_factor", 0.0) or 0.0),
                sortino_ratio=float(stats.get("sortino_ratio", 0.0) or 0.0),
                calmar_ratio=float(stats.get("calmar_ratio", 0.0) or 0.0),
                expectancy=float(stats.get("expectancy", stats.get("expected_payoff", 0.0)) or 0.0),
                quality_status=str(stats.get("quality_status", "") or ""),
                quality_severity=str(stats.get("quality_severity", "") or ""),
                quality_min_trades=float(stats.get("quality_min_trades", 0.0) or 0.0),
                quality_reason=str(stats.get("quality_reason", "") or ""),
                quality_recommendation=str(stats.get("quality_recommendation", "") or ""),
                max_drawdown=(float(stats.get("max_drawdown", 0.0) or 0.0) / 100.0) if stats.get("max_drawdown") is not None else 0.0,
                max_drawdown_amount=float(stats.get("max_balance_drawdown", stats.get("max_drawdown_value", 0.0)) or 0.0),
                ending_equity=float(stats.get("ending_equity", 0.0) or 0.0),
                trades=float(stats.get("trades", 0.0) or 0.0),
                profit_trades=float(stats.get("profit_trades", 0.0) or 0.0),
                loss_trades=float(stats.get("loss_trades", 0.0) or 0.0),
                report_path=str(payload.get("report_file", "") or ""),
                manifest_path=str(payload.get("manifest_path", "") or ""),
                parity_compare_path=str(payload.get("parity_compare_path", "") or ""),
                notes=(
                    f"MT5 report parsed | signal_summary={payload.get('signal_summary_path', '')}"
                    if stats
                    else f"MT5 export summary: {payload.get('signal_summary_path', '')}"
                ),
                extra={"job_id": job_id, "config_snapshot_path": config_snapshot_path},
            )
        )


    def _register_gann_backtest_experiment(
        self,
        *,
        symbol: str,
        timeframe: str,
        payload: dict[str, object],
    ) -> None:
        stats = dict(payload.get("stats", {}) or {})
        job_id = str(payload.get("job_id", "") or getattr(self, "current_job_id", "") or "")
        config_snapshot_path = str(payload.get("config_snapshot_path", "") or payload.get("manifest_path", "") or "")
        self.experiment_leaderboard.register(
            ExperimentLeaderboardEntry(
                run_type="gann_standalone_backtest",
                symbol=symbol,
                timeframe=timeframe,
                stack_family="gann",
                stack_variant="standalone",
                status="finished",
                run_id=str(payload.get("run_id", "") or ""),
                job_id=job_id,
                config_snapshot_path=config_snapshot_path,
                model_id="-",
                research_layer="gann_standalone",
                gann_mode="standalone",
                test_start_date=str(payload.get("start_date", "") or ""),
                test_end_date=str(payload.get("end_date", "") or ""),
                initial_deposit=float(payload.get("initial_deposit", 0.0) or 0.0),
                risk_per_trade=float(payload.get("risk_per_trade", 0.0) or 0.0),
                lot_mode=str(payload.get("lot_mode", "") or ""),
                fixed_lot=float(payload.get("fixed_lot", 0.0) or 0.0),
                net_pnl=float(stats.get("net_pnl", 0.0) or 0.0),
                win_rate=float(stats.get("win_rate", 0.0) or 0.0),
                profit_factor=float(stats.get("profit_factor", 0.0) or 0.0),
                sortino_ratio=float(stats.get("sortino_ratio", 0.0) or 0.0),
                calmar_ratio=float(stats.get("calmar_ratio", 0.0) or 0.0),
                expectancy=float(stats.get("expectancy", stats.get("expected_payoff", 0.0)) or 0.0),
                quality_status=str(stats.get("quality_status", "") or ""),
                quality_severity=str(stats.get("quality_severity", "") or ""),
                quality_min_trades=float(stats.get("quality_min_trades", 0.0) or 0.0),
                quality_reason=str(stats.get("quality_reason", "") or ""),
                quality_recommendation=str(stats.get("quality_recommendation", "") or ""),
                max_drawdown=float(stats.get("max_drawdown", 0.0) or 0.0),
                max_drawdown_amount=float(stats.get("max_drawdown_amount", 0.0) or 0.0),
                ending_equity=float(stats.get("ending_equity", 0.0) or 0.0),
                trades=float(stats.get("trades", 0.0) or 0.0),
                report_path=str(payload.get("report_path", "") or ""),
                manifest_path=str(payload.get("manifest_path", "") or ""),
                notes=f"Gann standalone | modules={','.join(list(payload.get('gann_modules', [])))}",
                extra={"job_id": job_id, "config_snapshot_path": config_snapshot_path},
            )
        )

