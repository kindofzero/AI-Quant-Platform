from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ui_controllers.training_queue_controller import TrainingQueueController


class Var:
    def __init__(self, value: object) -> None:
        self.value = value

    def get(self) -> object:
        return self.value

    def set(self, value: object) -> None:
        self.value = value


class FakeGui:
    stack_scenario_lookup = {"safe": object(), "balanced": object()}

    def __init__(self) -> None:
        self.stack_scenarios = [SimpleNamespace(key="safe"), SimpleNamespace(key="balanced")]
        self.stack_scenario_var = Var("safe")
        self.night_queue_rows_config = [
            {
                "enabled": Var(True),
                "force_resume": Var(False),
                "scenario": Var("safe"),
                "layers": {
                    "enable_tcn_layer": Var(True),
                    "enable_mamba_layer": Var(False),
                },
            },
            {
                "enabled": Var(False),
                "force_resume": Var(True),
                "scenario": Var("balanced"),
                "layers": {"enable_tft_layer": Var(True)},
            },
            {
                "enabled": Var(True),
                "force_resume": Var(True),
                "scenario": Var("missing"),
                "layers": {"enable_tft_layer": Var(True)},
            },
        ]


def main() -> None:
    controller = TrainingQueueController(FakeGui())
    batches = controller._night_training_batches()
    assert "batch_1_top5" in batches, batches.keys()
    assert len(controller._available_night_batch_rows("batch_1_top5")) == 5
    fallback_rows = controller._available_night_batch_rows("missing")
    assert len(fallback_rows) == 5 and all(row["enabled"] is False for row in fallback_rows), fallback_rows
    assert controller._format_eta_seconds(0) == "00:00"
    assert controller._format_eta_seconds(65) == "01:05"
    assert controller._format_eta_seconds(3661) == "01:01:01"
    queue = controller._collect_night_training_queue()
    assert queue == [
        {
            "index": 1,
            "scenario": "safe",
            "additions": ["enable_tcn_layer"],
            "force_resume": False,
        }
    ], queue
    print("training queue controller smoke tests: ok")


if __name__ == "__main__":
    main()
