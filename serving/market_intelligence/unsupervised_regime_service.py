from __future__ import annotations

import logging
import pickle
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.mixture import BayesianGaussianMixture, GaussianMixture
from sklearn.preprocessing import StandardScaler

try:
    from hmmlearn.hmm import GaussianHMM
except Exception:
    GaussianHMM = None

try:
    import hdbscan
except Exception:
    hdbscan = None


@dataclass(slots=True)
class UnsupervisedRegimeServiceConfig:
    method: str = "gmm"
    states: int = 6
    min_samples: int = 240
    min_confidence: float = 0.55


class UnsupervisedRegimeService:
    def __init__(self, model_path: str | Path, config: UnsupervisedRegimeServiceConfig | None = None) -> None:
        self.model_path = Path(model_path)
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        self.config = config or UnsupervisedRegimeServiceConfig()
        self.logger = logging.getLogger(self.__class__.__name__)
        self._bundle: dict[str, object] | None = None
        self._is_trained = False
        if self.model_path.exists():
            self.load()

    @property
    def is_trained(self) -> bool:
        return self._is_trained

    def load(self) -> None:
        try:
            with self.model_path.open("rb") as handle:
                self._bundle = pickle.load(handle)
            self._is_trained = True
        except Exception as exc:
            self.logger.warning("Failed to load unsupervised regime model %s: %s", self.model_path, exc)
            self._bundle = None
            self._is_trained = False

    def save(self) -> None:
        if self._bundle is None:
            return
        with self.model_path.open("wb") as handle:
            pickle.dump(self._bundle, handle)

    def _resolve_feature_columns(self, frame: pd.DataFrame) -> list[str]:
        derived = frame.copy()
        if "atr_ratio" not in derived.columns and {"atr", "close"}.issubset(derived.columns):
            derived["atr_ratio"] = (
                pd.to_numeric(derived["atr"], errors="coerce")
                / pd.to_numeric(derived["close"], errors="coerce").replace(0.0, np.nan)
            ).replace([np.inf, -np.inf], np.nan)
        candidates = [
            "return_1",
            "return_3",
            "log_return",
            "volatility_20",
            "atr_ratio",
            "ema_diff",
            "signal_strength",
            "trend_strength",
            "zscore_50",
            "volume_zscore_20",
            "of_spread_zscore",
            "of_imbalance",
            "of_delta_pressure",
            "of_liquidity_sweep_score",
            "news_sentiment_confidence",
            "news_volatility_impact",
        ]
        return [column for column in candidates if column in derived.columns and pd.api.types.is_numeric_dtype(derived[column])]

    def _normalized_method(self) -> str:
        method = str(self.config.method or "gmm").strip().lower()
        aliases = {
            "bayesian": "bayesian_switching",
            "bayesian_switch": "bayesian_switching",
            "bayesian_switching": "bayesian_switching",
            "gaussian_mixture": "gmm",
            "gaussianmixture": "gmm",
            "hidden_markov": "hmm",
            "hidden_markov_model": "hmm",
            "hidden_markov_models": "hmm",
            "cluster": "clustering",
        }
        method = aliases.get(method, method)
        return method if method in {"gmm", "bayesian_switching", "kmeans", "hdbscan", "hmm", "clustering"} else "gmm"

    def build_dataset(self, frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
        dataset = frame.copy()
        if "atr_ratio" not in dataset.columns and {"atr", "close"}.issubset(dataset.columns):
            dataset["atr_ratio"] = (
                pd.to_numeric(dataset["atr"], errors="coerce")
                / pd.to_numeric(dataset["close"], errors="coerce").replace(0.0, np.nan)
            ).replace([np.inf, -np.inf], np.nan)
        feature_columns = self._resolve_feature_columns(dataset)
        if not feature_columns:
            return pd.DataFrame(), []
        dataset = dataset[feature_columns].replace([np.inf, -np.inf], np.nan).dropna()
        return dataset, feature_columns

    def _derive_regime_map(self, dataset: pd.DataFrame, cluster_labels: np.ndarray) -> dict[int, str]:
        component_map: dict[int, str] = {}
        if dataset.empty:
            return component_map
        summary = dataset.copy()
        summary["cluster"] = cluster_labels
        grouped = summary.groupby("cluster").mean(numeric_only=True)
        if grouped.empty:
            return component_map
        idx = grouped.index
        zero = pd.Series(0.0, index=idx, dtype=float)
        volatility = grouped.get("volatility_20", zero).astype(float).abs() + grouped.get("atr_ratio", zero).astype(float).abs()
        trend = (
            grouped.get("return_3", zero).astype(float).abs()
            + grouped.get("ema_diff", zero).astype(float).abs()
            + grouped.get("trend_strength", zero).astype(float).abs()
            + grouped.get("signal_strength", zero).astype(float).abs() * 0.5
        )
        mean_reversion = grouped.get("zscore_50", zero).astype(float).abs() - trend * 0.25
        accumulation = grouped.get("volume_zscore_20", zero).astype(float).clip(lower=0.0) - volatility * 0.35 - trend * 0.25
        manipulation = (
            grouped.get("of_liquidity_sweep_score", zero).astype(float).abs()
            + grouped.get("of_spread_zscore", zero).astype(float).clip(lower=0.0)
            + grouped.get("of_imbalance", zero).astype(float).abs()
            + grouped.get("of_delta_pressure", zero).astype(float).abs()
        )
        news = grouped.get("news_volatility_impact", zero).astype(float) + grouped.get("news_sentiment_confidence", zero).astype(float) * 0.5
        scores: dict[str, pd.Series] = {
            "news_regime": news,
            "manipulation": manipulation,
            "volatility_expansion": volatility,
            "trend": trend,
            "mean_reversion": mean_reversion,
            "accumulation": accumulation,
        }
        remaining = [int(item) for item in grouped.index if int(item) >= 0]
        for label in ("news_regime", "manipulation", "volatility_expansion", "trend", "mean_reversion", "accumulation"):
            if not remaining:
                break
            score = scores[label].loc[remaining].replace([np.inf, -np.inf], np.nan).fillna(-1e9)
            selected = int(score.idxmax())
            component_map[selected] = label
            remaining = [item for item in remaining if item != selected]
        for cluster in remaining:
            component_map[int(cluster)] = "neutral"
        if -1 in set(int(label) for label in np.unique(cluster_labels)):
            component_map[-1] = "neutral"
        return component_map

    def _fit_model(self, scaled: np.ndarray) -> tuple[object, str, np.ndarray, np.ndarray]:
        method = self._normalized_method()
        states = max(2, int(self.config.states))
        if method == "hmm" and GaussianHMM is not None:
            model = GaussianHMM(n_components=states, covariance_type="full", n_iter=150, random_state=42)
            model.fit(scaled)
            labels = model.predict(scaled)
            probabilities = model.predict_proba(scaled)
            return model, "hmm", labels, probabilities
        if method == "hdbscan" and hdbscan is not None:
            model = hdbscan.HDBSCAN(min_cluster_size=max(20, len(scaled) // max(states * 3, 6)), prediction_data=True)
            labels = model.fit_predict(scaled)
            strengths = np.asarray(getattr(model, "probabilities_", np.zeros(len(scaled))), dtype=float)
            probabilities = np.zeros((len(scaled), max(len(set(labels)) - (1 if -1 in labels else 0), 1)), dtype=float)
            probabilities[:, 0] = strengths
            return model, "hdbscan", labels, probabilities
        if method == "bayesian_switching":
            model = BayesianGaussianMixture(
                n_components=states,
                covariance_type="full",
                random_state=42,
                weight_concentration_prior_type="dirichlet_process",
                reg_covar=1e-5,
            )
            model.fit(scaled)
            probabilities = np.asarray(model.predict_proba(scaled), dtype=float)
            labels = probabilities.argmax(axis=1)
            return model, "bayesian_switching", labels, probabilities
        if method in {"kmeans", "clustering"}:
            model = KMeans(n_clusters=states, random_state=42, n_init=10)
            labels = model.fit_predict(scaled)
            distances = model.transform(scaled)
            inv_distances = 1.0 / (distances + 1e-6)
            probabilities = inv_distances / inv_distances.sum(axis=1, keepdims=True)
            return model, "kmeans", labels, probabilities
        if method in {"hmm", "hdbscan"}:
            self.logger.warning("%s runtime is unavailable; falling back to GaussianMixture", method.upper())
        model = GaussianMixture(
            n_components=states,
            covariance_type="full",
            random_state=42,
            reg_covar=1e-5,
        )
        model.fit(scaled)
        probabilities = np.asarray(model.predict_proba(scaled), dtype=float)
        labels = probabilities.argmax(axis=1)
        return model, "gmm", labels, probabilities

    def _predict_probabilities(self, model: object, method: str, scaled: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if method == "hmm" and hasattr(model, "predict_proba"):
            probabilities = np.asarray(model.predict_proba(scaled), dtype=float)
            return probabilities.argmax(axis=1), probabilities
        if method in {"gmm", "bayesian_switching"} and hasattr(model, "predict_proba"):
            probabilities = np.asarray(model.predict_proba(scaled), dtype=float)
            return probabilities.argmax(axis=1), probabilities
        if method == "kmeans" and hasattr(model, "transform"):
            labels = np.asarray(model.predict(scaled), dtype=int)
            distances = np.asarray(model.transform(scaled), dtype=float)
            inv_distances = 1.0 / (distances + 1e-6)
            probabilities = inv_distances / inv_distances.sum(axis=1, keepdims=True)
            return labels, probabilities
        if method == "hdbscan" and hdbscan is not None:
            try:
                labels, strengths = hdbscan.approximate_predict(model, scaled)
                probabilities = np.asarray(strengths, dtype=float).reshape(-1, 1)
                return np.asarray(labels, dtype=int), probabilities
            except Exception as exc:
                self.logger.warning("HDBSCAN approximate prediction failed: %s", exc)
        labels = np.zeros(len(scaled), dtype=int)
        probabilities = np.ones((len(scaled), 1), dtype=float)
        return labels, probabilities

    def fit(self, frame: pd.DataFrame) -> None:
        dataset, feature_columns = self.build_dataset(frame)
        if dataset.empty or len(dataset) < max(int(self.config.min_samples), int(self.config.states) * 20):
            self.logger.warning("Skipping unsupervised regime training: insufficient samples")
            self._bundle = None
            self._is_trained = False
            return
        scaler = StandardScaler()
        scaled = scaler.fit_transform(dataset.to_numpy(dtype=float))
        model, fitted_method, cluster_labels, probabilities = self._fit_model(scaled)
        component_map = self._derive_regime_map(dataset, cluster_labels)
        self._bundle = {
            "feature_columns": feature_columns,
            "scaler": scaler,
            "model": model,
            "method": fitted_method,
            "requested_method": self._normalized_method(),
            "component_map": component_map,
            "min_confidence": float(self.config.min_confidence),
            "training_confidence_mean": float(np.nanmean(np.max(probabilities, axis=1))) if probabilities.size else 0.0,
        }
        self._is_trained = True
        self.save()
        self.logger.info("Trained unsupervised regime service on %s samples with %s", len(dataset), fitted_method)

    def predict(self, frame: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
        labels = pd.Series("neutral", index=frame.index, dtype=object)
        confidence = pd.Series(0.0, index=frame.index, dtype=float)
        if not self._is_trained or self._bundle is None or frame.empty:
            return labels, confidence
        feature_columns = list(self._bundle.get("feature_columns", []))
        dataset = frame.copy()
        if "atr_ratio" not in dataset.columns and {"atr", "close"}.issubset(dataset.columns):
            dataset["atr_ratio"] = (
                pd.to_numeric(dataset["atr"], errors="coerce")
                / pd.to_numeric(dataset["close"], errors="coerce").replace(0.0, np.nan)
            ).replace([np.inf, -np.inf], np.nan)
        missing_cols = [col for col in feature_columns if col not in dataset.columns]
        if missing_cols:
            for col in missing_cols:
                dataset[col] = 0.0
        dataset = dataset.dropna(subset=feature_columns)
        if dataset.empty:
            return labels, confidence
        scaler: StandardScaler = self._bundle["scaler"]
        model = self._bundle["model"]
        method = str(self._bundle.get("method", "gmm") or "gmm")
        component_map: dict[int, str] = dict(self._bundle.get("component_map", {}) or {})
        scaled = scaler.transform(dataset[feature_columns].to_numpy(dtype=float))
        predicted_components, probabilities = self._predict_probabilities(model, method, scaled)
        predicted_labels = [component_map.get(int(component), "neutral") for component in predicted_components]
        labels.loc[dataset.index] = predicted_labels
        confidence.loc[dataset.index] = np.asarray(probabilities, dtype=float).max(axis=1) if probabilities.size else 0.0
        return labels, confidence
