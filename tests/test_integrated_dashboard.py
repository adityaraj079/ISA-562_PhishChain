"""Exercise teammate modules through the UI using only committed offline data."""
import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.pages.endpoint_analysis import validate_events, load_sample_events
from modules.behavior_detector import assess_endpoint

ROOT = Path(__file__).resolve().parents[1]


def open_page(name):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.sidebar.radio[0].set_value(name).run()
    assert not app.exception
    return app


def test_package_versions_and_result_survive_navigation():
    app = open_page("Package Scanner")
    app.text_input[0].set_value("ransomchain-test-hijacked-utils").run()
    app.button[0].click().run()
    assert not app.exception
    assert "1.0.0" in app.selectbox[0].options
    assert any("Simulated metadata" in item.value for item in app.info)
    app.selectbox[0].set_value("1.0.0").run()
    app.button[0].click().run()
    assert app.session_state["latest_package_result"]["version"] == "1.0.0"
    app.sidebar.radio[0].set_value("Overview").run()
    assert app.metric[0].value == "2"
    app.sidebar.radio[0].set_value("Package Scanner").run()
    assert not app.exception
    assert app.text_input[0].value == "ransomchain-test-hijacked-utils"
    assert any("1.0.0" in item.value for item in app.caption)


def test_package_module_errors_are_visible_without_network():
    app = open_page("Package Scanner")
    app.text_input[0].set_value("ransomchain-test-does-not-exist").run()
    app.button[0].click().run()
    assert not app.exception
    assert any("No local test fixture" in item.value for item in app.error)


def test_endpoint_assessment_and_download_reruns():
    app = open_page("Endpoint Analysis")
    app.selectbox[1].select_index(1).run()
    app.button[0].click().run()
    assert not app.exception
    assert not app.error
    record = app.session_state["latest_endpoint_result"]
    assert record["source"] == "Built-in synthetic evaluation dataset"
    assert 0 <= record["result"]["risk_score"] <= 100
    app.run()
    assert any(metric.label == "Behavioral risk score" for metric in app.metric)
    app.sidebar.radio[0].set_value("Incident Investigation").run()
    assert app.metric[1].value != "—"
    assert app.metric[2].value == "—"
    app.sidebar.radio[0].set_value("Endpoint Analysis").run()
    assert not app.exception
    assert any(metric.label == "Behavioral risk score" for metric in app.metric)
    app.selectbox[0].set_value("calibration").run()
    assert not any(metric.label == "Behavioral risk score" for metric in app.metric)


def test_owner_evaluations_render_separately():
    app = open_page("Research and Performance")
    for module in ("Module 1", "Module 2"):
        app.selectbox[0].set_value(module).run()
        assert not app.exception
        assert len(app.metric) == 4
        assert all(metric.value != "—" for metric in app.metric)
    assert any("Grouped cross-validation" in item.value for item in app.warning)


def test_endpoint_schema_rejects_unknown_events_and_strips_labels():
    frame = load_sample_events().head(20)
    frame["ground_truth"] = "must not reach inference"
    assert "ground_truth" not in validate_events(frame).columns
    frame.loc[0, "event_type"] = "unsupported"
    with pytest.raises(ValueError, match="Unsupported event_type"):
        validate_events(frame)


def test_endpoint_saved_evaluation_is_reproduced():
    config = json.loads((ROOT / "artifacts/module2_config.json").read_text())
    events = validate_events(load_sample_events())
    calibration = load_sample_events("calibration")
    assert set(events.endpoint_id).isdisjoint(calibration.endpoint_id)
    expected = pd.read_csv(ROOT / "results/module2_evaluation_results.csv")
    for _, row in expected.iterrows():
        result = assess_endpoint(row["endpoint_id"], events, config)
        assert result["risk_score"] == pytest.approx(row["risk_score"], abs=0.01)
