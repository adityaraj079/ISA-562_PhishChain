"""Task shortcuts and actual assessments from the current session."""

from __future__ import annotations

import streamlit as st

from dashboard.components import page_intro, navigate
from dashboard.state import records


def render() -> None:
    page_intro(
        "Overview",
        "RansomChain",
        "Software Supply Chain Risk Assessment and Incident Investigation",
    )
    st.caption("Review a dependency, inspect endpoint activity, or connect the evidence.")
    tasks = [
        ("Package Scanner", "Check a package", "Review a public npm package before choosing a version.", "Open scanner"),
        ("Endpoint Analysis", "Analyze activity", "Upload synthetic event logs and inspect unusual behavior.", "Analyze endpoint logs"),
        ("Incident Investigation", "Investigate", "Link package and endpoint signals with installation records.", "Start investigation"),
    ]
    for column, (page, title, description, action) in zip(st.columns(3), tasks):
        with column, st.container(border=True):
            st.subheader(title)
            st.write(description)
            st.button(action, key=f"start_{page}", on_click=navigate, args=(page,), width="stretch")
    packages, endpoints = records("package"), records("endpoint")
    if not packages and not endpoints and not records("correlation"):
        st.subheader("Your session")
        st.caption("Your completed assessments will appear here. Start with a package scan, or choose a demo in Endpoint Analysis or Incident Investigation.")
        return
    st.subheader("Your session")
    st.caption("Actual assessments from this session. No devices are monitored automatically.")
    packages, endpoints = records("package"), records("endpoint")
    columns = st.columns(4)
    columns[0].metric("Package versions analyzed", len(packages))
    columns[1].metric("Endpoint assessments", len(endpoints))
    columns[2].metric("Flagged package versions", sum(bool(item.get("flagged")) for item in packages))
    correlated = [item for item in records("correlation") if item["result"].get("correlated")]
    columns[3].metric("Correlated signals", len(correlated), help="Unique input sets assessed in this session; not an incident count.")

    with st.container():
        st.subheader("Recent security alerts")
        alerts = [
            {"Source": "Package", "Subject": f"{item.get('package')}@{item.get('version')}", "Risk score": item["risk_score"], "Data": item.get("metadata", {}).get("source", "Unspecified")}
            for item in packages if item.get("flagged")
        ] + [
            {"Source": "Endpoint", "Subject": item["result"]["endpoint_id"], "Risk score": item["result"]["risk_score"], "Data": item["source"]}
            for item in endpoints if item.get("flagged")
        ]
        alerts += [
            {"Source": "Correlation", "Subject": item["package"]["package"] + " → " + item["endpoint"]["endpoint_id"], "Risk score": item["result"]["correlated_risk_score"], "Data": "Synthetic installation association"}
            for item in correlated
        ]
        if alerts:
            st.dataframe(alerts, hide_index=True, width="stretch")
            st.caption("Latest flagged assessments per package version or endpoint dataset. Correlation entries are associated signals, not confirmed incidents.")
        else:
            st.info("No flagged assessments in this session.")
