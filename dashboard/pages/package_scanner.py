"""Package assessment workflow with concise findings and optional evidence."""

from __future__ import annotations

import json
import re

import streamlit as st

from dashboard.components import module_status_panel, page_intro, risk_score_value, spec_by_key
from modules.registry import call_module, inspect_module
from dashboard.state import remember

_PACKAGE_NAME = re.compile(r"^(?:@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]*$")
_SPEC = spec_by_key("module1")


def render() -> None:
    page_intro(
        "Dependencies",
        "Package Scanner",
        "Understand the risk behind a package update before you use it.",
    )
    status = inspect_module(_SPEC)
    module_status_panel(status)

    if "package_name" not in st.session_state:
        st.session_state["package_name"] = st.session_state.get("package_scan_result", {}).get("package", "")
    name_column, version_column = st.columns([2, 1])
    with name_column:
        package_name = st.text_input(
            "npm package name", key="package_name",
            placeholder="e.g. react or @scope/package",
            help="Reads metadata only. No package is installed or executed.",
        ).strip()
    previous = st.session_state.get("package_scan_result", {})
    same_package = previous.get("package") == package_name
    versions = previous.get("metadata", {}).get("available_versions", []) if same_package else []
    with version_column:
        version = st.selectbox(
            "Package version", ["Latest"] + list(reversed(versions)),
            key=f"package_version_{package_name}",
            help="Scan Latest once to discover up to 50 recent versions from Module 1.",
        )
    st.caption("Start with Latest. After the first scan, choose from up to 50 recent versions to compare an update.")
    submitted = st.button("Scan Package", type="primary")
    if submitted:
        if not _PACKAGE_NAME.fullmatch(package_name) or len(package_name) > 214:
            st.warning("Enter a valid lowercase npm name, optionally @scope/name (maximum 214 characters).")
            return
        with st.spinner("Assessing package metadata..."):
            response = call_module(_SPEC, package_name=package_name, version=None if version == "Latest" else version)
        if not response.ok or response.payload is None:
            st.info(response.message)
            _empty_state()
            return
        payload = response.payload
        st.session_state["package_scan_result"] = payload
        if not payload.get("error") and risk_score_value(payload.get("risk_score")) != "—":
            remember("package", f"{payload.get('package')}@{payload.get('version')}", payload)
        st.rerun()

    payload = st.session_state.get("package_scan_result", {})
    if payload.get("package") != package_name:
        _empty_state()
        return
    if payload.get("error"):
        st.error(str(payload["error"]))
        return
    if version != "Latest" and version != payload.get("version"):
        st.info(f"Showing the last scan of {payload.get('version')}. Click Scan Package to assess {version}.")
    _render_payload(package_name, payload)


def _empty_state() -> None:
    with st.expander("How scanning works"):
        st.write("Enter a public npm name and scan its latest release. The scanner checks metadata changes, including install hooks, ownership, and dependencies. It never installs or executes the package.")
        st.caption("For an offline demo, enter ransomchain-test-benign-utils or ransomchain-test-hijacked-utils. Both use clearly labeled simulated metadata.")


def _render_payload(package_name: str, payload: dict) -> None:
    metadata = payload.get("metadata", {})
    score = risk_score_value(payload.get("risk_score"))
    st.divider()
    st.subheader(f"{package_name} · {payload.get('version', 'Unknown version')}")
    st.caption("Simulated metadata — harmless local fixture." if metadata.get("simulated") else f"Real public metadata · {metadata.get('source', 'source unspecified')}")
    if score == "—":
        st.warning("A valid risk score could not be calculated. Review the evidence before making a decision.")
    else:
        columns = st.columns(3)
        columns[0].metric("Package risk score", f"{score:.1f} / 100")
        columns[1].metric("Risk level", str(payload.get("risk_level") or "Unavailable").capitalize())
        columns[2].metric("Version assessed", payload.get("version", "Unavailable"))
    st.caption("A metadata risk signal is not proof of malware. A low score does not establish that a package is safe.")
    left, right = st.columns([1.4, 1])
    with left:
        st.subheader("What needs attention")
        indicators = payload.get("indicators", [])
        if indicators:
            for indicator in indicators[:3]:
                title = str(indicator.get("name", "Indicator")).replace("_", " ").capitalize()
                st.markdown(f"**{title}** · {str(indicator.get('severity', '')).capitalize()}")
                st.write(str(indicator.get("evidence", "")))
            if len(indicators) > 3:
                with st.expander(f"View all {len(indicators)} indicators"):
                    for indicator in indicators:
                        st.markdown("**" + str(indicator.get("name", "")).replace("_", " ").capitalize() + "**")
                        st.write(str(indicator.get("evidence", "")))
        else:
            st.success("No contributing metadata anomalies were reported.")
    with right:
        st.subheader("Recommended next steps")
        actions = payload.get("recommended_actions", [])
        for number, action in enumerate(actions, 1):
            st.write(f"{number}. {action}")
        if not actions:
            st.caption("No recommendations were returned.")
    if metadata.get("missing_features"):
        st.warning("Some metadata is missing. The score uses only available evidence.")
    with st.expander("Package details and evidence"):
        st.write(f"Published: {metadata.get('published') or 'Not available'}")
        st.write(f"Previous version: {metadata.get('previous_version') or 'Not available'}")
        st.write(f"Alert threshold: {payload.get('threshold', 'Not available')}")
        st.json(metadata)
    st.download_button("Download package assessment", json.dumps(payload, indent=2), file_name="package_assessment.json", mime="application/json")
