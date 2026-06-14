from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


TRADE_FILE_RE = re.compile(
    r"^backtest_(?P<model_id>M\d+)_(?P<ev_mode>evon|evoff)_(?P<family>.+)_(?P<symbol>[A-Z0-9]+)_(?P<timeframe>[A-Z0-9]+)_(?P<start>\d{8})_(?P<end>\d{8})_trades\.csv$"
)


@dataclass(slots=True)
class SchoolFactorAuditResult:
    run_id: str
    dataset_path: str
    summary_path: str
    report_path: str
    row_count: int
    gann_feature_count: int
    cowan_feature_count: int


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_trade_file(path: Path) -> dict[str, str]:
    match = TRADE_FILE_RE.match(path.name)
    if not match:
        return {}
    payload = match.groupdict()
    payload["month"] = f"{payload['start'][:4]}-{payload['start'][4:6]}"
    return payload


def _load_trades(root: Path, pattern: str, ev_mode: str) -> pd.DataFrame:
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
    dataset["target_win"] = (dataset["pnl"] > 0).astype(float)
    dataset = dataset.replace([np.inf, -np.inf], np.nan)
    return dataset


def _school_columns(dataset: pd.DataFrame) -> tuple[list[str], list[str]]:
    numeric_columns = []
    for column in dataset.columns:
        name = str(column)
        if not (name.startswith("entry_gann_") or name.startswith("entry_cowan_")):
            continue
        values = pd.to_numeric(dataset[column], errors="coerce")
        if values.notna().sum() >= max(10, int(len(dataset) * 0.03)):
            numeric_columns.append(name)
    gann = [column for column in numeric_columns if column.startswith("entry_gann_")]
    cowan = [column for column in numeric_columns if column.startswith("entry_cowan_")]
    return gann, cowan


def _bucket_label(values: pd.Series) -> pd.Series:
    clean = pd.to_numeric(values, errors="coerce")
    unique = clean.dropna().nunique()
    if unique < 3:
        return pd.Series(np.where(clean.fillna(0.0) > 0.0, "positive", "zero_or_negative"), index=values.index)
    try:
        return pd.qcut(clean, q=3, labels=["low", "mid", "high"], duplicates="drop").astype(str)
    except ValueError:
        ranks = clean.rank(pct=True)
        return pd.Series(np.select([ranks < 1 / 3, ranks < 2 / 3], ["low", "mid"], default="high"), index=values.index)


def _summarize_bucket(group: pd.DataFrame) -> dict[str, Any]:
    target = pd.to_numeric(group["target_return_atr"], errors="coerce")
    pnl = pd.to_numeric(group["pnl"], errors="coerce").fillna(0.0)
    return {
        "count": int(len(group)),
        "pnl_sum": float(pnl.sum()),
        "mean_return_atr": float(target.mean()) if target.notna().any() else 0.0,
        "median_return_atr": float(target.median()) if target.notna().any() else 0.0,
        "win_rate": float(pd.to_numeric(group["target_win"], errors="coerce").mean()) if "target_win" in group else 0.0,
    }


def _factor_buckets(dataset: pd.DataFrame, columns: list[str], min_bucket_rows: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for column in columns:
        labels = _bucket_label(dataset[column])
        bucket_rows = []
        for bucket, group in dataset.assign(_bucket=labels).dropna(subset=["_bucket"]).groupby("_bucket", sort=True):
            if len(group) < min_bucket_rows:
                continue
            payload = _summarize_bucket(group)
            payload["bucket"] = str(bucket)
            bucket_rows.append(payload)
        if not bucket_rows:
            continue
        means = [item["mean_return_atr"] for item in bucket_rows]
        pnl_values = [item["pnl_sum"] for item in bucket_rows]
        rows.append(
            {
                "feature": column,
                "school": "gann" if column.startswith("entry_gann_") else "cowan",
                "bucket_count": len(bucket_rows),
                "edge_spread_return_atr": float(max(means) - min(means)) if means else 0.0,
                "best_bucket": max(bucket_rows, key=lambda item: item["mean_return_atr"])["bucket"],
                "worst_bucket": min(bucket_rows, key=lambda item: item["mean_return_atr"])["bucket"],
                "total_bucket_pnl": float(sum(pnl_values)),
                "buckets": bucket_rows,
            }
        )
    rows.sort(key=lambda item: (abs(item["edge_spread_return_atr"]), abs(item["total_bucket_pnl"])), reverse=True)
    return rows


def audit(args: argparse.Namespace) -> SchoolFactorAuditResult:
    root = Path(args.root).resolve()
    run_id = f"school_factor_audit_{datetime.now().strftime('%Y%m%dT%H%M%S')}"
    output_dir = root / "research" / "validation" / run_id
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset = _load_trades(root, args.pattern, args.ev_mode)
    if dataset.empty:
        raise ValueError("No trade rows found for school factor audit.")
    gann_columns, cowan_columns = _school_columns(dataset)
    factor_rows = _factor_buckets(dataset, gann_columns + cowan_columns, max(1, int(args.min_bucket_rows)))

    dataset_path = output_dir / "school_factor_trade_dataset.csv"
    summary_path = output_dir / "summary.json"
    report_path = output_dir / "REPORT.md"
    buckets_path = output_dir / "factor_buckets.json"
    dataset.to_csv(dataset_path, index=False)
    buckets_path.write_text(json.dumps(factor_rows, indent=2, ensure_ascii=False), encoding="utf-8")

    summary = {
        "run_id": run_id,
        "created_at": _utc_now(),
        "source_pattern": args.pattern,
        "ev_mode": args.ev_mode,
        "row_count": int(len(dataset)),
        "school_features": {
            "gann_feature_count": len(gann_columns),
            "gann_features": gann_columns,
            "cowan_feature_count": len(cowan_columns),
            "cowan_features": cowan_columns,
        },
        "top_factor_buckets": factor_rows[: int(args.topn)],
        "artifact_paths": {
            "dataset_path": str(dataset_path.resolve()),
            "summary_path": str(summary_path.resolve()),
            "report_path": str(report_path.resolve()),
            "buckets_path": str(buckets_path.resolve()),
        },
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        f"# School Factor Audit {run_id}",
        "",
        f"Rows: {len(dataset)}",
        f"EV mode: `{args.ev_mode}`",
        f"Gann factors: {len(gann_columns)}",
        f"Cowan factors: {len(cowan_columns)}",
        "",
    ]
    if not gann_columns and not cowan_columns:
        lines += [
            "## Finding",
            "",
            "No `entry_gann_*` or `entry_cowan_*` columns were found in the selected trade files.",
            "Run a clean OOS job with `enable_feature_pipeline=True`, `enable_gann_layer=True`, and `gann.enabled=True` before judging these schools.",
        ]
    else:
        lines += [
            "## Top Bucket Spreads",
            "",
            "| Feature | School | Best | Worst | Edge spread ATR | Bucket PnL |",
            "|---|---|---|---|---:|---:|",
        ]
        for item in factor_rows[: int(args.topn)]:
            lines.append(
                f"| `{item['feature']}` | {item['school']} | {item['best_bucket']} | {item['worst_bucket']} | "
                f"{item['edge_spread_return_atr']:.4f} | {item['total_bucket_pnl']:.2f} |"
            )
    lines += [
        "",
        "## Artifacts",
        "",
        f"- Dataset: `{dataset_path.resolve()}`",
        f"- Buckets: `{buckets_path.resolve()}`",
        f"- Summary: `{summary_path.resolve()}`",
    ]
    report_path.write_text("\n".join(lines), encoding="utf-8")

    return SchoolFactorAuditResult(
        run_id=run_id,
        dataset_path=str(dataset_path.resolve()),
        summary_path=str(summary_path.resolve()),
        report_path=str(report_path.resolve()),
        row_count=int(len(dataset)),
        gann_feature_count=len(gann_columns),
        cowan_feature_count=len(cowan_columns),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Gann/Cowan school factors in trade-level clean OOS CSVs.")
    parser.add_argument("--root", default=str(ROOT), help="Project root.")
    parser.add_argument("--pattern", default="backtest_M*_evoff_*_trades.csv", help="Glob under outputs/.")
    parser.add_argument("--ev-mode", choices=["all", "evon", "evoff"], default="evoff")
    parser.add_argument("--min-bucket-rows", type=int, default=20)
    parser.add_argument("--topn", type=int, default=25)
    args = parser.parse_args()

    result = audit(args)
    print(json.dumps(asdict(result), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
