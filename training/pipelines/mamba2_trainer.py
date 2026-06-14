from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from models.sequence.mamba2_core import Mamba2Core, Mamba2CoreConfig


@dataclass(slots=True)
class Mamba2TrainerConfig:
    """Sprint 1 scaffold config for dedicated Mamba Style training."""

    symbol: str = ""
    timeframe: str = ""
    stack_family: str = "mamba_style"
    variant: str = "mamba_style"
    target_column: str = "label"
    sample_weight_column: str | None = None
    feature_columns: list[str] = field(default_factory=list)
    sequence_length: int = 48
    prediction_horizon: int = 3
    hidden_size: int = 64
    state_size: int = 64
    epochs: int = 12
    batch_size: int = 64
    device: str = "auto"
    use_amp: bool = True
    progress_callback: Callable[[dict[str, object]], None] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class Mamba2Trainer:
    """
    Sprint 1 training scaffold for the institutional Mamba Style family.

    Current responsibilities:
    - define a stable training API
    - persist a dedicated `mamba2_core` artifact
    - emit structured metadata compatible with higher-level orchestrators
    """

    def __init__(self, artifact_path: str | Path) -> None:
        self.artifact_path = Path(artifact_path)

    def default_config(
        self,
        *,
        symbol: str,
        timeframe: str,
        feature_columns: list[str],
        progress_callback: Callable[[dict[str, object]], None] | None = None,
    ) -> Mamba2TrainerConfig:
        return Mamba2TrainerConfig(
            symbol=symbol,
            timeframe=timeframe,
            feature_columns=list(feature_columns),
            progress_callback=progress_callback,
        )

    def train_from_frame(
        self,
        frame: pd.DataFrame,
        config: Mamba2TrainerConfig,
    ) -> dict[str, Any]:
        if frame.empty:
            raise ValueError("Cannot train Mamba2Trainer on an empty frame.")

        feature_columns = list(config.feature_columns)
        if not feature_columns:
            reserved = {config.target_column}
            if config.sample_weight_column:
                reserved.add(config.sample_weight_column)
            feature_columns = [column for column in frame.columns if column not in reserved]

        core = Mamba2Core(
            config=Mamba2CoreConfig(
                input_size=len(feature_columns),
                hidden_size=config.hidden_size,
                state_size=config.state_size,
                epochs=config.epochs,
                batch_size=config.batch_size,
                device=config.device,
                use_amp=config.use_amp,
                prediction_horizon=config.prediction_horizon,
                variant=config.variant,
                progress_callback=config.progress_callback,
                metadata={
                    "symbol": config.symbol,
                    "timeframe": config.timeframe,
                    "stack_family": config.stack_family,
                    **dict(config.metadata),
                },
            ),
            artifact_path=self.artifact_path,
        )
        training_summary = core.fit(
            frame,
            feature_columns=feature_columns,
            target_column=config.target_column,
            sample_weight_column=config.sample_weight_column,
        )
        trainer_config_payload = self._serializable_config_payload(config)
        return {
            "component": "mamba2_core",
            "status": str(training_summary.get("status", "trained") or "trained"),
            "message": training_summary.get("message", "Mamba-2 core specialist prepared directional priors and weights."),
            "artifact_path": str(self.artifact_path.resolve()),
            "report_path": "",
            "sample_count": int(len(frame)),
            "feature_count": len(feature_columns),
            "metrics": {
                **dict(training_summary.get("metrics", {})),
                "runtime_info": dict(training_summary.get("metrics", {}).get("runtime_info", {})),
                "feature_count": len(feature_columns),
                "sample_count": int(len(frame)),
                "trainer_config": trainer_config_payload,
            },
        }

    def _serializable_config_payload(self, config: Mamba2TrainerConfig) -> dict[str, Any]:
        return {
            "symbol": str(config.symbol),
            "timeframe": str(config.timeframe),
            "stack_family": str(config.stack_family),
            "variant": str(config.variant),
            "target_column": str(config.target_column),
            "sample_weight_column": str(config.sample_weight_column) if config.sample_weight_column else None,
            "feature_columns": list(config.feature_columns),
            "sequence_length": int(config.sequence_length),
            "prediction_horizon": int(config.prediction_horizon),
            "hidden_size": int(config.hidden_size),
            "state_size": int(config.state_size),
            "epochs": int(config.epochs),
            "batch_size": int(config.batch_size),
            "device": str(config.device),
            "use_amp": bool(config.use_amp),
            "progress_callback": None,
            "metadata": dict(config.metadata),
        }
