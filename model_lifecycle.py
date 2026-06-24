from __future__ import annotations

import json
import logging
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class ModelLifecycleConfig:
    performance_window: int = 100
    min_trades_for_evaluation: int = 20
    sharpe_retirement_threshold: float = 0.0
    accuracy_retirement_threshold: float = 0.40
    max_model_age_days: int = 90
    retrain_accuracy_threshold: float = 0.48
    enable_auto_retirement: bool = True
    enable_auto_retrain_trigger: bool = True


@dataclass
class ModelPerformanceRecord:
    timestamp: str
    trade_pnl: float
    predicted_direction: int
    actual_direction: int
    confidence: float
    regime: str


@dataclass
class ModelLifecycleStatus:
    model_name: str
    total_trades: int
    win_rate: float
    sharpe_ratio: float
    accuracy: float
    age_days: float
    should_retire: bool
    should_retrain: bool
    retirement_reason: str
    retrain_reason: str
    performance_score: float


class ModelLifecycleManager:
    def __init__(
        self,
        config: ModelLifecycleConfig | None = None,
        state_path: Path | None = None,
    ) -> None:
        self.config = config or ModelLifecycleConfig()
        self.state_path = state_path
        self.model_records: dict[str, deque[ModelPerformanceRecord]] = {}
        self.model_creation_dates: dict[str, datetime] = {}
        self._load_state()

    def record_trade(
        self,
        model_name: str,
        trade_pnl: float,
        predicted_direction: int,
        actual_direction: int,
        confidence: float = 0.5,
        regime: str = "neutral",
        timestamp: str = "",
    ) -> None:
        if model_name not in self.model_records:
            self.model_records[model_name] = deque(maxlen=self.config.performance_window)
            self.model_creation_dates[model_name] = datetime.now()

        record = ModelPerformanceRecord(
            timestamp=timestamp,
            trade_pnl=trade_pnl,
            predicted_direction=predicted_direction,
            actual_direction=actual_direction,
            confidence=confidence,
            regime=regime,
        )
        self.model_records[model_name].append(record)

    def get_model_status(self, model_name: str) -> ModelLifecycleStatus:
        records = self.model_records.get(model_name, deque())
        total_trades = len(records)

        if total_trades < self.config.min_trades_for_evaluation:
            return ModelLifecycleStatus(
                model_name=model_name,
                total_trades=total_trades,
                win_rate=0.0,
                sharpe_ratio=0.0,
                accuracy=0.0,
                age_days=self._get_model_age(model_name),
                should_retire=False,
                should_retrain=False,
                retirement_reason="Insufficient data",
                retrain_reason="Insufficient data",
                performance_score=0.0,
            )

        pnls = np.array([r.trade_pnl for r in records])
        predictions = np.array([r.predicted_direction for r in records])
        actuals = np.array([r.actual_direction for r in records])

        wins = (pnls > 0).sum()
        win_rate = float(wins / total_trades) if total_trades > 0 else 0.0

        correct = (predictions == actuals).sum()
        accuracy = float(correct / total_trades) if total_trades > 0 else 0.0

        if len(pnls) > 1:
            returns = np.diff(pnls) / (np.abs(pnls[:-1]) + 1e-10)
            mean_ret = np.mean(returns)
            std_ret = np.std(returns)
            sharpe = float(mean_ret / std_ret * np.sqrt(252)) if std_ret > 0 else 0.0
        else:
            sharpe = 0.0

        age_days = self._get_model_age(model_name)

        should_retire = False
        retirement_reason = ""
        if self.config.enable_auto_retirement:
            if (
                sharpe < self.config.sharpe_retirement_threshold
                and total_trades >= self.config.min_trades_for_evaluation
            ):
                should_retire = True
                retirement_reason = f"Sharpe {sharpe:.2f} < {self.config.sharpe_retirement_threshold}"
            elif accuracy < self.config.accuracy_retirement_threshold:
                should_retire = True
                retirement_reason = f"Accuracy {accuracy:.2%} < {self.config.accuracy_retirement_threshold:.2%}"
            elif age_days > self.config.max_model_age_days:
                should_retire = True
                retirement_reason = f"Age {age_days:.0f} days > {self.config.max_model_age_days} days"

        should_retrain = False
        retrain_reason = ""
        if self.config.enable_auto_retrain_trigger:
            if accuracy < self.config.retrain_accuracy_threshold:
                should_retrain = True
                retrain_reason = f"Accuracy {accuracy:.2%} < {self.config.retrain_accuracy_threshold:.2%}"

        performance_score = 0.4 * accuracy + 0.3 * win_rate + 0.3 * max(0, sharpe / 2.0)
        performance_score = float(np.clip(performance_score, 0.0, 1.0))

        return ModelLifecycleStatus(
            model_name=model_name,
            total_trades=total_trades,
            win_rate=win_rate,
            sharpe_ratio=sharpe,
            accuracy=accuracy,
            age_days=age_days,
            should_retire=should_retire,
            should_retrain=should_retrain,
            retirement_reason=retirement_reason,
            retrain_reason=retrain_reason,
            performance_score=performance_score,
        )

    def get_all_model_statuses(self) -> dict[str, ModelLifecycleStatus]:
        statuses = {}
        for model_name in self.model_records:
            statuses[model_name] = self.get_model_status(model_name)
        return statuses

    def get_best_model(self) -> str | None:
        statuses = self.get_all_model_statuses()
        if not statuses:
            return None
        active_models = {k: v for k, v in statuses.items() if not v.should_retire}
        if not active_models:
            return None
        return max(active_models, key=lambda k: active_models[k].performance_score)

    def get_retirement_candidates(self) -> list[str]:
        statuses = self.get_all_model_statuses()
        return [name for name, status in statuses.items() if status.should_retire]

    def get_retrain_candidates(self) -> list[str]:
        statuses = self.get_all_model_statuses()
        return [name for name, status in statuses.items() if status.should_retrain]

    def _get_model_age(self, model_name: str) -> float:
        creation_date = self.model_creation_dates.get(model_name)
        if creation_date is None:
            return 0.0
        delta = datetime.now() - creation_date
        return delta.total_seconds() / 86400.0

    def _load_state(self) -> None:
        if self.state_path and self.state_path.exists():
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    state = json.load(f)
                for model_name, records_data in state.get("records", {}).items():
                    self.model_records[model_name] = deque(maxlen=self.config.performance_window)
                    for r in records_data:
                        self.model_records[model_name].append(ModelPerformanceRecord(**r))
                for model_name, date_str in state.get("creation_dates", {}).items():
                    self.model_creation_dates[model_name] = datetime.fromisoformat(date_str)
            except Exception:
                pass

    def save_state(self) -> None:
        if self.state_path:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            state = {
                "records": {},
                "creation_dates": {},
            }
            for model_name, records in self.model_records.items():
                state["records"][model_name] = [
                    {
                        "timestamp": r.timestamp,
                        "trade_pnl": r.trade_pnl,
                        "predicted_direction": r.predicted_direction,
                        "actual_direction": r.actual_direction,
                        "confidence": r.confidence,
                        "regime": r.regime,
                    }
                    for r in records
                ]
            for model_name, date in self.model_creation_dates.items():
                state["creation_dates"][model_name] = date.isoformat()
            with open(self.state_path, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
