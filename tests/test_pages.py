"""Every navigation section renders while the detection modules are absent."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app.py"
PAGES = [
    "Overview",
    "Package Scanner",
    "Endpoint Analysis",
    "Incident Investigation",
    "Research and Performance",
]


@pytest.fixture(autouse=True)
def isolated_integrations(tmp_path, monkeypatch):
    """Keep scaffold tests independent of future teammate modules and artifacts."""
    from modules import registry
    from dashboard.pages import research

    for spec in registry.MODULE_SPECS:
        monkeypatch.delitem(sys.modules, spec.import_name, raising=False)
    monkeypatch.setattr(registry, "ARTIFACTS_DIR", tmp_path)
    monkeypatch.setattr(
        registry, "_import_module", lambda name: (sys.modules.get(name), None)
    )
    monkeypatch.setattr(research, "SUMMARY_PATH", tmp_path / "evaluation_summary.json")


def _text(at: AppTest) -> str:
    chunks = []
    for collection in (
        at.title,
        at.header,
        at.subheader,
        at.markdown,
        at.caption,
        at.info,
        at.success,
        at.warning,
        at.error,
        at.metric,
    ):
        for element in collection:
            chunks.append(str(getattr(element, "value", "")))
    return "\n".join(chunks)


def _open(page: str) -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not at.exception
    if page != "Overview":
        at.sidebar.radio[0].set_value(page).run()
    assert not at.exception
    if page == "Endpoint Analysis":
        next(r for r in at.radio if r.label == "Data source").set_value("Built-in synthetic dataset").run()
    if page == "Incident Investigation":
        next(r for r in at.radio if r.label == "Investigation inputs").set_value("Provided scenarios").run()
    return at


def test_each_section_loads():
    for page in PAGES:
        at = _open(page)
        assert at.sidebar.radio[0].value == page
        assert page.split()[0] in _text(at) or page in _text(at)


def test_package_scan_reports_missing_module():
    at = _open("Package Scanner")
    at.text_input[0].set_value("example-package").run()
    at.button[0].click().run()
    assert not at.exception
    assert "Module not integrated" in _text(at)


def test_endpoint_analysis_reports_missing_module():
    at = _open("Endpoint Analysis")
    at.button[0].click().run()
    assert not at.exception
    assert "Module not integrated" in _text(at)


def test_correlation_reports_missing_module():
    at = _open("Incident Investigation")
    labels = " ".join(str(option) for option in at.selectbox[0].options)
    for group in (
        "G1: Linked supply-chain threat",
        "G2: Suspicious package only",
        "G3: Suspicious endpoint behavior only",
        "G4: Benign activity",
        "G5: Suspicious but unrelated events",
    ):
        assert group in labels
    at.button[0].click().run()
    assert not at.exception
    assert "Module not integrated" in _text(at)


def test_research_page_has_no_measured_results():
    at = _open("Research and Performance")
    text = _text(at)
    assert "Not measured" in text
    assert "Precision" in text
    for metric in at.metric:
        assert metric.value == "—"


def test_invalid_scores_are_not_presented_as_findings():
    from dashboard.components import risk_score_value

    for value in (None, True, False, -1, 101, float("nan"), float("inf"), "50"):
        assert risk_score_value(value) == "—"
    for value in (0, 50.5, 100):
        assert risk_score_value(value) == value


def test_ready_modules_wait_for_input_integration(tmp_path, monkeypatch):
    import types
    from modules import registry

    spec = next(
        s for s in registry.MODULE_SPECS
        if s.key == "module3"
    )

    fake = types.ModuleType(spec.import_name)

    def unexpected_call(**kwargs):
        raise AssertionError("Must not assess absent research inputs")

    setattr(fake, spec.entrypoint, unexpected_call)
    monkeypatch.setitem(sys.modules, spec.import_name, fake)

    (tmp_path / spec.config_filename).write_text(
        "{}", encoding="utf-8"
    )

    at = _open("Incident Investigation")
    at.button[0].click().run()

    assert not at.exception
    assert "Input integration pending" in _text(at)
    assert "AssertionError" not in _text(at)


def test_endpoint_rejects_incomplete_configuration(tmp_path, monkeypatch):
    import types
    from modules import registry

    spec = next(
        s for s in registry.MODULE_SPECS
        if s.key == "module2"
    )

    fake = types.ModuleType(spec.import_name)
    calls = []

    def unexpected_call(**kwargs):
        calls.append(kwargs)
        raise AssertionError("Invalid configuration")

    setattr(fake, spec.entrypoint, unexpected_call)
    monkeypatch.setitem(sys.modules, spec.import_name, fake)

    (tmp_path / spec.config_filename).write_text(
        "{}", encoding="utf-8"
    )

    at = _open("Endpoint Analysis")
    at.button[0].click().run()

    assert not at.exception
    assert at.error
    assert not calls


def test_invalid_evaluation_artifact_keeps_placeholder_layout(tmp_path, monkeypatch):
    from dashboard.pages import research

    path = tmp_path / "evaluation_summary.json"
    monkeypatch.setattr(research, "SUMMARY_PATH", path)
    for content in ("{", "[]"):
        path.write_text(content, encoding="utf-8")
        at = _open("Research and Performance")
        assert not at.exception
        assert at.warning
        assert all(metric.value == "—" for metric in at.metric)
