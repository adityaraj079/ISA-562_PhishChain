"""Landing page. All counts stay empty until modules report real activity."""

from __future__ import annotations

import streamlit as st

from dashboard.components import empty_table, page_intro, reserved_panel, unavailable_metrics


def render() -> None:
    page_intro(
        "Overview",
        "RansomChain",
        "Software Supply Chain Risk Assessment and Incident Investigation",
    )
    st.caption(
        "Interface scaffold for the ISA 562 prototype. Counts and alerts remain "
        "unavailable until the detection modules are integrated."
    )

    unavailable_metrics(
        [
            ("Packages analyzed", "Populated by the npm supply-chain detector."),
            ("Endpoints monitored", "Populated by the behavior detector."),
            ("Suspicious packages", "Populated by the npm supply-chain detector."),
            ("Correlated incidents", "Populated by the risk correlation engine."),
        ]
    )

    left, right = st.columns([1.15, 0.85])
    with left:
        st.subheader("Recent security alerts")
        empty_table(
            ["Timestamp", "Severity", "Source", "Summary"],
            "No alerts are loaded. This table is a placeholder, not an incident history.",
        )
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
            | Stage | Owner | Future interface |
            | --- | --- | --- |
            | npm Supply-Chain Detector | Sampreeth | `modules/supply_chain_detector.py` |
            | Ransomware Behavior Detector | Archana | `modules/behavior_detector.py` |
            | Risk Correlation Engine | Chaitra | `modules/correlation_engine.py` |
            | Dashboard and deployment | Aditya | `app.py` |
            """
        )
