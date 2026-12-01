"""Landing page. All counts stay empty until modules report real activity."""

from __future__ import annotations

import streamlit as st

from dashboard.components import empty_table, page_intro, reserved_panel
from dashboard.state import records


def render() -> None:
    page_intro(
        "Overview",
        "RansomChain",
        "Software Supply Chain Risk Assessment and Incident Investigation",
    )
    st.caption("Counts reflect completed assessments in this browser session only. No endpoints are monitored automatically. Correlated signals represent synthetic installation associations, not proof of causation.")
    packages, endpoints = records("package"), records("endpoint")
    columns = st.columns(4)
    columns[0].metric("Package versions analyzed", len(packages))
    columns[1].metric("Endpoint assessments", len(endpoints))
    columns[2].metric("Flagged package versions", sum(bool(item.get("flagged")) for item in packages))
    correlated = [item for item in records("correlation") if item["result"].get("correlated")]
    columns[3].metric("Correlated signals", len(correlated), help="Unique input sets assessed in this session; not an incident count.")

    left, right = st.columns([1.15, 0.85])
    with left:
        st.subheader("Recent security alerts")
        alerts = [
            {"Source": "Module 1", "Subject": f"{item.get('package')}@{item.get('version')}", "Risk score": item["risk_score"], "Data": item.get("metadata", {}).get("source", "Unspecified")}
            for item in packages if item.get("flagged")
        ] + [
            {"Source": "Module 2", "Subject": item["result"]["endpoint_id"], "Risk score": item["result"]["risk_score"], "Data": item["source"]}
            for item in endpoints if item.get("flagged")
        ]
        alerts += [
            {"Source": "Module 3", "Subject": item["context"], "Risk score": item["result"]["correlated_risk_score"], "Data": "Synthetic installation association"}
            for item in correlated
        ]
        if alerts:
            st.dataframe(alerts, hide_index=True, width="stretch")
            st.caption("Latest flagged assessments per package version or endpoint dataset. Module 3 entries are correlated signals, not confirmed incidents.")
        else:
            empty_table(["Source", "Subject", "Risk score", "Data"], "No flagged assessments in this session.")

    with right:
        reserved_panel(
            "System architecture",
            "Streamlit hosts the investigation workspace. Module 1 scores package "
            "metadata, Module 2 scores endpoint behavior, and Module 3 correlates "
            "those outputs with installation context. Training stays offline. The "
            "dashboard only loads calibrated config artifacts at runtime.",
        )
        st.markdown(
            """
            | Stage | Owner | Runtime interface |
            | --- | --- | --- |
            | npm Supply-Chain Detector | Sampreeth | `modules/supply_chain_detector.py` |
            | Ransomware Behavior Detector | Archana | `modules/behavior_detector.py` |
            | Risk Correlation Engine | Chaitra | `modules/correlation_engine.py` |
            | Dashboard and deployment | Aditya | `app.py` |
            """
        )
