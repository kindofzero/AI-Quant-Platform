# Project Structure And Maintenance Policy

This workspace contains live trading, backtesting, training, and model
artifacts. Maintenance must be conservative: never move or delete trained
models, datasets, reports, logs, backtest outputs, recovery metadata, or
restore points as part of generic cleanup.

## Protected Artifact Areas

- `models/` - trained model families, versions, catalogs, and model numbers.
- `datasets/` and `data/` - source manifests, market data, and snapshots.
- `research/` - training reports and research outputs.
- `outputs/` - backtest outputs, parity files, and generated result artifacts.
- `logs/` - application and training logs used for diagnostics.
- `.runtime/` - jobs, audits, recovery metadata, and operational scripts.
- `_restore_points/` - manual restore snapshots and rollback material.
- `external_models/`, `external_model_envs/`, `cache/` - model/runtime/cache assets.

## Code And Tooling Areas

- `features/` - feature engineering.
- `training/` - training orchestration and pipeline code.
- `orchestration/` - application-level orchestration extracted from legacy `main.py`.
- `monitoring/` - drift, parity, and runtime health checks.
- `serving/` - sidecar, ONNX, and model serving integrations.
- `ui_controllers/` - GUI controller slices extracted from legacy `ui.py`.
- `ui_panels/` - reusable GUI panel builders with minimal callback logic.
- `portfolio/`, `labeling/`, `runtime/`, `tools/` - support packages.
- Root Python modules - desktop application, model loading, signal generation,
  backtesting, MT5 integration, and compatibility checks.

## Safe Generic Cleanup

Use:

```powershell
python tools\workspace_maintenance.py --dry-run
python tools\workspace_maintenance.py --apply --write-inventory
python tools\source_dependency_audit.py
```

The generic cleanup tool only removes disposable Python bytecode caches
(`__pycache__`, `.pyc`, `.pyo`) outside protected artifact areas, plus explicit
temporary audit files listed in `workspace_structure.py`.

The dependency audit writes `.runtime/audits/source_dependency_audit_latest.json`
and should be run before moving modules between packages. It reports local
import edges, parse errors, hotspots, and limited cycle detection without
mutating source files.

Domain-specific cleanup, such as deleting model versions, training runs,
backtest outputs, or cache entries, must use a targeted repair or deletion
workflow and must preserve known-good artifacts by default.
