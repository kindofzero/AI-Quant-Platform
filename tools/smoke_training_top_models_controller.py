from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ui_controllers.training_top_models_controller import TrainingTopModelsController


class FakeGui:
    top_models_sort_column = "ai_score"
    top_models_sort_descending = True

    def _parse_tree_number(self, value: object) -> float:
        text = str(value).strip().replace("%", "")
        try:
            return float(text)
        except ValueError:
            return 0.0

    def _tree_heading_label(self, column: str) -> str:
        return column.replace("_", " ").title()

    def _canonical_stack_variant_key(self, variant: object) -> str:
        return str(variant or "").strip().lower()

    def _suggest_scenario_for_model(self, record: dict[str, object]) -> str:
        if str(record.get("stack_family", "") or "").lower() == "mamba2_ssd_lab":
            return "mamba2_ssd_ccd_lab"
        return "safe"


def main() -> None:
    controller = TrainingTopModelsController(FakeGui())
    assert controller._top_models_sort_key("ai_score", "91.5") == 91.5
    assert controller._top_models_sort_key("family", " Mamba ") == "mamba"
    assert controller._top_models_heading_text("ai_score") == "Ai Score ↓"
    verdict = controller._top_model_static_verdict("mamba_style", "mamba_style", "XAUUSD", "M15")
    assert "золота" in verdict, verdict
    scenario = controller._top_model_scenario_label(
        {
            "family": "mamba2_ssd_lab",
            "variant": "mamba2_ssd_wsl",
            "symbol": "XAUUSD",
            "timeframe": "M15",
            "trained_record": {"stack_family": "mamba2_ssd_lab"},
        }
    )
    assert scenario == "mamba2_ssd_ccd_lab", scenario
    risk_label = controller._top_model_risk_label({"risk_per_trade": 0.0125}, is_catalog_rank=False)
    assert risk_label == "1.25%", risk_label
    model_id = controller._model_display_id_from_sources(
        {"model_display_id": ""},
        {"model_number": 123},
        {"symbol": "XAUUSD"},
    )
    assert model_id == "M0123", model_id
    print("training top models controller smoke tests: ok")


if __name__ == "__main__":
    main()
