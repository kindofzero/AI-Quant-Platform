from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import AppConfig, LayerToggleConfig, load_config, save_config
from signal_engine import SignalEngine
from training.runtime.device import resolve_torch_runtime


def _engine(config: AppConfig) -> SignalEngine:
    engine = SignalEngine.__new__(SignalEngine)
    engine.config = config
    engine.layer_toggles = LayerToggleConfig()
    engine._timeframe_context = {}
    return engine


def smoke_config_load() -> None:
    config = load_config(ROOT / "config.json")
    assert hasattr(config, "top_down_gate_enabled")
    assert hasattr(config, "ensemble_uncertainty_filter_enabled")


def smoke_config_save_persists_runtime_guards() -> None:
    target = ROOT / ".runtime" / "tests" / "smoke_config_runtime_guards.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    config = AppConfig(
        top_down_gate_enabled=True,
        top_down_gate_mode="strict",
        ensemble_uncertainty_filter_enabled=True,
        ensemble_uncertainty_filter_max_uncertainty=0.55,
    )
    save_config(config, target)
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["top_down_gate_enabled"] is True
    assert payload["top_down_gate_mode"] == "strict"
    assert payload["ensemble_uncertainty_filter_enabled"] is True
    assert float(payload["ensemble_uncertainty_filter_max_uncertainty"]) == 0.55
    target.unlink(missing_ok=True)


def smoke_windows_dataloader_guard() -> None:
    runtime = resolve_torch_runtime(requested_device="cpu", num_workers=2, persistent_workers=True)
    if sys.platform.startswith("win"):
        assert runtime.num_workers == 0
        assert runtime.prefetch_factor is None
        assert runtime.persistent_workers is False


def smoke_top_down_gate() -> None:
    idx = pd.date_range("2026-01-01", periods=3, freq="15min")
    context_idx = pd.date_range("2025-12-31", periods=3, freq="1D")
    config = AppConfig(
        top_down_gate_enabled=True,
        top_down_gate_mode="strict",
        top_down_gate_timeframes=["D1", "H4", "H1"],
        top_down_gate_min_agreement=3,
    )
    engine = _engine(config)
    engine._timeframe_context = {
        "D1": pd.DataFrame({"primary_signal": [1, 1, 1]}, index=context_idx),
        "H4": pd.DataFrame({"primary_signal": [1, 1, 1]}, index=context_idx),
        "H1": pd.DataFrame({"primary_signal": [-1, -1, -1]}, index=context_idx),
    }
    frame = pd.DataFrame({"final_signal": [1, 1, 0]}, index=idx)
    engine._apply_top_down_gate(frame)
    assert frame["final_signal"].tolist() == [0, 0, 0]
    assert frame["top_down_gate_blocked"].tolist()[:2] == [True, True]


def smoke_uncertainty_filter() -> None:
    idx = pd.date_range("2026-01-01", periods=2, freq="15min")
    config = AppConfig(
        ensemble_uncertainty_filter_enabled=True,
        ensemble_uncertainty_filter_max_uncertainty=0.60,
        ensemble_uncertainty_filter_min_components=2,
    )
    engine = _engine(config)
    frame = pd.DataFrame(
        {
            "final_signal": [1, -1],
            "model_confidence": [0.05, 0.90],
            "catboost_probability": [0.51, 0.10],
            "sequence_aligned_probability": [0.49, 0.08],
        },
        index=idx,
    )
    engine.layer_toggles.enable_sequence_models = True
    engine._apply_ensemble_uncertainty_filter(frame)
    assert bool(frame["ensemble_uncertainty_filter_blocked"].iloc[0]) is True
    assert int(frame["final_signal"].iloc[0]) == 0
    assert int(frame["final_signal"].iloc[1]) == -1


def main() -> int:
    smoke_config_load()
    smoke_config_save_persists_runtime_guards()
    smoke_windows_dataloader_guard()
    smoke_top_down_gate()
    smoke_uncertainty_filter()
    print("runtime guard smoke tests: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
