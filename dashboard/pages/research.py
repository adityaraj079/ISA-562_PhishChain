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
    scope = st.selectbox("Evaluation scope", ["Combined framework", "Module 1", "Module 2"])
    if scope != "Combined framework":
        _module_evaluation(scope)
        return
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
    st.info(f"{summary.get('evaluation_method', 'Offline evaluation')} · {summary.get('total_scenarios', 'Unknown')} scenarios. Target: linked supply-chain-associated scenarios (G1).")
    st.warning("Controlled experimental results, not production detection rates. Component detectors remain fixed across folds; deployment parameters were fitted separately on development data.")
    metrics = {key: value for key, value in summary.items() if key in dict(METRIC_FIELDS) and isinstance(value, dict)}
    models = list(dict.fromkeys(model for values in metrics.values() for model in values))
    selected = st.selectbox("Approach", models, index=models.index("RansomChain") if "RansomChain" in models else 0) if models else None
    columns = st.columns(4)
    for column, (key, label) in zip(columns, METRIC_FIELDS):
        raw = summary.get(key)
        value = raw.get(selected) if isinstance(raw, dict) else raw
        valid = type(value) in (float, int) and 0 <= value <= 1
        column.metric(label, f"{value:.3f}" if valid else "—")
    if models:
        st.subheader("Same-dataset comparison")
        st.dataframe(pd.DataFrame(metrics), width="stretch")
    matrices = summary.get("confusion_matrices")
    st.subheader("Confusion matrices")
    if isinstance(matrices, dict) and matrices:
        for model, matrix in matrices.items():
            figure = go.Figure(go.Heatmap(z=matrix, x=["Not linked", "Linked"], y=["Not linked", "Linked"], texttemplate="%{z}", showscale=False))
            figure.update_layout(title=model, xaxis_title="Predicted", yaxis_title="Actual", yaxis_autorange="reversed", height=300)
            st.plotly_chart(figure, width="stretch")
    elif isinstance(matrices, list) and matrices:
        st.json(matrices)
    else:
        show_chart("The artifact does not include confusion matrices.")

    st.subheader("Scenario-level results")
    scenarios = summary.get("scenarios")
    if isinstance(scenarios, list) and scenarios:
        st.dataframe(pd.DataFrame(scenarios), width="stretch", hide_index=True)
    else:
        st.caption(NOT_MEASURED)

    st.caption(f"Benchmark: {summary.get('benchmark_sample_size', 'unspecified')} scenarios, {summary.get('benchmark_trials', 'unspecified')} trials. {summary.get('benchmark_scope', 'Scope unspecified')}. Different retained output structures affect memory comparisons.")
    _comparison_chart("Execution time comparison", summary.get("execution_time_seconds"), "Seconds")
    _comparison_chart("Memory consumption comparison", summary.get("memory_mb"), "MiB (Python-traced peak)")
    with st.expander("Evaluation limitations", expanded=True):
        for limitation in summary.get("limitations", []):
            st.write(f"- {limitation}")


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


def _module_evaluation(scope: str) -> None:
    filename = "module1_evaluation.json" if scope == "Module 1" else "module2_evaluation_summary.json"
    path = PROJECT_ROOT / "results" / filename
    try:
        summary = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(summary, dict):
            raise ValueError("Expected a JSON object")
        metrics = summary["heldout"]["detector"] if scope == "Module 1" else summary["metrics"]
        if not isinstance(metrics, dict):
            raise ValueError("Expected metric fields")
    except (OSError, ValueError, KeyError, TypeError):
        st.warning(f"Evaluation artifact missing or invalid: results/{filename}")
        return
    st.caption(f"Owner-provided offline results: results/{filename}. These are not live measurements or a combined-framework evaluation.")
    if scope == "Module 1":
        st.warning("Evaluation mixes real public metadata with simulated positive releases. These figures are not real-world malware detection rates.")
    else:
        st.warning("Synthetic telemetry only; six held-out endpoints. Grouped cross-validation was not performed. Do not compare directly with Module 1's different dataset.")
    columns = st.columns(4)
    for column, (key, label) in zip(columns, METRIC_FIELDS):
        value = metrics.get(key)
        valid = type(value) in (int, float) and 0 <= value <= 1
        column.metric(label, f"{value:.3f}" if valid else "—")
    st.subheader("Confusion matrix")
    st.json(summary.get("confusion_matrix_detector" if scope == "Module 1" else "confusion_matrix", {}))
    if scope == "Module 1":
        st.subheader("Standalone baselines — Module 1 dataset only")
        st.dataframe(pd.DataFrame(summary["heldout"]).T, width="stretch")
        st.subheader("Scenario-level results")
        st.dataframe(pd.DataFrame(summary.get("heldout_per_scenario", [])), hide_index=True, width="stretch")
        st.subheader("Offline execution time and memory")
        st.caption("Module 1's original units: ms_per_assessment and peak_kib. No Module 2 or combined measurements are inferred.")
        st.dataframe(pd.DataFrame(summary.get("performance", {}).get("per_assessment", [])), hide_index=True, width="stretch")
        with st.expander("Evaluation dataset and environment"):
            st.json({"dataset": summary.get("dataset"), "environment": summary.get("environment")})
    else:
        st.subheader("Reported limitations")
        for limitation in summary.get("limitations", []):
            st.write(f"- {limitation}")
        st.info("Execution time, memory, and G1–G5 comparison results are not supplied by this artifact.")
