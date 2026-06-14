from __future__ import annotations

from pathlib import Path
from typing import Any

from config import MT5Credentials, save_config


class MT5ConnectionOrchestrator:
    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def update_connection_settings(
        self,
        *,
        login: int,
        password: str,
        server: str,
        terminal_path: str | None = None,
        tester_terminal_path: str | None = None,
        persist: bool = True,
    ) -> dict[str, object]:
        previous = (
            int(getattr(self.config, "mt5_login", 0) or 0),
            str(getattr(self.config, "mt5_password", "") or ""),
            str(getattr(self.config, "mt5_server", "") or ""),
        )
        credentials = MT5Credentials(login=int(login), password=str(password), server=str(server))
        credentials_changed = previous != (credentials.login, credentials.password, credentials.server)
        if credentials_changed:
            self.connector.shutdown()
        self.connector.update_credentials(credentials)
        self.config.mt5_login = credentials.login
        self.config.mt5_password = credentials.password
        self.config.mt5_server = credentials.server
        if terminal_path:
            self.config.terminal_path = str(terminal_path).strip()
            self.connector.terminal_path = self.config.terminal_path
        if tester_terminal_path is not None:
            tester_value = str(tester_terminal_path).strip()
            self.config.tester_terminal_path = tester_value or None
        self.mt5_tester.refresh_runtime_settings(
            terminal_path=self.config.terminal_path,
            tester_terminal_path=self.config.tester_terminal_path,
            context_timeframes=list(self.config.sequence_timeframes),
        )
        self._erase_legacy_password_file()
        self._sync_terminal_runtime_credentials(
            self.config.terminal_path,
            credentials,
            purge_state=False,
        )
        self.mt5_tester.sync_runtime_credentials()
        if persist:
            save_config(self.config, self.root / "config.json")
        return {
            "login": credentials.login,
            "server": credentials.server,
            "terminal_path": self.config.terminal_path,
            "tester_terminal_path": self.config.tester_terminal_path or "",
            "password_file": str(Path(self.config.password_file).resolve()),
        }

    def disconnect(self) -> dict[str, object]:
        self.connector.shutdown()
        return {"connected": False, "message": "MT5 disconnected"}

    @staticmethod
    def object_to_dict(value: object) -> dict[str, object]:
        if value is None:
            return {}
        if hasattr(value, "_asdict"):
            raw = value._asdict()
            return {str(key): raw[key] for key in raw}
        if hasattr(value, "__dict__"):
            return {str(key): getattr(value, key) for key in vars(value)}
        return {}

    def connection_snapshot(self, symbol: str | None = None) -> dict[str, object]:
        self.connector.connect()
        terminal = self.connector.terminal_info()
        account = self.connector.account_info()
        positions = self.connector.positions_get()
        orders = self.connector.orders_get()
        selected_symbol = (symbol or (self.config.symbols[0] if self.config.symbols else "")).strip()
        symbol_info = self.connector.symbol_info(selected_symbol) if selected_symbol else None
        tick = self.connector.latest_tick(selected_symbol) if selected_symbol else None
        position_rows: list[dict[str, object]] = []
        total_profit = 0.0
        total_buy_volume = 0.0
        total_sell_volume = 0.0
        for position in positions:
            row = self.object_to_dict(position)
            side = "BUY" if int(getattr(position, "type", 1)) == 0 else "SELL"
            volume = float(getattr(position, "volume", 0.0) or 0.0)
            profit = float(getattr(position, "profit", 0.0) or 0.0)
            total_profit += profit
            if side == "BUY":
                total_buy_volume += volume
            else:
                total_sell_volume += volume
            row.update(
                {
                    "side": side,
                    "volume": volume,
                    "profit": profit,
                    "symbol": str(getattr(position, "symbol", "")),
                    "ticket": int(getattr(position, "ticket", 0) or 0),
                }
            )
            position_rows.append(row)

        order_rows: list[dict[str, object]] = []
        for order in orders:
            row = self.object_to_dict(order)
            row.update(
                {
                    "symbol": str(getattr(order, "symbol", "")),
                    "ticket": int(getattr(order, "ticket", 0) or 0),
                    "volume_initial": float(getattr(order, "volume_initial", 0.0) or 0.0),
                    "price_open": float(getattr(order, "price_open", 0.0) or 0.0),
                }
            )
            order_rows.append(row)

        return {
            "connected": True,
            "terminal": self.object_to_dict(terminal),
            "account": self.object_to_dict(account),
            "positions": position_rows,
            "orders": order_rows,
            "selected_symbol": selected_symbol,
            "symbol_info": self.object_to_dict(symbol_info),
            "tick": self.object_to_dict(tick),
            "exposure": {
                "positions_count": len(position_rows),
                "orders_count": len(order_rows),
                "floating_profit": total_profit,
                "buy_volume": total_buy_volume,
                "sell_volume": total_sell_volume,
            },
        }
