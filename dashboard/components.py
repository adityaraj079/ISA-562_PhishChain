"""Shared navigation, page headings, and service availability messages."""

from __future__ import annotations

import html
import math

import streamlit as st

from modules.registry import MODULE_SPECS, ModuleSpec, ModuleStatus

UNAVAILABLE = "—"
NOT_MEASURED = "Not measured"


def risk_score_value(value: object) -> int | float | str:
    """Reject invalid module scores instead of displaying misleading findings."""
    if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100:
        return value
    return UNAVAILABLE


def navigate(page: str) -> None:
    st.session_state["navigation"] = page


def render_sidebar(page_names: list[str]) -> str:
    with st.sidebar:
        st.markdown('<div class="rc-brand">RansomChain</div>', unsafe_allow_html=True)
        st.caption("Supply-chain security workspace")
        st.divider()
        selected = st.radio("Navigate", page_names, key="navigation", label_visibility="collapsed")
        st.divider()
        st.caption("Your assessments stay in this session.")
        with st.expander("About this workspace"):
            st.write("Review npm metadata, analyze synthetic endpoint activity, and investigate related signals.")
            st.caption("Research prototype · ISA 562, George Mason University. Risk signals are not proof of malware. Endpoint and installation data must be synthetic.")
    return selected


def page_intro(kicker: str, title: str, subtitle: str) -> None:
    st.markdown(f'<div class="rc-kicker">{html.escape(kicker)}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="rc-subtitle">{html.escape(subtitle)}</div>', unsafe_allow_html=True)


def module_status_panel(status: ModuleStatus) -> None:
    if not status.ready:
        st.warning(f"{status.spec.title} is currently unavailable. Module not integrated.")
        with st.expander("Service details"):
            st.caption(status.user_message)


def show_chart(message: str) -> None:
    st.caption(message)


def spec_by_key(key: str) -> ModuleSpec:
    for spec in MODULE_SPECS:
        if spec.key == key:
            return spec
    raise KeyError(key)
