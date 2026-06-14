from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import AppConfig
from main import TradingApplication


def smoke_recovery_completion_stage() -> None:
    app = TradingApplication.__new__(TradingApplication)
    app.root = ROOT / ".runtime" / "tests" / "training_recovery_smoke"
    app.config = AppConfig(stack_family="mamba2_ssd_lab")
    shutil.rmtree(app.root, ignore_errors=True)

    manifest_path = app.root / "source_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text("{}", encoding="utf-8")

    checkpoint_path = app._write_training_recovery_checkpoint(
        symbol="XAUEUR",
        timeframe="M15",
        stage="manifest_components_running",
        status="running",
        source_manifest_path=manifest_path,
        message="Smoke running checkpoint.",
    )
    app._complete_training_recovery_checkpoint(
        checkpoint_path,
        summary={"status": "trained_with_warnings", "promotion_status": "not_promoted"},
        stage="not_promoted_previous_restored",
        message="Smoke not promoted.",
    )

    payload = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    assert payload["status"] == "completed"
    assert payload["stage"] == "not_promoted_previous_restored"
    assert payload["promotion_status"] == "not_promoted"
    assert payload["summary"]["promotion_status"] == "not_promoted"
    assert payload["message"] == "Smoke not promoted."

    shutil.rmtree(app.root, ignore_errors=True)


def main() -> int:
    smoke_recovery_completion_stage()
    print("training recovery smoke tests: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
