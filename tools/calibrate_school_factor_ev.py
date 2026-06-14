from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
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
class SchoolEVResult:
    run_id: str
    dataset_path: str
    summary_path: str
    report_path: str
    model_path: str
    row_count: int
    school_feature_count: int
    variant_count: int
    fold_count: int


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _residual_quantiles(
    dataset: pd.DataFrame,
    predictions: pd.Series,
    *,
    group_column: str = "entry_market_regime",
) -> dict[str, Any]:
    residual_abs = (dataset["target_return_atr"].astype(float) - predictions.astype(float)).abs()
    quantiles = {f"q{int(q * 100)}": float(residual_abs.quantile(q)) for q in (0.50, 0.65, 0.80) if residual_abs.notna().any()}
    by_regime: dict[str, dict[str, float]] = {}
    if group_column in dataset.columns:
        groups = dataset[group_column].astype(str).fillna("unknown")
        for value, idx in groups.groupby(groups).groups.items():
            group_residual = residual_abs.loc[idx].dropna()
            if len(group_residual) < 50:
                continue
            by_regime[str(value)] = {
                f"q{int(q * 100)}": float(group_residual.quantile(q))
                for q in (0.50, 0.65, 0.80)
            }
    return {
        "global": quantiles,
        "by_regime": by_regime,
        "group_column": group_column,
    }


def _parse_trade_file(path: Path) -> dict[str, str]:
    match = TRADE_FILE_RE.match(path.name)
    if not match:
        return {}
    payload = match.groupdict()
    payload["month"] = f"{payload['start'][:4]}-{payload['start'][4:6]}"
    return payload


def _load_dataset(root: Path, pattern: str, ev_mode: str) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in sorted((root / "outputs").glob(pattern)):
        meta = _parse_trade_file(path)
        if ev_mode != "all" and meta and meta.get("ev_mode") != ev_mode:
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
    for column in ("pnl", "units", "entry_atr", "entry_price", "exit_price"):
        dataset[column] = pd.to_numeric(dataset.get(column), errors="coerce")
    dataset["side_sign"] = np.where(dataset.get("side", "").astype(str).str.upper() == "BUY", 1.0, -1.0)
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


def _school_numeric_columns(dataset: pd.DataFrame) -> list[str]:
    columns: list[str] = []
    for column in dataset.columns:
        name = str(column)
        if not (name.startswith("entry_gann_") or name.startswith("entry_cowan_")):
            continue
        values = pd.to_numeric(dataset[column], errors="coerce")
        if values.notna().sum() >= max(25, int(len(dataset) * 0.05)):
            columns.append(name)
    return columns


def _numeric_if_present(dataset: pd.DataFrame, columns: list[str]) -> list[str]:
    selected: list[str] = []
    for column in columns:
        if column not in dataset.columns:
            continue
        values = pd.to_numeric(dataset[column], errors="coerce")
        if values.notna().sum() >= max(25, int(len(dataset) * 0.05)):
            selected.append(column)
    return selected


def _categorical_if_present(dataset: pd.DataFrame, columns: list[str]) -> list[str]:
    return [column for column in columns if column in dataset.columns and dataset[column].notna().any()]


def _feature_variants(dataset: pd.DataFrame) -> dict[str, dict[str, list[str]]]:
    school = _school_numeric_columns(dataset)
    regime_numeric = _numeric_if_present(
        dataset,
        [
            "entry_regime_code",
            "entry_model_confidence",
            "entry_ml_probability",
            "entry_signal_strength",
            "entry_model_agreement",
            "side_sign",
        ],
    )
    regime_cats = _categorical_if_present(dataset, ["side", "entry_market_regime"])
    model_cats = _categorical_if_present(dataset, ["model_id", "family", "symbol", "timeframe", "side", "entry_market_regime"])
    return {
        "school_only": {"numeric": school, "categorical": []},
        "school_regime": {"numeric": school + regime_numeric, "categorical": regime_cats},
        "school_model_context": {"numeric": school + regime_numeric, "categorical": model_cats},
    }


def _build_model(numeric: list[str], categorical: list[str]) -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imputer", SimpleImputer(strategy="median"))]), numeric),
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical,
            ),
        ],
        remainder="drop",
    )
    regressor = GradientBoostingRegressor(
        n_estimators=260,
        learning_rate=0.03,
        max_depth=2,
        min_samples_leaf=24,
        subsample=0.82,
        random_state=42,
    )
    return Pipeline([("preprocess", preprocessor), ("model", regressor)])


def _profit_factor(pnl: pd.Series) -> float:
    values = pd.to_numeric(pnl, errors="coerce").fillna(0.0)
    gains = float(values[values > 0].sum())
    losses = float(-values[values < 0].sum())
    if losses <= 0:
        return float("inf") if gains > 0 else 0.0
    return gains / losses


def _gate_metrics(test: pd.DataFrame, target: pd.Series, gate: pd.Series) -> dict[str, Any]:
    gate = gate.reindex(test.index).fillna(False).astype(bool)
    selected = test.loc[gate]
    selected_target = target.loc[gate]
    return {
        "coverage": float(gate.mean()) if len(gate) else 0.0,
        "trades": int(gate.sum()),
        "mean_return_atr": float(selected_target.mean()) if selected_target.notna().any() else 0.0,
        "median_return_atr": float(selected_target.median()) if selected_target.notna().any() else 0.0,
        "sum_pnl": float(pd.to_numeric(selected.get("pnl"), errors="coerce").fillna(0.0).sum()) if not selected.empty else 0.0,
        "win_rate": float(pd.to_numeric(selected.get("target_win"), errors="coerce").mean()) if not selected.empty else 0.0,
        "profit_factor": float(_profit_factor(selected.get("pnl", pd.Series(dtype=float)))) if not selected.empty else 0.0,
    }


def _fold_rows(dataset: pd.DataFrame, variant: str, numeric: list[str], categorical: list[str]) -> list[dict[str, Any]]:
    features = numeric + categorical
    rows: list[dict[str, Any]] = []
    if not features:
        return rows
    for month in sorted(dataset["month"].dropna().astype(str).unique()):
        train = dataset.loc[dataset["month"].astype(str) != month].copy()
        test = dataset.loc[dataset["month"].astype(str) == month].copy()
        if len(train) < 200 or len(test) < 40:
            continue
        model = _build_model(numeric, categorical)
        model.fit(train[features], train["target_return_atr"])
        train_pred = pd.Series(model.predict(train[features]), index=train.index)
        pred = pd.Series(model.predict(test[features]), index=test.index)
        target = test["target_return_atr"].astype(float)
        residual_abs = (train["target_return_atr"].astype(float) - train_pred).abs()
        residual_median = float(residual_abs.median()) if residual_abs.notna().any() else 0.0
        thresholds = {
            "positive": 0.0,
            "train_top40": float(max(0.0, train_pred.quantile(0.60))),
            "train_top30": float(max(0.0, train_pred.quantile(0.70))),
            "train_top20": float(max(0.0, train_pred.quantile(0.80))),
        }
        gates = {
            name: pred > threshold
            for name, threshold in thresholds.items()
        }
        gates["lcb_positive"] = (pred - residual_median) > 0.0
        gate_metrics = {name: _gate_metrics(test, target, gate) for name, gate in gates.items()}
        rows.append(
            {
                "variant": variant,
                "month": month,
                "train_rows": int(len(train)),
                "test_rows": int(len(test)),
                "feature_count": int(len(features)),
                "numeric_count": int(len(numeric)),
                "categorical_count": int(len(categorical)),
                "mae": float(mean_absolute_error(target, pred)),
                "rmse": float(mean_squared_error(target, pred) ** 0.5),
                "spearman": float(pd.DataFrame({"target": target, "pred": pred}).corr(method="spearman").iloc[0, 1]),
                "baseline": _gate_metrics(test, target, pd.Series(True, index=test.index)),
                "thresholds": {**thresholds, "residual_median": residual_median},
                "gates": gate_metrics,
            }
        )
    return rows


def _aggregate_gate_metrics(folds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for variant in sorted({str(fold["variant"]) for fold in folds}):
        subset = [fold for fold in folds if str(fold["variant"]) == variant]
        if not subset:
            continue
        gate_names = sorted({name for fold in subset for name in dict(fold.get("gates", {})).keys()})
        baseline_pnl = float(sum(float(fold["baseline"]["sum_pnl"]) for fold in subset))
        baseline_trades = int(sum(int(fold["baseline"]["trades"]) for fold in subset))
        baseline_mean = float(np.average(
            [float(fold["baseline"]["mean_return_atr"]) for fold in subset],
            weights=[max(1, int(fold["baseline"]["trades"])) for fold in subset],
        ))
        for gate_name in gate_names:
            gate_rows = [dict(fold["gates"][gate_name]) for fold in subset if gate_name in dict(fold.get("gates", {}))]
            trades = int(sum(int(row["trades"]) for row in gate_rows))
            pnl = float(sum(float(row["sum_pnl"]) for row in gate_rows))
            mean_return = float(np.average(
                [float(row["mean_return_atr"]) for row in gate_rows],
                weights=[max(1, int(row["trades"])) for row in gate_rows],
            )) if gate_rows else 0.0
            rows.append(
                {
                    "variant": variant,
                    "gate": gate_name,
                    "folds": int(len(gate_rows)),
                    "baseline_trades": baseline_trades,
                    "baseline_sum_pnl": baseline_pnl,
                    "baseline_mean_return_atr": baseline_mean,
                    "gated_trades": trades,
                    "gated_sum_pnl": pnl,
                    "gated_mean_return_atr": mean_return,
                    "coverage": float(trades / baseline_trades) if baseline_trades else 0.0,
                    "pnl_delta": pnl - baseline_pnl,
                    "mean_return_delta_atr": mean_return - baseline_mean,
                    "positive_months": int(sum(float(fold["gates"][gate_name]["sum_pnl"]) > 0.0 for fold in subset if gate_name in fold["gates"])),
                    "spearman_mean": float(np.nanmean([float(fold["spearman"]) for fold in subset])),
                }
            )
    rows.sort(key=lambda row: (row["positive_months"], row["gated_sum_pnl"], row["mean_return_delta_atr"]), reverse=True)
    return rows


def calibrate(args: argparse.Namespace) -> SchoolEVResult:
    root = Path(args.root).resolve()
    run_id = f"school_factor_ev_{datetime.now().strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset = _load_dataset(root, args.pattern, args.ev_mode)
    if dataset.empty:
        raise ValueError("No trade rows found for school-factor EV calibration.")
    variants = _feature_variants(dataset)
    school_features = _school_numeric_columns(dataset)
    if not school_features:
        raise ValueError("No entry_gann_* or entry_cowan_* numeric features found. Run OOS with --enable-school-factors first.")
    folds: list[dict[str, Any]] = []
    for variant, payload in variants.items():
        folds.extend(_fold_rows(dataset, variant, payload["numeric"], payload["categorical"]))
    aggregates = _aggregate_gate_metrics(folds)
    best = aggregates[0] if aggregates else {}

    best_variant = str(best.get("variant", "school_only") or "school_only")
    best_features = variants.get(best_variant, variants["school_only"])
    best_feature_columns = best_features["numeric"] + best_features["categorical"]
    best_model = _build_model(best_features["numeric"], best_features["categorical"])
    best_model.fit(dataset[best_feature_columns], dataset["target_return_atr"])
    insample_predictions = pd.Series(best_model.predict(dataset[best_feature_columns]), index=dataset.index)
    residual_abs = (dataset["target_return_atr"].astype(float) - insample_predictions).abs()
    residual_quantile_payload = _residual_quantiles(dataset, insample_predictions)
    operational_thresholds = {
        "positive": 0.0,
        "top40": float(max(0.0, insample_predictions.quantile(0.60))),
        "top30": float(max(0.0, insample_predictions.quantile(0.70))),
        "top20": float(max(0.0, insample_predictions.quantile(0.80))),
        "residual_median": float(residual_abs.median()) if residual_abs.notna().any() else 0.0,
        "residual_q50": float(residual_quantile_payload["global"].get("q50", 0.0)),
        "residual_q65": float(residual_quantile_payload["global"].get("q65", 0.0)),
        "residual_q80": float(residual_quantile_payload["global"].get("q80", 0.0)),
        "residual_quantiles": residual_quantile_payload,
    }

    dataset_path = output_dir / "school_factor_ev_dataset.csv"
    summary_path = output_dir / "summary.json"
    report_path = output_dir / "REPORT.md"
    model_path = output_dir / "school_factor_ev_model.joblib"
    dataset.to_csv(dataset_path, index=False)
    joblib.dump(
        {
            "model": best_model,
            "variant": best_variant,
            "numeric_features": best_features["numeric"],
            "categorical_features": best_features["categorical"],
            "target": "target_return_atr",
            "created_at": _utc_now(),
            "run_id": run_id,
            "best_aggregate": best,
            "operational_thresholds": operational_thresholds,
        },
        model_path,
    )

    summary = {
        "run_id": run_id,
        "created_at": _utc_now(),
        "source_pattern": args.pattern,
        "ev_mode": args.ev_mode,
        "row_count": int(len(dataset)),
        "school_feature_count": len(school_features),
        "school_features": school_features,
        "variants": variants,
        "folds": folds,
        "aggregates": aggregates,
        "best_candidate": best,
        "operational_thresholds": operational_thresholds,
        "promotion_assessment": _promotion_assessment(best, aggregates),
        "artifact_paths": {
            "dataset_path": str(dataset_path.resolve()),
            "summary_path": str(summary_path.resolve()),
            "report_path": str(report_path.resolve()),
            "model_path": str(model_path.resolve()),
        },
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    _write_report(report_path, summary)

    return SchoolEVResult(
        run_id=run_id,
        dataset_path=str(dataset_path.resolve()),
        summary_path=str(summary_path.resolve()),
        report_path=str(report_path.resolve()),
        model_path=str(model_path.resolve()),
        row_count=int(len(dataset)),
        school_feature_count=len(school_features),
        variant_count=len(variants),
        fold_count=len(folds),
    )


def _promotion_assessment(best: dict[str, Any], aggregates: list[dict[str, Any]]) -> dict[str, Any]:
    if not best:
        return {"status": "rejected", "reason": "no_valid_folds"}
    positive_months = int(best.get("positive_months", 0) or 0)
    coverage = float(best.get("coverage", 0.0) or 0.0)
    pnl_delta = float(best.get("pnl_delta", 0.0) or 0.0)
    mean_delta = float(best.get("mean_return_delta_atr", 0.0) or 0.0)
    if positive_months >= 3 and coverage >= 0.20 and pnl_delta > 0.0 and mean_delta > 0.02:
        return {
            "status": "candidate",
            "reason": "leave_month_out_gate_improved_pnl_and_mean_return",
            "next_step": "Run paired Python+MT5 school-factor gated replay before promotion.",
        }
    return {
        "status": "research_only",
        "reason": "edge_not_yet_stable_enough_for_execution_filter",
        "next_step": "Use factor importances/buckets for regime diagnostics, not live filtering.",
    }


def _write_report(path: Path, summary: dict[str, Any]) -> None:
    best = dict(summary.get("best_candidate", {}) or {})
    assessment = dict(summary.get("promotion_assessment", {}) or {})
    lines = [
        f"# School Factor EV {summary['run_id']}",
        "",
        f"Rows: {summary['row_count']}",
        f"School features: {summary['school_feature_count']}",
        f"Assessment: `{assessment.get('status', 'unknown')}` - {assessment.get('reason', '')}",
        "",
        "## Aggregate Gates",
        "",
        "| Variant | Gate | Coverage | Gated PnL | Baseline PnL | PnL delta | Mean ATR delta | Positive months | Spearman |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in list(summary.get("aggregates", []) or [])[:18]:
        lines.append(
            f"| `{row['variant']}` | `{row['gate']}` | {row['coverage']:.2%} | {row['gated_sum_pnl']:.2f} | "
            f"{row['baseline_sum_pnl']:.2f} | {row['pnl_delta']:.2f} | {row['mean_return_delta_atr']:.4f} | "
            f"{row['positive_months']} | {row['spearman_mean']:.3f} |"
        )
    if best:
        lines += [
            "",
            "## Best Candidate",
            "",
            f"- Variant: `{best.get('variant')}`",
            f"- Gate: `{best.get('gate')}`",
            f"- Coverage: {float(best.get('coverage', 0.0)):.2%}",
            f"- Gated PnL: {float(best.get('gated_sum_pnl', 0.0)):.2f}",
            f"- Baseline PnL: {float(best.get('baseline_sum_pnl', 0.0)):.2f}",
            f"- Positive months: {int(best.get('positive_months', 0) or 0)}",
        ]
    lines += [
        "",
        "## Artifacts",
        "",
        f"- Dataset: `{summary['artifact_paths']['dataset_path']}`",
        f"- Summary: `{summary['artifact_paths']['summary_path']}`",
        f"- Model: `{summary['artifact_paths']['model_path']}`",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Leave-month-out school-factor EV filter calibration.")
    parser.add_argument("--root", default=str(ROOT), help="Project root.")
    parser.add_argument("--pattern", default="backtest_M00*_evoff_*_M15_2026*_trades.csv", help="Glob under outputs/.")
    parser.add_argument("--ev-mode", choices=["all", "evon", "evoff"], default="evoff")
    args = parser.parse_args()
    result = calibrate(args)
    print(json.dumps(asdict(result), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
