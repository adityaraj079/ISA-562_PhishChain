"""Endpoint analysis for harmless synthetic telemetry."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.components import (
    module_status_panel,
    page_intro,
    spec_by_key,
)

from modules.registry import inspect_module, call_module
from modules import registry


_SPEC = spec_by_key("module2")

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "endpoint_logs"

CONFIG_PATH = (
    PROJECT_ROOT / "artifacts" / "module2_config.json"
)

MAX_UPLOAD_BYTES = 1_000_000

REQUIRED_COLUMNS = {
    "timestamp",
    "endpoint_id",
    "event_type",
    "path",
    "process",
}


def load_sample_events():

    files = [
        DATA_DIR / "module2_calibration_events.csv",
        DATA_DIR / "module2_evaluation_events.csv",
    ]

    frames = [
        pd.read_csv(path)
        for path in files
        if path.is_file()
    ]

    if not frames:
        return pd.DataFrame()

    return pd.concat(frames, ignore_index=True)


def validate_events(frame):

    if frame.empty:
        raise ValueError("Dataset is empty.")

    missing = REQUIRED_COLUMNS - set(frame.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    frame = frame.copy()

    if frame[list(REQUIRED_COLUMNS)].isna().any().any():
        raise ValueError("Dataset contains missing values.")

    frame["timestamp"] = pd.to_datetime(
        frame["timestamp"],
        utc=True,
        errors="coerce"
    )

    if frame["timestamp"].isna().any():
        raise ValueError("Dataset contains invalid timestamps.")

    return frame.sort_values("timestamp")


def render() -> None:

    page_intro(
        "Module 2 · Archana",
        "Endpoint Analysis",
        "Behavioral anomaly detection using synthetic endpoint telemetry.",
    )

    st.caption(
        "Research prototype. Synthetic telemetry only. "
        "Anomaly scores are not ransomware probabilities."
    )

    status = inspect_module(_SPEC)
    module_status_panel(status)

    source = st.radio(
        "Data source",
        [
            "Built-in synthetic dataset",
            "Upload synthetic dataset"
        ],
        horizontal=True
    )

    try:

        if source == "Built-in synthetic dataset":

            events = load_sample_events()

        else:

            upload = st.file_uploader(
                "Endpoint log upload",
                type=["csv", "json"],
                help="Upload harmless synthetic telemetry only."
            )

            if upload is None:
                st.info("Upload a synthetic CSV or JSON dataset.")
                return

            if upload.size > MAX_UPLOAD_BYTES:
                st.error("File exceeds the 1 MB upload limit.")
                return

            confirmed = st.checkbox(
                "I confirm that this file contains only synthetic telemetry."
            )

            if not confirmed:
                return

            raw = upload.getvalue()

            if upload.name.lower().endswith(".csv"):
                events = pd.read_csv(io.BytesIO(raw))
            else:
                events = pd.read_json(io.BytesIO(raw))

        events = validate_events(events)

    except Exception as exc:

        st.error(f"Unable to load dataset: {exc}")
        return

    hosts = sorted(
        events["endpoint_id"].unique().tolist()
    )

    st.success("Synthetic endpoint dataset loaded.")

    col1, col2 = st.columns(2)

    col1.metric("Available endpoints", len(hosts))
    col2.metric("Total event records", len(events))

    endpoint_id = st.selectbox(
        "Endpoint or host",
        hosts
    )

    with st.expander("Dataset preview"):

        st.dataframe(
            events.head(5),
            hide_index=True,
            width="stretch"
        )

    analyze = st.button(
        "Analyze endpoint",
        type="primary"
    )

    if not analyze:
        st.info("Select an endpoint and click Analyze endpoint.")
        return

    if not status.ready:
        st.warning(status.user_message)
        return

    try:

        with open(
            registry.ARTIFACTS_DIR / _SPEC.config_filename,
            "r"
        ) as f:
            config = json.load(f)

        threshold = float(config["threshold"])

        with st.spinner("Analyzing endpoint behavior..."):

            module_result = call_module(
                _SPEC,
                endpoint_id=endpoint_id,
                events=events
            )

        if not module_result.ok:
            st.error(module_result.message)
            return

        result = module_result.payload

        score = float(result["risk_score"])

        suspicious = score >= threshold

    except Exception as exc:

        st.error(f"Analysis failed: {exc}")
        return

    st.divider()

    st.subheader("Behavioral risk assessment")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Behavioral risk score",
        f"{score:.2f} / 100"
    )

    col2.metric(
        "Detection threshold",
        f"{threshold:.2f}"
    )

    col3.metric(
        "Classification",
        "Suspicious" if suspicious else "Benign"
    )

    st.progress(
        max(0.0, min(score / 100, 1.0))
    )

    if suspicious:

        st.warning(
            "Elevated behavioral anomaly detected "
            "in synthetic endpoint activity."
        )

    else:

        st.success(
            "Endpoint activity is below the prototype threshold."
        )

    col1, col2 = st.columns(2)

    col1.metric(
        "Events analyzed",
        result["total_events"]
    )

    col2.metric(
        "Rolling windows",
        result["windows_analyzed"]
    )

    st.subheader("File activity time series")

    timeline = pd.DataFrame(result["timeseries"])

    if not timeline.empty:

        timeline["timestamp"] = pd.to_datetime(
            timeline["timestamp"],
            utc=True
        )

        st.line_chart(
            timeline.set_index("timestamp")["count"]
        )

    else:

        st.info("No activity timeline available.")

    st.subheader("Security indicator breakdown")

    indicators = pd.DataFrame(result["indicators"])

    if not indicators.empty:

        st.dataframe(
            indicators,
            hide_index=True,
            width="stretch"
        )

        st.bar_chart(
            indicators.set_index("name")[
                "mean_absolute_deviation"
            ]
        )

    else:

        st.info("No behavioral indicators available.")

    st.subheader("Endpoint event table")

    evidence = pd.DataFrame(result["events"])

    st.dataframe(
        evidence,
        hide_index=True,
        width="stretch"
    )

    st.download_button(
        "Download analysis results",
        data=json.dumps(result, indent=4),
        file_name=f"{endpoint_id}_analysis.json",
        mime="application/json"
    )

    st.caption(
        "Prototype limitations: synthetic data, manually selected "
        "feature weights, small evaluation dataset and possible "
        "false-positive alerts."
    )