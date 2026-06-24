from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class CurriculumStage(Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    FULL = "full"


@dataclass
class CurriculumConfig:
    easy_max_volatility_percentile: float = 40.0
    medium_max_volatility_percentile: float = 70.0
    easy_min_regime_confidence: float = 0.7
    medium_min_regime_confidence: float = 0.5
    easy_max_spread_zscore: float = 1.5
    medium_max_spread_zscore: float = 2.5
    stage_transition_accuracy: float = 0.60
    min_samples_per_stage: int = 100


class CurriculumScheduler:
    def __init__(self, config: CurriculumConfig | None = None) -> None:
        self.config = config or CurriculumConfig()
        self.current_stage = CurriculumStage.EASY
        self.stage_sample_counts = {stage: 0 for stage in CurriculumStage}
        self.stage_accuracies = {stage: [] for stage in CurriculumStage}

    def select_samples(
        self,
        features: pd.DataFrame,
        labels: pd.Series,
        stage: CurriculumStage | None = None,
    ) -> pd.Series:
        if stage is None:
            stage = self.current_stage

        if stage == CurriculumStage.FULL:
            return pd.Series(True, index=features.index)

        mask = pd.Series(True, index=features.index)

        if "volatility_20" in features.columns:
            vol = pd.to_numeric(features["volatility_20"], errors="coerce").fillna(0.0)
            vol_threshold = np.percentile(vol.dropna(), self._get_volatility_percentile(stage))
            mask &= vol <= vol_threshold

        if "regime_score" in features.columns:
            regime_score = pd.to_numeric(features["regime_score"], errors="coerce").fillna(0.0)
            min_confidence = self._get_min_regime_confidence(stage)
            mask &= regime_score >= min_confidence

        if "of_spread_zscore" in features.columns:
            spread_z = pd.to_numeric(features["of_spread_zscore"], errors="coerce").fillna(0.0)
            max_spread = self._get_max_spread_zscore(stage)
            mask &= spread_z.abs() <= max_spread

        min_samples = self.config.min_samples_per_stage
        if mask.sum() < min_samples:
            mask = pd.Series(True, index=features.index)

        return mask

    def record_accuracy(self, stage: CurriculumStage, accuracy: float) -> None:
        self.stage_accuracies[stage].append(accuracy)
        self.stage_sample_counts[stage] += 1

    def should_advance(self) -> bool:
        if self.current_stage == CurriculumStage.FULL:
            return False

        if self.stage_sample_counts[self.current_stage] < self.config.min_samples_per_stage:
            return False

        recent_accuracies = self.stage_accuracies[self.current_stage][-20:]
        if not recent_accuracies:
            return False

        mean_accuracy = np.mean(recent_accuracies)
        return mean_accuracy >= self.config.stage_transition_accuracy

    def advance_stage(self) -> CurriculumStage:
        if self.current_stage == CurriculumStage.EASY:
            self.current_stage = CurriculumStage.MEDIUM
        elif self.current_stage == CurriculumStage.MEDIUM:
            self.current_stage = CurriculumStage.HARD
        elif self.current_stage == CurriculumStage.HARD:
            self.current_stage = CurriculumStage.FULL

        logger.info("Curriculum advanced to stage: %s", self.current_stage.value)
        return self.current_stage

    def get_stage_name(self) -> str:
        return self.current_stage.value

    def _get_volatility_percentile(self, stage: CurriculumStage) -> float:
        if stage == CurriculumStage.EASY:
            return self.config.easy_max_volatility_percentile
        if stage == CurriculumStage.MEDIUM:
            return self.config.medium_max_volatility_percentile
        return 100.0

    def _get_min_regime_confidence(self, stage: CurriculumStage) -> float:
        if stage == CurriculumStage.EASY:
            return self.config.easy_min_regime_confidence
        if stage == CurriculumStage.MEDIUM:
            return self.config.medium_min_regime_confidence
        return 0.0

    def _get_max_spread_zscore(self, stage: CurriculumStage) -> float:
        if stage == CurriculumStage.EASY:
            return self.config.easy_max_spread_zscore
        if stage == CurriculumStage.MEDIUM:
            return self.config.medium_max_spread_zscore
        return 999.0

    def reset(self) -> None:
        self.current_stage = CurriculumStage.EASY
        self.stage_sample_counts = {stage: 0 for stage in CurriculumStage}
        self.stage_accuracies = {stage: [] for stage in CurriculumStage}
