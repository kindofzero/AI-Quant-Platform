from __future__ import annotations

import json
import logging
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class ModelPerformanceSnapshot:
    timestamp: str
    accuracy: float
    precision: float
    recall: float
    f1: float
    pnl: float
    sharpe: float
    win_rate: float


@dataclass
class OnlineMetaLearnerConfig:
    window_size: int = 100
    decay_factor: float = 0.95
    min_weight: float = 0.05
    max_weight: float = 0.50
    degradation_threshold: float = 0.45
    retirement_threshold: float = 0.35
    retrain_trigger_accuracy: float = 0.48
    enable_auto_retirement: bool = True


class OnlineMetaLearner:
    def __init__(
        self,
        config: OnlineMetaLearnerConfig | None = None,
        state_path: Path | None = None,
    ) -> None:
        self.config = config or OnlineMetaLearnerConfig()
        self.state_path = state_path
        self.model_performance: dict[str, deque[ModelPerformanceSnapshot]] = {}
        self.model_weights: dict[str, float] = {}
        self.model_retired: set[str] = set()
        self._load_state()

    def record_prediction(
        self,
        model_name: str,
        predicted: int,
        actual: int,
        pnl: float = 0.0,
        timestamp: str = "",
    ) -> None:
        if model_name not in self.model_performance:
            self.model_performance[model_name] = deque(maxlen=self.config.window_size)
            self.model_weights[model_name] = 1.0

        snapshot = ModelPerformanceSnapshot(
            timestamp=timestamp,
            accuracy=float(predicted == actual),
            precision=0.0,
            recall=0.0,
            f1=0.0,
            pnl=pnl,
            sharpe=0.0,
            win_rate=0.0,
        )
        self.model_performance[model_name].append(snapshot)
        self._update_weights(model_name)
        self._check_retirement(model_name)

    def record_batch(
        self,
        model_name: str,
        predictions: list[int],
        actuals: list[int],
        pnls: list[float] | None = None,
        timestamp: str = "",
    ) -> None:
        if pnls is None:
            pnls = [0.0] * len(predictions)
        for pred, actual, pnl in zip(predictions, actuals, pnls):
            self.record_prediction(model_name, pred, actual, pnl, timestamp)

    def get_weight(self, model_name: str) -> float:
        if model_name in self.model_retired:
            return 0.0
        return self.model_weights.get(model_name, 1.0)

    def get_all_weights(self) -> dict[str, float]:
        weights = {}
        for name, weight in self.model_weights.items():
            if name not in self.model_retired:
                weights[name] = weight
        total = sum(weights.values())
        if total > 0:
            return {k: v / total for k, v in weights.items()}
        return weights

    def get_model_accuracy(self, model_name: str) -> float:
        if model_name not in self.model_performance:
            return 0.0
        snapshots = self.model_performance[model_name]
        if not snapshots:
            return 0.0
        recent = list(snapshots)[-min(50, len(snapshots)):]
        return np.mean([s.accuracy for s in recent])

    def get_model_sharpe(self, model_name: str) -> float:
        if model_name not in self.model_performance:
            return 0.0
        snapshots = self.model_performance[model_name]
        if len(snapshots) < 10:
            return 0.0
        pnls = [s.pnl for s in snapshots]
        returns = np.diff(pnls) / (np.abs(pnls[:-1]) + 1e-10)
        if len(returns) < 5:
            return 0.0
        mean_ret = np.mean(returns)
        std_ret = np.std(returns)
        if std_ret <= 0:
            return 0.0
        return mean_ret / std_ret * np.sqrt(252)

    def should_retrain(self, model_name: str) -> bool:
        accuracy = self.get_model_accuracy(model_name)
        return accuracy < self.config.retrain_trigger_accuracy

    def should_retire(self, model_name: str) -> bool:
        if not self.config.enable_auto_retirement:
            return False
        accuracy = self.get_model_accuracy(model_name)
        return accuracy < self.config.retirement_threshold

    def get_retrain_candidates(self) -> list[str]:
        return [name for name in self.model_weights if self.should_retrain(name)]

    def get_retirement_candidates(self) -> list[str]:
        return [name for name in self.model_weights if self.should_retire(name)]

    def _update_weights(self, model_name: str) -> None:
        snapshots = self.model_performance.get(model_name)
        if not snapshots or len(snapshots) < 10:
            return

        recent = list(snapshots)[-self.config.window_size:]
        n = len(recent)
        weights = np.array([self.config.decay_factor ** (n - 1 - i) for i in range(n)])
        weights /= weights.sum()

        accuracies = np.array([s.accuracy for s in recent])
        pnls = np.array([s.pnl for s in recent])
        weighted_accuracy = float(np.sum(accuracies * weights))
        winning_trades = (pnls > 0).astype(float)
        weighted_win_rate = float(np.sum(winning_trades * weights))

        score = 0.6 * weighted_accuracy + 0.4 * weighted_win_rate
        new_weight = self.config.min_weight + (self.config.max_weight - self.config.min_weight) * score
        self.model_weights[model_name] = float(np.clip(new_weight, self.config.min_weight, self.config.max_weight))

    def _check_retirement(self, model_name: str) -> None:
        if self.should_retire(model_name):
            self.model_retired.add(model_name)
            self.model_weights[model_name] = 0.0
            logger.warning("Model %s retired due to poor performance (accuracy=%.2f)",
                          model_name, self.get_model_accuracy(model_name))

    def _load_state(self) -> None:
        if self.state_path and self.state_path.exists():
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    state = json.load(f)
                self.model_weights = state.get("weights", {})
                self.model_retired = set(state.get("retired", []))
            except Exception:
                pass

    def save_state(self) -> None:
        if self.state_path:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            state = {
                "weights": self.model_weights,
                "retired": list(self.model_retired),
            }
            with open(self.state_path, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
