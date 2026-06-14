from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import time
from pathlib import Path
from typing import Any, Callable


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RefreshGate:
    """Small TTL gate for expensive UI refreshes.

    It intentionally stores only signatures and timestamps. The existing UI
    still owns the actual data/cache, so this helper cannot change trading
    behaviour.
    """

    def __init__(self, ttl_seconds: float = 60.0) -> None:
        self.ttl_seconds = max(float(ttl_seconds), 0.0)
        self._last: dict[str, tuple[float, object]] = {}

    def should_run(self, key: str, signature: object, *, force: bool = False) -> bool:
        if force:
            self.mark(key, signature)
            return True
        previous = self._last.get(key)
        now = time.monotonic()
        if previous is None:
            self.mark(key, signature, now=now)
            return True
        last_at, last_signature = previous
        if last_signature != signature:
            self.mark(key, signature, now=now)
            return True
        if now - last_at >= self.ttl_seconds:
            self.mark(key, signature, now=now)
            return True
        return False

    def mark(self, key: str, signature: object, *, now: float | None = None) -> None:
        self._last[key] = (time.monotonic() if now is None else now, signature)

    def remaining(self, key: str) -> float:
        previous = self._last.get(key)
        if previous is None:
            return 0.0
        return max(0.0, self.ttl_seconds - (time.monotonic() - previous[0]))


@dataclass(frozen=True)
class JobRequest:
    job_id: str
    kind: str
    payload: dict[str, Any]
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["created_at"] = data["created_at"] or utc_now_iso()
        return data


@dataclass(frozen=True)
class JobResult:
    job_id: str
    kind: str
    status: str
    started_at: str
    finished_at: str
    payload: dict[str, Any]
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class LocalJobStore:
    """Append-only local job journal for future backtest/training isolation."""

    def __init__(self, root: str | Path = ".runtime/jobs") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def write_event(self, job_id: str, event: dict[str, Any]) -> Path:
        safe_id = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in str(job_id)) or "job"
        path = self.root / f"{safe_id}.jsonl"
        row = {"ts": utc_now_iso(), **event}
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        return path

    def write_result(self, result: JobResult) -> Path:
        path = self.root / f"{result.job_id}_result.json"
        path.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return path


class InlineJobRunner:
    """Synchronous runner used as a safe foundation before moving jobs to workers.

    Existing UI worker threads can wrap their current callable in this runner to
    get consistent job logs without changing execution semantics.
    """

    def __init__(self, store: LocalJobStore | None = None) -> None:
        self.store = store or LocalJobStore()

    def run(self, request: JobRequest, fn: Callable[[], Any]) -> JobResult:
        started_at = utc_now_iso()
        self.store.write_event(request.job_id, {"event": "job_start", "request": request.to_dict()})
        try:
            value = fn()
            payload = value if isinstance(value, dict) else {"result": value}
            result = JobResult(
                job_id=request.job_id,
                kind=request.kind,
                status="finished",
                started_at=started_at,
                finished_at=utc_now_iso(),
                payload=payload,
            )
        except Exception as exc:
            result = JobResult(
                job_id=request.job_id,
                kind=request.kind,
                status="failed",
                started_at=started_at,
                finished_at=utc_now_iso(),
                payload={},
                error=str(exc),
            )
            self.store.write_event(request.job_id, {"event": "job_error", "error": str(exc)})
            self.store.write_result(result)
            raise
        self.store.write_event(request.job_id, {"event": "job_finish", "status": result.status})
        self.store.write_result(result)
        return result


def build_scenario_contract(config: Any, scenario: Any | None = None) -> dict[str, Any]:
    """Create a compact contract proving what scenario controls now own."""

    toggles = getattr(config, "layer_toggles", None)
    active_layers: list[str] = []
    if toggles is not None:
        for field_name in getattr(toggles, "__dataclass_fields__", {}):
            if bool(getattr(toggles, field_name, False)):
                active_layers.append(field_name)
    disabled_groups = list(getattr(getattr(config, "feature_selection", None), "disabled_groups", []) or [])
    disabled_features = list(getattr(getattr(config, "feature_selection", None), "disabled_features", []) or [])
    scenario_key = str(getattr(config, "selected_stack_scenario", "") or "")
    contract = {
        "schema_version": "scenario_contract_v1",
        "created_at": utc_now_iso(),
        "scenario": scenario_key,
        "scenario_title": str(getattr(scenario, "title", "") or ""),
        "stack_family": str(getattr(config, "stack_family", "") or ""),
        "layer_preset": str(getattr(config, "selected_layer_preset", "") or ""),
        "sequence_backend": str(getattr(config, "sequence_backend", "") or ""),
        "foundation_mode": str(getattr(config, "next_gen_foundation_mode", "") or ""),
        "foundation_sources": list(getattr(config, "next_gen_foundation_sources", []) or []),
        "router": str(getattr(config, "next_gen_router_mode", "") or ""),
        "external_runtime": str(getattr(config, "experimental_foundation_runtime", "") or ""),
        "strict_risk": bool(getattr(config, "next_gen_use_strict_risk_layer", False)),
        "active_layers": active_layers,
        "disabled_feature_groups": disabled_groups,
        "disabled_features": disabled_features,
    }
    contract["warnings"] = scenario_contract_warnings(contract)
    return contract


def scenario_contract_warnings(contract: dict[str, Any]) -> list[str]:
    warnings: list[str] = []
    scenario = str(contract.get("scenario", "") or "").lower()
    family = str(contract.get("stack_family", "") or "").lower()
    runtime = str(contract.get("external_runtime", "") or "").lower()
    if "mamba2_ssd" in scenario or family == "mamba2_ssd_lab":
        if runtime != "mamba2_ssd_wsl":
            warnings.append("Mamba-2 SSD scenario without mamba2_ssd_wsl runtime.")
    if not contract.get("active_layers"):
        warnings.append("No active layers in scenario contract.")
    if not contract.get("scenario"):
        warnings.append("Scenario key is empty.")
    return warnings


def validate_scenario_contract(contract: dict[str, Any]) -> dict[str, Any]:
    """Return a small validation report for UI/status panels.

    The validator is deliberately advisory. It does not mutate config and it
    never blocks training/backtesting by itself.
    """

    warnings = list(contract.get("warnings", []) or [])
    scenario = str(contract.get("scenario", "") or "").lower()
    family = str(contract.get("stack_family", "") or "").lower()
    runtime = str(contract.get("external_runtime", "") or "").lower()
    active_layers = {str(layer).lower() for layer in contract.get("active_layers", []) or []}
    status = "ok"

    if warnings:
        status = "review"
    if ("mamba2_ssd" in scenario or family == "mamba2_ssd_lab") and runtime != "mamba2_ssd_wsl":
        status = "error"
    if "ai_exit_layer" in active_layers and str(contract.get("strict_risk", "")).lower() in {"false", "0"}:
        warnings.append("AI Exit is enabled while strict risk is off; verify this was intentional.")
        status = "review" if status == "ok" else status

    return {
        "schema_version": "scenario_contract_validation_v1",
        "status": status,
        "warnings": warnings,
        "requires_mamba2_bridge": ("mamba2_ssd" in scenario or family == "mamba2_ssd_lab"),
        "active_layer_count": len(active_layers),
    }


def model_feature_compatibility_report(
    expected_features: list[str] | tuple[str, ...] | None,
    actual_features: list[str] | tuple[str, ...] | None,
) -> dict[str, Any]:
    """Compact feature contract diff used before model inference/backtests."""

    expected = [str(item) for item in (expected_features or [])]
    actual = [str(item) for item in (actual_features or [])]
    expected_set = set(expected)
    actual_set = set(actual)
    missing = sorted(expected_set - actual_set)
    extra = sorted(actual_set - expected_set)
    status = "ok"
    if missing:
        status = "error"
    elif extra:
        status = "review"
    return {
        "schema_version": "feature_compatibility_v1",
        "status": status,
        "expected_count": len(expected),
        "actual_count": len(actual),
        "missing_count": len(missing),
        "extra_count": len(extra),
        "missing": missing[:50],
        "extra": extra[:50],
    }


def compare_backtest_metrics(python_stats: dict[str, Any], mt5_stats: dict[str, Any]) -> dict[str, Any]:
    """Small Python-vs-MT5 parity referee for reports and UI details."""

    def num(mapping: dict[str, Any], *keys: str) -> float:
        for key in keys:
            try:
                value = mapping.get(key)
                if value in (None, ""):
                    continue
                return float(value)
            except Exception:
                continue
        return 0.0

    py_trades = num(python_stats, "trades", "total_trades")
    mt5_trades = num(mt5_stats, "trades", "total_trades")
    py_pnl = num(python_stats, "net_pnl", "profit", "total_profit")
    mt5_pnl = num(mt5_stats, "net_pnl", "profit", "total_profit")
    py_win = num(python_stats, "win_rate")
    mt5_win = num(mt5_stats, "win_rate")
    trade_delta = abs(py_trades - mt5_trades)
    pnl_delta = abs(py_pnl - mt5_pnl)
    win_delta = abs(py_win - mt5_win)
    status = "ok"
    if trade_delta > max(3.0, 0.15 * max(py_trades, mt5_trades, 1.0)) or win_delta > 0.10:
        status = "review"
    if pnl_delta > max(50.0, 0.30 * max(abs(py_pnl), abs(mt5_pnl), 1.0)):
        status = "review"
    return {
        "schema_version": "parity_referee_v1",
        "status": status,
        "python_trades": py_trades,
        "mt5_trades": mt5_trades,
        "trade_delta": trade_delta,
        "python_net_pnl": py_pnl,
        "mt5_net_pnl": mt5_pnl,
        "pnl_delta": pnl_delta,
        "python_win_rate": py_win,
        "mt5_win_rate": mt5_win,
        "win_rate_delta": win_delta,
    }


def read_mamba2_evidence(root: str | Path = ".") -> dict[str, Any]:
    """Read the newest Mamba-2 sidecar audit event without starting anything."""

    root_path = Path(root)
    audit_path = root_path / "outputs" / "mamba2_wsl" / "audit" / "mamba2_sidecar_usage.jsonl"
    if not audit_path.exists():
        return {"schema_version": "mamba2_evidence_v1", "status": "missing", "audit_path": str(audit_path)}
    last_line = ""
    try:
        with audit_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    last_line = line.strip()
        payload = json.loads(last_line) if last_line else {}
    except Exception as exc:
        return {"schema_version": "mamba2_evidence_v1", "status": "error", "audit_path": str(audit_path), "error": str(exc)}
    return {
        "schema_version": "mamba2_evidence_v1",
        "status": "present" if payload else "empty",
        "audit_path": str(audit_path),
        "latest": payload,
    }
