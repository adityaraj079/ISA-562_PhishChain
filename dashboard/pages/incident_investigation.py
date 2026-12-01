"""Investigate session evidence or opt into supplied demonstration cases."""

from __future__ import annotations

import hashlib
import io
import json

import pandas as pd
import streamlit as st

from dashboard.correlation import manifest, run_case, validate_installations
from dashboard.state import records, remember

from dashboard.components import (
    module_status_panel,
    page_intro,
    spec_by_key,
    risk_score_value,
)
from modules.registry import inspect_module, call_module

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
    page_intro("Investigation", "Incident Investigation",
               "Check whether package and endpoint signals share an installation history.")
    statuses = [inspect_module(spec) for spec in _SPECS]
    for status in statuses:
        module_status_panel(status)
    modes = ["Session assessments", "Provided scenarios"]
    mode = st.radio("Investigation inputs", modes, horizontal=True, index=modes.index(st.session_state.get("investigation_mode", modes[0])))
    st.session_state["investigation_mode"] = mode
    context = None
    inputs = None
    if mode == "Provided scenarios":
        st.caption("Demo cases · Endpoint activity and installation records are synthetic. Scenario labels describe the study design, not the detector's verdict.")
        groups = list(SCENARIOS)
        scenario = st.selectbox("Scenario", groups, index=groups.index(st.session_state.get("incident_group", groups[0])))
        st.session_state["incident_group"] = scenario
        try:
            cases = manifest()
            ids = cases.loc[cases.scenario_id.str.endswith("-" + scenario[:2]), "scenario_id"].tolist()
            if ids:
                previous = st.session_state.get("incident_case")
                context = st.selectbox("Scenario instance", ids, index=ids.index(previous) if previous in ids else 0)
                st.session_state["incident_case"] = context
                selected = cases.loc[cases.scenario_id == context].iloc[0]
                st.caption(f"{selected.package} @ {selected.version} · {selected.provenance.capitalize()} package metadata · Synthetic experiment dates")

        except (OSError, ValueError, KeyError) as exc:
            st.info(f"Scenario data unavailable: {exc}")
    else:
        packages, endpoints = records("package"), records("endpoint")
        if packages and endpoints:
            pi = st.selectbox("Package assessment", range(len(packages)), format_func=lambda i: f"{packages[i].get('package')} @ {packages[i].get('version')}")
            ei = st.selectbox("Endpoint assessment", range(len(endpoints)), format_func=lambda i: f"{endpoints[i]['result']['endpoint_id']} · {endpoints[i]['source']}")
            upload = st.file_uploader("Synthetic installation records", type=["csv", "json"], help="Columns: timestamp, package, version, endpoint, source. Source must be synthetic. Files are held in server memory, not saved.")
            confirmed = st.checkbox("I confirm that the installation records are synthetic.")
            if upload is not None and confirmed:
                try:
                    if upload.size > 1_000_000:
                        raise ValueError("Upload limit is 1 MB.")
                    raw = upload.getvalue()
                    frame = pd.read_csv(io.BytesIO(raw), dtype=str) if upload.name.lower().endswith(".csv") else pd.read_json(io.BytesIO(raw), dtype=False)
                    installations = validate_installations(frame)
                    inputs = (packages[pi], endpoints[ei]["result"], installations.to_dict("records"))
                    context = "session:" + hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
                    with st.expander("Preview installation records"):
                        st.dataframe(installations, hide_index=True, width="stretch")
                except (ValueError, TypeError, OSError) as exc:
                    st.error(f"Invalid installation records: {exc}")
        else:
            st.info("Start with a package scan and an endpoint assessment. Then return here to upload the matching synthetic installation records.")
            st.caption("Want to try an investigation first? Select Provided scenarios for labeled demo cases.")

    if st.button("Run correlation", type="primary"):
        if not all(status.ready for status in statuses):
            st.info("Input integration pending. " + " ".join(status.user_message for status in statuses if not status.ready))
        elif context is None:
            st.info("Select a supplied case or provide session assessments and valid synthetic installation records.")
        else:
            st.session_state.pop("correlation_display", None)
            try:
                with st.spinner("Assessing evidence and correlating signals..."):
                    if inputs is None:
                        record = run_case(context)
                    else:
                        response = call_module(_SPECS[2], scenario="dashboard", package_result=inputs[0], endpoint_result=inputs[1], installation_records=inputs[2])
                        if not response.ok:
                            raise ValueError(response.message)
                        record = {"context": context, "package": inputs[0], "endpoint": inputs[1], "provenance": "Session assessments with synthetic installations", "result": response.payload}
                st.session_state["correlation_display"] = record
                remember("correlation", context, record)
            except Exception as exc:
                st.error(f"Correlation failed: {exc}")

    saved = st.session_state.get("correlation_display")
    if saved and saved["context"] == context:
        _render_result(saved)
    elif context is not None:
        st.caption("Ready to investigate. Results will appear after you run correlation.")


def _metrics(package, endpoint, correlated):
    columns = st.columns(3)
    for column, label, score in zip(columns, ["Package risk score", "Endpoint risk score", "Correlated risk score"], [package, endpoint, correlated]):
        value = risk_score_value(score)
        column.metric(label, f"{value:.1f} / 100" if isinstance(value, (int, float)) else value)


def _render_result(record):
    result = record["result"]
    _metrics(result.get("package_risk_score"), result.get("endpoint_risk_score"), result.get("correlated_risk_score"))
    st.subheader("Final security assessment")
    (st.warning if result.get("correlated") else st.info)(result.get("assessment", "Assessment unavailable"))
    if result.get("correlated_risk_score") is None:
        st.caption("No combined score was returned; this is not a zero-risk finding.")
    with st.expander("Installation records"):
        st.dataframe(pd.DataFrame(result.get("installation_records", [])), hide_index=True, width="stretch")
    st.subheader("Incident timeline")
    if result.get("timeline"):
        st.dataframe(pd.DataFrame(result["timeline"]), hide_index=True, width="stretch")
    else:
        st.caption("No linked installation/behavior timeline was established.")
    st.subheader("Correlation evidence")
    for evidence in result.get("evidence", []):
        st.write(evidence)
    st.caption("A correlated signal is an association, not proof of causation. Synthetic-data assessments are not evidence of a live incident.")
    st.download_button("Download investigation", json.dumps(record, indent=2), file_name="correlation_assessment.json", mime="application/json")
