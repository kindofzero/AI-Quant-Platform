from __future__ import annotations

import functools
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # type-only; real import is lazy for faster cold start
    from catboost import CatBoostClassifier
from joblib import Parallel, delayed

from config import FeatureSelectionConfig, GannResearchConfig, LayerToggleConfig
from features.feature_pipeline import LEGACY_FEATURE_COLUMNS, FeaturePipeline
from labeling.meta_labeling import MetaLabelingDatasetBuilder
from labeling.triple_barrier import TripleBarrierConfig, TripleBarrierLabeler
from resource_profiles import catboost_thread_count
from training.model_registry import FileModelRegistry, ModelRegistryEntry
from shap_feature_selector import SHAPConfig, SHAPFeatureSelector

FEATURE_COLUMNS = LEGACY_FEATURE_COLUMNS


@functools.lru_cache(maxsize=1)
def _detect_catboost_task_type() -> str:
    """Return ``"GPU"`` when CatBoost can see a CUDA device, else ``"CPU"``.

    Cached for the process: the probe is cheap but non-trivial and the answer
    cannot change mid-run. Any failure (CPU-only CatBoost build, missing driver,
    import error) falls back to ``"CPU"`` so training never hard-fails on GPU
    detection.
    """
    try:
        from catboost.utils import get_gpu_device_count

        if int(get_gpu_device_count()) > 0:
            return "GPU"
    except Exception:  # pragma: no cover - depends on local CUDA/runtime
        pass
    return "CPU"


@dataclass(slots=True)
class WalkForwardResult:
    probabilities: pd.Series
    metrics: list[dict[str, float]]


class CatBoostMetaModel:
    def __init__(
        self,
        model_path: str | Path,
        layer_toggles: LayerToggleConfig | None = None,
        feature_selection: FeatureSelectionConfig | None = None,
        gann_config: GannResearchConfig | None = None,
        model_registry: FileModelRegistry | None = None,
        probability_threshold: float = 0.57,
        holding_period: int = 16,
        profit_taking_multiple: float = 2.2,
        stop_loss_multiple: float = 1.4,
        walk_forward_splits: int = 5,
        embargo_bars: int = 12,
        calibrate_probabilities: bool = False,
        calibration_method: str = "isotonic",
    ) -> None:
        self.model_path = Path(model_path)
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        self.layer_toggles = layer_toggles or LayerToggleConfig()
        self.feature_selection = feature_selection or FeatureSelectionConfig()
        self.gann_config = gann_config or GannResearchConfig()
        self.model_registry = model_registry
        self.probability_threshold = probability_threshold
        self.holding_period = holding_period
        self.profit_taking_multiple = profit_taking_multiple
        self.stop_loss_multiple = stop_loss_multiple
        self.walk_forward_splits = walk_forward_splits
        self.embargo_bars = embargo_bars
        # Fit walk-forward folds concurrently (Roadmap 2.1). Each fold is an
        # independent CatBoost model seeded by ``42 + split_id``; results are
        # assembled on the main thread in split order, so output is identical to
        # the sequential path regardless of execution order. Set False to force
        # the original sequential path (used to verify the speed-up is lossless).
        self.walk_forward_parallel = True
        # Probability calibration (Roadmap 3.1). The calibrator is fit on the
        # out-of-fold walk-forward predictions and applied to live inference so
        # ``catboost_probability`` reflects true frequencies. Persisted next to the
        # model as a ``.calib.pkl`` sidecar. Default off → no behaviour change.
        self.calibrate_probabilities = bool(calibrate_probabilities)
        self.calibration_method = (calibration_method or "isotonic").strip().lower()
        self._calibrator_path = self.model_path.with_suffix(".calib.pkl")
        self._probability_calibrator: tuple[str, object] | None = None
        self.triple_barrier_labeler = TripleBarrierLabeler(
            TripleBarrierConfig(
                holding_period=holding_period,
                profit_taking_multiple=profit_taking_multiple,
                stop_loss_multiple=stop_loss_multiple,
            )
        )
        self.meta_dataset_builder = MetaLabelingDatasetBuilder(FEATURE_COLUMNS)
        self.feature_pipeline = FeaturePipeline(self.layer_toggles, self.feature_selection, self.gann_config)
        # Placeholder/inference container: kept on CPU so inference-only models
        # loaded from disk never bind the GPU. fit() builds the GPU model.
        self.model = self._new_model(thread_count=catboost_thread_count("gui"), task_type="CPU")
        self.logger = logging.getLogger(self.__class__.__name__)
        self._is_trained = False
        self._model_feature_columns: list[str] = []
        self._reported_missing_inference_features: set[str] = set()
        self.strict_inference_features = False
        if self.model_path.exists():
            self.load()

    @staticmethod
    def _new_model(
        *,
        thread_count: int,
        task_type: str | None = None,
        iterations: int = 250,
        early_stopping_rounds: int | None = 50,
        random_seed: int = 42,
    ) -> CatBoostClassifier:
        """Build a CatBoost meta-model.

        ``task_type=None`` auto-selects ``"GPU"`` when a CUDA device is visible
        (cached probe) and ``"CPU"`` otherwise. Callers that must stay on CPU
        (parallel walk-forward folds, which would otherwise contend for the single
        GPU) pass ``"CPU"`` explicitly. ``early_stopping_rounds`` only takes effect
        when an ``eval_set`` is supplied to ``fit`` -- it is a harmless no-op for
        the full-data refit, which passes ``None``.
        """
        resolved_task_type = (task_type or _detect_catboost_task_type()).upper()
        params: dict[str, object] = dict(
            loss_function="Logloss",
            eval_metric="AUC",
            iterations=int(iterations),
            depth=6,
            learning_rate=0.05,
            random_seed=int(random_seed),
            thread_count=thread_count,
            verbose=False,
        )
        if early_stopping_rounds:
            params["early_stopping_rounds"] = int(early_stopping_rounds)
        if resolved_task_type == "GPU":
            params["task_type"] = "GPU"
            params["devices"] = "0"
        from catboost import CatBoostClassifier  # lazy: avoids ~2.9s import at startup

        return CatBoostClassifier(**params)
    @staticmethod
    def _chronological_holdout(
        x: pd.DataFrame,
        y: pd.Series,
        weights: pd.Series | None,
        *,
        val_fraction: float = 0.15,
        min_rows: int = 120,
    ) -> tuple[pd.DataFrame, pd.Series, pd.Series | None, pd.DataFrame, pd.Series] | None:
        """Carve a *chronological* tail validation split for early stopping.

        Rows are already time-ordered, so the last ``val_fraction`` of them are
        strictly later than the training rows -- using that tail as the
        early-stopping eval set is leakage-free (unlike a random split). Returns
        ``None`` when there are too few rows or either side would be single-class,
        in which case the caller fits on everything with no early stopping.
        """
        n = len(x)
        if n < min_rows:
            return None
        split = int(n * (1.0 - val_fraction))
        if split < 60 or n - split < 20:
            return None
        x_tr, x_val = x.iloc[:split], x.iloc[split:]
        y_tr, y_val = y.iloc[:split], y.iloc[split:]
        if y_tr.nunique() < 2 or y_val.nunique() < 2:
            return None
        w_tr = weights.iloc[:split] if weights is not None else None
        return x_tr, y_tr, w_tr, x_val, y_val

    @property
    def feature_columns(self) -> list[str]:
        if self.layer_toggles.enable_feature_pipeline:
            return self.feature_pipeline.active_feature_columns
        return FEATURE_COLUMNS

    @property
    def is_trained(self) -> bool:
        return self._is_trained

    def load(self) -> None:
        self.model.load_model(str(self.model_path))
        self._model_feature_columns = self._extract_model_feature_columns()
        self._is_trained = True
        self._load_calibrator()

    def save(self) -> None:
        self._model_feature_columns = self._extract_model_feature_columns() or self._model_feature_columns
        self.model.save_model(str(self.model_path))
        self._save_calibrator()

    # ------------------------------------------------------------------
    # Probability calibration (Roadmap 3.1)
    # ------------------------------------------------------------------
    def _build_calibrator(
        self, probs: np.ndarray, labels: np.ndarray
    ) -> tuple[str, object] | None:
        """Fit an isotonic/Platt map from raw probabilities to outcome frequency.

        Returns ``(method, fitted_model)`` or ``None`` when there is not enough
        signal to calibrate (too few samples or a single class). Isotonic is the
        default — non-parametric and monotone, so it never reorders the model's
        ranking, only rescales it.
        """
        probs = np.asarray(probs, dtype=float)
        labels = np.asarray(labels, dtype=int)
        if probs.size < 50 or np.unique(labels).size < 2:
            return None
        if self.calibration_method == "platt":
            from sklearn.linear_model import LogisticRegression

            model = LogisticRegression(max_iter=1000)
            model.fit(probs.reshape(-1, 1), labels)
            return ("platt", model)
        from sklearn.isotonic import IsotonicRegression

        model = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
        model.fit(probs, labels)
        return ("isotonic", model)

    @staticmethod
    def _transform_with_calibrator(
        calibrator: tuple[str, object], probs: np.ndarray
    ) -> np.ndarray:
        method, model = calibrator
        values = np.asarray(probs, dtype=float)
        if method == "platt":
            out = model.predict_proba(values.reshape(-1, 1))[:, 1]
        else:
            out = model.predict(values)
        return np.clip(out, 0.0, 1.0)

    def _apply_probability_calibrator(self, probs: np.ndarray) -> np.ndarray:
        if not self.calibrate_probabilities or self._probability_calibrator is None:
            return np.asarray(probs, dtype=float)
        return self._transform_with_calibrator(self._probability_calibrator, probs)

    def _save_calibrator(self) -> None:
        if self._probability_calibrator is None:
            # Remove a stale sidecar so a disabled/!fitted model never loads an old map.
            if self._calibrator_path.exists():
                self._calibrator_path.unlink()
            return
        joblib.dump(self._probability_calibrator, self._calibrator_path)

    def _load_calibrator(self) -> None:
        if not self.calibrate_probabilities or not self._calibrator_path.exists():
            self._probability_calibrator = None
            return
        try:
            self._probability_calibrator = joblib.load(self._calibrator_path)
        except Exception as exc:  # pragma: no cover - corrupt/incompatible sidecar
            self.logger.warning("Failed to load probability calibrator: %s", exc)
            self._probability_calibrator = None

    @property
    def model_feature_columns(self) -> list[str]:
        return list(self._model_feature_columns or self.feature_columns)

    def _extract_model_feature_columns(self) -> list[str]:
        names = getattr(self.model, "feature_names_", None) or []
        return [str(name) for name in names if str(name)]

    def _align_inference_features(self, frame: pd.DataFrame) -> pd.DataFrame:
        required_columns = self.model_feature_columns
        missing_columns = [column for column in required_columns if column not in frame.columns]
        if missing_columns:
            preview = ", ".join(missing_columns[:8])
            if len(missing_columns) > 8:
                preview = f"{preview}, ..."
            if bool(getattr(self, "strict_inference_features", False)):
                raise ValueError(
                    f"Missing CatBoost inference features for {self.model_path.name}: "
                    f"{len(missing_columns)} missing ({preview})"
                )
            warning_key = f"{self.model_path}:{','.join(missing_columns)}"
            if warning_key not in self._reported_missing_inference_features:
                self._reported_missing_inference_features.add(warning_key)
                self.logger.warning(
                    "Filled %s missing CatBoost inference features with neutral 0.0 for %s: %s",
                    len(missing_columns),
                    self.model_path.name,
                    preview,
                )
        aligned = frame.reindex(columns=required_columns, fill_value=0.0)
        aligned = aligned.apply(pd.to_numeric, errors="coerce")
        return aligned.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    def fractional_differentiate(
        self,
        series: pd.Series,
        d: float = 0.4,
        threshold: float = 1e-4,
    ) -> pd.Series:
        # Fracdiff weights follow the recurrence w_0 = 1, w_k = w_{k-1}*(k-1-d)/k,
        # which is a cumulative product -- computed here with np.cumprod instead of
        # a Python loop. The threshold cut is preserved exactly: the original loop
        # stopped at the first |w_k| < threshold *without* keeping that weight, so
        # we slice up to (not including) the first sub-threshold index.
        max_k = min(len(series), 500)
        if max_k <= 1:
            weights = np.array([1.0], dtype=float)
        else:
            k = np.arange(1, max_k, dtype=float)
            full = np.concatenate(([1.0], np.cumprod((k - 1.0 - d) / k)))
            below = np.abs(full) < threshold
            cut = int(np.argmax(below)) if below.any() else full.size
            weights = full[:cut] if cut > 0 else full
        weights = weights[::-1]
        width = len(weights)
        values = series.astype(float).ffill()
        output = pd.Series(index=series.index, dtype=float)
        if width == 0 or len(values) < width:
            return output
        value_array = values.to_numpy(dtype=float)
        # np.correlate matches the previous rolling dot product but runs in
        # optimized native code instead of a Python loop.
        output.iloc[width - 1 :] = np.correlate(value_array, weights, mode="valid")
        return output

    def add_meta_features(self, df: pd.DataFrame) -> pd.DataFrame:
        frame = df.copy()
        frame["fracdiff_close"] = self.fractional_differentiate(frame["close"])
        regime_map = {
            "neutral": 0,
            "trend": 1,
            "mean_reversion": -1,
            "high_volatility": 2,
        }
        frame["regime_code"] = frame["market_regime"].map(regime_map).fillna(0)
        return frame

    def _ensure_primary_signal(self, frame: pd.DataFrame) -> pd.DataFrame:
        if "primary_signal" in frame.columns:
            return frame
        frame = frame.copy()
        if "signal_strength" in frame.columns:
            signal = pd.to_numeric(frame["signal_strength"], errors="coerce").fillna(0.0)
            frame["primary_signal"] = signal.apply(lambda value: 1 if value > 0 else (-1 if value < 0 else 0)).astype(int)
        elif "close" in frame.columns:
            close = pd.to_numeric(frame["close"], errors="coerce")
            direction = close.pct_change().fillna(0.0)
            frame["primary_signal"] = direction.apply(lambda value: 1 if value > 0 else (-1 if value < 0 else 0)).astype(int)
        else:
            frame["primary_signal"] = 1
        return frame

    def triple_barrier_labeling(self, df: pd.DataFrame) -> pd.DataFrame:
        frame = self._ensure_primary_signal(df)
        if self.layer_toggles.enable_triple_barrier_labeling:
            return self.triple_barrier_labeler.apply(frame)
        return self.triple_barrier_labeler.apply(frame)

    def sample_weights(self, df: pd.DataFrame) -> pd.Series:
        if self.layer_toggles.enable_sample_weighting:
            return self.meta_dataset_builder.sample_weights(df)
        volatility_rank = df["volatility_20"].rank(pct=True).fillna(0.5)
        signal_weight = df["signal_strength"].abs().fillna(0.0)
        return 1.0 + volatility_rank + signal_weight

    def _reconcile_feature_columns(self, frame):
        """Return the feature contract restricted to columns present in ``frame``.

        ``self.feature_columns`` is a contract (``feature_pipeline.active_feature_columns``)
        that may list columns whose builder group is disabled in the current run
        (e.g. ``money_flow_stack`` -> ``mfi_14``/``obv``/``obv_roc_10``/``cci_20``).
        Selecting them via ``df[cols]`` / ``dropna(subset=cols)`` raises a bare
        ``KeyError`` that aborts the entire model-stack training. Drop such stale
        columns so training proceeds on the columns that actually exist; the active
        feature frame is the single source of truth.
        """
        columns = list(self.feature_columns or [])
        if not columns:
            return columns
        present = [c for c in columns if c in frame.columns]
        if len(present) != len(columns):
            missing = [c for c in columns if c not in frame.columns]
            self.logger.warning(
                "Feature-contract drift: dropping %d stale column(s) absent from the "
                "active feature frame so training can proceed: %s",
                len(missing), missing,
            )
        return present

    def build_dataset(self, df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
        frame = self.add_meta_features(df)
        frame = self.triple_barrier_labeling(frame)
        _feature_columns = self._reconcile_feature_columns(frame)
        self.meta_dataset_builder.feature_columns = _feature_columns
        if self.layer_toggles.enable_meta_labeling:
            artifacts = self.meta_dataset_builder.build(frame)
            return artifacts.features, artifacts.labels, artifacts.weights
        signal_rows = frame["primary_signal"] != 0
        dataset = frame.loc[signal_rows].copy()
        dataset = dataset.dropna(subset=_feature_columns + ["meta_label"])
        if dataset.empty:
            return dataset, pd.Series(dtype=float), pd.Series(dtype=float)
        weights = self.sample_weights(dataset)
        return dataset[_feature_columns], dataset["meta_label"].astype(int), weights

    def _prepare_labeled_dataset(
        self, df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
        """Return ``(features, labels, weight_source)`` for a fully labeled dataset.

        ``weight_source`` keeps every column (e.g. ``volatility_20``,
        ``signal_strength``) so that walk-forward sample weights can be recomputed
        **per fold** from training rows only. Computing the volatility rank on the
        whole series and slicing it per fold (the previous behaviour) leaked the
        global distribution — including future test rows — into each training fold.

        Filtering matches :meth:`build_dataset` exactly so features/labels are
        identical; only the timing of the weight computation changes.
        """
        frame = self.add_meta_features(df)
        frame = self.triple_barrier_labeling(frame)
        _feature_columns = self._reconcile_feature_columns(frame)
        self.meta_dataset_builder.feature_columns = _feature_columns
        if "primary_signal" not in frame.columns:
            if "signal_strength" in frame.columns:
                signal = pd.to_numeric(frame["signal_strength"], errors="coerce").fillna(0.0)
                frame["primary_signal"] = signal.apply(lambda value: 1 if value > 0 else (-1 if value < 0 else 0)).astype(int)
            elif "close" in frame.columns:
                close = pd.to_numeric(frame["close"], errors="coerce")
                direction = close.pct_change().fillna(0.0)
                frame["primary_signal"] = direction.apply(lambda value: 1 if value > 0 else (-1 if value < 0 else 0)).astype(int)
            else:
                frame["primary_signal"] = 1
        signal_rows = frame["primary_signal"] != 0
        dataset = frame.loc[signal_rows].copy()
        dataset = dataset.dropna(subset=_feature_columns + ["meta_label"])
        if dataset.empty:
            return (
                pd.DataFrame(columns=_feature_columns),
                pd.Series(dtype=int),
                dataset,
            )
        return dataset[_feature_columns], dataset["meta_label"].astype(int), dataset

    def purged_walk_forward_splits(self, sample_count: int) -> list[tuple[np.ndarray, np.ndarray]]:
        min_train = max(80, sample_count // 3)
        usable = sample_count - min_train
        if usable <= self.walk_forward_splits:
            return []
        test_size = max(20, usable // self.walk_forward_splits)
        splits: list[tuple[np.ndarray, np.ndarray]] = []

        # Embargo must cover the label horizon: a training sample's triple-barrier
        # label looks forward up to ``holding_period`` bars, so any training row
        # within ``holding_period`` of the test window would peek into it (C6 fix).
        effective_embargo = max(int(self.embargo_bars), int(self.holding_period))
        for split_idx in range(self.walk_forward_splits):
            test_start = min_train + split_idx * test_size
            test_end = min(sample_count, test_start + test_size)
            train_end = max(0, test_start - effective_embargo)
            if test_end - test_start < 20 or train_end < 60:
                continue
            train_idx = np.arange(0, train_end)
            test_idx = np.arange(test_start, test_end)
            splits.append((train_idx, test_idx))
        return splits

    @staticmethod
    def _walk_forward_n_jobs(n_splits: int, total_threads: int, parallel: bool) -> int:
        """Number of folds to fit concurrently.

        Caps workers at the split count (no point exceeding it) and at the CPU
        budget, leaving one core for the OS/data loaders. The per-fold CatBoost
        ``thread_count`` is then ``total_threads // n_jobs`` so the aggregate
        thread pressure stays within the original backtest budget — many small
        folds beat a few large ones because CatBoost scales sub-linearly with
        threads, which is where the wall-clock win comes from.
        """
        if not parallel or n_splits <= 1:
            return 1
        cpus = max(2, int(os.cpu_count() or 2))
        return max(1, min(n_splits, total_threads, cpus - 1))

    def _fit_walk_forward_split(
        self,
        split_id: int,
        train_idx: np.ndarray,
        test_idx: np.ndarray,
        x: pd.DataFrame,
        y: pd.Series,
        weight_source: pd.DataFrame,
        fold_thread_count: int,
    ) -> tuple[np.ndarray, np.ndarray, dict[str, float]] | None:
        """Fit one walk-forward fold and return ``(test_idx, preds, metric)``.

        Pure with respect to ``self`` (only reads config + the immutable
        ``sample_weights`` helper) and operates on read-only ``.iloc`` slices, so
        it is safe to call from joblib worker threads. Returns ``None`` for folds
        skipped exactly as the sequential path did (degenerate train/test).
        """
        x_train = x.iloc[train_idx]
        y_train = y.iloc[train_idx]
        x_test = x.iloc[test_idx]
        y_test = y.iloc[test_idx]
        # Compute sample weights from the training fold only to avoid leaking
        # the global (incl. future test) distribution into the fold (C1 fix).
        weight_train = self.sample_weights(weight_source.iloc[train_idx])

        if y_train.nunique() < 2 or y_test.empty:
            return None

        # Folds stay on CPU: they are small and already run concurrently across
        # CPU cores (joblib threading), so routing them to the single GPU would add
        # transfer overhead and make parallel folds contend for one device.
        fold_model = self._new_model(
            thread_count=fold_thread_count,
            task_type="CPU",
            iterations=200,
            early_stopping_rounds=50,
            random_seed=42 + split_id,
        )
        # Early stopping on a leakage-free chronological tail of the *training*
        # fold (never the test window). Deterministic w.r.t. thread_count, so the
        # parallel path stays identical to the sequential one.
        holdout = self._chronological_holdout(x_train, y_train, weight_train)
        if holdout is not None:
            x_fit, y_fit, w_fit, x_val, y_val = holdout
            fold_model.fit(
                x_fit,
                y_fit,
                sample_weight=w_fit,
                eval_set=(x_val, y_val),
                use_best_model=True,
            )
        else:
            fold_model.fit(x_train, y_train, sample_weight=weight_train)
        preds = fold_model.predict_proba(x_test)[:, 1]
        predicted_class = (preds >= self.probability_threshold).astype(int)
        accuracy = float((predicted_class == y_test.to_numpy()).mean())
        metric = {
            "split": float(split_id),
            "accuracy": accuracy,
            "samples": float(len(test_idx)),
        }
        return test_idx, preds, metric

    def walk_forward_predict(
        self,
        df: pd.DataFrame,
        refit_final_model: bool = True,
    ) -> WalkForwardResult:
        x, y, weight_source = self._prepare_labeled_dataset(df)
        if x.empty or y.nunique() < 2:
            probabilities = pd.Series(0.5, index=df.index, dtype=float)
            return WalkForwardResult(probabilities=probabilities, metrics=[])

        dataset_index = x.index
        probabilities = pd.Series(np.nan, index=dataset_index, dtype=float)
        metrics: list[dict[str, float]] = []
        splits = self.purged_walk_forward_splits(len(x))

        total_threads = catboost_thread_count("backtest")
        n_jobs = self._walk_forward_n_jobs(len(splits), total_threads, self.walk_forward_parallel)
        fold_thread_count = max(1, total_threads // n_jobs)

        fold_args = [
            (split_id, train_idx, test_idx, x, y, weight_source, fold_thread_count)
            for split_id, (train_idx, test_idx) in enumerate(splits, start=1)
        ]
        if n_jobs == 1:
            # Sequential path: identical to the original loop (and used to verify
            # the parallel path is lossless).
            fold_results = [self._fit_walk_forward_split(*a) for a in fold_args]
        else:
            # backend="threading": CatBoost releases the GIL during fit, so threads
            # give real parallelism without pickling the shared frames. joblib
            # preserves input order, so metrics/assembly stay deterministic.
            fold_results = Parallel(n_jobs=n_jobs, backend="threading")(
                delayed(self._fit_walk_forward_split)(*a) for a in fold_args
            )

        # Assemble on the main thread in split order — no shared-state writes
        # happen inside the workers, so results match the sequential path exactly.
        # When calibration is enabled (Roadmap 3.1), each fold's probabilities are
        # rescaled by a map fit ONLY on strictly-earlier folds' out-of-fold pairs
        # (expanding window) — leakage-free, exactly like the walk-forward itself.
        # Fold 1 has no prior data, so it stays raw. The final calibrator (fit on
        # all OOF) is kept for live inference in ``predict_probabilities``.
        prior_probs: list[np.ndarray] = []
        prior_labels: list[np.ndarray] = []
        for item in fold_results:
            if item is None:
                continue
            fold_test_idx, preds, metric = item
            output_preds = preds
            if self.calibrate_probabilities and prior_probs:
                calibrator = self._build_calibrator(
                    np.concatenate(prior_probs), np.concatenate(prior_labels)
                )
                if calibrator is not None:
                    output_preds = self._transform_with_calibrator(calibrator, preds)
            probabilities.iloc[fold_test_idx] = output_preds
            metrics.append(metric)
            if self.calibrate_probabilities:
                prior_probs.append(np.asarray(preds, dtype=float))
                prior_labels.append(y.iloc[fold_test_idx].to_numpy())

        if self.calibrate_probabilities:
            # Final calibrator for live inference uses every out-of-fold pair.
            self._probability_calibrator = (
                self._build_calibrator(
                    np.concatenate(prior_probs), np.concatenate(prior_labels)
                )
                if prior_probs
                else None
            )

        if refit_final_model:
            self.fit(df)
        full_probabilities = pd.Series(0.5, index=df.index, dtype=float)
        full_probabilities.loc[dataset_index] = probabilities.fillna(0.5)
        return WalkForwardResult(probabilities=full_probabilities, metrics=metrics)

    def _fit_final_model(
        self, x: pd.DataFrame, y: pd.Series, weights: pd.Series
    ) -> CatBoostClassifier:
        """Fit the production meta-model on GPU (when available) with early stopping.

        Two-stage so early stopping never costs us the most recent data:

        1. **Probe** -- fit on the earlier rows with the chronological tail as an
           early-stopping eval set to discover the best iteration count.
        2. **Refit** a fresh model on *all* rows, capped at that iteration count
           (no eval set, so no data is held out of the shipped model).

        When there is too little data to hold out, fall back to a single full-data
        fit at the default iteration budget.
        """
        thread_count = catboost_thread_count("training")
        task_type = _detect_catboost_task_type()
        best_iterations = 250
        holdout = self._chronological_holdout(x, y, weights)
        if holdout is not None:
            x_fit, y_fit, w_fit, x_val, y_val = holdout
            probe = self._new_model(
                thread_count=thread_count,
                task_type=task_type,
                iterations=250,
                early_stopping_rounds=50,
            )
            probe.fit(
                x_fit, y_fit, sample_weight=w_fit, eval_set=(x_val, y_val), use_best_model=True
            )
            best = probe.get_best_iteration()
            if best is not None and int(best) > 0:
                best_iterations = int(best) + 1
        final = self._new_model(
            thread_count=thread_count,
            task_type=task_type,
            iterations=best_iterations,
            early_stopping_rounds=None,
        )
        final.fit(x, y, sample_weight=weights)
        return final

    def fit(self, df: pd.DataFrame) -> None:
        x, y, weights = self.build_dataset(df)
        if x.empty or y.nunique() < 2:
            self.logger.warning("Skipping CatBoost training: insufficient labeled samples")
            self._is_trained = False
            return
        self.model = self._fit_final_model(x, y, weights)
        selected_features = list(x.columns)
        if bool(getattr(self.feature_selection, "enabled", False)) and bool(getattr(self.feature_selection, "apply_to_catboost", True)):
            try:
                selector = SHAPFeatureSelector(
                    SHAPConfig(
                        top_k_features=int(getattr(self.feature_selection, "max_features", 50) or 50),
                        importance_threshold=float(getattr(self.feature_selection, "shap_importance_threshold", 0.0005) or 0.0005),
                        correlation_threshold=float(getattr(self.feature_selection, "correlation_threshold", 0.95) or 0.95),
                    )
                )
                selection = selector.select_features(self.model, x, y, list(x.columns))
                min_features = int(getattr(self.feature_selection, "min_features", 20) or 20)
                if len(selection.selected_features) >= min_features or not bool(getattr(self.feature_selection, "fallback_to_all_features_if_too_few", True)):
                    selected_features = list(selection.selected_features)
                    if 0 < len(selected_features) < len(x.columns):
                        self.model = self._fit_final_model(x.loc[:, selected_features], y, weights)
                    self.logger.info("SHAP feature selection kept %s/%s features", len(selected_features), len(x.columns))
                else:
                    self.logger.warning("SHAP feature selection kept only %s features; using all %s features", len(selection.selected_features), len(x.columns))
                if bool(getattr(self.feature_selection, "save_selected_features", True)):
                    selected_name = str(getattr(self.feature_selection, "selected_features_filename", "selected_features.json") or "selected_features.json")
                    out_path = self.model_path.with_name(selected_name)
                    payload = {
                        "selected_features": selected_features,
                        "removed_features": list(selection.removed_features),
                        "importance_scores": dict(selection.importance_scores),
                        "correlation_pairs": list(selection.correlation_pairs)[:200],
                        "source_model": str(self.model_path),
                    }
                    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            except Exception as exc:
                self.logger.warning("SHAP feature selection failed; using all features: %s", exc)
        self._model_feature_columns = selected_features
        self.save()
        self._is_trained = True
        self.logger.info("Trained CatBoost meta-model on %s samples with %s features", len(x), len(selected_features))
        if self.layer_toggles.enable_model_registry and self.model_registry is not None:
            self.model_registry.register(
                ModelRegistryEntry(
                    model_name="catboost_meta",
                    version=self.model_path.stem,
                    artifact_path=str(self.model_path.resolve()),
                    status="trained",
                    metrics={"samples": float(len(x))},
                    features_version="legacy_v1_modular" if self.layer_toggles.enable_feature_pipeline else "legacy_v1",
                )
            )

    def predict_probabilities(self, df: pd.DataFrame) -> pd.Series:
        frame = self.add_meta_features(df)
        result = pd.Series(0.5, index=frame.index, dtype=float)
        if not self._is_trained:
            return result
        feature_frame = self._align_inference_features(frame)
        dataset = feature_frame.loc[:, self.model_feature_columns]
        if dataset.empty:
            return result
        probs = self.model.predict_proba(dataset)[:, 1]
        probs = self._apply_probability_calibrator(probs)
        result.loc[dataset.index] = probs
        return result