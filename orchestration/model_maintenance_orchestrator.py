from __future__ import annotations

from pathlib import Path
from threading import Event
from typing import Any

import pandas as pd


class ModelMaintenanceOrchestrator:
    """Owns model-stack repair and maintenance workflows extracted from TradingApplication."""

    _APP_STATE_ATTRS = {"_training_progress_callback", "_training_stop_event"}

    def __init__(self, app: Any) -> None:
        object.__setattr__(self, "app", app)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in self._APP_STATE_ATTRS:
            setattr(self.app, name, value)
            return
        object.__setattr__(self, name, value)

    def _repair_auxiliary_ai_layers_from_source(
        self,
        *,
        symbol: str,
        timeframe: str,
        source_manifest_path: str,
        progress_callback: object | None = None,
        stop_event: Event | None = None,
    ) -> list[dict[str, object]]:
        """Rebuild scored-frame auxiliary services without retraining the full stack."""
        if not source_manifest_path:
            return [{
                "component": "auxiliary_ai_layers",
                "status": "error",
                "message": "Source manifest path is missing, cannot rebuild auxiliary AI layers.",
                "artifact_path": "",
                "report_path": "",
                "sample_count": 0,
                "feature_count": 0,
                "metrics": {},
            }]

        self._raise_if_training_stopped(
            stop_event,
            progress_callback,
            stage_key="auxiliary_ai_layers",
            percent=91.0,
            detail="loading source market frame",
        )
        self._emit(progress_callback, {
            "type": "train_stage",
            "stage_key": "auxiliary_ai_layers",
            "title": "Auxiliary AI Layers",
            "status": "running",
            "percent": 91.0,
            "message": "Rebuilding scored-frame auxiliary layers",
            "detail": f"{symbol} {timeframe}",
            "component": "auxiliary_ai_layers",
        })

        source_manifest = self.dataset_manifest_store.load(source_manifest_path)
        meta_model, signal_engine = self._signal_stack(symbol, timeframe)
        primary_frame = self.multi_model_orchestrator._load_frame(
            self.multi_model_orchestrator._resolve_source_parquet(source_manifest)
        )
        max_repair_rows = max(0, int(getattr(self.config, "sequence_train_max_samples", 0) or 0))
        if max_repair_rows and len(primary_frame) > max_repair_rows:
            primary_frame = primary_frame.tail(max_repair_rows).copy()
        context_frames = self.multi_model_orchestrator._load_context_frames(source_manifest, primary_frame)
        if max_repair_rows:
            trimmed_context_frames: dict[str, pd.DataFrame] = {}
            for context_timeframe, context_frame in context_frames.items():
                if isinstance(context_frame, pd.DataFrame) and len(context_frame) > max_repair_rows:
                    trimmed_context_frames[context_timeframe] = context_frame.tail(max_repair_rows).copy()
                else:
                    trimmed_context_frames[context_timeframe] = context_frame
            context_frames = trimmed_context_frames
        try:
            signal_engine.set_multi_timeframe_context(symbol, timeframe, context_frames)
        except Exception:
            pass

        prepared_frame = signal_engine.prepare_market_data(primary_frame)
        prepared_frame, filled_columns = self.multi_model_orchestrator._ensure_orderflow_proxy_columns(prepared_frame)
        filled_columns.extend(
            self.multi_model_orchestrator._ensure_numeric_feature_columns(
                prepared_frame,
                list(meta_model.feature_columns),
                default=0.0,
            )
        )
        prepared_frame.attrs["symbol"] = symbol
        # Recovery must reuse existing deep artifacts; full walk-forward scoring can retrain
        # auxiliary paths and make desktop repair look stalled after a completed core stack.
        try:
            prepared_frame = signal_engine.score_frame(
                prepared_frame,
                train_meta_model=False,
                walk_forward=False,
                frozen_inference=True,
            )
        except KeyError as exc:
            if str(exc).strip("'\"") != "final_signal":
                raise
            self._emit(progress_callback, {
                "type": "train_stage",
                "stage_key": "auxiliary_ai_layers",
                "title": "Auxiliary AI Layers",
                "status": "running",
                "percent": 91.5,
                "message": "Scored-frame repair missed final_signal; continuing with safe fallback.",
                "detail": "fallback=neutral final_signal",
                "component": "auxiliary_ai_layers",
            })
        if "final_signal" not in prepared_frame.columns:
            fallback_signal = None
            for candidate in ("director_signal", "primary_signal", "signal", "target_signal", "target", "label", "y"):
                if candidate in prepared_frame.columns:
                    fallback_signal = pd.to_numeric(prepared_frame[candidate], errors="coerce").fillna(0).astype(int)
                    break
            if fallback_signal is None:
                fallback_signal = pd.Series(0, index=prepared_frame.index, dtype="int64")
            prepared_frame["final_signal"] = fallback_signal
            filled_columns.append("final_signal")
        prepared_frame["final_signal"] = pd.to_numeric(
            prepared_frame["final_signal"],
            errors="coerce",
        ).fillna(0).astype(int)
        prepared_frame, extra_filled_columns = self.multi_model_orchestrator._ensure_orderflow_proxy_columns(prepared_frame)
        filled_columns.extend(extra_filled_columns)
        filled_columns.extend(
            self.multi_model_orchestrator._ensure_numeric_feature_columns(
                prepared_frame,
                list(meta_model.feature_columns),
                default=0.0,
            )
        )
        filled_columns = list(dict.fromkeys(filled_columns))

        layer_toggles = self.config.layer_toggles
        payloads: list[dict[str, object]] = []
        subcomponent_statuses: list[str] = []

        regime_ml_model = getattr(signal_engine, "regime_ml_model", None)
        if bool(getattr(layer_toggles, "enable_regime_ml", False)) and regime_ml_model is not None:
            regime_feature_columns = list(dict.fromkeys(list(meta_model.feature_columns) + ["signal_strength", "atr", "volatility_20", "regime_code"]))
            filled_regime_columns = self.multi_model_orchestrator._ensure_numeric_feature_columns(prepared_frame, regime_feature_columns, default=0.0)
            try:
                regime_ml_model.fit(prepared_frame, regime_feature_columns)
                status = "trained" if regime_ml_model.is_trained else "skipped_insufficient_samples"
                payload = {
                    "component": "regime_ml",
                    "status": status,
                    "message": "Regime ML classifier repaired from scored source frame." if status == "trained" else "Skipped Regime ML repair due to insufficient samples.",
                    "artifact_path": str(regime_ml_model.model_path.resolve()),
                    "report_path": "",
                    "sample_count": int(len(prepared_frame)),
                    "feature_count": int(len(regime_feature_columns)),
                    "metrics": {
                        "candidate_features": regime_feature_columns,
                        "neutral_filled_features": list(dict.fromkeys(filled_columns + filled_regime_columns)),
                    },
                }
            except Exception as exc:
                status = "error"
                payload = {
                    "component": "regime_ml",
                    "status": "error",
                    "message": f"Regime ML repair failed: {exc}",
                    "artifact_path": str(regime_ml_model.model_path.resolve()),
                    "report_path": "",
                    "sample_count": int(len(prepared_frame)),
                    "feature_count": int(len(regime_feature_columns)),
                    "metrics": {},
                }
            payloads.append(payload)
            subcomponent_statuses.append(status)

        market_intelligence = getattr(signal_engine, "market_intelligence", None)
        unsupervised_regime_service = getattr(market_intelligence, "unsupervised_regime_service", None) if market_intelligence is not None else None
        if bool(getattr(layer_toggles, "enable_unsupervised_regime_service", False)) and unsupervised_regime_service is not None:
            try:
                unsupervised_regime_service.fit(prepared_frame)
                status = "trained" if unsupervised_regime_service.is_trained else "skipped_insufficient_samples"
                payload = {
                    "component": "unsupervised_regime_service",
                    "status": status,
                    "message": "Unsupervised regime service repaired from scored source frame." if status == "trained" else "Skipped unsupervised regime repair due to insufficient samples.",
                    "artifact_path": str(unsupervised_regime_service.model_path.resolve()),
                    "report_path": "",
                    "sample_count": int(len(prepared_frame)),
                    "feature_count": int(len(list((unsupervised_regime_service._bundle or {}).get("feature_columns", [])))),
                    "metrics": {"neutral_filled_features": filled_columns},
                }
            except Exception as exc:
                status = "error"
                payload = {
                    "component": "unsupervised_regime_service",
                    "status": "error",
                    "message": f"Unsupervised regime repair failed: {exc}",
                    "artifact_path": str(unsupervised_regime_service.model_path.resolve()),
                    "report_path": "",
                    "sample_count": int(len(prepared_frame)),
                    "feature_count": 0,
                    "metrics": {},
                }
            payloads.append(payload)
            subcomponent_statuses.append(status)

        rl_risk_service = getattr(market_intelligence, "rl_risk_service", None) if market_intelligence is not None else None
        if bool(getattr(layer_toggles, "enable_rl_risk_service", False)) and rl_risk_service is not None:
            rl_feature_columns = list(meta_model.feature_columns)
            filled_rl_columns = self.multi_model_orchestrator._ensure_numeric_feature_columns(prepared_frame, rl_feature_columns, default=0.0)
            rl_artifact_path = Path(rl_risk_service.policy_layer.model_path)
            rl_artifact_zip = rl_artifact_path.with_suffix(".zip")
            if not rl_artifact_path.exists() and rl_artifact_zip.exists():
                rl_artifact_path = rl_artifact_zip
            try:
                rl_risk_service.fit(prepared_frame, rl_feature_columns)
                if not rl_artifact_path.exists() and rl_artifact_zip.exists():
                    rl_artifact_path = rl_artifact_zip
                status = "trained" if rl_risk_service.is_trained else "skipped_insufficient_samples"
                payload = {
                    "component": "rl_risk_service",
                    "status": status,
                    "message": "RL risk/execution service repaired from scored source frame." if status == "trained" else "Skipped RL risk/execution repair due to insufficient samples.",
                    "artifact_path": str(rl_artifact_path.resolve()),
                    "report_path": "",
                    "sample_count": int(len(prepared_frame)),
                    "feature_count": int(len(rl_feature_columns)),
                    "metrics": {"neutral_filled_features": list(dict.fromkeys(filled_columns + filled_rl_columns))},
                }
            except Exception as exc:
                status = "error"
                payload = {
                    "component": "rl_risk_service",
                    "status": "error",
                    "message": f"RL risk/execution repair failed: {exc}",
                    "artifact_path": str(rl_artifact_path.resolve()),
                    "report_path": "",
                    "sample_count": int(len(prepared_frame)),
                    "feature_count": int(len(rl_feature_columns)),
                    "metrics": {},
                }
            payloads.append(payload)
            subcomponent_statuses.append(status)

        ai_exit_model = getattr(signal_engine, "ai_exit_model", None)
        if bool(getattr(layer_toggles, "enable_ai_exit_layer", False)) and ai_exit_model is not None:
            exit_feature_columns = list(dict.fromkeys(list(meta_model.feature_columns) + [
                "catboost_probability", "tree_probability", "sequence_probability",
                "sequence_aligned_probability", "ml_probability", "signal_strength",
                "model_confidence", "model_agreement", "atr", "volatility_20",
                "regime_code", "director_signal", "strict_risk_gate",
            ]))
            filled_exit_columns = self.multi_model_orchestrator._ensure_numeric_feature_columns(prepared_frame, exit_feature_columns, default=0.0)
            try:
                ai_exit_model.fit(prepared_frame, exit_feature_columns)
                status = "trained" if ai_exit_model.is_trained else "skipped_insufficient_samples"
                payload = {
                    "component": "ai_exit_layer",
                    "status": status,
                    "message": "AI exit layer repaired from scored source frame." if status == "trained" else "Skipped AI exit repair due to insufficient samples.",
                    "artifact_path": str(ai_exit_model.model_path.resolve()),
                    "report_path": "",
                    "sample_count": int(len(prepared_frame)),
                    "feature_count": int(len(exit_feature_columns)),
                    "metrics": {
                        "candidate_features": exit_feature_columns,
                        "neutral_filled_features": list(dict.fromkeys(filled_columns + filled_exit_columns)),
                    },
                }
            except Exception as exc:
                status = "error"
                payload = {
                    "component": "ai_exit_layer",
                    "status": "error",
                    "message": f"AI exit repair failed: {exc}",
                    "artifact_path": str(ai_exit_model.model_path.resolve()),
                    "report_path": "",
                    "sample_count": int(len(prepared_frame)),
                    "feature_count": int(len(exit_feature_columns)),
                    "metrics": {},
                }
            payloads.append(payload)
            subcomponent_statuses.append(status)

        if not payloads:
            wrapper_status = "skipped"
            wrapper_message = "No auxiliary AI services were enabled for this stack."
        elif any(status == "error" for status in subcomponent_statuses):
            wrapper_status = "error"
            wrapper_message = "Auxiliary AI layer repair completed with errors. Check subcomponent statuses."
        else:
            wrapper_status = "trained"
            wrapper_message = "Auxiliary AI layer services repaired successfully."

        wrapper_payload = {
            "component": "auxiliary_ai_layers",
            "status": wrapper_status,
            "message": wrapper_message,
            "artifact_path": "",
            "report_path": "",
            "sample_count": int(len(prepared_frame)),
            "feature_count": int(len(meta_model.feature_columns)),
            "metrics": {
                "subcomponents": [{"component": str(payload.get("component", "") or ""), "status": str(payload.get("status", "") or "")} for payload in payloads],
                "neutral_filled_features": filled_columns,
            },
        }
        self._emit(progress_callback, {
            "type": "train_stage",
            "stage_key": "auxiliary_ai_layers",
            "title": "Auxiliary AI Layers",
            "status": "done" if wrapper_status != "error" else "error",
            "percent": 93.0,
            "message": wrapper_message,
            "detail": f"samples={len(prepared_frame)} | filled={len(filled_columns)}",
            "component": "auxiliary_ai_layers",
        })
        return [wrapper_payload, *payloads]


    def repair_model_stack_failed_components(
        self,
        *,
        symbol: str,
        timeframe: str,
        progress_callback: object | None = None,
        stop_event: Event | None = None,
    ) -> dict[str, object]:
        self._training_progress_callback = progress_callback
        self._training_stop_event = stop_event
        try:
            self._emit_progress(progress_callback, "repair_stack", 2, f"Inspecting failed components for {symbol}")
            self._raise_if_training_stopped(stop_event, progress_callback, stage_key="repair_prepare", percent=4.0, detail=f"{symbol} {timeframe}")
            status_payload = self.get_symbol_model_status(symbol, timeframe, self.config.stack_family)
            if not bool(status_payload.get("has_status_file", False)):
                raise ValueError(f"No status file found for {symbol} {timeframe}. Train the stack first.")
            training_manifest_path = str(status_payload.get("training_manifest_path", "") or "").strip()
            source_manifest_path = str(status_payload.get("source_manifest_path", "") or "").strip()
            if not training_manifest_path:
                raise ValueError(f"No training manifest found for {symbol} {timeframe}.")
            feature_contract_check = self._apply_model_feature_contract_for_inference(
                symbol=symbol,
                timeframe=timeframe,
                model_status=status_payload,
            )
            self._emit(
                progress_callback,
                {
                    "type": "status",
                    "message": (
                        f"Applied repair feature contract for {symbol} {timeframe}: "
                        f"{feature_contract_check.get('schema_status', 'unknown')}"
                    ),
                },
            )

            components = [dict(component) for component in list(status_payload.get("components", []))]
            artifact_exists = dict(status_payload.get("artifact_exists", {}))
            component_by_name = {str(component.get("component", "") or ""): component for component in components}
            for component in components:
                artifact_path = str(component.get("artifact_path", "") or "").strip()
                if not artifact_path:
                    continue
                path_obj = Path(artifact_path)
                if path_obj.exists() or path_obj.suffix:
                    continue
                zip_path = path_obj.with_suffix(".zip")
                if zip_path.exists():
                    component["artifact_path"] = str(zip_path.resolve())
            failed_components = [
                str(component.get("component", "") or "")
                for component in components
                if str(component.get("status", "") or "").strip().lower() == "error"
            ]
            component_artifact_map = {
                "catboost_meta": "catboost",
                "tree_ensemble": "trees",
                "mamba2_core": "mamba2_core",
                "deep_director_stack": "director",
                "unsupervised_regime_service": "unsupervised_regime",
                "rl_risk_service": "rl_risk",
                "wsl_mamba2_sidecar": "wsl_mamba2",
            }
            for component_name, artifact_key in component_artifact_map.items():
                if component_name not in failed_components and artifact_key in artifact_exists and not bool(artifact_exists.get(artifact_key, False)):
                    failed_components.append(component_name)
                component = component_by_name.get(component_name)
                artifact_path = str((component or {}).get("artifact_path", "") or "").strip()
                if component_name not in failed_components and artifact_path and not Path(artifact_path).exists():
                    failed_components.append(component_name)
            expected_feature_count = int(dict(status_payload.get("feature_contract", {}) or {}).get("feature_count", 0) or 0)
            if expected_feature_count <= 0:
                expected_feature_count = int(status_payload.get("feature_count", 0) or 0)
            feature_contract_components = {
                "catboost_meta",
                "tree_ensemble",
                "deep_director_stack",
                "rl_risk_service",
                "wsl_mamba2_sidecar",
            }
            if expected_feature_count > 0:
                for component_name in sorted(feature_contract_components):
                    component = component_by_name.get(component_name)
                    if not component:
                        continue
                    try:
                        component_feature_count = int(component.get("feature_count", 0) or 0)
                    except (TypeError, ValueError):
                        component_feature_count = 0
                    if component_feature_count > 0 and component_feature_count != expected_feature_count and component_name not in failed_components:
                        failed_components.append(component_name)
            quality_gate_validation = dict(status_payload.get("quality_gate_validation", {}) or {})
            quality_gate_errors = [str(item) for item in list(quality_gate_validation.get("errors", []) or [])]
            quality_gate_warnings = [str(item) for item in list(quality_gate_validation.get("warnings", []) or [])]
            quality_gate_messages = quality_gate_errors + quality_gate_warnings
            quality_component_map = {
                "catboost_meta": "catboost_meta",
                "deep_director_stack": "deep_director_stack",
                "wsl_mamba2_sidecar": "wsl_mamba2_sidecar",
            }
            if not bool(quality_gate_validation.get("ok", True)):
                for marker, component_name in quality_component_map.items():
                    if any(marker in message for message in quality_gate_messages) and component_name not in failed_components:
                        failed_components.append(component_name)
            failed_components = list(dict.fromkeys(item for item in failed_components if item))

            if not failed_components:
                summary = {
                    "status": str(status_payload.get("summary_status", "trained") or "trained"),
                    "message": "No failed components detected for repair.",
                    "source_manifest_path": source_manifest_path,
                    "training_manifest_path": training_manifest_path,
                    "report_path": str(status_payload.get("report_path", "") or ""),
                    "components": components,
                    "status_file": str(status_payload.get("status_file", "") or ""),
                    "training_start_date": str(status_payload.get("training_start_date", "") or ""),
                    "training_end_date": str(status_payload.get("training_end_date", "") or ""),
                    "repaired_components": [],
                }
                self._emit(progress_callback, {"type": "status", "message": f"No failed components found for {symbol} {timeframe}"})
                return summary

            self._emit(progress_callback, {"type": "status", "message": f"Repairing failed components for {symbol} {timeframe}"})
            self._emit(progress_callback, {"type": "train_stage", "stage_key": "repair_prepare", "title": "Repair Setup", "status": "running", "percent": 8.0, "message": "Loading training manifest and datasets", "detail": ", ".join(failed_components), "component": "repair_prepare"})

            training_manifest = self.dataset_manifest_store.load(training_manifest_path)
            meta_model, signal_engine = self._signal_stack(symbol, timeframe)
            features, labels, _weights = self.training_pipeline.load_training_dataset_from_manifest(
                manifest=training_manifest,
                meta_model=meta_model,
                signal_engine=signal_engine,
            )
            label_series = self._coerce_training_labels(labels)
            self._raise_if_training_stopped(stop_event, progress_callback, stage_key="repair_prepare", percent=18.0, detail=f"samples={len(features)}")
            self._emit(progress_callback, {"type": "train_stage", "stage_key": "repair_prepare", "title": "Repair Setup", "status": "done", "percent": 18.0, "message": "Loaded training dataset for repair", "detail": f"samples={len(features)} | features={features.shape[1] if not features.empty else 0}", "component": "repair_prepare"})

            repaired_components: list[str] = []

            if "catboost_meta" in failed_components:
                self._raise_if_training_stopped(stop_event, progress_callback, stage_key="catboost_meta", percent=27.0, detail=training_manifest_path)
                self._emit(progress_callback, {"type": "train_stage", "stage_key": "catboost_meta", "title": "CatBoost Meta", "status": "running", "percent": 28.0, "message": "Repairing CatBoost meta-model", "detail": f"{symbol} {timeframe}", "component": "catboost_meta"})
                catboost_result = self.training_pipeline.train_catboost_from_manifest(
                    manifest_path=training_manifest_path,
                    meta_model=meta_model,
                    signal_engine=signal_engine,
                )
                catboost_payload = {
                    "component": "catboost_meta",
                    "status": catboost_result.status,
                    "message": catboost_result.message,
                    "artifact_path": catboost_result.model_path,
                    "report_path": catboost_result.training_report_path,
                    "sample_count": catboost_result.sample_count,
                    "feature_count": catboost_result.feature_count,
                    "metrics": catboost_result.metrics,
                }
                self._replace_component_payload(components, catboost_payload)
                repaired_components.append("catboost_meta")
                self._emit(progress_callback, {"type": "train_stage", "stage_key": "catboost_meta", "title": "CatBoost Meta", "status": "done" if catboost_result.status != "error" else "error", "percent": 40.0, "message": catboost_result.message, "detail": f"samples={catboost_result.sample_count} | features={catboost_result.feature_count}", "component": "catboost_meta"})

            if "tree_ensemble" in failed_components:
                self._raise_if_training_stopped(stop_event, progress_callback, stage_key="tree_ensemble", percent=41.0, detail=f"samples={len(features)}")
                self._emit(progress_callback, {"type": "train_stage", "stage_key": "tree_ensemble", "title": "Tree Ensemble", "status": "running", "percent": 42.0, "message": "Repairing RandomForest/XGBoost ensemble", "detail": f"samples={len(features)}", "component": "tree_ensemble"})
                tree_ensemble = getattr(signal_engine, "tree_ensemble", None)
                if tree_ensemble is None:
                    tree_payload = {
                        "component": "tree_ensemble",
                        "status": "error",
                        "message": "Tree ensemble is not enabled in the active stack configuration.",
                        "artifact_path": "",
                        "report_path": "",
                        "sample_count": int(len(features)),
                        "feature_count": int(features.shape[1]) if not features.empty else 0,
                        "metrics": {},
                    }
                else:
                    tree_ensemble.fit(features, label_series)
                    tree_payload = {
                        "component": "tree_ensemble",
                        "status": "trained" if tree_ensemble.is_trained else "skipped_insufficient_samples",
                        "message": "RandomForest and XGBoost tabular ensemble trained." if tree_ensemble.is_trained else "Skipped tree ensemble training due to insufficient samples.",
                        "artifact_path": str(tree_ensemble.model_path.resolve()),
                        "report_path": "",
                        "sample_count": int(len(features)),
                        "feature_count": int(features.shape[1]) if not features.empty else 0,
                        "metrics": {
                            "class_balance": {str(key): int(value) for key, value in label_series.value_counts().sort_index().to_dict().items()},
                        },
                    }
                self._replace_component_payload(components, tree_payload)
                repaired_components.append("tree_ensemble")
                self._emit(progress_callback, {"type": "train_stage", "stage_key": "tree_ensemble", "title": "Tree Ensemble", "status": "done" if tree_payload["status"] != "error" else "error", "percent": 54.0, "message": str(tree_payload["message"]), "detail": f"samples={tree_payload['sample_count']} | features={tree_payload['feature_count']}", "component": "tree_ensemble"})

            if "mamba2_core" in failed_components:
                self._raise_if_training_stopped(stop_event, progress_callback, stage_key="mamba2_core", percent=55.0, detail=f"samples={len(features)}")
                self._emit(progress_callback, {"type": "train_stage", "stage_key": "mamba2_core", "title": "Mamba-2 Core", "status": "running", "percent": 56.0, "message": "Repairing dedicated Mamba-2 specialist", "detail": f"samples={len(features)} | features={features.shape[1] if not features.empty else 0}", "component": "mamba2_core"})
                mamba2_trainer = self._mamba2_trainer(symbol, timeframe)
                if mamba2_trainer is None:
                    mamba2_payload = {
                        "component": "mamba2_core",
                        "status": "error",
                        "message": "Mamba-2 trainer is not available for the active stack family.",
                        "artifact_path": "",
                        "report_path": "",
                        "sample_count": int(len(features)),
                        "feature_count": int(features.shape[1]) if not features.empty else 0,
                        "metrics": {},
                    }
                else:
                    training_frame = features.copy()
                    training_frame["label"] = label_series.values
                    mamba2_payload = mamba2_trainer.train_from_frame(
                        training_frame,
                        config=mamba2_trainer.default_config(
                            symbol=symbol,
                            timeframe=timeframe,
                            feature_columns=[column for column in features.columns if column != "time"],
                            progress_callback=progress_callback,
                        ),
                    )
                self._replace_component_payload(components, mamba2_payload)
                repaired_components.append("mamba2_core")
                self._emit(progress_callback, {"type": "train_stage", "stage_key": "mamba2_core", "title": "Mamba-2 Core", "status": "done" if mamba2_payload["status"] != "error" else "error", "percent": 70.0, "message": str(mamba2_payload["message"]), "detail": f"samples={mamba2_payload['sample_count']} | features={mamba2_payload['feature_count']}", "component": "mamba2_core"})

            if "deep_director_stack" in failed_components:
                self._raise_if_training_stopped(stop_event, progress_callback, stage_key="deep_director_stack", percent=71.0, detail=timeframe)
                self._emit(progress_callback, {"type": "train_stage", "stage_key": "deep_director_stack", "title": "Deep Director", "status": "running", "percent": 72.0, "message": "Repairing xLSTM / GRU / Mamba director stack", "detail": timeframe, "component": "deep_director_stack"})
                if not source_manifest_path:
                    deep_payload = {
                        "component": "deep_director_stack",
                        "status": "error",
                        "message": "Source manifest path is missing, cannot rebuild deep director stack.",
                        "artifact_path": "",
                        "report_path": "",
                        "sample_count": 0,
                        "feature_count": int(len(meta_model.feature_columns)),
                        "metrics": {},
                    }
                else:
                    source_manifest = self.dataset_manifest_store.load(source_manifest_path)
                    primary_frame = self.multi_model_orchestrator._load_frame(self.multi_model_orchestrator._resolve_source_parquet(source_manifest))
                    prepared_primary = meta_model.add_meta_features(signal_engine.prepare_market_data(primary_frame))
                    context_frames = self.multi_model_orchestrator._load_context_frames(source_manifest, primary_frame)
                    prepared_context = {
                        tf.upper(): meta_model.add_meta_features(signal_engine.prepare_market_data(frame))
                        for tf, frame in context_frames.items()
                        if isinstance(frame, pd.DataFrame) and not frame.empty
                    }
                    prepared_context.setdefault(timeframe.upper(), prepared_primary)
                    director_stack = self._director_stack(symbol, timeframe)
                    if hasattr(director_stack, "set_context"):
                        director_stack.set_context(symbol, timeframe, prepared_context)
                    director_result = director_stack.walk_forward_predict(prepared_primary, meta_model.feature_columns)
                    director_artifact = getattr(director_stack, "artifact_path", None)
                    director_runtime = dict(getattr(director_stack, "latest_runtime_info", {}))
                    source_rows = int(len(prepared_primary))
                    context_timeframes = sorted(prepared_context.keys())
                    director_training_windows = {
                        str(key): int(value)
                        for key, value in dict(getattr(director_stack, "latest_training_windows", {}) or {}).items()
                    }
                    director_training_windows_total = int(sum(director_training_windows.values()))
                    director_status = "trained" if getattr(director_stack, "is_trained", False) else "fallback"
                    director_message = "xLSTM/GRU/Mamba + XGBoost director trained from source market frame."
                    if director_runtime.get("fallback_trigger") == "cuda_runtime_error":
                        director_status = "fallback"
                        director_message = "Deep director retrained on CPU fallback after CUDA runtime failure."
                    deep_payload = {
                        "component": "deep_director_stack",
                        "status": director_status,
                        "message": director_message,
                        "artifact_path": str(director_artifact.resolve()) if isinstance(director_artifact, Path) else "",
                        "report_path": "",
                        "sample_count": source_rows,
                        "feature_count": int(len(meta_model.feature_columns)),
                        "metrics": {
                            "walk_forward_metrics": director_result.metrics,
                            "available_timeframes": context_timeframes,
                            "context_timeframes": context_timeframes,
                            "source_rows": source_rows,
                            "training_windows": director_training_windows,
                            "training_windows_total": director_training_windows_total,
                            "director_class_distribution": {
                                str(key): int(value)
                                for key, value in director_result.classes.value_counts().sort_index().to_dict().items()
                            }
                            if director_result.classes is not None
                            else {},
                            "hud_rows": list(getattr(director_stack, "latest_hud_rows", [])),
                            "runtime_info": director_runtime,
                        },
                    }
                self._replace_component_payload(components, deep_payload)
                repaired_components.append("deep_director_stack")
                deep_metrics = dict(deep_payload.get("metrics", {}) or {})
                self._emit(progress_callback, {"type": "train_stage", "stage_key": "deep_director_stack", "title": "Deep Director", "status": "done" if deep_payload["status"] != "error" else "error", "percent": 88.0, "message": str(deep_payload["message"]), "detail": f"source_rows={deep_payload['sample_count']} | trained_windows={deep_metrics.get('training_windows_total') or '-'} | tf={timeframe}", "component": "deep_director_stack"})

            if "wsl_mamba2_sidecar" in failed_components:
                self._raise_if_training_stopped(stop_event, progress_callback, stage_key="wsl_mamba2_sidecar", percent=89.0, detail=training_manifest_path)
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "wsl_mamba2_sidecar",
                        "title": "WSL Mamba-2 Sidecar",
                        "status": "running",
                        "percent": 90.0,
                        "message": "Repairing real Mamba-2 SSD sidecar in WSL",
                        "detail": training_manifest_path,
                        "component": "wsl_mamba2_sidecar",
                    },
                )
                try:
                    sidecar_payload = self._train_wsl_mamba2_sidecar_from_manifest(
                        manifest_path=training_manifest_path,
                        progress_callback=progress_callback,
                        resume=True,
                    )
                except Exception as exc:
                    sidecar_payload = {
                        "component": "wsl_mamba2_sidecar",
                        "status": "error",
                        "message": f"WSL Mamba-2 sidecar repair failed safely: {exc}",
                        "artifact_path": "",
                        "report_path": "",
                        "sample_count": 0,
                        "feature_count": 0,
                        "metrics": {},
                    }
                self._replace_component_payload(components, sidecar_payload)
                repaired_components.append("wsl_mamba2_sidecar")
                self._emit(
                    progress_callback,
                    {
                        "type": "train_stage",
                        "stage_key": "wsl_mamba2_sidecar",
                        "title": "WSL Mamba-2 Sidecar",
                        "status": "done" if sidecar_payload.get("status") == "trained" else "error",
                        "percent": 92.0,
                        "message": str(sidecar_payload.get("message", "")),
                        "detail": str(sidecar_payload.get("artifact_path", "")),
                        "component": "wsl_mamba2_sidecar",
                    },
                )

            if "auxiliary_ai_layers" in failed_components:
                try:
                    auxiliary_payloads = self._repair_auxiliary_ai_layers_from_source(
                        symbol=symbol,
                        timeframe=timeframe,
                        source_manifest_path=source_manifest_path,
                        progress_callback=progress_callback,
                        stop_event=stop_event,
                    )
                except Exception as exc:
                    auxiliary_payloads = [{
                        "component": "auxiliary_ai_layers",
                        "status": "error",
                        "message": f"Auxiliary AI layer repair failed safely: {exc}",
                        "artifact_path": "",
                        "report_path": "",
                        "sample_count": 0,
                        "feature_count": 0,
                        "metrics": {},
                    }]
                    self._emit(progress_callback, {
                        "type": "train_stage",
                        "stage_key": "auxiliary_ai_layers",
                        "title": "Auxiliary AI Layers",
                        "status": "error",
                        "percent": 93.0,
                        "message": str(auxiliary_payloads[0]["message"]),
                        "detail": "Check component error details",
                        "component": "auxiliary_ai_layers",
                    })
                for auxiliary_payload in auxiliary_payloads:
                    self._replace_component_payload(components, auxiliary_payload)
                repaired_components.append("auxiliary_ai_layers")

            summary_status, summary_message = self._summarize_component_payloads(components)
            if repaired_components:
                summary_message = f"Repaired components: {', '.join(repaired_components)}. {summary_message}"
            report_path = str(status_payload.get("report_path", "") or "") or str(
                (self.root / "research" / "reports" / f"multi_model_train_report_{Path(training_manifest_path).stem}.json").resolve()
            )
            self._emit(progress_callback, {"type": "train_stage", "stage_key": "write_status", "title": "Status & Registry", "status": "running", "percent": 94.0, "message": "Saving repaired component status", "detail": report_path, "component": "write_status"})
            self._write_multi_model_training_report(
                report_path=report_path,
                status=summary_status,
                source_manifest_path=source_manifest_path,
                training_manifest_path=training_manifest_path,
                components=components,
            )
            summary = {
                "status": summary_status,
                "message": summary_message,
                "source_manifest_path": source_manifest_path,
                "training_manifest_path": training_manifest_path,
                "report_path": report_path,
                "components": components,
                "training_start_date": str(status_payload.get("training_start_date", "") or ""),
                "training_end_date": str(status_payload.get("training_end_date", "") or ""),
                "repaired_components": repaired_components,
            }
            status_path = self._write_symbol_model_status(symbol=symbol, timeframe=timeframe, summary=summary)
            try:
                version_status_path = self._snapshot_model_stack_version(
                    symbol=symbol,
                    timeframe=timeframe,
                    stack_family=self.config.stack_family,
                    status_path=status_path,
                )
                summary["model_version_status_file"] = str(version_status_path.resolve())
            except Exception as exc:
                self.logger.warning("Could not snapshot repaired model version: %s", exc)
            summary["status_file"] = str(status_path.resolve())
            self._register_training_experiment(
                symbol=symbol,
                timeframe=timeframe,
                summary=summary,
                manifest_path=source_manifest_path or training_manifest_path,
                start_date=str(status_payload.get("training_start_date", "") or ""),
                end_date=str(status_payload.get("training_end_date", "") or ""),
            )
            self._emit(progress_callback, {"type": "train_stage", "stage_key": "write_status", "title": "Status & Registry", "status": "done" if summary_status != "error" else "error", "percent": 99.0, "message": "Saved repaired component status", "detail": str(status_path.resolve()), "component": "write_status"})
            payload = {
                "type": "train_stack_result",
                "operation": "repair_failed_components",
                "symbol": symbol,
                "timeframe": timeframe,
                "stack_family": self.config.stack_family,
                "bars": self.config.history_bars,
                "start_date": str(status_payload.get("training_start_date", "") or ""),
                "end_date": str(status_payload.get("training_end_date", "") or ""),
                "source_manifest_path": source_manifest_path,
                "summary": summary,
            }
            self._emit(progress_callback, payload)
            self.logger.info(
                "Repaired model stack components for %s %s | repaired=%s | status=%s",
                symbol,
                timeframe,
                ",".join(repaired_components) if repaired_components else "none",
                summary_status,
            )
            return summary
        finally:
            self._training_progress_callback = None
            self._training_stop_event = None

