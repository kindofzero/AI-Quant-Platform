from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from research.supervisor import TradingResearchSupervisor


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the read-only AI Quant Research Agent cycle.")
    parser.add_argument(
        "--objective",
        default="Improve AI Quant Platform safely",
        help="Research objective written into supervisor artifacts.",
    )
    args = parser.parse_args()

    supervisor = TradingResearchSupervisor(PROJECT_ROOT)
    cycle = supervisor.run_cycle(objective=args.objective)

    print("Research Agent finished")
    print(f"Hypotheses: {len(cycle.hypotheses)}")
    print(f"Report: {cycle.report_path}")
    print(f"Context: {cycle.context_path}")
    print(f"Brief: {supervisor.research_brief_path.resolve()}")
    print(f"Next actions: {supervisor.next_actions_path.resolve()}")
    print(f"Codex request: {supervisor.latest_codex_request_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
