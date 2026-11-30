
"""Integration tests for Module 2 synthetic behavior analysis."""

import json
from pathlib import Path

import pandas as pd
import pytest

from modules import registry


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "endpoint_id, expected_score",
    [
        ("HOST-001", 40.61),
        ("HOST-019", 52.51),
        ("HOST-016", 50.50),
    ]
)
def test_behavior_detector_runtime(endpoint_id, expected_score):

    spec = next(
        s for s in registry.MODULE_SPECS
        if s.key == "module2"
    )

    data_dir = ROOT / "data" / "endpoint_logs"

    events = pd.concat(
        [
            pd.read_csv(
                data_dir / "module2_calibration_events.csv"
            ),
            pd.read_csv(
                data_dir / "module2_evaluation_events.csv"
            ),
        ],
        ignore_index=True
    )

    assert registry.inspect_module(spec).ready

    result = registry.call_module(
        spec,
        endpoint_id=endpoint_id,
        events=events
    )

    assert result.ok, result.message

    payload = result.payload

    assert payload["endpoint_id"] == endpoint_id
    assert payload["risk_score"] == pytest.approx(expected_score)
    assert payload["total_events"] == 500
    assert payload["windows_analyzed"] > 0

    assert len(payload["indicators"]) == 4
    assert len(payload["timeseries"]) > 0
    assert len(payload["events"]) == 500

    assert all(
        event["endpoint_id"] == endpoint_id
        for event in payload["events"]
    )

    json.dumps(payload, allow_nan=False)
