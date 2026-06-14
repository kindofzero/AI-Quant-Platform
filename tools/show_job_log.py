from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from runtime.job_client import LocalJobClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Print a local AI Quant Platform job log.")
    parser.add_argument("job_id", help="Job id from .runtime/jobs.")
    parser.add_argument("--root", default=str(Path.cwd()), help="Project root. Defaults to current working directory.")
    parser.add_argument("--max-chars", type=int, default=20000, help="Maximum trailing characters to print.")
    args = parser.parse_args()

    payload = LocalJobClient.from_root(args.root).get_job_log(args.job_id, max_chars=args.max_chars)
    if payload.get("error"):
        raise SystemExit(f"{payload.get('error')}: {payload.get('job_id', args.job_id)}")
    print(f"# job_id: {payload.get('job_id', args.job_id)}")
    print(f"# source: {payload.get('source', '-')}")
    print(f"# path: {payload.get('path', '-')}")
    if payload.get("truncated"):
        print("# note: output is truncated to the requested tail")
    print(payload.get("text", ""))


if __name__ == "__main__":
    main()
