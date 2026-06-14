from __future__ import annotations

import time
from typing import Any

import MetaTrader5 as mt5
import numpy as np
import pandas as pd


class SymbolScannerOrchestrator:
    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def get_symbol_catalog(self, search: str | None = None) -> list[dict[str, str]]:
        self.connector.connect()
        try:
            catalog: list[dict[str, str]] = []
            needle = search.lower() if search else None
            for symbol in self.connector.symbols_get():
                path = str(getattr(symbol, "path", "") or "")
                description = str(getattr(symbol, "description", "") or "")
                if needle:
                    haystack = f"{symbol.name} {path} {description}".lower()
                    if needle not in haystack:
                        continue
                catalog.append(
                    {
                        "name": symbol.name,
                        "path": path,
                        "description": description,
                    }
                )
            self.logger.info("Loaded symbol catalog | count=%d | search=%s", len(catalog), search or "-")
            return catalog
        finally:
            self.connector.shutdown()

    def get_available_symbols(self, search: str | None = None) -> list[str]:
        return [item["name"] for item in self.get_symbol_catalog(search=search)]

    @staticmethod
    def scanner_trade_mode_name(trade_mode: int | None) -> str:
        mapping = {
            mt5.SYMBOL_TRADE_MODE_DISABLED: "DISABLED",
            mt5.SYMBOL_TRADE_MODE_LONGONLY: "LONG_ONLY",
            mt5.SYMBOL_TRADE_MODE_SHORTONLY: "SHORT_ONLY",
            mt5.SYMBOL_TRADE_MODE_CLOSEONLY: "CLOSE_ONLY",
            mt5.SYMBOL_TRADE_MODE_FULL: "FULL",
        }
        return mapping.get(int(trade_mode or -1), str(trade_mode))

    @staticmethod
    def scanner_linreg_slope_r2(series: pd.Series, lookback: int = 40) -> tuple[float, float]:
        window = series.dropna().tail(lookback)
        if len(window) < max(lookback // 2, 20):
            return 0.0, 0.0
        y = np.log(window.to_numpy(dtype=float))
        x = np.arange(len(y), dtype=float)
        slope, intercept = np.polyfit(x, y, 1)
        fitted = slope * x + intercept
        ss_res = float(np.sum((y - fitted) ** 2))
        ss_tot = float(np.sum((y - np.mean(y)) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
        return float(slope), float(np.clip(r2, 0.0, 1.0))

    @staticmethod
    def scanner_adx(frame: pd.DataFrame, window: int = 14) -> tuple[float, float, float]:
        high = frame["high"].astype(float)
        low = frame["low"].astype(float)
        close = frame["close"].astype(float)
        up_move = high.diff()
        down_move = -low.diff()
        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
        tr = pd.concat(
            [
                (high - low),
                (high - close.shift(1)).abs(),
                (low - close.shift(1)).abs(),
            ],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(window).mean().replace(0, np.nan)
        plus_di = 100.0 * plus_dm.rolling(window).mean() / atr
        minus_di = 100.0 * minus_dm.rolling(window).mean() / atr
        dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
        adx = dx.rolling(window).mean().replace([np.inf, -np.inf], np.nan).fillna(0.0)
        return float(adx.iloc[-1]), float(plus_di.fillna(0.0).iloc[-1]), float(minus_di.fillna(0.0).iloc[-1])

    def score_trend_symbol(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        symbol_path: str,
        description: str,
    ) -> dict[str, object] | None:
        path_segments = [segment for segment in symbol_path.split("\\") if segment]
        top_category = path_segments[0] if path_segments else "Other"
        frame = self.data_manager.fetch_ohlcv(symbol, timeframe, bars=bars, use_cache=False, force_refresh=True)
        if len(frame) < 220:
            return None

        close = frame["close"].astype(float)
        high = frame["high"].astype(float)
        low = frame["low"].astype(float)
        ema50 = close.ewm(span=50, adjust=False).mean()
        ema200 = close.ewm(span=200, adjust=False).mean()
        price = float(close.iloc[-1])
        ema50_last = float(ema50.iloc[-1])
        ema200_last = float(ema200.iloc[-1])
        ema_slope_5 = float((ema50.iloc[-1] / ema50.iloc[-6] - 1.0) if len(ema50) > 6 and ema50.iloc[-6] else 0.0)

        adx_value, plus_di, minus_di = self.scanner_adx(frame, 14)
        slope, r2 = self.scanner_linreg_slope_r2(close, 40)

        donchian_high = high.shift(1).rolling(20).max().iloc[-1]
        donchian_low = low.shift(1).rolling(20).min().iloc[-1]
        donchian_width = float(max((donchian_high - donchian_low), 1e-9))
        breakout = 1 if price > float(donchian_high) else (-1 if price < float(donchian_low) else 0)

        atr_proxy = float((high - low).rolling(14).mean().iloc[-1] or 0.0)
        atr_move = float((price - float(close.iloc[-21])) / atr_proxy) if len(close) > 21 and atr_proxy > 0 else 0.0

        ema_stack_bull = price > ema50_last > ema200_last and ema_slope_5 > 0
        ema_stack_bear = price < ema50_last < ema200_last and ema_slope_5 < 0
        if ema_stack_bull:
            bias = "LONG"
        elif ema_stack_bear:
            bias = "SHORT"
        else:
            bias = "FLAT"

        ema_structure_strength = 1.0 if bias in {"LONG", "SHORT"} else 0.0
        adx_strength = float(np.clip((adx_value - 15.0) / 20.0, 0.0, 1.0))
        smooth_strength = float(np.clip(abs((price / float(close.iloc[-40]) - 1.0) if len(close) > 40 and close.iloc[-40] else 0.0) / 0.04, 0.0, 1.0) * np.clip(r2, 0.0, 1.0))
        breakout_strength = 1.0 if breakout != 0 else float(np.clip(abs((price - (float(donchian_high) + float(donchian_low)) / 2.0) / donchian_width) - 0.15, 0.0, 1.0))
        atr_strength = float(np.clip(abs(atr_move) / 8.0, 0.0, 1.0))

        symbol_info = self.connector.symbol_info(symbol)
        tick = self.connector.latest_tick(symbol)
        point = float(getattr(symbol_info, "point", 0.0001) or 0.0001)
        spread_points = float((float(tick.ask) - float(tick.bid)) / point) if point > 0 else 0.0
        spread_penalty = float(np.clip(spread_points / 80.0, 0.0, 1.0))
        trend_score = float(
            100.0
            * (
                0.25 * ema_structure_strength
                + 0.20 * adx_strength
                + 0.20 * smooth_strength
                + 0.20 * breakout_strength
                + 0.10 * atr_strength
                - 0.05 * spread_penalty
            )
        )

        tick_time = int(getattr(tick, "time", 0) or 0)
        tick_age_seconds = float(max(time.time() - tick_time, 0.0)) if tick_time else 999999.0
        trade_mode = int(getattr(symbol_info, "trade_mode", mt5.SYMBOL_TRADE_MODE_DISABLED))
        tradable_now = trade_mode != mt5.SYMBOL_TRADE_MODE_DISABLED and tick_age_seconds <= max(self.data_manager.timeframe_seconds(timeframe) * 4, 3600)

        return {
            "symbol": symbol,
            "category": top_category,
            "description": description,
            "timeframe": timeframe,
            "trend_score": round(trend_score, 3),
            "bias": bias,
            "adx": round(adx_value, 2),
            "plus_di": round(plus_di, 2),
            "minus_di": round(minus_di, 2),
            "ema_slope_5": round(ema_slope_5 * 100.0, 3),
            "slope_r2": round(abs(slope) * r2 * 10000.0, 3),
            "breakout": breakout,
            "atr_move": round(atr_move, 3),
            "spread_points": round(spread_points, 1),
            "tick_age_sec": int(tick_age_seconds),
            "trade_mode": self.scanner_trade_mode_name(trade_mode),
            "tradable_now": bool(tradable_now),
            "price": round(price, 5),
        }

    def scan_symbol_trends(
        self,
        *,
        timeframe: str,
        bars: int = 320,
        search: str | None = None,
        top_n: int = 100,
        progress_callback: object | None = None,
    ) -> list[dict[str, object]]:
        self._emit_progress(progress_callback, "scanner", 2, "Connecting to MT5 for trend scan")
        self.connector.connect()
        rows: list[dict[str, object]] = []
        try:
            needle = search.lower() if search else None
            catalog: list[dict[str, str]] = []
            for symbol in self.connector.symbols_get():
                path = str(getattr(symbol, "path", "") or "")
                description = str(getattr(symbol, "description", "") or "")
                if needle:
                    haystack = f"{symbol.name} {path} {description}".lower()
                    if needle not in haystack:
                        continue
                catalog.append({"name": symbol.name, "path": path, "description": description})
            total = max(len(catalog), 1)
            for index, item in enumerate(catalog, start=1):
                symbol = item["name"]
                progress = 5.0 + (index / total) * 90.0
                self._emit_progress(progress_callback, "scanner", progress, f"Scanning {symbol}")
                try:
                    row = self.score_trend_symbol(
                        symbol=symbol,
                        timeframe=timeframe,
                        bars=bars,
                        symbol_path=item.get("path", ""),
                        description=item.get("description", ""),
                    )
                    if row is not None:
                        rows.append(row)
                except Exception as exc:
                    self.logger.debug("Trend scan skipped %s: %s", symbol, exc)
                    continue
            ranked = sorted(rows, key=lambda item: (float(item.get("trend_score", 0.0)), bool(item.get("tradable_now", False))), reverse=True)
            for rank, row in enumerate(ranked[:top_n], start=1):
                row["rank"] = rank
            return ranked[:top_n]
        finally:
            self.connector.shutdown()
            self._emit_progress(progress_callback, "scanner", 100, "Trend scan finished")
