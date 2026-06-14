from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from feature_contract import validate_feature_contract


def main() -> None:
    expected = {
        "feature_profile_hash": "old_hash",
        "runtime_semantic_hash": "runtime_hash",
        "feature_columns": ["open", "high", "low", "close"],
    }
    runtime = {
        "feature_profile_hash": "new_hash",
        "runtime_semantic_hash": "runtime_hash",
        "feature_columns": ["open", "high", "low", "close", "strict_risk_gate", "strict_risk_bias"],
    }
    result = validate_feature_contract(expected, runtime)
    assert result["status"] == "passed", result
    assert result["feature_contract_degraded"] is True, result
    assert result["feature_contract_degradation_reason"] == "legacy_optional_runtime_features:strict_risk_gate,strict_risk_bias", result
    assert any(str(item).startswith("legacy_optional_runtime_features:") for item in result["warnings"]), result
    assert not result["errors"], result
    print("feature contract degraded smoke tests: ok")


if __name__ == "__main__":
    main()
