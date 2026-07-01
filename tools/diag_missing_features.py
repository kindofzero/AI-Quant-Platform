"""Diagnose which features the model expects vs what the pipeline generates."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catboost import CatBoostClassifier
from config import AppConfig, load_config
from features.feature_pipeline import FeaturePipeline, all_modular_feature_columns


def find_model_files() -> list[Path]:
    patterns = [
        "models/**/XAUUSD_M15*.cbm",
        "models/**/*XAUUSD*M15*.cbm",
    ]
    found = []
    for pat in patterns:
        found.extend(ROOT.glob(pat))
    return found


def load_model_features(model_path: Path) -> list[str]:
    model = CatBoostClassifier()
    model.load_model(str(model_path))
    names = getattr(model, "feature_names_", None) or []
    return [str(n) for n in names if str(n)]


def main():
    config = load_config(ROOT / "config.json")

    # Apply the active scenario/preset
    from layer_presets import apply_stack_scenario
    apply_stack_scenario(config, config.selected_stack_scenario)

    pipeline = FeaturePipeline(
        layer_toggles=config.layer_toggles,
        feature_selection=config.feature_selection,
        gann_config=config.gann,
    )
    pipeline_features = set(pipeline.active_feature_columns)
    all_modular = set(all_modular_feature_columns())

    models = find_model_files()
    if not models:
        print("No XAUUSD_M15 .cbm model files found under models/")
        return

    for m in models:
        print(f"\n=== Model: {m} ===")
        model_features = load_model_features(m)
        print(f"  Model expects: {len(model_features)} features")
        print(f"  Pipeline generates: {len(pipeline_features)} features")

        missing = [f for f in model_features if f not in pipeline_features]
        extra = [f for f in pipeline_features if f not in model_features]

        print(f"  Missing from pipeline: {len(missing)}")
        if missing:
            # Group by builder key
            from features.builders import get_default_feature_builders
            builders = {col: spec.key for spec in get_default_feature_builders() for col in spec.columns}
            groups: dict[str, list[str]] = {}
            for feat in missing:
                g = builders.get(feat, "unknown")
                groups.setdefault(g, []).append(feat)
            for g, feats in sorted(groups.items()):
                print(f"    [{g}] ({len(feats)}): {', '.join(feats)}")

        print(f"  Extra in pipeline: {len(extra)}")
        if extra:
            print(f"    {', '.join(extra[:20])}")

        # Also check selected_features.json
        sel_path = ROOT / "selected_features.json"
        if sel_path.exists():
            sel = json.loads(sel_path.read_text(encoding="utf-8"))
            sel_set = set(sel.get("selected_features", []))
            model_set = set(model_features)
            in_model_not_selected = model_set - sel_set
            print(f"  Model features NOT in selected_features.json: {len(in_model_not_selected)}")

    # Also dump current config state
    print(f"\n=== Config State ===")
    print(f"  disabled_groups: {list(config.feature_selection.disabled_groups)}")
    print(f"  disabled_features: {list(config.feature_selection.disabled_features)}")
    print(f"  enable_feature_pipeline: {config.layer_toggles.enable_feature_pipeline}")
    print(f"  enable_gann_layer: {config.layer_toggles.enable_gann_layer}")
    print(f"  enable_orderflow_tick_ai_layer: {config.layer_toggles.enable_orderflow_tick_ai_layer}")


if __name__ == "__main__":
    main()
