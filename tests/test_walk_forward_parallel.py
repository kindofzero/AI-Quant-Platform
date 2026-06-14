"""Tests for the parallel walk-forward fitting (Roadmap Step 2.1).

The walk-forward loop in ``CatBoostMetaModel.walk_forward_predict`` now fits its
folds concurrently via ``joblib`` (``backend="threading"``). The speed-up must be
*lossless*: identical probabilities and metrics to the old sequential loop.

Two properties make that true, and both are locked in here:

1. **Thread-count invariance.** Parallel mode redistributes the CatBoost thread
   budget across folds (so the aggregate thread pressure stays within the
   original backtest budget). This is only lossless if CatBoost's output is
   deterministic w.r.t. ``thread_count`` for a fixed seed. ``test_fold_..._thread``
   asserts that on real CatBoost.
2. **Budget-respecting worker count.** ``_walk_forward_n_jobs`` must never let
   ``n_jobs * fold_threads`` exceed the configured budget, and must collapse to a
   sequential run (``n_jobs == 1``) when parallelism is disabled or there is a
   single split.

Marked ``heavy`` because importing ``ml_model`` pulls in catboost; run with the
full ``py -3 -m pytest`` (not the fast ``-m "not heavy"`` set).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


@pytest.mark.heavy
def test_n_jobs_never_exceeds_thread_budget_and_collapses_to_sequential():
    from ml_model import CatBoostMetaModel

    fn = CatBoostMetaModel._walk_forward_n_jobs

    # Parallelism disabled or a single split -> sequential (full budget per fold).
    assert fn(5, 10, parallel=False) == 1
    assert fn(1, 10, parallel=True) == 1

    # When enabled, workers are capped at the split count and the thread budget,
    # and aggregate pressure (n_jobs * fold_threads) stays within budget.
    for n_splits in range(1, 8):
        for budget in (2, 4, 6, 10, 16):
            n_jobs = fn(n_splits, budget, parallel=True)
            fold_threads = max(1, budget // n_jobs)
            assert 1 <= n_jobs <= n_splits
            assert n_jobs <= budget
            assert n_jobs * fold_threads <= budget


@pytest.mark.heavy
def test_fold_predictions_are_invariant_to_thread_count():
    # Roadmap 2.1 relies on CatBoost being deterministic w.r.t. thread_count for a
    # fixed seed. If this ever regresses, redistributing threads across folds
    # would silently change results -- so assert it directly on real CatBoost.
    from ml_model import CatBoostMetaModel

    rng = np.random.default_rng(0)
    n = 400
    x = pd.DataFrame(
        {
            "f0": rng.normal(size=n),
            "f1": rng.normal(size=n),
            "f2": rng.normal(size=n),
        }
    )
    logit = 1.2 * x["f0"] - 0.8 * x["f1"]
    y = pd.Series((logit + rng.normal(scale=0.5, size=n) > 0).astype(int))
    weight_source = pd.DataFrame(
        {
            "volatility_20": rng.uniform(size=n),
            "signal_strength": rng.normal(size=n),
        }
    )

    model = CatBoostMetaModel(model_path="tmp/test_wf_parallel_model.cbm")
    train_idx = np.arange(0, 300)
    test_idx = np.arange(300, 400)

    # Same fold, same seed (split_id=1), different per-fold thread counts.
    _, preds_single, metric_single = model._fit_walk_forward_split(
        1, train_idx, test_idx, x, y, weight_source, fold_thread_count=1
    )
    _, preds_multi, metric_multi = model._fit_walk_forward_split(
        1, train_idx, test_idx, x, y, weight_source, fold_thread_count=4
    )

    assert preds_single == pytest.approx(preds_multi, abs=1e-9)
    assert metric_single["accuracy"] == pytest.approx(metric_multi["accuracy"], abs=1e-12)


@pytest.mark.heavy
def test_degenerate_fold_is_skipped_like_the_sequential_loop():
    # A single-class training fold must be skipped (return None), exactly as the
    # original `if y_train.nunique() < 2: continue` did.
    from ml_model import CatBoostMetaModel

    n = 200
    x = pd.DataFrame({"f0": np.linspace(0, 1, n), "f1": np.linspace(1, 0, n)})
    y = pd.Series(np.zeros(n, dtype=int))  # single class everywhere
    weight_source = pd.DataFrame(
        {"volatility_20": np.linspace(0, 1, n), "signal_strength": np.zeros(n)}
    )
    model = CatBoostMetaModel(model_path="tmp/test_wf_degenerate_model.cbm")
    result = model._fit_walk_forward_split(
        1, np.arange(0, 150), np.arange(150, 200), x, y, weight_source, fold_thread_count=1
    )
    assert result is None
