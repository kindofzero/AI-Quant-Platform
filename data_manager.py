from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import logging
from pathlib import Path
import re

import MetaTrader5 as mt5
import pandas as pd

from mt5_connector import MT5Connector
from features.orderflow_tick_ai import build_market_book_features, build_tick_microstructure_features


TIMEFRAME_MAP: dict[str, tuple[int, int]] = {
    "M1": (mt5.TIMEFRAME_M1, 60),
    "M2": (mt5.TIMEFRAME_M2, 120),
    "M3": (mt5.TIMEFRAME_M3, 180),
    "M4": (mt5.TIMEFRAME_M4, 240),
    "M5": (mt5.TIMEFRAME_M5, 300),
    "M6": (mt5.TIMEFRAME_M6, 360),
    "M10": (mt5.TIMEFRAME_M10, 600),
    "M12": (mt5.TIMEFRAME_M12, 720),
    "M15": (mt5.TIMEFRAME_M15, 900),
    "M20": (mt5.TIMEFRAME_M20, 1200),
    "M30": (mt5.TIMEFRAME_M30, 1800),
    "H1": (mt5.TIMEFRAME_H1, 3600),
    "H2": (mt5.TIMEFRAME_H2, 7200),
    "H3": (mt5.TIMEFRAME_H3, 10800),
    "H4": (mt5.TIMEFRAME_H4, 14400),
    "H6": (mt5.TIMEFRAME_H6, 21600),
    "H8": (mt5.TIMEFRAME_H8, 28800),
    "H12": (mt5.TIMEFRAME_H12, 43200),
    "D1": (mt5.TIMEFRAME_D1, 86400),
    "W1": (mt5.TIMEFRAME_W1, 604800),
    "MN1": (mt5.TIMEFRAME_MN1, 2592000),
}


class DataManager:
    def __init__(self, connector: MT5Connector, cache_dir: str = "cache") -> None:
        self.connector = connector
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(self.__class__.__name__)

    def timeframe_to_mt5(self, timeframe: str) -> int:
        key = timeframe.upper()
        if key not in TIMEFRAME_MAP:
            raise ValueError(f"Unsupported timeframe '{timeframe}'")
        return TIMEFRAME_MAP[key][0]

    def timeframe_seconds(self, timeframe: str) -> int:
        key = timeframe.upper()
        if key not in TIMEFRAME_MAP:
            raise ValueError(f"Unsupported timeframe '{timeframe}'")
        return TIMEFRAME_MAP[key][1]

    def supported_timeframes(self) -> list[str]:
        return list(TIMEFRAME_MAP.keys())

    def cache_path(self, symbol: str, timeframe: str) -> Path:
        safe_symbol = self._safe_cache_symbol(symbol)
        return self.cache_dir / f"{safe_symbol}_{timeframe.upper()}.csv"

    def cache_parquet_path(self, symbol: str, timeframe: str) -> Path:
        safe_symbol = self._safe_cache_symbol(symbol)
        return self.cache_dir / f"{safe_symbol}_{timeframe.upper()}.parquet"

    def _safe_cache_symbol(self, symbol: str) -> str:
        return re.sub(r"[^A-Za-z0-9_.-]+", "_", symbol.strip())

    def _normalize_cached_frame(self, frame: pd.DataFrame) -> pd.DataFrame:
        if frame.empty:
            return pd.DataFrame()
        normalized = frame.copy()
        if "time" in normalized.columns:
            normalized["time"] = pd.to_datetime(normalized["time"], utc=True)
            normalized = normalized.set_index("time")
        else:
            normalized.index = pd.to_datetime(normalized.index, utc=True)
        return normalized.sort_index()

    def _read_ohlcv_cache(self, symbol: str, timeframe: str) -> pd.DataFrame:
        parquet_file = self.cache_parquet_path(symbol, timeframe)
        csv_file = self.cache_path(symbol, timeframe)
        if parquet_file.exists():
            try:
                return self._normalize_cached_frame(pd.read_parquet(parquet_file))
            except Exception as exc:
                self.logger.warning("Could not read parquet cache %s: %s; falling back to CSV", parquet_file, exc)
        if csv_file.exists():
            return self._normalize_cached_frame(pd.read_csv(csv_file, parse_dates=["time"]))
        return pd.DataFrame()

    def _write_ohlcv_cache(self, symbol: str, timeframe: str, frame: pd.DataFrame) -> None:
        if frame.empty:
            return
        parquet_file = self.cache_parquet_path(symbol, timeframe)
        csv_file = self.cache_path(symbol, timeframe)
        payload = frame.copy()
        try:
            existing = self._read_ohlcv_cache(symbol, timeframe)
        except Exception:
            existing = pd.DataFrame()
        if not existing.empty:
            payload = pd.concat([existing, payload]).sort_index()
            payload = payload[~payload.index.duplicated(keep="last")]
        payload.index.name = "time"
        payload = payload.reset_index()
        try:
            payload.to_parquet(parquet_file, index=False)
            # Keep an old CSV cache only if it already exists, so external/manual
            # workflows do not break while the bot moves to faster parquet reads.
            if csv_file.exists():
                payload.to_csv(csv_file, index=False)
        except Exception as exc:
            self.logger.warning("Could not write parquet cache %s: %s; writing CSV fallback", parquet_file, exc)
            payload.to_csv(csv_file, index=False)

    def _to_frame(self, rates: object) -> pd.DataFrame:
        df = pd.DataFrame(rates)
        if df.empty:
            raise ValueError("Received empty OHLCV dataset")
        df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        df = df.rename(columns={"tick_volume": "volume"})
        df = df.set_index("time").sort_index()
        return df

    def _coerce_range_bound(self, value: str | date | datetime, *, end_of_day: bool = False) -> datetime:
        if isinstance(value, datetime):
            moment = value
            date_only = False
        elif isinstance(value, date):
            moment = datetime.combine(value, datetime.min.time())
            date_only = True
        else:
            text = str(value).strip()
            moment = datetime.fromisoformat(text)
            date_only = len(text) <= 10
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        else:
            moment = moment.astimezone(timezone.utc)
        if end_of_day and date_only:
            moment = moment + timedelta(days=1) - timedelta(seconds=1)
        return moment

    def _range_chunk_days(self, timeframe: str) -> int:
        seconds = self.timeframe_seconds(timeframe)
        if seconds <= 300:
            return 30
        if seconds <= 1800:
            return 90
        if seconds <= 14400:
            return 180
        return 3650

    def _copy_rates_range_chunked(
        self,
        symbol: str,
        mt5_timeframe: int,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        frames: list[pd.DataFrame] = []
        chunk_days = self._range_chunk_days(timeframe)
        cursor = start
        while cursor <= end:
            chunk_end = min(end, cursor + timedelta(days=chunk_days) - timedelta(seconds=1))
            try:
                chunk = self._to_frame(self.connector.copy_rates_range(symbol, mt5_timeframe, cursor, chunk_end))
            except Exception as exc:
                self.logger.warning(
                    "Could not load %s %s chunk %s..%s: %s",
                    symbol,
                    timeframe,
                    cursor.date(),
                    chunk_end.date(),
                    exc,
                )
            else:
                if not chunk.empty:
                    frames.append(chunk)
            cursor = chunk_end + timedelta(seconds=1)

        if not frames:
            return pd.DataFrame()
        frame = pd.concat(frames).sort_index()
        return frame[~frame.index.duplicated(keep="last")]

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        bars: int = 5000,
        use_cache: bool = True,
        force_refresh: bool = False,
        persist_cache: bool = True,
    ) -> pd.DataFrame:
        cached = pd.DataFrame()
        if use_cache and not force_refresh:
            cached = self._read_ohlcv_cache(symbol, timeframe)

        mt5_timeframe = self.timeframe_to_mt5(timeframe)
        fresh = self._to_frame(self.connector.copy_rates_from(symbol, mt5_timeframe, bars))
        combined = pd.concat([cached, fresh]).sort_index()
        combined = combined[~combined.index.duplicated(keep="last")]
        combined = combined.tail(bars)
        if persist_cache:
            self._write_ohlcv_cache(symbol, timeframe, combined)
        self.logger.info("Loaded %s bars for %s %s", len(combined), symbol, timeframe)
        return combined

    def update_realtime(self, symbol: str, timeframe: str, bars: int = 1000) -> pd.DataFrame:
        return self.fetch_ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            bars=bars,
            use_cache=True,
            force_refresh=True,
            persist_cache=False,
        )

    def fetch_ohlcv_range(
        self,
        symbol: str,
        timeframe: str,
        start_date: str | date | datetime,
        end_date: str | date | datetime,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        start = self._coerce_range_bound(start_date)
        end = self._coerce_range_bound(end_date, end_of_day=True)
        cached = pd.DataFrame()
        if use_cache:
            cached = self._read_ohlcv_cache(symbol, timeframe)
            if not cached.empty:
                cached_range = cached[(cached.index >= pd.Timestamp(start)) & (cached.index <= pd.Timestamp(end))]
                bar_tolerance = pd.Timedelta(seconds=self.timeframe_seconds(timeframe))
                coverage_tolerance = pd.Timedelta(days=4)
                if bar_tolerance > coverage_tolerance:
                    coverage_tolerance = bar_tolerance
                expected_bars = max(2, int(((end - start).total_seconds() / self.timeframe_seconds(timeframe)) * 0.35))
                if (
                    not cached_range.empty
                    and len(cached_range) >= expected_bars
                    and cached_range.index.min() <= pd.Timestamp(start) + coverage_tolerance
                    and cached_range.index.max() >= pd.Timestamp(end) - coverage_tolerance
                ):
                    self.logger.info(
                        "Loaded %s cached bars for %s %s from %s to %s",
                        len(cached_range),
                        symbol,
                        timeframe,
                        start_date,
                        end_date,
                    )
                    return cached_range
        mt5_timeframe = self.timeframe_to_mt5(timeframe)
        try:
            frame = self._to_frame(self.connector.copy_rates_range(symbol, mt5_timeframe, start, end))
        except Exception as exc:
            self.logger.warning(
                "Full OHLCV range fetch failed for %s %s %s..%s: %s; retrying in chunks",
                symbol,
                timeframe,
                start_date,
                end_date,
                exc,
            )
            frame = self._copy_rates_range_chunked(symbol, mt5_timeframe, timeframe, start, end)
        if use_cache and not cached.empty:
            frame = pd.concat([cached, frame]).sort_index()
            frame = frame[~frame.index.duplicated(keep="last")]
        frame = frame[(frame.index >= pd.Timestamp(start)) & (frame.index <= pd.Timestamp(end))]
        if frame.empty:
            raise ValueError("Received empty OHLCV dataset")
        if use_cache:
            self._write_ohlcv_cache(symbol, timeframe, frame)
        self.logger.info("Loaded %s bars for %s %s from %s to %s", len(frame), symbol, timeframe, start_date, end_date)
        return frame

    def fetch_ticks_range(
        self,
        symbol: str,
        start_date: str | date | datetime,
        end_date: str | date | datetime,
        enrich_orderflow: bool = True,
    ) -> pd.DataFrame:
        start = self._coerce_range_bound(start_date)
        end = self._coerce_range_bound(end_date, end_of_day=True)
        ticks = self.connector.copy_ticks_range(symbol, start, end)
        frame = pd.DataFrame(ticks)
        if frame.empty:
            return frame
        if enrich_orderflow:
            frame = build_tick_microstructure_features(frame)
        self.logger.info("Loaded %s ticks for %s from %s to %s", len(frame), symbol, start_date, end_date)
        return frame

    def fetch_market_book_features(self, symbol: str) -> dict[str, float]:
        book = self.connector.market_book_snapshot(symbol)
        return build_market_book_features(pd.DataFrame(book))
