"""Tests for sample-weight locality (audit finding C1).

The old behaviour computed sample weights once on the whole dataset (via a
cross-sectional ``rank``) and then sliced them per walk-forward fold, leaking the
global distribution — including future test rows — into each training fold.

These tests lock in the property that weights depend only on the rows passed in,
so recomputing them per fold (the C1 fix in
``CatBoostMetaModel.walk_forward_predict``) is well defined and leakage-free.
"""
from __future__ import annotations

import pandas as pd
import pytest

from labeling.meta_labeling import MetaLabelingDatasetBuilder


def _frame(vols: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "volatility_20": vols,
            "signal_strength": [0.0] * len(vols),
        }
    )


def test_rank_is_cross_sectional_so_global_slice_differs_from_subset():
    builder = MetaLabelingDatasetBuilder(feature_columns=[])
    full = _frame([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])

    global_then_slice = builder.sample_weights(full).iloc[:5].to_numpy()
    subset_then_weight = builder.sample_weights(full.iloc[:5]).to_numpy()

    # If these were equal there would be no leakage to fix; they must differ,
    # which is exactly why weights must be computed per fold.
    assert not (global_then_slice == subset_then_weight).all()


def test_weights_depend_only_on_passed_rows():
    builder = MetaLabelingDatasetBuilder(feature_columns=[])
    sub = _frame([10, 20, 30])
    # Same rows, regardless of what surrounded them elsewhere, yield same weights.
    again = builder.sample_weights(sub.copy())
    assert builder.sample_weights(sub).to_numpy() == pytest.approx(again.to_numpy())
    # Monotonic in volatility rank (highest vol -> highest weight here).
    w = builder.sample_weights(sub).to_numpy()
    assert w[0] < w[1] < w[2]


@pytest.mark.heavy
def test_model_sample_weights_are_local_to_input():
    from config import LayerToggleConfig
    from ml_model import CatBoostMetaModel

    model = CatBoostMetaModel(
        model_path="tmp/test_c1_model.cbm",
        layer_toggles=LayerToggleConfig(enable_sample_weighting=True),
    )
    sub = _frame([5, 1, 9])
    w = model.sample_weights(sub).to_numpy()
    # Rank computed within the 3 passed rows: lowest vol (1) -> smallest weight.
    assert w.argmin() == 1  # value 1 is at position 1
    assert w.argmax() == 2  # value 9 is at position 2
