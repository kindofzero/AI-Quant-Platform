from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from runtime.job_client import LocalJobClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Show recent AI Quant Platform diagnostics.")
    parser.add_argument("--root", default=".", help="Project root. Default: current directory.")
    parser.add_argument("--limit", type=int, default=20, help="Maximum records to show.")
    parser.add_argument("--category", default="", help="Optional exact category filter.")
    parser.add_argument("--severity", default="", help="Optional exact severity filter.")
    parser.add_argument("--json", action="store_true", help="Print JSON payload.")
    parser.add_argument("--clear", action="store_true", help="Clear diagnostics after creating a backup.")
    args = parser.parse_args()

    client = LocalJobClient.from_root(Path(args.root).resolve())
    if args.clear:
        print(json.dumps(client.clear_diagnostics(), indent=2, ensure_ascii=False))
        return

    payload = client.list_diagnostics(
        limit=args.limit,
        category=args.category or None,
        severity=args.severity or None,
    )
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
        return

    print(f"Diagnostics: {payload.get('total', 0)} shown | path={payload.get('path', '-')}")
    for item in payload.get("items", []):
        if not isinstance(item, dict):
            continue
        print(
            f"- {item.get('ts', '-')} | {item.get('severity', '-')} | {item.get('category', '-')} | "
            f"{item.get('source', '-')} | {item.get('message', '-')}"
        )
        next_step = str(item.get("next_step", "") or "").strip()
        if next_step:
            print(f"  next: {next_step}")


if __name__ == "__main__":
    main()
