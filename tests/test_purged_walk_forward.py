"""Tests for purged walk-forward splitting.

Covers audit finding C6: the embargo between train and test must cover the
triple-barrier label horizon (``holding_period``), otherwise a training row's
forward-looking label peeks into the test window.

- The standalone ``PurgedWalkForwardSplitter`` class is tested lightweight.
- The model method ``CatBoostMetaModel.purged_walk_forward_splits`` (the one
  actually used during walk-forward) is tested under the ``heavy`` marker
  because importing ``ml_model`` pulls catboost.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from datasets.splits.purged_walk_forward import PurgedWalkForwardSplitter


def test_standalone_splitter_has_no_train_test_overlap_and_respects_embargo():
    splitter = PurgedWalkForwardSplitter(walk_forward_splits=4, embargo_bars=15, min_train_size=80, min_test_size=20)
    index = pd.RangeIndex(1000)
    splits = splitter.split(index)
    assert splits, "expected at least one split for 1000 samples"
    for train_idx, test_idx in splits:
        assert set(train_idx).isdisjoint(set(test_idx)), "train and test must not overlap"
        gap = int(test_idx[0]) - int(train_idx[-1]) - 1
        assert gap >= splitter.embargo_bars, f"embargo gap {gap} < {splitter.embargo_bars}"


def test_standalone_splitter_returns_empty_when_too_few_samples():
    splitter = PurgedWalkForwardSplitter(walk_forward_splits=5)
    assert splitter.split(pd.RangeIndex(3)) == []


@pytest.mark.heavy
def test_model_embargo_covers_label_horizon():
    # C6: even with a small configured embargo, the effective embargo must be
    # at least the triple-barrier holding period.
    from ml_model import CatBoostMetaModel

    model = CatBoostMetaModel(
        model_path="tmp/test_c6_model.cbm",
        holding_period=10,
        embargo_bars=2,  # deliberately smaller than holding_period
        walk_forward_splits=3,
    )
    splits = model.purged_walk_forward_splits(1000)
    assert splits, "expected splits for 1000 samples"
    for train_idx, test_idx in splits:
        gap = int(test_idx[0]) - int(train_idx[-1]) - 1
        assert gap >= model.holding_period, f"embargo gap {gap} < holding_period {model.holding_period}"
        assert np.intersect1d(train_idx, test_idx).size == 0
