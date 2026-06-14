from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from quantum.contracts import EnsembleDecision


@dataclass(slots=True)
class InstitutionalRiskConfig:
    max_uncertainty: float = 0.34
    min_confidence: float = 0.52
    max_volatility_pressure: float = 1.65
    max_correlation: float = 0.70
    max_symbol_weight: float = 0.35
    max_portfolio_heat: float = 0.06


def apply_decision_risk_overlay(
    decision: EnsembleDecision,
    *,
    volatility_pressure: float = 1.0,
    correlation_pressure: float = 0.0,
    portfolio_heat: float = 0.0,
    config: InstitutionalRiskConfig | None = None,
) -> EnsembleDecision:
    cfg = config or InstitutionalRiskConfig()
    reasons = list(decision.reasons)
    multiplier = float(decision.position_multiplier)
    signal = decision.signal

    if decision.uncertainty > cfg.max_uncertainty:
        multiplier *= 0.25
        reasons.append("risk_overlay_high_uncertainty")
    if decision.confidence < cfg.min_confidence:
        multiplier = 0.0
        signal = "HOLD"
        reasons.append("risk_overlay_low_confidence")
    if volatility_pressure > cfg.max_volatility_pressure:
        multiplier *= 0.35
        reasons.append("risk_overlay_volatility_pressure")
    if correlation_pressure > cfg.max_correlation:
        multiplier *= 0.50
        reasons.append("risk_overlay_correlation_pressure")
    if portfolio_heat > cfg.max_portfolio_heat:
        multiplier = 0.0
        signal = "HOLD"
        reasons.append("risk_overlay_portfolio_heat_cap")

    return EnsembleDecision(
        signal=signal,
        confidence=decision.confidence,
        uncertainty=decision.uncertainty,
        position_multiplier=max(0.0, min(multiplier, 1.0)),
        regime=decision.regime,
        model_weights=dict(decision.model_weights),
        quantiles=dict(decision.quantiles),
        reasons=reasons,
    )


def add_institutional_portfolio_risk_columns(frame: pd.DataFrame, config: object) -> pd.DataFrame:
    if frame.empty:
        return frame
    result = frame.copy()
    close = pd.to_numeric(result.get("close"), errors="coerce")
    returns = close.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    lookback = max(int(getattr(config, "portfolio_correlation_lookback", 96) or 96), 16)
    vol = returns.rolling(lookback, min_periods=max(8, lookback // 4)).std().fillna(0.0)
    baseline_vol = vol.rolling(lookback * 2, min_periods=lookback).median().replace(0.0, np.nan)
    pressure = (vol / baseline_vol).replace([np.inf, -np.inf], np.nan).fillna(1.0)

    confidence_source = result.get(
        "quantum_confidence",
        result.get("model_confidence", result.get("confidence", result.get("signal_confidence"))),
    )
    if isinstance(confidence_source, pd.Series):
        confidence = pd.to_numeric(confidence_source, errors="coerce").reindex(result.index).fillna(0.0)
    else:
        confidence = pd.Series(float(confidence_source or 0.0), index=result.index, dtype=float)
    uncertainty_source = result.get("ensemble_uncertainty", result.get("quantum_uncertainty"))
    if isinstance(uncertainty_source, pd.Series):
        uncertainty = pd.to_numeric(uncertainty_source, errors="coerce").reindex(result.index).fillna(0.0)
    else:
        uncertainty = pd.Series(float(uncertainty_source or 0.0), index=result.index, dtype=float)
    min_conf = float(getattr(config, "quantum_min_trade_confidence", 0.52) or 0.52)
    max_uncertainty = float(getattr(config, "quantum_max_ensemble_uncertainty", 0.34) or 0.34)
    max_pressure = float(getattr(config, "quantum_max_volatility_pressure", 1.65) or 1.65)

    gate = (confidence >= min_conf) & (uncertainty <= max_uncertainty) & (pressure <= max_pressure)
    multiplier = np.where(gate, 1.0, 0.25)
    multiplier = np.where(confidence < min_conf, 0.0, multiplier)

    result["quantum_volatility_pressure"] = pressure.astype(float)
    result["quantum_confidence_gate"] = gate.astype(float)
    result["quantum_risk_multiplier"] = pd.Series(multiplier, index=result.index).astype(float)
    return result


def institutional_quality_gate_payload(status: dict[str, Any], config: object) -> dict[str, Any]:
    validation = dict(status.get("quality_gate_validation", {}) or {})
    feature_contract = dict(status.get("feature_contract", {}) or {})
    quantum_contract = dict(feature_contract.get("institutional_profile", {}) or {})
    errors: list[str] = []
    warnings: list[str] = []
    if quantum_contract and quantum_contract.get("missing_blocks"):
        warnings.append("quantum_feature_blocks_missing:" + ",".join(str(item) for item in quantum_contract.get("missing_blocks", [])))
    if bool(getattr(config, "quantum_require_institutional_contract", True)) and not quantum_contract:
        errors.append("missing_quantum_institutional_contract")
    if validation.get("status") == "failed":
        errors.append("base_quality_gate_failed")
    return {
        "profile": "quantum_institutional_v1",
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
        "base_validation_status": validation.get("status", "unknown"),
        "feature_contract_status": quantum_contract.get("status", "missing") if quantum_contract else "missing",
    }
