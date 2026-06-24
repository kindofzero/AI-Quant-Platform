from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class OnlineLearningConfig:
    buffer_size: int = 1000
    retrain_interval: int = 100
    min_samples_for_retrain: int = 200
    max_model_age_updates: int = 50
    learning_rate_decay: float = 0.99
    initial_learning_rate: float = 0.01
    use_sample_weights: bool = True
    recency_weight_decay: float = 0.95


class OnlineLearner:
    def __init__(
        self,
        base_model: object,
        config: OnlineLearningConfig | None = None,
        model_path: Path | None = None,
    ) -> None:
        self.base_model = base_model
        self.config = config or OnlineLearningConfig()
        self.model_path = model_path
        self.sample_buffer: deque[pd.DataFrame] = deque(maxlen=self.config.buffer_size)
        self.label_buffer: deque[pd.Series] = deque(maxlen=self.config.buffer_size)
        self.weight_buffer: deque[pd.Series] = deque(maxlen=self.config.buffer_size)
        self.update_count = 0
        self.current_learning_rate = self.config.initial_learning_rate
        self.is_initialized = False

    def add_samples(
        self,
        features: pd.DataFrame,
        labels: pd.Series,
        weights: pd.Series | None = None,
    ) -> bool:
        self.sample_buffer.append(features.copy())
        self.label_buffer.append(labels.copy())
        if weights is not None:
            self.weight_buffer.append(weights.copy())
        else:
            self.weight_buffer.append(pd.Series(1.0, index=labels.index))

        total_samples = sum(len(s) for s in self.sample_buffer)
        if total_samples >= self.config.min_samples_for_retrain:
            self.update_count += 1
            if self.update_count % self.config.retrain_interval == 0:
                return self._retrain()
        return False

    def add_single_sample(
        self,
        features: pd.DataFrame,
        label: int,
        weight: float = 1.0,
    ) -> bool:
        weights = pd.Series(weight, index=features.index)
        return self.add_samples(features, pd.Series(label, index=features.index), weights)

    def _retrain(self) -> bool:
        try:
            X_all = pd.concat(list(self.sample_buffer), ignore_index=True)
            y_all = pd.concat(list(self.label_buffer), ignore_index=True)
            w_all = pd.concat(list(self.weight_buffer), ignore_index=True)

            if len(X_all) < self.config.min_samples_for_retrain:
                return False

            n_samples = len(X_all)
            decay_weights = np.array([
                self.config.recency_weight_decay ** (n_samples - 1 - i)
                for i in range(n_samples)
            ])
            decay_weights /= decay_weights.sum()
            combined_weights = w_all.values * decay_weights

            if hasattr(self.base_model, "fit"):
                try:
                    self.base_model.fit(
                        X_all, y_all,
                        sample_weight=combined_weights,
                    )
                    self.is_initialized = True
                    self.current_learning_rate *= self.config.learning_rate_decay
                    logger.info(
                        "Online retrain completed: %d samples, lr=%.6f",
                        n_samples,
                        self.current_learning_rate,
                    )
                    self._save_model()
                    return True
                except Exception as exc:
                    logger.warning("Online retrain failed: %s", exc)
                    return False
            else:
                logger.warning("Base model does not support fit()")
                return False
        except Exception as exc:
            logger.warning("Online retrain error: %s", exc)
            return False

    def predict(self, features: pd.DataFrame) -> np.ndarray:
        if not self.is_initialized:
            if hasattr(self.base_model, "predict"):
                return self.base_model.predict(features)
            return np.full(len(features), 0.5)

        if hasattr(self.base_model, "predict"):
            return self.base_model.predict(features)
        return np.full(len(features), 0.5)

    def predict_probabilities(self, features: pd.DataFrame) -> np.ndarray:
        if not self.is_initialized:
            if hasattr(self.base_model, "predict_proba"):
                return self.base_model.predict_proba(features)[:, 1]
            return np.full(len(features), 0.5)

        if hasattr(self.base_model, "predict_proba"):
            return self.base_model.predict_proba(features)[:, 1]
        return np.full(len(features), 0.5)

    def get_buffer_size(self) -> int:
        return sum(len(s) for s in self.sample_buffer)

    def get_update_count(self) -> int:
        return self.update_count

    def get_learning_rate(self) -> float:
        return self.current_learning_rate

    def _save_model(self) -> None:
        if self.model_path and hasattr(self.base_model, "save_model"):
            try:
                self.model_path.parent.mkdir(parents=True, exist_ok=True)
                self.base_model.save_model(str(self.model_path))
            except Exception as exc:
                logger.warning("Failed to save online model: %s", exc)

    def clear_buffer(self) -> None:
        self.sample_buffer.clear()
        self.label_buffer.clear()
        self.weight_buffer.clear()
