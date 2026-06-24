from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
LOGGER = logging.getLogger("native_onnx_export")

ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = ENGINE_DIR.parent
CONFIG_PATH = PROJECT_DIR / "config.json"

FEATURES = [
    "close_0",
    "close_1",
    "close_2",
    "close_3",
    "close_4",
    "return_1",
    "range_0",
    "body_0",
    "spread_points",
    "atr_proxy_5",
]

INPUT_SHAPE = [1, len(FEATURES)]
OUTPUT_SHAPE = [1, 3]
CLASS_NAMES = ["buy", "hold", "sell"]


class TradingSignalModel(nn.Module):
    """Deterministic Phase 1 smoke model for native MT5 ONNX execution."""

    def __init__(self, input_features: int = len(FEATURES)) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_features, 16),
            nn.Tanh(),
            nn.Linear(16, 8),
            nn.ReLU(),
            nn.Linear(8, 3),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.softmax(self.net(x), dim=1)


class NativeAlphaMomentumModel(nn.Module):
    """Phase 2 native alpha candidate with explicit interpretable logits.

    This is not the final research model. It is a deterministic alpha candidate
    that uses the frozen native feature contract and produces directional signals
    from recent return, candle body ratio, spread pressure, and ATR proxy.
    """

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        ret = x[:, 5]
        range_0 = torch.clamp(torch.abs(x[:, 6]), min=1.0e-6)
        body_0 = torch.abs(x[:, 7])
        spread_points = torch.clamp(x[:, 8], min=0.0)
        atr_proxy = torch.clamp(torch.abs(x[:, 9]), min=1.0e-6)
        body_ratio = torch.clamp(body_0 / range_0, min=0.0, max=1.0)
        volatility_guard = torch.clamp(atr_proxy / torch.clamp(torch.abs(x[:, 0]) * 0.001, min=1.0e-6), min=0.0, max=3.0)
        spread_penalty = torch.clamp((spread_points - 45.0) / 80.0, min=0.0, max=2.0)
        trend_strength = 12000.0 * ret + 0.75 * (body_ratio - 0.30)
        buy_logit = trend_strength - spread_penalty - 0.15 * volatility_guard
        sell_logit = -trend_strength - spread_penalty - 0.15 * volatility_guard
        hold_logit = -0.35 + 0.85 * spread_penalty - 0.45 * torch.abs(trend_strength) + 0.05 * volatility_guard
        logits = torch.stack([buy_logit, hold_logit, sell_logit], dim=1)
        return torch.softmax(logits, dim=1)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_feature_contract() -> dict[str, Any]:
    payload = {
        "schema_version": "native_feature_contract_v1",
        "created_at_utc": _utc_now(),
        "feature_count": len(FEATURES),
        "input_shape": INPUT_SHAPE,
        "output_shape": OUTPUT_SHAPE,
        "output_classes": CLASS_NAMES,
        "feature_order": FEATURES,
        "normalization": "raw_phase1_smoke_contract",
        "notes": "MQL5 must fill this vector exactly in the listed order.",
    }
    payload["feature_hash"] = hashlib.sha1(
        json.dumps(payload["feature_order"], ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:12]
    return payload


def build_smoke_input() -> torch.Tensor:
    return torch.tensor(
        [[
            2400.0,
            2399.5,
            2398.8,
            2399.1,
            2397.9,
            0.00021,
            1.2,
            0.4,
            14.0,
            1.05,
        ]],
        dtype=torch.float32,
    )


def validate_candidate(candidate_path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": "passed",
        "warnings": [],
        "errors": [],
        "onnx_checker": "not_available",
        "onnxruntime": "not_available",
    }

    try:
        import onnx  # type: ignore

        model = onnx.load(str(candidate_path))
        onnx.checker.check_model(model)
        result["onnx_checker"] = "passed"
    except ImportError:
        result["warnings"].append("onnx package not installed, checker skipped")
    except Exception as exc:
        result["status"] = "failed"
        result["errors"].append(f"onnx_checker_failed:{exc}")

    try:
        import numpy as np  # type: ignore
        import onnxruntime as ort  # type: ignore

        session = ort.InferenceSession(str(candidate_path), providers=["CPUExecutionProvider"])
        input_name = session.get_inputs()[0].name
        outputs = session.run(None, {input_name: build_smoke_input().numpy()})
        probabilities = outputs[0]
        if list(probabilities.shape) != OUTPUT_SHAPE:
            result["status"] = "failed"
            result["errors"].append(f"output_shape_mismatch:{list(probabilities.shape)}")
        if not np.isfinite(probabilities).all():
            result["status"] = "failed"
            result["errors"].append("non_finite_probabilities")
        result["onnxruntime"] = "passed" if result["status"] == "passed" else "failed"
        result["smoke_probabilities"] = [float(x) for x in probabilities.reshape(-1)]
    except ImportError:
        result["warnings"].append("onnxruntime or numpy not installed, runtime inference skipped")
    except Exception as exc:
        result["status"] = "failed"
        result["errors"].append(f"onnxruntime_failed:{exc}")

    return result


def export_candidate(candidate_path: Path, model_kind: str = "smoke") -> None:
    torch.manual_seed(20260616)
    if model_kind == "alpha_momentum":
        model = NativeAlphaMomentumModel()
    else:
        model = TradingSignalModel(input_features=len(FEATURES))
    model.eval()
    dummy_input = build_smoke_input()
    torch.onnx.export(
        model,
        dummy_input,
        str(candidate_path),
        export_params=True,
        opset_version=14,
        do_constant_folding=True,
        input_names=["features"],
        output_names=["probabilities"],
        dynamic_axes=None,
        dynamo=False,
    )


def promote(candidate_path: Path, current_path: Path, previous_path: Path) -> None:
    if current_path.exists():
        shutil.copy2(current_path, previous_path)
    shutil.copy2(candidate_path, current_path)


def write_default_risk_state(path: Path) -> None:
    if path.exists():
        return
    _write_json(
        path,
        {
            "timestamp_utc": _utc_now(),
            "risk_multiplier": 0.25,
            "mode": "bootstrap_safe",
        },
    )


def sync_project_mql5_files(paths: list[Path]) -> None:
    """Mirror deployable artifacts into the repository mql5/Files folder.

    The real terminal Common Files directory is machine-specific, so this creates
    a deterministic project-side package that can be copied into MT5.
    """
    target_dir = PROJECT_DIR / "mql5" / "Files"
    target_dir.mkdir(parents=True, exist_ok=True)
    for source in paths:
        if source.exists():
            shutil.copy2(source, target_dir / source.name)


def run_export(smoke: bool = False, promote_model: bool = True, model_kind: str = "smoke") -> dict[str, Any]:
    config = _load_config()
    threshold = max(float(config.get("ml_probability_threshold", 0.68) or 0.68), 0.68)
    entry_threshold = max(float(config.get("entry_confidence_threshold", 0.35) or 0.35), 0.35)

    candidate_path = ENGINE_DIR / "mt5_trading_model_candidate.onnx"
    current_path = ENGINE_DIR / "mt5_trading_model_current.onnx"
    previous_path = ENGINE_DIR / "mt5_trading_model_previous.onnx"
    feature_contract_path = ENGINE_DIR / "feature_contract_native.json"
    manifest_path = ENGINE_DIR / "model_manifest.json"
    risk_state_path = ENGINE_DIR / "risk_state.json"

    LOGGER.info("Exporting %s candidate ONNX to %s", model_kind, candidate_path)
    export_candidate(candidate_path, model_kind=model_kind)
    validation = validate_candidate(candidate_path)
    if validation["status"] != "passed":
        raise RuntimeError(f"candidate validation failed: {validation}")

    if promote_model:
        promote(candidate_path, current_path, previous_path)
        active_path = current_path
    else:
        active_path = candidate_path

    feature_contract = build_feature_contract()
    _write_json(feature_contract_path, feature_contract)
    write_default_risk_state(risk_state_path)

    model_version = "phase2_alpha_momentum_20260616" if model_kind == "alpha_momentum" else "phase1_smoke_20260616"
    manifest = {
        "schema_version": "native_model_manifest_v1",
        "model_version": model_version,
        "model_kind": model_kind,
        "created_at_utc": _utc_now(),
        "source": "institutional_engine/export_to_onnx.py",
        "symbol": (config.get("symbols") or [""])[0],
        "timeframe": config.get("timeframe", "M15"),
        "candidate_path": str(candidate_path.name),
        "current_path": str(current_path.name if promote_model else candidate_path.name),
        "previous_path": str(previous_path.name),
        "active_sha256": _sha256(active_path),
        "candidate_sha256": _sha256(candidate_path),
        "feature_contract": feature_contract,
        "thresholds": {
            "ml_probability_threshold": threshold,
            "entry_confidence_threshold": entry_threshold,
            "max_trades_per_day": int(config.get("max_trades_per_day", 3) or 3),
            "profit_lock_trigger": float(config.get("profit_lock_trigger", 0.10) or 0.10),
            "profit_lock_giveback": float(config.get("profit_lock_giveback", 0.04) or 0.04),
        },
        "validation": validation,
        "smoke": bool(smoke),
        "alpha_candidate": model_kind == "alpha_momentum",
    }
    _write_json(manifest_path, manifest)
    sync_project_mql5_files([current_path, manifest_path, feature_contract_path, risk_state_path])
    LOGGER.info("Native ONNX deployment prepared: %s", manifest_path)
    LOGGER.info("Project-side MT5 files mirrored to %s", PROJECT_DIR / "mql5" / "Files")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Export and validate native MT5 ONNX model.")
    parser.add_argument("--smoke", action="store_true", help="Run Phase 1 smoke export flow.")
    parser.add_argument("--alpha-momentum", action="store_true", help="Export Phase 2 native alpha momentum candidate.")
    parser.add_argument("--no-promote", action="store_true", help="Do not promote candidate to current.")
    args = parser.parse_args()
    model_kind = "alpha_momentum" if args.alpha_momentum else "smoke"
    manifest = run_export(smoke=args.smoke, promote_model=not args.no_promote, model_kind=model_kind)
    print(json.dumps({"status": "ok", "manifest": manifest["model_version"], "model_kind": model_kind}, ensure_ascii=False))


if __name__ == "__main__":
    main()
