# -*- coding: utf-8 -*-
"""
feature_availability_guard.py  (ADDITIVE - does not modify pipeline behavior unless imported)

PURPOSE
-------
Guarantee that model training uses ONLY features that are actually available
(non-degenerate) for the given data. Many 'alt_*' / cross-asset features
(DXY, VIX, bond yields, news/twitter/reddit sentiment, macro calendar) resolve
to a CONSTANT 0.0 fallback when their upstream source columns are absent from a
price-only XAUUSD frame. A constant column carries ZERO information, inflates the
feature count, dilutes SHAP/importance, and creates a false 'macro-aware' story.

This guard prunes degenerate columns from the training matrix X right before fit:
  - constant (<= 1 unique value, incl. all-NaN)
  - zero variance (std == 0)
  - all-zero (max(abs)==0)            # the alt_* fallback signature
  - (optional) all-NaN

It is:
  * SAFE / additive: only drops columns that carry no information for THIS data.
  * REVERSIBLE: opt-out via env DISABLE_FEATURE_GUARD=1.
  * TRANSPARENT: returns the dropped list; caller can log / persist a sidecar.

It can also run as a CLI to audit every processed training matrix and emit a
report + a denylist JSON of features that are ALWAYS dead.

Usage (library):
    from feature_availability_guard import prune_degenerate_features
    x, dropped = prune_degenerate_features(x, logger=logger)

Usage (CLI audit):
    python tools/feature_availability_guard.py --audit
"""
from __future__ import annotations
import os, io, json, glob, argparse
from typing import Optional, Tuple, List, Dict

try:
    import numpy as np
    import pandas as pd
except Exception:  # pragma: no cover
    np = None
    pd = None


# Known fallback-prone groups (for reporting/classification only; pruning is data-driven).
_FALLBACK_PREFIXES = ("alt_",)
_FALLBACK_SUBSTR = ("cross_asset", "relative_strength_dxy", "relative_strength_us10y",
                    "relative_strength_vix", "_dxy_", "_vix_", "_bond_", "sentiment",
                    "macro_calendar", "central_bank")


def _is_degenerate(col, *, drop_all_nan: bool = True) -> Tuple[bool, str]:
    """Return (degenerate, reason) for a pandas Series."""
    try:
        n_unique = col.nunique(dropna=False)
    except Exception:
        n_unique = None
    if n_unique is not None and n_unique <= 1:
        return True, "constant<=1uniq"
    if pd is not None and pd.api.types.is_numeric_dtype(col):
        v = col.to_numpy(dtype="float64", copy=False)
        finite = np.isfinite(v)
        if not finite.any():
            return (True, "all-nan/inf") if drop_all_nan else (False, "")
        vf = v[finite]
        if vf.size and float(np.nanstd(vf)) == 0.0:
            return True, "zero-variance"
        if vf.size and float(np.nanmax(np.abs(vf))) == 0.0:
            return True, "all-zero(fallback)"
    return False, ""


def classify_feature(name: str) -> str:
    low = name.lower()
    if any(low.startswith(p) for p in _FALLBACK_PREFIXES):
        return "alt_external"
    if any(s in low for s in _FALLBACK_SUBSTR):
        return "cross_asset/sentiment"
    return "core"



def _load_denylist():
    """Load curated denylist json (tier1 always; tier2 only if APPLY_DENYLIST_TIER2 set)."""
    import json as _json
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "feature_denylist.json")
    if not os.path.exists(path):
        return set(), set()
    try:
        d = _json.load(open(path, encoding="utf-8"))
    except Exception:
        return set(), set()
    t1 = set(d.get("tier1_auto_remove", []))
    t2 = set(d.get("tier2_opt_in", []))
    return t1, t2


def prune_degenerate_features(
    x: "pd.DataFrame",
    *,
    logger=None,
    drop_all_nan: bool = True,
    protect: Optional[List[str]] = None,
) -> Tuple["pd.DataFrame", List[Dict[str, str]]]:
    """Drop degenerate (no-information) columns from training matrix X.

    Returns (pruned_x, dropped) where dropped is a list of {feature, reason, group}.
    If opt-out env DISABLE_FEATURE_GUARD is set, returns X unchanged + [].
    """
    if os.environ.get("DISABLE_FEATURE_GUARD", "").strip().lower() in ("1", "true", "yes", "on"):
        if logger:
            logger.info("feature guard: DISABLED via DISABLE_FEATURE_GUARD - using all %s features", x.shape[1] if x is not None else 0)
        return x, []
    if x is None or getattr(x, "empty", True) or pd is None:
        return x, []
    protect = set(protect or [])
    # --- curated denylist (numerology + phantom external) ---
    _t1, _t2 = _load_denylist()
    _deny = set(_t1)
    if os.environ.get("APPLY_DENYLIST_TIER2", "").strip().lower() in ("1", "true", "yes", "on"):
        _deny |= set(_t2)
    if os.environ.get("DISABLE_FEATURE_DENYLIST", "").strip().lower() in ("1", "true", "yes", "on"):
        _deny = set()
    dropped: List[Dict[str, str]] = []
    keep_cols: List[str] = []
    for c in x.columns:
        if c in protect:
            keep_cols.append(c)
            continue
        if c in _deny:
            grp = "numerology" if c in _t1 and c not in _t2 else classify_feature(str(c))
            dropped.append({"feature": str(c), "reason": "denylist", "group": grp})
            continue
        degen, reason = _is_degenerate(x[c], drop_all_nan=drop_all_nan)
        if degen:
            dropped.append({"feature": str(c), "reason": reason, "group": classify_feature(str(c))})
        else:
            keep_cols.append(c)
    if dropped:
        groups: Dict[str, int] = {}
        for d in dropped:
            groups[d["group"]] = groups.get(d["group"], 0) + 1
        if logger:
            logger.warning(
                "feature guard: dropped %s degenerate features (kept %s). by group: %s",
                len(dropped), len(keep_cols), groups,
            )
            sample = ", ".join(d["feature"] for d in dropped[:12])
            logger.info("feature guard: dropped sample -> %s%s", sample, " ..." if len(dropped) > 12 else "")
    return x.loc[:, keep_cols], dropped


# ----------------------------- CLI AUDIT MODE ----------------------------- #
_NONFEAT = {"time","timestamp","date","datetime","open","high","low","close","volume",
            "tick_volume","spread","real_volume","label","target","y","weight",
            "sample_weight","t1","ret","bin","meta_label","primary_signal"}


def _audit(processed_dir: str, out_json: Optional[str]) -> None:
    files = sorted(glob.glob(os.path.join(processed_dir, "*_features.parquet")))
    print(f"audit: {len(files)} feature matrices in {processed_dir}")
    from collections import Counter
    dead = Counter(); seen = Counter(); ranges = []
    for fp in files:
        try:
            df = pd.read_parquet(fp)
        except Exception as e:
            print("  skip", os.path.basename(fp), str(e)[:60]); continue
        feats = [c for c in df.columns if c.lower() not in _NONFEAT and not c.lower().startswith(("label","target"))]
        if not feats:
            continue
        ranges.append(len(feats))
        for c in feats:
            seen[c] += 1
            degen, _ = _is_degenerate(df[c])
            if degen:
                dead[c] += 1
    if ranges:
        print(f"feature-count per matrix: {min(ranges)}..{max(ranges)} (median {int(sorted(ranges)[len(ranges)//2])})")
    always_dead = sorted([c for c in dead if dead[c] == seen[c]])
    sometimes = sorted([c for c in dead if 0 < dead[c] < seen[c]])
    print(f"\nALWAYS-DEAD ({len(always_dead)}) -> exclude from training:")
    for c in always_dead:
        print(f"  [{classify_feature(c):22s}] {c}  ({dead[c]}/{seen[c]})")
    print(f"\nSOMETIMES-DEAD ({len(sometimes)}) (data-dependent):")
    for c in sometimes[:40]:
        print(f"  [{classify_feature(c):22s}] {c}  ({dead[c]}/{seen[c]})")
    if out_json:
        json.dump(
            {"always_dead": always_dead, "sometimes_dead": sometimes,
             "by_group": {g: sorted([c for c in always_dead if classify_feature(c) == g]) for g in
                          ("alt_external", "cross_asset/sentiment", "core")}},
            open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=2,
        )
        print(f"\nwrote denylist -> {out_json}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Feature availability guard - prune/audit degenerate features")
    ap.add_argument("--audit", action="store_true", help="audit all processed training matrices")
    ap.add_argument("--processed", default=None, help="processed datasets dir")
    ap.add_argument("--out", default=None, help="write denylist json")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    proc = a.processed or os.path.join(root, "datasets", "processed")
    out = a.out or os.path.join(here, "dead_features_denylist.json")
    if a.audit:
        _audit(proc, out)
    else:
        print("nothing to do; pass --audit")
