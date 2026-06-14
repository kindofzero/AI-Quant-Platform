from __future__ import annotations

import time
from typing import Any


class MT5SessionOrchestrator:
    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def is_history_fetch_error(self, exc: Exception) -> bool:
        text = f"{type(exc).__name__}: {exc}".lower()
        return any(
            token in text
            for token in (
                "cannot fetch rates range",
                "terminal: invalid params",
                "invalid params",
                "received empty ohlcv dataset",
            )
        )

    def prepare_history_session(self, symbol: str, timeframe: str) -> None:
        self.connector.ensure_connection()
        self.connector.ensure_symbol(symbol)
        try:
            mt5_timeframe = self.data_manager.timeframe_to_mt5(timeframe)
            warmup_bars = min(max(int(getattr(self.config, "history_bars", 5000) or 5000), 512), 5000)
            self.connector.copy_rates_from(symbol, mt5_timeframe, warmup_bars)
        except Exception as exc:
            self.logger.warning("MT5 history preflight did not return recent bars for %s %s: %s", symbol, timeframe, exc)

    def recover_history_session(self, symbol: str, timeframe: str, exc: Exception) -> None:
        self.logger.warning(
            "MT5 history recovery started for %s %s after data fetch error: %s",
            symbol,
            timeframe,
            exc,
        )
        try:
            self.connector.shutdown()
        except Exception:
            pass
        time.sleep(1.0)
        self.connector.connected = False
        self.connector.connect(ipc_recovery=True)
        self.prepare_history_session(symbol, timeframe)
        self.logger.info("MT5 history recovery finished for %s %s; retrying data load", symbol, timeframe)
