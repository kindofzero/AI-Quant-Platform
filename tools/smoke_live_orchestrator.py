from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from orchestration.live_orchestrator import LiveOrchestrator


class FakeConfig:
    live_market_hours_enforced = True
    live_market_daily_close_hour = 23
    live_market_daily_reopen_hour = 1
    sequence_backend = "multi_arch_stack"
    stack_family = "mamba3_lab"


class FakeApp:
    config = FakeConfig()


@dataclass
class FakeAction:
    action: str = "buy"
    success: bool = True
    message: str = "ok"
    volume: float = 0.01
    price: float = 2300.5
    sl: float = 2290.0
    tp: float = 2320.0


def main() -> None:
    controller = LiveOrchestrator(FakeApp())
    saturday_reopen = controller._live_market_reopen_time(datetime(2026, 6, 13, 12, 0))
    assert saturday_reopen is not None and saturday_reopen.weekday() == 0, saturday_reopen
    weekday_open = controller._live_market_reopen_time(datetime(2026, 6, 11, 12, 0))
    assert weekday_open is None, weekday_open

    decision = SimpleNamespace(
        symbol="XAUUSD",
        timestamp=datetime(2026, 1, 1, 12, 0),
        action="buy",
        final_signal=1,
        primary_signal=1,
        strategy_name="test",
        market_regime="trend",
        ml_probability=0.7,
        catboost_probability=0.6,
        tree_probability=0.55,
        sequence_probability=0.65,
        sequence_aligned_probability=0.66,
        finrl_probability=0.5,
        director_class=1,
        director_signal=1,
        signal_strength=0.8,
        model_confidence=0.72,
        model_agreement=0.9,
        model_profile="smoke",
        close=2300.0,
        atr=12.0,
        volatility=0.2,
    )
    serialized = controller._serialize_decision(decision)
    assert serialized["symbol"] == "XAUUSD" and serialized["final_signal"] == 1, serialized
    actions = controller._serialize_actions([FakeAction()])
    assert actions[0]["action"] == "buy" and actions[0]["success"] is True, actions

    engine = SimpleNamespace(
        latest_hud_rows=[
            {
                "timeframe": "M15",
                "state": "ready",
                "accuracy": 0.61,
                "confidence": 0.7,
                "agreement": 0.8,
                "samples": 100,
                "stack_family": "mamba3_lab",
                "action": "buy",
                "stack_probability": 0.62,
                "regime_router_code": 2,
                "regime_router_confidence": 0.9,
                "strict_risk_gate": 0.85,
            }
        ],
        latest_sequence_metrics=[{"split": 1, "accuracy": 0.58, "samples": 50}],
    )
    rows = controller._build_model_health_rows("XAUUSD", "M15", engine)
    assert len(rows) == 2 and rows[0]["component"] == "XAUUSD:M15", rows
    print("live orchestrator smoke tests: ok")


if __name__ == "__main__":
    main()
