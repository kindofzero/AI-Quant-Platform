from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TYPE_CHECKING
import pandas as pd
if TYPE_CHECKING:  # type-only; real import is lazy for faster cold start
    from catboost import CatBoostClassifier
from datasets.builders.dataset_manifest import DatasetManifestStore
from datasets.splits.purged_walk_forward import PurgedWalkForwardSplitter
from ml_model import CatBoostMetaModel
from resource_profiles import catboost_thread_count
from signal_engine import SignalEngine


@dataclass(slots=True)
class ManifestTrainingResult:
    status: str
    message: str
    model_path: str
    manifest_path: str
    split_manifest_path: str
    training_report_path: str
    sample_count: int
    feature_count: int
    metrics: dict[str, Any]


class ManifestAwareTrainingPipeline:
    def __init__(
        self,
        project_root: Path,
        manifest_store: DatasetManifestStore,
        splitter: PurgedWalkForwardSplitter,
    ) -> None:
        self.project_root = Path(project_root)
        self.manifest_store = manifest_store
        self.splitter = splitter
        self.pipeline_root = self.project_root / "training" / "pipelines"
        self.report_root = self.project_root / "research" / "reports"
        self.pipeline_root.mkdir(parents=True, exist_ok=True)
        self.report_root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _fresh_catboost_model(*, iterations: int = 250, random_seed: int = 42) -> CatBoostClassifier:
        from catboost import CatBoostClassifier  # lazy: avoids ~2.9s import at startup
        return CatBoostClassifier(
            loss_function="Logloss",
            eval_metric="AUC",
            iterations=iterations,
            depth=6,
            learning_rate=0.05,
            random_seed=random_seed,
            thread_count=catboost_thread_count("training"),
            verbose=False,
        )

    def _walk_forward_metrics(
        self,
        *,
        meta_model: CatBoostMetaModel,
        features: pd.DataFrame,
        labels: pd.Series,
        weights: pd.Series,
    ) -> list[dict[str, float]]:
        metrics: list[dict[str, float]] = []
        splits = self.splitter.split(features.index)
        for split_id, (train_idx, test_idx) in enumerate(splits, start=1):
            x_train = features.iloc[train_idx]
            y_train = labels.iloc[train_idx]
            x_test = features.iloc[test_idx]
            y_test = labels.iloc[test_idx]
            weight_train = weights.iloc[train_idx]
            if y_train.nunique() < 2 or y_test.empty:
                continue
            from catboost import CatBoostClassifier  # lazy import
            fold_model = CatBoostClassifier(
                loss_function="Logloss",
                eval_metric="AUC",
                iterations=200,
                depth=6,
                learning_rate=0.05,
                random_seed=42 + split_id,
                thread_count=catboost_thread_count("training"),
                verbose=False,
            )
            fold_model.fit(x_train, y_train, sample_weight=weight_train)
            preds = fold_model.predict_proba(x_test)[:, 1]
            predicted_class = (preds >= meta_model.probability_threshold).astype(int)
            accuracy = float((predicted_class == y_test.to_numpy()).mean())
            metrics.append(
                {
                    "split": float(split_id),
                    "accuracy": accuracy,
                    "samples": float(len(test_idx)),
                }
            )
        return metrics

    def load_training_dataset_from_manifest(
        self,
        *,
        manifest,
        meta_model: CatBoostMetaModel,
        signal_engine: SignalEngine,
    ) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
        feature_parquet = manifest.artifacts.get("features_parquet")
        labels_parquet = manifest.artifacts.get("labels_parquet")
        weights_parquet = manifest.artifacts.get("weights_parquet")
        if feature_parquet and labels_parquet and weights_parquet:
            features = pd.read_parquet(feature_parquet)
            labels = pd.read_parquet(labels_parquet)
            weights = pd.read_parquet(weights_parquet)
            for frame in (features, labels, weights):
                if "time" not in frame.columns:
                    raise ValueError("Training dataset parquet must contain 'time' column")
                frame["time"] = pd.to_datetime(frame["time"], utc=True)
            features = features.set_index("time").sort_index()
            labels = labels.set_index("time").sort_index()
            weights = weights.set_index("time").sort_index()
            common_index = features.index.intersection(labels.index).intersection(weights.index)
            return (
                features.loc[common_index],
                labels.loc[common_index, "meta_label"].astype(int),
                weights.loc[common_index, "sample_weight"].astype(float),
            )

        processed_parquet = manifest.artifacts.get("processed_parquet")
        if not processed_parquet:
            raise ValueError("Manifest does not contain processed_parquet artifact")
        frame = pd.read_parquet(processed_parquet)
        if "time" not in frame.columns:
            raise ValueError("Processed dataset parquet must contain 'time' column")
        frame["time"] = pd.to_datetime(frame["time"], utc=True)
        frame = frame.set_index("time").sort_index()
        prepared = signal_engine.prepare_market_data(frame)
        return meta_model.build_dataset(prepared)

    def train_catboost_from_manifest(
        self,
        *,
        manifest_path: str | Path,
        meta_model: CatBoostMetaModel,
        signal_engine: SignalEngine,
    ) -> ManifestTrainingResult:
        manifest = self.manifest_store.load(manifest_path)
        features, labels, weights = self.load_training_dataset_from_manifest(
            manifest=manifest,
            meta_model=meta_model,
            signal_engine=signal_engine,
        )

        split_manifest = self.splitter.build_manifest(
            index=features.index,
            source_manifest_path=str(Path(manifest_path).resolve()),
        )
        split_manifest_path = self.splitter.save_manifest(split_manifest, self.project_root / "datasets" / "splits")

        base_report = {
            "source_manifest_path": str(Path(manifest_path).resolve()),
            "processed_parquet": manifest.artifacts.get("processed_parquet", ""),
            "features_parquet": manifest.artifacts.get("features_parquet", ""),
            "labels_parquet": manifest.artifacts.get("labels_parquet", ""),
            "weights_parquet": manifest.artifacts.get("weights_parquet", ""),
            "model_path": str(meta_model.model_path.resolve()),
            "sample_count": int(len(features)),
            "feature_count": int(len(meta_model.feature_columns)),
            "feature_columns": list(meta_model.feature_columns),
            "split_manifest_path": str(split_manifest_path.resolve()),
        }
        report_path = self.report_root / f"catboost_train_report_{Path(manifest_path).stem}.json"

        if features.empty or labels.empty:
            report_payload = {
                **base_report,
                "status": "skipped_insufficient_samples",
                "message": "Training dataset is empty after feature and label preparation.",
                "label_distribution": {},
                "weight_summary": {"min": 0.0, "mean": 0.0, "max": 0.0},
                "walk_forward_metrics": [],
            }
            report_path.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")
            return ManifestTrainingResult(
                status=report_payload["status"],
                message=report_payload["message"],
                model_path=str(meta_model.model_path.resolve()),
                manifest_path=str(Path(manifest_path).resolve()),
                split_manifest_path=str(split_manifest_path.resolve()),
                training_report_path=str(report_path.resolve()),
                sample_count=0,
                feature_count=int(len(meta_model.feature_columns)),
                metrics={"walk_forward_metrics": [], "label_distribution": {}},
            )

        walk_forward_metrics = self._walk_forward_metrics(
            meta_model=meta_model,
            features=features,
            labels=labels,
            weights=weights,
        )
        meta_model.model = self._fresh_catboost_model(iterations=250, random_seed=42)
        meta_model.model.fit(features, labels, sample_weight=weights)
        meta_model.save()
        meta_model._is_trained = True

        report_payload = {
            **base_report,
            "status": "trained",
            "message": "Training completed successfully.",
            "label_distribution": {str(key): int(value) for key, value in labels.value_counts().sort_index().to_dict().items()},
            "weight_summary": {
                "min": float(weights.min()) if not weights.empty else 0.0,
                "mean": float(weights.mean()) if not weights.empty else 0.0,
                "max": float(weights.max()) if not weights.empty else 0.0,
            },
            "walk_forward_metrics": walk_forward_metrics,
        }
        report_path.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")

        return ManifestTrainingResult(
            status=report_payload["status"],
            message=report_payload["message"],
            model_path=str(meta_model.model_path.resolve()),
            manifest_path=str(Path(manifest_path).resolve()),
            split_manifest_path=str(split_manifest_path.resolve()),
            training_report_path=str(report_path.resolve()),
            sample_count=int(len(features)),
            feature_count=int(len(meta_model.feature_columns)),
            metrics={
                "walk_forward_metrics": walk_forward_metrics,
                "label_distribution": report_payload["label_distribution"],
            },
        )
