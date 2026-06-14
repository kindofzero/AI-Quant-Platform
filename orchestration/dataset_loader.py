from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


class DatasetLoader:
    """Boundary for dataset, snapshot, and multi-timeframe loading workflows."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def capture_backtest_snapshots(
        self,
        *,
        symbol: str,
        timeframe: str,
        dataset: pd.DataFrame,
        timeframe_context: dict[str, pd.DataFrame],
        source: str,
        start_date: str | None,
        end_date: str | None,
    ) -> list[dict[str, object]]:
        return self.app._capture_backtest_snapshots(
            symbol=symbol,
            timeframe=timeframe,
            dataset=dataset,
            timeframe_context=timeframe_context,
            source=source,
            start_date=start_date,
            end_date=end_date,
        )

    def persist_dataset_manifest(self, **kwargs: Any) -> Path:
        return self.app._persist_dataset_manifest(**kwargs)

    def warm_up_python_backtest_history(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str | None,
        end_date: str | None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        return self._warm_up_python_backtest_history(
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            progress_callback=progress_callback,
        )

    def load_backtest_dataset(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
        *,
        history_warmup: dict[str, object] | None = None,
    ) -> pd.DataFrame:
        return self._load_backtest_dataset(
            symbol,
            timeframe,
            bars,
            start_date,
            end_date,
            history_warmup=history_warmup,
        )

    def load_backtest_execution_dataset(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
    ) -> pd.DataFrame | None:
        return self._load_backtest_execution_dataset(symbol, timeframe, bars, start_date, end_date)

    def load_multi_timeframe_datasets(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
        *,
        primary_dataset: pd.DataFrame,
    ) -> dict[str, pd.DataFrame]:
        return self._load_multi_timeframe_datasets(
            symbol,
            timeframe,
            bars,
            start_date,
            end_date,
            primary_dataset=primary_dataset,
        )

    def _validate_backtest_primary_dataset(
        self,
        *,
        symbol: str,
        timeframe: str,
        frame: pd.DataFrame,
        start_date: str | None,
        end_date: str | None,
    ) -> None:
        if not bool(getattr(self.config, "backtest_validate_primary_data", True)):
            return
        if not isinstance(frame, pd.DataFrame) or frame.empty:
            raise ValueError(
                f"Backtest data check failed for {symbol} {timeframe}: primary timeframe has no bars. "
                "Refresh/download MT5 history for this symbol and period, then run backtest again."
            )

        row_count = int(len(frame))
        start = self._parse_iso_date(start_date)
        end = self._parse_iso_date(end_date)
        requested_days = ((end - start).days + 1) if start is not None and end is not None else 999
        configured_min = max(int(getattr(self.config, "backtest_min_primary_bars", 300) or 300), 1)
        short_min = max(int(getattr(self.config, "backtest_min_short_primary_bars", 50) or 50), 1)
        required_rows = short_min if requested_days <= 3 else configured_min
        if row_count < required_rows:
            actual_start = str(frame.index.min()) if len(frame.index) else "-"
            actual_end = str(frame.index.max()) if len(frame.index) else "-"
            raise ValueError(
                f"Backtest data check failed for {symbol} {timeframe}: only {row_count} primary bars loaded, "
                f"minimum required is {required_rows}. Requested period: {start_date or '-'}..{end_date or '-'}; "
                f"actual data: {actual_start}..{actual_end}. "
                "This usually means MT5 did not download history for the selected period or the symbol name is wrong."
            )

        if start is None or end is None:
            return
        try:
            index = pd.to_datetime(frame.index, utc=True)
        except Exception:
            return
        if len(index) == 0:
            return
        requested_start = pd.Timestamp(datetime.combine(start, datetime.min.time()), tz="UTC")
        requested_end = pd.Timestamp(datetime.combine(end, datetime.max.time()), tz="UTC")
        actual_start = index.min()
        actual_end = index.max()
        if actual_end < requested_start or actual_start > requested_end:
            raise ValueError(
                f"Backtest data check failed for {symbol} {timeframe}: loaded data does not overlap requested period. "
                f"Requested: {requested_start.date()}..{requested_end.date()}, "
                f"loaded: {actual_start.date()}..{actual_end.date()}. "
                "Select the correct Market Watch symbol and download/scroll MT5 history for that date range."
            )


    def _history_unavailable_message(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str | None,
        end_date: str | None,
        bars: int | None = None,
    ) -> str:
        if start_date and end_date:
            limit_warning = ""
            try:
                limit_warning = self.mt5_tester._history_limit_warning(
                    timeframe,
                    pd.Timestamp(start_date),
                    pd.Timestamp(end_date),
                )
            except Exception:
                limit_warning = ""
            date_text = f"{start_date} .. {end_date}"
            base = (
                f"MT5 не повернув історію для {symbol} {timeframe} за період {date_text}. "
                "Бот вже пробував автоматично підтягнути історію через MT5 Request script."
            )
            if limit_warning:
                return (
                    f"{base}\n\nЙмовірна причина: {limit_warning}\n\n"
                    "Після зміни Max bars перезапусти MT5 і програму, потім повтори бектест."
                )
            return (
                f"{base}\n\n"
                "Що зробити: у MT5 відкрий Market Watch, переконайся що вибрано правильний символ, "
                "далі Symbols -> Bars -> Request для цього символу/таймфрейму, або обери пізніший період."
            )
        return (
            f"MT5 не повернув останні {bars or '-'} барів для {symbol} {timeframe}. "
            "Перевір, що символ є у Market Watch, відкрий графік цього символу в MT5 і онови історію."
        )


    def _warm_up_python_backtest_history(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str | None,
        end_date: str | None,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        if not start_date or not end_date:
            return {}
        try:
            account_currency = self.mt5_tester._resolve_account_currency()
            self._emit_progress(progress_callback, "backtest", 12, f"Requesting MT5 history for {symbol}")
            warmup = self.mt5_tester._warm_up_mt5_history(
                symbol=symbol,
                timeframe=timeframe,
                from_date=pd.Timestamp(start_date),
                to_date=pd.Timestamp(end_date),
                account_currency=account_currency,
                progress_callback=None,
            )
            self.connector.connected = False
            self.connector.ensure_connection()
            return warmup
        except Exception as exc:
            self.logger.warning("Python backtest MT5 history warm-up failed for %s %s: %s", symbol, timeframe, exc)
            try:
                self.connector.connected = False
                self.connector.ensure_connection()
            except Exception:
                pass
            return {}


    def _load_backtest_dataset(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
        history_warmup: dict[str, object] | None = None,
    ) -> object:
        start, end = self._validate_backtest_period(start_date, end_date)
        if start and end:
            try:
                warmup_frame = self.mt5_tester._load_history_export_frame(history_warmup, symbol, timeframe, start, end)
                if warmup_frame is not None and not warmup_frame.empty:
                    return warmup_frame
                return self.data_manager.fetch_ohlcv_range(symbol, timeframe, start_date=start, end_date=end)
            except Exception as exc:
                if self._is_mt5_history_fetch_error(exc):
                    self._recover_mt5_history_session(symbol, timeframe, exc)
                    try:
                        warmup_frame = self.mt5_tester._load_history_export_frame(history_warmup, symbol, timeframe, start, end)
                        if warmup_frame is not None and not warmup_frame.empty:
                            return warmup_frame
                        return self.data_manager.fetch_ohlcv_range(symbol, timeframe, start_date=start, end_date=end)
                    except ValueError as retry_exc:
                        if "Received empty OHLCV dataset" in str(retry_exc):
                            raise ValueError(
                                self._history_unavailable_message(
                                    symbol=symbol,
                                    timeframe=timeframe,
                                    start_date=start,
                                    end_date=end,
                                )
                            ) from retry_exc
                        raise
                if not isinstance(exc, ValueError):
                    raise
                if "Received empty OHLCV dataset" not in str(exc):
                    raise
                raise ValueError(
                    self._history_unavailable_message(
                        symbol=symbol,
                        timeframe=timeframe,
                        start_date=start,
                        end_date=end,
                    )
                ) from exc
        try:
            return self.data_manager.fetch_ohlcv(symbol, timeframe, bars=bars, force_refresh=True)
        except ValueError as exc:
            if "Received empty OHLCV dataset" in str(exc):
                raise ValueError(
                    self._history_unavailable_message(
                        symbol=symbol,
                        timeframe=timeframe,
                        start_date=None,
                        end_date=None,
                        bars=bars,
                    )
                ) from exc
            raise


    def _load_backtest_execution_dataset(
        self,
        symbol: str,
        primary_timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
    ) -> pd.DataFrame | None:
        mode = str(getattr(self.config, "backtest_execution_mode", "m1_replay") or "m1_replay").strip().lower()
        if mode in {"primary", "primary_tf", "off", "disabled"}:
            return None

        execution_timeframe = str(getattr(self.config, "backtest_execution_timeframe", "M1") or "M1").strip().upper()
        if mode == "tick_replay":
            if start_date and end_date:
                try:
                    ticks = self.data_manager.fetch_ticks_range(symbol, start_date, end_date, enrich_orderflow=False)
                    if isinstance(ticks, pd.DataFrame) and not ticks.empty:
                        self.logger.info(
                            "Backtest tick replay loaded | symbol=%s | signal_tf=%s | ticks=%s",
                            symbol,
                            primary_timeframe,
                            len(ticks),
                        )
                        return ticks
                except Exception as exc:
                    self.logger.warning(
                        "Tick replay unavailable | symbol=%s | signal_tf=%s | error=%s. Falling back to %s replay.",
                        symbol,
                        primary_timeframe,
                        exc,
                        execution_timeframe,
                    )
            else:
                self.logger.warning(
                    "Tick replay requested for %s %s without explicit start/end dates; falling back to %s replay.",
                    symbol,
                    primary_timeframe,
                    execution_timeframe,
                )

        strict_replay = mode in {"m1_replay", "tick_replay"} and bool(start_date and end_date)

        if execution_timeframe == primary_timeframe.upper():
            return None

        try:
            execution_bars = max(int(bars) * 20, int(bars), 5000)
            frame = self._load_backtest_dataset(
                symbol=symbol,
                timeframe=execution_timeframe,
                bars=execution_bars,
                start_date=start_date,
                end_date=end_date,
            )
            if isinstance(frame, pd.DataFrame) and not frame.empty:
                self._validate_backtest_execution_replay_dataset(
                    symbol=symbol,
                    primary_timeframe=primary_timeframe,
                    execution_timeframe=execution_timeframe,
                    frame=frame,
                    start_date=start_date,
                    end_date=end_date,
                    strict=strict_replay,
                )
                self.logger.info(
                    "Backtest execution replay loaded | symbol=%s | signal_tf=%s | execution_tf=%s | rows=%s",
                    symbol,
                    primary_timeframe,
                    execution_timeframe,
                    len(frame),
                )
                return frame
        except Exception as exc:
            if strict_replay:
                raise ValueError(
                    f"Backtest execution replay is required for {symbol} {primary_timeframe}, "
                    f"but {execution_timeframe} data is unavailable or incomplete: {exc}"
                ) from exc
            self.logger.warning(
                "Backtest execution replay unavailable | symbol=%s | signal_tf=%s | execution_tf=%s | error=%s. Falling back to primary timeframe execution.",
                symbol,
                primary_timeframe,
                execution_timeframe,
                exc,
            )
        return None


    def _validate_backtest_execution_replay_dataset(
        self,
        *,
        symbol: str,
        primary_timeframe: str,
        execution_timeframe: str,
        frame: pd.DataFrame,
        start_date: str | None,
        end_date: str | None,
        strict: bool,
    ) -> None:
        if not strict or not start_date or not end_date:
            return
        execution_minutes = self._timeframe_minutes(execution_timeframe)
        primary_minutes = self._timeframe_minutes(primary_timeframe)
        if execution_minutes <= 0 or primary_minutes <= 0 or execution_minutes >= primary_minutes:
            return
        try:
            start = pd.Timestamp(start_date)
            end = pd.Timestamp(end_date)
        except Exception:
            return
        span_minutes = max(float((end - start).total_seconds()) / 60.0, 0.0)
        expected_full = max(int(span_minutes / execution_minutes), 1)
        # FX/CFD sessions do not trade every calendar minute, so use a conservative
        # coverage floor. The important case is catching a month that loaded only a
        # day of M1 bars and would otherwise be replayed as if it were complete.
        minimum_rows = max(int(expected_full * 0.45), int((span_minutes / primary_minutes) * 0.8), 1000)
        actual_rows = int(len(frame))
        if actual_rows < minimum_rows:
            raise ValueError(
                f"Execution replay history is too short for {symbol}: "
                f"{execution_timeframe} rows={actual_rows}, required>={minimum_rows}, "
                f"period={start_date}..{end_date}. Refusing primary-timeframe fallback."
            )


    def _load_multi_timeframe_datasets(
        self,
        symbol: str,
        primary_timeframe: str,
        bars: int,
        start_date: str | None,
        end_date: str | None,
        primary_dataset: pd.DataFrame | None = None,
    ) -> dict[str, pd.DataFrame]:
        if not (
            self.config.layer_toggles.enable_sequence_models
            and self.config.sequence_backend == "multi_arch_stack"
        ):
            return {
                primary_timeframe.upper(): primary_dataset
                if primary_dataset is not None
                else self._load_backtest_dataset(symbol, primary_timeframe, bars, start_date, end_date)
            }
        timeframes = {primary_timeframe.upper()}
        for timeframe in self.config.sequence_timeframes:
            timeframes.add(str(timeframe).upper())
        datasets: dict[str, pd.DataFrame] = {}
        start, end = self._validate_backtest_period(start_date, end_date)
        for timeframe in timeframes:
            try:
                if primary_dataset is not None and timeframe == primary_timeframe.upper():
                    datasets[timeframe] = primary_dataset
                    continue
                if start and end:
                    context_start = self._context_warmup_start_date(start, timeframe)
                    context_frame = self.data_manager.fetch_ohlcv_range(
                        symbol,
                        timeframe,
                        start_date=context_start or start,
                        end_date=end,
                    )
                    minimum_rows = self._minimum_sequence_context_rows()
                    if (
                        timeframe != primary_timeframe.upper()
                        and len(context_frame) < minimum_rows
                        and context_start
                        and context_start != start
                    ):
                        self.logger.warning(
                            "Backtest context for %s %s is too short for sequence inference "
                            "(rows=%s, required>=%s); refetching warmup without cache.",
                            symbol,
                            timeframe,
                            len(context_frame),
                            minimum_rows,
                        )
                        context_frame = self.data_manager.fetch_ohlcv_range(
                            symbol,
                            timeframe,
                            start_date=context_start,
                            end_date=end,
                            use_cache=False,
                        )
                    datasets[timeframe] = context_frame
                else:
                    datasets[timeframe] = self.data_manager.fetch_ohlcv(symbol, timeframe, bars=bars, force_refresh=True)
            except Exception as exc:
                self.logger.warning("Skipping timeframe %s for %s: %s", timeframe, symbol, exc)
        return datasets

