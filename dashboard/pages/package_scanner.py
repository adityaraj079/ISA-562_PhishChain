"""Package scanner scaffold. Module 1 is invoked only when it is actually present."""

from __future__ import annotations

import json
import re

import streamlit as st

from dashboard.components import module_status_panel, page_intro, reserved_panel, risk_score_value, spec_by_key
from modules.registry import call_module, inspect_module
from dashboard.state import remember

_PACKAGE_NAME = re.compile(r"^(?:@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]*$")
_SPEC = spec_by_key("module1")


def render() -> None:
    page_intro(
        "Module 1 · Sampreeth",
        "Package Scanner",
        "Reserved workspace for npm supply-chain risk assessment.",
    )
    st.caption("Suspicious metadata is a risk signal, not definitive proof of malware.")
    status = inspect_module(_SPEC)
    module_status_panel(status)

    if "package_name" not in st.session_state:
        st.session_state["package_name"] = st.session_state.get("package_scan_result", {}).get("package", "")
    package_name = st.text_input(
        "npm package name", key="package_name",
        placeholder="ransomchain-test-hijacked-utils",
        help="Reads metadata only. No package is installed or executed.",
    ).strip()
    previous = st.session_state.get("package_scan_result", {})
    same_package = previous.get("package") == package_name
    versions = previous.get("metadata", {}).get("available_versions", []) if same_package else []
    version = st.selectbox(
        "Package version", ["Latest"] + list(reversed(versions)),
        key=f"package_version_{package_name}",
        help="Scan Latest once to discover up to 50 recent versions from Module 1.",
    )
    st.caption("Try ransomchain-test-hijacked-utils for a local simulated fixture. Other names use public npm metadata, with local snapshots as fallback.")
    submitted = st.button("Scan Package", type="primary")
    if submitted:
        if not _PACKAGE_NAME.fullmatch(package_name) or len(package_name) > 214:
            st.warning("Enter a valid lowercase npm name, optionally @scope/name (maximum 214 characters).")
            return
        with st.spinner("Assessing package metadata..."):
            response = call_module(_SPEC, package_name=package_name, version=None if version == "Latest" else version)
        if not response.ok or response.payload is None:
            st.info(response.message)
            _placeholders()
            return
        payload = response.payload
        st.session_state["package_scan_result"] = payload
        if not payload.get("error") and risk_score_value(payload.get("risk_score")) != "—":
            remember("package", f"{payload.get('package')}@{payload.get('version')}", payload)
        st.rerun()

    payload = st.session_state.get("package_scan_result", {})
    if payload.get("package") != package_name:
        _placeholders()
        return
    if payload.get("error"):
        st.error(str(payload["error"]))
        return
    st.caption(f"Last completed assessment: {payload.get('package')} @ {payload.get('version')}. Click Scan Package to assess a different selection.")
    _render_payload(package_name, payload)


def _placeholders() -> None:
    left, right = st.columns(2)
    with left:
        reserved_panel(
            "Package risk score",
            "Reserved range: 0 to 100. No score is shown until Module 1 returns one.",
        )
        reserved_panel(
            "Security indicator breakdown",
            "Indicator names, severity, and evidence will be listed from the module output.",
        )
    with right:
        reserved_panel(
            "Package metadata",
            "Maintainers, versions, dependencies, and publish context will appear here. "
            "Nothing on this page is fetched or installed by the scaffold.",
        )
        reserved_panel(
            "Recommended security actions",
            "Actions will be shown only when the supply-chain detector supplies them.",
        )


def _render_payload(package_name: str, payload: dict) -> None:
    score = payload.get("risk_score")
    st.metric("Package risk score", risk_score_value(score))
    if risk_score_value(score) == "—":
        st.warning("Module 1 did not return a finite risk score between 0 and 100.")
    st.caption(f"Module output for {package_name}. This value was returned by Module 1.")
    metadata = payload.get("metadata", {})
    st.info("Simulated metadata — harmless local fixture." if metadata.get("simulated") else f"Real public metadata — {metadata.get('source', 'source unspecified')}.")
    st.write(f"Risk level: {payload.get('risk_level', 'Unavailable')} · Threshold: {payload.get('threshold', 'Unavailable')}")
    if metadata.get("missing_features"):
        st.warning("Missing metadata features: " + ", ".join(metadata["missing_features"]) + ". Missing features contribute zero; this is not evidence of safety.")
    st.caption(str(payload.get("disclaimer", "Suspicious metadata is not proof of malware.")))
    st.download_button("Download package assessment", json.dumps(payload, indent=2), file_name="package_assessment.json", mime="application/json")
    indicators = payload.get("indicators")
    metadata = payload.get("metadata")
    actions = payload.get("recommended_actions")
    with st.container(border=True):
        st.subheader("Security indicator breakdown")
        if isinstance(indicators, list) and indicators:
            st.json(indicators)
        else:
            st.caption("Module 1 did not return indicators.")
    with st.container(border=True):
        st.subheader("Package metadata")
        if isinstance(metadata, dict) and metadata:
            st.json(metadata)
        else:
            st.caption("Module 1 did not return metadata.")
    with st.container(border=True):
        st.subheader("Recommended security actions")
        if isinstance(actions, list) and actions:
            for action in actions:
                st.write("- " + str(action))
        else:
            st.caption("Module 1 did not return actions.")
