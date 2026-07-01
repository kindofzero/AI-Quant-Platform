# -*- coding: utf-8 -*-
"""
active_model_consistency.py  (ADDITIVE - does not modify core model-loading)

Single-source-of-truth health-check + reconciler for the "active model" of a
(symbol, timeframe, stack_family).

ROOT CAUSE this addresses
-------------------------
Activation (models.version_manager.activate_model_stack_version) writes the
active stack status via the PLAIN path resolver:
    orchestrator._symbol_model_artifact_paths(symbol, timeframe, family)["status"]
The backtest guard (_enforce_expected_model_id in main.py) reads model_display_id
from get_symbol_model_status(), which resolves via the RESOLVED path:
    orchestrator._resolved_symbol_model_artifact_paths(...)["status"]
For the 'current' family the RESOLVED variant applies symbol-alias candidates +
legacy-artifact fallback/migration, so the WRITE target and the READ target can
be DIFFERENT files. When they diverge, the backtest silently loads a stale model
and the guard raises "expected M00xx but found M00yy" -> cross-strategy PBO grid
cannot be filled.

This module exposes ONE canonical view and a fail-loud assertion, plus an
opt-in, reversible reconcile that copies the authoritative status+artifacts onto
the resolved read target.

Usage
-----
  python tools/active_model_consistency.py --symbol XAUUSD --timeframe M15 --family current
  python tools/active_model_consistency.py ... --reconcile          # opt-in fix
  python tools/active_model_consistency.py ... --json out.json
Exit codes: 0 = consistent (or reconciled to consistent); 2 = inconsistent.
"""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_app():
    """Build a TradingApplication exactly like the activation CLI does."""
    load_config = None
    for mod_name in ("config_loader", "config", "app_config", "main"):
        try:
            m = __import__(mod_name, fromlist=["load_config"])
            if hasattr(m, "load_config"):
                load_config = m.load_config
                break
        except Exception:
            continue
    from main import TradingApplication
    cfg = None
    if load_config is not None:
        for cand in ("config.json", "config.yaml", "config.yml"):
            p = ROOT / cand
            if p.exists():
                try:
                    cfg = load_config(str(p))
                    break
                except Exception:
                    cfg = None
    return TradingApplication(cfg)


def _sha16(p: Path) -> str | None:
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    except Exception:
        return None


def _display_of(status_path: Path) -> str | None:
    try:
        d = json.loads(status_path.read_text(encoding="utf-8"))
        return d.get("model_display_id") if isinstance(d, dict) else None
    except Exception:
        return None


def _paths(orch, kind: str, symbol: str, timeframe: str, family: str) -> dict:
    fam = orch._artifact_family(family)
    fn = getattr(orch, "_resolved_symbol_model_artifact_paths" if kind == "resolved"
                 else "_symbol_model_artifact_paths")
    raw = fn(symbol, timeframe, fam)
    return {k: Path(str(v)) for k, v in raw.items()}


def inspect(symbol: str = "XAUUSD", timeframe: str = "M15",
            family: str = "current", app=None) -> dict:
    """Read-only. Returns the canonical (write) vs resolved (read) view."""
    app = app or _load_app()
    orch = app._get_model_catalog_orchestrator()
    canonical = _paths(orch, "plain", symbol, timeframe, family)
    resolved = _paths(orch, "resolved", symbol, timeframe, family)
    guard = orch.get_symbol_model_status(symbol, timeframe, family)
    cbm_key = "catboost" if "catboost" in resolved else next(
        (k for k in resolved if k.endswith("cbm") or k == "model"), None)
    report = {
        "symbol": symbol, "timeframe": timeframe, "family": family,
        "write_status_path": str(canonical["status"]),
        "read_status_path": str(resolved["status"]),
        "paths_match": str(canonical["status"]) == str(resolved["status"]),
        "write_display_id": _display_of(canonical["status"]),
        "read_display_id": _display_of(resolved["status"]),
        "guard_display_id": guard.get("model_display_id"),
        "read_catboost_fingerprint": _sha16(resolved[cbm_key]) if cbm_key else None,
        "write_catboost_fingerprint": _sha16(canonical[cbm_key]) if cbm_key and cbm_key in canonical else None,
    }
    displays = {report["write_display_id"], report["read_display_id"], report["guard_display_id"]}
    displays.discard(None)
    report["consistent"] = (len(displays) <= 1) and bool(report["read_display_id"])
    report["divergence"] = None if report["consistent"] else sorted(displays)
    return report


def check(symbol="XAUUSD", timeframe="M15", family="current", app=None, raise_on_fail=False) -> dict:
    """Fail-loud health-check. With raise_on_fail=True raises RuntimeError on divergence."""
    r = inspect(symbol, timeframe, family, app=app)
    if raise_on_fail and not r["consistent"]:
        raise RuntimeError(
            "ACTIVE-MODEL INCONSISTENCY for %s %s/%s: write=%s read=%s guard=%s "
            "(write_path=%s read_path=%s). Backtest would silently load the wrong model."
            % (family, symbol, timeframe, r["write_display_id"], r["read_display_id"],
               r["guard_display_id"], r["write_status_path"], r["read_status_path"]))
    return r


def reconcile(symbol="XAUUSD", timeframe="M15", family="current", app=None,
              backup_dir: str | None = None) -> dict:
    """OPT-IN, reversible. Force read target == write target by copying the
    authoritative status+artifacts onto the resolved read path. Backs up every
    file it overwrites under backup_dir (default: tools/_amc_backup/<ts>)."""
    app = app or _load_app()
    orch = app._get_model_catalog_orchestrator()
    before = inspect(symbol, timeframe, family, app=app)
    if before["consistent"] and before["paths_match"]:
        before["reconciled"] = False
        before["note"] = "already consistent; nothing to do"
        return before
    canonical = _paths(orch, "plain", symbol, timeframe, family)
    resolved = _paths(orch, "resolved", symbol, timeframe, family)
    ts = time.strftime("%Y%m%d_%H%M%S")
    bdir = Path(backup_dir or (ROOT / "tools" / "_amc_backup" / ts))
    bdir.mkdir(parents=True, exist_ok=True)
    copied, backed = [], []
    for key, src in canonical.items():
        dst = resolved.get(key)
        if dst is None or not Path(src).exists():
            continue
        if str(src) == str(dst):
            continue  # same file, no divergence for this artifact
        if Path(dst).exists():
            bpath = bdir / (key + "__" + Path(dst).name)
            shutil.copy2(dst, bpath); backed.append(str(bpath))
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst); copied.append(key)
    after = inspect(symbol, timeframe, family, app=app)
    after.update({"reconciled": True, "copied_artifacts": copied,
                  "backup_dir": str(bdir), "backed_up": backed,
                  "before_divergence": before["divergence"]})
    return after


def main() -> int:
    ap = argparse.ArgumentParser(description="Active-model single-source-of-truth health-check")
    ap.add_argument("--symbol", default="XAUUSD")
    ap.add_argument("--timeframe", default="M15")
    ap.add_argument("--family", default="current")
    ap.add_argument("--reconcile", action="store_true", help="opt-in: copy write->read target (reversible)")
    ap.add_argument("--json", dest="json_out", default=None)
    a = ap.parse_args()
    r = reconcile(a.symbol, a.timeframe, a.family) if a.reconcile else inspect(a.symbol, a.timeframe, a.family)
    txt = json.dumps(r, indent=2, ensure_ascii=False, default=str)
    print(txt)
    if a.json_out:
        Path(a.json_out).write_text(txt, encoding="utf-8")
    return 0 if r.get("consistent") else 2


if __name__ == "__main__":
    raise SystemExit(main())
