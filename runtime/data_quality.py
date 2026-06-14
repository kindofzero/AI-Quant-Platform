from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pandas as pd


_TIMEFRAME_MINUTES = {
    "M1": 1,
    "M2": 2,
    "M3": 3,
    "M4": 4,
    "M5": 5,
    "M10": 10,
    "M15": 15,
    "M30": 30,
    "H1": 60,
    "H2": 120,
    "H3": 180,
    "H4": 240,
    "H6": 360,
    "H8": 480,
    "H12": 720,
    "D1": 1440,
}


def _status_from(warnings: list[str], errors: list[str]) -> str:
    if errors:
        return "error"
    if warnings:
        return "review"
    return "ok"


def _time_series(frame: pd.DataFrame) -> pd.Series:
    if isinstance(frame.index, pd.DatetimeIndex):
        return pd.Series(pd.to_datetime(frame.index, utc=True), index=frame.index)
    for column in ("time", "timestamp", "datetime", "date"):
        if column in frame.columns:
            return pd.to_datetime(frame[column], utc=True, errors="coerce")
    return pd.Series([], dtype="datetime64[ns, UTC]")


def _numeric_column(frame: pd.DataFrame, *names: str) -> pd.Series | None:
    lowered = {str(column).lower(): column for column in frame.columns}
    for name in names:
        column = lowered.get(name.lower())
        if column is not None:
            return pd.to_numeric(frame[column], errors="coerce")
    return None


def audit_market_frame(frame: pd.DataFrame, *, timeframe: str = "", max_examples: int = 20) -> dict[str, Any]:
    """Return a compact non-blocking OHLCV quality report.

    This is intentionally advisory. Training/backtests can decide whether to
    block, warn, or just store the report in manifests.
    """

    warnings: list[str] = []
    errors: list[str] = []
    rows = int(len(frame))
    report: dict[str, Any] = {
        "schema_version": "market_data_quality_v1",
        "rows": rows,
        "columns": [str(column) for column in frame.columns[:80]],
        "timeframe": str(timeframe or "").upper(),
    }
    if rows == 0:
        errors.append("empty_frame")
        report.update({"status": "error", "warnings": warnings, "errors": errors})
        return report

    times = _time_series(frame)
    if times.empty:
        warnings.append("missing_time_column")
    else:
        invalid_time_count = int(times.isna().sum())
        duplicate_time_count = int(times.duplicated().sum())
        sorted_times = times.dropna().sort_values()
        report["start_time"] = str(sorted_times.iloc[0].isoformat()) if len(sorted_times) else ""
        report["end_time"] = str(sorted_times.iloc[-1].isoformat()) if len(sorted_times) else ""
        report["invalid_time_count"] = invalid_time_count
        report["duplicate_time_count"] = duplicate_time_count
        if invalid_time_count:
            errors.append(f"invalid_time_count={invalid_time_count}")
        if duplicate_time_count:
            warnings.append(f"duplicate_time_count={duplicate_time_count}")
        if len(sorted_times) >= 3:
            diffs = sorted_times.diff().dropna()
            non_positive_steps = int((diffs <= pd.Timedelta(0)).sum())
            report["non_positive_time_steps"] = non_positive_steps
            if non_positive_steps:
                warnings.append(f"non_positive_time_steps={non_positive_steps}")
            minutes = _TIMEFRAME_MINUTES.get(str(timeframe or "").upper())
            if minutes:
                expected = pd.Timedelta(minutes=minutes)
                missing_steps = int((diffs > expected * 1.5).sum())
                report["missing_bar_gap_count"] = missing_steps
                if missing_steps:
                    warnings.append(f"missing_bar_gap_count={missing_steps}")

    null_counts = frame.isna().sum()
    null_columns = {
        str(column): int(count)
        for column, count in null_counts.items()
        if int(count) > 0
    }
    if null_columns:
        warnings.append(f"columns_with_nulls={len(null_columns)}")
    report["null_columns"] = dict(list(null_columns.items())[:max_examples])

    open_s = _numeric_column(frame, "open")
    high_s = _numeric_column(frame, "high")
    low_s = _numeric_column(frame, "low")
    close_s = _numeric_column(frame, "close")
    volume_s = _numeric_column(frame, "tick_volume", "volume", "real_volume")

    if high_s is not None and low_s is not None:
        invalid_range = int((high_s < low_s).sum())
        report["invalid_ohlc_range_count"] = invalid_range
        if invalid_range:
            errors.append(f"invalid_ohlc_range_count={invalid_range}")
    if close_s is not None and high_s is not None and low_s is not None:
        close_outside = int(((close_s > high_s) | (close_s < low_s)).sum())
        report["close_outside_range_count"] = close_outside
        if close_outside:
            warnings.append(f"close_outside_range_count={close_outside}")
        returns = close_s.pct_change().replace([math.inf, -math.inf], pd.NA).dropna()
        if len(returns) >= 30:
            median = float(returns.median())
            mad = float((returns - median).abs().median())
            if mad > 0:
                spike_count = int(((returns - median).abs() / mad > 25).sum())
                report["suspicious_return_spike_count"] = spike_count
                if spike_count:
                    warnings.append(f"suspicious_return_spike_count={spike_count}")
    if volume_s is not None:
        negative_volume = int((volume_s < 0).sum())
        report["negative_volume_count"] = negative_volume
        if negative_volume:
            errors.append(f"negative_volume_count={negative_volume}")

    for name, series in (("open", open_s), ("high", high_s), ("low", low_s), ("close", close_s)):
        if series is None:
            continue
        non_positive = int((series <= 0).sum())
        report[f"non_positive_{name}_count"] = non_positive
        if non_positive:
            warnings.append(f"non_positive_{name}_count={non_positive}")

    report["status"] = _status_from(warnings, errors)
    report["warnings"] = warnings[:max_examples]
    report["errors"] = errors[:max_examples]
    return report


def audit_feature_frame(frame: pd.DataFrame, *, max_examples: int = 25) -> dict[str, Any]:
    warnings: list[str] = []
    errors: list[str] = []
    numeric = frame.select_dtypes(include=["number"])
    report: dict[str, Any] = {
        "schema_version": "feature_data_quality_v1",
        "rows": int(len(frame)),
        "columns": int(len(frame.columns)),
        "numeric_columns": int(len(numeric.columns)),
    }
    if frame.empty:
        errors.append("empty_feature_frame")
    null_counts = frame.isna().sum()
    null_columns = {str(column): int(count) for column, count in null_counts.items() if int(count) > 0}
    if null_columns:
        warnings.append(f"columns_with_nulls={len(null_columns)}")
    report["null_columns"] = dict(list(null_columns.items())[:max_examples])
    if not numeric.empty:
        inf_columns: dict[str, int] = {}
        constant_columns: list[str] = []
        for column in numeric.columns:
            series = pd.to_numeric(numeric[column], errors="coerce")
            inf_count = int(series.isin([math.inf, -math.inf]).sum())
            if inf_count:
                inf_columns[str(column)] = inf_count
            if series.notna().sum() > 0 and int(series.nunique(dropna=True)) <= 1:
                constant_columns.append(str(column))
        if inf_columns:
            errors.append(f"columns_with_inf={len(inf_columns)}")
        if constant_columns:
            warnings.append(f"constant_columns={len(constant_columns)}")
        report["inf_columns"] = dict(list(inf_columns.items())[:max_examples])
        report["constant_columns"] = constant_columns[:max_examples]
    report["status"] = _status_from(warnings, errors)
    report["warnings"] = warnings[:max_examples]
    report["errors"] = errors[:max_examples]
    return report


def audit_parquet(path: str | Path, *, timeframe: str = "") -> dict[str, Any]:
    parquet_path = Path(path)
    if not parquet_path.exists():
        return {
            "schema_version": "parquet_quality_v1",
            "status": "error",
            "path": str(parquet_path),
            "errors": ["parquet_not_found"],
            "warnings": [],
        }
    frame = pd.read_parquet(parquet_path)
    report = audit_market_frame(frame, timeframe=timeframe)
    report["path"] = str(parquet_path)
    return report
