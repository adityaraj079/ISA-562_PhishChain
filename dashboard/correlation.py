"""Input adapters for Chaitra's correlation engine; no scoring or calibration logic."""
from __future__ import annotations

import gzip
import importlib
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from modules import registry

ROOT = Path(__file__).resolve().parents[1]
INSTALL_FIELDS = ["timestamp", "package", "version", "endpoint", "source"]


@st.cache_data(show_spinner=False)
def _read_csv(path: str, modified: int) -> pd.DataFrame:
    return pd.read_csv(path)


def read_csv(relative: str) -> pd.DataFrame:
    path = ROOT / relative
    return _read_csv(str(path), path.stat().st_mtime_ns)


def manifest() -> pd.DataFrame:
    frame = read_csv("data/installation_logs/module3_package_manifest.csv")
    required = {"scenario_id", "package", "version", "provenance", "metadata_file"}
    if not required.issubset(frame.columns) or frame.scenario_id.duplicated().any():
        raise ValueError("Scenario manifest is missing fields or has duplicate IDs.")
    return frame


def validate_installations(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty or not set(INSTALL_FIELDS).issubset(frame.columns):
        raise ValueError("Installation records require timestamp, package, version, endpoint, and source.")
    if len(frame) > 10_000:
        raise ValueError("Upload at most 10,000 installation records.")
    frame = frame[INSTALL_FIELDS].copy()
    for column in INSTALL_FIELDS:
        if not frame[column].map(lambda x: isinstance(x, str) and bool(x.strip())).all():
            raise ValueError(f"Installation {column} must contain nonempty strings.")
    if not frame.source.str.lower().eq("synthetic").all():
        raise ValueError("Only installation records marked source=synthetic are supported.")
    timestamps = pd.to_datetime(frame.timestamp, utc=True, errors="coerce")
    if timestamps.isna().any():
        raise ValueError("Invalid installation timestamp.")
    frame["timestamp"] = timestamps.map(lambda x: x.isoformat())
    frame["source"] = "synthetic"
    return frame


def run_case(scenario_id: str) -> dict:
    """Re-run the supplied evidence using the owners' functions, never saved predictions."""
    from dashboard.pages.endpoint_analysis import validate_events

    for spec in registry.MODULE_SPECS:
        status = registry.inspect_module(spec)
        if not status.ready:
            raise ValueError(status.user_message)
    rows = manifest().loc[lambda frame: frame.scenario_id == scenario_id]
    if len(rows) != 1:
        raise ValueError("Unknown scenario ID.")
    row = rows.iloc[0]
    metadata_path = (ROOT / row.metadata_file).resolve()
    if not metadata_path.is_relative_to((ROOT / "data/module3_package_metadata").resolve()):
        raise ValueError("Scenario metadata must stay inside the supplied metadata directory.")
    with gzip.open(metadata_path, "rt", encoding="utf-8") as stream:
        packument = json.load(stream)
    events = read_csv("data/endpoint_logs/module3_endpoint_events.csv")
    events = validate_events(events.loc[events.scenario_id == scenario_id])
    hosts = events.endpoint_id.unique()
    if len(hosts) != 1:
        raise ValueError("A scenario must have exactly one endpoint.")
    installations = read_csv("data/installation_logs/module3_installations.csv")
    installations = validate_installations(installations.loc[installations.scenario_id == scenario_id])
    config1 = json.loads((registry.ARTIFACTS_DIR / "module1_config.json").read_text())
    module1 = importlib.import_module("modules.supply_chain_detector")
    # This is the same offline Module 1 entrypoint used by the owner's evaluation notebook.
    scored = module1.score_version(packument, row.version, config1)
    package = {"package": row.package, "version": row.version,
               "risk_score": float(scored["score"]), "error": None}
    endpoint = registry.call_module(registry.MODULE_SPECS[1], endpoint_id=hosts[0], events=events)
    if not endpoint.ok:
        raise ValueError(endpoint.message)
    correlated = registry.call_module(registry.MODULE_SPECS[2], scenario="dashboard",
        package_result=package, endpoint_result=endpoint.payload,
        installation_records=installations.to_dict("records"))
    if not correlated.ok:
        raise ValueError(correlated.message)
    return {"context": scenario_id, "package": package, "endpoint": endpoint.payload,
            "provenance": row.provenance, "result": correlated.payload}
