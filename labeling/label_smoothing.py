from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class LabelSmoothingConfig:
    smoothing_factor: float = 0.1
    use_return_magnitude: bool = True
    min_label: float = 0.0
    max_label: float = 1.0
    magnitude_window: int = 20


class LabelSmoother:
    def __init__(self, config: LabelSmoothingConfig | None = None) -> None:
        self.config = config or LabelSmoothingConfig()

    def smooth_labels(
        self,
        labels: pd.Series,
        returns: pd.Series | None = None,
        atr: pd.Series | None = None,
    ) -> pd.Series:
        if labels.empty:
            return labels

        smoothed = labels.astype(float).copy()

        if self.config.smoothing_factor > 0:
            smoothed = smoothed * (1.0 - self.config.smoothing_factor) + 0.5 * self.config.smoothing_factor

        if self.config.use_return_magnitude and returns is not None and not returns.empty:
            abs_returns = returns.abs()
            if atr is not None and not atr.empty:
                normalized_returns = (abs_returns / atr.replace(0, np.nan)).fillna(0.0)
            else:
                return_mean = abs_returns.rolling(self.config.magnitude_window, min_periods=1).mean()
                return_std = abs_returns.rolling(self.config.magnitude_window, min_periods=1).std().replace(0, np.nan)
                normalized_returns = ((abs_returns - return_mean) / return_std).fillna(0.0).clip(-2.0, 2.0)

            magnitude_boost = (normalized_returns.abs() / 2.0).clip(0.0, 0.3)
            label_direction = np.sign(labels.astype(float) - 0.5)
            smoothed = smoothed + label_direction * magnitude_boost * self.config.smoothing_factor

        smoothed = smoothed.clip(self.config.min_label, self.config.max_label)
        return smoothed

    def smooth_training_dataset(
        self,
        features: pd.DataFrame,
        labels: pd.Series,
        weights: pd.Series | None = None,
    ) -> tuple[pd.Series, pd.Series]:
        returns = None
        atr = None
        if "return_1" in features.columns:
            returns = pd.to_numeric(features["return_1"], errors="coerce")
        if "atr" in features.columns:
            atr = pd.to_numeric(features["atr"], errors="coerce").replace(0, np.nan)

        smoothed_labels = self.smooth_labels(labels, returns, atr)

        if weights is not None and not weights.empty:
            label_confidence = (smoothed_labels - 0.5).abs() * 2.0
            adjusted_weights = weights * (0.5 + 0.5 * label_confidence)
            return smoothed_labels, adjusted_weights

        return smoothed_labels, weights if weights is not None else pd.Series(1.0, index=labels.index)

    def soft_to_hard_labels(
        self,
        soft_labels: pd.Series,
        threshold: float = 0.5,
    ) -> pd.Series:
        return (soft_labels >= threshold).astype(int)
