"""Incident investigation scaffold for the five planned scenario groups."""

from __future__ import annotations

import streamlit as st

from dashboard.components import (
    empty_table,
    module_status_panel,
    page_intro,
    reserved_panel,
    spec_by_key,
    risk_score_value,
)
from modules.registry import inspect_module

_SPECS = (
    spec_by_key("module1"),
    spec_by_key("module2"),
    spec_by_key("module3"),
)

SCENARIOS = {
    "G1: Linked supply-chain threat": (
        "Planned group for a package signal and an endpoint signal that Module 3 "
        "is intended to link. Selecting it does not create a finding."
    ),
    "G2: Suspicious package only": (
        "Planned group for a package signal without a corresponding endpoint signal."
    ),
    "G3: Suspicious endpoint behavior only": (
        "Planned group for an endpoint signal without a corresponding package signal."
    ),
    "G4: Benign activity": (
        "Planned group for activity the study design treats as benign."
    ),
    "G5: Suspicious but unrelated events": (
        "Planned group for package and endpoint signals the study design treats as unrelated."
    ),
}


def render() -> None:
    page_intro(
        "Modules 1–3",
        "Incident Investigation",
        "Reserved workspace for correlating package risk, endpoint risk, and installation context.",
    )
    for spec in _SPECS:
        module_status_panel(inspect_module(spec))

    scenario = st.selectbox("Scenario", list(SCENARIOS), help="Labels of the planned study groups.")
    st.caption(SCENARIOS[scenario])
    st.caption("Scenario labels select planned study groups only. Correlation must use package, version, host, and timestamp evidence, not predetermined scenario results.")
    correlate_clicked = st.button("Run correlation", type="primary")
    if correlate_clicked and inspect_module(spec_by_key("module3")).ready:
        st.info("Input integration pending. Connect package and endpoint results and installation records before running correlation. Selecting a scenario does not produce an assessment.")
    elif correlate_clicked:
        st.info(inspect_module(spec_by_key("module3")).user_message)

    package = st.session_state.get("latest_package_result", {})
    endpoint_record = st.session_state.get("latest_endpoint_result", {})
    endpoint = endpoint_record.get("result", {})
    columns = st.columns(3)
    columns[0].metric("Package risk score", risk_score_value(package.get("risk_score")))
    columns[1].metric("Endpoint risk score", risk_score_value(endpoint.get("risk_score")))
    columns[2].metric("Correlated risk score", "—")
    st.caption("Latest independent session assessments are shown for reference only. They are not linked to each other or to the selected scenario.")
    if package:
        st.write(f"Package: {package.get('package')} @ {package.get('version')} · {package.get('metadata', {}).get('source', 'Unspecified source')}")
    if endpoint:
        st.write(f"Endpoint: {endpoint.get('endpoint_id')} · {endpoint_record.get('source')}")

    st.subheader("Installation records")
    empty_table(
        ["Timestamp", "Package", "Version", "Endpoint", "Source"],
        "No synthetic installation records are loaded. This is not a history from the local machine.",
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Incident timeline")
        empty_table(
            ["Time", "Event", "Source", "Note"],
            "The timeline will be built from correlation output. It is empty in this scaffold.",
        )
    with right:
        reserved_panel(
            "Correlation evidence",
            "Evidence statements will appear only when the correlation engine returns them "
            "for the selected scenario.",
        )
        reserved_panel(
            "Final security assessment",
            "Module not integrated. No assessment is issued for the selected scenario group.",
        )
