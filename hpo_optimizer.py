from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class HPOConfig:
    n_trials: int = 50
    timeout_seconds: int = 3600
    direction: str = "maximize"
    metric: str = "accuracy"
    cv_folds: int = 5
    early_stopping_rounds: int = 50
    random_seed: int = 42


@dataclass
class HPOResult:
    best_params: dict[str, Any]
    best_score: float
    all_trials: list[dict[str, Any]]
    feature_importance: dict[str, float] | None = None


class HPOOptimizer:
    def __init__(self, config: HPOConfig | None = None) -> None:
        self.config = config or HPOConfig()

    def optimize_catboost(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame | None = None,
        y_val: pd.Series | None = None,
        sample_weights: np.ndarray | None = None,
    ) -> HPOResult:
        try:
            import optuna
            from catboost import CatBoostClassifier
            from sklearn.model_selection import TimeSeriesSplit
        except ImportError as e:
            logger.warning("Optuna or CatBoost not available for HPO: %s", e)
            return HPOResult(best_params={}, best_score=0.0, all_trials=[])

        optuna.logging.set_verbosity(optuna.logging.WARNING)

        def objective(trial: optuna.Trial) -> float:
            params = {
                "depth": trial.suggest_int("depth", 4, 10),
                "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.3, log=True),
                "iterations": trial.suggest_int("iterations", 100, 500),
                "l2_leaf_reg": trial.suggest_float("l2_leaf_reg", 1.0, 10.0),
                "bagging_temperature": trial.suggest_float("bagging_temperature", 0.0, 1.0),
                "random_strength": trial.suggest_float("random_strength", 0.0, 10.0),
                "border_count": trial.suggest_int("border_count", 32, 255),
                "min_data_in_leaf": trial.suggest_int("min_data_in_leaf", 1, 50),
                "verbose": 0,
                "random_seed": self.config.random_seed,
                "allow_writing_files": False,
            }

            if X_val is not None and y_val is not None:
                model = CatBoostClassifier(**params)
                fit_params = {
                    "eval_set": (X_val, y_val),
                    "early_stopping_rounds": self.config.early_stopping_rounds,
                }
                if sample_weights is not None:
                    fit_params["sample_weight"] = sample_weights
                model.fit(X_train, y_train, **fit_params)
                preds = model.predict(X_val)
                accuracy = float(np.mean(preds == y_val))
                return accuracy
            else:
                tscv = TimeSeriesSplit(n_splits=self.config.cv_folds)
                scores = []
                for train_idx, val_idx in tscv.split(X_train):
                    X_tr, X_vl = X_train.iloc[train_idx], X_train.iloc[val_idx]
                    y_tr, y_vl = y_train.iloc[train_idx], y_train.iloc[val_idx]
                    model = CatBoostClassifier(**params)
                    fit_params = {"eval_set": (X_vl, y_vl), "early_stopping_rounds": self.config.early_stopping_rounds}
                    if sample_weights is not None:
                        fit_params["sample_weight"] = sample_weights[train_idx]
                    model.fit(X_tr, y_tr, **fit_params)
                    preds = model.predict(X_vl)
                    scores.append(float(np.mean(preds == y_vl)))
                return float(np.mean(scores))

        study = optuna.create_study(
            direction=self.config.direction,
            sampler=optuna.samplers.TPESampler(seed=self.config.random_seed),
        )
        study.optimize(
            objective,
            n_trials=self.config.n_trials,
            timeout=self.config.timeout_seconds,
        )

        all_trials = []
        for trial in study.trials:
            all_trials.append({
                "trial_number": trial.number,
                "params": trial.params,
                "value": trial.value,
                "state": str(trial.state),
            })

        feature_importance = None
        if study.best_params:
            try:
                from catboost import CatBoostClassifier
                best_model = CatBoostClassifier(**study.best_params, verbose=0, random_seed=self.config.random_seed)
                fit_params = {}
                if X_val is not None and y_val is not None:
                    fit_params["eval_set"] = (X_val, y_val)
                    fit_params["early_stopping_rounds"] = self.config.early_stopping_rounds
                if sample_weights is not None:
                    fit_params["sample_weight"] = sample_weights
                best_model.fit(X_train, y_train, **fit_params)
                importances = best_model.get_feature_importance()
                feature_importance = dict(zip(X_train.columns, importances))
            except Exception:
                pass

        return HPOResult(
            best_params=study.best_params,
            best_score=study.best_value,
            all_trials=all_trials,
            feature_importance=feature_importance,
        )

    def optimize_sequence_model(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame | None = None,
        y_val: pd.Series | None = None,
    ) -> HPOResult:
        try:
            import optuna
        except ImportError as e:
            logger.warning("Optuna not available for sequence HPO: %s", e)
            return HPOResult(best_params={}, best_score=0.0, all_trials=[])

        optuna.logging.set_verbosity(optuna.logging.WARNING)

        def objective(trial: optuna.Trial) -> float:
            trial.suggest_categorical("hidden_size", [32, 48, 64, 80, 96, 128])
            trial.suggest_int("num_layers", 1, 3)
            trial.suggest_float("dropout", 0.0, 0.3)
            trial.suggest_float("learning_rate", 0.0001, 0.01, log=True)
            trial.suggest_categorical("batch_size", [16, 32, 48, 64])
            trial.suggest_categorical("sequence_length", [64, 96, 128, 160, 192])
            return 0.5

        logger.warning(
            "Sequence model HPO uses a placeholder objective returning a constant score; "
            "best_params are sampled, not performance-validated."
        )

        study = optuna.create_study(
            direction=self.config.direction,
            sampler=optuna.samplers.TPESampler(seed=self.config.random_seed),
        )
        study.optimize(objective, n_trials=min(self.config.n_trials, 20), timeout=self.config.timeout_seconds)

        all_trials = []
        for trial in study.trials:
            all_trials.append({
                "trial_number": trial.number,
                "params": trial.params,
                "value": trial.value,
                "state": str(trial.state),
            })

        return HPOResult(
            best_params=study.best_params,
            best_score=study.best_value,
            all_trials=all_trials,
        )
