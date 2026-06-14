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
from models.sequence.multi_arch_stack import MultiArchStackConfig, MultiArchitectureSequenceStack


RESERVED_FEATURE_COLUMNS = {
    "time",
    "meta_label",
    "sample_weight",
    "label",
    "target",
    "direction",
    "future_return",
}


@dataclass(slots=True)
class SequenceResearchConfig:
    symbol: str
    timeframe: str
    architectures: list[str]
    sequence_length: int = 96
    horizon: int = 3
    min_samples: int = 240
    walk_forward_splits: int = 4
    epochs: int = 8
    batch_size: int = 64
    hidden_size: int = 64
    learning_rate: float = 8e-4
    probability_threshold: float = 0.57
    max_train_samples: int = 0
    cost_bps: float = 2.5
    slippage_bps: float = 1.0
    execution_delay_bars: int = 1
    device: str = "auto"
    use_amp: bool = True
    use_xgboost_stacker: bool = True
    foundation_mode: str = "features_only"
    llm_agent_mode: str = "disabled_research_only"


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _read_time_frame(path: str | Path) -> pd.DataFrame:
    frame = pd.read_parquet(path)
    if "time" in frame.columns:
        frame["time"] = pd.to_datetime(frame["time"], utc=True)
        return frame.set_index("time").sort_index()
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise ValueError(f"Parquet file must contain a 'time' column or DatetimeIndex: {path}")
    frame.index = pd.to_datetime(frame.index, utc=True)
    return frame.sort_index()


def _load_manifest(path: str | Path) -> DatasetManifest:
    store = DatasetManifestStore(PROJECT_ROOT)
    return store.load(path)


def _source_primary_frame(source_manifest_path: str | Path, timeframe: str) -> pd.DataFrame:
    manifest = _load_manifest(source_manifest_path)
    tf_key = timeframe.upper()
    candidates = [
        record
        for record in manifest.snapshot_records
        if str(record.get("timeframe", "")).upper() == tf_key and record.get("parquet_path")
    ]
    if not candidates:
        candidates = [record for record in manifest.snapshot_records if record.get("parquet_path")]
    if candidates:
        frames = []
        for record in candidates:
            try:
                frames.append(_read_time_frame(record["parquet_path"]))
            except Exception:
                continue
        if frames:
            return pd.concat(frames).sort_index().loc[~pd.concat(frames).sort_index().index.duplicated(keep="last")]
    processed = manifest.artifacts.get("processed_parquet")
    if processed:
        return _read_time_frame(processed)
    raise ValueError(f"Could not resolve source OHLC frame from manifest: {source_manifest_path}")


def _load_training_frame(args: argparse.Namespace) -> tuple[pd.DataFrame, dict[str, Any]]:
    metadata: dict[str, Any] = {}
    if args.manifest:
        manifest = _load_manifest(args.manifest)
        metadata["manifest_path"] = str(Path(args.manifest).resolve())
        metadata["manifest_type"] = manifest.manifest_type
        metadata["manifest_artifacts"] = dict(manifest.artifacts)
        features_path = manifest.artifacts.get("features_parquet") or manifest.artifacts.get("processed_parquet")
        if not features_path:
            raise ValueError("Manifest must contain features_parquet or processed_parquet")
        frame = _read_time_frame(features_path)
        source_manifest_path = manifest.artifacts.get("source_manifest_path")
        if source_manifest_path and "close" not in frame.columns:
            source = _source_primary_frame(source_manifest_path, manifest.timeframe)
            merge_columns = [column for column in ("open", "high", "low", "close", "volume", "spread", "real_volume") if column in source.columns]
            frame = frame.join(source[merge_columns].reindex(frame.index, method="nearest"), how="left", rsuffix="_source")
        return frame, metadata

    if not args.features_parquet:
        raise ValueError("Provide --manifest or --features-parquet")
    frame = _read_time_frame(args.features_parquet)
    metadata["features_parquet"] = str(Path(args.features_parquet).resolve())
    if args.price_parquet and "close" not in frame.columns:
        source = _read_time_frame(args.price_parquet)
        merge_columns = [column for column in ("open", "high", "low", "close", "volume", "spread", "real_volume") if column in source.columns]
        frame = frame.join(source[merge_columns].reindex(frame.index, method="nearest"), how="left", rsuffix="_source")
        metadata["price_parquet"] = str(Path(args.price_parquet).resolve())
    return frame, metadata


def _select_feature_columns(frame: pd.DataFrame, limit: int) -> list[str]:
    numeric = frame.select_dtypes(include=[np.number]).columns.tolist()
    columns = [column for column in numeric if str(column).lower() not in RESERVED_FEATURE_COLUMNS]
    if "close" not in frame.columns:
        raise ValueError("Training frame must contain 'close'. Provide a training manifest with source_manifest_path or --price-parquet.")
    if "close" not in columns:
        columns.append("close")
    if limit > 0:
        ranked = (
            frame[columns]
            .replace([np.inf, -np.inf], np.nan)
            .std(numeric_only=True)
            .sort_values(ascending=False)
        )
        columns = [column for column in ranked.index.tolist() if float(ranked.get(column, 0.0) or 0.0) > 0.0][:limit]
        if "close" not in columns:
            columns.append("close")
    return columns


def _bars_per_year(timeframe: str) -> float:
    tf = timeframe.upper()
    mapping = {
        "M1": 252 * 24 * 60,
        "M5": 252 * 24 * 12,
        "M15": 252 * 24 * 4,
        "M30": 252 * 24 * 2,
        "H1": 252 * 24,
        "H4": 252 * 6,
        "D1": 252,
    }
    return float(mapping.get(tf, 252 * 24 * 4))


def _cost_aware_metrics(
    frame: pd.DataFrame,
    stack: MultiArchitectureSequenceStack,
    *,
    horizon: int,
    threshold: float,
    cost_bps: float,
    slippage_bps: float,
    execution_delay_bars: int,
    timeframe: str,
) -> dict[str, float]:
    close = pd.to_numeric(frame["close"], errors="coerce").replace(0.0, np.nan).ffill()
    future_return = (close.shift(-horizon) - close) / close
    sell = stack.latest_director_sell_probabilities.reindex(frame.index).ffill().fillna(0.25)
    hold = stack.latest_director_hold_probabilities.reindex(frame.index).ffill().fillna(0.50)
    buy = stack.latest_director_buy_probabilities.reindex(frame.index).ffill().fillna(0.25)
    raw_position = pd.Series(0.0, index=frame.index)
    raw_position[(buy >= threshold) & (buy > sell) & (buy > hold)] = 1.0
    raw_position[(sell >= threshold) & (sell > buy) & (sell > hold)] = -1.0
    position = raw_position.shift(max(int(execution_delay_bars), 0)).fillna(0.0)
    turnover = position.diff().abs().fillna(position.abs())
    net_return = (position * future_return).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    net_return = net_return - turnover * ((float(cost_bps) + float(slippage_bps)) / 10000.0)
    active = position != 0.0
    equity = (1.0 + net_return).cumprod()
    drawdown = equity / equity.cummax().replace(0.0, np.nan) - 1.0
    std = float(net_return.std(ddof=0))
    sharpe = 0.0 if std <= 1e-12 else float(net_return.mean() / std * math.sqrt(_bars_per_year(timeframe) / max(horizon, 1)))
    gross_direction = np.sign(future_return.reindex(frame.index).fillna(0.0))
    hit_mask = active & (gross_direction != 0.0)
    hit_rate = float((np.sign(position[hit_mask]) == gross_direction[hit_mask]).mean()) if bool(hit_mask.any()) else 0.0
    return {
        "net_return_sum": float(net_return.sum()),
        "net_return_mean": float(net_return.mean()),
        "sharpe_like": sharpe,
        "max_drawdown": float(drawdown.min()) if not drawdown.empty else 0.0,
        "trade_count_proxy": float(turnover.sum()),
        "active_bar_fraction": float(active.mean()) if len(active) else 0.0,
        "directional_hit_rate": hit_rate,
        "buy_mean": float(buy.mean()),
        "hold_mean": float(hold.mean()),
        "sell_mean": float(sell.mean()),
    }


def run(args: argparse.Namespace) -> Path:
    frame, metadata = _load_training_frame(args)
    frame = frame.replace([np.inf, -np.inf], np.nan).ffill().bfill()
    config = SequenceResearchConfig(
        symbol=args.symbol,
        timeframe=args.timeframe,
        architectures=[item.strip().lower() for item in args.architectures.split(",") if item.strip()],
        sequence_length=args.sequence_length,
        horizon=args.horizon,
        min_samples=args.min_samples,
        walk_forward_splits=args.walk_forward_splits,
        epochs=args.epochs,
        batch_size=args.batch_size,
        hidden_size=args.hidden_size,
        learning_rate=args.learning_rate,
        probability_threshold=args.probability_threshold,
        max_train_samples=args.max_train_samples,
        cost_bps=args.cost_bps,
        slippage_bps=args.slippage_bps,
        execution_delay_bars=args.execution_delay_bars,
        device=args.device,
        use_amp=not args.no_amp,
        use_xgboost_stacker=not args.no_xgboost_stacker,
    )
    feature_columns = _select_feature_columns(frame, args.max_features)
    artifact_dir = PROJECT_ROOT / "models" / "families" / "xlstm_chronos_lab" / "sequence"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = artifact_dir / f"{config.symbol}_{config.timeframe}_deep_sequence_research.pkl"
    stack = MultiArchitectureSequenceStack(
        config=MultiArchStackConfig(
            sequence_length=config.sequence_length,
            prediction_horizon=config.horizon,
            min_samples=config.min_samples,
            walk_forward_splits=config.walk_forward_splits,
            hidden_size=config.hidden_size,
            epochs=config.epochs,
            batch_size=config.batch_size,
            learning_rate=config.learning_rate,
            probability_threshold=config.probability_threshold,
            max_train_samples=config.max_train_samples,
            architectures=config.architectures,
            timeframes=[config.timeframe],
            device=config.device,
            use_amp=config.use_amp,
            use_xgboost_stacker=config.use_xgboost_stacker,
            num_workers=0,
            persistent_workers=False,
        ),
        artifact_path=artifact_path,
    )
    stack.set_context(config.symbol, config.timeframe, {config.timeframe: frame})
    result = stack.walk_forward_predict(frame, feature_columns)
    cost_metrics = _cost_aware_metrics(
        frame,
        stack,
        horizon=config.horizon,
        threshold=config.probability_threshold,
        cost_bps=config.cost_bps,
        slippage_bps=config.slippage_bps,
        execution_delay_bars=config.execution_delay_bars,
        timeframe=config.timeframe,
    )
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "config": asdict(config),
        "metadata": metadata,
        "artifact_path": str(artifact_path.resolve()),
        "sample_count": int(len(frame)),
        "feature_count": int(len(feature_columns)),
        "feature_columns": feature_columns,
        "walk_forward_metrics": result.metrics,
        "cost_aware_metrics": cost_metrics,
        "hud_rows": stack.latest_hud_rows,
        "runtime_info": stack.latest_runtime_info,
        "training_windows": stack.latest_training_windows,
        "research_caveats": [
            "Deep architecture probabilities are research features; promotion still requires clean OOS/parity validation.",
            "LLM/foundation providers are auxiliary-only and are not authorized to execute trades.",
        ],
    }
    report_dir = PROJECT_ROOT / "research" / "reports" / "deep_sequence"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"{config.symbol}_{config.timeframe}_deep_sequence_{_utc_stamp()}.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"status": "done", "report_path": str(report_path), "artifact_path": str(artifact_path)}, indent=2))
    return report_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Walk-forward research runner for VLSTM/xLSTM, LPatchTST, and TFT sequence stacks.")
    parser.add_argument("--manifest", default="", help="Training dataset manifest with features_parquet and source_manifest_path.")
    parser.add_argument("--features-parquet", default="", help="Feature parquet fallback when no manifest is available.")
    parser.add_argument("--price-parquet", default="", help="OHLC parquet used to add close/open/high/low to feature-only parquet.")
    parser.add_argument("--symbol", default="XAUUSD")
    parser.add_argument("--timeframe", default="M15")
    parser.add_argument("--architectures", default="slstm,vlstm,patchtst,tft")
    parser.add_argument("--sequence-length", type=int, default=96)
    parser.add_argument("--horizon", type=int, default=3)
    parser.add_argument("--min-samples", type=int, default=240)
    parser.add_argument("--walk-forward-splits", type=int, default=4)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--hidden-size", type=int, default=64)
    parser.add_argument("--learning-rate", type=float, default=8e-4)
    parser.add_argument("--probability-threshold", type=float, default=0.57)
    parser.add_argument("--max-train-samples", type=int, default=0)
    parser.add_argument("--max-features", type=int, default=96)
    parser.add_argument("--cost-bps", type=float, default=2.5)
    parser.add_argument("--slippage-bps", type=float, default=1.0)
    parser.add_argument("--execution-delay-bars", type=int, default=1)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--no-amp", action="store_true")
    parser.add_argument("--no-xgboost-stacker", action="store_true")
    return parser


if __name__ == "__main__":
    run(build_parser().parse_args())
