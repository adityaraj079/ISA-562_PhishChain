"""Package scanner scaffold. Module 1 is invoked only when it is actually present."""

from __future__ import annotations

import re

import streamlit as st

from dashboard.components import module_status_panel, page_intro, reserved_panel, risk_score_value, spec_by_key
from modules.registry import call_module, inspect_module

_PACKAGE_NAME = re.compile(r"^[A-Za-z0-9._@/-]{1,214}$")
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

    with st.form("package_scan"):
        package_name = st.text_input(
            "npm package name",
            placeholder="example-package",
            help="The name is kept in this session. The scaffold does not install it.",
        )
        st.selectbox(
            "Package version",
            ["Versions appear after Module 1 is integrated"],
            disabled=True,
            help="The version list will come from the supply-chain module.",
        )
        submitted = st.form_submit_button("Scan Package", type="primary")

    if not submitted:
        _placeholders()
        return

    if not _PACKAGE_NAME.fullmatch(package_name.strip()):
        st.warning("Enter a package name using letters, numbers, and . _ @ / - only.")
        _placeholders()
        return

    result = call_module(_SPEC, package_name=package_name.strip(), version=None)
    if not result.ok or result.payload is None:
        st.info(result.message)
        _placeholders()
        return

    _render_payload(package_name.strip(), result.payload)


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
