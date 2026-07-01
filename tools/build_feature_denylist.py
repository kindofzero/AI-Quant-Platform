# -*- coding: utf-8 -*-
"""
build_feature_denylist.py  (reproducible generator; writes tools/feature_denylist.json)

Builds a curated, tiered denylist of features that are noise or dead:
  Tier 1 (auto-removed by guard):
    - numerology: Gann / Cowan / lunar / planetary / musical / platonic / square9 / harmonic
      (astrology-tier; no economic mechanism)
    - phantom external: alt_* and inst_* cross-asset that resolve to a CONSTANT fallback
      because their data source is not connected (proven dead in 49/49 and 114/114 matrices)
  Tier 2 (opt-in only; NOT auto-removed):
    - structural signals with ~0 importance in the PRODUCTION model (M0061). These fire rarely
      (order blocks / BOS / CHoCH / liquidity sweeps). Zero importance in ONE model is not proof
      of universal uselessness, so we do NOT global-kill them - the per-fold degeneracy guard
      drops them only when they are actually constant in that fold.

Provenance is recorded in the JSON. Re-run any time to refresh.
"""
from __future__ import annotations
import os, glob, json, re
import numpy as np
import pyarrow.parquet as pq
from catboost import CatBoostClassifier

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUM = re.compile(r'(gann|cowan|lunar|musical|platonic|pentagonal|square9|square_9|astro|zodiac|'
                 r'harmonic_pattern|harmonic_resonance|elliott|vibration|phi_time|phi_price|'
                 r'golden_spiral|fibonacci_time|planetary|bartels)', re.I)
PHANTOM = re.compile(r'^(alt_|inst_cross_asset|inst_relative_strength_(dxy|us10y|vix))', re.I)


def numerology_features():
    found = set()
    for fp in glob.glob(os.path.join(ROOT, "datasets", "processed", "*_features.parquet")):
        try:
            names = pq.read_schema(fp).names
        except Exception:
            continue
        for n in names:
            if NUM.search(n):
                found.add(n)
    return sorted(found)


def m0061_zero_importance():
    base = os.path.join(ROOT, "models", "versions", "current", "XAUUSD_M15")
    cbms = []
    for v in glob.glob(os.path.join(base, "*antigravity*")):
        cbms += glob.glob(os.path.join(v, "**", "*.cbm"), recursive=True)
    cbms = sorted(set(cbms), key=os.path.getsize, reverse=True)
    if not cbms:
        return [], [], None
    m = CatBoostClassifier(); m.load_model(cbms[0])
    names = list(m.feature_names_); imp = np.array(m.get_feature_importance())
    zero = [names[i] for i in range(len(names)) if imp[i] <= 1e-9]
    phantom = sorted([n for n in zero if PHANTOM.search(n)])
    structural = sorted([n for n in zero if not PHANTOM.search(n) and not NUM.search(n)])
    return phantom, structural, os.path.basename(cbms[0])


def main():
    numerology = numerology_features()
    phantom, structural, src = m0061_zero_importance()
    # also include the well-known phantom set even if not in M0061 (alt_* always-dead group)
    known_phantom = [
        "alt_dxy_change","alt_vix_change","alt_bond_yield_change","alt_news_sentiment",
        "alt_twitter_sentiment","alt_reddit_sentiment","alt_macro_calendar_risk",
        "alt_central_bank_speech_risk","alt_cross_asset_risk","alt_dxy_corr_64",
        "alt_vix_corr_64","alt_news_volatility","inst_cross_asset_confirmation",
        "inst_relative_strength_dxy_20","inst_relative_strength_us10y_20","inst_relative_strength_vix_20",
    ]
    phantom_all = sorted(set(phantom) | set(known_phantom))
    tier1 = sorted(set(numerology) | set(phantom_all))
    out = {
        "_doc": "Curated feature denylist. Tier1 auto-removed by feature_availability_guard; Tier2 opt-in.",
        "provenance": {
            "numerology": "name-pattern over all datasets/processed/*_features.parquet",
            "phantom": "alt_*/inst_ cross-asset constant-fallback (proven dead) + M0061 zero-importance",
            "structural_tier2": f"zero-importance in production model {src} (model-specific; not global)",
        },
        "tier1_auto_remove": tier1,
        "tier1_breakdown": {"numerology": numerology, "phantom": phantom_all},
        "tier2_opt_in": structural,
        "counts": {"numerology": len(numerology), "phantom": len(phantom_all),
                   "tier1_total": len(tier1), "tier2_structural": len(structural)},
    }
    outp = os.path.join(ROOT, "tools", "feature_denylist.json")
    json.dump(out, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("wrote", outp)
    print("Tier1 auto-remove:", len(tier1), "(numerology", len(numerology), "+ phantom", len(phantom_all), ")")
    print("Tier2 opt-in (structural):", len(structural), "->", structural)


if __name__ == "__main__":
    main()
