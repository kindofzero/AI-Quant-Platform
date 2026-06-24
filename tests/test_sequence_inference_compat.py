from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from models.sequence.linux_mamba3_sidecar import LinuxMamba3SequenceSidecar
from models.sequence.multi_arch_stack import MultiArchitectureSequenceStack, MultiArchStackConfig
from models.sequence.wsl_mamba2_sidecar import WSLMamba2SequenceSidecar


class _BaseWithRefitFlag:
    def __init__(self) -> None:
        self.seen_allow_refit_if_missing: bool | None = None
        self.latest_metrics = []

    def predict_probabilities(
        self,
        frame: pd.DataFrame,
        feature_columns: list[str],
        allow_refit_if_missing: bool = True,
    ) -> pd.Series:
        self.seen_allow_refit_if_missing = allow_refit_if_missing
        return pd.Series(np.full(len(frame), 0.42), index=frame.index)


class _LegacyBaseWithoutRefitFlag:
    latest_metrics = []

    def predict_probabilities(self, frame: pd.DataFrame, feature_columns: list[str]) -> pd.Series:
        return pd.Series(np.full(len(frame), 0.37), index=frame.index)


def test_mamba_sidecars_accept_refit_runtime_flag(tmp_path: Path) -> None:
    frame = pd.DataFrame({"x": [1.0, 2.0, 3.0]})

    base = _BaseWithRefitFlag()
    wsl = WSLMamba2SequenceSidecar(
        base,
        artifact_path=tmp_path / "missing.pt",
        client=object(),
        blend_weight=0.0,
    )
    result = wsl.predict_probabilities(frame, ["x"], allow_refit_if_missing=False)
    assert result.tolist() == [0.42, 0.42, 0.42]
    assert base.seen_allow_refit_if_missing is False

    legacy = LinuxMamba3SequenceSidecar(
        _LegacyBaseWithoutRefitFlag(),
        artifact_path=tmp_path / "missing.pt",
        client=object(),
        blend_weight=0.0,
    )
    assert legacy.predict_probabilities(frame, ["x"], allow_refit_if_missing=False).tolist() == [0.37, 0.37, 0.37]


def test_tft_legacy_bundle_infers_single_layer_from_state_dict() -> None:
    stack = MultiArchitectureSequenceStack(MultiArchStackConfig(num_layers=2))
    bundle = {
        "architecture": "tft",
        "state_dict": {
            "input_proj.weight": np.zeros((32, 8), dtype=np.float32),
            "temporal.weight_ih_l0": np.zeros((128, 32), dtype=np.float32),
            "temporal.weight_hh_l0": np.zeros((128, 32), dtype=np.float32),
        },
    }
    hyperparameters = stack._infer_torch_bundle_hyperparameters(bundle)
    assert hyperparameters["hidden_size"] == 32
    assert hyperparameters["num_layers"] == 1
