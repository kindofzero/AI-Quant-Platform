from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from runtime.job_client import LocalJobClient


def _payload_from_args(raw_json: str | None, payload_file: str | None) -> dict[str, object]:
    if payload_file:
        return json.loads(Path(payload_file).read_text(encoding="utf-8"))
    if raw_json:
        return json.loads(raw_json)
    return {}


def main() -> None:
    parser = argparse.ArgumentParser(description="Queue an AI Quant Platform local job.")
    parser.add_argument("--root", default=str(ROOT), help="Project root.")
    parser.add_argument("--kind", required=True, help="Job kind: noop, refresh_registry, backtest, training_run.")
    parser.add_argument("--payload-json", default=None, help="Inline JSON payload.")
    parser.add_argument("--payload-file", default=None, help="Path to JSON payload file.")
    args = parser.parse_args()
    payload = _payload_from_args(args.payload_json, args.payload_file)
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")
    result = LocalJobClient.from_root(args.root).enqueue(args.kind, payload)
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
