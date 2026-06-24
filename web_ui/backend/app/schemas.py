from __future__ import annotations
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ModelRecord(BaseModel):
    number: int = 0
    display_id: str = ""
    status_file: str = ""
    symbol: str = ""
    timeframe: str = ""
    stack_family: str = ""
    scenario: str = ""
    trained_at: str = ""
    is_active: bool = False
    kind: Literal["active", "archived"] = "active"


class ModelDetail(BaseModel):
    display_id: str
    symbol: str
    timeframe: str
    stack_family: str
    scenario: str
    trained_at: str
    status: str = "trained"
    summary_message: str = ""
    duration_human: str = ""
    components: list[dict[str, Any]] = []
    artifacts: dict[str, bool] = {}
    metrics: dict[str, Any] = {}
    feature_count: int = 0
    sample_count: int = 0


class TrainingRequest(BaseModel):
    symbol: str = "XAUUSD"
    timeframe: str = "M15"
    stack_family: str = "mamba2_ssd_lab"
    scenario: str = ""
    training_start_date: str | None = None
    training_end_date: str | None = None
    clean_retrain: bool = True


class TrainingStatus(BaseModel):
    status: Literal["idle", "running", "completed", "failed"] = "idle"
    pid: int | None = None
    progress_pct: float = 0.0
    current_step: str = ""
    symbol: str = ""
    timeframe: str = ""
    started_at: str | None = None
    finished_at: str | None = None
    exit_code: int | None = None
    error: str | None = None


class SystemStatus(BaseModel):
    mt5_connected: bool = False
    wsl_bridge: bool = False
    gpu_available: bool = False
    gpu_name: str = "N/A"
    disk_free_gb: float = 0.0
    active_models: int = 0
    archived_versions: int = 0
    training_status: str = "idle"
    uptime_seconds: float = 0.0


class WSMessage(BaseModel):
    type: Literal["log", "progress", "status", "error", "complete"]
    message: str = ""
    payload: dict[str, Any] = {}
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
