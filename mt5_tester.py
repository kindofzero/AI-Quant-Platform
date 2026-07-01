from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from config import save_password_file
from data_manager import TIMEFRAME_MAP
from mt5_connector import MT5Connector
from performance_metrics import calculate_annualized_sharpe, calculate_risk_ratios, evaluate_backtest_quality
from risk_manager import RiskManager

REGIME_CODE_MAP = {
    "neutral": 0,
    "trend": 1,
    "mean_reversion": -1,
    "high_volatility": 2,
}


TESTER_PERIOD_MAP = {
    "M1": "M1",
    "M2": "M2",
    "M3": "M3",
    "M4": "M4",
    "M5": "M5",
    "M6": "M6",
    "M10": "M10",
    "M12": "M12",
    "M15": "M15",
    "M20": "M20",
    "M30": "M30",
    "H1": "H1",
    "H2": "H2",
    "H3": "H3",
    "H4": "H4",
    "H6": "H6",
    "H8": "H8",
    "H12": "H12",
    "D1": "Daily",
    "W1": "Weekly",
    "MN1": "Monthly",
}

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MAX_SAFE_MT5_INI_BYTES = 2 * 1024 * 1024

TIMEFRAME_SECONDS = {
    "M1": 60,
    "M2": 120,
    "M3": 180,
    "M4": 240,
    "M5": 300,
    "M6": 360,
    "M10": 600,
    "M12": 720,
    "M15": 900,
    "M20": 1200,
    "M30": 1800,
    "H1": 3600,
    "H2": 7200,
    "H3": 10800,
    "H4": 14400,
    "H6": 21600,
    "H8": 28800,
    "H12": 43200,
    "D1": 86400,
    "W1": 604800,
}


@dataclass(slots=True)
class MT5TesterLaunchResult:
    symbol: str
    timeframe: str
    terminal_path: str
    signal_file: str
    set_file: str
    ini_file: str
    report_file: str
    compile_log: str
    process_id: int
    signal_summary_path: str
    signal_summary: dict[str, object]
    tester_stats: dict[str, object]


class MT5StrategyTesterBridge:
    _REPORT_LABEL_ALIASES: dict[str, tuple[str, ...]] = {
        "initial_deposit": ("Начальный депозит", "Initial Deposit"),
        "currency": ("Валюта", "Currency"),
        "history_quality": ("Качество истории", "History Quality"),
        "bars": ("Бары", "Bars"),
        "ticks": ("Тики", "Ticks"),
        "symbols": ("Символы", "Symbols"),
        "period": ("Период", "Period"),
        "net_pnl": ("Чистая прибыль", "Total Net Profit"),
        "gross_profit": ("Общая прибыль", "Gross Profit"),
        "gross_loss": ("Общий убыток", "Gross Loss"),
        "profit_factor": ("Прибыльность", "Profit Factor"),
        "sharpe_ratio": ("Коэффициент Шарпа", "Sharpe Ratio"),
        "expected_payoff": ("Матожидание выигрыша", "Expected Payoff"),
        "balance_drawdown_max": ("Максимальная просадка по балансу", "Balance Drawdown Maximal"),
        "balance_drawdown_relative": ("Относительная просадка по балансу", "Balance Drawdown Relative"),
        "trades": ("Всего трейдов", "Total Trades"),
        "short_trades": ("Короткие трейды (% выигравших)", "Short Trades (won %)"),
        "long_trades": ("Длинные трейды (% выигравших)", "Long Trades (won %)"),
        "profit_trades": ("Прибыльные трейды (% от всех)", "Profit Trades (% of total)"),
        "loss_trades": ("Убыточные трейды (% от всех)", "Loss Trades (% of total)"),
    }

    def __init__(
        self,
        project_root: Path,
        terminal_path: str,
        tester_terminal_path: str | None,
        connector: MT5Connector,
        data_manager: object,
        risk_manager: RiskManager,
        layer_toggles: object | None,
        signal_stack_factory: object,
        magic_number: int,
        initial_deposit: float = 10000.0,
        leverage: str = "1:100",
        tester_model: int = 4,
        execution_delay_ms: int = 150,
        currency: str = "EUR",
        context_timeframes: list[str] | tuple[str, ...] | None = None,
        close_on_flat_signal: bool = True,
    ) -> None:
        self.project_root = project_root
        self.terminal_path = Path(terminal_path)
        self.terminal_root = self.terminal_path.parent
        self.tester_terminal_path = (
            Path(tester_terminal_path) if tester_terminal_path else self._default_tester_terminal_path()
        )
        self.tester_root = self.tester_terminal_path.parent
        self.connector = connector
        self.data_manager = data_manager
        self.risk_manager = risk_manager
        self.layer_toggles = layer_toggles
        self.signal_stack_factory = signal_stack_factory
        self.magic_number = magic_number
        self.initial_deposit = initial_deposit
        self.leverage = leverage
        self.tester_model = tester_model
        self.execution_delay_ms = execution_delay_ms
        self.currency = currency
        self.context_timeframes = self._normalize_context_timeframes(context_timeframes)
        self.close_on_flat_signal = bool(close_on_flat_signal)
        self.expert_name = "CatBoostSignalReplayEA"
        self.expert_source = self.project_root / "mql5" / f"{self.expert_name}.mq5"
        self.history_script_name = "HistoryWarmupByRequest"
        self.history_script_source = self.project_root / "mql5" / f"{self.history_script_name}.mq5"

    def _resolve_account_currency(self) -> str:
        try:
            account = self.connector.account_info()
            currency = str(getattr(account, "currency", "") or "").strip().upper()
            if currency:
                return currency
        except Exception:
            pass
        configured = str(self.currency or "").strip().upper()
        if configured and configured != "AUTO":
            return configured
        return "USD"

    def _symbol_lookup_candidates(self, raw_symbol: str) -> list[str]:
        candidates: list[str] = []

        def add(value: str) -> None:
            cleaned = str(value or "").strip().upper()
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)

        add(raw_symbol)
        if hasattr(self.connector, "_symbol_alias_candidates"):
            try:
                for candidate in self.connector._symbol_alias_candidates(raw_symbol):  # noqa: SLF001 - broker suffix reuse.
                    add(candidate)
            except Exception:
                pass
        if "." not in str(raw_symbol):
            add(f"{raw_symbol}.r")
        return candidates

    def _infer_symbol_currencies(self, symbol_name: str) -> tuple[str, str]:
        cleaned = re.sub(r"[^A-Za-z]", "", str(symbol_name or "")).upper()
        known = {
            "USD",
            "EUR",
            "GBP",
            "JPY",
            "CHF",
            "CAD",
            "AUD",
            "NZD",
            "XAU",
            "XAG",
            "XPT",
            "XPD",
            "BTC",
            "ETH",
            "LTC",
            "XRP",
        }
        for base_length in (3, 4):
            base = cleaned[:base_length]
            quote = cleaned[base_length : base_length + 3]
            if base in known and quote in known:
                return base, quote
        return "", ""

    def _symbol_currency_parts(self, symbol: str) -> tuple[str, str, str]:
        try:
            info = self.connector.symbol_info(symbol)
        except Exception:
            info = None
        resolved_symbol = str(getattr(info, "name", symbol) or symbol).strip().upper()
        base = str(getattr(info, "currency_base", "") or "").strip().upper()
        profit = str(getattr(info, "currency_profit", "") or "").strip().upper()
        inferred_base, inferred_profit = self._infer_symbol_currencies(resolved_symbol)
        if inferred_base and inferred_profit and (not base or not profit or base == profit):
            base, profit = inferred_base, inferred_profit
        return resolved_symbol, base, profit

    def _conversion_history_symbols(self, symbol: str, account_currency: str) -> list[str]:
        symbols: list[str] = []

        def add(value: str) -> None:
            cleaned = str(value or "").strip().upper()
            if cleaned and cleaned not in symbols:
                symbols.append(cleaned)

        resolved_symbol, base, profit = self._symbol_currency_parts(symbol)
        account_currency = str(account_currency or "").strip().upper()

        add(resolved_symbol)
        if not account_currency:
            return symbols

        currency_pairs: list[tuple[str, str]] = []
        for left, right in (
            (base, account_currency),
            (account_currency, base),
            (profit, account_currency),
            (account_currency, profit),
        ):
            if left and right and left != right:
                currency_pairs.append((left, right))

        for left, right in currency_pairs:
            for candidate in self._symbol_lookup_candidates(f"{left}{right}"):
                add(candidate)
        return symbols

    def _critical_history_symbol_names(self, symbol: str, account_currency: str) -> set[str]:
        critical: set[str] = set()
        resolved_symbol, base, _profit = self._symbol_currency_parts(symbol)
        if resolved_symbol:
            critical.add(resolved_symbol)
        account_currency = str(account_currency or "").strip().upper()
        if base and account_currency and base != account_currency:
            for candidate in self._symbol_lookup_candidates(f"{base}{account_currency}"):
                try:
                    selected = self.connector.ensure_symbol(candidate)
                    critical.add(str(getattr(selected, "name", candidate) or candidate).strip().upper())
                    break
                except Exception:
                    continue
        return critical

    def _fetch_history_probe(
        self, symbol: str, timeframe_key: str, from_date: pd.Timestamp, to_date: pd.Timestamp
    ) -> int:
        mt5_timeframe = TIMEFRAME_MAP[timeframe_key][0]
        start = from_date.to_pydatetime()
        end = (to_date + pd.Timedelta(days=1)).to_pydatetime()
        rates = self.connector.copy_rates_range(symbol, mt5_timeframe, start, end)
        try:
            frame = pd.DataFrame(rates)
            if frame.empty or "time" not in frame.columns:
                return 0
            times = pd.to_datetime(frame["time"], unit="s", utc=True)
            start_ts = (
                pd.Timestamp(from_date).tz_localize("UTC")
                if pd.Timestamp(from_date).tzinfo is None
                else pd.Timestamp(from_date).tz_convert("UTC")
            )
            end_ts = (
                pd.Timestamp(to_date + pd.Timedelta(days=1)).tz_localize("UTC")
                if pd.Timestamp(to_date).tzinfo is None
                else pd.Timestamp(to_date + pd.Timedelta(days=1)).tz_convert("UTC")
            )
            return int(((times >= start_ts) & (times <= end_ts)).sum())
        except Exception:
            return 0

    def _estimate_required_bars(self, timeframe_key: str, from_date: pd.Timestamp, to_date: pd.Timestamp) -> int:
        seconds = TIMEFRAME_SECONDS.get(timeframe_key.upper())
        if not seconds:
            return 0
        start = pd.Timestamp(from_date)
        end = pd.Timestamp(to_date) + pd.Timedelta(days=1)
        total_seconds = max(0.0, (end - start).total_seconds())
        return int(total_seconds // seconds) + 2

    def _terminal_max_bars(self) -> int:
        try:
            terminal_info = self.connector.terminal_info()
            return int(getattr(terminal_info, "maxbars", 0) or 0)
        except Exception:
            return 0

    def _history_limit_warning(self, timeframe_key: str, from_date: pd.Timestamp, to_date: pd.Timestamp) -> str:
        required = self._estimate_required_bars(timeframe_key, from_date, to_date)
        max_bars = self._terminal_max_bars()
        if required <= 0 or max_bars <= 0 or required <= max_bars:
            return ""
        return (
            f"MT5 Max bars in chart={max_bars:,}, requested {timeframe_key.upper()} period needs about "
            f"{required:,} bars. Increase it in MT5: Tools/Service -> Options -> Charts -> Max bars in chart, "
            "restart MT5, then rerun the backtest."
        )

    def _history_request_id(self, symbol: str, timeframe: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9_]+", "_", f"{symbol}_{timeframe}")
        return f"{safe}_{time.strftime('%Y%m%dT%H%M%S')}"

    def _write_history_script_request(
        self,
        request_id: str,
        symbols: list[str],
        timeframes: list[str],
        from_date: pd.Timestamp,
        to_date: pd.Timestamp,
    ) -> Path:
        common_dir = self._common_files_dir()
        request_file = common_dir / "history_warmup_request.csv"
        start_text = pd.Timestamp(from_date).strftime("%Y.%m.%d 00:00")
        end_text = (pd.Timestamp(to_date) + pd.Timedelta(days=1)).strftime("%Y.%m.%d 00:00")
        lines = ["request_id,symbol,timeframe,start,end"]
        for symbol in symbols:
            for timeframe in timeframes:
                lines.append(f"{request_id},{symbol},{timeframe},{start_text},{end_text}")
        request_file.write_text("\n".join(lines) + "\n", encoding="cp1251")
        return request_file

    def _read_history_script_result(self, request_id: str) -> list[dict[str, object]]:
        result_file = self._common_files_dir() / f"history_warmup_result_{request_id}.csv"
        if not result_file.exists() or result_file.stat().st_size <= 0:
            return []
        try:
            frame = pd.read_csv(result_file)
        except Exception:
            return []
        rows: list[dict[str, object]] = []
        for item in frame.to_dict(orient="records"):
            rows.append({str(key): value for key, value in item.items()})
        return rows

    def _run_history_warmup_script(
        self,
        request_id: str,
        symbols: list[str],
        timeframes: list[str],
        from_date: pd.Timestamp,
        to_date: pd.Timestamp,
        progress_callback: object | None = None,
        timeout_seconds: int = 150,
    ) -> list[dict[str, object]]:
        if not symbols or not timeframes:
            return []
        self.deploy_and_compile_history_script()
        self._write_history_script_request(request_id, symbols, timeframes, from_date, to_date)
        result_file = self._common_files_dir() / f"history_warmup_result_{request_id}.csv"
        if result_file.exists():
            try:
                result_file.unlink()
            except Exception:
                pass
        credentials = self._current_credentials()
        login = int(getattr(credentials, "login", 0) or 0)
        config_file = self.tester_root / "Config" / f"history_warmup_{request_id}.ini"
        first_symbol = symbols[0]
        first_timeframe = timeframes[0]
        payload = "\n".join(
            [
                "[Common]",
                f"Login={login}",
                f"Server={str(getattr(credentials, 'server', '') or '').strip()}",
                f"Password={str(getattr(credentials, 'password', '') or '').strip()}",
                "[StartUp]",
                f"Script={self.history_script_name}",
                f"Symbol={first_symbol}",
                f"Period={first_timeframe}",
                "ShutdownTerminal=0",
            ]
        )
        self._write_mt5_unicode_file(config_file, payload + "\n")
        self._emit_progress(progress_callback, 54, "Running MT5 history Request script")
        self._terminate_existing_tester()
        process = subprocess.Popen(
            [
                str(self.tester_terminal_path),
                "/portable",
                f"/login:{login}",
                f"/config:{config_file}",
            ],
            creationflags=NO_WINDOW,
        )
        deadline = time.time() + max(timeout_seconds, 20)
        expected_rows = len(symbols) * len(timeframes)
        while time.time() < deadline:
            rows = self._read_history_script_result(request_id)
            if len(rows) >= expected_rows:
                return rows
            if process.poll() is not None and rows:
                return rows
            time.sleep(1.0)
        return self._read_history_script_result(request_id)

    def _load_history_export_frame(
        self,
        history_warmup: dict[str, object] | None,
        symbol: str,
        timeframe: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame | None:
        if not history_warmup:
            return None
        common_dir = self._common_files_dir()
        symbol_key = symbol.strip().upper()
        timeframe_key = timeframe.strip().upper()
        for row in list(history_warmup.get("script_report", []) or []):
            row_symbol = str(row.get("symbol", "") or "").strip().upper()
            row_tf = str(row.get("timeframe", "") or "").strip().upper()
            export_name = str(row.get("export_file", "") or "").strip()
            if row_symbol != symbol_key or row_tf != timeframe_key or not export_name:
                continue
            export_path = common_dir / export_name
            if not export_path.exists():
                continue
            frame = pd.read_csv(export_path)
            if frame.empty or "time" not in frame.columns:
                continue
            frame["time"] = pd.to_datetime(frame["time"], format="%Y.%m.%d %H:%M", utc=True, errors="coerce")
            frame = frame.dropna(subset=["time"]).rename(columns={"tick_volume": "volume"})
            frame = frame.set_index("time").sort_index()
            start_ts = pd.Timestamp(start_date, tz="UTC")
            end_ts = pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
            frame = frame[(frame.index >= start_ts) & (frame.index <= end_ts)]
            if not frame.empty:
                return frame
        return None

    def _warm_up_mt5_history(
        self,
        symbol: str,
        timeframe: str,
        from_date: pd.Timestamp,
        to_date: pd.Timestamp,
        account_currency: str,
        progress_callback: object | None = None,
    ) -> dict[str, object]:
        """Ask MT5 to download tester and conversion-symbol history before /config launch."""
        self.connector.ensure_connection()
        target_symbols = self._conversion_history_symbols(symbol, account_currency)
        try:
            tester_model = int(self.tester_model)
        except (TypeError, ValueError):
            tester_model = 4
        requires_m1_history = tester_model != 4
        timeframes = (["M1"] if requires_m1_history else []) + [timeframe.upper()]
        if timeframe.upper() != "M1":
            timeframes.append("D1")
        unique_timeframes: list[str] = []
        for tf in timeframes:
            if tf in TIMEFRAME_MAP and tf not in unique_timeframes:
                unique_timeframes.append(tf)

        report: list[dict[str, object]] = []
        missing: list[str] = []
        critical_symbols = self._critical_history_symbol_names(symbol, account_currency)
        blockers: list[str] = []
        resolved_symbols: list[str] = []
        limit_warning = self._history_limit_warning(timeframe, from_date, to_date)
        for candidate in target_symbols:
            selected_symbol = ""
            for lookup in self._symbol_lookup_candidates(candidate):
                try:
                    info = self.connector.ensure_symbol(lookup)
                    selected_symbol = str(getattr(info, "name", lookup) or lookup)
                    break
                except Exception:
                    continue
            if not selected_symbol:
                report.append({"symbol": candidate, "status": "not_found", "rows": 0})
                missing.append(f"{candidate}: symbol not found")
                continue
            if selected_symbol not in resolved_symbols:
                resolved_symbols.append(selected_symbol)

            symbol_rows = 0
            symbol_errors: list[str] = []
            for tf in unique_timeframes:
                try:
                    rows = self._fetch_history_probe(selected_symbol, tf, from_date, to_date)
                    symbol_rows += rows
                    report.append(
                        {"symbol": selected_symbol, "timeframe": tf, "status": "ok" if rows else "empty", "rows": rows}
                    )
                    if rows <= 0:
                        symbol_errors.append(f"{tf}=0 rows")
                except Exception as exc:
                    symbol_errors.append(f"{tf}: {exc}")
                    report.append(
                        {"symbol": selected_symbol, "timeframe": tf, "status": "error", "rows": 0, "error": str(exc)}
                    )
            if symbol_errors:
                missing.append(f"{selected_symbol}: {', '.join(symbol_errors)}")
                if selected_symbol.strip().upper() in critical_symbols:
                    detail = f"{selected_symbol}: {', '.join(symbol_errors)}"
                    if limit_warning:
                        detail = f"{detail}. {limit_warning}"
                    blockers.append(detail)

        request_id = self._history_request_id(symbol, timeframe)
        script_report: list[dict[str, object]] = []
        try:
            script_report = self._run_history_warmup_script(
                request_id=request_id,
                symbols=resolved_symbols,
                timeframes=unique_timeframes,
                from_date=from_date,
                to_date=to_date,
                progress_callback=progress_callback,
            )
        except Exception as exc:
            script_report = [{"status": "script_error", "detail": str(exc), "rows": 0}]

        script_ok_pairs = {
            (
                str(row.get("symbol", "") or "").strip().upper(),
                str(row.get("timeframe", "") or "").strip().upper(),
            )
            for row in script_report
            if str(row.get("status", "") or "").strip().lower() == "ok" and int(float(row.get("rows", 0) or 0)) > 0
        }
        if script_ok_pairs:
            retained_blockers: list[str] = []
            for item in blockers:
                item_text = str(item)
                item_symbol = item_text.split(":", 1)[0].strip().upper()
                missing_tfs = {
                    tf
                    for tf in unique_timeframes
                    if f"{tf}=0 ROWS" in item_text.upper() or f"{tf}:" in item_text.upper()
                }
                if missing_tfs and all((item_symbol, tf) in script_ok_pairs for tf in missing_tfs):
                    continue
                retained_blockers.append(item)
            blockers = retained_blockers

        status = "blocked" if blockers else ("ok" if not missing else "warning")
        details = (
            "; ".join((blockers or missing)[:4]) if (blockers or missing) else f"{len(target_symbols)} symbols warmed"
        )
        self._emit_progress(progress_callback, 78, f"MT5 history warm-up {status}: {details}")
        return {
            "status": status,
            "request_id": request_id,
            "account_currency": account_currency,
            "terminal_max_bars": self._terminal_max_bars(),
            "required_bars": self._estimate_required_bars(timeframe, from_date, to_date),
            "limit_warning": limit_warning,
            "symbols": target_symbols,
            "resolved_symbols": resolved_symbols,
            "critical_symbols": sorted(critical_symbols),
            "report": report,
            "script_report": script_report,
            "missing": missing,
            "blockers": blockers,
        }

    def refresh_runtime_settings(
        self,
        terminal_path: str,
        tester_terminal_path: str | None = None,
        context_timeframes: list[str] | tuple[str, ...] | None = None,
    ) -> None:
        self.terminal_path = Path(terminal_path)
        self.terminal_root = self.terminal_path.parent
        self.tester_terminal_path = (
            Path(tester_terminal_path) if tester_terminal_path else self._default_tester_terminal_path()
        )
        self.tester_root = self.tester_terminal_path.parent
        if context_timeframes is not None:
            self.context_timeframes = self._normalize_context_timeframes(context_timeframes)

    def _normalize_context_timeframes(self, values: list[str] | tuple[str, ...] | None) -> list[str]:
        selected: list[str] = []
        for value in values or []:
            timeframe = str(value or "").strip().upper()
            if timeframe in TIMEFRAME_MAP and timeframe not in selected:
                selected.append(timeframe)
        return selected

    def _context_timeframes_for_export(self, primary_timeframe: str) -> list[str]:
        selected = [primary_timeframe.strip().upper()]
        for timeframe in self.context_timeframes:
            if timeframe not in selected:
                selected.append(timeframe)
        return selected

    def _context_warmup_start_date(
        self, start_date: str | None, timeframe: str, signal_engine: object | None = None
    ) -> str | None:
        if not start_date:
            return start_date
        seconds = TIMEFRAME_SECONDS.get(str(timeframe or "").strip().upper(), 0)
        if seconds <= 0:
            return start_date
        try:
            start = pd.Timestamp(start_date)
        except Exception:
            return start_date
        config = getattr(signal_engine, "config", None)
        sequence_length = int(getattr(config, "sequence_length", 0) or 0)
        required_bars = max(sequence_length + 128, 512)
        warmup = pd.Timedelta(seconds=seconds * required_bars)
        return (start - warmup).strftime("%Y-%m-%d")

    def _minimum_sequence_context_rows(self, signal_engine: object | None = None) -> int:
        config = getattr(signal_engine, "config", None)
        sequence_length = int(getattr(config, "sequence_length", 0) or 0)
        return max(sequence_length + 8, 64)

    def _emit_progress(self, callback: object | None, percent: float, message: str, mode: str = "mt5_backtest") -> None:
        if callback is None:
            return
        callback(
            {
                "type": "progress",
                "mode": mode,
                "percent": max(0.0, min(float(percent), 100.0)),
                "message": message,
                "indeterminate": False,
            }
        )

    def _default_tester_terminal_path(self) -> Path:
        return self.terminal_path

    def _portable_data_root(self) -> Path:
        self.tester_root.mkdir(parents=True, exist_ok=True)
        return self.tester_root

    def _ensure_tester_instance(self) -> None:
        tester_ready = (
            self.tester_terminal_path.exists()
            and (self.tester_root / "MetaEditor64.exe").exists()
            and (self.tester_root / "Config" / "common.ini").exists()
            and (self.tester_root / "MQL5" / "Include" / "Trade" / "Trade.mqh").exists()
        )
        if not tester_ready:
            self.tester_root.mkdir(parents=True, exist_ok=True)
            for file_name in (
                "terminal64.exe",
                "MetaEditor64.exe",
                "metatester64.exe",
                "Terminal.ico",
                "uninstall.exe",
            ):
                source = self.terminal_root / file_name
                if source.exists():
                    shutil.copy2(source, self.tester_root / file_name)

            for directory_name in ("Config", "MQL5", "Profiles", "Sounds"):
                source_dir = self.terminal_root / directory_name
                if source_dir.exists():
                    ignore = shutil.ignore_patterns("common.ini") if directory_name == "Config" else None
                    shutil.copytree(source_dir, self.tester_root / directory_name, dirs_exist_ok=True, ignore=ignore)

        self._sync_tester_credentials()

    def _current_credentials(self):
        credentials = self.connector.credentials
        login = int(getattr(credentials, "login", 0) or 0)
        password = str(getattr(credentials, "password", "") or "").strip()
        server = str(getattr(credentials, "server", "") or "").strip()
        if login <= 0 or not password or not server:
            raise RuntimeError(
                "MT5 tester credentials are empty. Fill login, password and server in MT5 Connection before running MT5 Backtest."
            )
        return credentials

    def _read_text_with_detected_encoding(self, path: Path) -> tuple[str, str]:
        try:
            if path.stat().st_size > MAX_SAFE_MT5_INI_BYTES:
                raise RuntimeError(f"Refusing to read oversized MT5 ini file: {path}")
        except OSError:
            pass
        raw = path.read_bytes()
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            return raw.decode("utf-16", errors="ignore"), "utf-16"
        if raw.startswith(b"\xef\xbb\xbf"):
            return raw.decode("utf-8-sig", errors="ignore"), "utf-8-sig"

        sample = raw[:4096]
        if sample:
            even_nuls = sample[0::2].count(0)
            odd_nuls = sample[1::2].count(0)
            if odd_nuls > max(4, len(sample[1::2]) * 0.20) or even_nuls > max(4, len(sample[0::2]) * 0.20):
                encoding = "utf-16-le" if odd_nuls >= even_nuls else "utf-16-be"
                return raw.decode(encoding, errors="ignore"), encoding

        for encoding in ("utf-8", "cp1251", "latin-1"):
            try:
                return raw.decode(encoding), encoding
            except Exception:
                continue
        return raw.decode("utf-8", errors="ignore"), "utf-8"

    @staticmethod
    def _write_mt5_unicode_file(path: Path, text: str) -> None:
        """MT5 /config and tester parameter files expect UTF-16 with BOM."""
        path.parent.mkdir(parents=True, exist_ok=True)
        normalized = str(text).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
        path.write_text(normalized, encoding="utf-16")

    def _upsert_ini_key(self, text: str, section: str, key: str, value: str) -> str:
        pattern = re.compile(rf"(?ms)(^\[{re.escape(section)}\]\r?\n)(.*?)(?=^\[|\Z)")
        match = pattern.search(text)
        if match:
            block = match.group(2)
            key_pattern = re.compile(rf"(?mi)^({re.escape(key)}=).*$")
            if key_pattern.search(block):
                block = key_pattern.sub(lambda item: f"{item.group(1)}{value}", block)
            else:
                if block and not block.endswith(("\n", "\r")):
                    block += "\n"
                block += f"{key}={value}\n"
            return text[: match.start(2)] + block + text[match.end(2) :]
        suffix = "" if not text or text.endswith(("\n", "\r")) else "\n"
        return f"{text}{suffix}[{section}]\n{key}={value}\n"

    def _sync_common_ini(self, login: int, server: str, password: str) -> None:
        common_ini = self.tester_root / "Config" / "common.ini"
        common_ini.parent.mkdir(parents=True, exist_ok=True)
        if common_ini.exists() and common_ini.stat().st_size > MAX_SAFE_MT5_INI_BYTES:
            timestamp = time.strftime("%Y%m%dT%H%M%S")
            quarantine = common_ini.with_name(f"{common_ini.name}.oversized_{timestamp}.bak")
            try:
                common_ini.replace(quarantine)
            except OSError:
                common_ini.unlink(missing_ok=True)
            content = "[Common]\n"
        elif common_ini.exists():
            content, _encoding = self._read_text_with_detected_encoding(common_ini)
        else:
            content = "[Common]\n"
        updated = self._upsert_ini_key(content, "Common", "Login", str(login))
        updated = self._upsert_ini_key(updated, "Common", "Server", server)
        updated = self._upsert_ini_key(updated, "Common", "Password", password)
        self._write_mt5_unicode_file(common_ini, updated)

    def _purge_stale_account_state(self) -> None:
        for relative_path in (
            Path("Config") / "accounts.dat",
            Path("Config") / "terminal.dat",
        ):
            target = self.tester_root / relative_path
            if target.exists():
                try:
                    target.unlink()
                except Exception:
                    pass

    def _sync_runtime_account_files_from_primary(self) -> None:
        for relative_path in (Path("Config") / "servers.dat",):
            source = self.terminal_root / relative_path
            target = self.tester_root / relative_path
            if not source.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(source, target)
            except Exception:
                continue

    def _sync_tester_credentials(self) -> None:
        credentials = self._current_credentials()
        login = int(getattr(credentials, "login", 0) or 0)
        password = str(getattr(credentials, "password", "") or "").strip()
        server = str(getattr(credentials, "server", "") or "").strip()
        save_password_file(self.tester_root / "password.txt", credentials)
        self._sync_common_ini(login, server, password)
        self._purge_stale_account_state()
        self._sync_runtime_account_files_from_primary()

    def sync_runtime_credentials(self) -> None:
        self._ensure_tester_instance()

    def _expert_target(self) -> Path:
        return self._portable_data_root() / "MQL5" / "Experts" / f"{self.expert_name}.mq5"

    def _expert_binary(self) -> Path:
        return self._portable_data_root() / "MQL5" / "Experts" / f"{self.expert_name}.ex5"

    def _profile_tester_dir(self) -> Path:
        path = self._portable_data_root() / "MQL5" / "Profiles" / "Tester"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _common_files_dir(self) -> Path:
        terminal_info = self.connector.terminal_info()
        common_dir = Path(str(terminal_info.commondata_path)) / "Files"
        common_dir.mkdir(parents=True, exist_ok=True)
        return common_dir

    def deploy_and_compile_expert(self) -> Path:
        self._ensure_tester_instance()
        expert_target = self._expert_target()
        expert_binary = self._expert_binary()
        expert_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.expert_source, expert_target)

        compile_log = self.project_root / "logs" / f"{self.expert_name}_compile.log"
        command = [
            str(self.tester_root / "MetaEditor64.exe"),
            f"/compile:{expert_target}",
            f"/include:{self.tester_root / 'MQL5'}",
            f"/log:{compile_log}",
        ]
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=self.tester_root,
            creationflags=NO_WINDOW,
        )
        if not expert_binary.exists():
            message = result.stdout + "\n" + result.stderr
            if compile_log.exists():
                log_text, _ = self._read_text_with_detected_encoding(compile_log)
                message += "\n" + log_text
            raise RuntimeError(f"MT5 expert compilation failed:\n{message}")
        return compile_log

    def _history_script_target(self) -> Path:
        return self._portable_data_root() / "MQL5" / "Scripts" / f"{self.history_script_name}.mq5"

    def _history_script_binary(self) -> Path:
        return self._portable_data_root() / "MQL5" / "Scripts" / f"{self.history_script_name}.ex5"

    def deploy_and_compile_history_script(self) -> Path:
        self._ensure_tester_instance()
        script_target = self._history_script_target()
        script_binary = self._history_script_binary()
        script_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.history_script_source, script_target)

        compile_log = self.project_root / "logs" / f"{self.history_script_name}_compile.log"
        command = [
            str(self.tester_root / "MetaEditor64.exe"),
            f"/compile:{script_target}",
            f"/include:{self.tester_root / 'MQL5'}",
            f"/log:{compile_log}",
        ]
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=self.tester_root,
            creationflags=NO_WINDOW,
        )
        if not script_binary.exists():
            message = result.stdout + "\n" + result.stderr
            if compile_log.exists():
                log_text, _ = self._read_text_with_detected_encoding(compile_log)
                message += "\n" + log_text
            raise RuntimeError(f"MT5 history warm-up script compilation failed:\n{message}")
        return compile_log

    def export_signal_file(
        self, symbol: str, timeframe: str, bars: int
    ) -> tuple[str, pd.Timestamp, pd.Timestamp, str, dict[str, object]]:
        meta_model, signal_engine = self.signal_stack_factory(symbol, timeframe)
        try:
            dataset = self.data_manager.fetch_ohlcv(symbol, timeframe, bars=bars, force_refresh=True)
        except ValueError as exc:
            if "Received empty OHLCV dataset" in str(exc):
                raise ValueError(
                    f"MT5 did not return history for {symbol} {timeframe} over the last {bars} bars. "
                    "Open the symbol in MT5 once, refresh history, or choose another symbol/timeframe."
                ) from exc
            raise
        return self._export_signal_dataset(symbol, timeframe, dataset, signal_engine)

    def export_signal_file_for_period(
        self,
        symbol: str,
        timeframe: str,
        start_date: str,
        end_date: str,
        history_warmup: dict[str, object] | None = None,
    ) -> tuple[str, pd.Timestamp, pd.Timestamp, str, dict[str, object]]:
        meta_model, signal_engine = self.signal_stack_factory(symbol, timeframe)
        warmup_frame = self._load_history_export_frame(history_warmup, symbol, timeframe, start_date, end_date)
        try:
            if warmup_frame is not None and not warmup_frame.empty:
                dataset = warmup_frame
            else:
                dataset = self.data_manager.fetch_ohlcv_range(
                    symbol, timeframe, start_date=start_date, end_date=end_date
                )
        except ValueError as exc:
            if "Received empty OHLCV dataset" in str(exc):
                raise ValueError(
                    f"MT5 returned no history for {symbol} {timeframe} in period {start_date} .. {end_date}. "
                    "The bot tried the automated MT5 history Request script first, but Python still cannot read bars. "
                    "Open Symbols -> Bars -> Request once for the symbol/timeframe, or reduce the period."
                ) from exc
            raise
        if hasattr(signal_engine, "set_multi_timeframe_context"):
            timeframe_context: dict[str, pd.DataFrame] = {}
            for tf in self._context_timeframes_for_export(timeframe):
                try:
                    if tf == timeframe.strip().upper():
                        timeframe_context[tf] = dataset
                        continue
                    context_start = self._context_warmup_start_date(start_date, tf, signal_engine)
                    context_frame = self.data_manager.fetch_ohlcv_range(
                        symbol,
                        tf,
                        start_date=context_start or start_date,
                        end_date=end_date,
                    )
                    minimum_rows = self._minimum_sequence_context_rows(signal_engine)
                    if len(context_frame) < minimum_rows and context_start and context_start != start_date:
                        context_frame = self.data_manager.fetch_ohlcv_range(
                            symbol,
                            tf,
                            start_date=context_start,
                            end_date=end_date,
                            use_cache=False,
                        )
                    timeframe_context[tf] = context_frame
                except Exception:
                    continue
            signal_engine.set_multi_timeframe_context(symbol, timeframe, timeframe_context)
        return self._export_signal_dataset(symbol, timeframe, dataset, signal_engine)

    def _export_signal_dataset(
        self,
        symbol: str,
        timeframe: str,
        dataset: pd.DataFrame,
        signal_engine: object,
    ) -> tuple[str, pd.Timestamp, pd.Timestamp, str, dict[str, object]]:
        if dataset.empty:
            raise ValueError(
                f"Signal export failed because the OHLCV dataset is empty for {symbol} {timeframe}. "
                "Choose another period or load history in MT5 first."
            )
        frame = signal_engine.prepare_market_data(dataset)
        frame = signal_engine.score_frame(
            frame,
            train_meta_model=False,
            walk_forward=False,
            frozen_inference=True,
        )
        export = frame.copy()
        export["time_epoch"] = (export.index.astype("int64") // 10**9).astype("int64")
        export["regime_code"] = export["market_regime"].map(REGIME_CODE_MAP).fillna(0).astype(int)

        original_final_signal_counts = {
            str(key): int(value)
            for key, value in export["final_signal"].value_counts(dropna=False).sort_index().to_dict().items()
        }
        director_signal_counts = (
            {
                str(key): int(value)
                for key, value in export["director_signal"].value_counts(dropna=False).sort_index().to_dict().items()
            }
            if "director_signal" in export.columns
            else {}
        )
        final_signal_series = pd.to_numeric(export["final_signal"], errors="coerce").fillna(0).astype(int)
        director_signal_series = (
            pd.to_numeric(export["director_signal"], errors="coerce").fillna(0).astype(int)
            if "director_signal" in export.columns
            else pd.Series(0, index=export.index, dtype=int)
        )
        nonzero_final_signals = int((final_signal_series != 0).sum())
        nonzero_director_signals = int((director_signal_series != 0).sum())
        replay_signal_source = "final_signal"
        if nonzero_final_signals == 0 and nonzero_director_signals > 0:
            export["final_signal"] = director_signal_series
            replay_signal_source = "director_signal_fallback"
            print(
                "MT5 signal export: final_signal is empty, using director_signal for replay "
                f"({nonzero_director_signals} non-flat rows)."
            )

        common_dir = self._common_files_dir()
        signal_dir = common_dir / "CatBoostSignals"
        signal_dir.mkdir(parents=True, exist_ok=True)
        signal_file_name = f"signal_{symbol.replace('/', '_').replace('.', '_')}_{timeframe.upper()}.csv"
        signal_file = signal_dir / signal_file_name
        stack_family = str(getattr(getattr(signal_engine, "sequence_model", None), "stack_family", "") or "current")
        stack_variant = str(getattr(getattr(signal_engine, "sequence_model", None), "stack_variant", "") or "")
        signal_summary = {
            "symbol": symbol,
            "timeframe": timeframe,
            "stack_family": stack_family,
            "stack_variant": stack_variant,
            "row_count": int(len(export)),
            "period_start": str(export.index[0]),
            "period_end": str(export.index[-1]),
            "replay_signal_source": replay_signal_source,
            "original_final_signal_counts": original_final_signal_counts,
            "final_signal_counts": {
                str(key): int(value)
                for key, value in export["final_signal"].value_counts(dropna=False).sort_index().to_dict().items()
            },
            "director_signal_counts": director_signal_counts,
            "model_profile_counts": {
                str(key): int(value)
                for key, value in export["model_profile"].value_counts(dropna=False).sort_index().to_dict().items()
            }
            if "model_profile" in export.columns
            else {},
            "ai_exit_entry_filter_active_counts": {
                str(key): int(value)
                for key, value in export["ai_exit_entry_filter_active"]
                .value_counts(dropna=False)
                .sort_index()
                .to_dict()
                .items()
            }
            if "ai_exit_entry_filter_active" in export.columns
            else {},
            "ai_exit_entry_blocked_counts": {
                str(key): int(value)
                for key, value in export["ai_exit_entry_blocked"]
                .value_counts(dropna=False)
                .sort_index()
                .to_dict()
                .items()
            }
            if "ai_exit_entry_blocked" in export.columns
            else {},
            "mean_ml_probability": float(
                pd.to_numeric(export.get("ml_probability"), errors="coerce").fillna(0.0).mean()
            ),
            "mean_model_confidence": float(
                pd.to_numeric(export.get("model_confidence"), errors="coerce").fillna(0.0).mean()
            ),
            "close_on_flat_signal": bool(self.close_on_flat_signal),
        }
        summary_file = (
            signal_dir / f"signal_{symbol.replace('/', '_').replace('.', '_')}_{timeframe.upper()}_summary.json"
        )

        export.loc[
            :,
            [
                "time_epoch",
                "final_signal",
                "atr",
                "signal_strength",
                "regime_code",
                "ml_probability",
                "model_confidence",
                "ai_exit_buy_hold_probability",
                "ai_exit_sell_hold_probability",
            ],
        ].to_csv(signal_file, index=False)
        summary_file.write_text(json.dumps(signal_summary, indent=2, ensure_ascii=False), encoding="utf-8")
        return (
            f"CatBoostSignals\\{signal_file_name}",
            export.index[0],
            export.index[-1],
            str(summary_file.resolve()),
            signal_summary,
        )

    def _write_set_file(
        self, signal_file_name: str, symbol: str, timeframe: str, lot_mode: str, fixed_lot: float
    ) -> Path:
        safe_name = f"{self.expert_name}.{symbol.replace('/', '_').replace('.', '_')}.{timeframe}.set"
        set_file = self._profile_tester_dir() / safe_name
        use_fixed_lot = lot_mode.lower() == "fixed"
        ai_exit_enabled = bool(getattr(self.layer_toggles, "enable_ai_exit_layer", False)) and bool(
            getattr(self.risk_manager, "ai_exit_close_management_enabled", True)
        )
        close_on_flat = "true" if bool(self.close_on_flat_signal) else "false"
        payload = "\n".join(
            [
                f"InpSignalFile={signal_file_name}",
                f"InpRiskPerTrade={self.risk_manager.risk_per_trade}||{self.risk_manager.risk_per_trade}||0.100000||10.000000||N",
                f"InpUseFixedLot={'true' if use_fixed_lot else 'false'}||false||0||true||N",
                f"InpFixedLot={fixed_lot}||{fixed_lot}||0.010000||100.000000||N",
                f"InpATRStopMultiple={self.risk_manager.atr_stop_multiple}||{self.risk_manager.atr_stop_multiple}||0.100000||10.000000||N",
                f"InpTakeProfitMultiple={self.risk_manager.take_profit_multiple}||{self.risk_manager.take_profit_multiple}||0.100000||10.000000||N",
                f"InpMaxTradesPerDay={self.risk_manager.max_trades_per_day}||{self.risk_manager.max_trades_per_day}||0||50||N",
                f"InpMaxDrawdown={self.risk_manager.max_drawdown}||{self.risk_manager.max_drawdown}||0.000000||1.000000||N",
                f"InpProfitLockTrigger={self.risk_manager.profit_lock_trigger}||{self.risk_manager.profit_lock_trigger}||0.000000||5.000000||N",
                f"InpProfitLockGiveback={self.risk_manager.profit_lock_giveback}||{self.risk_manager.profit_lock_giveback}||0.000000||1.000000||N",
                f"InpEnableAIExit={'true' if ai_exit_enabled else 'false'}||false||0||true||N",
                f"InpAIExitCloseThreshold={self.risk_manager.ai_exit_close_threshold}||{self.risk_manager.ai_exit_close_threshold}||0.000000||1.000000||N",
                f"InpAIExitForceCloseThreshold={self.risk_manager.ai_exit_force_close_threshold}||{self.risk_manager.ai_exit_force_close_threshold}||0.000000||1.000000||N",
                f"InpAIExitMinProfitATR={self.risk_manager.ai_exit_min_profit_atr}||{self.risk_manager.ai_exit_min_profit_atr}||0.000000||10.000000||N",
                f"InpEntryConfidenceThreshold={self.risk_manager.entry_confidence_threshold}||{self.risk_manager.entry_confidence_threshold}||0.000000||1.000000||N",
                "InpSignalOnlyParityMode=false||false||0||true||N",
                f"InpMagicNumber={self.magic_number}||{self.magic_number}||1||999999999||N",
                "InpDeviationPoints=20||20||1||200||N",
                f"InpCloseOnFlat={close_on_flat}||false||0||true||N",
            ]
        )
        self._write_mt5_unicode_file(set_file, payload + "\n")
        return set_file

    def _tester_inputs_block(self, signal_file_name: str, lot_mode: str, fixed_lot: float) -> str:
        use_fixed_lot = lot_mode.lower() == "fixed"
        ai_exit_enabled = bool(getattr(self.layer_toggles, "enable_ai_exit_layer", False)) and bool(
            getattr(self.risk_manager, "ai_exit_close_management_enabled", True)
        )
        close_on_flat = "true" if bool(self.close_on_flat_signal) else "false"
        lines = [
            "[TesterInputs]",
            f"InpSignalFile={signal_file_name}",
            f"InpRiskPerTrade={self.risk_manager.risk_per_trade}||{self.risk_manager.risk_per_trade}||0.100000||10.000000||N",
            f"InpUseFixedLot={'true' if use_fixed_lot else 'false'}||false||0||true||N",
            f"InpFixedLot={fixed_lot}||{fixed_lot}||0.010000||100.000000||N",
            f"InpATRStopMultiple={self.risk_manager.atr_stop_multiple}||{self.risk_manager.atr_stop_multiple}||0.100000||10.000000||N",
            f"InpTakeProfitMultiple={self.risk_manager.take_profit_multiple}||{self.risk_manager.take_profit_multiple}||0.100000||10.000000||N",
            f"InpMaxTradesPerDay={self.risk_manager.max_trades_per_day}||{self.risk_manager.max_trades_per_day}||0||50||N",
            f"InpMaxDrawdown={self.risk_manager.max_drawdown}||{self.risk_manager.max_drawdown}||0.000000||1.000000||N",
            f"InpProfitLockTrigger={self.risk_manager.profit_lock_trigger}||{self.risk_manager.profit_lock_trigger}||0.000000||5.000000||N",
            f"InpProfitLockGiveback={self.risk_manager.profit_lock_giveback}||{self.risk_manager.profit_lock_giveback}||0.000000||1.000000||N",
            f"InpEnableAIExit={'true' if ai_exit_enabled else 'false'}||false||0||true||N",
            f"InpAIExitCloseThreshold={self.risk_manager.ai_exit_close_threshold}||{self.risk_manager.ai_exit_close_threshold}||0.000000||1.000000||N",
            f"InpAIExitForceCloseThreshold={self.risk_manager.ai_exit_force_close_threshold}||{self.risk_manager.ai_exit_force_close_threshold}||0.000000||1.000000||N",
            f"InpAIExitMinProfitATR={self.risk_manager.ai_exit_min_profit_atr}||{self.risk_manager.ai_exit_min_profit_atr}||0.000000||10.000000||N",
            f"InpEntryConfidenceThreshold={self.risk_manager.entry_confidence_threshold}||{self.risk_manager.entry_confidence_threshold}||0.000000||1.000000||N",
            "InpSignalOnlyParityMode=false||false||0||true||N",
            f"InpMagicNumber={self.magic_number}||{self.magic_number}||1||999999999||N",
            "InpDeviationPoints=20||20||1||200||N",
            f"InpCloseOnFlat={close_on_flat}||false||0||true||N",
        ]
        return "\n".join(lines)

    def _normalized_leverage(self) -> str:
        if ":" in self.leverage:
            return self.leverage.split(":", maxsplit=1)[1]
        return self.leverage

    def _write_ini_file(
        self,
        signal_file_name: str,
        symbol: str,
        timeframe: str,
        from_date: pd.Timestamp,
        to_date: pd.Timestamp,
        visual: bool,
        shutdown_terminal: bool,
        initial_deposit: float,
        lot_mode: str,
        fixed_lot: float,
        account_currency: str | None = None,
    ) -> tuple[Path, Path]:
        safe_stem = f"{self.expert_name}.{symbol.replace('/', '_').replace('.', '_')}.{timeframe}"
        ini_file = self._profile_tester_dir() / f"{safe_stem}.ini"
        report_dir = self._portable_data_root() / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        report_file = report_dir / f"{safe_stem}.htm"
        period = TESTER_PERIOD_MAP[timeframe.upper()]
        credentials = self._current_credentials()
        tester_currency = str(account_currency or self._resolve_account_currency()).strip().upper()
        payload = "\n".join(
            [
                "[Common]",
                f"Login={int(getattr(credentials, 'login', 0) or 0)}",
                f"Server={str(getattr(credentials, 'server', '') or '').strip()}",
                f"Password={str(getattr(credentials, 'password', '') or '').strip()}",
                "[Tester]",
                f"Expert={self.expert_name}.ex5",
                f"Symbol={symbol}",
                f"Period={period}",
                "Optimization=0",
                f"Model={self.tester_model}",
                f"FromDate={from_date.strftime('%Y.%m.%d')}",
                f"ToDate={to_date.strftime('%Y.%m.%d')}",
                "ForwardMode=0",
                f"Deposit={initial_deposit:.2f}",
                f"Currency={tester_currency}",
                "ProfitInPips=0",
                f"Leverage={self._normalized_leverage()}",
                f"ExecutionMode={self.execution_delay_ms}",
                "OptimizationCriterion=0",
                "UseLocal=1",
                "UseRemote=0",
                "UseCloud=0",
                f"Visual={1 if visual else 0}",
                f"Report=reports\\{safe_stem}",
                "ReplaceReport=1",
                f"ShutdownTerminal={1 if shutdown_terminal else 0}",
                self._tester_inputs_block(signal_file_name, lot_mode=lot_mode, fixed_lot=fixed_lot),
            ]
        )
        self._write_mt5_unicode_file(ini_file, payload + "\n")
        return ini_file, report_file

    def _running_tester_pids(self) -> list[int]:
        escaped_root = str(self.tester_root).replace("'", "''")
        command = (
            "$root = "
            f"'{escaped_root}'; "
            "Get-CimInstance Win32_Process | "
            "Where-Object { "
            "$_.Name -in @('terminal64.exe','metatester64.exe') -and "
            "$_.ExecutablePath -and "
            "(Split-Path -Parent $_.ExecutablePath) -eq $root "
            "} | "
            "Select-Object -ExpandProperty ProcessId"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
            creationflags=NO_WINDOW,
        )
        pids: list[int] = []
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.isdigit():
                pids.append(int(line))
        return pids

    def _terminate_existing_tester(self) -> None:
        deadline = time.time() + 60.0
        quiet_checks = 0
        while time.time() < deadline and quiet_checks < 2:
            pids = self._running_tester_pids()
            if not pids:
                quiet_checks += 1
                time.sleep(2)
                continue
            quiet_checks = 0
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"Stop-Process -Id {','.join(str(pid) for pid in pids)} -Force",
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=20,
                creationflags=NO_WINDOW,
            )
            time.sleep(3)

    def _tester_log_path(self) -> Path:
        return self.tester_root / "logs" / f"{time.strftime('%Y%m%d')}.log"

    def _recent_tester_failure_message(self) -> str:
        log_path = self._tester_log_path()
        if not log_path.exists():
            return ""
        try:
            text, _ = self._read_text_with_detected_encoding(log_path)
        except Exception:
            return ""
        recent_lines = text.splitlines()[-240:]
        patterns = (
            "no history data",
            "specified period is out of this range",
            "invalid params",
            "terminal disconnected",
            "ipc",
            "not enough money",
            "no money",
            "market closed",
            "cannot open file",
            "error",
        )
        selected = [line.strip() for line in recent_lines if any(pattern in line.lower() for pattern in patterns)]
        return " | ".join(selected[-8:])

    def _annotate_tester_stats(self, stats: dict[str, object]) -> dict[str, object]:
        bars = int(stats.get("bars") or 0)
        ticks = int(stats.get("ticks") or 0)
        trades = int(stats.get("trades") or 0)
        diagnosis = self._recent_tester_failure_message()
        if diagnosis:
            lower = diagnosis.lower()
            if bars == 0 and ticks == 0 and trades == 0:
                stats["tester_diagnosis"] = diagnosis
            elif trades == 0 and ("not enough money" in lower or "no money" in lower):
                stats["tester_diagnosis"] = diagnosis
                stats["quality_status"] = "lot_margin_rejected"
                stats["quality_severity"] = "danger"
                stats["quality_reason"] = (
                    "MT5 tester generated signals, but every trade attempt was rejected by margin/not-enough-money. "
                    "Reduce fixed lot or increase tester deposit/leverage."
                )
                stats["quality_recommendation"] = "Use auto lot or a smaller fixed lot for MT5 parity."
        return stats

    @staticmethod
    def _normalize_report_label(label: str) -> str:
        return " ".join(label.replace("\xa0", " ").replace(":", "").split()).strip().lower()

    @staticmethod
    def _parse_report_float(text: str) -> float | None:
        match = re.search(r"[-+]?\d[\d\s\xa0]*(?:[.,]\d+)?", str(text))
        if not match:
            return None
        token = match.group(0).replace(" ", "").replace("\xa0", "").replace(",", ".")
        try:
            return float(token)
        except ValueError:
            return None

    @staticmethod
    def _parse_report_int(text: str) -> int | None:
        value = MT5StrategyTesterBridge._parse_report_float(text)
        if value is None:
            return None
        try:
            return int(round(value))
        except Exception:
            return None

    @staticmethod
    def _parse_report_percent(text: str) -> float | None:
        match = re.search(r"([-+]?\d[\d\s\xa0]*(?:[.,]\d+)?)%", str(text))
        if not match:
            return None
        token = match.group(1).replace(" ", "").replace("\xa0", "").replace(",", ".")
        try:
            return float(token)
        except ValueError:
            return None

    @classmethod
    def _extract_report_label_map(cls, html_text: str) -> dict[str, str]:
        soup = BeautifulSoup(html_text, "html.parser")
        table = soup.find("table")
        if table is None:
            return {}

        label_map: dict[str, str] = {}
        for row in table.find_all("tr"):
            cells = [cell.get_text(" ", strip=True) for cell in row.find_all(["td", "th"])]
            if not cells:
                continue
            idx = 0
            while idx + 1 < len(cells):
                label = cells[idx].strip()
                value = cells[idx + 1].strip()
                if label.endswith(":") and value:
                    normalized = cls._normalize_report_label(label)
                    label_map.setdefault(normalized, value)
                    idx += 2
                    continue
                idx += 1
        return label_map

    @classmethod
    def _lookup_report_metric(cls, label_map: dict[str, str], metric_key: str) -> str | None:
        for alias in cls._REPORT_LABEL_ALIASES.get(metric_key, ()):
            normalized = cls._normalize_report_label(alias)
            if normalized in label_map:
                return label_map[normalized]
        return None

    def _extract_report_timeframe(self, label_map: dict[str, str]) -> str:
        period_text = self._lookup_report_metric(label_map, "period") or ""
        match = re.search(r"\b(MN1|M\d+|H\d+|D1|W1)\b", str(period_text).upper())
        return match.group(1) if match else "M15"

    def _extract_report_balance_curve(self, html_text: str) -> pd.DataFrame:
        soup = BeautifulSoup(html_text, "html.parser")
        rows: list[dict[str, object]] = []
        for row in soup.find_all("tr"):
            cells = [cell.get_text(" ", strip=True) for cell in row.find_all("td")]
            if len(cells) < 12:
                continue
            timestamp = pd.to_datetime(cells[0], format="%Y.%m.%d %H:%M:%S", errors="coerce")
            if pd.isna(timestamp):
                continue
            balance = self._parse_report_float(cells[11])
            if balance is None or balance <= 0:
                continue
            rows.append({"time": timestamp, "equity": float(balance)})
        if not rows:
            return pd.DataFrame(columns=["equity"])
        curve = pd.DataFrame(rows).drop_duplicates(subset=["time"], keep="last").set_index("time").sort_index()
        return curve[["equity"]]

    def parse_report_file(self, report_file: str | Path) -> dict[str, object]:
        report_path = Path(report_file)
        html_text, _ = self._read_text_with_detected_encoding(report_path)
        label_map = self._extract_report_label_map(html_text)
        if not label_map:
            raise RuntimeError(f"Could not parse MT5 report metrics from {report_path}")

        initial_deposit = self._parse_report_float(self._lookup_report_metric(label_map, "initial_deposit") or "")
        net_pnl = self._parse_report_float(self._lookup_report_metric(label_map, "net_pnl") or "")
        balance_drawdown_max_text = self._lookup_report_metric(label_map, "balance_drawdown_max") or ""
        balance_drawdown_relative_text = self._lookup_report_metric(label_map, "balance_drawdown_relative") or ""
        profit_trades_text = self._lookup_report_metric(label_map, "profit_trades") or ""
        short_trades_text = self._lookup_report_metric(label_map, "short_trades") or ""
        long_trades_text = self._lookup_report_metric(label_map, "long_trades") or ""

        ending_equity = (
            float(initial_deposit) + float(net_pnl) if initial_deposit is not None and net_pnl is not None else None
        )
        profit_pct = (
            (float(net_pnl) / float(initial_deposit)) * 100.0
            if initial_deposit not in (None, 0.0) and net_pnl is not None
            else None
        )
        mt5_report_sharpe_ratio = self._parse_report_float(self._lookup_report_metric(label_map, "sharpe_ratio") or "")
        report_timeframe = self._extract_report_timeframe(label_map)
        balance_curve = self._extract_report_balance_curve(html_text)
        recalculated_sharpe = calculate_annualized_sharpe(balance_curve, timeframe=report_timeframe)
        risk_ratios = calculate_risk_ratios(balance_curve, timeframe=report_timeframe)
        sharpe_ratio = (
            recalculated_sharpe.sharpe_ratio
            if recalculated_sharpe.sharpe_ratio is not None
            else mt5_report_sharpe_ratio
        )
        if sharpe_ratio is None:
            sharpe_status = "danger"
        elif sharpe_ratio >= 1.0:
            sharpe_status = "good"
        elif sharpe_ratio >= 0.5:
            sharpe_status = "medium"
        else:
            sharpe_status = "danger"

        stats = {
            "initial_deposit": initial_deposit,
            "currency": self._lookup_report_metric(label_map, "currency") or "",
            "history_quality": self._lookup_report_metric(label_map, "history_quality") or "",
            "bars": self._parse_report_int(self._lookup_report_metric(label_map, "bars") or ""),
            "ticks": self._parse_report_int(self._lookup_report_metric(label_map, "ticks") or ""),
            "symbols": self._parse_report_int(self._lookup_report_metric(label_map, "symbols") or ""),
            "net_pnl": net_pnl,
            "gross_profit": self._parse_report_float(self._lookup_report_metric(label_map, "gross_profit") or ""),
            "gross_loss": self._parse_report_float(self._lookup_report_metric(label_map, "gross_loss") or ""),
            "profit_factor": self._parse_report_float(self._lookup_report_metric(label_map, "profit_factor") or ""),
            "sharpe_ratio": sharpe_ratio,
            "sharpe_status": sharpe_status,
            "sharpe_source": "recalculated_balance_curve"
            if recalculated_sharpe.sharpe_ratio is not None
            else "mt5_report_raw",
            "sharpe_periods": float(recalculated_sharpe.periods),
            "sharpe_annualization_factor": recalculated_sharpe.annualization_factor,
            "sharpe_reason": recalculated_sharpe.reason,
            "mt5_report_sharpe_ratio": mt5_report_sharpe_ratio,
            "sortino_ratio": risk_ratios.sortino_ratio,
            "sortino_status": risk_ratios.sortino_status,
            "calmar_ratio": risk_ratios.calmar_ratio,
            "calmar_status": risk_ratios.calmar_status,
            "annualized_return_pct": (risk_ratios.annualized_return * 100.0)
            if risk_ratios.annualized_return is not None
            else None,
            "risk_ratio_reason": risk_ratios.reason,
            "expected_payoff": self._parse_report_float(self._lookup_report_metric(label_map, "expected_payoff") or ""),
            "trades": self._parse_report_int(self._lookup_report_metric(label_map, "trades") or ""),
            "win_rate": self._parse_report_percent(profit_trades_text),
            "profit_trades": self._parse_report_int(profit_trades_text),
            "loss_trades": self._parse_report_int(self._lookup_report_metric(label_map, "loss_trades") or ""),
            "short_trades": self._parse_report_int(short_trades_text),
            "short_win_rate": self._parse_report_percent(short_trades_text),
            "long_trades": self._parse_report_int(long_trades_text),
            "long_win_rate": self._parse_report_percent(long_trades_text),
            "max_drawdown": self._parse_report_percent(balance_drawdown_relative_text),
            "max_drawdown_value": self._parse_report_float(balance_drawdown_relative_text),
            "max_balance_drawdown": self._parse_report_float(balance_drawdown_max_text),
            "max_balance_drawdown_pct": self._parse_report_percent(balance_drawdown_max_text),
            "ending_equity": ending_equity,
            "profit_pct": profit_pct,
            "total_return_pct": profit_pct,
            "report_file": str(report_path.resolve()),
        }
        quality = evaluate_backtest_quality(
            stats,
            drawdown_ratio=(float(stats.get("max_drawdown") or 0.0) / 100.0),
        )
        stats.update(
            {
                "quality_status": quality.status,
                "quality_severity": quality.severity,
                "quality_min_trades": float(quality.min_trades),
                "quality_reason": quality.reason,
                "quality_recommendation": quality.recommendation,
            }
        )
        return stats

    def _wait_for_report_stats(
        self,
        report_file: str | Path,
        process: subprocess.Popen[bytes],
        progress_callback: object | None = None,
        timeout_seconds: int = 1800,
    ) -> dict[str, object]:
        report_path = Path(report_file)
        deadline = time.time() + max(timeout_seconds, 30)
        last_size = -1
        stable_checks = 0
        last_progress_at = 0.0

        while time.time() < deadline:
            if report_path.exists():
                size = report_path.stat().st_size
                if size > 0:
                    if size == last_size:
                        stable_checks += 1
                    else:
                        stable_checks = 0
                    last_size = size
                    if stable_checks >= 2 or process.poll() is not None:
                        try:
                            return self._annotate_tester_stats(self.parse_report_file(report_path))
                        except Exception:
                            if process.poll() is not None and stable_checks >= 4:
                                raise
            now = time.time()
            if now - last_progress_at >= 5.0:
                self._emit_progress(progress_callback, 97, "MT5 tester is running, waiting for report metrics")
                last_progress_at = now
            if process.poll() is not None and not report_path.exists():
                break
            time.sleep(2.0)

        if report_path.exists():
            return self._annotate_tester_stats(self.parse_report_file(report_path))
        diagnosis = self._recent_tester_failure_message()
        suffix = f" | recent tester log: {diagnosis}" if diagnosis else ""
        raise RuntimeError(
            f"MT5 tester report was not produced within {timeout_seconds} seconds: {report_path}{suffix}"
        )

    def _wait_for_tester_sync(self, timeout_seconds: int = 45) -> bool:
        self._ensure_tester_instance()
        self._terminate_existing_tester()
        credentials = self._current_credentials()
        login = int(getattr(credentials, "login", 0) or 0)
        log_path = self._tester_log_path()
        existing_size = log_path.stat().st_size if log_path.exists() else 0
        process = subprocess.Popen(
            [
                str(self.tester_terminal_path),
                "/portable",
                f"/login:{login}",
            ],
            creationflags=NO_WINDOW,
        )
        deadline = time.time() + max(timeout_seconds, 5)
        synchronized = False
        try:
            while time.time() < deadline:
                if log_path.exists():
                    text, _ = self._read_text_with_detected_encoding(log_path)
                    recent = text[-20000:] if len(text) > 20000 else text
                    if str(login) in recent and "terminal synchronized with" in recent:
                        synchronized = True
                        break
                    if str(login) in recent and "authorized on" in recent and log_path.stat().st_size > existing_size:
                        synchronized = True
                        break
                if process.poll() is not None:
                    break
                time.sleep(1.0)
        finally:
            self._terminate_existing_tester()
        return synchronized

    def launch_tester(
        self,
        symbol: str,
        timeframe: str,
        bars: int,
        start_date: str | None = None,
        end_date: str | None = None,
        initial_deposit: float | None = None,
        lot_mode: str = "auto",
        fixed_lot: float = 0.10,
        visual: bool = True,
        shutdown_terminal: bool = False,
        progress_callback: object | None = None,
    ) -> MT5TesterLaunchResult:
        if timeframe.upper() not in TIMEFRAME_MAP:
            raise ValueError(f"Unsupported timeframe for MT5 tester: {timeframe}")

        self._emit_progress(progress_callback, 8, "Deploying and compiling MT5 tester expert")
        compile_log = self.deploy_and_compile_expert()
        account_currency = self._resolve_account_currency()
        history_warmup: dict[str, object] = {}
        if start_date and end_date:
            prewarm_from = pd.Timestamp(start_date)
            prewarm_to = pd.Timestamp(end_date)
            self._emit_progress(progress_callback, 20, f"Requesting MT5 history for {symbol} before signal export")
            history_warmup = self._warm_up_mt5_history(
                symbol=symbol,
                timeframe=timeframe,
                from_date=prewarm_from,
                to_date=prewarm_to,
                account_currency=account_currency,
                progress_callback=progress_callback,
            )
        self._emit_progress(progress_callback, 28, "Building signal replay file for MT5 tester")
        if start_date and end_date:
            signal_file_name, from_date, to_date, signal_summary_path, signal_summary = (
                self.export_signal_file_for_period(
                    symbol,
                    timeframe,
                    start_date,
                    end_date,
                    history_warmup=history_warmup,
                )
            )
        else:
            signal_file_name, from_date, to_date, signal_summary_path, signal_summary = self.export_signal_file(
                symbol, timeframe, bars
            )
        common_signal_path = str((self._common_files_dir() / signal_file_name).resolve())
        if not history_warmup:
            self._emit_progress(
                progress_callback, 52, f"Preparing MT5 history for {symbol} and {account_currency} account currency"
            )
            history_warmup = self._warm_up_mt5_history(
                symbol=symbol,
                timeframe=timeframe,
                from_date=from_date,
                to_date=to_date,
                account_currency=account_currency,
                progress_callback=progress_callback,
            )
        blockers = list(history_warmup.get("blockers", []) or [])
        if blockers:
            raise RuntimeError(
                "MT5 cannot run this tester period with the current account currency because required history is missing: "
                + "; ".join(str(item) for item in blockers[:6])
                + ". Choose a later period, or use an MT5 account whose tester currency does not require this missing conversion history."
            )
        self._emit_progress(progress_callback, 58, "Writing tester parameter files")
        set_file = self._write_set_file(signal_file_name, symbol, timeframe, lot_mode=lot_mode, fixed_lot=fixed_lot)
        ini_file, report_file = self._write_ini_file(
            signal_file_name=signal_file_name,
            symbol=symbol,
            timeframe=timeframe,
            from_date=from_date,
            to_date=to_date,
            visual=visual,
            shutdown_terminal=shutdown_terminal,
            initial_deposit=self.initial_deposit if initial_deposit is None else initial_deposit,
            lot_mode=lot_mode,
            fixed_lot=fixed_lot,
            account_currency=account_currency,
        )
        report_path = Path(report_file)
        if report_path.exists():
            try:
                report_path.unlink()
            except Exception:
                pass
        self._emit_progress(progress_callback, 82, "Stopping previous portable tester instance")
        try:
            self.connector.shutdown()
        except Exception:
            pass
        self._terminate_existing_tester()
        self._emit_progress(progress_callback, 88, "Warming up tester terminal and synchronizing MT5 account")
        synchronized = self._wait_for_tester_sync(timeout_seconds=45)
        if not synchronized:
            self._emit_progress(progress_callback, 92, "Tester account sync not confirmed yet, launching anyway")
        self._emit_progress(progress_callback, 94, "Launching MetaTrader 5 Strategy Tester")
        login = int(getattr(self.connector.credentials, "login", 0) or 0)
        process = subprocess.Popen(
            [
                str(self.tester_terminal_path),
                "/portable",
                f"/login:{login}",
                f"/config:{ini_file}",
            ],
            creationflags=NO_WINDOW,
        )
        self._emit_progress(progress_callback, 96, "Waiting for MetaTrader 5 Strategy Tester to finish")
        tester_stats = self._wait_for_report_stats(
            report_file=report_file,
            process=process,
            progress_callback=progress_callback,
        )
        return MT5TesterLaunchResult(
            symbol=symbol,
            timeframe=timeframe,
            terminal_path=str(self.tester_terminal_path.resolve()),
            signal_file=common_signal_path,
            set_file=str(set_file.resolve()),
            ini_file=str(ini_file.resolve()),
            report_file=str(report_file.resolve()),
            compile_log=str(compile_log.resolve()),
            process_id=process.pid,
            signal_summary_path=signal_summary_path,
            signal_summary={
                **signal_summary,
                "mt5_history_warmup": history_warmup,
                "account_currency": account_currency,
            },
            tester_stats=tester_stats,
        )
