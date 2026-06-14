from __future__ import annotations

import argparse
import copy
import gc
import json
import os
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from threading import Event
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True,max_split_size_mb:128")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

from config import AppConfig, load_config  # noqa: E402
from layer_presets import apply_stack_scenario  # noqa: E402
from main import TradingApplication  # noqa: E402
from serving.mamba2_wsl.client import Mamba2BridgeClient  # noqa: E402


RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
LOG_DIR = ROOT / "research" / "auto_training"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_PATH = LOG_DIR / f"turnkey_auto_train_{RUN_ID}.log"
EVENTS_PATH = LOG_DIR / f"turnkey_auto_train_{RUN_ID}.jsonl"

LAYER_FLAG_BY_SHORT = {
    "xlstm": "enable_xlstm_layer",
    "tcn": "enable_tcn_layer",
    "patchtst": "enable_patchtst_layer",
    "tft": "enable_tft_layer",
    "timesnet": "enable_timesnet_layer",
    "orderflow": "enable_orderflow_tick_ai_layer",
    "order_flow": "enable_orderflow_tick_ai_layer",
    "scalper": "enable_ai_scalper_layer",
    "regime": "enable_regime_ml",
    "regime_ml": "enable_regime_ml",
    "unsupervised": "enable_unsupervised_regime_service",
    "rl": "enable_rl_risk_service",
    "rl_risk": "enable_rl_risk_service",
    "ai_exit": "enable_ai_exit_layer",
    "portfolio": "enable_portfolio_optimization_layer",
    "ensemble": "enable_ensemble_layer",
    "mamba": "enable_mamba_layer",
    "gru": "enable_gru_layer",
}

DEEP_LAYER_FLAGS = {
    "enable_xlstm_layer",
    "enable_tcn_layer",
    "enable_patchtst_layer",
    "enable_tft_layer",
    "enable_timesnet_layer",
    "enable_orderflow_tick_ai_layer",
    "enable_gru_layer",
    "enable_mamba_layer",
}

FAST_CONSERVATIVE_DEEP_LAYER_FLAGS = {
    "enable_xlstm_layer",
    "enable_tcn_layer",
    "enable_patchtst_layer",
    "enable_timesnet_layer",
}

FULL_MAMBA2_PROFILE = {
    "sequence_length": 192,
    "sequence_epochs": 20,
    "sequence_batch_size": 64,
    "sequence_gpu_batch_size": 128,
    "sequence_cpu_batch_size": 64,
    "sequence_min_samples": 640,
    "wsl_mamba2_training_batch_size": 64,
    "wsl_mamba2_training_epochs": 20,
    "wsl_mamba2_training_d_model": 256,
    "wsl_mamba2_min_full_windows": 30000,
    "wsl_mamba2_min_full_epochs": 12,
}

RESUME_QUEUE = [
    {
        "scenario": "mamba2_nexus_tick_intelligence",
        "layers": ["tcn", "patchtst", "timesnet"],
        "reason": "previous auto trainer step was left offline/incomplete",
    },
    {
        "scenario": "mamba2_ssd_hybrid_systems",
        "layers": ["xlstm", "mamba", "orderflow", "rl_risk"],
        "reason": "previous auto trainer step was queued/incomplete",
    },
]

DEFAULT_BATCH1_TOP5 = [
    {"scenario": "mamba2_nexus_tick_intelligence", "layers": ["tcn", "patchtst", "timesnet"]},
    {"scenario": "mamba2_ssd_hybrid_systems", "layers": ["xlstm", "mamba", "orderflow", "rl_risk"]},
    {"scenario": "renaissance_mamba_style", "layers": ["tcn", "orderflow", "ai_exit"]},
    {"scenario": "mamba2_ssd_ccd_lab", "layers": ["xlstm", "tcn", "orderflow", "rl_risk"]},
    {"scenario": "meta_label_guardian_lab", "layers": ["regime_ml", "unsupervised", "rl_risk", "ai_exit"]},
]

DEFAULT_MAMBA2_SSD_TOP4_NIGHT = [
    {
        "scenario": "mamba2_super_four_ai",
        "layers": ["xlstm", "patchtst", "timesnet", "orderflow", "rl_risk"],
        "disable_layers": ["scalper"],
        "reason": "Super patch: real Mamba-2 SSD + xLSTM + PatchTST + TimesNet + OrderFlow, scalping disabled",
    },
    {
        "scenario": "mamba2_ssd_hybrid_systems",
        "layers": ["xlstm", "patchtst", "tft", "orderflow", "rl_risk"],
        "disable_layers": ["scalper"],
        "reason": "Clean production Mamba-2 SSD hybrid with xLSTM/attention reasoning, scalping disabled",
    },
    {
        "scenario": "mamba2_ssd_state_space_rl",
        "layers": ["xlstm", "mamba", "orderflow", "rl_risk"],
        "disable_layers": ["scalper"],
        "reason": "State-space + RL risk Mamba-2 SSD research candidate, scalping disabled",
    },
    {
        "scenario": "mamba2_ssd_multi_agent",
        "layers": ["mamba", "orderflow", "rl_risk", "portfolio"],
        "disable_layers": ["scalper"],
        "reason": "Multi-agent Mamba-2 SSD liquidity/volatility/risk candidate, scalping disabled",
    },
]

DEFAULT_BATCH2 = [
    {"scenario": "renaissance_lab", "layers": ["tft", "timesnet"]},
    {"scenario": "adaptive_ai_scalping_2026", "layers": ["orderflow", "scalper", "rl_risk"]},
    {"scenario": "chronos_balanced", "layers": ["xlstm", "tcn"]},
    {"scenario": "microservice_alpha", "layers": ["patchtst", "timesnet"]},
    {"scenario": "patchtst_tft_live", "layers": ["patchtst", "tft", "ensemble"]},
]

DEFAULT_BATCH3_PRO = [
    {
        "scenario": "meta_label_guardian_lab",
        "layers": ["regime_ml", "unsupervised", "ensemble"],
        "reason": "Batch 3 Pro: De Prado Trader-B signal-quality filter",
    },
    {
        "scenario": "renaissance_lab",
        "layers": ["tcn", "unsupervised"],
        "reason": "Batch 3 Pro: Renaissance-style anomaly and hidden-regime baseline",
    },
    {
        "scenario": "renaissance_mamba_style",
        "layers": ["mamba", "orderflow"],
        "reason": "Batch 3 Pro: Renaissance anomaly lab with real Mamba-2 SSD bridge",
    },
    {
        "scenario": "hybrid_quant_smc_lab",
        "layers": ["tft", "timesnet", "orderflow", "rl_risk"],
        "reason": "Batch 3 Pro: practical SMC/quant/AI challenger",
    },
    {
        "scenario": "mamba2_ssd_hybrid_systems",
        "layers": ["xlstm", "mamba", "orderflow", "rl_risk"],
        "reason": "Batch 3 Pro: clean real Mamba-2 SSD hybrid candidate",
    },
]

SCENARIO_ALIASES = {
    # Historical names kept in old model metadata after the mamba2_lab -> mamba_style rename.
    # These old records include Mamba-2 SSD sidecar components, so repair them through the
    # current real-SSD hybrid scenario instead of dropping them as unknown.
    "renaissance_mamba2_lab": "mamba2_ssd_hybrid_systems",
    "mamba2_lab": "mamba_style",
}


def log(message: str) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"{timestamp} | {message}"
    print(line, flush=True)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def event(kind: str, **payload: Any) -> None:
    record = {"ts": datetime.now().isoformat(timespec="seconds"), "kind": kind, **payload}
    with EVENTS_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
    except Exception:
        return {}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def normalize_scenario_key(scenario: str) -> str:
    key = str(scenario or "").strip()
    return SCENARIO_ALIASES.get(key, key)


def load_ui_session() -> dict[str, Any]:
    session_path = ROOT / "ui_session_state.json"
    return read_json(session_path) if session_path.exists() else {}


def session_var(session: dict[str, Any], key: str, default: Any = None) -> Any:
    return dict(session.get("variables", {}) or {}).get(key, default)


def coerce_int(value: Any, default: int) -> int:
    try:
        return int(float(str(value).strip()))
    except Exception:
        return default


def setup_base_config(config: AppConfig, session: dict[str, Any], args: argparse.Namespace) -> None:
    symbol = str(args.symbol or session_var(session, "selected_symbol_var") or (config.symbols[0] if config.symbols else "XAUUSD")).strip()
    if not symbol:
        symbol = "XAUUSD"
    config.symbols = [symbol]
    config.timeframe = str(args.timeframe or session_var(session, "timeframe_var") or config.timeframe or "M15").upper()
    config.history_bars = coerce_int(args.bars or session_var(session, "bars_var") or config.history_bars, 90000)
    config.training_start_date = str(args.start_date or session_var(session, "training_start_date_var") or config.training_start_date or "2021-01-01")
    config.training_end_date = str(args.end_date or session_var(session, "training_end_date_var") or config.training_end_date or "2026-01-01")
    config.sequence_epochs = coerce_int(session_var(session, "training_epochs_var") or config.sequence_epochs, 10)
    config.sequence_batch_size = min(coerce_int(session_var(session, "training_batch_var") or config.sequence_batch_size, 64), 64)
    config.sequence_gpu_batch_size = min(coerce_int(session_var(session, "training_gpu_batch_var") or config.sequence_gpu_batch_size, 64), 64)
    config.sequence_cpu_batch_size = min(coerce_int(session_var(session, "training_cpu_batch_var") or config.sequence_cpu_batch_size, 64), 64)
    config.sequence_length = min(coerce_int(session_var(session, "training_sequence_length_var") or config.sequence_length, 96), 128)
    config.sequence_min_samples = coerce_int(session_var(session, "training_min_samples_var") or config.sequence_min_samples, 520)
    config.sequence_hidden_size = coerce_int(session_var(session, "training_hidden_size_var") or config.sequence_hidden_size, 32)
    config.sequence_timeframes = [
        part.strip().upper()
        for part in str(session_var(session, "training_timeframes_var") or "M15, M30, H1, H4, D1").split(",")
        if part.strip()
    ] or ["M15", "M30", "H1", "H4", "D1"]
    config.training_offline_after_data_download = True
    config.training_force_local_model_files = True
    config.sequence_pin_memory = False
    config.sequence_num_workers = 0
    config.sequence_use_torch_compile = False
    if is_mamba2_scenario(config, str(getattr(config, "selected_stack_scenario", "") or "")):
        apply_full_mamba2_profile(config)
    else:
        config.wsl_mamba2_training_batch_size = min(int(getattr(config, "wsl_mamba2_training_batch_size", 32) or 32), 32)
        config.wsl_mamba2_training_epochs = min(int(getattr(config, "wsl_mamba2_training_epochs", config.sequence_epochs) or config.sequence_epochs), 6)
        config.wsl_mamba2_training_d_model = min(int(getattr(config, "wsl_mamba2_training_d_model", 128) or 128), 128)


def latest_source_manifest(symbol: str, timeframe: str, start_date: str, end_date: str) -> Path | None:
    manifest_dir = ROOT / "datasets" / "manifests" / "stack_training_source"
    candidates = sorted(
        manifest_dir.glob(f"{symbol}_{timeframe}_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    exact: list[Path] = []
    loose: list[Path] = []
    for path in candidates:
        payload = read_json(path)
        if str(payload.get("symbol", "")).upper() != symbol.upper():
            continue
        if str(payload.get("timeframe", "")).upper() != timeframe.upper():
            continue
        loose.append(path)
        if str(payload.get("start_date", "") or "") == start_date and str(payload.get("end_date", "") or "") == end_date:
            exact.append(path)
    return exact[0] if exact else (loose[0] if loose else None)


def load_batch2_from_session(session: dict[str, Any]) -> list[dict[str, Any]]:
    rows = list(session.get("night_queue_rows", []) or [])
    selected: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict) or not bool(row.get("enabled", True)):
            continue
        scenario = normalize_scenario_key(str(row.get("scenario", "") or "").strip())
        if not scenario:
            continue
        additions = []
        row_layers = dict(row.get("layers", {}) or row.get("additions", {}) or {})
        for flag, enabled in row_layers.items():
            if not enabled:
                continue
            if hasattr(AppConfig().layer_toggles, str(flag)):
                additions.append(str(flag))
                continue
            short = flag.replace("enable_", "").replace("_layer", "").replace("_service", "")
            additions.append(short)
        selected.append({"scenario": scenario, "layers": additions})
    return selected or DEFAULT_BATCH2


def is_mamba2_scenario(config: AppConfig, scenario: str) -> bool:
    text = " ".join(
        [
            str(scenario),
            str(getattr(config, "stack_family", "")),
            str(getattr(config, "experimental_foundation_runtime", "")),
        ]
    ).lower()
    return "mamba2_ssd" in text or str(getattr(config, "stack_family", "")).lower() == "mamba2_ssd_lab"


def apply_full_mamba2_profile(config: AppConfig) -> None:
    config.sequence_length = max(int(getattr(config, "sequence_length", 96) or 96), int(FULL_MAMBA2_PROFILE["sequence_length"]))
    config.sequence_epochs = min(max(int(getattr(config, "sequence_epochs", 10) or 10), int(FULL_MAMBA2_PROFILE["sequence_epochs"])), int(FULL_MAMBA2_PROFILE["sequence_epochs"]))
    config.sequence_batch_size = max(int(getattr(config, "sequence_batch_size", 64) or 64), int(FULL_MAMBA2_PROFILE["sequence_batch_size"]))
    config.sequence_gpu_batch_size = max(int(getattr(config, "sequence_gpu_batch_size", 64) or 64), int(FULL_MAMBA2_PROFILE["sequence_gpu_batch_size"]))
    config.sequence_cpu_batch_size = max(int(getattr(config, "sequence_cpu_batch_size", 64) or 64), int(FULL_MAMBA2_PROFILE["sequence_cpu_batch_size"]))
    config.sequence_min_samples = max(int(getattr(config, "sequence_min_samples", 520) or 520), int(FULL_MAMBA2_PROFILE["sequence_min_samples"]))
    config.wsl_mamba2_training_batch_size = int(FULL_MAMBA2_PROFILE["wsl_mamba2_training_batch_size"])
    config.wsl_mamba2_training_epochs = min(max(int(getattr(config, "wsl_mamba2_training_epochs", 4) or 4), int(FULL_MAMBA2_PROFILE["wsl_mamba2_training_epochs"])), int(FULL_MAMBA2_PROFILE["wsl_mamba2_training_epochs"]))
    config.wsl_mamba2_training_d_model = max(int(getattr(config, "wsl_mamba2_training_d_model", 128) or 128), int(FULL_MAMBA2_PROFILE["wsl_mamba2_training_d_model"]))
    config.wsl_mamba2_full_training_enabled = True
    config.wsl_mamba2_full_training_use_source_rows = True
    config.wsl_mamba2_min_full_windows = int(FULL_MAMBA2_PROFILE["wsl_mamba2_min_full_windows"])
    config.wsl_mamba2_min_full_epochs = int(FULL_MAMBA2_PROFILE["wsl_mamba2_min_full_epochs"])


def stop_bridge(config: AppConfig, reason: str) -> None:
    client = Mamba2BridgeClient(
        host=str(getattr(config, "wsl_mamba2_bridge_host", "127.0.0.1") or "127.0.0.1"),
        port=int(getattr(config, "wsl_mamba2_bridge_port", 8765) or 8765),
        distro=str(getattr(config, "wsl_mamba2_bridge_distro", "Ubuntu-24.04") or "Ubuntu-24.04"),
        venv_path=str(getattr(config, "wsl_mamba2_bridge_venv_path", "~/.venvs/mamba2_bot") or "~/.venvs/mamba2_bot"),
        workspace=ROOT,
        timeout_seconds=3.0,
    )
    try:
        if client.is_running():
            log(f"Stopping Mamba-2 bridge to free GPU memory | reason={reason}")
            client.stop()
            time.sleep(8)
    except Exception as exc:
        log(f"Bridge stop skipped/failed safely: {exc}")


def apply_step_config(base_config: AppConfig, step: dict[str, Any], conservative: bool = False) -> AppConfig:
    config = copy.deepcopy(base_config)
    scenario = normalize_scenario_key(str(step.get("scenario", "") or config.selected_stack_scenario or "research").strip())
    apply_stack_scenario(config, scenario)
    config.selected_stack_scenario = scenario
    config.symbols = list(base_config.symbols)
    config.timeframe = base_config.timeframe
    config.history_bars = base_config.history_bars
    config.training_start_date = base_config.training_start_date
    config.training_end_date = base_config.training_end_date
    config.sequence_timeframes = list(base_config.sequence_timeframes)
    config.training_offline_after_data_download = True
    config.training_force_local_model_files = True
    config.sequence_pin_memory = False
    config.sequence_num_workers = 0
    config.sequence_use_torch_compile = False
    config.sequence_batch_size = min(int(getattr(config, "sequence_batch_size", 64) or 64), 64)
    config.sequence_gpu_batch_size = min(int(getattr(config, "sequence_gpu_batch_size", 64) or 64), 64)
    config.sequence_cpu_batch_size = min(int(getattr(config, "sequence_cpu_batch_size", 64) or 64), 64)
    config.sequence_length = min(int(getattr(config, "sequence_length", 96) or 96), 128)
    config.sequence_min_samples = max(int(getattr(config, "sequence_min_samples", 520) or 520), 200)
    config.sequence_epochs = min(int(getattr(config, "sequence_epochs", base_config.sequence_epochs) or base_config.sequence_epochs), 10)
    if conservative:
        config.sequence_timeframes = [config.timeframe]
        config.sequence_gpu_batch_size = min(config.sequence_gpu_batch_size, 32)
        config.sequence_batch_size = min(config.sequence_batch_size, 32)
        config.sequence_cpu_batch_size = min(config.sequence_cpu_batch_size, 32)
        config.sequence_length = min(config.sequence_length, 64)
        config.sequence_epochs = min(config.sequence_epochs, 4)
        config.sequence_hidden_size = min(int(getattr(config, "sequence_hidden_size", 32) or 32), 32)
        config.sequence_num_layers = min(int(getattr(config, "sequence_num_layers", 1) or 1), 1)
        config.sequence_xgb_estimators = min(int(getattr(config, "sequence_xgb_estimators", 120) or 120), 80)
        config.sequence_train_max_samples = 12000
        requested_deep_flags: set[str] = set()
        for short in list(step.get("layers", []) or []):
            layer_key = str(short).strip()
            flag = layer_key if hasattr(config.layer_toggles, layer_key) else LAYER_FLAG_BY_SHORT.get(layer_key.lower())
            if flag in FAST_CONSERVATIVE_DEEP_LAYER_FLAGS:
                requested_deep_flags.add(flag)
        for flag in DEEP_LAYER_FLAGS:
            if hasattr(config.layer_toggles, flag):
                setattr(config.layer_toggles, flag, flag in requested_deep_flags)
        if not requested_deep_flags and hasattr(config.layer_toggles, "enable_tcn_layer"):
            config.layer_toggles.enable_tcn_layer = True
    for short in list(step.get("layers", []) or []):
        layer_key = str(short).strip()
        flag = layer_key if hasattr(config.layer_toggles, layer_key) else LAYER_FLAG_BY_SHORT.get(layer_key.lower())
        if conservative and flag in DEEP_LAYER_FLAGS and flag not in FAST_CONSERVATIVE_DEEP_LAYER_FLAGS:
            continue
        if flag and hasattr(config.layer_toggles, flag):
            setattr(config.layer_toggles, flag, True)
    for short in list(step.get("disable_layers", []) or []):
        layer_key = str(short).strip()
        flag = layer_key if hasattr(config.layer_toggles, layer_key) else LAYER_FLAG_BY_SHORT.get(layer_key.lower())
        if flag and hasattr(config.layer_toggles, flag):
            setattr(config.layer_toggles, flag, False)
    if hasattr(config, "adaptive_scalper_enabled") and not bool(getattr(config.layer_toggles, "enable_ai_scalper_layer", False)):
        config.adaptive_scalper_enabled = False
    # The unattended runner must finish every queued model. Auxiliary scored-frame
    # services can run long CUDA inference after Deep Director and block the whole
    # night queue, so train them manually from the GUI when needed.
    config.layer_toggles.skip_training_auxiliary_scored_frame = True
    config.layer_toggles.enable_regime_ml = False
    config.layer_toggles.enable_ai_exit_layer = False
    config.layer_toggles.enable_unsupervised_regime_service = False
    config.layer_toggles.enable_rl_risk_service = False
    if is_mamba2_scenario(config, scenario):
        config.experimental_foundation_runtime = "mamba2_ssd_wsl"
        config.wsl_mamba2_bridge_enabled = True
        config.wsl_mamba2_bridge_auto_start = True
        config.wsl_mamba2_train_sidecar = True
        if conservative:
            config.wsl_mamba2_full_training_enabled = False
            config.wsl_mamba2_training_batch_size = 16
            config.wsl_mamba2_training_epochs = min(config.sequence_epochs, 6)
            config.wsl_mamba2_training_d_model = min(int(getattr(config, "wsl_mamba2_training_d_model", 128) or 128), 128)
        else:
            apply_full_mamba2_profile(config)
    else:
        config.wsl_mamba2_train_sidecar = False
        if str(getattr(config, "experimental_foundation_runtime", "")).lower() == "mamba2_ssd_wsl":
            config.experimental_foundation_runtime = "disabled"
    return config


def component_statuses(summary: dict[str, Any]) -> dict[str, str]:
    return {
        str(component.get("component", "")): str(component.get("status", ""))
        for component in list(summary.get("components", []) or [])
        if isinstance(component, dict)
    }


def failed_component_names(payload: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for component in list(payload.get("components", []) or []):
        if not isinstance(component, dict):
            continue
        if str(component.get("status", "") or "").lower() in {"error", "missing", "stopped", "quality_failed"}:
            name = str(component.get("component", "") or "")
            if name:
                names.append(name)
    if names:
        return names
    return [
        str(name)
        for name, status in dict(payload.get("component_statuses", {}) or {}).items()
        if str(status).lower() in {"error", "missing", "stopped", "quality_failed"}
    ]


def replace_component_payload(components: list[dict[str, Any]], payload: dict[str, Any]) -> list[dict[str, Any]]:
    component_name = str(payload.get("component", "") or "")
    if not component_name:
        return components
    updated = False
    result: list[dict[str, Any]] = []
    for component in components:
        if not isinstance(component, dict):
            continue
        if str(component.get("component", "") or "") == component_name:
            result.append(payload)
            updated = True
        else:
            result.append(component)
    if not updated:
        result.append(payload)
    return result


def has_blocking_error(summary: dict[str, Any]) -> bool:
    statuses = component_statuses(summary)
    blocking = {"error", "quality_failed"}
    return str(summary.get("status", "")).lower() in blocking or any(value.lower() in blocking for value in statuses.values())


def is_completed_status(payload: dict[str, Any]) -> bool:
    status = str(payload.get("summary_status", payload.get("status", "")) or "").lower()
    if status not in {"trained", "ready"}:
        return False
    components = dict(payload.get("component_statuses", {}) or {})
    if not components:
        components = {
            str(component.get("component", "")): str(component.get("status", ""))
            for component in list(payload.get("components", []) or [])
            if isinstance(component, dict)
        }
    return not any(str(value).lower() in {"error", "missing", "stopped", "quality_failed"} for value in components.values())


def completed_version_exists(symbol: str, timeframe: str, scenario: str, start_date: str, end_date: str) -> bool:
    wanted = normalize_scenario_key(scenario)
    roots = [ROOT / "models" / "versions", ROOT / "models" / "catalog"]
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*.json"):
            if path.name not in {"version_status.json"} and not path.name.endswith("_stack_status.json"):
                continue
            payload = read_json(path)
            if str(payload.get("symbol", "")).upper() != symbol.upper():
                continue
            if str(payload.get("timeframe", "")).upper() != timeframe.upper():
                continue
            if normalize_scenario_key(str(payload.get("selected_stack_scenario", "") or payload.get("scenario", "") or "")) != wanted:
                continue
            if str(payload.get("training_start_date", "") or "") != start_date:
                continue
            if str(payload.get("training_end_date", "") or "") != end_date:
                continue
            if is_completed_status(payload):
                return True
    return False


def repair_status_component_only(
    *,
    base_config: AppConfig,
    step: dict[str, Any],
    start_date: str,
    end_date: str,
    conservative: bool,
) -> dict[str, Any] | None:
    status_path_text = str(step.get("status_path", "") or "")
    if not status_path_text:
        return None
    status_path = Path(status_path_text)
    status_payload = read_json(status_path)
    if not status_payload:
        return None
    failed = failed_component_names(status_payload)
    if "wsl_mamba2_sidecar" not in failed or set(failed) - {"wsl_mamba2_sidecar"}:
        return None
    config = apply_step_config(base_config, step, conservative=conservative)
    symbol = str(status_payload.get("symbol", "") or (config.symbols[0] if config.symbols else "")).strip()
    timeframe = str(status_payload.get("timeframe", "") or config.timeframe).strip().upper()
    config.symbols = [symbol]
    config.timeframe = timeframe
    config.stack_family = str(status_payload.get("stack_family", "") or config.stack_family or "mamba2_ssd_lab")
    config.experimental_foundation_runtime = "mamba2_ssd_wsl"
    config.wsl_mamba2_bridge_enabled = True
    config.wsl_mamba2_bridge_auto_start = True
    config.wsl_mamba2_train_sidecar = True
    if conservative:
        config.wsl_mamba2_full_training_enabled = False
        config.wsl_mamba2_training_batch_size = 16
        config.wsl_mamba2_training_epochs = min(int(getattr(config, "wsl_mamba2_training_epochs", 4) or 4), 4)
    else:
        apply_full_mamba2_profile(config)
    source_manifest = str(status_payload.get("source_manifest_path", "") or "")
    training_manifest = str(status_payload.get("training_manifest_path", "") or source_manifest)
    manifest_for_sidecar = training_manifest or source_manifest
    if not manifest_for_sidecar or not Path(manifest_for_sidecar).exists():
        return None

    stop_bridge(config, reason=f"component-only repair {step.get('scenario', '')}")
    app = TradingApplication(config)
    callback = progress_logger(f"{normalize_scenario_key(str(step.get('scenario', '') or 'repair'))} component-repair")
    try:
        log(f"Component-only repair | component=wsl_mamba2_sidecar | status={status_path} | manifest={manifest_for_sidecar}")
        sidecar_payload = app._train_wsl_mamba2_sidecar_from_manifest(
            manifest_path=manifest_for_sidecar,
            progress_callback=callback,
            resume=True,
        )
        components = replace_component_payload(list(status_payload.get("components", []) or []), sidecar_payload)
        final_status, final_message = app._summarize_component_payloads(components)
        if str(sidecar_payload.get("status", "")).lower() != "trained" and final_status == "trained":
            final_status = "trained_with_warnings"
            final_message = "Mamba-2 sidecar repair did not fully train. Check component status."
        report_path = ROOT / "research" / "reports" / (
            f"multi_model_train_report_{symbol}_{timeframe}_{datetime.now().strftime('%Y%m%dT%H%M%S')}_sidecar_repair.json"
        )
        now = datetime.now().isoformat(timespec="seconds")
        app._write_multi_model_training_report(
            report_path=report_path,
            status=final_status,
            source_manifest_path=source_manifest,
            training_manifest_path=training_manifest,
            components=components,
            started_at=now,
            finished_at=now,
            duration_seconds=0.0,
        )
        summary = {
            "status": final_status,
            "message": final_message,
            "source_manifest_path": source_manifest,
            "training_manifest_path": training_manifest,
            "report_path": str(report_path.resolve()),
            "components": components,
            "training_start_date": str(status_payload.get("training_start_date", "") or start_date),
            "training_end_date": str(status_payload.get("training_end_date", "") or end_date),
            "repaired_components": ["wsl_mamba2_sidecar"],
        }
        source_for_finalize = Path(source_manifest if source_manifest and Path(source_manifest).exists() else manifest_for_sidecar)
        return finalize_manifest_training(
            app,
            symbol=symbol,
            timeframe=timeframe,
            summary=summary,
            source_manifest_path=source_for_finalize,
            start_date=str(status_payload.get("training_start_date", "") or start_date),
            end_date=str(status_payload.get("training_end_date", "") or end_date),
        )
    finally:
        try:
            app.connector.shutdown()
        except Exception:
            pass
        release_memory("component-only repair")


def finalize_manifest_training(
    app: TradingApplication,
    *,
    symbol: str,
    timeframe: str,
    summary: dict[str, Any],
    source_manifest_path: Path,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    summary["training_start_date"] = start_date
    summary["training_end_date"] = end_date
    summary.setdefault("source_manifest_path", str(source_manifest_path.resolve()))
    status_path = app._write_symbol_model_status(symbol=symbol, timeframe=timeframe, summary=summary)
    try:
        version_path = app._snapshot_model_stack_version(
            symbol=symbol,
            timeframe=timeframe,
            stack_family=app.config.stack_family,
            status_path=status_path,
        )
        summary["model_version_status_file"] = str(version_path.resolve())
    except Exception as exc:
        log(f"Version snapshot warning: {exc}")
    summary["status_file"] = str(status_path.resolve())
    try:
        app._register_training_experiment(
            symbol=symbol,
            timeframe=timeframe,
            summary=summary,
            manifest_path=str(source_manifest_path.resolve()),
            start_date=start_date,
            end_date=end_date,
        )
    except Exception as exc:
        log(f"Experiment registry warning: {exc}")
    return summary


def progress_logger(step_name: str):
    last_by_stage: dict[str, float] = {}
    last_epoch_by_key: dict[str, int] = {}

    def _callback(payload: Any) -> None:
        if not isinstance(payload, dict):
            return
        kind = str(payload.get("type", "") or "")
        if kind == "train_stage":
            stage = str(payload.get("title", "") or payload.get("stage_key", "") or "-")
            status = str(payload.get("status", "") or "-")
            percent = float(payload.get("percent", 0.0) or 0.0)
            key = f"{stage}:{status}"
            if percent - last_by_stage.get(key, -100.0) >= 2.0 or status in {"done", "error", "warning"}:
                last_by_stage[key] = percent
                log(
                    f"[{step_name}] {stage} | {status} | {percent:.1f}% | "
                    f"{payload.get('message', '')} | {payload.get('detail', '')}"
                )
                event(
                    "train_stage",
                    step=step_name,
                    stage=stage,
                    status=status,
                    percent=percent,
                    message=str(payload.get("message", "") or ""),
                    detail=str(payload.get("detail", "") or ""),
                )
        elif kind == "train_epoch":
            timeframe = str(payload.get("timeframe", "") or "-")
            architecture = str(payload.get("architecture", "") or "-")
            epoch = coerce_int(payload.get("epoch"), 0)
            epochs = coerce_int(payload.get("epochs"), 0)
            key = f"{timeframe}:{architecture}"
            if epoch > last_epoch_by_key.get(key, 0):
                last_epoch_by_key[key] = epoch
                log(
                    f"[{step_name}] Deep epoch | {timeframe} {architecture.upper()} | "
                    f"{epoch}/{epochs} | {payload.get('detail', '')}"
                )
                event(
                    "train_epoch",
                    step=step_name,
                    timeframe=timeframe,
                    architecture=architecture,
                    epoch=epoch,
                    epochs=epochs,
                    detail=str(payload.get("detail", "") or ""),
                )
        elif kind == "status":
            log(f"[{step_name}] {payload.get('message', '')}")

    return _callback


def release_memory(reason: str) -> None:
    log(f"Releasing Python/CUDA memory | reason={reason}")
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
    except Exception as exc:
        log(f"CUDA memory release warning: {exc}")


def find_repair_candidates(symbol: str, timeframe: str) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    search_roots = [ROOT / "models" / "versions", ROOT / "models" / "catalog"]
    for root in search_roots:
        if not root.exists():
            continue
        for path in root.rglob("*.json"):
            if path.name not in {"version_status.json"} and not path.name.endswith("_stack_status.json"):
                continue
            payload = read_json(path)
            if str(payload.get("symbol", "")).upper() != symbol.upper():
                continue
            if str(payload.get("timeframe", "")).upper() != timeframe.upper():
                continue
            status = str(payload.get("summary_status", payload.get("status", "")) or "").lower()
            components = dict(payload.get("component_statuses", {}) or {})
            if not components:
                components = {
                    str(component.get("component", "")): str(component.get("status", ""))
                    for component in list(payload.get("components", []) or [])
                    if isinstance(component, dict)
                }
            has_component_problem = any(str(value).lower() in {"error", "missing", "stopped"} for value in components.values())
            if status not in {"error", "stopped", "trained_with_warnings", "trained_with_fallback"} and not has_component_problem:
                continue
            manifest = str(payload.get("source_manifest_path", "") or payload.get("training_manifest_path", "") or "")
            if not manifest or not Path(manifest).exists():
                continue
            candidates.append(
                {
                    "scenario": normalize_scenario_key(
                        str(payload.get("selected_stack_scenario", "") or payload.get("scenario", "") or "research")
                    ),
                    "layers": [],
                    "manifest_path": manifest,
                    "status_path": str(path.resolve()),
                    "trained_at": str(payload.get("trained_at", "") or ""),
                    "reason": f"repair status={status or '-'} components={components}",
                }
            )
    candidates.sort(key=lambda item: item.get("trained_at", ""), reverse=True)
    deduped: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for candidate in candidates:
        manifest_payload = read_json(Path(str(candidate.get("manifest_path", ""))))
        key = (
            str(candidate.get("scenario", "")),
            str(manifest_payload.get("symbol", "")),
            str(manifest_payload.get("timeframe", "")),
            str(manifest_payload.get("start_date", "")),
            str(manifest_payload.get("end_date", "")),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(candidate)
    return deduped[:4]


def train_step(
    *,
    base_config: AppConfig,
    step: dict[str, Any],
    source_manifest_path: Path | None,
    start_date: str,
    end_date: str,
    resume: bool,
    conservative: bool = False,
) -> dict[str, Any]:
    scenario = normalize_scenario_key(str(step.get("scenario", "") or "research"))
    direct_repair = repair_status_component_only(
        base_config=base_config,
        step=step,
        start_date=start_date,
        end_date=end_date,
        conservative=conservative,
    )
    if direct_repair is not None:
        return direct_repair
    config = apply_step_config(base_config, step, conservative=conservative)
    symbol = config.symbols[0]
    timeframe = config.timeframe
    step_label = f"{scenario}{' resume' if resume else ''}{' safe' if conservative else ''}"
    if is_mamba2_scenario(config, scenario):
        stop_bridge(config, reason=f"before {step_label}")
    app = TradingApplication(config)
    stop_event = Event()
    callback = progress_logger(step_label)
    try:
        manifest_override = step.get("manifest_path")
        manifest = Path(str(manifest_override)).resolve() if manifest_override else source_manifest_path
        if manifest and manifest.exists():
            log(f"Training from local manifest | scenario={scenario} | manifest={manifest}")
            summary = app.train_model_stack_from_manifest(
                manifest_path=manifest,
                progress_callback=callback,
                stop_event=stop_event,
                resume=resume,
            )
            summary = finalize_manifest_training(
                app,
                symbol=symbol,
                timeframe=timeframe,
                summary=summary,
                source_manifest_path=manifest,
                start_date=start_date,
                end_date=end_date,
            )
        else:
            log(f"Training with MT5 snapshot fetch | scenario={scenario} | {symbol} {timeframe}")
            summary = app.train_model_stack(
                symbol=symbol,
                timeframe=timeframe,
                bars=config.history_bars,
                start_date=start_date,
                end_date=end_date,
                progress_callback=callback,
                stop_event=stop_event,
                resume=resume,
            )
        return summary
    finally:
        try:
            app.connector.shutdown()
        except Exception:
            pass
        release_memory(step_label)


def run_one_with_retry(
    *,
    base_config: AppConfig,
    step: dict[str, Any],
    source_manifest_path: Path | None,
    start_date: str,
    end_date: str,
    resume: bool,
    conservative_first: bool = False,
) -> dict[str, Any]:
    scenario = normalize_scenario_key(str(step.get("scenario", "") or "research"))
    log(f"STEP START | scenario={scenario} | layers={step.get('layers', [])} | resume={resume} | reason={step.get('reason', '')}")
    event("step_start", scenario=scenario, layers=step.get("layers", []), resume=resume, reason=step.get("reason", ""))
    try:
        summary = train_step(
            base_config=base_config,
            step=step,
            source_manifest_path=source_manifest_path,
            start_date=start_date,
            end_date=end_date,
            resume=resume,
            conservative=conservative_first,
        )
    except Exception as exc:
        log(f"STEP ERROR first attempt | scenario={scenario} | {exc}")
        log(traceback.format_exc())
        event("step_exception", scenario=scenario, attempt=1, error=str(exc), traceback=traceback.format_exc())
        summary = {"status": "error", "message": str(exc), "components": []}
    if has_blocking_error(summary):
        log(f"STEP RETRY with safer memory | scenario={scenario} | status={summary.get('status')} | message={summary.get('message')}")
        event("step_retry", scenario=scenario, reason=str(summary.get("message", "")))
        try:
            summary = train_step(
                base_config=base_config,
                step=step,
                source_manifest_path=source_manifest_path,
                start_date=start_date,
                end_date=end_date,
                resume=True,
                conservative=True,
            )
        except Exception as exc:
            log(f"STEP ERROR safe retry | scenario={scenario} | {exc}")
            log(traceback.format_exc())
            event("step_exception", scenario=scenario, attempt=2, error=str(exc), traceback=traceback.format_exc())
            summary = {"status": "error", "message": str(exc), "components": []}
    log(
        f"STEP FINISH | scenario={scenario} | status={summary.get('status')} | "
        f"components={component_statuses(summary)} | report={summary.get('report_path', '')}"
    )
    event(
        "step_finish",
        scenario=scenario,
        status=summary.get("status", ""),
        message=summary.get("message", ""),
        components=component_statuses(summary),
        report_path=summary.get("report_path", ""),
        status_file=summary.get("status_file", ""),
        version_status=summary.get("model_version_status_file", ""),
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Turnkey autonomous AI Quant Platform trainer.")
    parser.add_argument("--symbol", default=None)
    parser.add_argument("--timeframe", default=None)
    parser.add_argument("--bars", type=int, default=None)
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--include-repair", action="store_true")
    parser.add_argument("--include-resume-queue", action="store_true")
    parser.add_argument("--include-super-patch", action="store_true")
    parser.add_argument("--include-super-mamba2", action="store_true")
    parser.add_argument("--include-mamba2-top4", action="store_true")
    parser.add_argument("--include-batch1", action="store_true")
    parser.add_argument("--include-batch2", action="store_true")
    parser.add_argument("--include-batch3", action="store_true")
    parser.add_argument(
        "--force-retrain",
        action="store_true",
        help="Train every planned step even if a completed model version already exists for the same scenario and period.",
    )
    parser.add_argument(
        "--conservative-first",
        action="store_true",
        help="Start each step with primary-timeframe, low-epoch deep training instead of waiting for a retry.",
    )
    parser.add_argument(
        "--start-step",
        type=int,
        default=1,
        help="1-based planned queue step to start from.",
    )
    args = parser.parse_args()

    log(f"Turnkey auto trainer started | run_id={RUN_ID} | root={ROOT}")
    event("run_start", run_id=RUN_ID, root=str(ROOT))
    session = load_ui_session()
    base_config = load_config(ROOT / "config.json")
    setup_base_config(base_config, session, args)
    symbol = base_config.symbols[0]
    timeframe = base_config.timeframe
    start_date = base_config.training_start_date or "2021-01-01"
    end_date = base_config.training_end_date or "2026-01-01"
    source_manifest = latest_source_manifest(symbol, timeframe, start_date, end_date)
    log(
        f"Resolved training context | symbol={symbol} | timeframe={timeframe} | "
        f"period={start_date}..{end_date} | manifest={source_manifest}"
    )
    event(
        "context",
        symbol=symbol,
        timeframe=timeframe,
        start_date=start_date,
        end_date=end_date,
        manifest=str(source_manifest or ""),
    )

    planned: list[tuple[dict[str, Any], bool, str]] = []
    if args.include_repair:
        for candidate in find_repair_candidates(symbol, timeframe):
            planned.append((candidate, True, "repair"))
    if args.include_resume_queue:
        for step in RESUME_QUEUE:
            planned.append((step, True, "resume_queue"))
    if args.include_super_patch or args.include_super_mamba2 or args.include_mamba2_top4:
        for step in DEFAULT_MAMBA2_SSD_TOP4_NIGHT:
            planned.append((step, False, "super_mamba2"))
    if args.include_batch1:
        for step in DEFAULT_BATCH1_TOP5:
            planned.append((step, False, "batch1_top5"))
    if args.include_batch2:
        for step in load_batch2_from_session(session):
            planned.append((step, False, "batch2"))
    if args.include_batch3:
        for step in DEFAULT_BATCH3_PRO:
            planned.append((step, False, "batch3_pro"))
    if not planned:
        planned = [(step, False, "batch2_default") for step in DEFAULT_BATCH2]
    start_step = max(int(args.start_step or 1), 1)
    if start_step > 1:
        planned = planned[start_step - 1 :]
        log(f"Start-step filter applied | start_step={start_step} | remaining={len(planned)}")

    log(f"Planned steps: {len(planned)}")
    for idx, (step, resume, group) in enumerate(planned, start=1):
        log(f"PLAN {idx}/{len(planned)} | group={group} | scenario={step.get('scenario')} | resume={resume}")
        event("plan_step", index=idx, total=len(planned), group=group, scenario=step.get("scenario"), resume=resume)

    completed = 0
    failed = 0
    for idx, (step, resume, group) in enumerate(planned, start=1):
        scenario = normalize_scenario_key(str(step.get("scenario", "") or "research"))
        if not args.force_retrain and not resume and completed_version_exists(symbol, timeframe, scenario, start_date, end_date):
            log(f"QUEUE STEP {idx}/{len(planned)} skipped | already trained | scenario={scenario}")
            event("step_skip", index=idx, total=len(planned), group=group, scenario=scenario, reason="already_trained")
            completed += 1
            continue
        log(f"QUEUE STEP {idx}/{len(planned)} | group={group}")
        summary = run_one_with_retry(
            base_config=base_config,
            step=step,
            source_manifest_path=source_manifest,
            start_date=start_date,
            end_date=end_date,
            resume=resume,
            conservative_first=bool(args.conservative_first),
        )
        if str(summary.get("status", "")).lower() == "error":
            failed += 1
        else:
            completed += 1
        if source_manifest is None:
            source_manifest = latest_source_manifest(symbol, timeframe, start_date, end_date)
    log(f"Turnkey auto trainer finished | completed={completed} | failed={failed} | total={len(planned)}")
    event("run_finish", completed=completed, failed=failed, total=len(planned), log_path=str(LOG_PATH), events_path=str(EVENTS_PATH))
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
