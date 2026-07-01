from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import joblib
import numpy as np
import pandas as pd

from config import GannResearchConfig
from features.cowan import build_cowan_features
from features.gann import GannEngine
from performance_metrics import calculate_annualized_sharpe, calculate_risk_ratios, evaluate_backtest_quality
from performance_score import calculate_backtest_score
from risk_manager import RiskManager

if TYPE_CHECKING:
    from ml_model import CatBoostMetaModel
    from signal_engine import SignalEngine


@dataclass(slots=True)
class BacktestResult:
    stats: dict[str, float]
    trades: pd.DataFrame
    equity_curve: pd.DataFrame
    walk_forward_metrics: list[dict[str, float]]
    sample_trade: dict[str, float | str]
    signal_summary: dict[str, object]


class Backtester:
    def __init__(
        self,
        signal_engine: SignalEngine,
        meta_model: CatBoostMetaModel,
        risk_manager: RiskManager,
        spread_points: float = 12.0,
        commission_per_lot: float = 7.0,
        initial_equity: float = 100000.0,
        contract_size: float = 100000.0,
        lot_mode: str = "auto",
        fixed_lot: float = 0.10,
        point_size: float = 0.0001,
        slippage_points: float = 3.0,
        use_historical_spread: bool = True,
        intrabar_mode: str = "pessimistic",
        close_open_positions_at_end: bool = True,
        close_on_flat_signal: bool = True,
        symbol_info: object | None = None,
        mt5_parity_mode: bool = True,
        allow_walk_forward_refit: bool = False,
        use_model_risk_multiplier: bool = False,
        engine: str = "custom_event",
        execution_timeframe: str = "M1",
        allow_engine_fallback: bool = False,
    ) -> None:
        self.signal_engine = signal_engine
        self.meta_model = meta_model
        self.risk_manager = risk_manager
        self.spread_points = spread_points
        self.commission_per_lot = commission_per_lot
        self.initial_equity = initial_equity
        self.contract_size = contract_size
        self.lot_mode = lot_mode.lower()
        self.fixed_lot = fixed_lot
        self.point_size = point_size if point_size > 0 else 0.0001
        self.slippage_points = max(0.0, float(slippage_points))
        self.use_historical_spread = bool(use_historical_spread)
        self.intrabar_mode = intrabar_mode.strip().lower() or "pessimistic"
        self.close_open_positions_at_end = bool(close_open_positions_at_end)
        self.close_on_flat_signal = bool(close_on_flat_signal)
        self.symbol_info = symbol_info
        self.mt5_parity_mode = bool(mt5_parity_mode)
        self.allow_walk_forward_refit = bool(allow_walk_forward_refit)
        self.use_model_risk_multiplier = bool(use_model_risk_multiplier)
        self.engine = self._normalize_engine(engine)
        self.execution_timeframe = str(execution_timeframe or "M1").strip().upper()
        self.allow_engine_fallback = bool(allow_engine_fallback)
        self.resolved_engine = "custom_event"
        self.logger = logging.getLogger(self.__class__.__name__)
        self._school_ev_payload: dict[str, object] | None = None

    def _normalize_engine(self, engine: str) -> str:
        normalized = str(engine or "custom_event").strip().lower()
        aliases = {
            "custom": "custom_event",
            "event": "custom_event",
            "custom_event_engine": "custom_event",
            "vectorbt": "vectorbt",
            "vbt": "vectorbt",
            "backtrader": "backtrader",
            "bt": "backtrader",
        }
        return aliases.get(normalized, "custom_event")

    def _entry_context(self, row: pd.Series | None) -> dict[str, float | str | bool]:
        if row is None:
            return {}
        context: dict[str, float | str | bool] = {}
        named_columns = {
            "primary_signal",
            "director_signal",
            "final_signal",
            "ml_probability",
            "catboost_probability",
            "tree_probability",
            "sequence_probability",
            "sequence_aligned_probability",
            "finrl_probability",
            "model_confidence",
            "model_agreement",
            "ensemble_uncertainty",
            "ensemble_uncertainty_filter_blocked",
            "ensemble_uncertainty_filter_reason",
            "top_down_gate_enabled",
            "top_down_gate_mode",
            "top_down_gate_agreement_count",
            "top_down_gate_available_count",
            "top_down_gate_blocked",
            "top_down_gate_reason",
            "market_regime",
            "regime_ml_label",
            "regime_ml_confidence",
            "unsupervised_regime_label",
            "unsupervised_regime_confidence",
            "strict_risk_gate",
            "strict_risk_bias",
            "signal_strength",
            "atr",
            "volatility",
            "volatility_20",
            "regime_code",
            "regime_ev_estimate_atr",
            "regime_ev_threshold_atr",
            "regime_ev_blocked",
            "ai_exit_buy_hold_probability",
            "ai_exit_sell_hold_probability",
            "countertrend_buy_blocked",
            "bearish_reversal_sell_active",
            "portfolio_risk_multiplier",
            "rl_risk_fraction",
        }
        for column in row.index:
            column_name = str(column)
            if column_name not in named_columns and not column_name.startswith(("gann_", "cowan_", "school_")):
                continue
            value = row.get(column)
            if pd.isna(value):
                continue
            if isinstance(value, (bool, np.bool_)):
                context[f"entry_{column_name}"] = bool(value)
            elif isinstance(value, (int, float, np.integer, np.floating)):
                context[f"entry_{column_name}"] = float(value)
            else:
                context[f"entry_{column_name}"] = str(value)
        return context

    def run(self, symbol: str, df: pd.DataFrame, execution_df: pd.DataFrame | None = None) -> BacktestResult:
        frame = self.signal_engine.prepare_market_data(df)
        frame.attrs["symbol"] = symbol
        metrics: list[dict[str, float]] = []
        validation_mode = "deployable_frozen"
        if self.mt5_parity_mode or not self.allow_walk_forward_refit:
            # Mirror the MT5 export path: replay the current saved stack without
            # retraining inside the backtest run.
            frame = self.signal_engine.score_frame(
                frame,
                train_meta_model=False,
                walk_forward=False,
                frozen_inference=True,
            )
        else:
            validation_mode = "research_refit"
            frame = self.signal_engine.score_frame(frame, train_meta_model=True, walk_forward=True)
            metrics = list(self.signal_engine.latest_meta_walk_forward_metrics)
        frame = self._enrich_school_factor_context(frame)
        trades, equity_curve = self._simulate_with_selected_engine(symbol, frame, execution_df=execution_df)
        stats = self._stats(trades, equity_curve)
        self._attach_risk_stats(stats, equity_curve, trades=trades, timeframe=self.execution_timeframe)
        sample_trade = trades.iloc[0].to_dict() if not trades.empty else {}
        signal_summary = self._signal_summary(frame)
        signal_summary["decision_diagnostics"] = self._decision_diagnostics(frame, trades)
        signal_summary["requested_backtest_engine"] = self.engine
        signal_summary["resolved_backtest_engine"] = self.resolved_engine
        signal_summary["execution_timeframe"] = self.execution_timeframe
        signal_summary["execution_replay"] = self.resolved_engine.endswith("_replay")
        signal_summary["close_on_flat_signal"] = self.close_on_flat_signal
        signal_summary["backtest_validation_mode"] = validation_mode
        signal_summary["backtest_allow_walk_forward_refit"] = self.allow_walk_forward_refit
        signal_summary["mt5_parity_mode"] = self.mt5_parity_mode
        signal_summary["sequence_runtime_info"] = dict(getattr(self.signal_engine, "latest_sequence_runtime_info", {}) or {})
        return BacktestResult(
            stats=stats,
            trades=trades,
            equity_curve=equity_curve,
            walk_forward_metrics=metrics,
            sample_trade=sample_trade,
            signal_summary=signal_summary,
        )

    def _enrich_school_factor_context(self, frame: pd.DataFrame) -> pd.DataFrame:
        config = getattr(self.signal_engine, "config", None)
        if not bool(getattr(config, "enable_school_factor_context", False)):
            return frame
        enriched = frame.copy()
        additions: list[pd.DataFrame] = []
        gann_result = GannEngine(GannResearchConfig(enabled=True, mode="stacked")).build_feature_frame(
            enriched,
            mode_override="stacked",
        )
        if gann_result.enabled and isinstance(gann_result.frame, pd.DataFrame) and not gann_result.frame.empty:
            new_gann_columns = [column for column in gann_result.frame.columns if column not in enriched.columns]
            if new_gann_columns:
                additions.append(gann_result.frame.loc[:, new_gann_columns])
        cowan_frame = build_cowan_features(enriched)
        if isinstance(cowan_frame, pd.DataFrame) and not cowan_frame.empty:
            new_cowan_columns = [column for column in cowan_frame.columns if column not in enriched.columns]
            if new_cowan_columns:
                additions.append(cowan_frame.loc[:, new_cowan_columns])
        if additions:
            enriched = pd.concat([enriched, *additions], axis=1).copy()
        enriched = self._apply_school_risk_overlay(enriched)
        return enriched

    def _load_school_ev_payload(self) -> dict[str, object] | None:
        if self._school_ev_payload is not None:
            return self._school_ev_payload
        config = getattr(self.signal_engine, "config", None)
        allow_missing = bool(getattr(config, "school_risk_allow_missing", False))
        model_path = str(getattr(config, "school_ev_model_path", "") or "").strip()
        if not model_path:
            if not allow_missing:
                raise RuntimeError(
                    "school_risk_multiplier_enabled is True but school_ev_model_path is not "
                    "configured. Set school_risk_allow_missing=True to fall back to a neutral "
                    "multiplier intentionally."
                )
            self._school_ev_payload = {}
            return self._school_ev_payload
        path = Path(model_path)
        if not path.exists():
            if not allow_missing:
                raise RuntimeError(
                    f"School EV model path does not exist: {path}. Set "
                    "school_risk_allow_missing=True to fall back to a neutral multiplier."
                )
            self.logger.warning("School EV model path does not exist: %s", path)
            self._school_ev_payload = {}
            return self._school_ev_payload
        try:
            payload = joblib.load(path)
        except Exception as exc:
            if not allow_missing:
                self.logger.error("Could not load School EV model %s: %s", path, exc)
                raise RuntimeError(
                    f"Could not load School EV model {path}: {exc}. Set "
                    "school_risk_allow_missing=True to fall back to a neutral multiplier."
                ) from exc
            self.logger.warning("Could not load School EV model %s: %s", path, exc)
            payload = {}
        self._school_ev_payload = payload if isinstance(payload, dict) else {}
        return self._school_ev_payload

    def _apply_school_risk_overlay(self, frame: pd.DataFrame) -> pd.DataFrame:
        config = getattr(self.signal_engine, "config", None)
        enabled = bool(getattr(config, "school_risk_multiplier_enabled", False))
        if not enabled:
            frame["school_ev_score_atr"] = 0.0
            frame["school_ev_lcb_atr"] = 0.0
            frame["school_risk_multiplier"] = 1.0
            return frame
        payload = self._load_school_ev_payload() or {}
        allow_missing = bool(getattr(config, "school_risk_allow_missing", False))
        model = payload.get("model")
        numeric = [str(column) for column in list(payload.get("numeric_features", []) or [])]
        categorical = [str(column) for column in list(payload.get("categorical_features", []) or [])]
        features = numeric + categorical
        if model is None or not features:
            if not allow_missing:
                raise RuntimeError(
                    "school_risk_multiplier_enabled is True but the calibrated model/features "
                    "are missing. Set school_risk_allow_missing=True to use a neutral multiplier "
                    "intentionally."
                )
            self.logger.warning("School risk multiplier enabled but calibrated model/features are missing; using neutral multiplier.")
            frame["school_ev_score_atr"] = 0.0
            frame["school_ev_lcb_atr"] = 0.0
            frame["school_risk_multiplier"] = float(getattr(config, "school_risk_neutral_multiplier", 0.75) or 0.75)
            return frame
        scoring = frame.copy()
        if "side" in features and "side" not in scoring.columns:
            signal = pd.to_numeric(scoring.get("final_signal"), errors="coerce").fillna(0.0)
            scoring["side"] = np.where(signal > 0, "BUY", np.where(signal < 0, "SELL", "FLAT"))
        if "side_sign" in features and "side_sign" not in scoring.columns:
            signal = pd.to_numeric(scoring.get("final_signal"), errors="coerce").fillna(0.0)
            scoring["side_sign"] = np.sign(signal).astype(float)
        for column in features:
            if column not in scoring.columns:
                source_column = column[6:] if column.startswith("entry_") else ""
                if source_column and source_column in scoring.columns:
                    scoring[column] = scoring[source_column]
                else:
                    scoring[column] = np.nan
        try:
            prediction = pd.Series(model.predict(scoring[features]), index=frame.index, dtype=float)
        except Exception as exc:
            if not allow_missing:
                self.logger.error("School EV prediction failed: %s", exc)
                raise RuntimeError(
                    f"School EV prediction failed: {exc}. Set school_risk_allow_missing=True "
                    "to fall back to a neutral score intentionally."
                ) from exc
            self.logger.warning("School EV prediction failed: %s", exc)
            prediction = pd.Series(0.0, index=frame.index, dtype=float)
        thresholds = dict(payload.get("operational_thresholds", {}) or {})
        top40 = float(thresholds.get("top40", 0.0) or 0.0)
        top20 = float(thresholds.get("top20", top40) or top40)
        residual_quantile = float(getattr(config, "school_ev_residual_quantile", 0.50) or 0.50)
        residual_key = f"residual_q{int(round(max(0.0, min(residual_quantile, 1.0)) * 100))}"
        residual_default = float(
            thresholds.get(residual_key, thresholds.get("residual_median", 0.0)) or 0.0
        )
        residual_quantiles = dict(thresholds.get("residual_quantiles", {}) or {})
        by_regime = dict(residual_quantiles.get("by_regime", {}) or {})
        group_column = str(residual_quantiles.get("group_column", "entry_market_regime") or "entry_market_regime")
        residual = pd.Series(residual_default, index=frame.index, dtype=float)
        if by_regime and group_column in frame.columns:
            regimes = frame[group_column].astype(str).fillna("unknown")
            for regime_value, payload_by_regime in by_regime.items():
                if not isinstance(payload_by_regime, dict):
                    continue
                value = float(payload_by_regime.get(residual_key.replace("residual_", ""), residual_default) or residual_default)
                residual.loc[regimes == str(regime_value)] = value
        cost_stress_atr = float(getattr(config, "school_ev_cost_stress_atr", 0.0) or 0.0)
        min_mult = float(getattr(config, "school_risk_min_multiplier", 0.50) or 0.50)
        neutral_mult = float(getattr(config, "school_risk_neutral_multiplier", 0.75) or 0.75)
        good_mult = float(getattr(config, "school_risk_good_multiplier", 1.00) or 1.00)
        elite_mult = float(getattr(config, "school_risk_elite_multiplier", 1.25) or 1.25)
        multiplier = pd.Series(min_mult, index=frame.index, dtype=float)
        multiplier = multiplier.where(prediction <= 0.0, neutral_mult)
        multiplier = multiplier.where(prediction < top40, good_mult)
        multiplier = multiplier.where(prediction < top20, elite_mult)
        lcb = prediction - residual - cost_stress_atr
        multiplier = multiplier.where(lcb > 0.0, np.minimum(multiplier, good_mult))
        frame["school_ev_score_atr"] = prediction
        frame["school_ev_lcb_atr"] = lcb
        frame["school_risk_multiplier"] = multiplier.clip(min_mult, elite_mult).fillna(neutral_mult)
        return frame

    def _risk_multiplier_from_row(self, signal_row: pd.Series, *, model_profile: str, model_confidence: float, model_agreement: float) -> float:
        risk_multiplier = 1.0
        if self.use_model_risk_multiplier:
            risk_multiplier = self.risk_manager.risk_budget_multiplier(
                model_profile=model_profile,
                model_confidence=model_confidence,
                model_agreement=model_agreement,
            )
        risk_multiplier *= max(0.10, float(signal_row.get("rl_risk_fraction", 1.0) or 1.0))
        risk_multiplier *= max(0.05, min(float(signal_row.get("portfolio_risk_multiplier", 1.0) or 1.0), 2.0))
        risk_multiplier *= max(0.05, min(float(signal_row.get("school_risk_multiplier", 1.0) or 1.0), 2.0))
        return float(risk_multiplier)

    def _simulate_with_selected_engine(
        self,
        symbol: str,
        frame: pd.DataFrame,
        execution_df: pd.DataFrame | None = None,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        if self.engine == "custom_event":
            execution_frame = self._prepare_execution_frame(execution_df)
            if execution_frame is not None and self.execution_timeframe != "":
                self.resolved_engine = f"custom_event_{self.execution_timeframe.lower()}_replay"
                return self._simulate_execution_replay(symbol, frame, execution_frame)
            self.resolved_engine = "custom_event"
            return self._simulate(symbol, frame)
        if self.engine == "vectorbt":
            try:
                result = self._simulate_vectorbt(symbol, frame)
                self.resolved_engine = "vectorbt"
                return result
            except Exception as exc:
                if not self.allow_engine_fallback:
                    self.logger.error("Vectorbt backtest unavailable: %s", exc)
                    raise RuntimeError(
                        "Requested backtest engine 'vectorbt' is unavailable and "
                        "allow_engine_fallback is False; refusing to silently switch "
                        f"engines (results would not match the requested engine). Cause: {exc}"
                    ) from exc
                self.logger.warning("Vectorbt backtest unavailable; falling back to custom_event: %s", exc)
                self.resolved_engine = "custom_event_fallback_from_vectorbt"
                return self._simulate(symbol, frame)
        if self.engine == "backtrader":
            try:
                result = self._simulate_backtrader(symbol, frame)
                self.resolved_engine = "backtrader"
                return result
            except Exception as exc:
                if not self.allow_engine_fallback:
                    self.logger.error("Backtrader backtest unavailable: %s", exc)
                    raise RuntimeError(
                        "Requested backtest engine 'backtrader' is unavailable and "
                        "allow_engine_fallback is False; refusing to silently switch "
                        f"engines (results would not match the requested engine). Cause: {exc}"
                    ) from exc
                self.logger.warning("Backtrader backtest unavailable; falling back to custom_event: %s", exc)
                self.resolved_engine = "custom_event_fallback_from_backtrader"
                return self._simulate(symbol, frame)
        self.resolved_engine = "custom_event"
        return self._simulate(symbol, frame)

    def _signal_summary(self, frame: pd.DataFrame) -> dict[str, object]:
        if frame.empty:
            return {
                "row_count": 0,
                "period_start": "",
                "period_end": "",
                "final_signal_counts": {},
                "director_signal_counts": {},
                "model_profile_counts": {},
                "mean_ml_probability": 0.0,
                "mean_model_confidence": 0.0,
            }
        final_signal_counts = (
            frame["final_signal"].value_counts(dropna=False).sort_index().to_dict()
            if "final_signal" in frame.columns
            else {}
        )
        director_signal_counts = (
            frame["director_signal"].value_counts(dropna=False).sort_index().to_dict()
            if "director_signal" in frame.columns
            else {}
        )
        model_profile_counts = (
            frame["model_profile"].value_counts(dropna=False).sort_index().to_dict()
            if "model_profile" in frame.columns
            else {}
        )
        ai_exit_entry_filter_active_counts = (
            frame["ai_exit_entry_filter_active"].value_counts(dropna=False).sort_index().to_dict()
            if "ai_exit_entry_filter_active" in frame.columns
            else {}
        )
        ai_exit_entry_blocked_counts = (
            frame["ai_exit_entry_blocked"].value_counts(dropna=False).sort_index().to_dict()
            if "ai_exit_entry_blocked" in frame.columns
            else {}
        )
        countertrend_buy_blocked_counts = (
            frame["countertrend_buy_blocked"].value_counts(dropna=False).sort_index().to_dict()
            if "countertrend_buy_blocked" in frame.columns
            else {}
        )
        bearish_reversal_sell_active_counts = (
            frame["bearish_reversal_sell_active"].value_counts(dropna=False).sort_index().to_dict()
            if "bearish_reversal_sell_active" in frame.columns
            else {}
        )
        regime_ev_blocked_counts = (
            frame["regime_ev_blocked"].value_counts(dropna=False).sort_index().to_dict()
            if "regime_ev_blocked" in frame.columns
            else {}
        )
        raw_regime_ev = frame.get("regime_ev_estimate_atr")
        regime_ev = (
            pd.to_numeric(raw_regime_ev, errors="coerce").dropna()
            if isinstance(raw_regime_ev, pd.Series)
            else pd.Series(dtype=float)
        )
        raw_portfolio_multiplier = frame.get("portfolio_risk_multiplier")
        if isinstance(raw_portfolio_multiplier, pd.Series):
            portfolio_multiplier = pd.to_numeric(raw_portfolio_multiplier, errors="coerce").dropna()
            mean_portfolio_multiplier = float(portfolio_multiplier.mean()) if not portfolio_multiplier.empty else 1.0
        else:
            mean_portfolio_multiplier = 1.0
        signal_stage_counts: dict[str, int] = {}
        for column in frame.columns:
            if not str(column).startswith("signal_after_"):
                continue
            values = pd.to_numeric(frame[column], errors="coerce").fillna(0).astype(int)
            signal_stage_counts[str(column).removeprefix("signal_after_")] = int((values != 0).sum())
        gate_blocked_counts: dict[str, int] = {}
        for column in (
            "confidence_gate_blocked",
            "quantum_entry_blocked",
            "ensemble_uncertainty_filter_blocked",
            "top_down_gate_blocked",
            "regime_context_gate_blocked",
            "countertrend_buy_blocked",
            "regime_ev_blocked",
            "ai_exit_entry_blocked",
            "quantum_risk_blocked",
        ):
            if column not in frame.columns:
                continue
            values = frame[column]
            if values.dtype == object:
                blocked = values.astype(str).str.strip().str.lower().isin({"1", "true", "yes", "on"})
            else:
                blocked = values.fillna(False).astype(bool)
            gate_blocked_counts[column] = int(blocked.sum())
        return {
            "row_count": int(len(frame)),
            "period_start": str(frame.index[0]),
            "period_end": str(frame.index[-1]),
            "final_signal_counts": {str(key): int(value) for key, value in final_signal_counts.items()},
            "director_signal_counts": {str(key): int(value) for key, value in director_signal_counts.items()},
            "model_profile_counts": {str(key): int(value) for key, value in model_profile_counts.items()},
            "ai_exit_entry_filter_active_counts": {str(key): int(value) for key, value in ai_exit_entry_filter_active_counts.items()},
            "ai_exit_entry_blocked_counts": {str(key): int(value) for key, value in ai_exit_entry_blocked_counts.items()},
            "countertrend_buy_blocked_counts": {str(key): int(value) for key, value in countertrend_buy_blocked_counts.items()},
            "bearish_reversal_sell_active_counts": {str(key): int(value) for key, value in bearish_reversal_sell_active_counts.items()},
            "regime_ev_blocked_counts": {str(key): int(value) for key, value in regime_ev_blocked_counts.items()},
            "signal_stage_counts": signal_stage_counts,
            "gate_blocked_counts": gate_blocked_counts,
            "mean_regime_ev_estimate_atr": float(regime_ev.mean()) if not regime_ev.empty else 0.0,
            "mean_portfolio_risk_multiplier": mean_portfolio_multiplier,
            "mean_ml_probability": float(pd.to_numeric(frame.get("ml_probability"), errors="coerce").fillna(0.0).mean()),
            "mean_model_confidence": float(pd.to_numeric(frame.get("model_confidence"), errors="coerce").fillna(0.0).mean()),
        }

    def _decision_diagnostics(self, frame: pd.DataFrame, trades: pd.DataFrame) -> dict[str, object]:
        if frame.empty:
            return {
                "evaluated_bars": 0,
                "decision_chain": [],
                "skipped_signals": {},
                "direction_counts": {},
                "thresholds": {},
            }

        def numeric_series(column: str, default: float = 0.0) -> pd.Series:
            if column not in frame.columns:
                return pd.Series(default, index=frame.index, dtype=float)
            return pd.to_numeric(frame[column], errors="coerce").fillna(default).astype(float)

        def bool_series(column: str, default: bool = False) -> pd.Series:
            if column not in frame.columns:
                return pd.Series(default, index=frame.index, dtype=bool)
            values = frame[column]
            if values.dtype == object:
                return values.astype(str).str.strip().str.lower().isin({"1", "true", "yes", "on"})
            return values.fillna(default).astype(bool)

        def count(mask: pd.Series) -> int:
            return int(mask.fillna(False).sum())

        primary = numeric_series("primary_signal").astype(int) if "primary_signal" in frame.columns else numeric_series("final_signal").astype(int)
        final = numeric_series("final_signal").astype(int)
        director = numeric_series("director_signal").astype(int)
        confidence = numeric_series("model_confidence")
        ml_probability = numeric_series("ml_probability", default=0.5)
        strict_gate = numeric_series("strict_risk_gate", default=1.0)
        atr = numeric_series("atr")
        entry_threshold = max(float(getattr(self.risk_manager, "entry_confidence_threshold", 0.18) or 0.18), 0.0)
        probability_threshold = max(float(getattr(self.meta_model, "probability_threshold", 0.5) or 0.5), 0.0)
        ai_exit_enabled = bool(getattr(self.signal_engine.layer_toggles, "enable_ai_exit_layer", False))
        ai_exit_entry_filter_active = bool_series("ai_exit_entry_filter_active")
        ai_exit_entry_blocked = bool_series("ai_exit_entry_blocked")
        confidence_gate_blocked = bool_series("confidence_gate_blocked")
        quantum_entry_blocked = bool_series("quantum_entry_blocked")
        ensemble_uncertainty_blocked = bool_series("ensemble_uncertainty_filter_blocked")
        top_down_gate_blocked = bool_series("top_down_gate_blocked")
        regime_context_gate_blocked = bool_series("regime_context_gate_blocked")
        quantum_risk_blocked = bool_series("quantum_risk_blocked")
        countertrend_buy_blocked = bool_series("countertrend_buy_blocked")
        bearish_reversal_sell_active = bool_series("bearish_reversal_sell_active")
        regime_ev_blocked = bool_series("regime_ev_blocked")
        primary_candidates = primary != 0
        final_candidates = final != 0
        low_confidence = primary_candidates & (confidence < entry_threshold)
        strict_risk_blocked = primary_candidates & (strict_gate < 0.35)
        finite_atr = pd.Series(np.isfinite(atr.to_numpy(dtype=float)), index=frame.index, dtype=bool)
        invalid_atr = final_candidates & ((atr <= 0) | ~finite_atr)
        regime_blocked = pd.Series(False, index=frame.index, dtype=bool)
        if "market_regime" in frame.columns:
            risky_regimes = {"high_volatility", "volatility_expansion", "manipulation", "news_regime"}
            regime_text = frame["market_regime"].astype(str).str.strip().str.lower()
            regime_blocked = primary_candidates & regime_text.isin(risky_regimes) & (confidence < (entry_threshold + 0.08))
        actual_regime_blocked = regime_context_gate_blocked if "regime_context_gate_blocked" in frame.columns else regime_blocked
        ai_exit_blocked = primary_candidates & ai_exit_entry_filter_active & ai_exit_entry_blocked
        model_probability_blocked = primary_candidates & (ml_probability < probability_threshold) & ~low_confidence
        executed_trades = int(len(trades))
        final_entry_signals = count(final_candidates)
        runtime_not_executed = max(final_entry_signals - executed_trades, 0)
        signal_stage_counts: dict[str, int] = {}
        for column in frame.columns:
            if not str(column).startswith("signal_after_"):
                continue
            values = pd.to_numeric(frame[column], errors="coerce").fillna(0).astype(int)
            signal_stage_counts[str(column).removeprefix("signal_after_")] = int((values != 0).sum())

        skipped = {
            "no_primary_signal": count(~primary_candidates),
            "model_probability_gate": count(model_probability_blocked),
            "low_confidence": count(confidence_gate_blocked if "confidence_gate_blocked" in frame.columns else low_confidence),
            "strict_risk_gate": count(strict_risk_blocked),
            "quantum_entry_gate": count(quantum_entry_blocked),
            "ensemble_uncertainty_gate": count(ensemble_uncertainty_blocked),
            "top_down_gate": count(top_down_gate_blocked),
            "regime_context_gate": count(actual_regime_blocked),
            "ai_exit_entry_gate": count(ai_exit_blocked),
            "countertrend_buy_filter": count(countertrend_buy_blocked),
            "regime_ev_filter": count(regime_ev_blocked),
            "quantum_risk_gate": count(quantum_risk_blocked),
            "invalid_atr_or_stop_distance": count(invalid_atr),
            "runtime_open_position_or_daily_risk_gate_estimate": int(runtime_not_executed),
        }
        direction_counts = {
            "primary_buy": count(primary > 0),
            "primary_sell": count(primary < 0),
            "director_buy": count(director > 0),
            "director_sell": count(director < 0),
            "final_buy": count(final > 0),
            "final_sell": count(final < 0),
            "bearish_reversal_sell_active": count(bearish_reversal_sell_active),
            "regime_ev_blocked": count(regime_ev_blocked),
        }
        chain = [
            {"stage": "1. primary_strategy_signal", "count": int(direction_counts["primary_buy"] + direction_counts["primary_sell"])},
            {"stage": "2. model_probability_gate", "count": int(max(count(primary_candidates) - skipped["model_probability_gate"], 0))},
            {"stage": "3. confidence_gate", "count": int(max(count(primary_candidates) - skipped["low_confidence"], 0))},
            {"stage": "4. strict_risk_regime_ai_gate", "count": int(final_entry_signals)},
            {"stage": "5. executed_trades", "count": executed_trades},
        ]
        if signal_stage_counts:
            chain = [
                *chain[:1],
                *[
                    {"stage": f"signal_after_{stage}", "count": int(value)}
                    for stage, value in signal_stage_counts.items()
                ],
                chain[-1],
            ]
        return {
            "evaluated_bars": int(len(frame)),
            "decision_chain": chain,
            "skipped_signals": skipped,
            "direction_counts": direction_counts,
            "signal_stage_counts": signal_stage_counts,
            "thresholds": {
                "entry_confidence_threshold": float(entry_threshold),
                "meta_probability_threshold": float(probability_threshold),
                "strict_risk_gate_block_below": 0.35,
                "ai_exit_entry_gate_enabled": bool(ai_exit_enabled),
                "regime_ev_filter_enabled": bool(getattr(getattr(self.signal_engine, "config", None), "regime_ev_filter_enabled", True)),
                "regime_ev_min_atr": float(getattr(getattr(self.signal_engine, "config", None), "regime_ev_min_atr", 0.02) or 0.02),
                "regime_ev_high_risk_min_atr": float(getattr(getattr(self.signal_engine, "config", None), "regime_ev_high_risk_min_atr", 0.08) or 0.08),
            },
        }

    def _spread_price(self, row: pd.Series) -> float:
        if self.use_historical_spread and "spread" in row and pd.notna(row["spread"]):
            return max(float(row["spread"]), 0.0) * self.point_size
        return max(float(self.spread_points), 0.0) * self.point_size

    def _slippage_price(self) -> float:
        return self.slippage_points * self.point_size

    def _bar_prices(self, row: pd.Series) -> dict[str, float]:
        spread = self._spread_price(row)
        return {
            "spread": spread,
            "bid_open": float(row["open"]),
            "bid_high": float(row["high"]),
            "bid_low": float(row["low"]),
            "bid_close": float(row["close"]),
            "ask_open": float(row["open"]) + spread,
            "ask_high": float(row["high"]) + spread,
            "ask_low": float(row["low"]) + spread,
            "ask_close": float(row["close"]) + spread,
        }

    def _resolve_intrabar_exit(
        self,
        trade: dict[str, float | int | pd.Timestamp | str],
        prices: dict[str, float],
    ) -> tuple[float | None, str | None]:
        side = int(trade["side"])
        sl = float(trade["sl"])
        tp = float(trade["tp"])
        slippage = self._slippage_price()

        if side > 0:
            sl_hit = prices["bid_low"] <= sl
            tp_hit = prices["bid_high"] >= tp
            if sl_hit and tp_hit:
                if self.intrabar_mode == "optimistic":
                    return tp, "take_profit"
                if self.intrabar_mode == "distance":
                    tp_distance = abs(tp - prices["bid_open"])
                    sl_distance = abs(prices["bid_open"] - sl)
                    if tp_distance < sl_distance:
                        return tp, "take_profit"
                return sl - slippage, "stop_loss"
            if sl_hit:
                return sl - slippage, "stop_loss"
            if tp_hit:
                return tp, "take_profit"
            return None, None

        sl_hit = prices["ask_high"] >= sl
        tp_hit = prices["ask_low"] <= tp
        if sl_hit and tp_hit:
            if self.intrabar_mode == "optimistic":
                return tp, "take_profit"
            if self.intrabar_mode == "distance":
                tp_distance = abs(prices["ask_open"] - tp)
                sl_distance = abs(sl - prices["ask_open"])
                if tp_distance < sl_distance:
                    return tp, "take_profit"
            return sl + slippage, "stop_loss"
        if sl_hit:
            return sl + slippage, "stop_loss"
        if tp_hit:
            return tp, "take_profit"
        return None, None

    def _close_trade(
        self,
        symbol: str,
        trades: list[dict[str, float | str]],
        curve: list[dict[str, float]],
        open_trade: dict[str, float | int | pd.Timestamp | str],
        exit_time: pd.Timestamp,
        exit_price: float,
        exit_reason: str,
        equity: float,
        peak: float,
    ) -> tuple[float, float]:
        side = int(open_trade["side"])
        pnl = side * (float(exit_price) - float(open_trade["entry_price"])) * float(open_trade["units"])
        pnl -= float(open_trade["commission"])
        equity += pnl
        peak = max(peak, equity)
        drawdown = (peak - equity) / peak if peak else 0.0
        trade_record = {
            "symbol": symbol,
            "entry_time": open_trade["entry_time"],
            "exit_time": exit_time,
            "side": "BUY" if side > 0 else "SELL",
            "entry_price": float(open_trade["entry_price"]),
            "exit_price": float(exit_price),
            "stop_loss": float(open_trade["initial_sl"]),
            "take_profit": float(open_trade["initial_tp"]),
            "lot_size": float(open_trade["lot_size"]),
            "units": float(open_trade["units"]),
            "entry_spread_points": float(open_trade.get("entry_spread_points", 0.0)),
            "commission": float(open_trade["commission"]),
            "pnl": pnl,
            "equity": equity,
            "exit_reason": exit_reason,
        }
        entry_context = open_trade.get("entry_context", {})
        if isinstance(entry_context, dict):
            trade_record.update(entry_context)
        trades.append(trade_record)
        curve.append({"time": exit_time, "equity": equity, "drawdown": drawdown})
        trade_day = exit_time.date() if hasattr(exit_time, "date") else None
        if trade_day is not None:
            self.risk_manager.record_trade_result(trade_day, pnl)
        return equity, peak

    def _simulate(self, symbol: str, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        equity = self.initial_equity
        peak = equity
        self.risk_manager.reset_state(starting_equity=self.initial_equity)
        trades: list[dict[str, float | str]] = []
        curve: list[dict[str, float]] = [{"time": frame.index[0], "equity": equity, "drawdown": 0.0}]
        open_trade: dict[str, float | int | pd.Timestamp | str] | None = None
        ai_exit_enabled = bool(getattr(self.signal_engine.layer_toggles, "enable_ai_exit_layer", False))
        ai_exit_entry_gate_enabled = bool(getattr(self.risk_manager, "ai_exit_entry_gate_enabled", True))
        ai_exit_close_management_enabled = bool(getattr(self.risk_manager, "ai_exit_close_management_enabled", True))

        for i in range(1, len(frame)):
            signal_row = frame.iloc[i - 1]
            bar = frame.iloc[i]
            bar_time = frame.index[i]
            trade_day = bar_time.date()
            prices = self._bar_prices(bar)
            self.risk_manager.equity_protection_reason(equity)
            peak = max(peak, self.risk_manager.peak_equity)

            if open_trade is not None:
                side = int(open_trade["side"])
                signal = int(signal_row["final_signal"])
                close_reason = ""
                if self.close_on_flat_signal and signal == 0:
                    close_reason = "flat_signal"
                elif signal != 0 and signal != side:
                    close_reason = "signal_flip"
                if close_reason:
                    market_exit = prices["bid_open"] - self._slippage_price() if side > 0 else prices["ask_open"] + self._slippage_price()
                    equity, peak = self._close_trade(
                        symbol=symbol,
                        trades=trades,
                        curve=curve,
                        open_trade=open_trade,
                        exit_time=bar_time,
                        exit_price=market_exit,
                        exit_reason=close_reason,
                        equity=equity,
                        peak=peak,
                    )
                    open_trade = None
                else:
                    market_price = prices["bid_open"] if side > 0 else prices["ask_open"]
                    hold_probability = (
                        float(signal_row.get("ai_exit_buy_hold_probability", 0.5))
                        if side > 0
                        else float(signal_row.get("ai_exit_sell_hold_probability", 0.5))
                    )
                    profit_atr = 0.0
                    if float(signal_row["atr"]) > 0:
                        profit_atr = side * (market_price - float(open_trade["entry_price"])) / float(signal_row["atr"])
                    if (
                        ai_exit_enabled
                        and ai_exit_close_management_enabled
                        and
                        float(getattr(self.risk_manager, "ai_exit_close_threshold", 0.0) or 0.0) > 0
                        and hold_probability < float(getattr(self.risk_manager, "ai_exit_close_threshold", 0.42) or 0.42)
                        and (
                            profit_atr >= float(getattr(self.risk_manager, "ai_exit_min_profit_atr", 0.25) or 0.25)
                            or hold_probability < float(getattr(self.risk_manager, "ai_exit_force_close_threshold", 0.25) or 0.25)
                            or signal == 0
                        )
                    ):
                        market_exit = prices["bid_open"] - self._slippage_price() if side > 0 else prices["ask_open"] + self._slippage_price()
                        equity, peak = self._close_trade(
                            symbol=symbol,
                            trades=trades,
                            curve=curve,
                            open_trade=open_trade,
                            exit_time=bar_time,
                            exit_price=market_exit,
                            exit_reason="ai_exit",
                            equity=equity,
                            peak=peak,
                        )
                        self.risk_manager.equity_protection_reason(equity)
                        peak = max(peak, self.risk_manager.peak_equity)
                        open_trade = None
                        curve.append({"time": bar_time, "equity": equity, "drawdown": (peak - equity) / peak if peak else 0.0})
                        continue
                    trailing = self.risk_manager.trailing_stop(
                        side,
                        float(open_trade["entry_price"]),
                        market_price,
                        float(open_trade["sl"]),
                        float(signal_row["atr"]),
                        model_profile=str(signal_row.get("model_profile", "default")),
                        model_confidence=float(signal_row.get("model_confidence", 0.5)),
                    )
                    dynamic_tp = self.risk_manager.dynamic_take_profit(
                        side=side,
                        market_price=market_price,
                        entry_price=float(open_trade["entry_price"]),
                        current_tp=float(open_trade["tp"]),
                        atr=float(signal_row["atr"]),
                        regime=str(signal_row["market_regime"]),
                        signal_strength=float(signal_row["signal_strength"]),
                        model_profile=str(signal_row.get("model_profile", "default")),
                        model_confidence=float(signal_row.get("model_confidence", 0.5)),
                    )
                    open_trade["sl"] = trailing
                    open_trade["tp"] = dynamic_tp
                    exit_price, exit_reason = self._resolve_intrabar_exit(open_trade, prices)
                    if exit_price is not None:
                        equity, peak = self._close_trade(
                            symbol=symbol,
                            trades=trades,
                            curve=curve,
                            open_trade=open_trade,
                            exit_time=bar_time,
                            exit_price=float(exit_price),
                            exit_reason=str(exit_reason),
                            equity=equity,
                            peak=peak,
                        )
                        self.risk_manager.equity_protection_reason(equity)
                        peak = max(peak, self.risk_manager.peak_equity)
                        open_trade = None

            if open_trade is None:
                signal = int(signal_row["final_signal"])
                model_profile = str(signal_row.get("model_profile", "default"))
                model_confidence = float(signal_row.get("model_confidence", 0.5))
                model_agreement = float(signal_row.get("model_agreement", 0.5))
                can_trade, _ = self.risk_manager.can_trade(equity=equity, current_day=trade_day)
                entry_confidence_threshold = max(float(getattr(self.risk_manager, "entry_confidence_threshold", 0.18) or 0.18), 0.0)
                ai_exit_entry_hold_threshold = max(float(getattr(self.risk_manager, "ai_exit_entry_hold_threshold", 0.52) or 0.52), 0.0)
                raw_ai_exit_entry_filter_active = signal_row.get("ai_exit_entry_filter_active", False)
                if isinstance(raw_ai_exit_entry_filter_active, str):
                    ai_exit_entry_filter_active = raw_ai_exit_entry_filter_active.strip().lower() in {"1", "true", "yes", "on"}
                else:
                    ai_exit_entry_filter_active = bool(raw_ai_exit_entry_filter_active)
                entry_hold_probability = (
                    float(signal_row.get("ai_exit_buy_hold_probability", 0.5))
                    if signal > 0
                    else float(signal_row.get("ai_exit_sell_hold_probability", 0.5))
                )
                if (
                    signal != 0
                    and not pd.isna(signal_row["atr"])
                    and float(signal_row["atr"]) > 0
                    and can_trade
                    and not (model_confidence < entry_confidence_threshold)
                    and not (
                        ai_exit_enabled
                        and ai_exit_entry_gate_enabled
                        and ai_exit_entry_filter_active
                        and entry_hold_probability < ai_exit_entry_hold_threshold
                    )
                ):
                    entry_price = prices["ask_open"] + self._slippage_price() if signal > 0 else prices["bid_open"] - self._slippage_price()
                    protection = self.risk_manager.initial_protection(
                        signal,
                        entry_price,
                        float(signal_row["atr"]),
                        str(signal_row["market_regime"]),
                        model_profile=model_profile,
                        model_confidence=model_confidence,
                        model_agreement=model_agreement,
                    )
                    stop_distance = abs(entry_price - protection.stop_loss)
                    if stop_distance > 0:
                        if self.lot_mode == "fixed":
                            lot_size = self.fixed_lot
                            units = lot_size * self.contract_size
                        else:
                            risk_multiplier = self._risk_multiplier_from_row(
                                signal_row,
                                model_profile=model_profile,
                                model_confidence=model_confidence,
                                model_agreement=model_agreement,
                            )
                            if self.symbol_info is not None:
                                lot_size = self.risk_manager.calculate_position_size(
                                    balance=equity,
                                    symbol_info=self.symbol_info,
                                    entry_price=entry_price,
                                    stop_loss=protection.stop_loss,
                                    risk_multiplier=risk_multiplier,
                                )
                                units = lot_size * self.contract_size
                            else:
                                risk_amount = equity * self.risk_manager.risk_per_trade * max(0.10, float(risk_multiplier))
                                units = risk_amount / stop_distance
                                lot_size = units / self.contract_size if self.contract_size > 0 else 0.0
                        commission = lot_size * self.commission_per_lot
                        if (
                            not np.isfinite(lot_size)
                            or not np.isfinite(units)
                            or float(lot_size) <= 0.0
                            or float(units) <= 0.0
                            or not np.isfinite(float(protection.stop_loss))
                            or not np.isfinite(float(protection.take_profit))
                            or float(protection.stop_loss) == 0.0
                            or float(protection.take_profit) == 0.0
                        ):
                            continue
                        open_trade = {
                            "entry_time": bar_time,
                            "entry_price": entry_price,
                            "side": signal,
                            "sl": protection.stop_loss,
                            "tp": protection.take_profit,
                            "initial_sl": protection.stop_loss,
                            "initial_tp": protection.take_profit,
                            "lot_size": lot_size,
                            "units": units,
                            "commission": commission,
                            "entry_spread_points": prices["spread"] / self.point_size if self.point_size > 0 else 0.0,
                            "entry_context": self._entry_context(signal_row),
                        }
                        self.risk_manager.register_trade(trade_day)
                        exit_price, exit_reason = self._resolve_intrabar_exit(open_trade, prices)
                        if exit_price is not None:
                            equity, peak = self._close_trade(
                                symbol=symbol,
                                trades=trades,
                                curve=curve,
                                open_trade=open_trade,
                                exit_time=bar_time,
                                exit_price=float(exit_price),
                                exit_reason=str(exit_reason),
                                equity=equity,
                                peak=peak,
                            )
                            self.risk_manager.equity_protection_reason(equity)
                            peak = max(peak, self.risk_manager.peak_equity)
                            open_trade = None

            curve.append({"time": bar_time, "equity": equity, "drawdown": (peak - equity) / peak if peak else 0.0})

        if open_trade is not None and self.close_open_positions_at_end:
            last_bar = frame.iloc[-1]
            prices = self._bar_prices(last_bar)
            side = int(open_trade["side"])
            final_exit = prices["bid_close"] - self._slippage_price() if side > 0 else prices["ask_close"] + self._slippage_price()
            equity, peak = self._close_trade(
                symbol=symbol,
                trades=trades,
                curve=curve,
                open_trade=open_trade,
                exit_time=frame.index[-1],
                exit_price=final_exit,
                exit_reason="end_of_test",
                equity=equity,
                peak=peak,
            )
            self.risk_manager.equity_protection_reason(equity)
            peak = max(peak, self.risk_manager.peak_equity)

        trades_df = pd.DataFrame(trades)
        equity_curve = pd.DataFrame(curve).drop_duplicates(subset=["time"]).set_index("time")
        return trades_df, equity_curve

    def _prepare_execution_frame(self, execution_df: pd.DataFrame | None) -> pd.DataFrame | None:
        if execution_df is None or execution_df.empty:
            return None
        frame = execution_df.copy()
        required = {"open", "high", "low", "close"}
        if not required.issubset(set(frame.columns)):
            tick_columns = {"bid", "ask"}
            if tick_columns.issubset(set(frame.columns)):
                bid = pd.to_numeric(frame["bid"], errors="coerce").astype(float)
                ask = pd.to_numeric(frame["ask"], errors="coerce").astype(float)
                last = pd.to_numeric(frame.get("last", bid), errors="coerce").astype(float)
                bid = bid.where(bid > 0.0, last.where(last > 0.0, ask))
                ask = ask.where(ask > 0.0, bid)
                if self.point_size > 0:
                    spread_points = (ask - bid).abs() / self.point_size
                else:
                    spread_points = pd.Series(0.0, index=frame.index, dtype=float)
                if "time_msc" in frame.columns:
                    frame.index = pd.to_datetime(pd.to_numeric(frame["time_msc"], errors="coerce"), unit="ms", utc=True)
                elif "time" in frame.columns:
                    frame.index = pd.to_datetime(frame["time"], utc=True, errors="coerce")
                frame["open"] = bid
                frame["high"] = bid
                frame["low"] = bid
                frame["close"] = bid
                frame["spread"] = spread_points.fillna(0.0)
            else:
                self.logger.warning("Execution replay disabled: execution frame misses OHLC or bid/ask tick columns")
                return None
        if not isinstance(frame.index, pd.DatetimeIndex):
            if "time" in frame.columns:
                frame.index = pd.to_datetime(frame["time"], utc=True, errors="coerce")
            else:
                self.logger.warning("Execution replay disabled: execution frame has no datetime index")
                return None
        frame.index = pd.to_datetime(frame.index, utc=True)
        frame = frame.sort_index()
        frame = frame[~frame.index.isna()]
        price_columns = ["open", "high", "low", "close"]
        for column in price_columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame = frame.dropna(subset=price_columns)
        if not str(self.execution_timeframe).strip().upper().startswith("TICK"):
            frame = frame[~frame.index.duplicated(keep="last")]
        return frame

    def _fallback_execution_bar(self, frame: pd.DataFrame, index: int) -> pd.DataFrame:
        fallback = frame.iloc[[index]].copy()
        fallback.index = pd.to_datetime(fallback.index, utc=True)
        return fallback

    def _open_replay_trade(
        self,
        signal_row: pd.Series,
        prices: dict[str, float],
        trade_day: date,
        equity: float,
    ) -> dict[str, float | int | pd.Timestamp | str] | None:
        signal = int(signal_row["final_signal"])
        model_profile = str(signal_row.get("model_profile", "default"))
        model_confidence = float(signal_row.get("model_confidence", 0.5))
        model_agreement = float(signal_row.get("model_agreement", 0.5))
        can_trade, _ = self.risk_manager.can_trade(equity=equity, current_day=trade_day)
        entry_confidence_threshold = max(float(getattr(self.risk_manager, "entry_confidence_threshold", 0.18) or 0.18), 0.0)
        ai_exit_enabled = bool(getattr(self.signal_engine.layer_toggles, "enable_ai_exit_layer", False))
        ai_exit_entry_gate_enabled = bool(getattr(self.risk_manager, "ai_exit_entry_gate_enabled", True))
        ai_exit_entry_hold_threshold = max(float(getattr(self.risk_manager, "ai_exit_entry_hold_threshold", 0.52) or 0.52), 0.0)
        raw_ai_exit_entry_filter_active = signal_row.get("ai_exit_entry_filter_active", False)
        if isinstance(raw_ai_exit_entry_filter_active, str):
            ai_exit_entry_filter_active = raw_ai_exit_entry_filter_active.strip().lower() in {"1", "true", "yes", "on"}
        else:
            ai_exit_entry_filter_active = bool(raw_ai_exit_entry_filter_active)
        entry_hold_probability = (
            float(signal_row.get("ai_exit_buy_hold_probability", 0.5))
            if signal > 0
            else float(signal_row.get("ai_exit_sell_hold_probability", 0.5))
        )
        if (
            signal == 0
            or pd.isna(signal_row["atr"])
            or float(signal_row["atr"]) <= 0
            or not can_trade
            or model_confidence < entry_confidence_threshold
            or (
                ai_exit_enabled
                and ai_exit_entry_gate_enabled
                and ai_exit_entry_filter_active
                and entry_hold_probability < ai_exit_entry_hold_threshold
            )
        ):
            return None

        entry_price = prices["ask_open"] + self._slippage_price() if signal > 0 else prices["bid_open"] - self._slippage_price()
        if not np.isfinite(entry_price):
            return None
        protection = self.risk_manager.initial_protection(
            signal,
            entry_price,
            float(signal_row["atr"]),
            str(signal_row["market_regime"]),
            model_profile=model_profile,
            model_confidence=model_confidence,
            model_agreement=model_agreement,
        )
        stop_distance = abs(entry_price - protection.stop_loss)
        if not np.isfinite(stop_distance) or stop_distance <= 0:
            return None

        if self.lot_mode == "fixed":
            lot_size = self.fixed_lot
            units = lot_size * self.contract_size
        else:
            risk_multiplier = self._risk_multiplier_from_row(
                signal_row,
                model_profile=model_profile,
                model_confidence=model_confidence,
                model_agreement=model_agreement,
            )
            if self.symbol_info is not None:
                lot_size = self.risk_manager.calculate_position_size(
                    balance=equity,
                    symbol_info=self.symbol_info,
                    entry_price=entry_price,
                    stop_loss=protection.stop_loss,
                    risk_multiplier=risk_multiplier,
                )
                units = lot_size * self.contract_size
            else:
                risk_amount = equity * self.risk_manager.risk_per_trade * max(0.10, float(risk_multiplier))
                units = risk_amount / stop_distance
                lot_size = units / self.contract_size if self.contract_size > 0 else 0.0

        if (
            not np.isfinite(lot_size)
            or not np.isfinite(units)
            or float(lot_size) <= 0.0
            or float(units) <= 0.0
            or not np.isfinite(float(protection.stop_loss))
            or not np.isfinite(float(protection.take_profit))
            or float(protection.stop_loss) == 0.0
            or float(protection.take_profit) == 0.0
        ):
            return None

        self.risk_manager.register_trade(trade_day)
        return {
            "entry_time": pd.NaT,
            "entry_price": entry_price,
            "side": signal,
            "sl": protection.stop_loss,
            "tp": protection.take_profit,
            "initial_sl": protection.stop_loss,
            "initial_tp": protection.take_profit,
            "lot_size": lot_size,
            "units": units,
            "commission": lot_size * self.commission_per_lot,
            "entry_spread_points": prices["spread"] / self.point_size if self.point_size > 0 else 0.0,
            "entry_context": self._entry_context(signal_row),
        }

    def _manage_replay_trade(
        self,
        symbol: str,
        signal_row: pd.Series,
        prices: dict[str, float],
        bar_time: pd.Timestamp,
        trades: list[dict[str, float | str]],
        curve: list[dict[str, float]],
        open_trade: dict[str, float | int | pd.Timestamp | str],
        equity: float,
        peak: float,
    ) -> tuple[dict[str, float | int | pd.Timestamp | str] | None, float, float]:
        ai_exit_enabled = bool(getattr(self.signal_engine.layer_toggles, "enable_ai_exit_layer", False))
        ai_exit_close_management_enabled = bool(getattr(self.risk_manager, "ai_exit_close_management_enabled", True))
        side = int(open_trade["side"])
        signal = int(signal_row["final_signal"])
        close_reason = ""
        if self.close_on_flat_signal and signal == 0:
            close_reason = "flat_signal"
        elif signal != 0 and signal != side:
            close_reason = "signal_flip"
        if close_reason:
            market_exit = prices["bid_open"] - self._slippage_price() if side > 0 else prices["ask_open"] + self._slippage_price()
            equity, peak = self._close_trade(
                symbol=symbol,
                trades=trades,
                curve=curve,
                open_trade=open_trade,
                exit_time=bar_time,
                exit_price=market_exit,
                exit_reason=close_reason,
                equity=equity,
                peak=peak,
            )
            return None, equity, peak

        market_price = prices["bid_open"] if side > 0 else prices["ask_open"]
        hold_probability = (
            float(signal_row.get("ai_exit_buy_hold_probability", 0.5))
            if side > 0
            else float(signal_row.get("ai_exit_sell_hold_probability", 0.5))
        )
        profit_atr = 0.0
        if float(signal_row["atr"]) > 0:
            profit_atr = side * (market_price - float(open_trade["entry_price"])) / float(signal_row["atr"])
        if (
            ai_exit_enabled
            and ai_exit_close_management_enabled
            and float(getattr(self.risk_manager, "ai_exit_close_threshold", 0.0) or 0.0) > 0
            and hold_probability < float(getattr(self.risk_manager, "ai_exit_close_threshold", 0.42) or 0.42)
            and (
                profit_atr >= float(getattr(self.risk_manager, "ai_exit_min_profit_atr", 0.25) or 0.25)
                or hold_probability < float(getattr(self.risk_manager, "ai_exit_force_close_threshold", 0.25) or 0.25)
                or signal == 0
            )
        ):
            market_exit = prices["bid_open"] - self._slippage_price() if side > 0 else prices["ask_open"] + self._slippage_price()
            equity, peak = self._close_trade(
                symbol=symbol,
                trades=trades,
                curve=curve,
                open_trade=open_trade,
                exit_time=bar_time,
                exit_price=market_exit,
                exit_reason="ai_exit",
                equity=equity,
                peak=peak,
            )
            return None, equity, peak

        open_trade["sl"] = self.risk_manager.trailing_stop(
            side,
            float(open_trade["entry_price"]),
            market_price,
            float(open_trade["sl"]),
            float(signal_row["atr"]),
            model_profile=str(signal_row.get("model_profile", "default")),
            model_confidence=float(signal_row.get("model_confidence", 0.5)),
        )
        open_trade["tp"] = self.risk_manager.dynamic_take_profit(
            side=side,
            market_price=market_price,
            entry_price=float(open_trade["entry_price"]),
            current_tp=float(open_trade["tp"]),
            atr=float(signal_row["atr"]),
            regime=str(signal_row["market_regime"]),
            signal_strength=float(signal_row["signal_strength"]),
            model_profile=str(signal_row.get("model_profile", "default")),
            model_confidence=float(signal_row.get("model_confidence", 0.5)),
        )
        exit_price, exit_reason = self._resolve_intrabar_exit(open_trade, prices)
        if exit_price is not None:
            equity, peak = self._close_trade(
                symbol=symbol,
                trades=trades,
                curve=curve,
                open_trade=open_trade,
                exit_time=bar_time,
                exit_price=float(exit_price),
                exit_reason=str(exit_reason),
                equity=equity,
                peak=peak,
            )
            return None, equity, peak
        return open_trade, equity, peak

    def _simulate_execution_replay(
        self,
        symbol: str,
        frame: pd.DataFrame,
        execution_frame: pd.DataFrame,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        if frame.empty:
            return pd.DataFrame(), pd.DataFrame(columns=["equity", "drawdown"])

        equity = self.initial_equity
        peak = equity
        self.risk_manager.reset_state(starting_equity=self.initial_equity)
        trades: list[dict[str, float | str]] = []
        curve: list[dict[str, float]] = [{"time": frame.index[0], "equity": equity, "drawdown": 0.0}]
        open_trade: dict[str, float | int | pd.Timestamp | str] | None = None

        for i in range(1, len(frame)):
            signal_row = frame.iloc[i - 1]
            interval_start = pd.Timestamp(frame.index[i])
            interval_end = pd.Timestamp(frame.index[i + 1]) if i + 1 < len(frame) else execution_frame.index.max() + pd.Timedelta(microseconds=1)
            replay_slice = execution_frame[(execution_frame.index >= interval_start) & (execution_frame.index < interval_end)]
            if replay_slice.empty:
                replay_slice = self._fallback_execution_bar(frame, i)
            entry_attempted = open_trade is not None
            for bar_time, bar in replay_slice.iterrows():
                trade_day = pd.Timestamp(bar_time).date()
                prices = self._bar_prices(bar)
                self.risk_manager.equity_protection_reason(equity)
                peak = max(peak, self.risk_manager.peak_equity)

                if open_trade is not None:
                    open_trade, equity, peak = self._manage_replay_trade(
                        symbol=symbol,
                        signal_row=signal_row,
                        prices=prices,
                        bar_time=pd.Timestamp(bar_time),
                        trades=trades,
                        curve=curve,
                        open_trade=open_trade,
                        equity=equity,
                        peak=peak,
                    )
                    self.risk_manager.equity_protection_reason(equity)
                    peak = max(peak, self.risk_manager.peak_equity)

                if open_trade is None and not entry_attempted:
                    entry_attempted = True
                    open_trade = self._open_replay_trade(
                        signal_row=signal_row,
                        prices=prices,
                        trade_day=trade_day,
                        equity=equity,
                    )
                    if open_trade is not None:
                        open_trade["entry_time"] = pd.Timestamp(bar_time)
                        exit_price, exit_reason = self._resolve_intrabar_exit(open_trade, prices)
                        if exit_price is not None:
                            equity, peak = self._close_trade(
                                symbol=symbol,
                                trades=trades,
                                curve=curve,
                                open_trade=open_trade,
                                exit_time=pd.Timestamp(bar_time),
                                exit_price=float(exit_price),
                                exit_reason=str(exit_reason),
                                equity=equity,
                                peak=peak,
                            )
                            self.risk_manager.equity_protection_reason(equity)
                            peak = max(peak, self.risk_manager.peak_equity)
                            open_trade = None

                curve.append({"time": pd.Timestamp(bar_time), "equity": equity, "drawdown": (peak - equity) / peak if peak else 0.0})

        if open_trade is not None and self.close_open_positions_at_end:
            last_bar = execution_frame.iloc[-1] if not execution_frame.empty else frame.iloc[-1]
            prices = self._bar_prices(last_bar)
            side = int(open_trade["side"])
            final_exit = prices["bid_close"] - self._slippage_price() if side > 0 else prices["ask_close"] + self._slippage_price()
            final_time = execution_frame.index[-1] if not execution_frame.empty else frame.index[-1]
            equity, peak = self._close_trade(
                symbol=symbol,
                trades=trades,
                curve=curve,
                open_trade=open_trade,
                exit_time=pd.Timestamp(final_time),
                exit_price=final_exit,
                exit_reason="end_of_test",
                equity=equity,
                peak=peak,
            )
            self.risk_manager.equity_protection_reason(equity)
            peak = max(peak, self.risk_manager.peak_equity)

        trades_df = pd.DataFrame(trades)
        equity_curve = pd.DataFrame(curve).drop_duplicates(subset=["time"]).set_index("time")
        return trades_df, equity_curve

    def _vectorbt_size_series(self, frame: pd.DataFrame) -> pd.Series:
        if self.lot_mode == "fixed":
            units = max(float(self.fixed_lot), 0.0) * float(self.contract_size)
            return pd.Series(units, index=frame.index, dtype=float)
        atr = pd.to_numeric(frame.get("atr"), errors="coerce").replace(0.0, np.nan)
        stop_distance = (atr * max(float(getattr(self.risk_manager, "atr_stop_multiple", 1.8) or 1.8), 0.1)).abs()
        if "school_risk_multiplier" in frame.columns:
            risk_multiplier = pd.to_numeric(frame["school_risk_multiplier"], errors="coerce").fillna(1.0).clip(0.05, 2.0)
        else:
            risk_multiplier = pd.Series(1.0, index=frame.index, dtype=float)
        risk_amount = float(self.initial_equity) * float(self.risk_manager.risk_per_trade) * risk_multiplier
        units = (risk_amount / stop_distance).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        return units.clip(lower=0.0)

    def _simulate_vectorbt(self, symbol: str, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        import vectorbt as vbt

        if frame.empty:
            return pd.DataFrame(), pd.DataFrame(columns=["equity", "drawdown"])
        signal = pd.to_numeric(frame.get("final_signal"), errors="coerce").fillna(0).astype(int).shift(1).fillna(0).astype(int)
        close = pd.to_numeric(frame["close"], errors="coerce").astype(float).ffill()  # causal: ffill only (no look-ahead bfill)
        entries = (signal > 0) & (signal.shift(1).fillna(0) <= 0)
        exits = ((signal <= 0) if self.close_on_flat_signal else (signal < 0)) & (signal.shift(1).fillna(0) > 0)
        short_entries = (signal < 0) & (signal.shift(1).fillna(0) >= 0)
        short_exits = ((signal >= 0) if self.close_on_flat_signal else (signal > 0)) & (signal.shift(1).fillna(0) < 0)
        size = self._vectorbt_size_series(frame).replace([np.inf, -np.inf], np.nan).fillna(0.0)

        portfolio = vbt.Portfolio.from_signals(
            close=close,
            entries=entries,
            exits=exits,
            short_entries=short_entries,
            short_exits=short_exits,
            init_cash=float(self.initial_equity),
            size=size,
            size_type="amount",
            fees=0.0,
            slippage=0.0,
            freq=None,
        )
        equity = portfolio.value().rename("equity").astype(float)
        peak = equity.cummax().replace(0.0, np.nan)
        equity_curve = pd.DataFrame({"equity": equity, "drawdown": ((peak - equity) / peak).fillna(0.0)}, index=equity.index)

        records = portfolio.trades.records_readable
        trades: list[dict[str, float | str]] = []
        running_equity = float(self.initial_equity)
        for _, record in records.iterrows():
            pnl = float(record.get("PnL", 0.0) or 0.0)
            running_equity += pnl
            size_value = float(record.get("Size", 0.0) or 0.0)
            trades.append(
                {
                    "symbol": symbol,
                    "entry_time": record.get("Entry Timestamp"),
                    "exit_time": record.get("Exit Timestamp"),
                    "side": "BUY" if str(record.get("Direction", "")).lower() == "long" else "SELL",
                    "entry_price": float(record.get("Avg Entry Price", 0.0) or 0.0),
                    "exit_price": float(record.get("Avg Exit Price", 0.0) or 0.0),
                    "stop_loss": 0.0,
                    "take_profit": 0.0,
                    "lot_size": size_value / float(self.contract_size) if self.contract_size > 0 else 0.0,
                    "units": size_value,
                    "entry_spread_points": 0.0,
                    "commission": float(record.get("Entry Fees", 0.0) or 0.0) + float(record.get("Exit Fees", 0.0) or 0.0),
                    "pnl": pnl,
                    "equity": running_equity,
                    "exit_reason": f"vectorbt_{str(record.get('Status', 'closed')).lower()}",
                }
            )
        return pd.DataFrame(trades), equity_curve

    def _signal_replay_trades(self, symbol: str, frame: pd.DataFrame, prefix: str) -> pd.DataFrame:
        signal = pd.to_numeric(frame.get("final_signal"), errors="coerce").fillna(0).astype(int).shift(1).fillna(0).astype(int)
        close = pd.to_numeric(frame["close"], errors="coerce").astype(float).ffill()
        high = pd.to_numeric(frame.get("high", frame.get("close")), errors="coerce").astype(float).ffill()
        low = pd.to_numeric(frame.get("low", frame.get("close")), errors="coerce").astype(float).ffill()
        atr = pd.to_numeric(frame.get("atr"), errors="coerce").astype(float).ffill().fillna(0.0)
        market_regime = frame.get("market_regime", pd.Series("neutral", index=frame.index)).fillna("neutral")
        model_confidence_s = pd.to_numeric(frame.get("model_confidence", 0.5), errors="coerce").fillna(0.5)
        model_agreement_s = pd.to_numeric(frame.get("model_agreement", 0.5), errors="coerce").fillna(0.5)
        model_profile_s = frame.get("model_profile", pd.Series("default", index=frame.index)).fillna("default")
        size = self._vectorbt_size_series(frame).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        trades: list[dict[str, float | str]] = []
        open_trade: dict[str, float | int | pd.Timestamp] | None = None
        equity = float(self.initial_equity)
        for timestamp, signal_value in signal.items():
            side = int(signal_value)
            price = float(close.loc[timestamp])
            bar_high = float(high.loc[timestamp]) if timestamp in high.index else price
            bar_low = float(low.loc[timestamp]) if timestamp in low.index else price
            if open_trade is not None:
                trade_side = int(open_trade["side"])
                sl = float(open_trade.get("sl", 0.0))
                tp = float(open_trade.get("tp", 0.0))
                exit_price = None
                exit_reason = None
                if trade_side > 0:
                    if sl > 0 and bar_low <= sl:
                        exit_price = sl
                        exit_reason = "stop_loss"
                    elif tp > 0 and bar_high >= tp:
                        exit_price = tp
                        exit_reason = "take_profit"
                else:
                    if sl > 0 and bar_high >= sl:
                        exit_price = sl
                        exit_reason = "stop_loss"
                    elif tp > 0 and bar_low <= tp:
                        exit_price = tp
                        exit_reason = "take_profit"
                if exit_price is not None:
                    pnl = trade_side * (exit_price - float(open_trade["entry_price"])) * float(open_trade["units"])
                    equity += pnl
                    trade_record = {
                        "symbol": symbol,
                        "entry_time": open_trade["entry_time"],
                        "exit_time": timestamp,
                        "side": "BUY" if trade_side > 0 else "SELL",
                        "entry_price": float(open_trade["entry_price"]),
                        "exit_price": exit_price,
                        "stop_loss": float(open_trade.get("sl", 0.0)),
                        "take_profit": float(open_trade.get("tp", 0.0)),
                        "lot_size": float(open_trade["units"]) / float(self.contract_size) if self.contract_size > 0 else 0.0,
                        "units": float(open_trade["units"]),
                        "entry_spread_points": 0.0,
                        "commission": 0.0,
                        "pnl": pnl,
                        "equity": equity,
                        "exit_reason": f"{prefix}_{exit_reason}",
                    }
                    entry_context = open_trade.get("entry_context", {})
                    if isinstance(entry_context, dict):
                        trade_record.update(entry_context)
                    trades.append(trade_record)
                    open_trade = None
            if open_trade is not None:
                should_close_flat = self.close_on_flat_signal and side == 0
                should_close_flip = side != 0 and side != int(open_trade["side"])
                if should_close_flat or should_close_flip:
                    trade_side = int(open_trade["side"])
                    pnl = trade_side * (price - float(open_trade["entry_price"])) * float(open_trade["units"])
                    equity += pnl
                    trade_record = {
                        "symbol": symbol,
                        "entry_time": open_trade["entry_time"],
                        "exit_time": timestamp,
                        "side": "BUY" if trade_side > 0 else "SELL",
                        "entry_price": float(open_trade["entry_price"]),
                        "exit_price": price,
                        "stop_loss": float(open_trade.get("sl", 0.0)),
                        "take_profit": float(open_trade.get("tp", 0.0)),
                        "lot_size": float(open_trade["units"]) / float(self.contract_size) if self.contract_size > 0 else 0.0,
                        "units": float(open_trade["units"]),
                        "entry_spread_points": 0.0,
                        "commission": 0.0,
                        "pnl": pnl,
                        "equity": equity,
                        "exit_reason": f"{prefix}_signal_exit",
                    }
                    entry_context = open_trade.get("entry_context", {})
                    if isinstance(entry_context, dict):
                        trade_record.update(entry_context)
                    trades.append(trade_record)
                    open_trade = None
            if open_trade is None and side != 0:
                bar_atr = float(atr.loc[timestamp]) if timestamp in atr.index else 0.0
                entry_price = price
                sl_val = 0.0
                tp_val = 0.0
                if bar_atr > 0:
                    try:
                        protection = self.risk_manager.initial_protection(
                            side,
                            entry_price,
                            bar_atr,
                            str(market_regime.loc[timestamp]) if timestamp in market_regime.index else "neutral",
                            model_profile=str(model_profile_s.loc[timestamp]) if timestamp in model_profile_s.index else "default",
                            model_confidence=float(model_confidence_s.loc[timestamp]) if timestamp in model_confidence_s.index else 0.5,
                            model_agreement=float(model_agreement_s.loc[timestamp]) if timestamp in model_agreement_s.index else 0.5,
                        )
                        sl_val = float(protection.stop_loss)
                        tp_val = float(protection.take_profit)
                    except Exception:
                        pass
                open_trade = {
                    "entry_time": timestamp,
                    "entry_price": entry_price,
                    "side": side,
                    "units": float(size.loc[timestamp]),
                    "sl": sl_val,
                    "tp": tp_val,
                    "entry_context": self._entry_context(frame.loc[timestamp] if timestamp in frame.index else None),
                }
            if open_trade is not None and self.close_open_positions_at_end and signal.index[-1] == timestamp:
                timestamp = frame.index[-1]
                price = float(close.iloc[-1])
                trade_side = int(open_trade["side"])
                pnl = trade_side * (price - float(open_trade["entry_price"])) * float(open_trade["units"])
                equity += pnl
                trade_record = {
                    "symbol": symbol,
                    "entry_time": open_trade["entry_time"],
                    "exit_time": timestamp,
                    "side": "BUY" if trade_side > 0 else "SELL",
                    "entry_price": float(open_trade["entry_price"]),
                    "exit_price": price,
                    "stop_loss": float(open_trade.get("sl", 0.0)),
                    "take_profit": float(open_trade.get("tp", 0.0)),
                    "lot_size": float(open_trade["units"]) / float(self.contract_size) if self.contract_size > 0 else 0.0,
                    "units": float(open_trade["units"]),
                    "entry_spread_points": 0.0,
                    "commission": 0.0,
                    "pnl": pnl,
                    "equity": equity,
                    "exit_reason": f"{prefix}_end_of_test",
                }
                entry_context = open_trade.get("entry_context", {})
                if isinstance(entry_context, dict):
                    trade_record.update(entry_context)
                trades.append(trade_record)
                open_trade = None
        return pd.DataFrame(trades) if trades else pd.DataFrame()

    def _equity_curve_timestamp(self, value: object) -> pd.Timestamp:
        timestamp = pd.Timestamp(value)
        if timestamp.tzinfo is not None:
            timestamp = timestamp.tz_convert(None)
        return timestamp

    def _equity_curve_from_trades(self, frame: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
        if frame.empty and trades.empty:
            return pd.DataFrame(columns=["equity", "drawdown"])
        points: list[dict[str, float | pd.Timestamp]] = []
        if not frame.empty:
            initial_time = self._equity_curve_timestamp(frame.index[0])
        else:
            raw_initial_time = None
            for column in ("entry_time", "exit_time"):
                if column in trades.columns:
                    candidate = pd.to_datetime(trades[column], utc=True, errors="coerce").dropna()
                    if not candidate.empty:
                        raw_initial_time = candidate.iloc[0]
                        break
            initial_time = self._equity_curve_timestamp(raw_initial_time or pd.Timestamp.utcnow())
        points.append({"time": initial_time, "equity": float(self.initial_equity)})
        if not trades.empty and {"exit_time", "equity"}.issubset(set(trades.columns)):
            ordered = trades.copy()
            ordered["exit_time"] = pd.to_datetime(ordered["exit_time"], utc=True, errors="coerce")
            ordered["equity"] = pd.to_numeric(ordered["equity"], errors="coerce")
            ordered = ordered.dropna(subset=["exit_time", "equity"]).sort_values("exit_time")
            points.extend(
                {"time": self._equity_curve_timestamp(row.exit_time), "equity": float(row.equity)}
                for row in ordered.itertuples(index=False)
            )
        curve = pd.DataFrame(points).drop_duplicates(subset=["time"], keep="last").set_index("time").sort_index()
        peak = curve["equity"].cummax().replace(0.0, np.nan)
        curve["drawdown"] = ((peak - curve["equity"]) / peak).fillna(0.0)
        return curve

    def _simulate_backtrader(self, symbol: str, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        import backtrader as bt

        if frame.empty:
            return pd.DataFrame(), pd.DataFrame(columns=["equity", "drawdown"])

        data_frame = frame[["open", "high", "low", "close", "volume", "final_signal"]].copy()
        data_frame["openinterest"] = 0
        signal_size = self._vectorbt_size_series(frame)
        data_frame["bt_size"] = signal_size

        class SignalData(bt.feeds.PandasData):
            lines = ("final_signal", "bt_size")
            params = (("final_signal", -1), ("bt_size", -1),)

        class SignalStrategy(bt.Strategy):
            def __init__(self) -> None:
                self.values: list[tuple[pd.Timestamp, float]] = []

            def next(self) -> None:
                timestamp = self.datas[0].datetime.datetime(0)
                signal_value = int(self.datas[0].final_signal[-1]) if len(self.datas[0]) > 1 else 0
                target_size = float(self.datas[0].bt_size[-1]) if len(self.datas[0]) > 1 else 0.0
                if signal_value > 0:
                    self.order_target_size(size=target_size)
                elif signal_value < 0:
                    self.order_target_size(size=-target_size)
                else:
                    self.order_target_size(size=0)
                self.values.append((pd.Timestamp(timestamp), float(self.broker.getvalue())))

        cerebro = bt.Cerebro(stdstats=False)
        cerebro.broker.setcash(float(self.initial_equity))
        cerebro.broker.setcommission(commission=0.0)
        cerebro.adddata(SignalData(dataname=data_frame))
        cerebro.addstrategy(SignalStrategy)
        strategies = cerebro.run()
        strategy = strategies[0]
        value_series = pd.Series(
            [value for _, value in strategy.values],
            index=[timestamp for timestamp, _ in strategy.values],
            dtype=float,
        )
        if value_series.empty:
            value_series = pd.Series(float(self.initial_equity), index=frame.index[:1], dtype=float)
        peak = value_series.cummax().replace(0.0, np.nan)
        equity_curve = pd.DataFrame({"equity": value_series, "drawdown": ((peak - value_series) / peak).fillna(0.0)}, index=value_series.index)
        trades = self._signal_replay_trades(symbol, frame, "backtrader")
        if not trades.empty and equity_curve["equity"].nunique(dropna=True) <= 1:
            # Backtrader can keep broker value flat when we use an external
            # signal-replay sizing path. Use the replay trade equity instead so
            # drawdown and Sharpe reflect the actual simulated trades.
            equity_curve = self._equity_curve_from_trades(frame, trades)
        return trades, equity_curve

    def _stats(self, trades: pd.DataFrame, equity_curve: pd.DataFrame) -> dict[str, float]:
        if trades.empty:
            ending_equity = float(equity_curve["equity"].iloc[-1]) if not equity_curve.empty and "equity" in equity_curve.columns else self.initial_equity
            max_drawdown = float(equity_curve["drawdown"].max()) if not equity_curve.empty and "drawdown" in equity_curve.columns else 0.0
            return {
                "trades": 0.0,
                "win_rate": 0.0,
                "net_pnl": ending_equity - float(self.initial_equity),
                "max_drawdown": max_drawdown,
                "max_drawdown_amount": float(self.initial_equity) * max_drawdown,
                "profit_factor": 0.0,
                "ending_equity": ending_equity,
                "profit_trades": 0.0,
                "loss_trades": 0.0,
                "average_win": 0.0,
                "average_loss": 0.0,
                "expectancy": 0.0,
                "expectancy_pct": 0.0,
                "expectancy_status": "danger",
            }

        gross_profit = trades.loc[trades["pnl"] > 0, "pnl"].sum()
        gross_loss = abs(trades.loc[trades["pnl"] < 0, "pnl"].sum())
        wins = trades.loc[trades["pnl"] > 0, "pnl"]
        losses = trades.loc[trades["pnl"] < 0, "pnl"]
        win_rate = float((trades["pnl"] > 0).mean())
        average_win = float(wins.mean()) if not wins.empty else 0.0
        average_loss = float(abs(losses.mean())) if not losses.empty else 0.0
        expectancy = float(trades["pnl"].mean())
        expectancy_pct = float(expectancy / self.initial_equity) if self.initial_equity else 0.0
        max_drawdown = float(equity_curve["drawdown"].max()) if not equity_curve.empty else 0.0
        max_drawdown_amount = 0.0
        if not equity_curve.empty and "equity" in equity_curve.columns:
            equity = pd.to_numeric(equity_curve["equity"], errors="coerce").dropna()
            if not equity.empty:
                max_drawdown_amount = float((equity.cummax() - equity).max())
        profit_factor = float(gross_profit / gross_loss) if gross_loss else float("inf")
        return {
            "trades": float(len(trades)),
            "win_rate": win_rate,
            "net_pnl": float(trades["pnl"].sum()),
            "max_drawdown": max_drawdown,
            "max_drawdown_amount": max_drawdown_amount,
            "profit_factor": profit_factor,
            "ending_equity": float(trades["equity"].iloc[-1]),
            "profit_trades": float(len(wins)),
            "loss_trades": float(len(losses)),
            "average_win": average_win,
            "average_loss": average_loss,
            "expectancy": expectancy,
            "expectancy_pct": expectancy_pct,
            "expectancy_status": "good" if expectancy > 0 else "danger",
        }

    def _attach_risk_stats(
        self,
        stats: dict[str, object],
        equity_curve: pd.DataFrame,
        *,
        trades: pd.DataFrame | None = None,
        timeframe: str,
    ) -> None:
        result = calculate_annualized_sharpe(equity_curve, timeframe=timeframe)
        source = "bar_equity_curve"
        if result.sharpe_ratio is None and trades is not None and not trades.empty:
            trade_equity_curve = self._equity_curve_from_trades(equity_curve, trades)
            fallback = calculate_annualized_sharpe(trade_equity_curve, timeframe=timeframe)
            if fallback.sharpe_ratio is not None:
                result = fallback
                source = "trade_equity_curve_fallback"
        stats["sharpe_ratio"] = result.sharpe_ratio
        stats["sharpe_status"] = result.status
        stats["sharpe_source"] = source
        stats["sharpe_annualization_factor"] = result.annualization_factor
        stats["sharpe_periods"] = float(result.periods)
        stats["sharpe_reason"] = result.reason
        stats["total_return_pct"] = result.total_return * 100.0
        ratios = calculate_risk_ratios(equity_curve, timeframe=timeframe)
        if ratios.sortino_ratio is None and trades is not None and not trades.empty:
            trade_equity_curve = self._equity_curve_from_trades(equity_curve, trades)
            fallback_ratios = calculate_risk_ratios(trade_equity_curve, timeframe=timeframe)
            if fallback_ratios.sortino_ratio is not None or fallback_ratios.calmar_ratio is not None:
                ratios = fallback_ratios
        stats["sortino_ratio"] = ratios.sortino_ratio
        stats["sortino_status"] = ratios.sortino_status
        stats["calmar_ratio"] = ratios.calmar_ratio
        stats["calmar_status"] = ratios.calmar_status
        stats["annualized_return_pct"] = (ratios.annualized_return * 100.0) if ratios.annualized_return is not None else None
        stats["risk_ratio_reason"] = ratios.reason
        quality = evaluate_backtest_quality(stats, drawdown_ratio=float(stats.get("max_drawdown", 0.0) or 0.0))
        stats["quality_status"] = quality.status
        stats["quality_severity"] = quality.severity
        stats["quality_min_trades"] = float(quality.min_trades)
        stats["quality_reason"] = quality.reason
        stats["quality_recommendation"] = quality.recommendation
        stats["score"] = calculate_backtest_score(stats, initial_deposit=float(self.initial_equity))
