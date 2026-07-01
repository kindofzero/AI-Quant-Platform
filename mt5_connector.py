from __future__ import annotations

import logging
import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import MetaTrader5 as mt5

from config import MT5Credentials


class MT5ConnectorError(RuntimeError):
    pass


@dataclass(slots=True)
class OrderResponse:
    success: bool
    retcode: int
    message: str
    request: dict[str, Any]
    raw_result: Any = None


class MT5Connector:
    def __init__(
        self,
        terminal_path: str,
        credentials: MT5Credentials,
        magic_number: int = 170017,
        logger: logging.Logger | None = None,
    ) -> None:
        self.terminal_path = terminal_path
        self.credentials = credentials
        self.magic_number = magic_number
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self.connected = False

    def _prelaunch_terminal(self) -> None:
        terminal = Path(self.terminal_path)
        args = [str(terminal), "/portable"]
        try:
            subprocess.Popen(args, cwd=str(terminal.parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as exc:
            self.logger.debug("Could not prelaunch MT5 terminal before retry: %s", exc)

    def _cleanup_duplicate_terminals(self) -> None:
        terminal_name = Path(self.terminal_path).name.lower()
        terminal_root = str(Path(self.terminal_path).resolve().parent).lower()
        ps_script = rf"""
$procs = Get-CimInstance Win32_Process -Filter "name='{terminal_name}'" | Where-Object {{
    ($_.ExecutablePath -replace '/', '\\').ToLower().StartsWith('{terminal_root.replace("'", "''")}\')
}}
$keep = $procs | Where-Object {{ $_.CommandLine -match '/portable' }} | Sort-Object ProcessId | Select-Object -First 1
if(-not $keep) {{ $keep = $procs | Sort-Object ProcessId | Select-Object -First 1 }}
foreach($p in $procs) {{
    if($keep -and $p.ProcessId -eq $keep.ProcessId) {{ continue }}
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}}
"""
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True, timeout=15)
        except Exception as exc:
            self.logger.debug("Could not cleanup duplicate MT5 terminals: %s", exc)

    def _symbol_alias_candidates(self, symbol: str) -> list[str]:
        raw = str(symbol or "").strip()
        candidates: list[str] = []
        if not raw:
            return candidates

        def add(value: str) -> None:
            cleaned = str(value or "").strip()
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)

        add(raw)
        if "." in raw:
            add(raw.split(".", 1)[0])
        else:
            add(f"{raw}.r")
        return candidates

    def _resolve_symbol_name(self, symbol: str) -> str:
        self.ensure_connection()
        for candidate in self._symbol_alias_candidates(symbol):
            info = mt5.symbol_info(candidate)
            if info is not None:
                if candidate != symbol:
                    self.logger.info("Resolved broker symbol alias %s -> %s", symbol, candidate)
                return candidate
        raise MT5ConnectorError(f"Symbol '{symbol}' not found")

    def _filling_mode_name(self, filling_mode: int) -> str:
        mapping = {
            getattr(mt5, "ORDER_FILLING_FOK", -1): "FOK",
            getattr(mt5, "ORDER_FILLING_IOC", -1): "IOC",
            getattr(mt5, "ORDER_FILLING_RETURN", -1): "RETURN",
        }
        return mapping.get(int(filling_mode), str(filling_mode))

    def _price_decimals(self, symbol_info: Any) -> int:
        digits = int(getattr(symbol_info, "digits", 5) or 5)
        return max(digits, 0)

    def _normalize_price(self, symbol_info: Any, value: float | None) -> float:
        if value is None:
            return 0.0
        decimals = self._price_decimals(symbol_info)
        return round(float(value), decimals)

    def _normalize_volume(self, symbol_info: Any, requested_volume: float) -> float:
        step = float(getattr(symbol_info, "volume_step", 0.01) or 0.01)
        minimum = float(getattr(symbol_info, "volume_min", step) or step)
        maximum = float(getattr(symbol_info, "volume_max", max(minimum, requested_volume)) or max(minimum, requested_volume))
        stepped = round(float(requested_volume) / step) * step
        clamped = min(max(stepped, minimum), maximum)
        decimals = max(0, len(str(step).split(".")[-1].rstrip("0")))
        return round(clamped, decimals)

    def _minimum_stop_distance(self, symbol_info: Any) -> float:
        point = float(getattr(symbol_info, "point", 0.0) or 0.0)
        stops_level = float(getattr(symbol_info, "trade_stops_level", 0.0) or 0.0)
        freeze_level = float(getattr(symbol_info, "trade_freeze_level", 0.0) or 0.0)
        min_points = max(stops_level, freeze_level, 2.0)
        return point * min_points if point > 0 else 0.0

    def _normalize_protection(
        self,
        symbol_info: Any,
        side: str,
        entry_price: float,
        sl: float | None,
        tp: float | None,
    ) -> tuple[float, float]:
        if sl is None and tp is None:
            return 0.0, 0.0
        minimum_distance = self._minimum_stop_distance(symbol_info)
        entry_price = self._normalize_price(symbol_info, entry_price)
        side = str(side).strip().lower()
        normalized_sl = 0.0 if sl is None else self._normalize_price(symbol_info, sl)
        normalized_tp = 0.0 if tp is None else self._normalize_price(symbol_info, tp)
        if minimum_distance <= 0:
            return normalized_sl, normalized_tp

        if side == "buy":
            if normalized_sl > 0.0 and entry_price - normalized_sl < minimum_distance:
                normalized_sl = self._normalize_price(symbol_info, entry_price - minimum_distance)
            if normalized_tp > 0.0 and normalized_tp - entry_price < minimum_distance:
                normalized_tp = self._normalize_price(symbol_info, entry_price + minimum_distance)
        else:
            if normalized_sl > 0.0 and normalized_sl - entry_price < minimum_distance:
                normalized_sl = self._normalize_price(symbol_info, entry_price + minimum_distance)
            if normalized_tp > 0.0 and entry_price - normalized_tp < minimum_distance:
                normalized_tp = self._normalize_price(symbol_info, entry_price - minimum_distance)
        return normalized_sl, normalized_tp

    def connect(self, *, ipc_recovery: bool = False) -> None:
        login = int(getattr(self.credentials, "login", 0) or 0)
        password = str(getattr(self.credentials, "password", "") or "").strip()
        server = str(getattr(self.credentials, "server", "") or "").strip()
        if login <= 0 or not password or not server:
            raise MT5ConnectorError("MT5 credentials are empty. Fill login, password and server in MT5 Connection.")
        if self.connected:
            terminal = mt5.terminal_info()
            if terminal is not None and getattr(terminal, "connected", False):
                return
            mt5.shutdown()
            self.connected = False

        last_initialize_error: Any = None
        retry_delays = (0.8, 2.0, 5.0, 8.0) if ipc_recovery else (0.8, 2.0)
        for attempt in range(1, len(retry_delays) + 2):
            try:
                mt5.shutdown()
            except Exception:
                pass
            self.connected = False
            self._cleanup_duplicate_terminals()
            if attempt >= 2:
                self._prelaunch_terminal()
            if mt5.initialize(path=self.terminal_path):
                break
            last_initialize_error = mt5.last_error()
            if not self._is_ipc_error(last_initialize_error) or attempt > len(retry_delays):
                raise MT5ConnectorError(f"MT5 initialize failed: {last_initialize_error}")
            delay = retry_delays[attempt - 1]
            self.logger.warning(
                "MT5 initialize IPC retry %s/%s after %s seconds: %s",
                attempt,
                len(retry_delays) + 1,
                delay,
                last_initialize_error,
            )
            time.sleep(delay)

        if not mt5.login(login=login, password=password, server=server):
            last_error = mt5.last_error()
            mt5.shutdown()
            raise MT5ConnectorError(f"MT5 login failed: {last_error}")
        self.connected = True
        account = mt5.account_info()
        self.logger.info(
            "Connected to MT5 account=%s server=%s balance=%.2f",
            account.login if account else "n/a",
            account.server if account else "n/a",
            account.balance if account else 0.0,
        )

    def shutdown(self) -> None:
        if self.connected:
            mt5.shutdown()
        self.connected = False

    def update_credentials(self, credentials: MT5Credentials) -> None:
        self.credentials = credentials
        self.connected = False

    def ensure_connection(self) -> None:
        if not self.connected:
            self.connect()
            return
        terminal_info = mt5.terminal_info()
        if terminal_info is not None and getattr(terminal_info, "connected", False):
            return
        last_error = mt5.last_error()
        self.logger.warning("MT5 terminal disconnected, reconnecting automatically: %s", last_error)
        mt5.shutdown()
        self.connected = False
        time.sleep(0.5)
        self.connect(ipc_recovery=True)

    def _last_error_is_ipc_disconnect(self) -> bool:
        error = mt5.last_error()
        return self._is_ipc_error(error)

    @staticmethod
    def _is_ipc_error(error: Any) -> bool:
        if isinstance(error, tuple) and error:
            try:
                if int(error[0]) in {-10001, -10002, -10003, -10004, -10005, -6}:
                    return True
            except Exception:
                pass
        text = str(error).lower()
        return "ipc" in text or "pipe server" in text or "terminal disconnected" in text or "authorization failed" in text

    def _reconnect_after_ipc_disconnect(self) -> None:
        self.logger.warning("MT5 IPC channel failed, forcing reconnect: %s", mt5.last_error())
        try:
            mt5.shutdown()
        finally:
            self.connected = False
        time.sleep(0.8)
        self.connect(ipc_recovery=True)

    def symbols_get(self, search: str | None = None) -> list[Any]:
        self.ensure_connection()
        symbols = list(mt5.symbols_get() or [])
        if search:
            needle = search.lower()
            symbols = [symbol for symbol in symbols if needle in symbol.name.lower()]
        return symbols

    def ensure_symbol(self, symbol: str) -> Any:
        self.ensure_connection()
        resolved_symbol = self._resolve_symbol_name(symbol)
        info = mt5.symbol_info(resolved_symbol)
        if info is None:
            raise MT5ConnectorError(f"Symbol '{symbol}' not found")
        if not info.visible and not mt5.symbol_select(resolved_symbol, True):
            raise MT5ConnectorError(f"Cannot select symbol '{resolved_symbol}': {mt5.last_error()}")
        return mt5.symbol_info(resolved_symbol)

    def symbol_info(self, symbol: str) -> Any:
        info = self.ensure_symbol(symbol)
        return info

    def account_info(self) -> Any:
        self.ensure_connection()
        info = mt5.account_info()
        if info is None:
            raise MT5ConnectorError(f"Cannot read account info: {mt5.last_error()}")
        return info

    def terminal_info(self) -> Any:
        self.ensure_connection()
        info = mt5.terminal_info()
        if info is None:
            raise MT5ConnectorError(f"Cannot read terminal info: {mt5.last_error()}")
        return info

    def latest_tick(self, symbol: str) -> Any:
        info = self.ensure_symbol(symbol)
        resolved_symbol = str(getattr(info, "name", symbol) or symbol)
        tick = mt5.symbol_info_tick(resolved_symbol)
        if tick is None and self._last_error_is_ipc_disconnect():
            self._reconnect_after_ipc_disconnect()
            info = self.ensure_symbol(symbol)
            resolved_symbol = str(getattr(info, "name", symbol) or symbol)
            tick = mt5.symbol_info_tick(resolved_symbol)
        if tick is None:
            raise MT5ConnectorError(f"Cannot get latest tick for '{resolved_symbol}': {mt5.last_error()}")
        return tick

    def copy_ticks_range(self, symbol: str, date_from: datetime, date_to: datetime, flags: int | None = None) -> Any:
        info = self.ensure_symbol(symbol)
        resolved_symbol = str(getattr(info, "name", symbol) or symbol)
        tick_flags = mt5.COPY_TICKS_ALL if flags is None else int(flags)
        ticks = mt5.copy_ticks_range(resolved_symbol, date_from, date_to, tick_flags)
        if ticks is None and self._last_error_is_ipc_disconnect():
            self._reconnect_after_ipc_disconnect()
            info = self.ensure_symbol(symbol)
            resolved_symbol = str(getattr(info, "name", symbol) or symbol)
            ticks = mt5.copy_ticks_range(resolved_symbol, date_from, date_to, tick_flags)
        if ticks is None:
            raise MT5ConnectorError(f"Cannot fetch ticks range for '{resolved_symbol}': {mt5.last_error()}")
        return ticks

    def market_book_snapshot(self, symbol: str) -> list[Any]:
        info = self.ensure_symbol(symbol)
        resolved_symbol = str(getattr(info, "name", symbol) or symbol)
        subscribed = mt5.market_book_add(resolved_symbol)
        book = mt5.market_book_get(resolved_symbol)
        if subscribed:
            mt5.market_book_release(resolved_symbol)
        if book is None:
            raise MT5ConnectorError(f"Cannot fetch market book for '{resolved_symbol}': {mt5.last_error()}")
        return list(book or [])

    def copy_rates_from(
        self,
        symbol: str,
        timeframe: int,
        count: int,
    ) -> Any:
        info = self.ensure_symbol(symbol)
        resolved_symbol = str(getattr(info, "name", symbol) or symbol)
        rates = mt5.copy_rates_from_pos(resolved_symbol, timeframe, 0, count)
        if rates is None and self._last_error_is_ipc_disconnect():
            self._reconnect_after_ipc_disconnect()
            info = self.ensure_symbol(symbol)
            resolved_symbol = str(getattr(info, "name", symbol) or symbol)
            rates = mt5.copy_rates_from_pos(resolved_symbol, timeframe, 0, count)
        if rates is None:
            raise MT5ConnectorError(f"Cannot fetch rates for '{resolved_symbol}': {mt5.last_error()}")
        return rates

    def copy_rates_range(
        self,
        symbol: str,
        timeframe: int,
        date_from: datetime,
        date_to: datetime,
    ) -> Any:
        info = self.ensure_symbol(symbol)
        resolved_symbol = str(getattr(info, "name", symbol) or symbol)
        rates = mt5.copy_rates_range(resolved_symbol, timeframe, date_from, date_to)
        if rates is None and self._last_error_is_ipc_disconnect():
            self._reconnect_after_ipc_disconnect()
            info = self.ensure_symbol(symbol)
            resolved_symbol = str(getattr(info, "name", symbol) or symbol)
            rates = mt5.copy_rates_range(resolved_symbol, timeframe, date_from, date_to)
        if rates is None:
            raise MT5ConnectorError(f"Cannot fetch rates range for '{resolved_symbol}': {mt5.last_error()}")
        return rates

    def positions_get(self, symbol: str | None = None) -> list[Any]:
        self.ensure_connection()
        if symbol:
            resolved_symbol = self._resolve_symbol_name(symbol)
            positions = mt5.positions_get(symbol=resolved_symbol)
        else:
            positions = mt5.positions_get()
        return list(positions or [])

    def orders_get(self, symbol: str | None = None) -> list[Any]:
        self.ensure_connection()
        if symbol:
            resolved_symbol = self._resolve_symbol_name(symbol)
            orders = mt5.orders_get(symbol=resolved_symbol)
        else:
            orders = mt5.orders_get()
        return list(orders or [])

    def _candidate_filling_modes(self, symbol: str, preferred: int | None = None) -> list[int]:
        info = self.ensure_symbol(symbol)
        filling_flags = int(getattr(info, "filling_mode", 0) or 0)
        supported = [
            mt5.ORDER_FILLING_FOK,
            mt5.ORDER_FILLING_IOC,
            mt5.ORDER_FILLING_RETURN,
        ]
        symbol_modes: list[int] = []
        # MT5 exposes symbol filling support as flags: 1=FOK, 2=IOC.
        # Treating the raw value as ORDER_FILLING_RETURN makes some brokers
        # reject otherwise valid orders with "Unsupported filling mode".
        if filling_flags & 1:
            symbol_modes.append(mt5.ORDER_FILLING_FOK)
        if filling_flags & 2:
            symbol_modes.append(mt5.ORDER_FILLING_IOC)
        candidates: list[int] = []
        for mode in (*symbol_modes, preferred, mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_RETURN):
            if mode is None:
                continue
            mode = int(mode)
            if mode in supported and mode not in candidates:
                candidates.append(mode)
        if not candidates:
            candidates.append(mt5.ORDER_FILLING_IOC)
        return candidates

    def _resolve_filling_mode(self, symbol: str) -> int:
        return self._candidate_filling_modes(symbol)[0]

    def _order_check(self, request: dict[str, Any]) -> tuple[bool, str]:
        result = mt5.order_check(request)
        if result is None:
            return False, f"order_check returned None: {mt5.last_error()}"
        retcode = int(getattr(result, "retcode", 0) or 0)
        comment = str(getattr(result, "comment", "") or "")
        success_codes = {
            0,
            getattr(mt5, "TRADE_RETCODE_DONE", -1),
            getattr(mt5, "TRADE_RETCODE_PLACED", -1),
        }
        return retcode in success_codes, comment

    def _sanitize_trade_comment(self, comment: str) -> str:
        raw = str(comment or "catboost")
        safe = re.sub(r"[^A-Za-z0-9 _.-]+", "-", raw)
        safe = re.sub(r"[- ]{2,}", "-", safe).strip(" -._")
        return (safe or "catboost")[:28]

    def order_send(self, request: dict[str, Any]) -> OrderResponse:
        self.ensure_connection()
        request = dict(request)
        if "comment" in request:
            request["comment"] = self._sanitize_trade_comment(str(request.get("comment", "")))
        symbol = str(request.get("symbol", "") or "")
        initial_filling = request.get("type_filling")
        candidates = (
            self._candidate_filling_modes(symbol, int(initial_filling))
            if symbol and "type_filling" in request
            else [initial_filling] if initial_filling is not None else [None]
        )
        last_result = None
        last_message = ""
        last_request = dict(request)
        for attempt_index, filling_mode in enumerate(candidates, start=1):
            attempt_request = dict(request)
            if filling_mode is not None:
                attempt_request["type_filling"] = int(filling_mode)
            check_ok, check_comment = self._order_check(attempt_request)
            if not check_ok:
                self.logger.warning(
                    "MT5 order_check warning for %s filling=%s: %s",
                    symbol or attempt_request.get("symbol", ""),
                    self._filling_mode_name(attempt_request.get("type_filling", -1)),
                    check_comment or "preflight rejected",
                )
            result = mt5.order_send(attempt_request)
            if result is None:
                raise MT5ConnectorError(f"order_send returned None: {mt5.last_error()}")
            last_result = result
            last_request = attempt_request
            success = result.retcode == mt5.TRADE_RETCODE_DONE
            if success:
                self.logger.info(
                    "MT5 order success retcode=%s order=%s filling=%s attempt=%s",
                    result.retcode,
                    result.order,
                    self._filling_mode_name(attempt_request.get("type_filling", -1)),
                    attempt_index,
                )
                return OrderResponse(
                    success=True,
                    retcode=result.retcode,
                    message=getattr(result, "comment", ""),
                    request=attempt_request,
                    raw_result=result,
                )
            last_message = f"{getattr(result, 'comment', '')} last_error={mt5.last_error()}"
            if result.retcode == getattr(mt5, "TRADE_RETCODE_INVALID_FILL", 10030) and attempt_index < len(candidates):
                self.logger.warning(
                    "MT5 filling mode %s rejected for %s, retrying with fallback mode (%s/%s)",
                    self._filling_mode_name(attempt_request.get("type_filling", -1)),
                    symbol,
                    attempt_index + 1,
                    len(candidates),
                )
                continue
            break

        if last_result is not None:
            self.logger.error("MT5 order failed retcode=%s request=%s", last_result.retcode, last_request)
            return OrderResponse(
                success=False,
                retcode=last_result.retcode,
                message=last_message,
                request=last_request,
                raw_result=last_result,
            )
        raise MT5ConnectorError(f"MT5 order failed without result: {request}")

    def open_position(
        self,
        symbol: str,
        side: str,
        volume: float,
        sl: float | None = None,
        tp: float | None = None,
        comment: str = "catboost-bot",
        deviation: int = 20,
    ) -> OrderResponse:
        symbol_info = self.ensure_symbol(symbol)
        resolved_symbol = str(getattr(symbol_info, "name", symbol) or symbol)
        tick = self.latest_tick(resolved_symbol)
        side = side.lower()
        order_type = mt5.ORDER_TYPE_BUY if side == "buy" else mt5.ORDER_TYPE_SELL
        price = self._normalize_price(symbol_info, tick.ask if side == "buy" else tick.bid)
        normalized_volume = self._normalize_volume(symbol_info, volume)
        normalized_sl, normalized_tp = self._normalize_protection(symbol_info, side, price, sl, tp)
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": resolved_symbol,
            "volume": float(normalized_volume),
            "type": order_type,
            "price": price,
            "sl": normalized_sl,
            "tp": normalized_tp,
            "deviation": deviation,
            "magic": self.magic_number,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self._resolve_filling_mode(resolved_symbol),
        }
        return self.order_send(request)

    def close_position(
        self,
        position: Any,
        volume: float | None = None,
        comment: str = "catboost-bot-close",
        deviation: int = 20,
    ) -> OrderResponse:
        symbol_info = self.ensure_symbol(position.symbol)
        tick = self.latest_tick(position.symbol)
        is_buy = position.type == mt5.POSITION_TYPE_BUY
        order_type = mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY
        price = self._normalize_price(symbol_info, tick.bid if is_buy else tick.ask)
        normalized_volume = self._normalize_volume(symbol_info, float(volume or position.volume))
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": position.symbol,
            "position": position.ticket,
            "volume": float(normalized_volume),
            "type": order_type,
            "price": price,
            "deviation": deviation,
            "magic": self.magic_number,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self._resolve_filling_mode(position.symbol),
        }
        return self.order_send(request)

    def modify_position(
        self,
        position: Any,
        sl: float | None = None,
        tp: float | None = None,
        comment: str = "catboost-bot-modify",
    ) -> OrderResponse:
        symbol_info = self.ensure_symbol(position.symbol)
        side = "buy" if position.type == mt5.POSITION_TYPE_BUY else "sell"
        entry_price = float(getattr(position, "price_open", 0.0) or 0.0)
        normalized_sl, normalized_tp = self._normalize_protection(
            symbol_info,
            side,
            entry_price,
            position.sl if sl is None else sl,
            position.tp if tp is None else tp,
        )
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": position.symbol,
            "position": position.ticket,
            "sl": normalized_sl,
            "tp": normalized_tp,
            "magic": self.magic_number,
            "comment": comment,
        }
        return self.order_send(request)

    def order_modify(
        self,
        position: Any,
        sl: float | None = None,
        tp: float | None = None,
        comment: str = "catboost-bot-modify",
    ) -> OrderResponse:
        return self.modify_position(position=position, sl=sl, tp=tp, comment=comment)
