"""Registry behavior when detector modules and config artifacts are absent."""

from __future__ import annotations

import json
import sys
import types

from modules import registry
from modules.registry import NOT_INTEGRATED, call_module, inspect_module


def test_missing_modules_are_not_integrated(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "ARTIFACTS_DIR", tmp_path)
    monkeypatch.setattr(registry, "_import_module", lambda name: (None, None))
    snapshot = [inspect_module(spec) for spec in registry.MODULE_SPECS]
    assert [item.spec.key for item in snapshot] == ["module1", "module2", "module3"]
    for item in snapshot:
        assert item.state == "not_integrated"
        assert item.ready is False
        assert item.user_message.startswith(NOT_INTEGRATED)
        assert item.config_present is False


def test_missing_module_call_does_not_raise(monkeypatch):
    monkeypatch.setattr(registry, "_import_module", lambda name: (None, None))
    result = call_module(
        registry.MODULE_SPECS[0],
        package_name="example-package",
        version=None,
    )
    assert result.ok is False
    assert result.payload is None
    assert result.message.startswith(NOT_INTEGRATED)


def test_invalid_config_is_reported_without_crashing(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "ARTIFACTS_DIR", tmp_path)
    (tmp_path / "module1_config.json").write_text("{", encoding="utf-8")
    status = inspect_module(registry.MODULE_SPECS[0])
    assert status.state == "not_integrated"
    assert status.config_present is True
    assert status.config_readable is False
    assert status.user_message.startswith(NOT_INTEGRATED)


def test_ready_module_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "ARTIFACTS_DIR", tmp_path)
    (tmp_path / "module2_config.json").write_text(
        json.dumps({"source": "unit-fixture"}),
        encoding="utf-8",
    )
    fake = types.ModuleType("modules.behavior_detector")

    def assess_endpoint(endpoint_id, events, config):
        assert config["source"] == "unit-fixture"
        assert endpoint_id is None
        return {"risk_score": 15, "indicators": [], "timeseries": [], "events": []}

    fake.assess_endpoint = assess_endpoint
    monkeypatch.setitem(sys.modules, "modules.behavior_detector", fake)

    spec = registry.MODULE_SPECS[1]
    status = inspect_module(spec)
    assert status.ready is True
    result = call_module(spec, endpoint_id=None, events=None)
    assert result.ok is True
    assert result.payload == {
        "risk_score": 15,
        "indicators": [],
        "timeseries": [],
        "events": [],
    }


def test_non_dict_payload_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "ARTIFACTS_DIR", tmp_path)
    (tmp_path / "module3_config.json").write_text("{}", encoding="utf-8")
    fake = types.ModuleType("modules.correlation_engine")
    fake.correlate = lambda **kwargs: ["not-an-object"]
    monkeypatch.setitem(sys.modules, "modules.correlation_engine", fake)

    result = call_module(registry.MODULE_SPECS[2], scenario="G4")
    assert result.ok is False
    assert result.message.startswith(NOT_INTEGRATED)


def test_entrypoint_exception_is_contained(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "ARTIFACTS_DIR", tmp_path)
    (tmp_path / "module1_config.json").write_text("{}", encoding="utf-8")
    fake = types.ModuleType("modules.supply_chain_detector")

    def assess_package(**kwargs):
        raise RuntimeError("boom")

    fake.assess_package = assess_package
    monkeypatch.setitem(sys.modules, "modules.supply_chain_detector", fake)

    result = call_module(registry.MODULE_SPECS[0], package_name="left-pad", version=None)
    assert result.ok is False
    assert "RuntimeError" in result.message


def test_artifact_paths_stay_inside_the_project():
    root = registry.PROJECT_ROOT
    assert registry.ARTIFACTS_DIR == root / "artifacts"
    assert str(registry.ARTIFACTS_DIR).startswith(str(root))
    for spec in registry.MODULE_SPECS:
        config_path = registry.ARTIFACTS_DIR / spec.config_filename
        assert config_path.parent == registry.ARTIFACTS_DIR


def test_module_without_artifact_is_not_ready(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "ARTIFACTS_DIR", tmp_path)
    fake = types.ModuleType("modules.supply_chain_detector")
    fake.assess_package = lambda **kwargs: {}
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    status = inspect_module(registry.MODULE_SPECS[0])
    assert not status.ready
    assert "calibrated artifact" in status.user_message


def test_invalid_config_with_available_module(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "ARTIFACTS_DIR", tmp_path)
    fake = types.ModuleType("modules.supply_chain_detector")
    fake.assess_package = lambda **kwargs: {}
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    path = tmp_path / "module1_config.json"
    for content in ("{", "[]", "null"):
        path.write_text(content, encoding="utf-8")
        assert not inspect_module(registry.MODULE_SPECS[0]).ready
        assert not call_module(registry.MODULE_SPECS[0]).ok
