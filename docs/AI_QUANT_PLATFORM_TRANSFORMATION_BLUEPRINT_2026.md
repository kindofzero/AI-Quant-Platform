# AI Quant Platform — Transformation Blueprint 2026

> **Document metadata**
>
> | Field | Value |
> |---|---|
> | Created | 2026-06-14 |
> | Author | GLM-5P1-Fast (Fireworks AI), opencode CLI assistant |
> | Model ID | fireworks-ai/accounts/fireworks/routers/glm-5p1-fast |
> | Session | Interactive analysis of `D:\MT5_robot\017_CatBoost` |
> | Purpose | Comprehensive proposal for transforming the AI Quant Platform from a desktop ML application into a production-grade algorithmic trading platform with modern AI stack |
> | Status | Blueprint — requires human review and prioritization before implementation |

---

## Table of Contents

1. [Current State Diagnosis](#1-current-state-diagnosis)
2. [Critical Problems](#2-critical-problems)
3. [Phase 1 — Foundation Hardening](#3-phase-1--foundation-hardening)
4. [Phase 2 — Architecture Refactoring](#4-phase-2--architecture-refactoring)
5. [Phase 3 — Modern AI Stack 2026](#5-phase-3--modern-ai-stack-2026)
6. [Phase 4 — Production Infrastructure](#6-phase-4--production-infrastructure)
7. [Phase 5 — Advanced Scenarios 2026](#7-phase-5--advanced-scenarios-2026)
8. [Priority Matrix](#8-priority-matrix)
9. [Minimal Viable "Real Bot 2026" in 4 Weeks](#9-minimal-viable-real-bot-2026-in-4-weeks)
10. [What NOT to Do](#10-what-not-to-do)
11. [Target Architecture Schema](#11-target-architecture-schema)
12. [Appendix A — Codebase Audit Summary](#appendix-a--codebase-audit-summary)
13. [Appendix B — Implemented vs Stubbed](#appendix-b--implemented-vs-stubbed)
14. [Appendix C — Test Coverage Gap Analysis](#appendix-c--test-coverage-gap-analysis)

---

## 1. Current State Diagnosis

The project at `D:\MT5_robot\017_CatBoost` is a sophisticated desktop trading application for MetaTrader 5 that combines classical strategies with ML/DL models for signal generation and filtering.

### What already works well

| Component | Assessment |
|---|---|
| CatBoost meta-model with purged walk-forward | Production-grade, parallel fold fitting |
| Multi-architecture sequence stack (9 PyTorch archs) | Functional, complex but working |
| Foundation models (TimesFM, Chronos, Moirai) | Functional with graceful degradation |
| DuckDB data lake with parquet storage | Production-grade catalog |
| Feature contract system | Prevents silent feature drift |
| Model versioning and artifact health | Version activation gates work |
| WSL Mamba-2 / Linux Mamba-3 bridges | Functional HTTP sidecar architecture |
| Risk manager | Clean, well-tested, ATR-based |
| Trade manager | Clean MT5 integration with dry-run |
| 18 orchestrators | Proper separation of concerns |
| Config system with 200+ parameters | Granular but functional |

### Architecture strengths

1. **Multi-model ensemble is genuinely sophisticated** — CatBoost + sequence + tree ensemble + FinRL + foundation + quantum meta-learner, all with configurable blend weights and multiple filter/gate stages.
2. **Walk-forward validation with proper embargo** — The purged walk-forward in `ml_model.py` correctly accounts for holding-period label lookahead.
3. **Feature contract system** — `feature_contract.py` and `quantum/institutional_profile.py` provide a structured, hashable contract between training and inference features.
4. **Model registry and artifact health** — Versioning and health checks prevent broken models from being activated.
5. **Separation of frozen deployable vs research backtests** — Enforced via `mt5_parity_mode` and `frozen_inference` flags.
6. **Data lake with DuckDB catalog** — Parquet-based storage with DuckDB catalog, data quality auditing, and zone-based organization.
7. **Multiple backends with graceful fallback** — LSTM supports 5 backends; foundation models degrade when unavailable.

---

## 2. Critical Problems

| # | Problem | Impact | Severity |
|---|---|---|---|
| 1 | Test coverage ~10% | No tests for signal_engine, backtester, any model, any orchestrator | **CRITICAL** |
| 2 | Mamba2Core is a scaffold, not a model | Entire WSL-Mamba2 infrastructure trains nothing | **HIGH** |
| 3 | TimeGPT/TTM are stubs returning neutral values | Listed in UI and config but non-functional | **HIGH** |
| 4 | Monitoring = 1 file (drift_detection.py) | No runtime alerts, latency tracking, execution monitoring | **HIGH** |
| 5 | Portfolio optimizer = 62 lines placeholder | No cross-asset allocation, correlation guard, risk budgeting | **HIGH** |
| 6 | signal_engine.py is a God class (1200+ lines) | Untestable, unseparable, highest-risk module | **HIGH** |
| 7 | Ray RLlib / DreamerV3 blocked with RuntimeError | UI buttons exist but cannot run | **MEDIUM** |
| 8 | No git repository | No history, no rollback, no CI/CD | **HIGH** |
| 9 | Excessive getattr(config, "key", default) coupling | Typo in config key silently falls back, untyped | **MEDIUM** |
| 10 | Duplicated logic between backtester and trade_manager | Trailing stop, AI exit, entry confidence duplicated → parity bugs | **MEDIUM** |
| 11 | Tkinter-only GUI | No remote access, no mobile, no monitoring dashboard | **MEDIUM** |
| 12 | "Quantum" branding is misleading | No quantum computing; deterministic weighted averaging | **LOW** |

---

## 3. Phase 1 — Foundation Hardening

**Timeline**: 2–3 weeks
**Principle**: Fix the foundation before building anything new. Without tests and typed config, every new feature is a risk.

### 3.1 Git + CI/CD

```
git init
→ .gitignore (cache/, models/*.cbm, __pycache__/, *.pkl, catboost_info/, .runtime/, data/lake/, logs/, outputs/)
→ initial commit
→ GitHub / GitLab repository
→ branch protection on main
→ CI pipeline: ruff + mypy + pytest --tb=short -m "not heavy"
→ pre-commit hooks: ruff, trailing whitespace, no-commit-to-main
```

### 3.2 Critical Tests (target 60% coverage)

Priority by risk:

| Module | Priority | Why | Target tests |
|---|---|---|---|
| `signal_engine.py` | P0 | Most complex, untested, God class | smoke + pipeline stages + edge cases |
| `backtester.py` | P0 | Live-backtest parity depends on this | execution replay + SL/TP intrabar + parity |
| `multi_arch_stack.py` | P0 | 9 architectures, walk-forward | each arch smoke + director aggregation |
| `trade_manager.py` | P1 | Real money at stake | open/close/modify + dry-run + error recovery |
| `ml_model.py` | P1 | Core production model | walk-forward parity + calibration + embargo |
| `next_gen_foundation_service.py` | P2 | Foundation inference | TimesFM/Chronos/Moirai smoke |
| `data_manager.py` | P2 | Data integrity | caching + chunked download + encoding |
| `orchestration/*.py` | P2 | Glue logic | each orchestrator smoke |

Strategy for each module:
1. **Smoke test** — import + basic flow (no GPU required)
2. **Property test** — verify invariants (e.g., "probabilities always sum to ~1.0")
3. **Regression test** — known bugs documented and verified as fixed

### 3.3 Remove stubs and dead layers

- **Mamba2Core**: Either implement `fit()` with real Mamba-2 architecture (see Phase 3.2), or delete the scaffold and keep only the WSL sidecar as the training path.
- **TimeGPT / TTM**: Remove from UI choices until implemented, or replace with working models (see Phase 3.1).
- **Ray RLlib / DreamerV3**: Either integrate properly (see Phase 3.4), or remove the UI buttons and config keys that trigger `RuntimeError`.

### 3.4 Typed config instead of getattr

Current anti-pattern (50+ occurrences):

```python
float(getattr(self.config, "some_key", default) or default)
```

Replace with structured config sections:

```python
@dataclass
class SignalEngineConfig:
    ml_probability_threshold: float = 0.57
    entry_confidence_threshold: float = 0.18
    countertrend_buy_filter_enabled: bool = True
    countertrend_buy_confidence_ceiling: float = 0.35
    bearish_reversal_sell_enabled: bool = True
    # ...

@dataclass
class ExecutionConfig:
    atr_stop_multiple: float = 1.8
    take_profit_multiple: float = 2.4
    spread_points_backtest: float = 12.0
    backtest_slippage_points: float = 3.0
    # ...

@dataclass
class MonitoringConfig:
    drift_psi_threshold: float = 0.25
    max_drawdown_pct: float = 0.20
    # ...

class SignalEngine:
    def __init__(self, config: SignalEngineConfig, ...):
        self.cfg = config  # typed, IDE-autocompleted, mypy-checked
```

Benefits:
- IDE autocompletion and type checking
- Typo in key = `AttributeError` instead of silent default
- mypy catches invalid types at lint time
- Self-documenting: each config section groups related parameters

---

## 4. Phase 2 — Architecture Refactoring

**Timeline**: 3–4 weeks
**Principle**: Separate concerns, eliminate duplication, enable independent testing.

### 4.1 Split SignalEngine God Class

Current `signal_engine.py` (1200+ lines) → pipeline of composable filters:

```
signals/
  pipeline.py              — SignalPipeline: ordered sequence of filters
  filters/
    countertrend.py        — CountertrendBuyFilter
    bearish_reversal.py    — BearishReversalSellFilter
    regime_ev.py           — RegimeEVFilter
    quantum_meta.py        — QuantumMetaLearnerFilter
    top_down_gate.py       — TopDownMultiTimeframeGate
    ai_exit_gate.py        — AIExitEntryGate
    uncertainty.py         — EnsembleUncertaintyFilter
    session.py             — SessionFilter
  aggregators/
    director.py            — DirectorSignalAggregator
  context.py               — SignalContext dataclass
  types.py                 — Signal, Action, FilterResult
```

Each filter implements a simple protocol:

```python
from protocol import Protocol

class SignalFilter(Protocol):
    def apply(self, signal: Signal, context: SignalContext) -> Signal: ...
```

SignalPipeline — chain of responsibility with audit trail:

```python
class SignalPipeline:
    def __init__(self, filters: list[SignalFilter]):
        self.filters = filters

    def apply(self, signal: Signal, context: SignalContext) -> Signal:
        audit_trail = []
        for f in self.filters:
            before = signal
            signal = f.apply(signal, context)
            audit_trail.append({
                "filter": f.__class__.__name__,
                "passed": signal.action != Action.HOLD or before.action == Action.HOLD,
                "reason": signal.hold_reason if signal.action == Action.HOLD else "",
            })
        signal.audit_trail = audit_trail
        return signal
```

Benefits:
- Each filter testable in isolation
- Audit trail for every decision (critical for post-trade analysis)
- Enable/disable filters without recompilation
- New filters added without touching existing code

### 4.2 Execution layer separate from signal logic

Currently `backtester.py` and `trade_manager.py` duplicate:
- ATR-based trailing stop logic
- AI exit close management
- Entry confidence gating

Any divergence creates live-vs-backtest parity bugs.

```
execution/
  sltp_calculator.py       — single SL/TP/trailing calculation (used by both backtest and live)
  position_manager.py      — position state, P&L, modifications
  order_router.py          — dispatch to MT5 or simulated broker
  reconciliation.py       — compare expected vs actual execution
  journal.py              — trade journal with structured data model
```

`sltp_calculator.py` is the single source of truth:

```python
class SLTPCalculator:
    """Used by both backtester and live trade_manager"""
    def compute_initial_stop(self, entry_price: float, atr: float, side: str, multiplier: float) -> float: ...
    def compute_take_profit(self, entry_price: float, atr: float, side: str, multiplier: float) -> float: ...
    def compute_trailing_stop(self, current_price: float, atr: float, side: str, multiplier: float) -> float: ...
    def apply_ai_exit(self, hold_probability: float, close_threshold: float, force_close_threshold: float) -> str: ...
```

### 4.3 Async live loop

Current: synchronous `while True: sleep(refresh_seconds)`. Blocks UI, cannot handle multiple symbols efficiently.

Target:

```python
import asyncio

class LiveLoop:
    async def run(self):
        async for bar in self.broker.stream_bars():
            signal = await self.pipeline.apply(bar, self.context)
            if signal.action != Action.HOLD:
                await self.executor.execute(signal)
            await self.monitor.check_health()

    async def manage_positions(self):
        while True:
            for position in self.executor.open_positions:
                await self.executor.check_trailing(position)
                await self.executor.check_ai_exit(position)
            await asyncio.sleep(5)
```

MT5 calls wrapped with `asyncio.to_thread()` to avoid blocking the event loop:

```python
async def fetch_bars(self, symbol: str, timeframe: str, count: int) -> pd.DataFrame:
    return await asyncio.to_thread(mt5.copy_rates_from_pos, symbol, timeframe, 0, count)
```

### 4.4 Model Registry with promotion stages

Current: models are either "trained" or "not trained". Need intermediate stages:

```python
from enum import Enum

class ModelStage(Enum):
    CANDIDATE = "candidate"    # just trained, has not seen live data
    SHADOW = "shadow"          # runs in parallel with live, does not execute
    PAPER = "paper"            # executes on paper trading account
    LIVE = "live"              # real money
    ARCHIVED = "archived"      # replaced by newer model

class ModelRegistry:
    def promote(self, model_id: str, from_stage: ModelStage, to_stage: ModelStage) -> None:
        self._validate_quality_gates(model_id, to_stage)
        self._validate_feature_contract(model_id)
        self._validate_artifact_health(model_id)
        self._update_stage(model_id, to_stage)
        self._log_promotion(model_id, from_stage, to_stage)

    def get_shadow_inference(self, symbol: str, timeframe: str) -> InferenceResult:
        """Parallel inference without execution — for comparison"""
        ...

    def rollback(self, model_id: str, to_stage: ModelStage) -> None:
        """Emergency rollback to previous stable model"""
        ...
```

Quality gates per promotion:

| Transition | Required gates |
|---|---|
| candidate → shadow | Walk-forward accuracy > threshold, no missing artifacts |
| shadow → paper | Shadow vs live divergence < 15% for 48h, drift PSI < 0.15 |
| paper → live | Paper Sharpe > 0.5 for 2 weeks, max drawdown < 15%, no parity bugs |
| live → archived | Manual trigger only, successor model must be in LIVE stage |

---

## 5. Phase 3 — Modern AI Stack 2026

**Timeline**: 4–6 weeks
**Principle**: Replace stubs with real SOTA models, add uncertainty quantification.

### 5.1 Replace stubs with working foundation models

| Current stub | Replacement | Reason |
|---|---|---|
| TimeGPT (external API) | **Moirai-1.1-R** (Salesforce, open-source) | No API key needed, transformer-based, Apache 2.0 |
| TTM / TinyTimeMixer | **TTM-520M** (IBM, HuggingFace) | Open-source, FGPG architecture, permissive license |
| Mamba2Core scaffold | **mamba2-ssm** (pip install mamba2-ssm) | Real Mamba-2 SSD architecture, CUDA-native |

New models to add:

| Model | Purpose | License |
|---|---|---|
| **Chronos-2-Bolt** (Amazon) | Zero-shot probabilistic forecasting | Apache 2.0 |
| **Lag-Llama** | Probabilistic time series, uncertainty quantification | MIT |
| **Moment** (CMU) | Time series foundation + representation learning | MIT |
| **PatchTST** | Patch-based transformer, SOTA on long-horizon | MIT |

Integration pattern (consistent with existing `next_gen_foundation_service.py`):

```python
class FoundationModelRegistry:
    models = {
        "timesfm": TimesFMAdapter,
        "chronos": ChronosAdapter,
        "chronos2": Chronos2Adapter,
        "moirai": MoiraiAdapter,
        "moirai_1_1": Moirai11Adapter,
        "lag_llama": LagLlamaAdapter,
        "moment": MomentAdapter,
        "ttm": TTMAdapter,
    }
```

### 5.2 Real Mamba-2 implementation

Replace scaffold with actual training:

```python
from mamba2 import Mamba2  # pip install mamba2-ssm

class Mamba2SequenceModel(nn.Module):
    def __init__(self, d_model: int = 128, n_layer: int = 4, d_state: int = 64):
        super().__init__()
        self.backbone = Mamba2(
            d_model=d_model,
            d_state=d_state,
            n_layer=n_layer,
        )
        self.head = nn.Linear(d_model, 3)  # SELL / HOLD / BUY

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (batch, seq_len, d_model)
        hidden = self.backbone(x)
        return self.head(hidden[:, -1, :])  # last timestep → 3 classes
```

Training pipeline:

```python
class Mamba2TrainingPipeline:
    def train(self, dataset: pd.DataFrame, config: Mamba2Config) -> TrainingReport:
        model = Mamba2SequenceModel(
            d_model=config.d_model,
            n_layer=config.n_layer,
        )
        optimizer = torch.optim.AdamW(model.parameters(), lr=config.learning_rate)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=config.epochs)

        for epoch in range(config.epochs):
            for batch in dataloader:
                output = model(batch.features)
                loss = F.cross_entropy(output, batch.labels)
                loss.backward()
                optimizer.step()
                scheduler.step()

        return TrainingReport(model=model, metrics=evaluate(model, val_loader))
```

### 5.3 Diffusion-based uncertainty quantification

Replace "quantum meta-learner" (deterministic weighted average) with real uncertainty:

```python
class DiffusionUncertaintyHead(nn.Module):
    """
    Head that outputs mu + sigma instead of point estimate.
    sigma > threshold → model uncertain → reduce position size or skip trade.
    """
    def __init__(self, d_model: int, n_classes: int = 3):
        super().__init__()
        self.mu_head = nn.Linear(d_model, n_classes)
        self.sigma_head = nn.Linear(d_model, n_classes)

    def forward(self, x: torch.Tensor) -> torch.distributions.Normal:
        mu = self.mu_head(x)
        sigma = F.softplus(self.sigma_head(x)) + 1e-6  # > 0
        return torch.distributions.Normal(mu, sigma)

    def sample_decision(self, x: torch.Tensor, n_samples: int = 32) -> Decision:
        dist = self.forward(x)
        samples = dist.sample((n_samples,))  # (n_samples, n_classes)
        probs = F.softmax(samples, dim=-1).mean(dim=0)  # averaged probabilities
        uncertainty = samples.var(dim=0).mean().item()  # epistemic uncertainty
        return Decision(probs=probs, uncertainty=uncertainty)
```

Risk-aware position sizing based on uncertainty:

```python
def uncertainty_adjusted_size(base_size: float, uncertainty: float) -> float:
    """
    Low uncertainty (σ < 0.1) → full size
    Medium uncertainty (0.1 < σ < 0.3) → 0.5x size
    High uncertainty (σ > 0.3) → skip trade
    """
    if uncertainty > 0.3:
        return 0.0  # skip
    elif uncertainty > 0.1:
        return base_size * (1.0 - 2.0 * uncertainty)  # linear reduction
    return base_size
```

### 5.4 Real RL: DreamerV3 or PPO with reward shaping

Replace blocked RuntimeError with working integration:

```python
# Option A: stable-baselines3 PPO with custom reward (no extra deps)
from stable_baselines3 import PPO

class TradingRewardShaper:
    def reward(self, trade_result: TradeResult) -> float:
        base = trade_result.pnl / trade_result.entry_atr  # ATR-normalized
        penalty = -0.1 * abs(trade_result.max_drawdown_pct)
        bonus = 0.05 * (1.0 if trade_result.direction == trade_result.regime_direction else 0.0)
        return base + penalty + bonus

# Option B: DreamerV3 (separate pip install dreamerv3, isolated env)
# pip install dreamerv3
# dreamerv3 works in Linux/WSL only — run via WSL sidecar pattern
```

Reward shaping details:

```python
class ShapedReward:
    components = {
        "pnl_normalized": 1.0,       # primary: ATR-normalized P&L
        "drawdown_penalty": -0.15,   # penalize max adverse excursion
        "regime_alignment": 0.05,    # bonus for trading with regime
        "hold_time_penalty": -0.02,  # discourage holding too long
        "frequency_penalty": -0.01,  # discourage overtrading
    }
```

### 5.5 Graph Neural Network for cross-asset reasoning

Replace "proxy GNN" in `quantum/patterns.py` with real implementation:

```python
# pip install torch-geometric
import torch_geometric
from torch_geometric.nn import GATConv

class MarketGraphLayer(nn.Module):
    """
    Cross-asset correlation graph for portfolio reasoning.
    Each asset = node, correlation = edge weight.
    """
    def __init__(self, d_feat: int, n_heads: int = 2):
        super().__init__()
        self.gat = GATConv(d_feat, d_feat // n_heads, heads=n_heads, concat=True)
        self.norm = nn.LayerNorm(d_feat)

    def forward(self, node_features: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
        # node_features: (n_assets, d_feat) — each asset is a node
        # edge_index: correlation-based edges (top-k correlated pairs)
        updated = self.gat(node_features, edge_index)
        return self.norm(updated + node_features)  # residual + norm
```

Edge construction from correlation:

```python
def build_correlation_edges(returns: pd.DataFrame, top_k: int = 5, threshold: float = 0.3) -> torch.Tensor:
    corr = returns.corr().abs()
    edges = []
    for i in range(len(corr)):
        for j in range(i + 1, len(corr)):
            if corr.iloc[i, j] > threshold:
                edges.append([i, j])
                edges.append([j, i])
    return torch.tensor(edges, dtype=torch.long).t().contiguous()
```

### 5.6 Real Hawkes Process implementation

Replace rolling-window proxy with actual Hawkes:

```python
# pip install tick
from tick.hawkes import HawkesExpKern

class HawkesEventDetector:
    def fit(self, event_times: np.ndarray):
        self.model = HawkesExpKern(decays=2.0, max_iter=100)
        self.model.fit(event_times)

    def predict_intensity(self, current_time: float) -> float:
        return self.model.predict(self.model.decays, current_time)

    def detect_cluster(self, recent_times: np.ndarray, threshold: float = 3.0) -> bool:
        """Returns True if current intensity is above baseline × threshold"""
        baseline = self.model.baseline
        current_intensity = self.predict_intensity(recent_times[-1])
        return current_intensity > baseline.mean() * threshold
```

---

## 6. Phase 4 — Production Infrastructure

**Timeline**: 3–4 weeks
**Principle**: A trading platform without monitoring is gambling with extra steps.

### 6.1 Monitoring — full stack

```
monitoring/
  drift/
    psi_monitor.py           — Population Stability Index
    ks_monitor.py            — Kolmogorov-Smirnov test
    concept_drift.py         — DDM, EDDM, ADWIN algorithms
  metrics/
    model_metrics.py         — accuracy, directional accuracy, calibration Brier score
    execution_metrics.py     — slippage, fill rate, latency, rejection rate
    portfolio_metrics.py     — Sharpe, Sortino, max drawdown, turnover, concentration
  alerts/
    alert_manager.py         — rule → action mapping
    safe_mode.py             — auto-transition to safe mode on critical events
    notification.py          — email / Telegram / webhook notifications
  dashboards/
    metrics_exporter.py      — Prometheus / OpenTelemetry export
    streamlit_dashboard.py   — quick monitoring dashboard
```

Critical alerts:

```python
alerts = [
    # Data health
    Alert("stale_data_5min",       data_age > 5min,           Action.CHECK_DATA_FEED),
    Alert("missing_bars",          gap_in_bars > 3,           Action.CHECK_DATA_FEED),
    Alert("spread_spike_3x",       spread > 3 * baseline,     Action.WIDEN_SL_BUFFER),

    # Model health
    Alert("drift_psi_gt_015",      psi > 0.15,                Action.LOG_WARNING),
    Alert("drift_psi_gt_025",      psi > 0.25,                Action.RETRAIN_REQUEST),
    Alert("confidence_collapse",   avg_confidence < 0.30,     Action.SWITCH_TO_DRY_RUN),
    Alert("class_collapse",        single_class_ratio > 0.85, Action.RETRAIN_REQUEST),

    # Execution health
    Alert("slippage_gt_2x",        slippage > 2 * baseline,   Action.ALERT_OPERATOR),
    Alert("fill_delay_gt_5s",      fill_delay > 5s,           Action.ALERT_OPERATOR),
    Alert("order_rejected",        rejection_rate > 0.1,      Action.REDUCE_LOT_SIZE),

    # Portfolio health
    Alert("drawdown_gt_15pct",     drawdown > 0.15,           Action.REDUCE_POSITION_SIZE),
    Alert("drawdown_gt_25pct",     drawdown > 0.25,           Action.STOP_LIVE_TRADING),
    Alert("winrate_lt_48pct_50trades", win_rate < 0.48 and n_trades > 50, Action.SWITCH_TO_DRY_RUN),
    Alert("concentration_gt_40pct", max_symbol_weight > 0.40,  Action.SKIP_NEW_SAME_SYMBOL),
]
```

Safe mode transitions:

```python
class SafeModeController:
    """Automatic safety transitions"""
    NORMAL = "normal"
    CAUTIOUS = "cautious"        # reduce position sizes by 50%
    CONSERVATIVE = "conservative"  # reduce by 75%, skip weak signals
    DRY_RUN = "dry_run"          # no real orders, log only
    STOPPED = "stopped"          # no new signals, manage existing positions only

    transitions = {
        (NORMAL, "drawdown_gt_15pct"): CAUTIOUS,
        (CAUTIOUS, "drawdown_gt_20pct"): CONSERVATIVE,
        (CONSERVATIVE, "drawdown_gt_25pct"): DRY_RUN,
        (DRY_RUN, "drawdown_gt_35pct"): STOPPED,
    }

    def recover(self, current_mode: str) -> str:
        """Gradual recovery after 4h of no alerts"""
        recovery_map = {
            STOPPED: DRY_RUN,
            DRY_RUN: CONSERVATIVE,
            CONSERVATIVE: CAUTIOUS,
            CAUTIOUS: NORMAL,
        }
        return recovery_map.get(current_mode, current_mode)
```

### 6.2 Web Dashboard alongside Tkinter

Tkinter remains for local desktop. Add web access:

```
serving/api/
  fastapi_app.py     — REST API
  websocket.py       — real-time push (signals, positions, model health)
  auth.py            — JWT authentication
  models_api.py      — model management endpoints
  monitoring_api.py  — monitoring data endpoints
```

FastAPI endpoints:

```
# Model management
GET    /api/v1/models                    — list trained models + stage
GET    /api/v1/models/{id}               — model details + metrics
POST   /api/v1/train                     — trigger training
POST   /api/v1/models/{id}/promote       — promote model stage
POST   /api/v1/models/{id}/rollback      — emergency rollback

# Live trading
GET    /api/v1/signals/live              — current live signals
GET    /api/v1/positions                 — open positions
GET    /api/v1/equity                    — equity curve
POST   /api/v1/live/start                — start live trading
POST   /api/v1/live/stop                 — stop live trading

# Monitoring
GET    /api/v1/monitoring/drift           — drift status per model
GET    /api/v1/monitoring/execution       — execution quality metrics
GET    /api/v1/monitoring/alerts          — active alerts
GET    /api/v1/monitoring/safe_mode       — current safe mode state

# Real-time
WS     /ws/v1/stream                     — real-time event stream
```

Quick dashboard option (Streamlit):

```python
import streamlit as st

st.title("AI Quant Platform")
col1, col2, col3 = st.columns(3)
col1.metric("Active Model", "M#042 — XAUUSD.r M15")
col2.metric("Director Action", "BUY", delta="+0.65 confidence")
col3.metric("Safe Mode", "NORMAL")
st.line_chart(equity_curve)
st.dataframe(positions_table)
```

### 6.3 Portfolio Engine — real implementation

```
portfolio/
  allocator/
    position_allocator.py     — Kelly / risk parity / equal risk contribution
    capital_allocator.py      — cross-symbol capital distribution
  exposure/
    exposure_manager.py       — net/gross exposure caps
    correlation_guard.py      — don't open >N correlated positions
  constraints/
    drawdown_budget.py        — daily/weekly drawdown budget
    max_positions.py          — overall position limit
    sector_cap.py             — per-sector exposure cap
  analytics/
    equity_monitor.py         — real-time equity tracking
    attribution.py            — P&L attribution by model/symbol/regime
```

Kelly criterion position sizing:

```python
def kelly_fraction(win_rate: float, avg_win: float, avg_loss: float) -> float:
    """Kelly criterion with 50% fractional Kelly for safety"""
    if avg_loss == 0 or win_rate <= 0:
        return 0.0
    b = avg_win / avg_loss
    f = (win_rate * b - (1 - win_rate)) / b
    f = max(0.0, min(f, 0.25))  # hard cap at 25%
    return f * 0.5  # half-Kelly for production safety
```

Correlation guard:

```python
class CorrelationGuard:
    def __init__(self, max_correlated: int = 2, correlation_threshold: float = 0.7):
        self.max_correlated = max_correlated
        self.threshold = correlation_threshold

    def can_open_position(self, symbol: str, existing: list[str], corr_matrix: pd.DataFrame) -> bool:
        correlated_count = 0
        for existing_symbol in existing:
            if corr_matrix.loc[symbol, existing_symbol] > self.threshold:
                correlated_count += 1
                if correlated_count >= self.max_correlated:
                    return False
        return True
```

Risk parity allocation:

```python
def risk_parity_weights(volatilities: np.ndarray, max_weight: float = 0.35) -> np.ndarray:
    """Inverse-volatility weighting with concentration cap"""
    inv_vol = 1.0 / volatilities
    weights = inv_vol / inv_vol.sum()
    # Cap any single symbol at max_weight
    weights = np.minimum(weights, max_weight)
    weights /= weights.sum()  # renormalize
    return weights
```

### 6.4 Execution reconciliation

```python
@dataclass
class ReconciliationReport:
    order_id: str
    slippage_points: float
    fill_delay_ms: float
    intended_volume: float
    filled_volume: float
    partial_fill: bool
    intended_price: float
    filled_price: float
    timestamp: datetime

class ExecutionReconciler:
    """Compare expected execution with actual execution"""
    def reconcile(self, intended: Order, filled: OrderResult) -> ReconciliationReport:
        point_size = self._point_size(intended.symbol)
        slippage = (filled.price - intended.price) / point_size
        if intended.side == "SELL":
            slippage = -slippage  # negative slippage = favorable
        delay = (filled.filled_at - intended.submitted_at).total_seconds() * 1000
        return ReconciliationReport(
            order_id=intended.order_id,
            slippage_points=slippage,
            fill_delay_ms=delay,
            intended_volume=intended.volume,
            filled_volume=filled.volume,
            partial_fill=filled.volume < intended.volume,
            intended_price=intended.price,
            filled_price=filled.price,
            timestamp=datetime.utcnow(),
        )

    def execution_quality_score(self, reports: list[ReconciliationReport]) -> float:
        """0.0 = terrible, 1.0 = perfect execution"""
        avg_slippage = np.mean([abs(r.slippage_points) for r in reports])
        avg_delay = np.mean([r.fill_delay_ms for r in reports])
        partial_rate = np.mean([r.partial_fill for r in reports])
        slippage_score = max(0, 1.0 - avg_slippage / 5.0)  # 5 points = 0 score
        delay_score = max(0, 1.0 - avg_delay / 3000.0)  # 3s = 0 score
        fill_score = 1.0 - partial_rate
        return (slippage_score + delay_score + fill_score) / 3.0
```

---

## 7. Phase 5 — Advanced Scenarios 2026

**Timeline**: 4–8 weeks
**Principle**: These are differentiators — features that make this platform competitive with institutional quant desks.

### 7.1 Multi-timeframe confluence engine

Current: multi-TF data collected but used only in sequence models. Need explicit confluence scoring:

```python
@dataclass
class ConfluenceScore:
    direction: int          # -1, 0, +1
    strength: float         # 0.0–1.0
    agreement_pct: float    # what % of timeframes agree
    dominant_timeframe: str # which TF drives the decision

class TimeframeConfluenceEngine:
    """
    D1 trend = UP     → bias = long   (weight 0.35)
    H4 structure = HH → bias = long   (weight 0.25)
    H1 momentum = RSI > 70 → cautious (weight 0.20)
    M15 setup = breakout → trigger    (weight 0.12)
    M5 execution = pullback → entry   (weight 0.08)
    """
    weights = {"D1": 0.35, "H4": 0.25, "H1": 0.20, "M15": 0.12, "M5": 0.08}

    def compute_confluence(self, tf_signals: dict[str, Signal]) -> ConfluenceScore:
        signed_score = sum(
            self.weights[tf] * s.direction
            for tf, s in tf_signals.items()
            if tf in self.weights
        )
        agreement = len([
            s for s in tf_signals.values()
            if s.direction == np.sign(signed_score)
        ]) / max(len(tf_signals), 1)
        dominant = max(tf_signals, key=lambda tf: abs(tf_signals[tf].direction) * self.weights.get(tf, 0))
        return ConfluenceScore(
            direction=int(np.sign(signed_score)),
            strength=min(abs(signed_score), 1.0),
            agreement_pct=agreement,
            dominant_timeframe=dominant,
        )
```

### 7.2 Adaptive model selection (Mixture of Experts)

Instead of a fixed stack — a router that decides which models to run based on market context:

```python
class AdaptiveModelRouter(nn.Module):
    """
    Router that selects which models to activate based on market context.
    Calm markets → more weight on tabular (CatBoost, RF)
    Trending markets → more weight on sequence (xLSTM, GRU, Mamba)
    High volatility → more weight on foundation uncertainty
    Regime transition → activate all experts
    """
    def __init__(self, n_experts: int = 5, d_context: int = 32):
        super().__init__()
        self.gate = nn.Sequential(
            nn.Linear(d_context, 16),
            nn.ReLU(),
            nn.Linear(16, n_experts),
            nn.Softmax(dim=-1),
        )
        self.expert_names = ["catboost", "xlstm", "gru", "mamba", "foundation"]

    def forward(self, context: torch.Tensor) -> dict[str, float]:
        gate_weights = self.gate(context)
        return dict(zip(self.expert_names, gate_weights.tolist()))
```

### 7.3 Online learning / incremental adaptation

```python
class OnlineAdapter:
    """Model adaptation without full retraining"""
    def __init__(self, base_model, calibration_window: int = 500):
        self.model = base_model
        self.calibrator = IsotonicRegression()
        self.recent_window = deque(maxlen=calibration_window)
        self.adaptation_count = 0

    def update(self, features: np.ndarray, label: int, timestamp: datetime):
        self.recent_window.append((features, label, timestamp))
        self.adaptation_count += 1

        # Recalibrate every 100 new observations
        if self.adaptation_count % 100 == 0 and len(self.recent_window) >= 200:
            self._recalibrate()

    def _recalibrate(self):
        X, y, _ = zip(*self.recent_window)
        X = np.array(X)
        y = np.array(y)
        raw_probs = self.model.predict_proba(X)[:, 1]
        self.calibrator.fit(raw_probs, y)

    def predict(self, features):
        raw_prob = self.model.predict_proba(features)[:, 1]
        if hasattr(self.calibrator, "X_min_"):
            return self.calibrator.transform(raw_prob)
        return raw_prob
```

### 7.4 Economic calendar integration

```python
class MacroEventFilter:
    """Don't trade around NFP, FOMC, ECB, etc."""
    HIGH_IMPACT_EVENTS = {
        "Nonfarm Payrolls", "FOMC Statement", "Fed Rate Decision",
        "ECB Rate Decision", "CPI m/m", "GDP q/q",
        "Unemployment Claims", "Retail Sales m/m",
    }

    def __init__(self, calendar_source: str = "forexfactory"):
        self.calendar = self._load_calendar(calendar_source)

    def is_safe_to_trade(self, symbol: str, current_time: datetime) -> tuple[bool, str]:
        for event in self.calendar.upcoming(hours_ahead=2, hours_behind=1):
            if event.impact in {"HIGH", "MEDIUM"}:
                if self._symbol_affected(symbol, event):
                    return False, f"Macro event: {event.name} at {event.time}"
        return True, ""

    def _symbol_affected(self, symbol: str, event: Event) -> bool:
        if "USD" in symbol or "XAU" in symbol:
            return event.currency in {"USD", "ALL"}
        if "EUR" in symbol:
            return event.currency in {"EUR", "USD", "ALL"}
        return event.currency == "ALL"
```

Data source options:
- ForexFactory RSS (free, current approach via `news_ingest`)
- TradingEconomics API (paid, more structured)
- Local CSV calendar (manual, most reliable)

### 7.5 Regime-adaptive position sizing

```python
class RegimePositionSizer:
    regime_multipliers = {
        "trend": 1.0,
        "mean_reversion": 0.7,
        "volatility_expansion": 0.4,
        "accumulation": 0.3,
        "crisis": 0.15,       # NEW regime — flash crash, black swan
        "chop": 0.2,          # NEW regime — sideways noise
    }

    confidence_thresholds = {
        "high": (0.65, 1.0),    # full size
        "medium": (0.50, 0.65), # 0.5x size
        "low": (0.0, 0.50),     # skip trade
    }

    def size(self, base_risk: float, regime: str, confidence: float, uncertainty: float) -> float:
        regime_mult = self.regime_multipliers.get(regime, 0.5)
        confidence_adj = min(1.0, confidence / 0.65)
        uncertainty_adj = 1.0 - uncertainty
        return base_risk * regime_mult * confidence_adj * uncertainty_adj
```

### 7.6 Shadow mode (backtest → live parity testing)

```python
class ShadowMode:
    """
    In parallel with live: backtest on the same data, compare results.
    Divergence = parity bug or data issue.
    """
    def __init__(self, live_engine, backtest_engine):
        self.live = live_engine
        self.shadow = backtest_engine
        self.divergences: list[DivergenceRecord] = []

    async def tick(self, bar: Bar):
        live_decision = await self.live.decide(bar)
        shadow_decision = self.shadow.decide(bar)
        self._compare(live_decision, shadow_decision, bar.timestamp)

    def _compare(self, live: Decision, shadow: Decision, timestamp: datetime):
        if live.action != shadow.action:
            self.divergences.append(DivergenceRecord(
                timestamp=timestamp,
                type="action_mismatch",
                live_action=live.action,
                shadow_action=shadow.action,
                severity="HIGH",
            ))
        if abs(live.confidence - shadow.confidence) > 0.15:
            self.divergences.append(DivergenceRecord(
                timestamp=timestamp,
                type="confidence_gap",
                live_confidence=live.confidence,
                shadow_confidence=shadow.confidence,
                severity="MEDIUM",
            ))

    def divergence_rate(self, window_hours: int = 24) -> float:
        cutoff = datetime.utcnow() - timedelta(hours=window_hours)
        recent = [d for d in self.divergences if d.timestamp > cutoff]
        return len(recent) / max(len(self.total_ticks), 1)
```

### 7.7 Auto-retraining triggers

```python
class AutoRetrainTrigger:
    """Automatically request retraining when drift exceeds thresholds"""
    triggers = [
        ("psi_drift", lambda report: report.psi > 0.25, "PSI drift exceeded 0.25"),
        ("accuracy_decay", lambda report: report.wf_accuracy < report.baseline_accuracy - 0.05, "Walk-forward accuracy decayed >5%"),
        ("class_shift", lambda report: report.class_distribution_shift > 0.15, "Class distribution shifted >15%"),
        ("feature_drift", lambda report: report.feature_drift_count > 3, "3+ features drifting"),
    ]

    def check(self, drift_report: DriftReport) -> list[RetrainRequest]:
        requests = []
        for name, condition, message in self.triggers:
            if condition(drift_report):
                requests.append(RetrainRequest(
                    trigger=name,
                    message=message,
                    symbol=drift_report.symbol,
                    timeframe=drift_report.timeframe,
                    timestamp=datetime.utcnow(),
                ))
        return requests
```

---

## 8. Priority Matrix

| Sprint | What | Days | Impact | Effort | ROI |
|---|---|---|---|---|---|
| 1.1 | Git + CI/CD | 2 | High | Low | **Highest** |
| 1.2 | Critical tests (P0 modules) | 7 | Critical | Medium | **Highest** |
| 1.3 | Remove stubs | 3 | Medium | Low | High |
| 1.4 | Typed config | 4 | High | Medium | High |
| 2.1 | SignalEngine → pipeline | 7 | High | High | Medium |
| 2.2 | Execution layer separation | 5 | High | Medium | **High** |
| 2.3 | Async live loop | 5 | Medium | Medium | Medium |
| 2.4 | Model registry stages | 5 | High | Medium | **High** |
| 3.1 | Real foundation models | 7 | High | Medium | **High** |
| 3.2 | Real Mamba-2 | 5 | Medium | Medium | Medium |
| 3.3 | Diffusion uncertainty | 4 | High | Medium | **High** |
| 3.4 | Real RL integration | 5 | Medium | Medium | Medium |
| 3.5 | Real GNN | 5 | Medium | Medium | Low |
| 3.6 | Real Hawkes | 3 | Low | Low | Medium |
| 4.1 | Monitoring stack | 7 | Critical | Medium | **Highest** |
| 4.2 | Web dashboard | 7 | Medium | Medium | Medium |
| 4.3 | Portfolio engine | 7 | High | High | **High** |
| 4.4 | Execution reconciliation | 4 | High | Low | **High** |
| 5.1 | TF confluence engine | 5 | High | Medium | **High** |
| 5.2 | MoE adaptive router | 7 | Medium | High | Medium |
| 5.3 | Online learning | 5 | Medium | Medium | Medium |
| 5.4 | Macro event filter | 3 | High | Low | **High** |
| 5.5 | Regime position sizing | 3 | High | Low | **Highest** |
| 5.6 | Shadow mode | 5 | High | Medium | **High** |
| 5.7 | Auto-retrain triggers | 3 | High | Low | **High** |

---

## 9. Minimal Viable "Real Bot 2026" in 4 Weeks

If you need to reach production fastest:

### Week 1: Foundation

- [ ] Initialize git repository with proper `.gitignore`
- [ ] Set up CI (ruff + pytest)
- [ ] Write tests for `signal_engine.py` (smoke + key filters)
- [ ] Write tests for `backtester.py` (execution replay parity)
- [ ] Convert `signal_engine` getattr pattern to typed config sections
- [ ] Remove TimeGPT/TTM stubs from UI

### Week 2: Architecture

- [ ] Extract execution logic to `execution/sltp_calculator.py` (shared by backtester and trade_manager)
- [ ] Begin SignalEngine filter decomposition (start with 3 filters, add more incrementally)
- [ ] Add audit trail to signal pipeline decisions
- [ ] Model registry: add CANDIDATE → SHADOW → PAPER → LIVE stages

### Week 3: Monitoring + Real Models

- [ ] Implement drift monitoring with PSI + KS
- [ ] Implement safe mode controller (NORMAL → CAUTIOUS → DRY_RUN → STOPPED)
- [ ] Implement critical alerts (drawdown, drift, slippage, stale data)
- [ ] Replace Mamba2Core scaffold with real `mamba2-ssm` training
- [ ] Add Moirai-1.1-R and TTM-520M as real foundation sources
- [ ] Add diffusion uncertainty head to sequence stack

### Week 4: Production

- [ ] Shadow mode: parallel live + backtest comparison
- [ ] FastAPI endpoints for model management and monitoring
- [ ] Streamlit quick dashboard
- [ ] Macro event filter (ForexFactory calendar)
- [ ] Regime-adaptive position sizing
- [ ] Execution reconciliation

After these 4 weeks, the bot will:

- Have tests covering critical paths
- Monitor its own drift and auto-transition to safe mode
- Use real foundation models (TimesFM, Chronos, Moirai-1.1, TTM)
- Have real Mamba-2 training
- Have uncertainty-aware decisions (diffusion head)
- Be accessible remotely via web API
- Have audit trail for every trading decision
- Have execution reconciliation (expected vs actual)
- Avoid trading around macro events
- Size positions based on regime + confidence + uncertainty

---

## 10. What NOT to Do

1. **Do not rewrite everything from scratch** — the current base works; use evolutionary approach
2. **Do not add new models before test coverage > 40%** — every untested feature is a risk
3. **Do not build microservices now** — monolith-first, extract services only when clear boundaries emerge
4. **Do not depend on external APIs for core inference** — offline-first; TimeGPT/Azure/OpenAI should be optional add-ons, not required
5. **Do not mix research and production artifacts** — separate directories, separate models, separate quality gates
6. **Do not replace Tkinter GUI entirely** — keep it for local desktop; add web alongside, not instead
7. **Do not use a single universal model** — the ensemble approach is correct; the director layer is the right architecture
8. **Do not skip the audit trail** — every trading decision must be reproducible from stored features + model state + config

---

## 11. Target Architecture Schema

```
MT5 / Broker Data
    →
Data Lake (Parquet / DuckDB)            ← Phase 4.1: data quality monitoring
    →
Feature Store (versioned contracts)     ← Phase 1.4: typed config
    →
Labeling + Dataset Builder              ← existing: triple_barrier, meta_label
    →
Training Pipelines                      ← Phase 3: real Mamba-2, real RL, real Hawkes
    →
Model Registry (candidate→shadow→paper→live) ← Phase 2.4
    →
Inference Gateway                       ← Phase 3.3: uncertainty quantification
    →
Signal Pipeline (composable filters)    ← Phase 2.1: decomposed from God class
    →
Confluence Engine (multi-TF)            ← Phase 5.1
    →
Portfolio & Risk Engine                 ← Phase 4.3: Kelly, risk parity, correlation guard
    →
Execution Engine (SL/TP/trailing)       ← Phase 2.2: shared by backtest + live
    →
MT5 Order Router                        ← existing: trade_manager
    →
Monitoring / Drift / Alerts / Shadow    ← Phase 4.1 + Phase 5.6
    →
Auto Retrain Trigger                    ← Phase 5.7
```

---

## Appendix A — Codebase Audit Summary

| Module | Lines | Status | Key Finding |
|---|---|---|---|
| `main.py` | 1278+ | Functional but overloaded | TradingApplication has 50+ proxy methods to orchestrators |
| `signal_engine.py` | 1200+ | God class | 10+ filter stages in one class, untestable |
| `backtester.py` | 1400+ | Complex, functional | `_simulate` is ~200 lines of nested logic |
| `risk_manager.py` | 281 | Clean, tested | Good `dataclass(slots=True)` pattern |
| `trade_manager.py` | 245 | Clean | Straightforward MT5 integration |
| `ml_model.py` | 515 | Production-grade | Walk-forward parallel is well-implemented |
| `config.py` | 802 | Over-parameterized | 200+ fields in single dataclass |
| `data_manager.py` | 305 | Production-grade | Good parquet/CSV caching strategy |
| `data_lake.py` | 490 | Sophisticated | DuckDB catalog with 3 tables |
| `ui.py` | 1901 | Monolithic | 20+ controller extractions done, still large |
| `regime.py` | 29 | Minimal | Rule-based only; ML regime is separate |
| `strategies.py` | 79 | Minimal | Only momentum + mean-reversion |
| `multi_arch_stack.py` | 1200+ | Functional | 9 PyTorch architectures, walk-forward |
| `next_gen_foundation_service.py` | Functional | TimesFM, Chronos, Moirai work; TimeGPT/TTM stubs |
| `mamba2_core.py` | 354 | **Scaffold** | `fit()` stores schema only, no training |
| `quantum/meta_learner.py` | 118 | Functional | Deterministic weighted average, not real Bayesian |
| `quantum/patterns.py` | 110 | **Proxy** | Hawkes/GNN are rolling-window approximations |
| `monitoring/drift_detection.py` | 91 | Minimal | Only PSI + KS, no alerts |
| `portfolio/optimizer.py` | 62 | **Placeholder** | Volatility targeting only |
| `models/foundation/external_runtime_registry.py` | Functional | 10 runtimes registered, probing works |

---

## Appendix B — Implemented vs Stubbed

### Fully Implemented and Functional

- CatBoostMetaModel (core ML with walk-forward, embargo, calibration)
- SignalEngine (multi-model pipeline with 10+ filter stages)
- RiskManager (position sizing, ATR stops, trailing, model-profile-aware)
- TradeManager (MT5 execution with dry-run)
- Backtester (custom event engine + vectorbt/backtrader + M1 replay)
- Strategies (momentum, mean-reversion)
- RegimeDetector (rule-based, 5 regimes)
- RegimeMLClassifier (RandomForest, 7 classes)
- TreeProbabilityEnsemble (RF + XGBoost + LightGBM)
- AIExitModel (RandomForest, per-side prediction)
- FinRLPolicyLayer (PPO/SAC/TD3 via stable-baselines3)
- MultiArchitectureSequenceStack (9 PyTorch architectures)
- SequenceProbabilityModel (5 backends: torch, keras, MLP, prototype)
- NextGenFoundationFeatureService (TimesFM, Chronos, Chronos-2, Moirai)
- NextGenRegimeRouter (heuristic / volatility-balance / trend-strength)
- BayesianMetaLearner (deterministic weighted ensemble with uncertainty)
- DataManager (MT5 data fetching + parquet caching)
- LocalDataLake (DuckDB catalog + parquet zones)
- DriftDetection (PSI + KS)
- PortfolioOptimizer (volatility targeting)
- Mamba2/Mamba3 WSL/Linux HTTP bridges
- ONNX inference service
- All 18 orchestrators
- Full Tkinter GUI with 20+ controllers
- Feature contract system with SHA1 hashing
- Model versioning with snapshot/activate/rollback

### Stubbed / Scaffolded / Placeholder

| Component | Current State | Target State (this blueprint) |
|---|---|---|
| Mamba2Core | `fit()` stores schema only | Real `mamba2-ssm` training (Phase 3.2) |
| Mamba2Trainer | Wraps stub Mamba2Core | Wraps real Mamba2 model |
| TimeGPT | Returns neutral, "disabled_external_api_not_configured" | Replaced by Moirai-1.1-R (Phase 3.1) |
| TTM | Returns neutral, "disabled_external_runtime_not_configured" | Replaced by TTM-520M (Phase 3.1) |
| Ray RLlib | Raises RuntimeError | Removed from UI or integrated via WSL (Phase 3.4) |
| DreamerV3 | Raises RuntimeError | Integrated via WSL sidecar (Phase 3.4) |
| True cross-asset portfolio | Documented as future extension | Real risk parity + correlation guard (Phase 4.3) |
| Runtime model monitoring | Missing entirely | Full drift + execution + portfolio monitoring (Phase 4.1) |
| Automated retraining | Missing | Drift-triggered auto-retrain (Phase 5.7) |
| Latency/performance profiling | Missing | Prometheus/OpenTelemetry export (Phase 4.1) |
| Hawkes process | Rolling-window proxy | Real `tick` library implementation (Phase 3.6) |
| GNN for markets | Proxy features | Real `torch_geometric` GAT (Phase 3.5) |
| Bayesian meta-learner | Deterministic weighted average | Diffusion uncertainty head (Phase 3.3) |

---

## Appendix C — Test Coverage Gap Analysis

### Existing tests (7 files, ~21KB)

| Test File | What it covers |
|---|---|
| `test_risk_manager.py` | Position sizing, trailing stop direction |
| `test_probability_calibration.py` | Isotonic/Platt calibration in CatBoost |
| `test_walk_forward_parallel.py` | Parallel vs sequential walk-forward parity |
| `test_meta_labeling_weights.py` | Sample weight computation |
| `test_purged_walk_forward.py` | Embargo and purged split logic |
| `test_backtester_engine.py` | Backtester engine selection |
| `test_config_paths.py` | Config file path resolution |

### Missing tests (critical)

| Module | Risk if untested | Minimum tests needed |
|---|---|---|
| `signal_engine.py` | Wrong signals → wrong trades → lost money | Smoke + each filter + integration |
| `backtester.py` | Parity bugs between backtest and live | Replay + intrabar + parity |
| `multi_arch_stack.py` | Broken models deployed silently | Each arch + director aggregation |
| `trade_manager.py` | Failed orders, wrong lots, missed stops | Open/close/modify + dry-run |
| `ml_model.py` | Overfit models activated | Walk-forward + calibration + embargo |
| `next_gen_foundation_service.py` | Silent feature drift in foundation | TimesFM/Chronos/Moirai smoke |
| `data_manager.py` | Corrupted cache, wrong data range | Caching + download + validation |
| `data_lake.py` | Catalog corruption, missing snapshots | Store + query + zone integrity |
| `execution/sltp_calculator.py` (new) | Parity bugs between backtest and live | Same inputs → same outputs |
| `monitoring/drift/` (new) | False alerts or missed drift | PSI + KS + concept drift |
| `portfolio/` (new) | Over-concentration, breach of limits | Allocation + correlation guard + drawdown budget |
| All 18 orchestrators | Broken orchestration flows | Smoke test each |

**Estimated test coverage**: currently ~8-12% by line count. Target after Phase 1: 55-65%.

---

*End of blueprint. This document is a living artifact — update it as implementation progresses and decisions are made.*
