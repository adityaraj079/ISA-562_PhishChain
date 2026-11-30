"""Research page. Measured values are read from an offline artifact, never invented."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import NOT_MEASURED, page_intro, show_chart

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUMMARY_PATH = PROJECT_ROOT / "results" / "evaluation_summary.json"
SCENARIO_IDS = ("G1", "G2", "G3", "G4", "G5")
METRIC_FIELDS = (
    ("precision", "Precision"),
    ("recall", "Recall"),
    ("f1", "F1-score"),
    ("false_positive_rate", "False-positive rate"),
)


def render() -> None:
    page_intro(
        "Offline evaluation",
        "Research and Performance",
        "Reserved space for measured results exported by the offline evaluation workflow.",
    )
    st.info(
        "This page does not compute precision, recall, confusion matrices, timing, or memory. "
        "Those values appear only when `results/evaluation_summary.json` is supplied."
    )

    summary = _load_summary()
    if summary is None:
        _unmeasured_layout()
        return

    st.caption("Loaded from `results/evaluation_summary.json`. Not computed by the dashboard.")
    _render_summary(summary)


def _unmeasured_layout() -> None:
    columns = st.columns(4)
    for column, (_, label) in zip(columns, METRIC_FIELDS):
        column.metric(label, "—", help=NOT_MEASURED)
    st.caption("Precision, recall, F1-score, and false-positive rate: Not measured.")

    left, right = st.columns(2)
    with left:
        st.subheader("Confusion matrices")
        show_chart("No confusion matrix has been exported.")
    with right:
        st.subheader("Scenario-level results")
        frame = pd.DataFrame(
            {
                "Scenario": list(SCENARIO_IDS),
                "Status": [NOT_MEASURED] * len(SCENARIO_IDS),
            }
        )
        st.dataframe(frame, width="stretch", hide_index=True)
        st.caption("Scenario identifiers are planned groups. The status column is not a score.")

    st.subheader("Execution time comparison")
    show_chart("No execution-time measurements have been exported.")
    st.subheader("Memory consumption comparison")
    show_chart("No memory measurements have been exported.")


def _load_summary() -> dict | None:
    if not SUMMARY_PATH.is_file():
        return None
    try:
        data = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        st.warning("`results/evaluation_summary.json` is present but is not valid JSON.")
        return None
    if not isinstance(data, dict):
        st.warning("`results/evaluation_summary.json` must contain a JSON object.")
        return None
    return data


def _render_summary(summary: dict) -> None:
    columns = st.columns(4)
    for column, (key, label) in zip(columns, METRIC_FIELDS):
        value = summary.get(key)
        column.metric(label, value if isinstance(value, (int, float)) else "—")

    matrices = summary.get("confusion_matrices")
    st.subheader("Confusion matrices")
    if isinstance(matrices, list) and matrices:
        st.json(matrices)
    else:
        show_chart("The artifact does not include confusion matrices.")

    st.subheader("Scenario-level results")
    scenarios = summary.get("scenarios")
    if isinstance(scenarios, list) and scenarios:
        st.dataframe(pd.DataFrame(scenarios), width="stretch", hide_index=True)
    else:
        st.caption(NOT_MEASURED)

    _comparison_chart("Execution time comparison", summary.get("execution_time_seconds"), "Seconds")
    _comparison_chart("Memory consumption comparison", summary.get("memory_mb"), "MB")


def _comparison_chart(title: str, values: object, y_title: str) -> None:
    st.subheader(title)
    if not isinstance(values, dict) or not values:
        show_chart("The artifact does not include this comparison.")
        return
    labels = [str(key) for key, value in values.items() if isinstance(value, (int, float))]
    numbers = [value for value in values.values() if isinstance(value, (int, float))]
    if not labels:
        show_chart("The artifact does not include numeric comparison values.")
        return
    figure = go.Figure(go.Bar(x=labels, y=numbers))
    figure.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title=y_title,
        height=340,
        margin=dict(l=24, r=24, t=24, b=24),
    )
    st.plotly_chart(figure, width="stretch")
    st.caption("Values were read from the offline artifact.")
