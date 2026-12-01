"""Endpoint analysis for harmless synthetic telemetry."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.components import (
    module_status_panel,
    page_intro,
    spec_by_key,
    risk_score_value,
)

from modules.registry import inspect_module, call_module
from modules import registry
from dashboard.state import remember


_SPEC = spec_by_key("module2")

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "endpoint_logs"

MAX_UPLOAD_BYTES = 1_000_000

REQUIRED_COLUMNS = {
    "timestamp",
    "endpoint_id",
    "event_type",
    "path",
    "process",
}


def load_sample_events(split="evaluation"):
    if split not in ("calibration", "evaluation"):
        raise ValueError("Unknown dataset split.")
    path = DATA_DIR / f"module2_{split}_events.csv"
    return pd.read_csv(path) if path.is_file() else pd.DataFrame()


def validate_events(frame):

    if frame.empty:
        raise ValueError("Dataset is empty.")

    missing = REQUIRED_COLUMNS - set(frame.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    if len(frame) > 100_000:
        raise ValueError("Dataset exceeds the 100,000-event dashboard limit.")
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

    for column in REQUIRED_COLUMNS - {"timestamp"}:
        if not frame[column].map(lambda value: isinstance(value, str) and bool(value.strip())).all():
            raise ValueError(f"{column} must contain nonempty strings.")
    allowed_events = {"file_read", "file_write", "file_create", "file_rename"}
    if not frame["event_type"].isin(allowed_events).all():
        raise ValueError("Unsupported event_type. Use file_read, file_write, file_create, or file_rename.")
    spans = frame.groupby("endpoint_id")["timestamp"].agg(["min", "max"])
    if ((spans["max"] - spans["min"]) > pd.Timedelta(days=31)).any():
        raise ValueError("Each host must cover at most 31 days per dashboard analysis.")
    # Strip labels and other evaluation-only columns before inference.
    return frame[["timestamp", "endpoint_id", "event_type", "path", "process"]].sort_values("timestamp")


def render() -> None:

    page_intro(
        "Endpoint activity",
        "Endpoint Analysis",
        "Find unusual file activity in your synthetic event logs.",
    )

    st.caption(
        "Synthetic telemetry only · Scores describe unusual behavior, not the probability of ransomware."
    )

    status = inspect_module(_SPEC)
    module_status_panel(status)

    source = st.radio(
        "Data source",
        [
            "Upload synthetic dataset",
            "Built-in synthetic dataset"
        ],
        horizontal=True,
        key="endpoint_source",
        index=0 if st.session_state.get("endpoint_source_preference", "Upload synthetic dataset") == "Upload synthetic dataset" else 1,
    )

    st.session_state["endpoint_source_preference"] = source
    try:

        if source == "Built-in synthetic dataset":

            split = st.selectbox("Dataset split", ["evaluation", "calibration"], index=["evaluation", "calibration"].index(st.session_state.get("endpoint_split", "evaluation")))
            st.session_state["endpoint_split"] = split
            st.caption("Harmless synthetic telemetry. Calibration and held-out evaluation records are kept separate; this page does not recalibrate the detector.")
            events = load_sample_events(split)
            source_label = f"Built-in synthetic {split} dataset"

        else:

            upload = st.file_uploader(
                "Endpoint log upload",
                type=["csv", "json"],
                help="Upload harmless synthetic telemetry only. Files are held in Streamlit server memory, not saved to disk."
            )

            if upload is None:
                with st.expander("Required log format"):
                    st.write("CSV or JSON, up to 1 MB. Include timestamp (UTC), endpoint_id, event_type, path, and process. Supported events: file_read, file_write, file_create, file_rename.")
                    st.caption("No logs yet? Select Built-in synthetic dataset to try a demonstration.")
                return

            if upload.size > MAX_UPLOAD_BYTES:
                st.error("File exceeds the 1 MB upload limit.")
                return

            confirmed = st.checkbox(
                "I confirm that this file contains only synthetic telemetry."
            )

            if not confirmed:
                return

            source_label = f"User-confirmed synthetic upload: {upload.name}"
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

    st.caption(f"{len(hosts):,} endpoints · {len(events):,} event records · Synthetic telemetry")

    endpoint_id = st.selectbox(
        "Endpoint or host",
        hosts,
        index=hosts.index(st.session_state.get("selected_endpoint")) if st.session_state.get("selected_endpoint") in hosts else 0,
    )
    st.session_state["selected_endpoint"] = endpoint_id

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

    fingerprint = hashlib.sha256(events.to_csv(index=False).encode()).hexdigest()
    context = (source_label, endpoint_id, fingerprint)
    if analyze:
        if not status.ready:
            st.warning(status.user_message)
            return
        st.session_state.pop("endpoint_assessment", None)
        try:
            config = json.loads((registry.ARTIFACTS_DIR / _SPEC.config_filename).read_text(encoding="utf-8"))
            threshold = config["threshold"]
            if risk_score_value(threshold) == "—":
                raise ValueError("Threshold must be a finite number from 0 to 100.")
            with st.spinner("Analyzing endpoint behavior..."):
                module_result = call_module(_SPEC, endpoint_id=endpoint_id, events=events)
            if not module_result.ok or module_result.payload is None:
                st.error(module_result.message)
                return
            result = module_result.payload
            if risk_score_value(result.get("risk_score")) == "—":
                raise ValueError("Module 2 returned an invalid risk score.")
            # Preserve the module payload, including its status, without rewriting it.
            st.session_state["endpoint_assessment"] = (context, result, threshold)
            remember("endpoint", f"{source_label}:{endpoint_id}", {
                "result": result, "threshold": threshold, "source": source_label,
                "flagged": result["risk_score"] >= threshold,
            })
        except Exception as exc:
            st.error(f"Analysis failed: {exc}")
            return

    saved = st.session_state.get("endpoint_assessment")
    if not saved or saved[0] != context:
        st.info("Select an endpoint and click Analyze endpoint.")
        return
    _, result, threshold = saved
    score = result["risk_score"]
    suspicious = score >= threshold
    st.caption(f"Source: {source_label}")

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
        "Above threshold" if suspicious else "Below threshold"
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
            "Activity is below the alert threshold. This does not establish that the endpoint is safe."
        )

    st.caption(f"{result['total_events']:,} events analyzed across {result['windows_analyzed']:,} rolling windows.")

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

    with st.expander("Supporting events and analysis details"):
        st.dataframe(pd.DataFrame(result["events"]), hide_index=True, width="stretch")
        st.caption(f"Detector status: {result.get('status', 'unspecified')}. Synthetic research data; manually selected feature weights. False positives are possible.")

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