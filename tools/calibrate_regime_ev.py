from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


TRADE_FILE_RE = re.compile(
    r"^backtest_(?P<model_id>M\d+)_(?P<ev_mode>evon|evoff)_(?P<family>.+)_(?P<symbol>[A-Z0-9]+)_(?P<timeframe>[A-Z0-9]+)_(?P<start>\d{8})_(?P<end>\d{8})_trades\.csv$"
)


@dataclass(slots=True)
class CalibrationResult:
    run_id: str
    dataset_path: str
    model_path: str
    report_path: str
    summary_path: str
    row_count: int
    feature_count: int
    fold_count: int


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_trade_file(path: Path) -> dict[str, str] | None:
    match = TRADE_FILE_RE.match(path.name)
    if not match:
        return None
    payload = match.groupdict()
    payload["month"] = f"{payload['start'][:4]}-{payload['start'][4:6]}"
    return payload


def _load_trade_dataset(root: Path, pattern: str, ev_mode: str) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in sorted((root / "outputs").glob(pattern)):
        meta = _parse_trade_file(path)
        if not meta or meta["ev_mode"] != ev_mode:
            continue
        frame = pd.read_csv(path)
        if frame.empty:
            continue
        for key, value in meta.items():
            frame[key] = value
        frame["source_path"] = str(path.resolve())
        frames.append(frame)
    if not frames:
        return pd.DataFrame()
    dataset = pd.concat(frames, ignore_index=True, sort=False)
    dataset["side_sign"] = np.where(dataset["side"].astype(str).str.upper() == "BUY", 1.0, -1.0)
    for column in ("pnl", "units", "entry_atr", "entry_price", "exit_price"):
        dataset[column] = pd.to_numeric(dataset.get(column), errors="coerce")
    atr_dollar = dataset["units"].abs() * dataset["entry_atr"].abs()
    dataset["target_return_atr"] = np.where(atr_dollar > 0, dataset["pnl"] / atr_dollar, np.nan)
    dataset["target_directional_move_atr"] = np.where(
        dataset["entry_atr"].abs() > 0,
        dataset["side_sign"] * (dataset["exit_price"] - dataset["entry_price"]) / dataset["entry_atr"].abs(),
        np.nan,
    )
    dataset["target_win"] = (dataset["pnl"] > 0).astype(float)
    dataset = dataset.replace([np.inf, -np.inf], np.nan).dropna(subset=["target_return_atr"])
    return dataset


def _feature_columns(dataset: pd.DataFrame) -> tuple[list[str], list[str]]:
    excluded = {
        "pnl",
        "equity",
        "target_return_atr",
        "target_directional_move_atr",
        "target_win",
        "entry_time",
        "exit_time",
        "source_path",
        "start",
        "end",
    }
    categorical = [
        column
        for column in ["model_id", "family", "symbol", "timeframe", "side", "month", "entry_market_regime", "entry_regime_ml_label", "entry_unsupervised_regime_label", "exit_reason"]
        if column in dataset.columns
    ]
    numeric = []
    for column in dataset.columns:
        if column in excluded or column in categorical:
            continue
        if column.startswith("entry_") or column in {"side_sign"}:
            numeric_value = pd.to_numeric(dataset[column], errors="coerce")
            if numeric_value.notna().sum() >= max(20, int(len(dataset) * 0.05)):
                numeric.append(column)
    return numeric, categorical


def _build_model(numeric: list[str], categorical: list[str]) -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imputer", SimpleImputer(strategy="median"))]), numeric),
            ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), categorical),
        ],
        remainder="drop",
    )
    regressor = GradientBoostingRegressor(
        n_estimators=220,
        learning_rate=0.035,
        max_depth=2,
        min_samples_leaf=20,
        subsample=0.85,
        random_state=42,
    )
    return Pipeline([("preprocess", preprocessor), ("model", regressor)])


def _fold_metrics(dataset: pd.DataFrame, numeric: list[str], categorical: list[str]) -> list[dict[str, Any]]:
    features = numeric + categorical
    folds: list[dict[str, Any]] = []
    for month in sorted(dataset["month"].dropna().astype(str).unique()):
        train = dataset.loc[dataset["month"].astype(str) != month].copy()
        test = dataset.loc[dataset["month"].astype(str) == month].copy()
        if len(train) < 100 or len(test) < 20:
            continue
        model = _build_model(numeric, categorical)
        model.fit(train[features], train["target_return_atr"])
        pred = pd.Series(model.predict(test[features]), index=test.index)
        target = test["target_return_atr"].astype(float)
        gate = pred > 0.0
        top_quantile = pred >= pred.quantile(0.70)
        folds.append(
            {
                "month": month,
                "train_rows": int(len(train)),
                "test_rows": int(len(test)),
                "mae": float(mean_absolute_error(target, pred)),
                "rmse": float(mean_squared_error(target, pred) ** 0.5),
                "spearman": float(pd.DataFrame({"target": target, "pred": pred}).corr(method="spearman").iloc[0, 1]),
                "baseline_mean_return_atr": float(target.mean()),
                "pred_positive_coverage": float(gate.mean()),
                "pred_positive_mean_return_atr": float(target.loc[gate].mean()) if gate.any() else 0.0,
                "pred_positive_sum_pnl": float(test.loc[gate, "pnl"].sum()) if gate.any() else 0.0,
                "all_sum_pnl": float(test["pnl"].sum()),
                "top30_coverage": float(top_quantile.mean()),
                "top30_mean_return_atr": float(target.loc[top_quantile].mean()) if top_quantile.any() else 0.0,
                "top30_sum_pnl": float(test.loc[top_quantile, "pnl"].sum()) if top_quantile.any() else 0.0,
            }
        )
    return folds


def _feature_importance(model: Pipeline, numeric: list[str], categorical: list[str]) -> list[dict[str, Any]]:
    preprocessor = model.named_steps["preprocess"]
    names = list(preprocessor.get_feature_names_out())
    importances = list(model.named_steps["model"].feature_importances_)
    rows = [
        {"feature": name.replace("num__", "").replace("cat__", ""), "importance": float(value)}
        for name, value in zip(names, importances)
    ]
    rows.sort(key=lambda item: item["importance"], reverse=True)
    return rows[:40]


def calibrate(args: argparse.Namespace) -> CalibrationResult:
    root = Path(args.root).resolve()
    run_id = f"regime_ev_calibrator_{datetime.now().strftime('%Y%m%dT%H%M%S')}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset = _load_trade_dataset(root, args.pattern, args.ev_mode)
    if dataset.empty:
        raise ValueError("No trade rows found for calibration.")
    numeric, categorical = _feature_columns(dataset)
    if not numeric and not categorical:
        raise ValueError("No usable calibration features found.")
    features = numeric + categorical
    folds = _fold_metrics(dataset, numeric, categorical)
    model = _build_model(numeric, categorical)
    model.fit(dataset[features], dataset["target_return_atr"])

    dataset_path = output_dir / "trade_level_dataset.csv"
    model_path = output_dir / "regime_ev_calibrator.joblib"
    summary_path = output_dir / "summary.json"
    report_path = output_dir / "REPORT.md"
    predictions = pd.Series(model.predict(dataset[features]), index=dataset.index)
    dataset["predicted_ev_return_atr"] = predictions
    dataset["predicted_ev_gate"] = predictions > 0.0
    dataset.to_csv(dataset_path, index=False)
    joblib.dump(
        {
            "model": model,
            "numeric_features": numeric,
            "categorical_features": categorical,
            "target": "target_return_atr",
            "created_at": _utc_now(),
            "run_id": run_id,
        },
        model_path,
    )
    importance = _feature_importance(model, numeric, categorical)
    gann_features = [column for column in numeric + categorical if column.startswith("entry_gann_")]
    cowan_features = [column for column in numeric + categorical if column.startswith("entry_cowan_")]
    summary = {
        "run_id": run_id,
        "created_at": _utc_now(),
        "source_pattern": args.pattern,
        "ev_mode": args.ev_mode,
        "row_count": int(len(dataset)),
        "features": {"numeric": numeric, "categorical": categorical, "count": len(features)},
        "testable_school_factors": {
            "gann_feature_count": len(gann_features),
            "gann_features": gann_features,
            "cowan_feature_count": len(cowan_features),
            "cowan_features": cowan_features,
        },
        "folds": folds,
        "aggregate": {
            "baseline_mean_return_atr": float(dataset["target_return_atr"].mean()),
            "baseline_sum_pnl": float(dataset["pnl"].sum()),
            "pred_positive_coverage_insample": float(dataset["predicted_ev_gate"].mean()),
            "pred_positive_mean_return_atr_insample": float(dataset.loc[dataset["predicted_ev_gate"], "target_return_atr"].mean()),
            "pred_positive_sum_pnl_insample": float(dataset.loc[dataset["predicted_ev_gate"], "pnl"].sum()),
        },
        "feature_importance_top40": importance,
        "artifact_paths": {
            "dataset_path": str(dataset_path.resolve()),
            "model_path": str(model_path.resolve()),
            "report_path": str(report_path.resolve()),
        },
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        f"# Regime EV Calibrator {run_id}",
        "",
        f"Rows: {len(dataset)}",
        f"Features: {len(features)}",
        f"Target: `target_return_atr = pnl / (abs(units) * entry_atr)`",
        "",
        "## Leave-Month-Out",
        "",
        "| Month | Rows | Spearman | Baseline mean ATR | Gate coverage | Gate mean ATR | All PnL | Gated PnL | Top30 mean ATR | Top30 PnL |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for fold in folds:
        lines.append(
            f"| {fold['month']} | {fold['test_rows']} | {fold['spearman']:.3f} | {fold['baseline_mean_return_atr']:.4f} | "
            f"{fold['pred_positive_coverage']:.2%} | {fold['pred_positive_mean_return_atr']:.4f} | "
            f"{fold['all_sum_pnl']:.2f} | {fold['pred_positive_sum_pnl']:.2f} | "
            f"{fold['top30_mean_return_atr']:.4f} | {fold['top30_sum_pnl']:.2f} |"
        )
    lines += [
        "",
        "## Top Features",
        "",
        "| Feature | Importance |",
        "|---|---:|",
    ]
    for item in importance[:20]:
        lines.append(f"| `{item['feature']}` | {item['importance']:.4f} |")
    lines += [
        "",
        "## Notes",
        "",
        f"- Gann testable factors found: {len(gann_features)}.",
        f"- Cowan testable factors found: {len(cowan_features)}.",
        "- This artifact is a research calibrator. Promote to runtime only after paired Python+MT5 clean OOS ablation improves robustness.",
    ]
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return CalibrationResult(
        run_id=run_id,
        dataset_path=str(dataset_path.resolve()),
        model_path=str(model_path.resolve()),
        report_path=str(report_path.resolve()),
        summary_path=str(summary_path.resolve()),
        row_count=int(len(dataset)),
        feature_count=len(features),
        fold_count=len(folds),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Calibrate a regime-aware expected-value model from clean OOS trade rows.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--pattern", default="backtest_M00*_evoff_*_trades.csv")
    parser.add_argument("--ev-mode", choices=["evoff", "evon"], default="evoff")
    args = parser.parse_args()
    result = calibrate(args)
    print(json.dumps(asdict(result), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
