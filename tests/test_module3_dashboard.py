"""Integration tests on Chaitra's committed evidence, without data generation."""
import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard import correlation

ROOT = Path(__file__).resolve().parents[1]


def open_page(page):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    if page == "Endpoint Analysis":
        next(r for r in app.radio if r.label == "Data source").set_value("Built-in synthetic dataset").run()
    if page == "Incident Investigation":
        next(r for r in app.radio if r.label == "Investigation inputs").set_value("Provided scenarios").run()
    return app


def test_all_supplied_cases_reproduce_component_scores_without_labels(monkeypatch):
    expected = pd.read_csv(ROOT / "results/module3/standalone_detector_scores.csv").set_index("scenario_id")
    predictions = pd.read_csv(ROOT / "results/module3/grouped_cv_predictions.csv").set_index("scenario_id")
    from modules.correlation_engine import correlate
    config = json.loads((ROOT / "artifacts/module3_config.json").read_text())
    original = correlation.read_csv
    paths = []

    def tracked_read(path):
        paths.append(path)
        assert "ground_truth" not in path and "results/" not in path
        return original(path)

    monkeypatch.setattr(correlation, "read_csv", tracked_read)
    for scenario_id, row in expected.iterrows():
        record = correlation.run_case(scenario_id)
        result = record["result"]
        assert result["package_risk_score"] == pytest.approx(row.package_score)
        assert result["endpoint_risk_score"] == pytest.approx(row.endpoint_score)
        assert isinstance(result["correlated"], bool)
        fold = predictions.loc[scenario_id]
        replay = correlate("test", record["package"], record["endpoint"], result["installation_records"], {**config, "window_threshold": float(fold.selected_window_threshold)})
        assert replay["correlated"] == bool(fold.correlation_prediction)
    assert len(set(paths)) == 3


def test_investigation_renders_linked_and_unrelated_cases_and_persists():
    app = open_page("Incident Investigation")
    app.button[0].click().run()
    assert not app.exception and not app.error
    assert app.session_state["correlation_display"]["result"]["correlated"]
    assert app.metric[2].value != "—"
    app.sidebar.radio[0].set_value("Overview").run()
    assert app.metric[3].value == "1"
    app.sidebar.radio[0].set_value("Incident Investigation").run()
    assert app.metric[2].value != "—"
    app.selectbox[0].set_value("G5: Suspicious but unrelated events").run()
    assert not app.metric
    app.button[0].click().run()
    assert not app.exception and not app.error
    result = app.session_state["correlation_display"]["result"]
    assert result["package_flagged"] and result["endpoint_flagged"]
    assert not result["correlated"]
    assert app.metric[2].value == "—"


def test_combined_evaluation_displays_actual_nested_metrics():
    app = open_page("Research and Performance")
    summary = json.loads((ROOT / "results/evaluation_summary.json").read_text())
    for name in ("RansomChain", "Supply-chain only", "Behavior only"):
        app.selectbox[1].set_value(name).run()
        assert not app.exception
        assert app.metric[0].value == f"{summary['precision'][name]:.3f}"
        assert app.metric[2].value == f"{summary['f1'][name]:.3f}"
    assert len(app.get("plotly_chart")) == 5


@pytest.mark.parametrize("field,value", [("source", "real"), ("timestamp", "invalid"), ("endpoint", "")])
def test_installation_upload_validation(field, value):
    row = {"timestamp": "2026-01-01T10:00:00Z", "package": "example", "version": "1.0.0", "endpoint": "HOST-1", "source": "synthetic"}
    row[field] = value
    with pytest.raises(ValueError):
        correlation.validate_installations(pd.DataFrame([row]))


def test_installation_labels_are_not_forwarded():
    row = {"timestamp": "2026-01-01T10:00:00Z", "package": "example", "version": "1.0.0", "endpoint": "HOST-1", "source": "synthetic", "ground_truth": 1, "group": "G1"}
    assert list(correlation.validate_installations(pd.DataFrame([row])).columns) == correlation.INSTALL_FIELDS


def test_missing_scenario_evidence_is_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(correlation, "ROOT", tmp_path)
    app = open_page("Incident Investigation")
    assert any("Scenario data unavailable" in item.value for item in app.info)
    app.button[0].click().run()
    assert not app.exception


def test_saved_cv_metrics_and_family_separation():
    predictions = pd.read_csv(ROOT / "results/module3/grouped_cv_predictions.csv")
    assert predictions.groupby("template_group").fold.nunique().eq(1).all()
    assert predictions.scenario_id.nunique() == 100
    summary = json.loads((ROOT / "results/evaluation_summary.json").read_text())
    target = predictions.ground_truth == 1
    for label, field in (("Supply-chain only", "package_prediction"), ("Behavior only", "endpoint_prediction"), ("RansomChain", "correlation_prediction")):
        positive = predictions[field] == 1
        tp, fp = int((target & positive).sum()), int((~target & positive).sum())
        fn, tn = int((target & ~positive).sum()), int((~target & ~positive).sum())
        assert summary["confusion_matrices"][label] == [[tn, fp], [fn, tp]]
        assert summary["precision"][label] == pytest.approx(tp / (tp + fp))
        assert summary["recall"][label] == pytest.approx(tp / (tp + fn))
        assert summary["f1"][label] == pytest.approx(2 * tp / (2 * tp + fp + fn))
        assert summary["false_positive_rate"][label] == pytest.approx(fp / (fp + tn))
