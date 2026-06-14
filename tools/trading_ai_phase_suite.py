from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from datasets.builders.dataset_manifest import DatasetManifest, DatasetManifestStore
from datasets.splits.purged_walk_forward import PurgedWalkForwardSplitter

try:
    from catboost import CatBoostClassifier
except Exception:
    CatBoostClassifier = None

try:
    from lightgbm import LGBMClassifier
except Exception:
    LGBMClassifier = None

from sklearn.linear_model import ElasticNet, RidgeClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


RESERVED_COLUMNS = {
    "time",
    "label",
    "target",
    "meta_label",
    "sample_weight",
    "future_return",
    "future_log_return",
    "direction",
    "realized_volatility",
    "trade_quality",
}


@dataclass(slots=True)
class PhaseSuiteConfig:
    symbol: str
    timeframe: str
    horizon: int
    neutral_atr_fraction: float
    cost_bps: float
    slippage_bps: float
    execution_delay_bars: int
    probability_threshold: float
    max_features: int
    walk_forward_splits: int
    embargo_bars: int
    min_train_size: int
    min_test_size: int


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _read_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_time_frame(path: str | Path) -> pd.DataFrame:
    frame = pd.read_parquet(path)
    if "time" in frame.columns:
        frame["time"] = pd.to_datetime(frame["time"], utc=True)
        return frame.set_index("time").sort_index()
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise ValueError(f"Parquet must contain 'time' or DatetimeIndex: {path}")
    frame.index = pd.to_datetime(frame.index, utc=True)
    return frame.sort_index()


def _load_manifest(path: str | Path) -> DatasetManifest:
    return DatasetManifestStore(PROJECT_ROOT).load(path)


def _available_training_datasets() -> dict[str, Any]:
    root = PROJECT_ROOT / "datasets" / "manifests" / "training_dataset"
    rows = []
    if root.exists():
        for path in root.glob("*.json"):
            try:
                payload = _read_json(path)
                rows.append(
                    {
                        "path": str(path.resolve()),
                        "symbol": payload.get("symbol", ""),
                        "timeframe": payload.get("timeframe", ""),
                        "bars": int(payload.get("bars", 0) or 0),
                        "created_at": payload.get("created_at", ""),
                        "feature_count": int(payload.get("notes", {}).get("feature_count", 0) or 0),
                    }
                )
            except Exception:
                continue
    symbols = sorted({row["symbol"] for row in rows if row["symbol"]})
    timeframes = sorted({row["timeframe"] for row in rows if row["timeframe"]})
    return {
        "training_dataset_count": len(rows),
        "symbols": symbols,
        "timeframes": timeframes,
        "latest": sorted(rows, key=lambda row: row.get("created_at", ""), reverse=True)[:12],
    }


def _source_primary_frame(source_manifest_path: str | Path, timeframe: str) -> pd.DataFrame:
    manifest = _load_manifest(source_manifest_path)
    tf_key = timeframe.upper()
    records = [
        record
        for record in manifest.snapshot_records
        if str(record.get("timeframe", "")).upper() == tf_key and record.get("parquet_path")
    ]
    if not records:
        records = [record for record in manifest.snapshot_records if record.get("parquet_path")]
    frames: list[pd.DataFrame] = []
    for record in records:
        try:
            frames.append(_read_time_frame(record["parquet_path"]))
        except Exception:
            continue
    if frames:
        merged = pd.concat(frames).sort_index()
        return merged.loc[~merged.index.duplicated(keep="last")]
    processed = manifest.artifacts.get("processed_parquet")
    if processed:
        return _read_time_frame(processed)
    raise ValueError(f"Cannot resolve source OHLC frame from {source_manifest_path}")


def _load_training_bundle(manifest_path: str | Path) -> tuple[DatasetManifest, pd.DataFrame, pd.Series, pd.Series]:
    manifest = _load_manifest(manifest_path)
    features_path = manifest.artifacts.get("features_parquet") or manifest.artifacts.get("processed_parquet")
    labels_path = manifest.artifacts.get("labels_parquet")
    weights_path = manifest.artifacts.get("weights_parquet")
    if not features_path:
        raise ValueError("Manifest is missing features_parquet/processed_parquet")
    features = _read_time_frame(features_path)
    if "close" not in features.columns:
        source_manifest_path = manifest.artifacts.get("source_manifest_path")
        if source_manifest_path:
            source = _source_primary_frame(source_manifest_path, manifest.timeframe)
            merge_columns = [
                column
                for column in ("open", "high", "low", "close", "volume", "spread", "real_volume")
                if column in source.columns and column not in features.columns
            ]
            features = features.join(source[merge_columns].reindex(features.index, method="nearest"), how="left")
    if labels_path:
        labels_frame = _read_time_frame(labels_path)
        label_col = "meta_label" if "meta_label" in labels_frame.columns else labels_frame.select_dtypes(include=[np.number]).columns[0]
        labels = pd.to_numeric(labels_frame[label_col], errors="coerce").reindex(features.index).fillna(0).astype(int)
    else:
        labels = pd.Series(0, index=features.index, dtype=int)
    if weights_path:
        weights_frame = _read_time_frame(weights_path)
        weight_col = "sample_weight" if "sample_weight" in weights_frame.columns else weights_frame.select_dtypes(include=[np.number]).columns[0]
        weights = pd.to_numeric(weights_frame[weight_col], errors="coerce").reindex(features.index).fillna(1.0).astype(float)
    else:
        weights = pd.Series(1.0, index=features.index, dtype=float)
    return manifest, features.sort_index(), labels.sort_index(), weights.sort_index()


def _derive_labels(frame: pd.DataFrame, config: PhaseSuiteConfig) -> pd.DataFrame:
    if "close" not in frame.columns:
        raise ValueError("Frame must contain close to derive trading labels")
    close = pd.to_numeric(frame["close"], errors="coerce").replace(0.0, np.nan).ffill()
    high = pd.to_numeric(frame.get("high", close), errors="coerce").ffill()
    low = pd.to_numeric(frame.get("low", close), errors="coerce").ffill()
    atr = pd.to_numeric(frame.get("atr", (high - low).abs()), errors="coerce").ffill().fillna((high - low).abs())
    future_close = close.shift(-config.horizon)
    future_return = ((future_close - close) / close).replace([np.inf, -np.inf], np.nan)
    future_log_return = np.log(future_close / close).replace([np.inf, -np.inf], np.nan)
    neutral = ((atr.abs() / close.abs()) * config.neutral_atr_fraction).clip(lower=0.00005).fillna(0.00005)
    direction = np.where(future_return > neutral, 2, np.where(future_return < -neutral, 0, 1))
    realized_volatility = close.pct_change().shift(-config.horizon).rolling(config.horizon).std().abs()
    total_cost = (config.cost_bps + config.slippage_bps) / 10000.0
    trade_quality = (future_return.abs() > (neutral + total_cost)).astype(int)
    labels = pd.DataFrame(
        {
            "future_return": future_return,
            "future_log_return": future_log_return,
            "direction": pd.Series(direction, index=frame.index).clip(0, 2).astype(int),
            "realized_volatility": realized_volatility,
            "trade_quality": trade_quality,
        },
        index=frame.index,
    )
    labels.iloc[-config.horizon :, labels.columns.get_loc("direction")] = 1
    labels.iloc[-config.horizon :, labels.columns.get_loc("trade_quality")] = 0
    return labels.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def _select_feature_columns(frame: pd.DataFrame, labels: pd.DataFrame, max_features: int) -> list[str]:
    numeric = frame.select_dtypes(include=[np.number]).replace([np.inf, -np.inf], np.nan)
    columns = [column for column in numeric.columns if str(column).lower() not in RESERVED_COLUMNS]
    if not columns:
        raise ValueError("No numeric feature columns found")
    variances = numeric[columns].std(numeric_only=True).fillna(0.0).sort_values(ascending=False)
    columns = [column for column in variances.index.tolist() if float(variances[column]) > 0.0]
    if max_features > 0:
        columns = columns[:max_features]
    for required in ("close", "spread", "atr"):
        if required in frame.columns and required not in columns:
            columns.append(required)
    return columns


def _leakage_scan(features: pd.DataFrame, labels: pd.DataFrame, feature_columns: list[str]) -> dict[str, Any]:
    suspicious_tokens = ("future", "target", "label", "lead", "next_", "tomorrow", "horizon", "forward")
    name_hits = [column for column in feature_columns if any(token in str(column).lower() for token in suspicious_tokens)]
    y = pd.to_numeric(labels["future_return"], errors="coerce").replace([np.inf, -np.inf], np.nan)
    corr_hits = []
    for column in feature_columns:
        series = pd.to_numeric(features[column], errors="coerce").replace([np.inf, -np.inf], np.nan)
        valid = pd.concat([series, y], axis=1).dropna()
        if len(valid) < 50 or valid.iloc[:, 0].nunique() < 2:
            continue
        corr = float(valid.iloc[:, 0].corr(valid.iloc[:, 1]))
        if np.isfinite(corr) and abs(corr) >= 0.97:
            corr_hits.append({"feature": column, "future_return_corr": corr})
    status = "review" if name_hits or corr_hits else "pass"
    return {
        "status": status,
        "name_hits": name_hits[:50],
        "high_future_return_corr": sorted(corr_hits, key=lambda item: abs(item["future_return_corr"]), reverse=True)[:20],
        "rule": "Flags suspicious names and abs(corr(feature, future_return)) >= 0.97. This is heuristic, not proof.",
    }


def _periods_per_year(timeframe: str) -> float:
    normalized = timeframe.upper()
    mapping = {
        "M1": 365.25 * 24 * 60,
        "M5": 365.25 * 24 * 12,
        "M15": 365.25 * 24 * 4,
        "M30": 365.25 * 24 * 2,
        "H1": 365.25 * 24,
        "H4": 365.25 * 6,
        "D1": 365.25,
    }
    return float(mapping.get(normalized, 365.25 * 24 * 4))


def _classes_to_position(classes: pd.Series) -> pd.Series:
    return classes.map({0: -1.0, 1: 0.0, 2: 1.0}).fillna(0.0).astype(float)


def _probabilities_to_classes(probabilities: np.ndarray, threshold: float) -> np.ndarray:
    classes = np.argmax(probabilities, axis=1).astype(int)
    max_prob = probabilities.max(axis=1)
    classes[max_prob < threshold] = 1
    return classes


def _cost_metrics(
    classes: pd.Series,
    labels: pd.DataFrame,
    *,
    timeframe: str,
    cost_bps: float,
    slippage_bps: float,
    execution_delay_bars: int,
) -> dict[str, float]:
    aligned_classes = classes.reindex(labels.index).ffill().fillna(1).astype(int)
    position = _classes_to_position(aligned_classes).shift(max(int(execution_delay_bars), 0)).fillna(0.0)
    future_return = pd.to_numeric(labels["future_return"], errors="coerce").reindex(labels.index).fillna(0.0)
    turnover = position.diff().abs().fillna(position.abs())
    cost = turnover * ((cost_bps + slippage_bps) / 10000.0)
    pnl = (position * future_return - cost).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    active = position != 0.0
    wins = pnl[pnl > 0.0]
    losses = pnl[pnl < 0.0]
    equity = (1.0 + pnl).cumprod()
    drawdown = equity / equity.cummax().replace(0.0, np.nan) - 1.0
    std = float(pnl.std(ddof=0))
    downside = pnl[pnl < 0.0]
    downside_std = float(downside.std(ddof=0)) if len(downside) else 0.0
    annual = math.sqrt(_periods_per_year(timeframe))
    sharpe = 0.0 if std <= 1e-12 else float(pnl.mean() / std * annual)
    sortino = 0.0 if downside_std <= 1e-12 else float(pnl.mean() / downside_std * annual)
    total_return = float(equity.iloc[-1] - 1.0) if len(equity) else 0.0
    max_dd = float(drawdown.min()) if len(drawdown) else 0.0
    calmar = 0.0 if abs(max_dd) <= 1e-12 else float(total_return / abs(max_dd))
    gross_profit = float(wins.sum()) if len(wins) else 0.0
    gross_loss = float(abs(losses.sum())) if len(losses) else 0.0
    profit_factor = 0.0 if gross_loss <= 1e-12 else gross_profit / gross_loss
    direction = labels["direction"].astype(int)
    hit_mask = active & direction.isin([0, 2])
    hit_rate = float((aligned_classes[hit_mask] == direction[hit_mask]).mean()) if bool(hit_mask.any()) else 0.0
    trade_count = float(turnover.sum())
    expectancy = float(pnl[active].mean()) if bool(active.any()) else 0.0
    return {
        "net_return": total_return,
        "net_return_sum": float(pnl.sum()),
        "sharpe": sharpe,
        "sortino": sortino,
        "calmar": calmar,
        "max_drawdown": max_dd,
        "turnover": trade_count,
        "profit_factor": profit_factor,
        "hit_rate": hit_rate,
        "expectancy": expectancy,
        "active_bar_fraction": float(active.mean()) if len(active) else 0.0,
        "trade_count_proxy": trade_count,
    }


def _month_stability(classes: pd.Series, labels: pd.DataFrame, config: PhaseSuiteConfig) -> dict[str, Any]:
    rows = []
    for period, group in labels.groupby(labels.index.to_period("M")):
        group_classes = classes.reindex(group.index)
        metrics = _cost_metrics(
            group_classes,
            group,
            timeframe=config.timeframe,
            cost_bps=config.cost_bps,
            slippage_bps=config.slippage_bps,
            execution_delay_bars=config.execution_delay_bars,
        )
        rows.append({"period": str(period), **metrics})
    positive = [row for row in rows if row["net_return_sum"] > 0.0]
    return {
        "period_count": len(rows),
        "positive_period_fraction": float(len(positive) / len(rows)) if rows else 0.0,
        "worst_period": min(rows, key=lambda row: row["net_return_sum"]) if rows else {},
        "best_period": max(rows, key=lambda row: row["net_return_sum"]) if rows else {},
    }


def _fit_predict_baseline(
    model_name: str,
    x_train: pd.DataFrame,
    y_train: pd.Series,
    x_test: pd.DataFrame,
    sample_weight: pd.Series,
    threshold: float,
) -> np.ndarray:
    if model_name == "catboost":
        if CatBoostClassifier is None:
            raise RuntimeError("catboost is not installed")
        model = CatBoostClassifier(
            loss_function="MultiClass",
            eval_metric="MultiClass",
            iterations=180,
            depth=6,
            learning_rate=0.05,
            random_seed=42,
            verbose=False,
        )
        model.fit(x_train, y_train, sample_weight=sample_weight)
        return _probabilities_to_classes(model.predict_proba(x_test), threshold)
    if model_name == "lightgbm":
        if LGBMClassifier is None:
            raise RuntimeError("lightgbm is not installed")
        model = LGBMClassifier(
            objective="multiclass",
            num_class=3,
            n_estimators=180,
            learning_rate=0.05,
            max_depth=6,
            random_state=42,
            verbose=-1,
        )
        model.fit(x_train, y_train, sample_weight=sample_weight)
        return _probabilities_to_classes(model.predict_proba(x_test), threshold)
    if model_name == "ridge":
        model = make_pipeline(StandardScaler(), RidgeClassifier())
        model.fit(x_train, y_train)
        return model.predict(x_test).astype(int)
    if model_name == "elasticnet":
        regression_target = y_train.map({0: -1.0, 1: 0.0, 2: 1.0}).astype(float)
        model = make_pipeline(StandardScaler(), ElasticNet(alpha=0.0005, l1_ratio=0.35, random_state=42, max_iter=5000))
        model.fit(x_train, regression_target)
        raw = model.predict(x_test)
        return np.where(raw > 0.15, 2, np.where(raw < -0.15, 0, 1)).astype(int)
    raise ValueError(model_name)


def _naive_classes(features: pd.DataFrame, kind: str) -> pd.Series:
    source = None
    for column in ("return_3", "return_1", "log_return", "momentum_score", "mean_reversion_score"):
        if column in features.columns:
            source = pd.to_numeric(features[column], errors="coerce").fillna(0.0)
            break
    if source is None:
        source = pd.Series(0.0, index=features.index)
    if kind == "naive_momentum":
        return pd.Series(np.where(source > 0.0, 2, np.where(source < 0.0, 0, 1)), index=features.index, dtype=int)
    return pd.Series(np.where(source > 0.0, 0, np.where(source < 0.0, 2, 1)), index=features.index, dtype=int)


def _baseline_leaderboard(
    features: pd.DataFrame,
    labels: pd.DataFrame,
    weights: pd.Series,
    feature_columns: list[str],
    config: PhaseSuiteConfig,
) -> dict[str, Any]:
    splitter = PurgedWalkForwardSplitter(
        walk_forward_splits=config.walk_forward_splits,
        embargo_bars=config.embargo_bars,
        min_train_size=config.min_train_size,
        min_test_size=config.min_test_size,
    )
    splits = splitter.split(features.index)
    x = features[feature_columns].replace([np.inf, -np.inf], np.nan).ffill().bfill().fillna(0.0)
    y = labels["direction"].astype(int)
    predictions: dict[str, pd.Series] = {
        "naive_momentum": _naive_classes(features, "naive_momentum"),
        "naive_mean_reversion": _naive_classes(features, "naive_mean_reversion"),
    }
    fold_metrics: dict[str, list[dict[str, float]]] = {key: [] for key in predictions}
    for model_name in ("catboost", "lightgbm", "ridge", "elasticnet"):
        pred = pd.Series(1, index=features.index, dtype=int)
        fold_metrics[model_name] = []
        for split_id, (train_idx, test_idx) in enumerate(splits, start=1):
            x_train = x.iloc[train_idx]
            y_train = y.iloc[train_idx]
            x_test = x.iloc[test_idx]
            y_test = y.iloc[test_idx]
            if y_train.nunique() < 2 or x_test.empty:
                continue
            try:
                classes = _fit_predict_baseline(
                    model_name,
                    x_train,
                    y_train,
                    x_test,
                    weights.iloc[train_idx],
                    config.probability_threshold,
                )
            except Exception as exc:
                fold_metrics[model_name].append({"split": float(split_id), "error": str(exc)[:160]})
                continue
            pred.iloc[test_idx] = classes
            accuracy = float((classes == y_test.to_numpy()).mean())
            fold_metrics[model_name].append({"split": float(split_id), "accuracy": accuracy, "samples": float(len(test_idx))})
        predictions[model_name] = pred
    leaderboard = []
    for model_name, classes in predictions.items():
        metrics = _cost_metrics(
            classes,
            labels,
            timeframe=config.timeframe,
            cost_bps=config.cost_bps,
            slippage_bps=config.slippage_bps,
            execution_delay_bars=config.execution_delay_bars,
        )
        leaderboard.append(
            {
                "model": model_name,
                **metrics,
                "folds": fold_metrics.get(model_name, []),
                "stability": _month_stability(classes, labels, config),
            }
        )
    leaderboard = sorted(leaderboard, key=lambda row: (row["sharpe"], row["net_return_sum"]), reverse=True)
    return {
        "split_count": len(splits),
        "leaderboard": leaderboard,
    }


def _phase_readiness(report: dict[str, Any]) -> dict[str, Any]:
    baseline = report["phase3_baselines"]["leaderboard"]
    best = baseline[0] if baseline else {}
    leakage_ok = report["phase0_audit"]["leakage_scan"]["status"] == "pass"
    catboost = next((row for row in baseline if row["model"] == "catboost"), {})
    catboost_reproducible = bool(catboost.get("folds")) and all("accuracy" in fold for fold in catboost.get("folds", []))
    baseline_gate = bool(best) and best.get("profit_factor", 0.0) >= 1.0 and best.get("trade_count_proxy", 0.0) > 10
    return {
        "phase0_ready": bool(leakage_ok and catboost_reproducible),
        "phase1_ready": True,
        "phase2_ready": True,
        "phase3_ready": bool(baseline),
        "phase4_5_ready_for_full_deep_benchmark": bool(leakage_ok and report["phase2_evaluation_framework"]["split_count"] > 0),
        "phase6_ready": "foundation sources are feature-only; TimeGPT/TTM neutral until configured",
        "phase7_ensemble_gate": "research_only" if not baseline_gate else "eligible_for_research_ensemble",
        "phase8_llm_agent_gate": "auxiliary_only_no_execution",
        "phase9_paper_trading_gate": "not_ready_until_deep_or_ensemble_beats_baseline_after_costs",
        "best_baseline_model": best.get("model", ""),
        "best_baseline_sharpe": best.get("sharpe", 0.0),
        "blocking_notes": [
            note
            for note in (
                None if leakage_ok else "Leakage scan requires review.",
                None if catboost_reproducible else "CatBoost walk-forward baseline did not fully reproduce.",
                None if baseline_gate else "No baseline passed minimum profitability/trade evidence gate.",
            )
            if note
        ],
    }


def run(args: argparse.Namespace) -> Path:
    manifest, features, legacy_labels, weights = _load_training_bundle(args.manifest)
    config = PhaseSuiteConfig(
        symbol=args.symbol or manifest.symbol,
        timeframe=args.timeframe or manifest.timeframe,
        horizon=args.horizon,
        neutral_atr_fraction=args.neutral_atr_fraction,
        cost_bps=args.cost_bps,
        slippage_bps=args.slippage_bps,
        execution_delay_bars=args.execution_delay_bars,
        probability_threshold=args.probability_threshold,
        max_features=args.max_features,
        walk_forward_splits=args.walk_forward_splits,
        embargo_bars=args.embargo_bars,
        min_train_size=args.min_train_size,
        min_test_size=args.min_test_size,
    )
    derived_labels = _derive_labels(features, config)
    feature_columns = _select_feature_columns(features, derived_labels, config.max_features)
    leakage = _leakage_scan(features, derived_labels, feature_columns)
    labels_dir = PROJECT_ROOT / "datasets" / "processed" / "research_labels"
    labels_dir.mkdir(parents=True, exist_ok=True)
    label_path = labels_dir / f"{config.symbol}_{config.timeframe}_h{config.horizon}_labels_{_utc_stamp()}.parquet"
    derived_labels.reset_index(names="time").to_parquet(label_path, index=False)
    baseline_result = _baseline_leaderboard(features, derived_labels, weights, feature_columns, config)
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "config": asdict(config),
        "phase0_audit": {
            "available_training_datasets": _available_training_datasets(),
            "manifest_path": str(Path(args.manifest).resolve()),
            "manifest_type": manifest.manifest_type,
            "symbol": manifest.symbol,
            "timeframe": manifest.timeframe,
            "bars": int(manifest.bars),
            "feature_shape": [int(features.shape[0]), int(features.shape[1])],
            "legacy_label_distribution": {str(k): int(v) for k, v in legacy_labels.value_counts().sort_index().items()},
            "weight_summary": {
                "min": float(weights.min()),
                "mean": float(weights.mean()),
                "max": float(weights.max()),
            },
            "feature_columns_used": feature_columns,
            "leakage_scan": leakage,
        },
        "phase1_labels": {
            "label_path": str(label_path.resolve()),
            "columns": list(derived_labels.columns),
            "direction_distribution": {str(k): int(v) for k, v in derived_labels["direction"].value_counts().sort_index().items()},
            "trade_quality_distribution": {str(k): int(v) for k, v in derived_labels["trade_quality"].value_counts().sort_index().items()},
            "future_return_summary": {
                "min": float(derived_labels["future_return"].min()),
                "mean": float(derived_labels["future_return"].mean()),
                "max": float(derived_labels["future_return"].max()),
            },
            "realized_volatility_summary": {
                "min": float(derived_labels["realized_volatility"].min()),
                "mean": float(derived_labels["realized_volatility"].mean()),
                "max": float(derived_labels["realized_volatility"].max()),
            },
        },
        "phase2_evaluation_framework": {
            "split_count": int(baseline_result["split_count"]),
            "walk_forward_splits": config.walk_forward_splits,
            "embargo_bars": config.embargo_bars,
            "cost_bps": config.cost_bps,
            "slippage_bps": config.slippage_bps,
            "execution_delay_bars": config.execution_delay_bars,
            "metrics": [
                "net_return",
                "sharpe",
                "sortino",
                "calmar",
                "max_drawdown",
                "turnover",
                "profit_factor",
                "hit_rate",
                "expectancy",
                "monthly_stability",
            ],
        },
        "phase3_baselines": baseline_result,
        "phase4_5_deep_sequence": {
            "implemented_architectures": ["slstm", "vlstm", "patchtst", "tft", "gru", "mamba"],
            "runner": str((PROJECT_ROOT / "tools" / "deep_sequence_research_runner.py").resolve()),
            "recommended_command": (
                "python tools\\deep_sequence_research_runner.py "
                f"--manifest {Path(args.manifest)} --symbol {config.symbol} --timeframe {config.timeframe} "
                "--architectures slstm,vlstm,patchtst,tft --sequence-length 96 --horizon "
                f"{config.horizon} --epochs 8 --max-features 96 --cost-bps {config.cost_bps}"
            ),
        },
        "phase6_foundation": {
            "allowed_role": "auxiliary_features_only",
            "sources": ["timesfm", "chronos", "chronos2", "moirai", "timegpt", "ttm"],
            "timegpt_ttm_status": "neutral extension points until API/runtime configured",
        },
        "phase7_ensemble": {
            "design": ["tabular_baseline", "vlstm_temporal_state", "patchtst_tft_multi_horizon", "volatility_regime_filter", "meta_trade_no_trade_size"],
            "promotion_rule": "ensemble must beat the best baseline after costs and drawdown checks",
        },
        "phase8_llm_agents": {
            "allowed_roles": ["news_sentiment", "macro_event_classification", "risk_explanation", "anomaly_monitoring", "research_hypotheses"],
            "forbidden_roles": ["direct_execution", "risk_limit_changes", "uncontrolled_backtest_optimization"],
        },
        "phase9_paper_trading": {
            "required_before_demo": ["python_mt5_parity", "latency_logging", "signal_drift_monitoring", "feature_drift_monitoring", "confidence_calibration", "daily_report", "kill_switch"],
            "kill_switches": ["max_daily_loss", "max_drawdown", "spread_spike", "latency_spike"],
        },
    }
    report["readiness"] = _phase_readiness(report)
    report_dir = PROJECT_ROOT / "research" / "reports" / "phase_suite"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"{config.symbol}_{config.timeframe}_phase_suite_{_utc_stamp()}.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"status": "done", "report_path": str(report_path.resolve()), "best_baseline": report["readiness"]["best_baseline_model"]}, indent=2))
    return report_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run phases 0-3 and readiness gates for the trading AI stack.")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--symbol", default="")
    parser.add_argument("--timeframe", default="")
    parser.add_argument("--horizon", type=int, default=3)
    parser.add_argument("--neutral-atr-fraction", type=float, default=0.35)
    parser.add_argument("--cost-bps", type=float, default=2.5)
    parser.add_argument("--slippage-bps", type=float, default=1.0)
    parser.add_argument("--execution-delay-bars", type=int, default=1)
    parser.add_argument("--probability-threshold", type=float, default=0.57)
    parser.add_argument("--max-features", type=int, default=96)
    parser.add_argument("--walk-forward-splits", type=int, default=5)
    parser.add_argument("--embargo-bars", type=int, default=12)
    parser.add_argument("--min-train-size", type=int, default=400)
    parser.add_argument("--min-test-size", type=int, default=120)
    return parser


if __name__ == "__main__":
    run(build_parser().parse_args())
