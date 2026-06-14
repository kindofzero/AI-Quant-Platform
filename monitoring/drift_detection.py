from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def population_stability_index(
    expected: pd.Series,
    actual: pd.Series,
    *,
    bins: int = 10,
    epsilon: float = 1e-6,
) -> float:
    left = pd.to_numeric(expected, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    right = pd.to_numeric(actual, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if left.empty or right.empty:
        return 0.0
    quantiles = np.linspace(0.0, 1.0, max(3, int(bins) + 1))
    edges = np.unique(np.quantile(left.to_numpy(dtype=float), quantiles))
    if len(edges) < 3:
        min_value = float(min(left.min(), right.min()))
        max_value = float(max(left.max(), right.max()))
        if min_value == max_value:
            return 0.0
        edges = np.linspace(min_value, max_value, max(3, int(bins) + 1))
    edges[0] = -np.inf
    edges[-1] = np.inf
    expected_counts = np.histogram(left.to_numpy(dtype=float), bins=edges)[0].astype(float)
    actual_counts = np.histogram(right.to_numpy(dtype=float), bins=edges)[0].astype(float)
    expected_pct = np.maximum(expected_counts / max(expected_counts.sum(), 1.0), epsilon)
    actual_pct = np.maximum(actual_counts / max(actual_counts.sum(), 1.0), epsilon)
    return float(np.sum((actual_pct - expected_pct) * np.log(actual_pct / expected_pct)))


def ks_statistic(expected: pd.Series, actual: pd.Series) -> float:
    left = np.sort(pd.to_numeric(expected, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna().to_numpy(dtype=float))
    right = np.sort(pd.to_numeric(actual, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna().to_numpy(dtype=float))
    if len(left) == 0 or len(right) == 0:
        return 0.0
    values = np.sort(np.unique(np.concatenate([left, right])))
    left_cdf = np.searchsorted(left, values, side="right") / len(left)
    right_cdf = np.searchsorted(right, values, side="right") / len(right)
    return float(np.max(np.abs(left_cdf - right_cdf)))


def drift_report(
    expected_frame: pd.DataFrame,
    actual_frame: pd.DataFrame,
    *,
    feature_columns: list[str] | None = None,
    psi_warning: float = 0.10,
    psi_failure: float = 0.25,
    ks_warning: float = 0.15,
    ks_failure: float = 0.30,
) -> dict[str, Any]:
    columns = feature_columns or [column for column in expected_frame.columns if column in actual_frame.columns]
    rows: list[dict[str, Any]] = []
    for column in columns:
        if column not in expected_frame.columns or column not in actual_frame.columns:
            rows.append({"feature": column, "status": "missing", "psi": 0.0, "ks": 0.0})
            continue
        psi = population_stability_index(expected_frame[column], actual_frame[column])
        ks = ks_statistic(expected_frame[column], actual_frame[column])
        status = "passed"
        if psi >= psi_failure or ks >= ks_failure:
            status = "failed"
        elif psi >= psi_warning or ks >= ks_warning:
            status = "warning"
        rows.append({"feature": column, "status": status, "psi": psi, "ks": ks})
    failed = [row for row in rows if row["status"] == "failed"]
    warnings = [row for row in rows if row["status"] == "warning"]
    return {
        "status": "failed" if failed else ("warning" if warnings else "passed"),
        "feature_count": len(rows),
        "failed_count": len(failed),
        "warning_count": len(warnings),
        "max_psi": max((float(row.get("psi", 0.0)) for row in rows), default=0.0),
        "max_ks": max((float(row.get("ks", 0.0)) for row in rows), default=0.0),
        "rows": sorted(rows, key=lambda row: (str(row.get("status")) != "failed", -float(row.get("psi", 0.0)), -float(row.get("ks", 0.0))))[:200],
    }


def write_drift_report(path: str | Path, report: dict[str, Any]) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return target
