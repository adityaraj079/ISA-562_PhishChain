"""Offline tests for Module 1 (no network: fixtures and in-memory packuments only)."""

from __future__ import annotations

import json
import math

import pytest

from modules import registry
from modules import supply_chain_detector as det
from modules.registry import ARTIFACTS_DIR


@pytest.fixture(scope="module")
def config() -> dict:
    return json.loads((ARTIFACTS_DIR / "module1_config.json").read_text(encoding="utf-8"))


def _pk(versions: list[dict]) -> dict:
    pk = {"name": "unit-pkg", "dist-tags": {"latest": versions[-1]["version"]}, "time": {}, "versions": {}}
    for v in versions:
        pk["versions"][v["version"]] = {
            "name": "unit-pkg", "version": v["version"], "scripts": v.get("scripts", {}),
            "dependencies": v.get("deps", {}), "maintainers": [{"name": v.get("pub", "alice")}],
            "_npmUser": {"name": v.get("pub", "alice")}, "repository": {"url": "git+https://github.com/a/unit-pkg.git"},
            "dist": {"unpackedSize": v.get("size", 1000), "fileCount": v.get("files", 4)},
        }
        pk["time"][v["version"]] = v["time"]
    return pk


def test_config_is_calibrated(config):
    assert set(config["weights"]) == set(det.FEATURE_NAMES)
    assert all(w >= 0 for w in config["weights"].values())
    assert math.isclose(sum(config["weights"].values()), 1.0, abs_tol=1e-3)
    assert 0 < config["threshold"] <= config["high_threshold"] <= 100


def test_feature_extraction_detects_hijack_traits():
    pk = _pk([
        {"version": "1.0.0", "time": "2020-01-01T00:00:00Z"},
        {"version": "1.0.1", "time": "2020-02-01T00:00:00Z"},
        {"version": "1.0.2", "time": "2023-02-01T00:00:00Z", "pub": "mallory",
         "scripts": {"postinstall": "node x.js"}, "deps": {"evil": "1"}, "size": 5000},
    ])
    raw, ev = det.extract_features(pk, "1.0.2", ["lodash"])
    assert raw["install_script_added"] == 1.0
    assert raw["new_publisher"] == 1.0
    assert raw["new_dependencies"] == 1.0
    assert raw["dormancy"] > 1000
    assert ev["previous_version"] == "1.0.1"


def test_missing_metadata_is_none_and_scores_zero(config):
    pk = _pk([{"version": "1.0.0", "time": "2020-01-01T00:00:00Z"}])
    raw, _ = det.extract_features(pk, "1.0.0", config["popular_packages"])
    assert raw["dormancy"] is None and raw["new_publisher"] is None
    norm = det.normalize_features(raw, config["normalization_caps"])
    score, contrib = det.weighted_score(norm, config["weights"])
    assert score == pytest.approx(0.0)
    assert all(v >= 0 for v in contrib.values())


def test_normalization_is_bounded(config):
    raw = {f: 1e9 for f in det.FEATURE_NAMES}
    norm = det.normalize_features(raw, config["normalization_caps"])
    assert all(0.0 <= v <= 1.0 for v in norm.values())
    score, _ = det.weighted_score(norm, config["weights"])
    assert score == pytest.approx(100.0)


def test_typosquat_detection():
    assert det.typosquat_target("lodahs", ["lodash"])[0] == "lodash"
    assert det.typosquat_target("lodash", ["lodash"]) == (None, None)


def test_harmless_fixtures_rank_as_expected(config):
    hijacked = det.assess_package("ransomchain-test-hijacked-utils", None, config, allow_network=False)
    before = det.assess_package("ransomchain-test-hijacked-utils", "1.0.2", config, allow_network=False)
    benign = det.assess_package("ransomchain-test-benign-utils", None, config, allow_network=False)
    assert hijacked["flagged"] is True and hijacked["metadata"]["simulated"] is True
    assert benign["flagged"] is False and before["flagged"] is False
    assert hijacked["risk_score"] > before["risk_score"]
    for ind in hijacked["indicators"]:
        assert {"name", "severity", "evidence"} <= set(ind)
    assert "not definitive proof" in hijacked["disclaimer"]


def test_errors_are_returned_not_raised(config):
    bad = det.assess_package("Bad Name!", None, config, allow_network=False)
    assert bad["risk_score"] is None and "error" in bad
    missing = det.assess_package("ransomchain-test-does-not-exist", None, config, allow_network=False)
    assert missing["risk_score"] is None and "error" in missing
    wrong_version = det.assess_package("ransomchain-test-benign-utils", "9.9.9", config, allow_network=False)
    assert wrong_version["risk_score"] is None and "available_versions" in wrong_version["metadata"]


def test_offline_snapshot_fallback(config):
    result = det.assess_package("event-stream", None, config, allow_network=False)
    assert result["risk_score"] is not None
    assert "snapshot" in result["metadata"]["source"]


def test_registry_reports_module1_ready():
    status = registry.inspect_module(registry.MODULE_SPECS[0])
    assert status.ready, status.user_message
    result = registry.call_module(registry.MODULE_SPECS[0], package_name="ransomchain-test-buildtool", version=None)
    assert result.ok and 0 <= result.payload["risk_score"] <= 100
