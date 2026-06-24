from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from orchestration import (
    BacktestOrchestrator,
    LiveOrchestrator,
    ModelCatalogOrchestrator,
    TrainingOrchestrator,
)


class _CatalogApp:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.config = SimpleNamespace(model_dir="models", model_catalog_dir="models/catalog")

    def _symbol_key(self, symbol: str) -> str:
        return symbol.replace("/", "_")

    def _artifact_family(self, stack_family: str | None = None) -> str:
        return stack_family or "current"


def test_orchestrator_proxy_state_smoke() -> None:
    app = SimpleNamespace(marker="ok", _training_stop_event=None)

    backtest = BacktestOrchestrator(app)
    assert backtest.marker == "ok"
    backtest.runtime_flag = True
    assert app.runtime_flag is True

    training = TrainingOrchestrator(app)
    training._training_stop_event = "stop"
    assert app._training_stop_event == "stop"


def test_live_trim_frame_smoke() -> None:
    app = SimpleNamespace(config=SimpleNamespace(sequence_length=8))
    orchestrator = LiveOrchestrator(app)
    frame = pd.DataFrame({"close": range(200)})

    trimmed = orchestrator._trim_live_frame(frame, limit=64)

    assert len(trimmed) == 128
    assert trimmed["close"].iloc[0] == 72


def test_model_catalog_artifact_paths_smoke(tmp_path: Path) -> None:
    orchestrator = ModelCatalogOrchestrator(_CatalogApp(tmp_path))

    paths = orchestrator._symbol_model_artifact_paths("XAU/USD", "M15", "next_gen")

    assert paths["catboost"].name == "XAU_USD_M15.cbm"
    assert paths["status"].name == "XAU_USD_M15_stack_status.json"
    assert paths["status"].parent.exists()
