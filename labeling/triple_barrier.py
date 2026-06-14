from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

try:  # Optional speed-up: keep the project runnable even when numba is absent.
    from numba import njit

    _NUMBA_IMPORT_ERROR: str | None = None
except Exception as exc:  # pragma: no cover - depends on local environment
    njit = None
    _NUMBA_IMPORT_ERROR = str(exc) or exc.__class__.__name__

# Set once the first time the slow Python fallback is used, so the warning that
# triple-barrier labeling is running un-accelerated is logged exactly once
# (the labeler runs on every fold / score, this would otherwise spam the log).
_NUMBA_FALLBACK_WARNED = False


@dataclass(slots=True)
class TripleBarrierConfig:
    holding_period: int = 16
    profit_taking_multiple: float = 2.2
    stop_loss_multiple: float = 1.4


OUTCOME_LABELS = {
    0: "no_signal",
    1: "time_limit",
    2: "stop_loss",
    3: "take_profit",
}


def _triple_barrier_numpy(
    primary_signal: np.ndarray,
    atr: np.ndarray,
    close: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    holding_period: int,
    profit_taking_multiple: float,
    stop_loss_multiple: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = len(close)
    labels = np.zeros(n, dtype=np.int8)
    outcomes = np.zeros(n, dtype=np.int8)
    realized_returns = np.zeros(n, dtype=np.float64)

    for i in range(n):
        side = int(primary_signal[i])
        current_atr = float(atr[i])
        if side == 0 or np.isnan(current_atr) or i + 1 >= n:
            outcomes[i] = 0
            continue

        entry = float(close[i])
        upper = entry + side * current_atr * profit_taking_multiple
        lower = entry - side * current_atr * stop_loss_multiple
        label = 0
        outcome = 1
        pnl = 0.0

        max_j = min(n, i + holding_period + 1)
        for j in range(i + 1, max_j):
            high_value = float(high[j])
            low_value = float(low[j])
            close_value = float(close[j])

            if side > 0:
                stop_hit = low_value <= lower
                take_hit = high_value >= upper
            else:
                stop_hit = high_value >= lower
                take_hit = low_value <= upper

            if stop_hit and take_hit:
                label = 0
                outcome = 2
                pnl = -abs(lower - entry) / entry
                break
            if take_hit:
                label = 1
                outcome = 3
                pnl = abs(upper - entry) / entry
                break
            if stop_hit:
                label = 0
                outcome = 2
                pnl = -abs(lower - entry) / entry
                break

            if j == max_j - 1:
                pnl = side * (close_value - entry) / entry
                label = int(pnl > 0)

        labels[i] = label
        outcomes[i] = outcome
        realized_returns[i] = pnl

    return labels, outcomes, realized_returns


if njit is not None:
    _triple_barrier_numba = njit(cache=True)(_triple_barrier_numpy)
else:  # pragma: no cover - exercised when numba is not installed
    _triple_barrier_numba = None


class TripleBarrierLabeler:
    def __init__(self, config: TripleBarrierConfig | None = None) -> None:
        self.config = config or TripleBarrierConfig()

    def apply(self, df: pd.DataFrame) -> pd.DataFrame:
        frame = df.copy()
        primary_signal = pd.to_numeric(frame["primary_signal"], errors="coerce").fillna(0).to_numpy(dtype=np.int8)
        atr = pd.to_numeric(frame["atr"], errors="coerce").to_numpy(dtype=np.float64)
        close = pd.to_numeric(frame["close"], errors="coerce").to_numpy(dtype=np.float64)
        high = pd.to_numeric(frame["high"], errors="coerce").to_numpy(dtype=np.float64)
        low = pd.to_numeric(frame["low"], errors="coerce").to_numpy(dtype=np.float64)

        labeler = _triple_barrier_numba or _triple_barrier_numpy
        if _triple_barrier_numba is None:
            global _NUMBA_FALLBACK_WARNED
            if not _NUMBA_FALLBACK_WARNED:
                _NUMBA_FALLBACK_WARNED = True
                reason = _NUMBA_IMPORT_ERROR or "numba is not installed"
                logger.warning(
                    "Triple-barrier labeling is running the slow Python fallback "
                    "(numba unavailable: %s). Install numba (see requirements.txt) "
                    "for the JIT-accelerated path.",
                    reason,
                )
        labels, outcome_codes, realized_returns = labeler(
            primary_signal,
            atr,
            close,
            high,
            low,
            int(self.config.holding_period),
            float(self.config.profit_taking_multiple),
            float(self.config.stop_loss_multiple),
        )

        frame["meta_label"] = labels.astype(np.int64)
        frame["triple_barrier_outcome"] = [OUTCOME_LABELS.get(int(code), "time_limit") for code in outcome_codes]
        frame["triple_barrier_return"] = realized_returns
        return frame
