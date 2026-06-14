from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class ParityArtifactOrchestrator:
    def __init__(self, app: Any) -> None:
        self.app = app

    def __getattr__(self, name: str) -> Any:
        return getattr(self.app, name)

    def build_label(
        self,
        *,
        symbol: str,
        timeframe: str,
        start_date: str | None,
        end_date: str | None,
        model_status: dict[str, object] | None = None,
    ) -> str:
        start_token = (start_date or "bars").replace("-", "")
        end_token = (end_date or "latest").replace("-", "")
        model_id = str((model_status or {}).get("model_display_id", "") or "").strip()
        model_token = f"{model_id}_" if model_id else ""
        ev_token = "evon" if bool(getattr(self.config, "regime_ev_filter_enabled", False)) else "evoff"
        confidence_threshold = max(0.0, min(float(getattr(self.risk_manager, "entry_confidence_threshold", 0.0) or 0.0), 1.0))
        confidence_token = f"c{int(round(confidence_threshold * 100)):02d}"
        school_token = "schoolrisk_on" if bool(getattr(self.config, "school_risk_multiplier_enabled", False)) else "schoolrisk_off"
        if school_token == "schoolrisk_on":
            residual_q = max(0.0, min(float(getattr(self.config, "school_ev_residual_quantile", 0.50) or 0.50), 1.0))
            cost_stress = max(0.0, float(getattr(self.config, "school_ev_cost_stress_atr", 0.0) or 0.0))
            q_token = f"evq{int(round(residual_q * 100)):02d}"
            cost_token = f"cost{str(round(cost_stress, 4)).replace('.', 'p')}"
            school_token = f"{school_token}_{q_token}_{cost_token}"
        symbol_token = symbol.replace("/", "_").replace(".", "_")
        return f"{model_token}{ev_token}_{confidence_token}_{school_token}_{self.config.stack_family}_{symbol_token}_{timeframe}_{start_token}_{end_token}"

    def write_summary(self, *, mode: str, payload: dict[str, object], label: str) -> str:
        parity_dir = self.root / "outputs" / "parity"
        parity_dir.mkdir(parents=True, exist_ok=True)
        target = parity_dir / f"{mode}_{label}.json"
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return str(target.resolve())
