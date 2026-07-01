# -*- coding: utf-8 -*-
"""Regression test: feature-contract drift must not abort model-stack training.

Reproduces the production failure `Model-stack training failed:
['mfi_14', 'obv', 'obv_roc_10', 'cci_20']` where a reused/saved feature contract
lists columns whose builder group (money_flow_stack) is disabled in the current
run, so they are absent from the active feature frame. The strict selectors must
degrade gracefully (drop stale / fill neutral) instead of raising KeyError.

Run:  python tools/test_feature_contract_drift.py
"""
import sys, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from labeling.meta_labeling import MetaLabelingDatasetBuilder
from ml_model import CatBoostMetaModel
from models.sequence.lstm_model import SequenceWindowBuilder

MONEY = ["mfi_14", "obv", "obv_roc_10", "cci_20"]
CONTRACT = ["ret_1", "volatility_20"] + MONEY

def _frame(n=160, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "ret_1": rng.normal(size=n),
        "volatility_20": rng.random(n),
        "signal_strength": rng.normal(size=n),
        "close": 2000 + rng.normal(size=n).cumsum(),
        "meta_label": rng.integers(0, 2, n),
    })

def main() -> int:
    frame = _frame()
    results = {}

    # 1) Baseline: the raw selector raises the exact production KeyError.
    try:
        frame.dropna(subset=CONTRACT + ["meta_label"])
        results["baseline_raises"] = False
    except KeyError:
        results["baseline_raises"] = True

    # 2) MetaLabelingDatasetBuilder.build must not raise.
    try:
        art = MetaLabelingDatasetBuilder(list(CONTRACT)).build(frame)
        results["meta_labeling"] = len(art.labels) > 0
    except Exception:
        traceback.print_exc(); results["meta_labeling"] = False

    # 3) CatBoostMetaModel._reconcile_feature_columns drops stale columns.
    class _Log:
        def warning(self, *a):
            pass
    class _Stub:
        feature_columns = list(CONTRACT)
        logger = _Log()
    present = CatBoostMetaModel._reconcile_feature_columns(_Stub(), frame)
    results["reconcile"] = all(c not in present for c in MONEY) and "ret_1" in present

    # 4) SequenceWindowBuilder._base_dataset (xLSTM/Chronos/TCN/PatchTST path).
    class _Cfg:
        target_column = "meta_label"
        sequence_length = 8
    class _SeqStub:
        config = _Cfg()
    try:
        out = SequenceWindowBuilder._base_dataset(_SeqStub(), frame, list(CONTRACT))
        _ = out[CONTRACT]  # previously crashed
        results["sequence_builder"] = all(c in out.columns for c in MONEY)
    except Exception:
        traceback.print_exc(); results["sequence_builder"] = False

    ok = all(results.values())
    for k, v in results.items():
        print(f"  {k}: {'PASS' if v else 'FAIL'}")
    print("VERDICT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())