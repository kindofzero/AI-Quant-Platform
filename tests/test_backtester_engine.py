"""Tests for backtest engine fallback policy (audit finding C5).

A requested engine (vectorbt/backtrader) that is unavailable must NOT silently
fall back to the custom event engine, because results would not match the
requested engine. Fallback is allowed only when ``allow_engine_fallback=True``.

Marked ``heavy`` because importing ``backtester`` pulls signal_engine / catboost.
The test body itself is fast: it builds a bare Backtester via ``object.__new__``
and stubs the simulators, so no models or data are needed.
"""
from __future__ import annotations

import logging

import pandas as pd
import pytest

pytestmark = pytest.mark.heavy


def _bare_backtester(engine: str, allow_fallback: bool):
    from backtester import Backtester

    bt = object.__new__(Backtester)
    bt.engine = engine
    bt.execution_timeframe = "M1"
    bt.allow_engine_fallback = allow_fallback
    bt.resolved_engine = "custom_event"
    bt.logger = logging.getLogger("test_backtester")

    def _raise(symbol, frame):  # stub the requested engine as unavailable
        raise RuntimeError("engine unavailable")

    def _custom(symbol, frame):  # stub the custom fallback engine
        return ("custom_result",)

    bt._simulate_vectorbt = _raise
    bt._simulate_backtrader = _raise
    bt._simulate = _custom
    return bt


def test_vectorbt_unavailable_raises_without_fallback():
    bt = _bare_backtester("vectorbt", allow_fallback=False)
    with pytest.raises(RuntimeError, match="vectorbt"):
        bt._simulate_with_selected_engine("XAUUSD", pd.DataFrame())


def test_vectorbt_unavailable_falls_back_when_allowed():
    bt = _bare_backtester("vectorbt", allow_fallback=True)
    result = bt._simulate_with_selected_engine("XAUUSD", pd.DataFrame())
    assert result == ("custom_result",)
    assert bt.resolved_engine == "custom_event_fallback_from_vectorbt"


def test_backtrader_unavailable_raises_without_fallback():
    bt = _bare_backtester("backtrader", allow_fallback=False)
    with pytest.raises(RuntimeError, match="backtrader"):
        bt._simulate_with_selected_engine("XAUUSD", pd.DataFrame())
