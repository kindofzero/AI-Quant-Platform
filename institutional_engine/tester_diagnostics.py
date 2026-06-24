from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent.parent
TERMINAL_ROOT = Path(r"D:\MT5_robot\FPMarketsPortable")
DEFAULT_AGENT_LOG = TERMINAL_ROOT / "Tester" / "Agent-127.0.0.1-3000" / "logs" / "20260616.log"
DEFAULT_TERMINAL_LOG = TERMINAL_ROOT / "Tester" / "logs" / "20260616.log"
DEFAULT_REPORT = TERMINAL_ROOT / "reports" / "NativeOnnxBot.XAUEUR.M15.dryrun.htm"
REPORT_DIR = PROJECT_DIR / "research" / "reports"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-16", "utf-8-sig", "utf-8", "cp1251", "latin-1"):
        try:
            return raw.decode(encoding)
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


def count(pattern: str, text: str) -> int:
    return len(re.findall(pattern, text, flags=re.IGNORECASE))


def extract_int_after(pattern: str, text: str) -> int | None:
    match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return None
    try:
        return int(str(match.group(1)).replace(" ", ""))
    except Exception:
        return None


def latest_native_segment(text: str) -> str:
    markers = [
        "testing of Experts\\NativeOnnxBot.ex5 from",
        "testing of Experts\\NativeOnnxBot.ex5",
        "NativeOnnxBot.ex5\" X64",
    ]
    start = -1
    for marker in markers:
        pos = text.rfind(marker)
        if pos > start:
            start = pos
    if start >= 0:
        return text[start:]
    return text


def diagnose(agent_log: Path, terminal_log: Path, report_path: Path) -> dict[str, Any]:
    agent_text = read_text(agent_log) if agent_log.exists() else ""
    terminal_text = read_text(terminal_log) if terminal_log.exists() else ""
    report_text = read_text(report_path) if report_path.exists() else ""
    agent_segment = latest_native_segment(agent_text)
    terminal_segment = latest_native_segment(terminal_text)
    combined = "\n".join([agent_segment, terminal_segment])
    event_text = agent_segment or combined

    diagnostics: dict[str, Any] = {
        "schema_version": "native_tester_diagnostics_v1",
        "created_at_utc": utc_now(),
        "agent_log": str(agent_log),
        "terminal_log": str(terminal_log),
        "report_path": str(report_path),
        "onnx_api_initialized": "ONNX\tapi version" in combined or "ONNX: CUDA selected" in combined,
        "onnx_engine_initialized": "Native ONNX Engine initialized" in combined,
        "onnx_load_failed": "Failed to load ONNX model" in combined,
        "oninit_failed": "OnInit returns non-zero" in combined,
        "inference_failed_count": count(r"ONNX inference failed", event_text),
        "sniper_buy_count": count(r"SNIPER BUY signal", event_text),
        "sniper_sell_count": count(r"SNIPER SELL signal", event_text),
        "spread_gate_blocks": count(r"Spread gate blocked entry", event_text),
        "risk_state_missing_count": count(r"Risk state missing", event_text),
        "risk_state_malformed_count": count(r"Risk state malformed", event_text),
        "risk_state_stale_count": count(r"Risk state stale", event_text),
        "model_reversal_closes": count(r"AI Exit model reversal close", event_text),
        "profit_lock_updates": count(r"AI Exit profit lock updated", event_text),
        "emergency_spread_closes": count(r"AI Exit emergency spread close", event_text),
        "order_send_failures": count(r"Order send failed", event_text),
        "orders_sent": count(r"Order sent", event_text),
        "tester_finished": "automatical testing finished" in combined or "test Experts\\NativeOnnxBot.ex5" in combined,
        "history_quality_100": "100%" in report_text,
        "bars": extract_int_after(r">[^<]*</td>\s*<td nowrap><b>(\d+)</b></td>\s*<td nowrap colspan=\"3\">[^<]*</td>\s*<td nowrap><b>\d+</b></td>", report_text),
        "report_exists": report_path.exists(),
    }

    diagnostics["status"] = "passed" if (
        diagnostics["onnx_engine_initialized"]
        and not diagnostics["onnx_load_failed"]
        and not diagnostics["oninit_failed"]
        and diagnostics["inference_failed_count"] == 0
        and diagnostics["tester_finished"]
    ) else "failed"

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORT_DIR / f"native_tester_diagnostics_{utc_now().replace(':', '').replace('-', '')}.json"
    diagnostics["diagnostics_path"] = str(out_path)
    out_path.write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return diagnostics


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse NativeOnnxBot Strategy Tester diagnostics.")
    parser.add_argument("--agent-log", default=str(DEFAULT_AGENT_LOG))
    parser.add_argument("--terminal-log", default=str(DEFAULT_TERMINAL_LOG))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args()
    result = diagnose(Path(args.agent_log), Path(args.terminal_log), Path(args.report))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
