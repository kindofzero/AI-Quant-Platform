from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from strategy_report_metrics import parse_report
from tester_diagnostics import diagnose

PROJECT_DIR = ENGINE_DIR.parent
TERMINAL_ROOT = Path(r"D:\MT5_robot\FPMarketsPortable")
PROFILE_DIR = TERMINAL_ROOT / "MQL5" / "Profiles" / "Tester"
TERMINAL_EXE = TERMINAL_ROOT / "terminal64.exe"
AGENT_LOG = TERMINAL_ROOT / "Tester" / "Agent-127.0.0.1-3000" / "logs" / "20260616.log"
TESTER_LOG = TERMINAL_ROOT / "Tester" / "logs" / "20260616.log"
REPORT_DIR = TERMINAL_ROOT / "reports"
PROJECT_REPORT_DIR = PROJECT_DIR / "research" / "reports"

BASE_INPUTS = {
    "InpModelFile": "mt5_trading_model_current.onnx",
    "InpRiskStateFile": "risk_state.json",
    "InpMlProbabilityThreshold": "0.68||0.68||0.000000||1.000000||N",
    "InpEntryConfidenceThreshold": "0.35||0.35||0.000000||1.000000||N",
    "InpMaxTradesPerDay": "3||3||0||50||N",
    "InpMaxSpreadPoints": "60||60||1||500||N",
    "InpUseCommonFiles": "false||false||0||true||N",
    "InpUseEmbeddedModel": "true||true||0||true||N",
    "InpDryRun": "true||true||0||true||N",
    "InpMagicNumber": "20260616||20260616||1||999999999||N",
    "InpBaseLot": "0.01||0.01||0.010000||10.000000||N",
    "InpStopAtrMultiple": "1.40||1.40||0.100000||10.000000||N",
    "InpTakeProfitAtrMultiple": "2.25||2.25||0.100000||10.000000||N",
    "InpMaxPositionsPerSymbol": "1||1||0||10||N",
    "InpEntryOnNewBarOnly": "true||true||0||true||N",
    "InpAiExitEnabled": "true||true||0||true||N",
    "InpProfitLockTrigger": "0.10||0.10||0.000000||5.000000||N",
    "InpProfitLockGiveback": "0.04||0.04||0.000000||1.000000||N",
    "InpCloseOnModelReversal": "true||true||0||true||N",
    "InpEmergencySpreadMultiplier": "2||2||1||10||N",
    "InpMaxRiskStateAgeMinutes": "0||0||0||10080||N",
    "InpLogRiskFallbackOnce": "true||true||0||true||N",
    "InpMaxDailyRealizedLoss": "5.00||5.00||0.000000||500.000000||N",
    "InpMinHoldMinutesBeforeReversalExit": "30||30||0||1440||N",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def write_unicode(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    path.write_text(normalized, encoding="utf-16")


def build_files(threshold: float, from_date: str, to_date: str, symbol: str, timeframe: str, execute_orders: bool = False) -> tuple[Path, Path, Path]:
    mode = "orders" if execute_orders else "dryrun"
    label = f"NativeOnnxBot.{symbol}.{timeframe}.thr{int(threshold * 100):02d}.{mode}"
    report = REPORT_DIR / f"{label}.htm"
    ini = PROFILE_DIR / f"{label}.ini"
    set_file = PROFILE_DIR / f"{label}.set"
    inputs = dict(BASE_INPUTS)
    inputs["InpMlProbabilityThreshold"] = f"{threshold:.2f}||{threshold:.2f}||0.000000||1.000000||N"
    if execute_orders:
        inputs["InpDryRun"] = "false||false||0||true||N"
    set_payload = "\n".join(f"{key}={value}" for key, value in inputs.items()) + "\n"
    ini_payload = "\n".join([
        "[Common]",
        "Login=78004317",
        "Server=FPMarketsLtd-Demo2",
        "Password=q1w2e3q1w2e3Q!",
        "[Tester]",
        "Expert=NativeOnnxBot.ex5",
        f"Symbol={symbol}",
        f"Period={timeframe}",
        "Optimization=0",
        "Model=4",
        f"FromDate={from_date}",
        f"ToDate={to_date}",
        "ForwardMode=0",
        "Deposit=500.00",
        "Currency=EUR",
        "ProfitInPips=0",
        "Leverage=100",
        "ExecutionMode=150",
        "OptimizationCriterion=0",
        "UseLocal=1",
        "UseRemote=0",
        "UseCloud=0",
        "Visual=0",
        f"Report=reports\\{label}",
        "ReplaceReport=1",
        "ShutdownTerminal=1",
        "[TesterInputs]",
        set_payload,
    ])
    write_unicode(set_file, set_payload)
    write_unicode(ini, ini_payload)
    return ini, set_file, report


def run_one(threshold: float, args: argparse.Namespace) -> dict[str, Any]:
    ini, set_file, report = build_files(threshold, args.from_date, args.to_date, args.symbol, args.timeframe, args.execute_orders_in_tester)
    started_at = utc_now()
    timed_out = False
    try:
        subprocess.run(
            [str(TERMINAL_EXE), "/portable", f"/config:{ini}"],
            cwd=str(TERMINAL_ROOT),
            check=False,
            timeout=args.timeout,
        )
    except subprocess.TimeoutExpired:
        timed_out = True
    time.sleep(args.settle_seconds)
    diag = diagnose(AGENT_LOG, TESTER_LOG, report)
    report_metrics = parse_report(report) if report.exists() else {"report_exists": False, "report_path": str(report)}
    diag.update({
        "threshold": threshold,
        "report_metrics": report_metrics,
        "execute_orders_in_tester": bool(args.execute_orders_in_tester),
        "ini": str(ini),
        "set_file": str(set_file),
        "started_at_utc": started_at,
        "terminal_timeout": timed_out,
    })
    return diag


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NativeOnnxBot threshold sweep in MT5 Strategy Tester.")
    parser.add_argument("--thresholds", default="0.68,0.72,0.76")
    parser.add_argument("--symbol", default="XAUEUR")
    parser.add_argument("--timeframe", default="M15")
    parser.add_argument("--from-date", default="2026.01.20")
    parser.add_argument("--to-date", default="2026.01.23")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--settle-seconds", type=int, default=3)
    parser.add_argument("--execute-orders-in-tester", action="store_true", help="Set InpDryRun=false inside Strategy Tester only.")
    args = parser.parse_args()
    thresholds = [float(x.strip()) for x in args.thresholds.split(",") if x.strip()]
    results = [run_one(threshold, args) for threshold in thresholds]
    PROJECT_REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out = PROJECT_REPORT_DIR / f"native_threshold_sweep_{utc_now().replace(':', '').replace('-', '')}.json"
    payload = {"schema_version": "native_threshold_sweep_v1", "created_at_utc": utc_now(), "results": results}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload | {"report_path": str(out)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
