"""Measure the uplift from probability calibration (Roadmap Step 3.1).

`CatBoostMetaModel` can fit an isotonic/Platt map on out-of-fold walk-forward
predictions so `catboost_probability` reflects true outcome frequencies. Better
calibrated probabilities => better position sizing and threshold behaviour.

This driver quantifies the gain on a *real* enriched frame, leakage-free, using
the model's own expanding-window walk-forward (the same OOS predictions the live
calibrator is fit on):

  1. build the enriched frame once (raw OHLCV -> FeaturePipeline.build);
  2. run `walk_forward_predict` with calibration OFF, then ON (isotonic);
  3. on the out-of-sample rows compare:
       - Brier score        (lower is better — primary calibration metric)
       - log-loss           (lower is better)
       - ECE (10-bin)       (lower is better — expected calibration error)
       - ROC-AUC            (ranking; isotonic is monotone so this should barely move)
       - capped-Kelly log-growth proxy for position sizing (higher is better).

This is the probability-quality + sizing uplift. It is the leakage-free,
self-contained signal for "does calibration help" and is cheap to run.

  NOTE — full equity-curve uplift: to also see calibration in a real backtest,
  train a model with `calibrate_probabilities=True` and run the standard
  backtester (calibration changes only the probability magnitudes that feed
  sizing/thresholds, not the ranking). That requires the full app + a trained
  stack and is the heavier follow-up; this driver is the fast proxy.

RUN AT IDLE ONLY. CatBoost fits many folds twice and competes with live training
for CPU. Do not launch while training is in progress.

Usage:
    py -3 tools/measure_calibration_uplift.py
    py -3 tools/measure_calibration_uplift.py --dataset cache/BTCUSD_M15.csv --method isotonic
    py -3 tools/measure_calibration_uplift.py --splits 6 --kelly-cap 0.25

Exit code 0 always (it reports, it does not gate). Read the verdict line.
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
    for candidate in ("cache/BTCUSD_M15.csv", "cache/BTCUSD_H1.parquet", "cache/BTCUSD_H1.csv"):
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
    toggles = LayerToggleConfig()
    pipeline = FeaturePipeline(toggles, FeatureSelectionConfig(), GannResearchConfig())
    return pipeline.build(df).frame


def _brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def _log_loss(p: np.ndarray, y: np.ndarray) -> float:
    eps = 1e-12
    pc = np.clip(p, eps, 1 - eps)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def _ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    total = len(p)
    ece = 0.0
    for b in range(bins):
        mask = idx == b
        n = int(mask.sum())
        if n == 0:
            continue
        ece += (n / total) * abs(p[mask].mean() - y[mask].mean())
    return float(ece)


def _kelly_log_growth(p: np.ndarray, y: np.ndarray, cap: float) -> float:
    """Mean log-growth of a capped-Kelly stake on a 1:1 meta-label bet.

    Stake fraction f = clip(2p-1, -cap, cap). A correct meta-label (y=1) returns
    +f, an incorrect one (y=0) returns -f. Better-calibrated p sizes bets more
    profitably, so a higher mean log-growth is the sizing-quality signal.
    """
    f = np.clip(2.0 * p - 1.0, -cap, cap)
    growth = np.where(y == 1, np.log1p(f), np.log1p(-f))
    return float(np.mean(growth))


def _evaluate(label: str, p: np.ndarray, y: np.ndarray, kelly_cap: float) -> dict:
    try:
        from sklearn.metrics import roc_auc_score

        auc = float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan")
    except Exception:
        auc = float("nan")
    return {
        "label": label,
        "n": int(len(p)),
        "brier": _brier(p, y),
        "log_loss": _log_loss(p, y),
        "ece": _ece(p, y),
        "auc": auc,
        "kelly_log_growth": _kelly_log_growth(p, y, kelly_cap),
        "mean_prob": float(np.mean(p)),
    }


def _oos_index(model, frame: pd.DataFrame):
    """Reproduce the exact out-of-sample index the walk-forward predicts on."""
    x, y, _ = model._prepare_labeled_dataset(frame)
    if x.empty or y.nunique() < 2:
        return None, None
    splits = model.purged_walk_forward_splits(len(x))
    if not splits:
        return None, None
    positions = sorted({int(i) for _, test_idx in splits for i in test_idx})
    oos_index = x.index[positions]
    return oos_index, y.loc[oos_index].to_numpy(dtype=int)


def main() -> int:
    parser = argparse.ArgumentParser(description="Probability-calibration uplift (Roadmap 3.1)")
    parser.add_argument("--dataset", type=str, default=None, help="OHLCV csv/parquet; defaults to a cache/ file")
    parser.add_argument("--splits", type=int, default=5, help="walk_forward_splits (default 5)")
    parser.add_argument("--method", type=str, default="isotonic", choices=["isotonic", "platt"])
    parser.add_argument("--kelly-cap", type=float, default=0.25, help="max stake fraction for the sizing proxy")
    parser.add_argument("--rows", type=int, default=0, help="optional cap on number of bars (0 = all)")
    args = parser.parse_args()

    print("=" * 72)
    print("Calibration uplift (Roadmap 3.1) — RUN AT IDLE ONLY (uses all cores)")
    print("=" * 72)

    dataset_path = Path(args.dataset).resolve() if args.dataset else _default_dataset()
    raw = _load_ohlcv(dataset_path)
    if args.rows and len(raw) > args.rows:
        raw = raw.iloc[-args.rows :]
    frame = _build_enriched_frame(raw)
    print(f"dataset       : {dataset_path}  ({len(raw)} bars)")

    from ml_model import CatBoostMetaModel

    model_off = CatBoostMetaModel(
        model_path=str(ROOT / "tmp" / "calib_uplift_off.cbm"),
        walk_forward_splits=args.splits,
        calibrate_probabilities=False,
    )
    oos_index, y = _oos_index(model_off, frame)
    if oos_index is None:
        print("\nERROR: not enough labeled walk-forward data on this dataset. "
              "Use a larger dataset or fewer --splits.")
        return 0
    print(f"OOS rows      : {len(oos_index)}  (positives {int(y.sum())} / {len(y)})")

    res_off = model_off.walk_forward_predict(frame, refit_final_model=False)
    model_on = CatBoostMetaModel(
        model_path=str(ROOT / "tmp" / "calib_uplift_on.cbm"),
        walk_forward_splits=args.splits,
        calibrate_probabilities=True,
        calibration_method=args.method,
    )
    res_on = model_on.walk_forward_predict(frame, refit_final_model=False)

    p_off = res_off.probabilities.loc[oos_index].to_numpy(dtype=float)
    p_on = res_on.probabilities.loc[oos_index].to_numpy(dtype=float)

    eval_off = _evaluate("calibration_off", p_off, y, args.kelly_cap)
    eval_on = _evaluate(f"calibration_on_{args.method}", p_on, y, args.kelly_cap)

    def _delta(key: str) -> float:
        return eval_on[key] - eval_off[key]

    print("\n  metric            OFF          ON           Δ (on-off)   better")
    print("  " + "-" * 64)
    rows = [
        ("brier", "lower"),
        ("log_loss", "lower"),
        ("ece", "lower"),
        ("auc", "higher"),
        ("kelly_log_growth", "higher"),
    ]
    for key, direction in rows:
        d = _delta(key)
        good = (d < 0) if direction == "lower" else (d > 0)
        flag = "✅" if good else ("·" if abs(d) < 1e-9 else "⚠")
        print(f"  {key:<16} {eval_off[key]:>10.5f}  {eval_on[key]:>10.5f}  {d:>+11.5f}   {direction:<6} {flag}")

    improved = (_delta("brier") < 0) and (_delta("ece") < 0)
    verdict = "calibration IMPROVES probability quality" if improved else "calibration does NOT clearly help on this dataset"

    payload = {
        "stamp": _stamp(),
        "roadmap_step": "3.1",
        "dataset": str(dataset_path),
        "bars": len(raw),
        "splits": args.splits,
        "method": args.method,
        "kelly_cap": args.kelly_cap,
        "oos_rows": int(len(oos_index)),
        "off": eval_off,
        "on": eval_on,
        "deltas": {key: _delta(key) for key, _ in rows},
        "verdict": verdict,
    }
    out_dir = ROOT / ".runtime" / "audits"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"calibration_uplift_{_stamp()}.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nreport        : {out_path}")
    print(f"VERDICT       : {verdict}")
    print("(Brier/ECE down + Kelly-growth up => enable calibrate_probabilities in the trained stack.)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
