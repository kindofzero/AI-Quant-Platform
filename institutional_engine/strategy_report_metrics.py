from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = PROJECT_DIR / "research" / "reports"
DEFAULT_REPORT = Path(r"D:\MT5_robot\FPMarketsPortable\reports\NativeOnnxBot.XAUEUR.M15.thr76.orders.htm")


class TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self.row: list[str] = []
        self.in_cell = False
        self.buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self.row = []
        if tag in {"td", "th"}:
            self.in_cell = True
            self.buf = []

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            text = data.strip()
            if text:
                self.buf.append(text)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self.in_cell:
            text = " ".join(x for x in self.buf if x).strip()
            if text:
                self.row.append(text)
            self.in_cell = False
        if tag == "tr" and self.row:
            self.rows.append(self.row)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_report(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-16", "utf-8-sig", "utf-8", "cp1251", "latin-1"):
        try:
            return raw.decode(encoding)
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


def parse_float(text: str | None) -> float | None:
    if text is None:
        return None
    cleaned = re.sub(r"[^0-9,\.\-]", "", text).replace(",", ".")
    if cleaned in {"", "-", "."}:
        return None
    try:
        return float(cleaned)
    except Exception:
        return None


def parse_int(text: str | None) -> int | None:
    value = parse_float(text)
    return int(value) if value is not None else None


def value_after(row: list[str], needle: str) -> str | None:
    for i, cell in enumerate(row[:-1]):
        if needle.lower() in cell.lower():
            return row[i + 1]
    return None


def parse_report(path: Path) -> dict[str, Any]:
    html = read_report(path)
    parser = TableParser()
    parser.feed(html)
    rows = parser.rows

    metrics: dict[str, Any] = {
        "schema_version": "native_strategy_report_metrics_v1",
        "created_at_utc": utc_now(),
        "report_path": str(path),
        "report_exists": path.exists(),
        "rows": len(rows),
    }

    # Stable row positions in MT5 HTML reports. Labels can be mojibake, values remain reliable.
    try:
        metrics["expert"] = rows[3][1]
        metrics["symbol"] = rows[4][1]
        metrics["period"] = rows[5][1]
        metrics["initial_deposit"] = parse_float(rows[32][1])
        metrics["history_quality"] = rows[35][1]
        metrics["bars"] = parse_int(rows[36][1])
        metrics["ticks"] = parse_int(rows[36][3])
        metrics["symbols"] = parse_int(rows[36][5])
        metrics["net_profit"] = parse_float(rows[37][1])
        metrics["gross_profit"] = parse_float(rows[37][3])
        metrics["gross_loss"] = parse_float(rows[37][5])
        metrics["balance_drawdown_abs"] = parse_float(rows[38][3])
        metrics["equity_drawdown_abs"] = parse_float(rows[38][5])
        metrics["profit_factor"] = parse_float(rows[40][1])
        metrics["expected_payoff"] = parse_float(rows[40][3])
        metrics["recovery_factor"] = parse_float(rows[40][5])
        metrics["sharpe_ratio"] = parse_float(rows[41][1])
        metrics["margin_level"] = parse_float(rows[41][3])
        metrics["z_score"] = rows[41][5]
        metrics["total_trades"] = parse_int(rows[44][1])
        metrics["short_trades"] = rows[44][3]
        metrics["long_trades"] = rows[44][5]
        metrics["total_deals"] = parse_int(rows[45][1])
        metrics["profit_trades"] = rows[45][3]
        metrics["loss_trades"] = rows[45][5]
    except Exception as exc:
        metrics["parse_warning"] = f"summary_position_parse_failed:{exc}"

    final_balance = None
    trade_rows: list[list[str]] = []
    deal_rows: list[list[str]] = []
    for row in rows:
        if len(row) >= 7 and row[2] == "XAUEUR" and row[3] in {"sell", "buy"}:
            trade_rows.append(row)
        if len(row) >= 12 and row[2] == "XAUEUR" and row[4] in {"in", "out", "inout"}:
            deal_rows.append(row)
            final_balance = parse_float(row[11]) or final_balance

    metrics["trade_rows"] = len(trade_rows)
    metrics["deal_rows"] = len(deal_rows)
    metrics["final_balance"] = final_balance
    if metrics.get("initial_deposit") is not None and final_balance is not None:
        metrics["balance_delta"] = round(final_balance - float(metrics["initial_deposit"]), 6)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out = REPORT_DIR / f"native_strategy_report_metrics_{utc_now().replace(':', '').replace('-', '')}.json"
    metrics["metrics_path"] = str(out)
    out.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse MT5 Strategy Tester HTML report metrics.")
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args()
    metrics = parse_report(Path(args.report))
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
