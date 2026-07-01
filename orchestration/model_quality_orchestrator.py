from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np

from quantum.institutional_profile import institutional_profile_enabled
from quantum.risk import institutional_quality_gate_payload
from stack_aliases import canonical_stack_family


class ModelQualityOrchestrator:
    """Owns model stack quality-gate validation and promotion guards."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def _validate_model_stack_quality_gates(self, status: dict[str, object]) -> dict[str, object]:
        """Block live/backtest promotion when artifacts exist but validation quality collapses."""
        family = canonical_stack_family(status.get("stack_family", self.config.stack_family))
        summary_status = str(status.get("summary_status", status.get("status", "")) or "").strip().lower()
        full_quality = self._is_full_quality_training_mode()
        checks: list[dict[str, object]] = []
        errors: list[str] = []
        warnings: list[str] = []
        component_statuses = [
            (
                str(component.get("component", "unknown") or "unknown"),
                str(component.get("status", "") or "").strip().lower(),
                str(component.get("message", "") or ""),
            )
            for component in list(status.get("components", []) or [])
            if isinstance(component, dict)
        ]
        if full_quality:
            for component_name, component_status, component_message in component_statuses:
                if component_status in {"error", "failed", "crashed"}:
                    errors.append(f"component_error:{component_name}:{component_message}")
                elif component_status and component_status not in {"ready", "trained", "skipped", "not_configured"}:
                    warnings.append(f"component_warning:{component_name}:{component_status}:{component_message}")

        def add_accuracy_gate(
            *,
            component: str,
            metrics: object,
            min_splits: int,
            min_accuracy: float,
            min_last_accuracy: float,
            hard_fail: bool,
        ) -> None:
            values = self._walk_forward_accuracy_values(metrics)
            split_count = len(values)
            min_value = min(values) if values else None
            last_value = values[-1] if values else None
            mean_value = float(sum(values) / split_count) if values else None
            ok = (
                split_count >= min_splits
                and min_value is not None
                and last_value is not None
                and min_value >= min_accuracy
                and last_value >= min_last_accuracy
            )
            check = {
                "name": f"{component}_walk_forward_accuracy",
                "component": component,
                "ok": ok,
                "split_count": split_count,
                "required_splits": min_splits,
                "min_accuracy": min_value,
                "mean_accuracy": mean_value,
                "last_accuracy": last_value,
                "required_min_accuracy": min_accuracy,
                "required_last_accuracy": min_last_accuracy,
                "hard_fail": hard_fail,
            }
            checks.append(check)
            if ok:
                return
            message = (
                f"{component}_walk_forward_quality_failed:"
                f"splits={split_count}/{min_splits},"
                f"min={min_value if min_value is not None else 'missing'}>={min_accuracy:.3f},"
                f"last={last_value if last_value is not None else 'missing'}>={min_last_accuracy:.3f}"
            )
            if hard_fail:
                errors.append(message)
            else:
                warnings.append(message)

        catboost_component = self._component_payload_by_name(status, "catboost_meta")
        if catboost_component is not None:
            catboost_metrics = dict(catboost_component.get("metrics", {}) or {})
            add_accuracy_gate(
                component="catboost_meta",
                metrics=catboost_metrics,
                min_splits=max(3, int(getattr(self.config, "walk_forward_splits", 5) or 5)) if full_quality else 3,
                min_accuracy=self._full_quality_float("full_quality_min_catboost_wf_accuracy", 0.52) if full_quality else 0.45,
                min_last_accuracy=self._full_quality_float("full_quality_min_last_wf_accuracy", 0.52) if full_quality else 0.45,
                hard_fail=full_quality,
            )

        deep_component = self._component_payload_by_name(status, "deep_director_stack")
        validation_candidate = summary_status in {"trained", "trained_with_warnings", "ready", "finished"}
        if (family == "next_gen" or full_quality) and validation_candidate:
            if deep_component is None:
                hard_fail = bool(full_quality or getattr(self.config, "full_quality_require_deep_director", True))
                message = "deep_director_stack_missing_for_quality_gate"
                (errors if hard_fail else warnings).append(message)
                checks.append({"name": "deep_director_stack_present", "ok": False, "hard_fail": hard_fail})
            else:
                deep_metrics = dict(deep_component.get("metrics", {}) or {})
                add_accuracy_gate(
                    component="deep_director_stack",
                    metrics=deep_metrics,
                    min_splits=max(3, int(getattr(self.config, "walk_forward_splits", 5) or 5)),
                    min_accuracy=self._full_quality_float("full_quality_min_deep_wf_accuracy", 0.50) if full_quality else 0.40,
                    min_last_accuracy=self._full_quality_float("full_quality_min_last_wf_accuracy", 0.52) if full_quality else 0.40,
                    hard_fail=True,
                )

        if full_quality and validation_candidate:
            backtest_metrics: dict[str, object] | None = None
            for component in list(status.get("components", []) or []):
                if not isinstance(component, dict):
                    continue
                metrics = dict(component.get("metrics", {}) or {})
                candidate = metrics.get("backtest_stats") or metrics.get("backtest_metrics") or metrics.get("stats")
                if isinstance(candidate, dict):
                    backtest_metrics = dict(candidate)
                    break
            if backtest_metrics is None:
                check = {
                    "name": "full_quality_backtest_metrics_present",
                    "ok": not bool(getattr(self.config, "full_quality_require_backtest_metrics", False)),
                    "hard_fail": bool(getattr(self.config, "full_quality_require_backtest_metrics", False)),
                }
                checks.append(check)
                message = "full_quality_backtest_metrics_missing"
                (errors if check["hard_fail"] else warnings).append(message)
            else:
                score = self._full_quality_float("full_quality_min_backtest_score", 70.0)
                profit_factor = self._full_quality_float("full_quality_min_profit_factor", 1.25)
                win_rate = self._full_quality_float("full_quality_min_win_rate", 0.52)
                max_drawdown = self._full_quality_float("full_quality_max_drawdown_pct", 0.20)
                actual_score = self._full_quality_float_from_mapping(backtest_metrics, ("score", "backtest_score"), 0.0)
                actual_pf = self._full_quality_float_from_mapping(backtest_metrics, ("profit_factor",), 0.0)
                actual_wr = self._full_quality_float_from_mapping(backtest_metrics, ("win_rate",), 0.0)
                actual_dd = self._full_quality_float_from_mapping(backtest_metrics, ("max_drawdown", "max_drawdown_pct"), 1.0)
                if actual_dd > 1.0:
                    actual_dd = actual_dd / 100.0
                backtest_ok = actual_score >= score and actual_pf >= profit_factor and actual_wr >= win_rate and actual_dd <= max_drawdown
                checks.append(
                    {
                        "name": "full_quality_backtest_thresholds",
                        "ok": backtest_ok,
                        "score": actual_score,
                        "required_score": score,
                        "profit_factor": actual_pf,
                        "required_profit_factor": profit_factor,
                        "win_rate": actual_wr,
                        "required_win_rate": win_rate,
                        "max_drawdown": actual_dd,
                        "required_max_drawdown": max_drawdown,
                        "hard_fail": True,
                    }
                )
                if not backtest_ok:
                    errors.append(
                        "full_quality_backtest_failed:"
                        f"score={actual_score:.2f}>={score:.2f},"
                        f"pf={actual_pf:.2f}>={profit_factor:.2f},"
                        f"win_rate={actual_wr:.3f}>={win_rate:.3f},"
                        f"drawdown={actual_dd:.3f}<={max_drawdown:.3f}"
                    )

        return {
            "validated_at": datetime.now().isoformat(timespec="seconds"),
            "ok": not errors,
            "profile": "full_quality_financial_gate" if full_quality else "financial_walk_forward_quality_gate",
            "checks": checks,
            "warnings": warnings,
            "errors": errors,
        }


    def _full_quality_float_from_mapping(self, payload: dict[str, object], keys: tuple[str, ...], default: float) -> float:
        for key in keys:
            if key not in payload:
                continue
            try:
                value = float(payload.get(key) or default)
            except (TypeError, ValueError):
                continue
            if np.isfinite(value):
                return value
        return default


    def _apply_model_stack_quality_gate(self, payload: dict[str, object]) -> dict[str, object]:
        validation = self._validate_model_stack_quality_gates(payload)
        payload["quality_gate_validation"] = validation
        if institutional_profile_enabled(self.config, stack_family=str(payload.get("stack_family", self.config.stack_family) or "")):
            quantum_validation = institutional_quality_gate_payload(payload, self.config)
            payload["quantum_quality_gate"] = quantum_validation
            if quantum_validation.get("status") == "failed":
                validation = dict(validation)
                validation["ok"] = False
                validation["errors"] = list(validation.get("errors", []) or []) + list(quantum_validation.get("errors", []) or [])
                validation["warnings"] = list(validation.get("warnings", []) or []) + list(quantum_validation.get("warnings", []) or [])
                payload["quality_gate_validation"] = validation
        if validation["ok"]:
            return payload
        summary_status = str(payload.get("summary_status", payload.get("status", "")) or "").strip().lower()
        if summary_status in {"trained", "ready", "finished"}:
            payload["summary_status"] = "trained_with_warnings"
            payload["status"] = "quality_failed"
            payload["live_backtest_ready"] = False
            payload["summary_message"] = (
                "Model artifacts were created, but live/backtest promotion was blocked by walk-forward quality gates."
            )
            existing_warnings = list(payload.get("warnings", []) or [])
            existing_errors = list(payload.get("errors", []) or [])
            payload["warnings"] = existing_warnings + list(validation.get("warnings", []) or [])
            payload["errors"] = existing_errors + list(validation.get("errors", []) or [])
        return payload

