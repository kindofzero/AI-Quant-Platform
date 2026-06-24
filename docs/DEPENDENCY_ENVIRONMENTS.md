# Dependency environments

The project should not run the production MT5 bot and all optional research stacks in one Python environment.
The pinned core stack in `requirements.txt` intentionally keeps versions that are known to work with the app:

- `numpy==1.26.4`
- `pandas==2.1.4`
- `scikit-learn==1.8.0`
- `torch==2.11.0+cu128`
- `numba==0.64.0`

Several optional packages from the captured `requirements-lock.txt` require incompatible versions:

| Package family | Conflicting requirement | Conflict with core |
| --- | --- | --- |
| `darts`, `xarray`, `wrds` | newer `pandas` and/or `numpy` | core pins `pandas==2.1.4`, `numpy==1.26.4` |
| `darts` | `scikit-learn<1.8.0` | core pins `scikit-learn==1.8.0` |
| `statsforecast` | `numba<0.60.0`, `llvmlite<0.43.0` | core pins `numba==0.64.0` |
| `uni2ts` | `torch<2.5` | core pins `torch==2.11.0+cu128` |
| `alpaca-trade-api` | `websockets<11` | newer web stack may install `websockets>=16` |

## Core MT5 bot environment

Use this environment for the GUI, MT5 connector, backtests, live dry-runs, training readiness, and smoke tests.

```powershell
cd D:\MT5_robot\017_CatBoost
py -3.11 -m venv .venv-core
.\.venv-core\Scripts\python.exe -m pip install --upgrade pip
.\.venv-core\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-core\Scripts\python.exe -m pytest tests\test_orchestrator_smoke.py
```

Keep optional research packages out of `.venv-core` unless they are promoted into `requirements.txt` and pass `pip check`.

## Optional research environments

Create separate environments for packages with incompatible pins.

Forecasting stack:

```powershell
py -3.11 -m venv .venv-forecasting
.\.venv-forecasting\Scripts\python.exe -m pip install --upgrade pip
.\.venv-forecasting\Scripts\python.exe -m pip install "numpy>=2.2" "pandas>=2.2" "scikit-learn>=1.6,<1.8" darts xarray wrds
.\.venv-forecasting\Scripts\python.exe -m pip check
```

Legacy `statsforecast` stack:

```powershell
py -3.11 -m venv .venv-statsforecast
.\.venv-statsforecast\Scripts\python.exe -m pip install --upgrade pip
.\.venv-statsforecast\Scripts\python.exe -m pip install "numba>=0.58,<0.60" "llvmlite>=0.41,<0.43" statsforecast
.\.venv-statsforecast\Scripts\python.exe -m pip check
```

Legacy `uni2ts` stack:

```powershell
py -3.11 -m venv .venv-uni2ts
.\.venv-uni2ts\Scripts\python.exe -m pip install --upgrade pip
.\.venv-uni2ts\Scripts\python.exe -m pip install "torch>=2.1,<2.5" uni2ts
.\.venv-uni2ts\Scripts\python.exe -m pip check
```

Alpaca integration stack:

```powershell
py -3.11 -m venv .venv-alpaca
.\.venv-alpaca\Scripts\python.exe -m pip install --upgrade pip
.\.venv-alpaca\Scripts\python.exe -m pip install "websockets>=9,<11" alpaca-trade-api
.\.venv-alpaca\Scripts\python.exe -m pip check
```

`requirements-lock.txt` is a snapshot of one broad workstation environment. Treat it as a forensic reference, not as the install target for production runs.
