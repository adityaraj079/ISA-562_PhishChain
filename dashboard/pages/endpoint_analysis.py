"""Endpoint analysis scaffold. Uploads stay in memory and are not scored here."""

from __future__ import annotations

import io

import pandas as pd
import streamlit as st

from dashboard.components import (
    empty_table,
    module_status_panel,
    page_intro,
    reserved_panel,
    show_chart,
    spec_by_key,
)
from modules.registry import inspect_module

_SPEC = spec_by_key("module2")
_PREVIEW_BYTES = 1_000_000
_PREVIEW_ROWS = 5


def render() -> None:
    page_intro(
        "Module 2 · Archana",
        "Endpoint Analysis",
        "Reserved workspace for ransomware behavior analysis of harmless synthetic telemetry.",
    )
    st.caption("Synthetic telemetry only. Upload formats are preview options; the teammate-owned event schema is pending integration.")
    status = inspect_module(_SPEC)
    module_status_panel(status)

    st.selectbox(
        "Endpoint or host",
        ["No endpoint inventory is loaded"],
        disabled=True,
        help="Host selection will be supplied by a synthetic dataset, not from this device.",
    )
    upload = st.file_uploader(
        "Endpoint log upload",
        type=["csv", "json", "log", "txt"],
        help="Uploads are sent to the Streamlit server and held in session memory, not saved to disk. Use only harmless synthetic telemetry; real device logs are outside this study.",
    )
    analyze = st.button("Analyze endpoint", type="primary")

    if upload is not None:
        if status.ready:
            st.caption(
                f"Received `{upload.name}` ({upload.size} bytes). "
                "The preview below is the uploaded file, not a behavioral finding."
            )
        else:
            st.info(
                f"Received `{upload.name}` ({upload.size} bytes). "
                f"{status.user_message} "
                "Any rows below are a file-structure preview, not behavioral telemetry findings."
            )
        _preview_upload(upload)

    if analyze and status.ready:
        st.info("Input integration pending. Connect endpoint selection and validated event parsing before running Module 2. Uploaded logs are previewed only.")
    elif analyze:
        st.info(status.user_message)

    reserved_panel(
        "Behavioral risk score",
        "Reserved range: 0 to 100. No behavioral score is calculated by this scaffold.",
    )
    st.subheader("File activity time series")
    show_chart("The time-series chart will plot Module 2 output. No activity is plotted.")
    left, right = st.columns(2)
    with left:
        reserved_panel(
            "Security indicator breakdown",
            "Behavioral indicators will be listed from Module 2 when that module is integrated.",
        )
    with right:
        st.subheader("Endpoint event table")
        empty_table(
            ["Timestamp", "Host", "Event type", "Path", "Process"],
            "No endpoint events are loaded. Uploaded files are not converted into findings.",
        )


def _preview_upload(upload) -> None:
    raw = upload.getvalue()
    if len(raw) > _PREVIEW_BYTES:
        st.caption("Preview skipped because the file is larger than 1 MB.")
        return
    name = upload.name.lower()
    try:
        if name.endswith(".csv"):
            frame = pd.read_csv(io.BytesIO(raw), nrows=_PREVIEW_ROWS)
        elif name.endswith(".json"):
            frame = pd.read_json(io.BytesIO(raw))
            frame = frame.head(_PREVIEW_ROWS)
        else:
            text = raw.decode("utf-8", errors="replace").splitlines()[:_PREVIEW_ROWS]
            frame = pd.DataFrame({"line": text})
    except Exception as exc:  # noqa: BLE001 — preview failure must not crash the page
        st.caption(f"Preview unavailable ({type(exc).__name__}). The file was not analyzed.")
        return
    st.dataframe(frame, width="stretch", hide_index=True)
    st.caption("Preview only. These rows are the uploaded file, not verified synthetic data or assessed findings.")
