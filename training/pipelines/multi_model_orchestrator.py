from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from threading import Event
from typing import Any, Callable

import numpy as np
import pandas as pd

from datasets.builders.dataset_manifest import DatasetManifest, DatasetManifestStore
from datasets.builders.training_dataset_builder import TrainingDatasetBuilder
from features.orderflow_tick_ai import ORDER_FLOW_FEATURE_COLUMNS, build_orderflow_bar_proxy_features
from ml_model import CatBoostMetaModel
from signal_engine import SignalEngine
from training.pipelines.manifest_training_pipeline import ManifestAwareTrainingPipeline, ManifestTrainingResult


@dataclass(slots=True)
class ComponentTrainingResult:
    component: str
    status: str
    message: str
    artifact_path: str = ""
    report_path: str = ""
    sample_count: int = 0
    feature_count: int = 0
    metrics: dict[str, Any] | None = None


@dataclass(slots=True)
class MultiModelOrchestratorResult:
    status: str
    message: str
    source_manifest_path: str
    training_manifest_path: str
    report_path: str
    components: list[ComponentTrainingResult]


class MultiModelTrainingOrchestrator:
    def __init__(
        self,
        *,
        project_root: Path,
        manifest_store: DatasetManifestStore,
        training_dataset_builder: TrainingDatasetBuilder,
        catboost_pipeline: ManifestAwareTrainingPipeline,
        signal_stack_factory: Callable[[str, str], tuple[CatBoostMetaModel, SignalEngine]],
        director_stack_factory: Callable[[str, str], Any],
        mamba2_trainer_factory: Callable[[str, str], Any | None] | None = None,
        config: Any | None = None,
    ) -> None:
        self.project_root = Path(project_root)
        self.manifest_store = manifest_store
        self.training_dataset_builder = training_dataset_builder
        self.catboost_pipeline = catboost_pipeline
        # config is injected explicitly from AppConfig so that training_quality_preset
        # and other settings can be read correctly. ManifestAwareTrainingPipeline does
        # not carry a config attribute, so we must NOT rely on getattr(catboost_pipeline).
        self.config = config
        self.signal_stack_factory = signal_stack_factory
        self.director_stack_factory = director_stack_factory
        self.mamba2_trainer_factory = mamba2_trainer_factory
        self.report_root = self.project_root / "research" / "reports"
        self.report_root.mkdir(parents=True, exist_ok=True)

    def _emit(self, callback: Callable[[dict[str, object]], None] | None, payload: dict[str, object]) -> None:
        if callback is not None:
            callback(payload)

    def _emit_stage(
        self,
        callback: Callable[[dict[str, object]], None] | None,
        *,
        stage_key: str,
        title: str,
        status: str,
        percent: float,
        message: str,
        detail: str = "",
        component: str = "",
    ) -> None:
        self._emit(
            callback,
            {
                "type": "train_stage",
                "stage_key": stage_key,
                "title": title,
                "status": status,
                "percent": max(0.0, min(float(percent), 100.0)),
                "message": message,
                "detail": detail,
                "component": component or stage_key,
            },
        )

    def _raise_if_stopped(
        self,
        stop_event: Event | None,
        progress_callback: Callable[[dict[str, object]], None] | None,
        *,
        stage_key: str,
        percent: float,
        detail: str = "",
    ) -> None:
        if stop_event is None or not stop_event.is_set():
            return
        message = "Training stopped by user. Resume can continue from the saved source/training manifest."
        self._emit_stage(
            progress_callback,
            stage_key=stage_key,
            title="User Stop",
            status="stopped",
            percent=percent,
            message=message,
            detail=detail,
            component=stage_key,
        )
        raise InterruptedError(message)

    def _load_frame(self, parquet_path: str | Path) -> pd.DataFrame:
        frame = pd.read_parquet(parquet_path)
        if "time" not in frame.columns:
            raise ValueError(f"Parquet dataset must contain 'time' column: {parquet_path}")
        frame["time"] = pd.to_datetime(frame["time"], utc=True)
        return frame.set_index("time").sort_index()

    def _ensure_numeric_feature_columns(
        self,
        frame: pd.DataFrame,
        feature_columns: list[str],
        *,
        default: float = 0.0,
    ) -> list[str]:
        """Keep auxiliary services resilient when optional feature groups were not built."""
        filled_columns: list[str] = []
        for column in feature_columns:
            if column not in frame.columns:
                frame[column] = default
                filled_columns.append(column)
            frame[column] = (
                pd.to_numeric(frame[column], errors="coerce")
                .replace([np.inf, -np.inf], np.nan)
                .fillna(default)
                .astype(float)
            )
        return filled_columns

    def _ensure_orderflow_proxy_columns(self, frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
        missing_columns = [column for column in ORDER_FLOW_FEATURE_COLUMNS if column not in frame.columns]
        if not missing_columns:
            return frame, []

        try:
            frame = build_orderflow_bar_proxy_features(frame)
        except Exception as exc:
            self.logger.warning("Order-flow proxy feature build failed; filling neutral values: %s", exc)

        still_missing = [column for column in ORDER_FLOW_FEATURE_COLUMNS if column not in frame.columns]
        filled_columns = list(dict.fromkeys(missing_columns + still_missing))
        self._ensure_numeric_feature_columns(frame, filled_columns, default=0.0)
        return frame, filled_columns

    def _resolve_source_parquet(self, manifest: DatasetManifest) -> str:
        processed_parquet = manifest.artifacts.get("processed_parquet")
        if processed_parquet:
            return str(processed_parquet)
        primary_snapshot = next(
            (record for record in manifest.snapshot_records if str(record.get("role", "")).lower() == "primary"), None
        )
        if primary_snapshot and primary_snapshot.get("parquet_path"):
            return str(primary_snapshot["parquet_path"])
        if manifest.snapshot_records:
            return str(manifest.snapshot_records[0]["parquet_path"])
        raise ValueError("Manifest does not contain processed_parquet or snapshot parquet path")

    def _resolve_source_manifest(
        self, manifest_path: str | Path, training_manifest: DatasetManifest
    ) -> tuple[str, DatasetManifest]:
        source_manifest_path = str(
            training_manifest.artifacts.get("source_manifest_path") or Path(manifest_path).resolve()
        )
        source_manifest = self.manifest_store.load(source_manifest_path)
        return source_manifest_path, source_manifest

    def _load_context_frames(
        self, source_manifest: DatasetManifest, primary_frame: pd.DataFrame
    ) -> dict[str, pd.DataFrame]:
        frames: dict[str, pd.DataFrame] = {source_manifest.timeframe.upper(): primary_frame}
        for record in source_manifest.snapshot_records:
            parquet_path = record.get("parquet_path")
            timeframe = str(record.get("timeframe", "")).upper()
            if not parquet_path or not timeframe:
                continue
            try:
                frames[timeframe] = self._load_frame(parquet_path)
            except Exception:
                continue
        return frames

    def _component_from_catboost(self, result: ManifestTrainingResult) -> ComponentTrainingResult:
        return ComponentTrainingResult(
            component="catboost_meta",
            status=result.status,
            message=result.message,
            artifact_path=result.model_path,
            report_path=result.training_report_path,
            sample_count=result.sample_count,
            feature_count=result.feature_count,
            metrics=result.metrics,
        )

    def train_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        layer_toggles,
        feature_selection,
        progress_callback: Callable[[dict[str, object]], None] | None = None,
        stop_event: Event | None = None,
    ) -> MultiModelOrchestratorResult:
        started_at = datetime.now()
        source_manifest_input = self.manifest_store.load(manifest_path)
        symbol = source_manifest_input.symbol
        timeframe = source_manifest_input.timeframe
        self._raise_if_stopped(
            stop_event, progress_callback, stage_key="training_dataset_builder", percent=41, detail=str(manifest_path)
        )

        meta_model, signal_engine = self.signal_stack_factory(symbol, timeframe)
        components: list[ComponentTrainingResult] = []

        if source_manifest_input.manifest_type == "training_dataset":
            training_manifest_path = str(Path(manifest_path).resolve())
        else:
            self._emit_stage(
                progress_callback,
                stage_key="training_dataset_builder",
                title="Training Dataset",
                status="running",
                percent=42,
                message="Building dedicated training dataset",
                detail=f"{symbol} {timeframe}",
            )
            training_dataset = self.training_dataset_builder.build_from_manifest(
                manifest_path=manifest_path,
                meta_model=meta_model,
                signal_engine=signal_engine,
                layer_toggles=layer_toggles,
                feature_selection=feature_selection,
            )
            self._raise_if_stopped(
                stop_event,
                progress_callback,
                stage_key="training_dataset_builder",
                percent=50,
                detail=str(manifest_path),
            )
            training_manifest_path = training_dataset.training_manifest_path
            components.append(
                ComponentTrainingResult(
                    component="training_dataset_builder",
                    status=training_dataset.status,
                    message=training_dataset.message,
                    artifact_path=training_dataset.training_manifest_path,
                    report_path=training_dataset.feature_set_manifest_path,
                    sample_count=training_dataset.sample_count,
                    feature_count=training_dataset.feature_count,
                    metrics={
                        "feature_set_version_id": training_dataset.feature_set_version_id,
                        "features_path": training_dataset.features_path,
                        "labels_path": training_dataset.labels_path,
                        "weights_path": training_dataset.weights_path,
                    },
                )
            )
            self._emit_stage(
                progress_callback,
                stage_key="training_dataset_builder",
                title="Training Dataset",
                status="done" if training_dataset.status != "error" else "error",
                percent=50,
                message=training_dataset.message,
                detail=f"samples={training_dataset.sample_count} | features={training_dataset.feature_count}",
            )

        training_manifest = self.manifest_store.load(training_manifest_path)
        source_manifest_path, source_manifest = self._resolve_source_manifest(manifest_path, training_manifest)
        self._raise_if_stopped(
            stop_event, progress_callback, stage_key="catboost_meta", percent=55, detail=str(training_manifest_path)
        )

        self._emit_stage(
            progress_callback,
            stage_key="catboost_meta",
            title="CatBoost Meta",
            status="running",
            percent=56,
            message="Training CatBoost meta-model",
            detail=f"{symbol} {timeframe}",
            component="catboost_meta",
        )
        catboost_result = self.catboost_pipeline.train_catboost_from_manifest(
            manifest_path=training_manifest_path,
            meta_model=meta_model,
            signal_engine=signal_engine,
        )
        self._raise_if_stopped(
            stop_event, progress_callback, stage_key="catboost_meta", percent=63, detail=str(training_manifest_path)
        )
        components.append(self._component_from_catboost(catboost_result))
        self._emit_stage(
            progress_callback,
            stage_key="catboost_meta",
            title="CatBoost Meta",
            status="done" if catboost_result.status != "error" else "error",
            percent=63,
            message=catboost_result.message,
            detail=f"samples={catboost_result.sample_count} | features={catboost_result.feature_count}",
            component="catboost_meta",
        )

        features, labels, _weights = self.catboost_pipeline.load_training_dataset_from_manifest(
            manifest=training_manifest,
            meta_model=meta_model,
            signal_engine=signal_engine,
        )

        tree_ensemble = getattr(signal_engine, "tree_ensemble", None)
        if tree_ensemble is not None:
            self._raise_if_stopped(
                stop_event, progress_callback, stage_key="tree_ensemble", percent=65, detail=f"samples={len(features)}"
            )
            self._emit_stage(
                progress_callback,
                stage_key="tree_ensemble",
                title="Tree Ensemble",
                status="running",
                percent=66,
                message="Training RandomForest/XGBoost ensemble",
                detail=f"samples={len(features)}",
                component="tree_ensemble",
            )
            try:
                tree_ensemble.fit(features, labels)
                components.append(
                    ComponentTrainingResult(
                        component="tree_ensemble",
                        status="trained" if tree_ensemble.is_trained else "skipped_insufficient_samples",
                        message="RandomForest and XGBoost tabular ensemble trained."
                        if tree_ensemble.is_trained
                        else "Skipped tree ensemble training due to insufficient samples.",
                        artifact_path=str(tree_ensemble.model_path.resolve()),
                        sample_count=int(len(features)),
                        feature_count=int(features.shape[1]) if not features.empty else 0,
                        metrics={
                            "class_balance": {
                                str(key): int(value)
                                for key, value in labels.value_counts().sort_index().to_dict().items()
                            },
                        },
                    )
                )
                self._emit_stage(
                    progress_callback,
                    stage_key="tree_ensemble",
                    title="Tree Ensemble",
                    status="done" if tree_ensemble.is_trained else "warning",
                    percent=70,
                    message="RandomForest and XGBoost tabular ensemble trained."
                    if tree_ensemble.is_trained
                    else "Skipped tree ensemble training due to insufficient samples.",
                    detail=f"samples={len(features)} | features={features.shape[1] if not features.empty else 0}",
                    component="tree_ensemble",
                )
            except InterruptedError:
                raise
            except Exception as exc:
                components.append(
                    ComponentTrainingResult(
                        component="tree_ensemble",
                        status="error",
                        message=f"Tree ensemble training failed: {exc}",
                        artifact_path=str(tree_ensemble.model_path.resolve()),
                        sample_count=int(len(features)),
                        feature_count=int(features.shape[1]) if not features.empty else 0,
                    )
                )
                self._emit_stage(
                    progress_callback,
                    stage_key="tree_ensemble",
                    title="Tree Ensemble",
                    status="error",
                    percent=70,
                    message=f"Tree ensemble training failed: {exc}",
                    detail="Check component error details",
                    component="tree_ensemble",
                )

        production_fast = str(getattr(self.config, "training_quality_preset", "")).lower() == "production_fast"
        mamba2_trainer = (
            None
            if production_fast
            else (self.mamba2_trainer_factory(symbol, timeframe) if self.mamba2_trainer_factory is not None else None)
        )
        if mamba2_trainer is not None:
            self._raise_if_stopped(
                stop_event, progress_callback, stage_key="mamba2_core", percent=71, detail=f"samples={len(features)}"
            )
            self._emit_stage(
                progress_callback,
                stage_key="mamba2_core",
                title="Mamba-2 Core",
                status="running",
                percent=72,
                message="Training dedicated Mamba-2 specialist",
                detail=f"samples={len(features)} | features={features.shape[1] if not features.empty else 0}",
                component="mamba2_core",
            )
            try:
                training_frame = features.copy()
                training_frame["label"] = labels.astype(int)
                components.append(
                    ComponentTrainingResult(
                        **mamba2_trainer.train_from_frame(
                            training_frame,
                            config=mamba2_trainer.default_config(
                                symbol=symbol,
                                timeframe=timeframe,
                                feature_columns=list(features.columns),
                                progress_callback=progress_callback,
                            ),
                        )
                    )
                )
                latest_component = components[-1]
                self._emit_stage(
                    progress_callback,
                    stage_key="mamba2_core",
                    title="Mamba-2 Core",
                    status="done" if latest_component.status != "error" else "error",
                    percent=76,
                    message=latest_component.message,
                    detail=f"samples={latest_component.sample_count} | features={latest_component.feature_count}",
                    component="mamba2_core",
                )
            except InterruptedError:
                raise
            except Exception as exc:
                components.append(
                    ComponentTrainingResult(
                        component="mamba2_core",
                        status="error",
                        message=f"Mamba-2 core training failed: {exc}",
                        artifact_path=str(mamba2_trainer.artifact_path.resolve()),
                        sample_count=int(len(features)),
                        feature_count=int(features.shape[1]) if not features.empty else 0,
                    )
                )
                self._emit_stage(
                    progress_callback,
                    stage_key="mamba2_core",
                    title="Mamba-2 Core",
                    status="error",
                    percent=76,
                    message=f"Mamba-2 core training failed: {exc}",
                    detail="Check component error details",
                    component="mamba2_core",
                )

        try:
            self._raise_if_stopped(
                stop_event, progress_callback, stage_key="deep_director_stack", percent=77, detail=timeframe
            )
            self._emit_stage(
                progress_callback,
                stage_key="deep_director_stack",
                title="Deep Director",
                status="running",
                percent=78,
                message="Training xLSTM / GRU / Mamba director stack",
                detail=f"timeframes={timeframe}",
                component="deep_director_stack",
            )
            director_stack = self.director_stack_factory(symbol, timeframe)
            primary_frame = self._load_frame(self._resolve_source_parquet(source_manifest))
            prepared_primary = meta_model.add_meta_features(signal_engine.prepare_market_data(primary_frame))
            context_frames = self._load_context_frames(source_manifest, primary_frame)
            prepared_context = {
                tf.upper(): meta_model.add_meta_features(signal_engine.prepare_market_data(frame))
                for tf, frame in context_frames.items()
                if isinstance(frame, pd.DataFrame) and not frame.empty
            }
            prepared_context.setdefault(timeframe.upper(), prepared_primary)
            if hasattr(director_stack, "set_context"):
                director_stack.set_context(symbol, timeframe, prepared_context)
            source_rows = int(len(prepared_primary))
            context_timeframes = sorted(prepared_context.keys())
            if production_fast and hasattr(director_stack, "fit") and hasattr(director_stack, "predict_proba"):
                target = labels.loc[prepared_primary.index] if hasattr(labels, "loc") else labels
                train_features = prepared_primary.loc[:, [col for col in meta_model.feature_columns if col in prepared_primary.columns]]
                director_stack.fit(train_features, target)
                probabilities = director_stack.predict_proba(train_features)
                import pandas as _pd
                director_result = type("SimpleDirectorResult", (), {
                    "metrics": {"mode": "production_fast", "probability_mean": float(_pd.Series(probabilities).mean())},
                    "classes": _pd.Series((probabilities >= 0.5).astype(int), index=train_features.index),
                })()
                director_training_windows = {timeframe.upper(): int(len(train_features))}
            else:
                director_result = director_stack.walk_forward_predict(prepared_primary, meta_model.feature_columns)
                director_training_windows = {
                    str(key): int(value)
                    for key, value in dict(getattr(director_stack, "latest_training_windows", {}) or {}).items()
                }
            director_training_windows_total = int(sum(director_training_windows.values()))
            self._raise_if_stopped(
                stop_event,
                progress_callback,
                stage_key="deep_director_stack",
                percent=90,
                detail=f"source_rows={source_rows}",
            )
            director_artifact = getattr(director_stack, "artifact_path", None)
            director_runtime = dict(getattr(director_stack, "latest_runtime_info", {}))
            director_status = "trained" if getattr(director_stack, "is_trained", False) else "fallback"
            director_message = "Production-fast simple sequence stack trained from selected feature frame." if production_fast else "xLSTM/GRU/Mamba + XGBoost director trained from source market frame."
            if director_runtime.get("fallback_trigger") == "cuda_runtime_error":
                director_status = "fallback"
                director_message = "Deep director retrained on CPU fallback after CUDA runtime failure."
            components.append(
                ComponentTrainingResult(
                    component="deep_director_stack",
                    status=director_status,
                    message=director_message,
                    artifact_path=str(director_artifact.resolve()) if isinstance(director_artifact, Path) else "",
                    sample_count=source_rows,
                    feature_count=int(len(meta_model.feature_columns)),
                    metrics={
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
                )
            )
            self._emit_stage(
                progress_callback,
                stage_key="deep_director_stack",
                title="Deep Director",
                status="done" if director_status != "error" else "error",
                percent=92,
                message=director_message,
                detail=(
                    f"source_rows={source_rows} | "
                    f"trained_windows={director_training_windows_total or '-'} | "
                    f"contexts={', '.join(context_timeframes)}"
                ),
                component="deep_director_stack",
            )
        except InterruptedError:
            raise
        except Exception as exc:
            self.logger.exception("Deep director training failed for %s %s", symbol, timeframe)
            components.append(
                ComponentTrainingResult(
                    component="deep_director_stack",
                    status="error",
                    message=f"Deep director training failed: {exc}",
                    sample_count=0,
                    feature_count=int(len(meta_model.feature_columns)),
                )
            )
            self._emit_stage(
                progress_callback,
                stage_key="deep_director_stack",
                title="Deep Director",
                status="error",
                percent=92,
                message=f"Deep director training failed: {exc}",
                detail="Check component error details",
                component="deep_director_stack",
            )

        try:
            self._raise_if_stopped(
                stop_event,
                progress_callback,
                stage_key="auxiliary_ai_layers",
                percent=92,
                detail="before scored-frame auxiliary layers",
            )
            if bool(getattr(layer_toggles, "skip_training_auxiliary_scored_frame", False)):
                components.append(
                    ComponentTrainingResult(
                        component="auxiliary_ai_layers",
                        status="skipped",
                        message="Skipped auxiliary scored-frame services for unattended auto-training safety.",
                    )
                )
                self._emit_stage(
                    progress_callback,
                    stage_key="auxiliary_ai_layers",
                    title="Auxiliary AI Layers",
                    status="done",
                    percent=96,
                    message="Skipped scored-frame auxiliary layers for unattended queue safety.",
                    detail="Core stack, deep director and Mamba-2 sidecar stay trainable.",
                    component="auxiliary_ai_layers",
                )
                raise StopIteration("__skip_auxiliary_ai_layers__")
            inference_meta_model, inference_signal_engine = self.signal_stack_factory(symbol, timeframe)
            primary_frame_for_layers = self._load_frame(self._resolve_source_parquet(source_manifest))
            context_frames_for_layers = self._load_context_frames(source_manifest, primary_frame_for_layers)
            try:
                inference_signal_engine.set_multi_timeframe_context(symbol, timeframe, context_frames_for_layers)
            except Exception:
                pass
            prepared_scored_frame = inference_signal_engine.prepare_market_data(primary_frame_for_layers)
            prepared_scored_frame, auxiliary_filled_columns = self._ensure_orderflow_proxy_columns(
                prepared_scored_frame
            )
            auxiliary_filled_columns.extend(
                self._ensure_numeric_feature_columns(
                    prepared_scored_frame,
                    list(inference_meta_model.feature_columns),
                    default=0.0,
                )
            )
            prepared_scored_frame.attrs["symbol"] = symbol
            try:
                prepared_scored_frame = inference_signal_engine.score_frame(
                    prepared_scored_frame,
                    train_meta_model=False,
                    walk_forward=True,
                    frozen_inference=False,
                )
            except KeyError as exc:
                if str(exc).strip("'\"") != "final_signal":
                    raise
                self.logger.warning(
                    "Auxiliary scored-frame walk-forward scoring missed final_signal for %s %s; "
                    "retrying with frozen inference and neutral fallback.",
                    symbol,
                    timeframe,
                )
                self._emit_stage(
                    progress_callback,
                    stage_key="auxiliary_ai_layers",
                    title="Auxiliary AI Layers",
                    status="running",
                    percent=92.5,
                    message="Scored-frame walk-forward missed final_signal; retrying safely.",
                    detail="fallback=frozen_inference + neutral final_signal if needed",
                    component="auxiliary_ai_layers",
                )
                prepared_scored_frame = inference_signal_engine.score_frame(
                    prepared_scored_frame,
                    train_meta_model=False,
                    walk_forward=False,
                    frozen_inference=True,
                )
            if "final_signal" not in prepared_scored_frame.columns:
                fallback_signal = None
                for candidate in ("director_signal", "primary_signal", "signal", "target_signal", "target", "label", "y"):
                    if candidate in prepared_scored_frame.columns:
                        fallback_signal = pd.to_numeric(
                            prepared_scored_frame[candidate],
                            errors="coerce",
                        ).fillna(0).astype(int)
                        break
                if fallback_signal is None:
                    fallback_signal = pd.Series(0, index=prepared_scored_frame.index, dtype="int64")
                prepared_scored_frame["final_signal"] = fallback_signal
                auxiliary_filled_columns.append("final_signal")
                self.logger.warning(
                    "Auxiliary scored frame for %s %s did not contain final_signal; injected safe fallback.",
                    symbol,
                    timeframe,
                )
            prepared_scored_frame["final_signal"] = pd.to_numeric(
                prepared_scored_frame["final_signal"],
                errors="coerce",
            ).fillna(0).astype(int)
            prepared_scored_frame, extra_filled_columns = self._ensure_orderflow_proxy_columns(prepared_scored_frame)
            auxiliary_filled_columns.extend(extra_filled_columns)
            auxiliary_filled_columns.extend(
                self._ensure_numeric_feature_columns(
                    prepared_scored_frame,
                    list(inference_meta_model.feature_columns),
                    default=0.0,
                )
            )
            auxiliary_filled_columns = list(dict.fromkeys(auxiliary_filled_columns))

            regime_ml_model = getattr(inference_signal_engine, "regime_ml_model", None)
            if bool(getattr(layer_toggles, "enable_regime_ml", False)) and regime_ml_model is not None:
                self._emit_stage(
                    progress_callback,
                    stage_key="regime_ml",
                    title="Regime ML",
                    status="running",
                    percent=93,
                    message="Training ML regime classifier",
                    detail=f"samples={len(prepared_scored_frame)}",
                    component="regime_ml",
                )
                try:
                    regime_feature_columns = list(
                        dict.fromkeys(
                            inference_meta_model.feature_columns
                            + ["signal_strength", "atr", "volatility_20", "regime_code"]
                        )
                    )
                    filled_regime_columns = self._ensure_numeric_feature_columns(
                        prepared_scored_frame,
                        regime_feature_columns,
                        default=0.0,
                    )
                    regime_ml_model.fit(prepared_scored_frame, regime_feature_columns)
                    regime_status = "trained" if regime_ml_model.is_trained else "skipped_insufficient_samples"
                    regime_message = (
                        "Regime ML classifier trained from scored source frame."
                        if regime_ml_model.is_trained
                        else "Skipped Regime ML training due to insufficient samples."
                    )
                    components.append(
                        ComponentTrainingResult(
                            component="regime_ml",
                            status=regime_status,
                            message=regime_message,
                            artifact_path=str(regime_ml_model.model_path.resolve()),
                            sample_count=int(len(prepared_scored_frame)),
                            feature_count=int(len(regime_feature_columns)),
                            metrics={
                                "candidate_features": list(regime_feature_columns),
                                "neutral_filled_features": list(
                                    dict.fromkeys(auxiliary_filled_columns + filled_regime_columns)
                                ),
                            },
                        )
                    )
                    self._emit_stage(
                        progress_callback,
                        stage_key="regime_ml",
                        title="Regime ML",
                        status="done" if regime_status != "error" else "error",
                        percent=94,
                        message=regime_message,
                        detail=f"artifact={regime_ml_model.model_path.name}",
                        component="regime_ml",
                    )
                except InterruptedError:
                    raise
                except Exception as exc:
                    components.append(
                        ComponentTrainingResult(
                            component="regime_ml",
                            status="error",
                            message=f"Regime ML training failed: {exc}",
                            artifact_path=str(regime_ml_model.model_path.resolve()),
                            sample_count=int(len(prepared_scored_frame)),
                            feature_count=int(len(inference_meta_model.feature_columns)),
                        )
                    )
                    self._emit_stage(
                        progress_callback,
                        stage_key="regime_ml",
                        title="Regime ML",
                        status="error",
                        percent=94,
                        message=f"Regime ML training failed: {exc}",
                        detail="Check component error details",
                        component="regime_ml",
                    )

            ai_exit_model = getattr(inference_signal_engine, "ai_exit_model", None)
            if bool(getattr(layer_toggles, "enable_ai_exit_layer", False)) and ai_exit_model is not None:
                self._emit_stage(
                    progress_callback,
                    stage_key="ai_exit_layer",
                    title="AI Exit",
                    status="running",
                    percent=95,
                    message="Training AI exit layer",
                    detail=f"samples={len(prepared_scored_frame)}",
                    component="ai_exit_layer",
                )
                try:
                    exit_feature_columns = list(
                        dict.fromkeys(
                            inference_meta_model.feature_columns
                            + [
                                "catboost_probability",
                                "tree_probability",
                                "sequence_probability",
                                "sequence_aligned_probability",
                                "ml_probability",
                                "signal_strength",
                                "model_confidence",
                                "model_agreement",
                                "atr",
                                "volatility_20",
                                "regime_code",
                                "director_signal",
                                "strict_risk_gate",
                            ]
                        )
                    )
                    filled_exit_columns = self._ensure_numeric_feature_columns(
                        prepared_scored_frame,
                        exit_feature_columns,
                        default=0.0,
                    )
                    ai_exit_model.fit(prepared_scored_frame, exit_feature_columns)
                    exit_status = "trained" if ai_exit_model.is_trained else "skipped_insufficient_samples"
                    exit_message = (
                        "AI exit hold/close model trained from scored source frame."
                        if ai_exit_model.is_trained
                        else "Skipped AI exit training due to insufficient samples."
                    )
                    components.append(
                        ComponentTrainingResult(
                            component="ai_exit_layer",
                            status=exit_status,
                            message=exit_message,
                            artifact_path=str(ai_exit_model.model_path.resolve()),
                            sample_count=int(len(prepared_scored_frame)),
                            feature_count=int(len(exit_feature_columns)),
                            metrics={
                                "candidate_features": list(exit_feature_columns),
                                "neutral_filled_features": list(
                                    dict.fromkeys(auxiliary_filled_columns + filled_exit_columns)
                                ),
                            },
                        )
                    )
                    self._emit_stage(
                        progress_callback,
                        stage_key="ai_exit_layer",
                        title="AI Exit",
                        status="done" if exit_status != "error" else "error",
                        percent=96,
                        message=exit_message,
                        detail=f"artifact={ai_exit_model.model_path.name}",
                        component="ai_exit_layer",
                    )
                except InterruptedError:
                    raise
                except Exception as exc:
                    components.append(
                        ComponentTrainingResult(
                            component="ai_exit_layer",
                            status="error",
                            message=f"AI exit training failed: {exc}",
                            artifact_path=str(ai_exit_model.model_path.resolve()),
                            sample_count=int(len(prepared_scored_frame)),
                            feature_count=int(len(inference_meta_model.feature_columns)),
                        )
                    )
                    self._emit_stage(
                        progress_callback,
                        stage_key="ai_exit_layer",
                        title="AI Exit",
                        status="error",
                        percent=96,
                        message=f"AI exit training failed: {exc}",
                        detail="Check component error details",
                        component="ai_exit_layer",
                    )
            market_intelligence = getattr(inference_signal_engine, "market_intelligence", None)
            unsupervised_regime_service = (
                getattr(market_intelligence, "unsupervised_regime_service", None)
                if market_intelligence is not None
                else None
            )
            if (
                bool(getattr(layer_toggles, "enable_unsupervised_regime_service", False))
                and unsupervised_regime_service is not None
            ):
                self._emit_stage(
                    progress_callback,
                    stage_key="unsupervised_regime_service",
                    title="Unsupervised Regime",
                    status="running",
                    percent=96.2,
                    message="Training unsupervised regime detector",
                    detail=f"samples={len(prepared_scored_frame)}",
                    component="unsupervised_regime_service",
                )
                try:
                    unsupervised_regime_service.fit(prepared_scored_frame)
                    regime_status = (
                        "trained" if unsupervised_regime_service.is_trained else "skipped_insufficient_samples"
                    )
                    regime_message = (
                        "Unsupervised regime service trained from scored source frame."
                        if unsupervised_regime_service.is_trained
                        else "Skipped unsupervised regime training due to insufficient samples."
                    )
                    components.append(
                        ComponentTrainingResult(
                            component="unsupervised_regime_service",
                            status=regime_status,
                            message=regime_message,
                            artifact_path=str(unsupervised_regime_service.model_path.resolve()),
                            sample_count=int(len(prepared_scored_frame)),
                            feature_count=int(
                                len(list((unsupervised_regime_service._bundle or {}).get("feature_columns", [])))
                            ),
                        )
                    )
                    self._emit_stage(
                        progress_callback,
                        stage_key="unsupervised_regime_service",
                        title="Unsupervised Regime",
                        status="done" if regime_status != "error" else "error",
                        percent=96.8,
                        message=regime_message,
                        detail=f"artifact={unsupervised_regime_service.model_path.name}",
                        component="unsupervised_regime_service",
                    )
                except InterruptedError:
                    raise
                except Exception as exc:
                    components.append(
                        ComponentTrainingResult(
                            component="unsupervised_regime_service",
                            status="error",
                            message=f"Unsupervised regime training failed: {exc}",
                            artifact_path=str(unsupervised_regime_service.model_path.resolve()),
                            sample_count=int(len(prepared_scored_frame)),
                            feature_count=0,
                        )
                    )
                    self._emit_stage(
                        progress_callback,
                        stage_key="unsupervised_regime_service",
                        title="Unsupervised Regime",
                        status="error",
                        percent=96.8,
                        message=f"Unsupervised regime training failed: {exc}",
                        detail="Check component error details",
                        component="unsupervised_regime_service",
                    )

            rl_risk_service = (
                getattr(market_intelligence, "rl_risk_service", None) if market_intelligence is not None else None
            )
            if bool(getattr(layer_toggles, "enable_rl_risk_service", False)) and rl_risk_service is not None:
                rl_policy_path = Path(rl_risk_service.policy_layer.model_path)
                rl_policy_zip_path = rl_policy_path.with_suffix(".zip")
                self._emit_stage(
                    progress_callback,
                    stage_key="rl_risk_service",
                    title="RL Risk Service",
                    status="running",
                    percent=97.0,
                    message="Training PPO-style risk/execution service",
                    detail=f"samples={len(prepared_scored_frame)}",
                    component="rl_risk_service",
                )
                try:
                    rl_feature_columns = list(inference_meta_model.feature_columns)
                    filled_rl_columns = self._ensure_numeric_feature_columns(
                        prepared_scored_frame,
                        rl_feature_columns,
                        default=0.0,
                    )
                    rl_risk_service.fit(prepared_scored_frame, rl_feature_columns)
                    rl_artifact_path = rl_policy_path
                    if not rl_artifact_path.exists() and rl_policy_zip_path.exists():
                        rl_artifact_path = rl_policy_zip_path
                    rl_status = "trained" if rl_risk_service.is_trained else "skipped_insufficient_samples"
                    rl_message = (
                        "RL risk/execution service trained from scored source frame."
                        if rl_risk_service.is_trained
                        else "Skipped RL risk/execution training due to insufficient samples."
                    )
                    components.append(
                        ComponentTrainingResult(
                            component="rl_risk_service",
                            status=rl_status,
                            message=rl_message,
                            artifact_path=str(rl_artifact_path.resolve()),
                            sample_count=int(len(prepared_scored_frame)),
                            feature_count=int(len(rl_feature_columns)),
                            metrics={
                                "neutral_filled_features": list(
                                    dict.fromkeys(auxiliary_filled_columns + filled_rl_columns)
                                ),
                            },
                        )
                    )
                    self._emit_stage(
                        progress_callback,
                        stage_key="rl_risk_service",
                        title="RL Risk Service",
                        status="done" if rl_status != "error" else "error",
                        percent=97.6,
                        message=rl_message,
                        detail=f"artifact={rl_artifact_path.name}",
                        component="rl_risk_service",
                    )
                except InterruptedError:
                    raise
                except Exception as exc:
                    rl_artifact_path = rl_policy_path
                    if not rl_artifact_path.exists() and rl_policy_zip_path.exists():
                        rl_artifact_path = rl_policy_zip_path
                    components.append(
                        ComponentTrainingResult(
                            component="rl_risk_service",
                            status="error",
                            message=f"RL risk/execution training failed: {exc}",
                            artifact_path=str(rl_artifact_path.resolve()),
                            sample_count=int(len(prepared_scored_frame)),
                            feature_count=int(len(inference_meta_model.feature_columns)),
                        )
                    )
                    self._emit_stage(
                        progress_callback,
                        stage_key="rl_risk_service",
                        title="RL Risk Service",
                        status="error",
                        percent=97.6,
                        message=f"RL risk/execution training failed: {exc}",
                        detail="Check component error details",
                        component="rl_risk_service",
                    )
        except InterruptedError:
            raise
        except StopIteration as exc:
            if str(exc) != "__skip_auxiliary_ai_layers__":
                raise
        except Exception as exc:
            components.append(
                ComponentTrainingResult(
                    component="auxiliary_ai_layers",
                    status="error",
                    message=f"Auxiliary AI layer training failed: {exc}",
                )
            )
            self._emit_stage(
                progress_callback,
                stage_key="auxiliary_ai_layers",
                title="Auxiliary AI Layers",
                status="error",
                percent=96,
                message=f"Auxiliary AI layer training failed: {exc}",
                detail="Check component error details",
                component="auxiliary_ai_layers",
            )

        # Optional sidecars (wsl_mamba2_sidecar / linux_mamba3_sidecar) failing should
        # not block promotion when the core stack is trained.  Split the component list
        # so that only core-component errors escalate to trained_with_warnings/error.
        _optional_sidecars = {"wsl_mamba2_sidecar", "linux_mamba3_sidecar"}
        core_statuses = [component.status for component in components if component.component not in _optional_sidecars]
        sidecar_statuses = [component.status for component in components if component.component in _optional_sidecars]
        if "error" in core_statuses and any(status in {"trained", "fallback"} for status in core_statuses):
            overall_status = "trained_with_warnings"
            overall_message = "Multi-model training completed with warnings. Check component statuses."
        elif "error" in core_statuses:
            overall_status = "error"
            overall_message = "Multi-model training failed. Check component statuses."
        elif "fallback" in core_statuses:
            overall_status = "trained_with_fallback"
            overall_message = "Multi-model training completed with CPU fallback for at least one deep component."
        elif any(status == "trained" for status in core_statuses):
            if "error" in sidecar_statuses or "quality_failed" in sidecar_statuses:
                overall_status = "trained"
                overall_message = (
                    "Multi-model training orchestrator completed (one or more optional sidecars failed; check reports)."
                )
            else:
                overall_status = "trained"
                overall_message = "Multi-model training orchestrator completed."
        else:
            overall_status = "skipped"
            overall_message = "No model components reached trained state."
        finished_at = datetime.now()
        duration_seconds = max(0.0, (finished_at - started_at).total_seconds())
        report_payload = {
            "status": overall_status,
            "source_manifest_path": str(Path(source_manifest_path).resolve()),
            "training_manifest_path": str(Path(training_manifest_path).resolve()),
            "started_at": started_at.isoformat(timespec="seconds"),
            "finished_at": finished_at.isoformat(timespec="seconds"),
            "duration_seconds": round(duration_seconds, 3),
            "components": [asdict(component) for component in components],
        }
        report_path = self.report_root / f"multi_model_train_report_{Path(training_manifest_path).stem}.json"
        report_path.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")
        self._emit_stage(
            progress_callback,
            stage_key="final_report",
            title="Finalize",
            status="done" if overall_status != "error" else "error",
            percent=98,
            message="Writing multi-model training report",
            detail=str(report_path.resolve()),
            component="final_report",
        )
        return MultiModelOrchestratorResult(
            status=overall_status,
            message=overall_message,
            source_manifest_path=str(Path(source_manifest_path).resolve()),
            training_manifest_path=str(Path(training_manifest_path).resolve()),
            report_path=str(report_path.resolve()),
            components=components,
        )
