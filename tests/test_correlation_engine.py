
import pandas as pd
import pytest

from modules import correlation_engine as engine


@pytest.fixture
def config():
    return {
        "package_threshold": 33.127,
        "endpoint_threshold": 50.08,
        "window_threshold": 50.08,
        "observation_window_hours": 24,
        "alpha": 0.5
    }


@pytest.fixture
def package():
    return {
        "package": "test-package",
        "version": "1.0.0",
        "risk_score": 70.0,
        "error": None
    }


@pytest.fixture
def endpoint():
    return {
        "endpoint_id": "TEST-HOST",
        "risk_score": 65.0
    }


@pytest.fixture
def installation():
    return {
        "timestamp": "2026-01-01T10:00:00Z",
        "package": "test-package",
        "version": "1.0.0",
        "endpoint": "TEST-HOST",
        "source": "synthetic"
    }


@pytest.fixture
def mock_behavior(monkeypatch):
    monkeypatch.setattr(
        engine,
        "suspicious_onsets",
        lambda *args: [
            pd.Timestamp("2026-01-01T11:00:00Z")
        ]
    )


def test_valid_correlation(
    package, endpoint, installation,
    config, mock_behavior
):
    result = engine.correlate(
        "test", package, endpoint,
        [installation], config
    )

    assert result["correlated"] is True
    assert result["correlated_risk_score"] == pytest.approx(67.5)


@pytest.mark.parametrize(
    "field,value",
    [
        ("package", "different-package"),
        ("version", "2.0.0"),
        ("endpoint", "OTHER-HOST"),
        ("source", "unknown"),
        ("timestamp", "invalid")
    ]
)
def test_invalid_relationship(
    field, value, package, endpoint,
    installation, config, mock_behavior
):
    installation[field] = value

    result = engine.correlate(
        "test", package, endpoint,
        [installation], config
    )

    assert result["correlated"] is False


@pytest.mark.parametrize(
    "timestamp,expected",
    [
        ("2026-01-01T10:59:59Z", True),
        ("2026-01-01T11:00:00Z", False),
        ("2026-01-01T12:00:00Z", False),
        ("2025-12-31T11:00:00Z", True),
        ("2025-12-31T10:59:59Z", False)
    ]
)
def test_temporal_boundaries(
    timestamp, expected, package, endpoint,
    installation, config, mock_behavior
):
    installation["timestamp"] = timestamp

    result = engine.correlate(
        "test", package, endpoint,
        [installation], config
    )

    assert result["correlated"] is expected


@pytest.mark.parametrize(
    "package_score,endpoint_score",
    [
        (10, 65),
        (70, 10),
        (10, 10)
    ]
)
def test_independent_thresholds(
    package_score, endpoint_score,
    package, endpoint, installation,
    config, mock_behavior
):
    package["risk_score"] = package_score
    endpoint["risk_score"] = endpoint_score

    result = engine.correlate(
        "test", package, endpoint,
        [installation], config
    )

    assert result["correlated"] is False


def test_missing_installation(
    package, endpoint, config, mock_behavior
):
    result = engine.correlate(
        "test", package, endpoint,
        None, config
    )

    assert result["correlated"] is False


def test_missing_detector(
    endpoint, installation, config
):
    result = engine.correlate(
        "test", None, endpoint,
        [installation], config
    )

    assert result["correlated"] is False


def test_scenario_label_independence(
    package, endpoint, installation,
    config, mock_behavior
):
    results = [
        engine.correlate(
            label, package, endpoint,
            [installation], config
        )
        for label in ["G1", "G2", "G3", "G4", "G5"]
    ]

    assert all(
        result == results[0]
        for result in results
    )
