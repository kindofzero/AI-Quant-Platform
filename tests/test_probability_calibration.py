"""Tests for probability calibration (Roadmap Step 3.1).

``CatBoostMetaModel`` can fit an isotonic/Platt map on out-of-fold walk-forward
predictions so ``catboost_probability`` reflects true outcome frequencies (better
position sizing). The feature is **off by default** and must be a no-op then.

These lock in:
- disabled calibration is an exact identity (zero behaviour change);
- isotonic calibration lowers the Brier score on miscalibrated-but-ranked probs;
- the isotonic map is monotone (never reorders the model's ranking);
- the calibrator persists to its ``.calib.pkl`` sidecar and round-trips;
- ``_build_calibrator`` refuses to fit on too little signal.

Marked ``heavy`` because importing ``ml_model`` pulls catboost; run with the full
``py -3 -m pytest``.
"""
from __future__ import annotations

import numpy as np
import pytest


def _brier(probs: np.ndarray, labels: np.ndarray) -> float:
    return float(np.mean((np.asarray(probs, dtype=float) - labels) ** 2))


@pytest.mark.heavy
def test_disabled_calibration_is_identity():
    from ml_model import CatBoostMetaModel

    model = CatBoostMetaModel(
        model_path="tmp/test_calib_off_model.cbm", calibrate_probabilities=False
    )
    raw = np.array([0.01, 0.2, 0.5, 0.8, 0.99])
    out = model._apply_probability_calibrator(raw)
    assert out == pytest.approx(raw)


@pytest.mark.heavy
def test_isotonic_lowers_brier_on_miscalibrated_probabilities():
    from ml_model import CatBoostMetaModel

    rng = np.random.default_rng(7)
    n = 4000
    latent = rng.uniform(0.0, 1.0, size=n)
    labels = (rng.uniform(size=n) < latent).astype(int)
    # Monotone-but-miscalibrated raw scores (rank-correct, systematically off).
    raw = latent**2

    model = CatBoostMetaModel(
        model_path="tmp/test_calib_iso_model.cbm",
        calibrate_probabilities=True,
        calibration_method="isotonic",
    )
    calibrator = model._build_calibrator(raw, labels)
    assert calibrator is not None and calibrator[0] == "isotonic"
    calibrated = model._transform_with_calibrator(calibrator, raw)

    assert _brier(calibrated, labels) < _brier(raw, labels)
    # Outputs are valid probabilities.
    assert calibrated.min() >= 0.0 and calibrated.max() <= 1.0


@pytest.mark.heavy
def test_isotonic_map_is_monotone():
    from ml_model import CatBoostMetaModel

    rng = np.random.default_rng(3)
    n = 2000
    latent = rng.uniform(size=n)
    labels = (rng.uniform(size=n) < latent).astype(int)
    model = CatBoostMetaModel(
        model_path="tmp/test_calib_mono_model.cbm",
        calibrate_probabilities=True,
        calibration_method="isotonic",
    )
    calibrator = model._build_calibrator(latent, labels)
    grid = np.linspace(0.0, 1.0, 50)
    mapped = model._transform_with_calibrator(calibrator, grid)
    # Non-decreasing: calibration rescales but never reorders the ranking.
    assert np.all(np.diff(mapped) >= -1e-9)


@pytest.mark.heavy
def test_calibrator_persists_and_round_trips():
    from ml_model import CatBoostMetaModel

    rng = np.random.default_rng(11)
    n = 1500
    latent = rng.uniform(size=n)
    labels = (rng.uniform(size=n) < latent).astype(int)
    raw = latent**1.5
    path = "tmp/test_calib_persist_model.cbm"

    writer = CatBoostMetaModel(model_path=path, calibrate_probabilities=True)
    writer._probability_calibrator = writer._build_calibrator(raw, labels)
    assert writer._probability_calibrator is not None
    writer._save_calibrator()
    assert writer._calibrator_path.exists()

    reader = CatBoostMetaModel(model_path=path, calibrate_probabilities=True)
    reader._load_calibrator()
    assert reader._probability_calibrator is not None

    probe = np.array([0.05, 0.25, 0.5, 0.75, 0.95])
    assert reader._apply_probability_calibrator(probe) == pytest.approx(
        writer._apply_probability_calibrator(probe)
    )


@pytest.mark.heavy
def test_build_calibrator_refuses_insufficient_signal():
    from ml_model import CatBoostMetaModel

    model = CatBoostMetaModel(
        model_path="tmp/test_calib_refuse_model.cbm", calibrate_probabilities=True
    )
    # Too few samples.
    assert model._build_calibrator(np.linspace(0, 1, 10), np.array([0, 1] * 5)) is None
    # Single class, even with many samples.
    probs = np.linspace(0, 1, 200)
    assert model._build_calibrator(probs, np.zeros(200, dtype=int)) is None
