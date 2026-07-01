"""Diagnose xlstm bundle feature_columns vs pipeline features."""
from __future__ import annotations
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> None:
    config_path = ROOT / "config.json"
    with config_path.open(encoding="utf-8") as f:
        config = json.load(f)

    family = config.get("stack_family", "")
    symbol = config.get("selected_symbol", "XAUUSD")
    tf = config.get("selected_timeframe", "M15")

    bundle_dir = ROOT / "models" / "families" / family / "sequence"
    bundle_path = bundle_dir / f"{symbol}_{tf}_multi_arch_stack.pkl"
    if not bundle_path.exists():
        bundle_path = bundle_dir / f"{symbol}_{tf}.pkl"
    if not bundle_path.exists():
        print(f"Bundle not found: {bundle_path}")
        return

    with bundle_path.open("rb") as f:
        bundle = pickle.load(f)

    trained_models = bundle.get("trained_models", {})
    stack_feature_names = list(bundle.get("stack_feature_names", []))
    is_trained = bundle.get("is_trained", False)

    print(f"Family: {family} | Symbol: {symbol} | TF: {tf}")
    print(f"is_trained: {is_trained}")
    print(f"stack_feature_names: {len(stack_feature_names)}")
    print(f"Timeframes: {list(trained_models.keys())}")

    all_bundle_columns: list[str] = []
    for tf_key, architectures in trained_models.items():
        for arch, arch_bundle in (architectures or {}).items():
            fc = list(arch_bundle.get("feature_columns", []))
            input_size = arch_bundle.get("input_size", 0)
            val_acc = arch_bundle.get("validation_accuracy", 0.0)
            print(f"\n  [{tf_key}/{arch}] feature_columns={len(fc)} input_size={input_size} val_acc={val_acc:.3f}")
            if fc and not all_bundle_columns:
                all_bundle_columns = fc

    print(f"\n--- Bundle feature_columns (first trained arch) ---")
    print(f"Total: {len(all_bundle_columns)}")
    for col in all_bundle_columns:
        print(f"  {col}")

    # Pipeline features
    from features.feature_pipeline import FeaturePipeline
    from features.feature_pipeline import LEGACY_FEATURE_COLUMNS
    from config import LayerToggleConfig, FeatureSelectionConfig, GannConfig

    layer_toggles = LayerToggleConfig(**{k: v for k, v in config.get("layer_toggles", {}).items() if hasattr(LayerToggleConfig, k)})
    feature_selection = FeatureSelectionConfig(**{k: v for k, v in config.get("feature_selection", {}).items() if hasattr(FeatureSelectionConfig, k)})
    gann_config = GannConfig(**{k: v for k, v in config.get("gann", {}).items() if hasattr(GannConfig, k)})

    pipeline = FeaturePipeline(
        layer_toggles=layer_toggles,
        feature_selection=feature_selection,
        gann_config=gann_config,
    )
    pipeline_features = set(pipeline.active_feature_columns)

    print(f"\n--- Pipeline active_feature_columns ---")
    print(f"Total: {len(pipeline_features)}")

    missing = sorted(set(all_bundle_columns) - pipeline_features)
    extra = sorted(pipeline_features - set(all_bundle_columns))

    print(f"\nBundle features NOT in pipeline: {len(missing)}")
    for col in missing:
        print(f"  MISSING: {col}")

    print(f"\nPipeline features NOT in bundle: {len(extra)}")
    for col in extra:
        print(f"  EXTRA: {col}")


if __name__ == "__main__":
    main()
