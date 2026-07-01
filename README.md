# AI Quant Platform

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![MetaTrader 5](https://img.shields.io/badge/MetaTrader-5-orange.svg)](https://www.metatrader5.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.x-red.svg)](https://pytorch.org/)
[![CatBoost](https://img.shields.io/badge/CatBoost-1.2-00BFFF.svg)](https://catboost.ai/)

A production-grade algorithmic trading platform for MetaTrader 5, built in Python. It combines classical quantitative strategies with modern deep learning ensemble models, regime-aware risk management, and a full-stack desktop/web GUI.

---

## Key Features

- **MetaTrader 5 Integration** -- live and backtest execution via the official Python `MetaTrader5` API
- **90+ Feature Pipeline** -- modular indicator computation with SHAP-based feature selection
- **CatBoost Meta-Labeling** -- gradient boosting filters primary signals before execution
- **Multi-Architecture Deep Stack** -- sLSTM, GRU, TCN, and Mamba-style sequence models trained per timeframe
- **XGBoost Director** -- stacks deep sequence outputs into a final SELL / HOLD / BUY decision
- **Regime Detection** -- GMM-based unsupervised market regime classification with HMM anomaly overlay
- **Triple Barrier Labeling** -- probability-calibrated forward-return labels for supervised training
- **Fractional Differentiation** -- tunable memory-retention for stationarity without losing signal
- **Purged Walk-Forward** -- embargo-separated time-series cross-validation
- **Institutional Risk Engine** -- Bayesian network, Monte Carlo VaR, Kelly sizing, dynamic leverage
- **Portfolio Optimization** -- volatility parity, correlation-aware rebalancing, multi-symbol weight caps
- **Adaptive Scalper Layer** -- session-filtered micro-structure scalping with RL constraints
- **Sentiment Integration** -- FinBERT-based news sentiment pipeline (optional)
- **ONNX Export** -- trained models exportable to ONNX for native MQL5 Expert Advisor deployment
- **Web UI** -- React + FastAPI dashboard for remote monitoring and control
- **GPU-Ready Training** -- CUDA / AMP / GradScaler / torch.compile support for deep models

---

## Architecture Overview

```
MT5 Terminal
    |
    v
[Data Manager] --> OHLCV cache (cache/)
    |
    v
[Feature Pipeline] --> 90+ indicators, regime labels, fractional differentiation
    |
    v
[Signal Engine]
    |-- Primary signal (momentum / mean-reversion / risk-off)
    |-- CatBoost meta-labeling gate
    |-- Tree Ensemble (RandomForest + XGBoost)
    |-- Deep Sequence Stack (sLSTM / GRU / TCN / Mamba)
    |-- XGBoost Director (final 3-class decision)
    |
    v
[Risk Manager] --> ATR stops, Bayesian VaR, Kelly sizing, drawdown limits
    |
    v
[Trade Manager] --> MT5 order execution, trailing stop, dynamic TP, position management
```

---

## Project Structure

```
AI-Quant-Platform/
|-- main.py                     # Entry point (CLI + GUI modes)
|-- config.py                   # AppConfig dataclass, JSON load/save
|-- config.json                 # Runtime config (git-ignored, use config.example.json)
|-- mt5_connector.py            # MetaTrader 5 Python API wrapper
|-- data_manager.py             # OHLCV download, cache, resampling
|-- data_lake.py                # MarketDataSnapshot abstraction
|-- strategies.py               # Momentum, Mean-Reversion, indicator computation
|-- regime.py                   # Market regime classification
|-- signal_engine.py            # Primary signal + meta-labeling + ensemble
|-- ml_model.py                 # CatBoost meta-model training/inference
|-- risk_manager.py             # Position sizing, SL/TP, drawdown protection
|-- trade_manager.py            # MT5 order lifecycle management
|-- backtester.py               # Python backtest engine (Backtrader + MT5 parity)
|-- mt5_tester.py               # Real MT5 Strategy Tester launcher
|-- layer_presets.py            # Stack scenarios and layer toggle presets
|-- feature_contract.py         # Feature set fingerprinting for model compatibility
|-- feature_selection.py        # SHAP + correlation feature filtering
|-- adaptive_slippage.py        # Dynamic slippage estimation
|-- performance_score.py        # Backtest scoring and ranking
|-- performance_metrics.py      # PnL, Sharpe, win-rate, drawdown metrics
|-- quality_gates.py            # Model promotion quality gates
|-- training_fingerprint.py     # Training run fingerprinting
|-- model_lifecycle.py          # Model version management
|-- model_compatibility.py      # Cross-version model compatibility checks
|-- online_meta_learner.py      # Online learning meta-layer
|-- multi_scale_regime.py       # Multi-timeframe regime fusion
|-- session_gate.py             # Live session gating logic
|-- workspace_structure.py      # Project directory structure helper
|
|-- features/                   # Feature pipeline modules
|   |-- feature_pipeline.py     # Core feature computation
|   |-- store/                  # Feature store with versioning
|
|-- models/                     # Trained model artifacts (git-ignored)
|   |-- catalog/                # Model status and metadata
|   |-- sequence/               # Deep sequence model checkpoints
|   |-- tabular/                # Tree ensemble models
|
|-- training/                   # Training orchestration
|   |-- pipelines/              # Mamba2 trainer, sequence trainers
|   |-- registry/               # Model registry
|   |-- runtime/                # Training runtime helpers
|
|-- orchestration/              # High-level workflow orchestrators
|   |-- backtest_orchestrator.py
|   |-- training_orchestrator.py
|   |-- live_orchestrator.py
|   |-- signal_stack_factory.py
|   |-- director_stack_factory.py
|
|-- quantum/                    # Advanced quant modules
|   |-- risk.py                 # Bayesian risk engine
|   |-- meta_learner.py         # Bayesian meta-learner
|   |-- institutional_profile.py
|   |-- patterns.py             # Hawkes / GNN / ViT pattern detectors
|   |-- contracts.py            # Institutional contracts
|
|-- portfolio/                  # Portfolio optimization
|   |-- optimizer.py            # Volatility parity, correlation-aware rebalancing
|
|-- monitoring/                 # Runtime monitoring
|   |-- drift_detection.py      # Feature drift and concept drift detection
|
|-- institutional_engine/       # Institutional-grade execution
|   |-- NativeOnnxBot.mq5      # MQL5 Expert Advisor for native ONNX inference
|   |-- onnx_exporter.py       # Python-to-ONNX model export
|   |-- zmq_bridge.py          # ZeroMQ bridge between Python and MT5
|   |-- online_learner.py      # Online learning updater
|   |-- portfolio_manager.py   # Multi-symbol portfolio management
|   |-- risk_state_updater.py  # Real-time risk state sync
|   |-- options_flow.py        # Options flow analysis
|   |-- threshold_sweep.py     # Parameter sweep automation
|   |-- weekend_trainer.py     # Weekend retraining scheduler
|
|-- serving/                    # External model serving
|   |-- mamba2_wsl/            # WSL2 Mamba2 sidecar
|   |-- mamba3_linux/          # Linux Mamba3 sidecar
|   |-- onnx_runtime/          # ONNX Runtime server
|   |-- market_intelligence/   # Market intelligence service
|
|-- web_ui/                     # Web dashboard
|   |-- backend/               # FastAPI server
|   |-- frontend/              # React + Tailwind + Vite
|
|-- ui.py                       # Desktop Tkinter GUI
|-- ui_controllers/             # GUI controller logic
|-- ui_panels/                  # GUI panel widgets
|
|-- datasets/                   # Training/research datasets (git-ignored)
|-- research/                   # Research reports and leaderboards
|-- scripts/                    # Utility scripts
|-- tools/                      # Parameter sweep and analysis tools
|-- tests/                      # Pytest test suite
|-- docs/                       # Documentation and roadmaps
|-- assets/                     # Logo, icons, images
```

---

## Quick Start

### Prerequisites

- Windows 10/11 with MetaTrader 5 installed
- Python 3.11+
- CUDA-enabled GPU (optional, for deep model training)

### Installation

```bash
git clone https://github.com/your-username/AI-Quant-Platform.git
cd AI-Quant-Platform
python -m pip install -r requirements.txt
```

### Configuration

1. Copy the example config:
   ```bash
   cp config.example.json config.json
   ```

2. Edit `config.json` and fill in your MT5 credentials:
   - `terminal_path` -- path to your MT5 `terminal64.exe`
   - `mt5_login` -- your MT5 account number
   - `mt5_server` -- your broker server name
   - `password_file` -- path to a `password.txt` file containing:
     ```
     login 12345678
     password YourPassword
     server YourBroker-Demo
     ```

3. For the Web UI:
   ```bash
   cp web_ui/.env.example web_ui/.env
   # Edit web_ui/.env with your PROJECT_ROOT path
   ```

### Run

**Desktop GUI:**
```bash
python main.py --mode ui
```

**CLI backtest:**
```bash
python main.py --mode backtest --symbols XAUUSD --timeframe M15 --bars 10000
```

**CLI live (dry-run):**
```bash
python main.py --mode live --symbols XAUUSD --timeframe M15 --dry-run
```

**Web UI:**
```bash
python web_ui/start_backend.py
python web_ui/start_frontend.py
```

---

## Modes

| Mode | Description |
|------|-------------|
| `ui` | Launch desktop Tkinter GUI |
| `backtest` | Run Python backtest with historical data |
| `mt5-tester` | Run real MT5 Strategy Tester |
| `live` | Start live trading loop |
| `train-stack` | Train full model stack from a dataset manifest |
| `train-manifest` | Train from a training manifest |
| `build-training-dataset` | Build training dataset from research snapshots |
| `research-dataset` | Create research dataset snapshots |
| `symbols` | Search and list available MT5 symbols |

---

## Training Pipeline

The `train-stack` mode trains a complete model ensemble from a single dataset manifest:

1. **Build training dataset** -- converts research snapshots to training format
2. **CatBoost meta-model** -- gradient boosting with triple-barrier labels
3. **Tree Ensemble** -- RandomForest + XGBoost tabular stack
4. **Deep Sequence Stack** -- per-timeframe training of:
   - xLSTM / sLSTM
   - GRU
   - TCN (Temporal Convolutional Network)
   - Mamba-style SSM
5. **XGBoost Director** -- final ensemble layer stacking all model outputs

**Artifacts produced:**
```
models/<symbol>_<timeframe>.cbm              # CatBoost model
models/tabular/<symbol>_<timeframe>_trees.pkl # Tree ensemble
models/sequence/<symbol>_<timeframe>_multi_arch_stack.pkl  # Deep stack
models/catalog/<symbol>_<timeframe>_stack_status.json      # Status metadata
research/reports/multi_model_train_report_*.json           # Training report
```

---

## Deep Stack Architecture

The `multi_arch_stack` backend is the core deep learning pipeline:

```
Input: Multi-timeframe OHLCV (M15, M30, H1, H4, D1)
    |
    v
[Per-Timeframe Feature Computation]
    |
    +---> sLSTM block ----+
    +---> GRU block ------+---> [Concatenate outputs]
    +---> TCN block ------+         |
    +---> Mamba block ----+         v
                           [XGBoost Director]
                                 |
                                 v
                           SELL / HOLD / BUY  (3-class)
```

Each architecture outputs a 3-class probability vector (SELL=0, HOLD=1, BUY=2). The XGBoost director learns optimal stacking weights across architectures and timeframes.

---

## Risk Management

| Layer | Mechanism |
|-------|-----------|
| Position Sizing | Risk-per-trade percentage with Kelly criterion |
| Stop Loss | ATR-based dynamic stops |
| Take Profit | ATR-based with dynamic adjustment |
| Trailing Stop | ATR-based trailing with model confidence scaling |
| Drawdown Protection | Max drawdown circuit breaker, daily loss limit |
| Consecutive Loss Gate | Pause after N consecutive losses |
| Bayesian VaR | Monte Carlo Value-at-Risk with 750 paths |
| Regime-Aware Sizing | Volatility-scaled position multipliers |
| Portfolio Overlay | Multi-symbol correlation-aware weight caps |
| AI Exit Layer | ML-based early exit and hold threshold management |

---

## Stack Scenarios

The platform ships with pre-configured layer presets:

| Scenario | Description |
|----------|-------------|
| `quant_smc` | Smart Money Concepts with full feature pipeline |
| `deep_hud_stack` | Full deep sequence stack with HUD display |
| `balanced` | Moderate feature set for general use |
| `live_safe` | Conservative preset optimized for live trading |
| `sai_alpha` | Research-oriented alpha discovery preset |

Each scenario configures which layers, features, and models are active.

---

## Web UI

The web dashboard provides:

- **Dashboard** -- real-time PnL, open positions, signal overview
- **Training** -- launch and monitor model training runs
- **Models** -- model catalog, version management, health status
- **Settings** -- live configuration editing
- **Logs** -- real-time log streaming

**Tech stack:** React 19 + Tailwind CSS + Vite (frontend), FastAPI + uvicorn (backend)

---

## Desktop GUI

The Tkinter desktop interface includes:

- Symbol selector with MT5-style market watch
- Timeframe / bars / date range / deposit controls
- Risk control panel
- Backtest and MT5 Tester launch buttons
- Live trading controls (start / stop / dry-run)
- Layers tab -- toggle model layers and scenarios
- HUD tab -- real-time multi-timeframe model decisions
- Model Health tab -- model accuracy, samples, backend status
- Training tab -- launch training with parameter controls
- Log viewer

---

## GPU Training

The deep training pipeline supports CUDA acceleration:

- Automatic CPU fallback if CUDA is unavailable
- AMP (Automatic Mixed Precision) with GradScaler
- Pin memory and multi-worker DataLoaders
- Optional `torch.compile` for inference speedup

**Recommended setup:**
- Python 3.11 + CUDA 12.8
- PyTorch with CUDA support: `pip install torch --index-url https://download.pytorch.org/whl/cu128`
- GPU: RTX 3090 or better for full-scale training

---

## MT5 Strategy Tester

The platform can launch the real MT5 Strategy Tester (not just Python simulation):

- Uses a separate portable MT5 terminal to avoid conflicts
- Generates signal CSV files for the tester EA
- Produces HTML reports with full trade analysis
- Supports `Model=4` (real ticks) with execution delay simulation

---

## Next-Gen Foundation Stack

An experimental `next_gen` stack family adds foundation model features:

- **TimesFM** -- Google's time-series foundation model
- **Chronos** -- Amazon's probabilistic time-series model
- **Moirai** -- Salesforce's universal time-series model

These provide cross-asset pretrained features that augment the native indicator pipeline.

---

## Testing

```bash
# Run unit tests
python -m pytest tests/ -q

# Run with verbose output
python -m pytest tests/ -v

# Run only lightweight tests (skip heavy ML imports)
python -m pytest tests/ -q -m "not heavy"
```

---

## Documentation

Detailed documentation lives in `docs/`:

- `BOT_GUIDE.md` -- complete user guide
- `ARCHITECTURE_BOUNDARIES.md` -- module dependency rules
- `DEPENDENCY_ENVIRONMENTS.md` -- Python environment setup
- `PROJECT_STRUCTURE.md` -- detailed file descriptions
- `INSTALL_ON_ANOTHER_PC.md` -- deployment guide

---

## License

This project is for educational and research purposes. Trading involves substantial risk of loss.

---

## Disclaimer

This software is provided as-is for educational purposes. Algorithmic trading carries significant financial risk. The authors are not responsible for any losses incurred through use of this platform. Always test thoroughly on demo accounts before live deployment.
