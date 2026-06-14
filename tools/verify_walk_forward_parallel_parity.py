"""Lossless-parity check for the parallel walk-forward (Roadmap Step 2.1).

`CatBoostMetaModel.walk_forward_predict` fits its folds concurrently
(`joblib`, `backend="threading"`). The speed-up must be **lossless**: identical
out-of-sample probabilities and per-fold metrics to the original sequential loop.

This driver proves that end-to-end on a *real* enriched frame (raw OHLCV ->
`FeaturePipeline.build` -> the same labeling path the trainer uses):

  1. build the enriched frame once (deterministic);
  2. run `walk_forward_predict(refit_final_model=False)` with
     `walk_forward_parallel = True`, then again with `= False`;
  3. assert the probabilities match to < 1e-9 and every fold metric is identical.

Calibration is forced OFF so the only moving part is fold execution order.

RUN AT IDLE ONLY. It spins CatBoost across cores and competes with a live
training run for CPU. Do not launch while training is in progress.

Usage:
    py -3 tools/verify_walk_forward_parallel_parity.py
    py -3 tools/verify_walk_forward_parallel_parity.py --dataset cache/BTCUSD_M15.csv
    py -3 tools/verify_walk_forward_parallel_parity.py --splits 6 --tolerance 1e-9

Exit code 0 = lossless (parallel == sequential); 1 = mismatch / not enough data.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import FeatureSelectionConfig, GannResearchConfig, LayerToggleConfig
from features.feature_pipeline import FeaturePipeline


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _default_dataset() -> Path:
    for candidate in ("cache/BTCUSD_H1.parquet", "cache/BTCUSD_H1.csv", "cache/BTCUSD_M15.csv"):
        path = ROOT / candidate
        if path.exists():
            return path
    raise SystemExit(
        "No default dataset found under cache/. Pass --dataset <path to OHLCV csv/parquet>."
    )


def _load_ohlcv(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        df = pd.read_parquet(path)
    else:
        df = pd.read_csv(path)
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "time" in df.columns:
        df["time"] = pd.to_datetime(df["time"], utc=True, errors="coerce")
        df = df.dropna(subset=["time"]).set_index("time")
    required = {"open", "high", "low", "close"}
    missing = required - set(df.columns)
    if missing:
        raise SystemExit(f"Dataset {path} missing OHLC columns: {sorted(missing)}")
    return df.sort_index()


def _build_enriched_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Run the exact upstream the trainer uses to produce the model-ready frame."""
    toggles = LayerToggleConfig()  # legacy defaults => CatBoostMetaModel uses LEGACY_FEATURE_COLUMNS
    pipeline = FeaturePipeline(toggles, FeatureSelectionConfig(), GannResearchConfig())
    artifacts = pipeline.build(df)
    return artifacts.frame


def _run(frame: pd.DataFrame, splits: int, parallel: bool):
    # Lazy import: pulls catboost, kept out of --help.
    from ml_model import CatBoostMetaModel

    model = CatBoostMetaModel(
        model_path=str(ROOT / "tmp" / f"wf_parity_{'par' if parallel else 'seq'}.cbm"),
        walk_forward_splits=splits,
        calibrate_probabilities=False,
    )
    model.walk_forward_parallel = parallel
    result = model.walk_forward_predict(frame, refit_final_model=False)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Walk-forward parallel-vs-sequential parity check (Roadmap 2.1)")
    parser.add_argument("--dataset", type=str, default=None, help="OHLCV csv/parquet; defaults to a cache/ file")
    parser.add_argument("--splits", type=int, default=5, help="walk_forward_splits (default 5)")
    parser.add_argument("--tolerance", type=float, default=1e-9, help="max allowed abs probability diff")
    parser.add_argument("--rows", type=int, default=0, help="optional cap on number of bars (0 = all)")
    args = parser.parse_args()

    print("=" * 72)
    print("Walk-forward parallel parity (Roadmap 2.1) — RUN AT IDLE ONLY (uses all cores)")
    print("=" * 72)

    dataset_path = Path(args.dataset).resolve() if args.dataset else _default_dataset()
    raw = _load_ohlcv(dataset_path)
    if args.rows and len(raw) > args.rows:
        raw = raw.iloc[-args.rows :]
    print(f"dataset       : {dataset_path}  ({len(raw)} bars)")

    frame = _build_enriched_frame(raw)
    signal_rows = int((frame.get("primary_signal", pd.Series(dtype=float)) != 0).sum())
    print(f"enriched frame: {len(frame)} rows, {signal_rows} signal rows")

    seq = _run(frame, args.splits, parallel=False)
    par = _run(frame, args.splits, parallel=True)

    if not seq.metrics or not par.metrics:
        print("\nERROR: walk-forward produced no folds (not enough labeled data). "
              "Use a larger dataset or fewer --splits.")
        return 1

    p_seq = seq.probabilities.to_numpy(dtype=float)
    p_par = par.probabilities.to_numpy(dtype=float)
    max_abs = float(np.max(np.abs(p_seq - p_par))) if len(p_seq) == len(p_par) else float("inf")

    metrics_match = seq.metrics == par.metrics
    probs_match = max_abs <= args.tolerance and len(p_seq) == len(p_par)

    print(f"\nfolds         : seq={len(seq.metrics)}  par={len(par.metrics)}")
    print(f"max |Δprob|   : {max_abs:.3e}  (tolerance {args.tolerance:.0e})")
    print(f"metrics equal : {metrics_match}")

    payload = {
        "stamp": _stamp(),
        "roadmap_step": "2.1",
        "dataset": str(dataset_path),
        "bars": len(raw),
        "signal_rows": signal_rows,
        "splits": args.splits,
        "folds_seq": len(seq.metrics),
        "folds_par": len(par.metrics),
        "max_abs_prob_diff": max_abs,
        "tolerance": args.tolerance,
        "metrics_match": metrics_match,
        "lossless": bool(probs_match and metrics_match),
    }
    out_dir = ROOT / ".runtime" / "audits"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"wf_parallel_parity_{_stamp()}.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"report        : {out_path}")

    if payload["lossless"]:
        print("\nRESULT: ✅ LOSSLESS — parallel walk-forward matches sequential exactly.")
        return 0
    print("\nRESULT: ❌ MISMATCH — parallel path diverges from sequential. Do NOT trust the speed-up.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
