"""Regression tests for RiskManager sizing and stop direction.

Covers audit findings:
- C8: position sizing must NOT silently fall back to the minimum lot when the
  stop distance is invalid (it must return 0 so callers skip the trade).
- C2 (verification): trailing stop must ratchet in the correct direction for
  both long and short, and the ``current_sl == 0`` guard must not corrupt shorts.

These tests are lightweight (no ML deps) and safe to run any time.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from risk_manager import RiskManager


def _symbol_info(**overrides) -> SimpleNamespace:
    base = dict(
        volume_min=0.01,
        volume_step=0.01,
        volume_max=100.0,
        trade_tick_size=0.01,
        point=0.01,
        trade_tick_value=1.0,
        trade_contract_size=100000.0,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


# --------------------------------------------------------------------------- C8
def test_size_returns_zero_on_zero_stop_distance():
    rm = RiskManager(risk_per_trade=0.01)
    size = rm.calculate_position_size(
        balance=10_000.0,
        symbol_info=_symbol_info(),
        entry_price=2000.0,
        stop_loss=2000.0,  # stop == entry -> invalid
    )
    assert size == 0.0, "must skip the trade, not silently size to volume_min"


def test_size_returns_zero_on_nonpositive_loss_per_lot():
    rm = RiskManager(risk_per_trade=0.01)
    # tick_value 0 and contract/tick producing zero -> loss_per_lot <= 0
    size = rm.calculate_position_size(
        balance=10_000.0,
        symbol_info=_symbol_info(trade_tick_value=0.0, trade_contract_size=0.0, trade_tick_size=0.0, point=0.0),
        entry_price=2000.0,
        stop_loss=1998.0,
    )
    assert size == 0.0


def test_size_is_positive_and_risk_scaled_for_valid_stop():
    rm = RiskManager(risk_per_trade=0.01)
    info = _symbol_info()
    size = rm.calculate_position_size(
        balance=10_000.0,
        symbol_info=info,
        entry_price=2000.0,
        stop_loss=1998.0,  # 2.0 price units
        risk_multiplier=1.0,
    )
    # risk_amount = 10000 * 0.01 = 100; value_per_price_unit = 1.0/0.01 = 100
    # loss_per_lot = 2.0 * 100 = 200; raw_volume = 100/200 = 0.5
    assert size == pytest.approx(0.5, abs=1e-9)


# --------------------------------------------------------------------------- C2
def test_trailing_stop_long_ratchets_up_only():
    rm = RiskManager()
    sl = rm.trailing_stop(side=1, entry_price=100.0, market_price=110.0, current_sl=95.0, atr=2.0)
    assert sl > 95.0  # moved up toward price
    # never loosens: a higher current_sl is preserved
    held = rm.trailing_stop(side=1, entry_price=100.0, market_price=110.0, current_sl=108.0, atr=2.0)
    assert held >= 108.0


def test_trailing_stop_short_ratchets_down_only():
    rm = RiskManager()
    sl = rm.trailing_stop(side=-1, entry_price=100.0, market_price=90.0, current_sl=105.0, atr=2.0)
    assert sl < 105.0  # moved down toward price (tighter for a short)
    # never loosens upward
    held = rm.trailing_stop(side=-1, entry_price=100.0, market_price=90.0, current_sl=92.0, atr=2.0)
    assert held <= 92.0


def test_trailing_stop_short_zero_current_sl_is_not_corrupted():
    # The `current_sl == 0` guard must avoid min(0, ...) collapsing the stop to 0.
    rm = RiskManager()
    sl = rm.trailing_stop(side=-1, entry_price=100.0, market_price=90.0, current_sl=0.0, atr=2.0)
    assert sl > 0.0
    assert sl == pytest.approx(92.5, abs=1e-9)  # min(breakeven=100, trailing=92.5)


# ------------------------------------------------------------------- protection
def test_initial_protection_sides_are_oriented_correctly():
    rm = RiskManager(atr_stop_multiple=1.5, take_profit_multiple=2.0)
    long = rm.initial_protection(side=1, entry_price=100.0, atr=2.0, regime="trend")
    assert long.stop_loss < 100.0 < long.take_profit
    short = rm.initial_protection(side=-1, entry_price=100.0, atr=2.0, regime="trend")
    assert short.take_profit < 100.0 < short.stop_loss
