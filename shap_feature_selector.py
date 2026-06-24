from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class SHAPConfig:
    top_k_features: int = 0
    importance_threshold: float = 0.001
    correlation_threshold: float = 0.95
    enable_correlation_filter: bool = True
    enable_importance_filter: bool = True
    random_seed: int = 42


@dataclass
class FeatureImportanceResult:
    selected_features: list[str]
    removed_features: list[str]
    importance_scores: dict[str, float]
    correlation_pairs: list[tuple[str, str, float]]
    selection_reason: dict[str, str]


class SHAPFeatureSelector:
    def __init__(self, config: SHAPConfig | None = None) -> None:
        self.config = config or SHAPConfig()

    def select_features(
        self,
        model: Any,
        X: pd.DataFrame,
        y: pd.Series | None = None,
        feature_names: list[str] | None = None,
    ) -> FeatureImportanceResult:
        if feature_names is None:
            feature_names = list(X.columns)

        importance_scores = self._compute_importance(model, X, y, feature_names)

        selected = set(feature_names)
        removed: dict[str, str] = {}
        correlation_pairs: list[tuple[str, str, float]] = []

        if self.config.enable_importance_filter:
            low_importance = {
                f for f, score in importance_scores.items()
                if score < self.config.importance_threshold
            }
            for f in low_importance:
                removed[f] = f"Low importance: {importance_scores[f]:.6f} < {self.config.importance_threshold}"
                selected.discard(f)

        if self.config.enable_correlation_filter:
            corr_result = self._filter_correlated_features(X, list(selected))
            correlation_pairs = corr_result["pairs"]
            for f in corr_result["removed"]:
                removed[f] = f"Correlated with another feature (>{self.config.correlation_threshold})"
                selected.discard(f)

        if self.config.top_k_features > 0 and len(selected) > self.config.top_k_features:
            sorted_features = sorted(
                [(f, importance_scores.get(f, 0.0)) for f in selected],
                key=lambda x: x[1],
                reverse=True,
            )
            to_remove = sorted_features[self.config.top_k_features:]
            for f, score in to_remove:
                removed[f] = f"Outside top-{self.config.top_k_features} (importance={score:.6f})"
                selected.discard(f)

        selected_list = sorted(selected)
        removed_list = sorted(removed.keys())

        selection_reason = {}
        for f in selected_list:
            selection_reason[f] = f"Selected (importance={importance_scores.get(f, 0.0):.6f})"
        for f in removed_list:
            selection_reason[f] = removed[f]

        return FeatureImportanceResult(
            selected_features=selected_list,
            removed_features=removed_list,
            importance_scores=importance_scores,
            correlation_pairs=correlation_pairs,
            selection_reason=selection_reason,
        )

    def _compute_importance(
        self,
        model: Any,
        X: pd.DataFrame,
        y: pd.Series | None,
        feature_names: list[str],
    ) -> dict[str, float]:
        try:
            import shap
            if hasattr(model, "get_feature_importance"):
                catboost_importance = model.get_feature_importance()
                if len(catboost_importance) == len(feature_names):
                    return dict(zip(feature_names, catboost_importance))
            if hasattr(model, "feature_importances_"):
                importances = model.feature_importances_
                if len(importances) == len(feature_names):
                    return dict(zip(feature_names, importances))
            if hasattr(model, "predict_proba") and X.shape[0] > 100:
                try:
                    explainer = shap.TreeExplainer(model)
                    shap_values = explainer.shap_values(X.iloc[:min(500, X.shape[0])])
                    if isinstance(shap_values, list):
                        shap_values = shap_values[1] if len(shap_values) > 1 else shap_values[0]
                    mean_abs_shap = np.abs(shap_values).mean(axis=0)
                    if len(mean_abs_shap) == len(feature_names):
                        return dict(zip(feature_names, mean_abs_shap))
                except Exception:
                    pass
        except ImportError:
            pass

        if hasattr(model, "get_feature_importance"):
            try:
                importance = model.get_feature_importance()
                if len(importance) == len(feature_names):
                    return dict(zip(feature_names, importance))
            except Exception:
                pass

        if hasattr(model, "feature_importances_"):
            importances = model.feature_importances_
            if len(importances) == len(feature_names):
                return dict(zip(feature_names, importances))

        return {f: 1.0 / len(feature_names) for f in feature_names}

    def _filter_correlated_features(
        self,
        X: pd.DataFrame,
        features: list[str],
    ) -> dict[str, Any]:
        if len(features) < 2:
            return {"pairs": [], "removed": []}

        existing_features = [f for f in features if f in X.columns]
        if len(existing_features) < 2:
            return {"pairs": [], "removed": []}

        X_subset = X[existing_features].copy()
        for col in X_subset.columns:
            X_subset[col] = pd.to_numeric(X_subset[col], errors="coerce")
        X_subset = X_subset.fillna(0)

        # Drop zero-variance (constant) columns to avoid corrcoef NaN (c /= stddev)
        _nonconst = X_subset.columns[X_subset.std(numeric_only=True) > 0]
        if len(_nonconst) < 2:
            return {"pairs": [], "removed": []}
        X_subset = X_subset[_nonconst]
        corr_matrix = X_subset.corr().abs()
        pairs = []
        removed = set()
        upper = corr_matrix.where(np.triu(np.ones(corr_matrix.shape), k=1).astype(bool))

        for col in upper.columns:
            for idx in upper.index:
                corr_val = upper.loc[idx, col]
                if corr_val > self.config.correlation_threshold:
                    pairs.append((idx, col, float(corr_val)))
                    if idx not in removed and col not in removed:
                        importance_idx = corr_matrix.index.get_loc(idx)
                        importance_col = corr_matrix.columns.get_loc(col)
                        if importance_idx < importance_col:
                            removed.add(col)
                        else:
                            removed.add(idx)

        return {"pairs": pairs, "removed": list(removed)}
