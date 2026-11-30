"""Shared layout pieces for placeholder dashboard sections."""

from __future__ import annotations

import html
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from modules.registry import MODULE_SPECS, ModuleSpec, ModuleStatus, integration_snapshot

UNAVAILABLE = "—"
NOT_MEASURED = "Not measured"


def risk_score_value(value: object) -> int | float | str:
    """Reject invalid module scores instead of displaying misleading findings."""
    if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100:
        return value
    return UNAVAILABLE


def render_sidebar(page_names: list[str]) -> str:
    status = integration_snapshot()
    with st.sidebar:
        st.markdown('<div class="rc-brand">RansomChain</div>', unsafe_allow_html=True)
        st.caption("ISA 562 · George Mason University")
        st.divider()
        selected = st.radio("Navigate", page_names)
        st.divider()
        st.markdown("**Module status**")
        for item in status:
            if item.ready:
                st.success(f"{item.spec.title}: ready")
            else:
                st.info(f"{item.spec.title}: not integrated")
        st.caption(
            "Detection runs only after each module and its calibrated config are present. "
            "This scaffold does not train models or invent scores."
        )
    return selected


def page_intro(kicker: str, title: str, subtitle: str) -> None:
    st.markdown(f'<div class="rc-kicker">{html.escape(kicker)}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="rc-subtitle">{html.escape(subtitle)}</div>', unsafe_allow_html=True)


def unavailable_metrics(items: list[tuple[str, str]]) -> None:
    columns = st.columns(len(items))
    for column, (label, help_text) in zip(columns, items):
        column.metric(label, UNAVAILABLE, help=help_text)


def reserved_panel(title: str, body: str) -> None:
    with st.container(border=True):
        st.subheader(title)
        st.markdown(f'<p class="rc-note">{html.escape(body)}</p>', unsafe_allow_html=True)


def module_status_panel(status: ModuleStatus) -> None:
    with st.container(border=True):
        st.markdown(f"**{status.spec.title}** · {status.spec.owner}")
        if status.ready:
            st.success(status.user_message)
        else:
            st.info(status.user_message)
        config_label = "found" if status.config_present else "not found"
        readable = "readable" if status.config_readable else "not readable"
        st.caption(
            f"Expected module: `{status.spec.import_name}` · "
            f"entrypoint `{status.spec.entrypoint}` · "
            f"config `artifacts/{status.spec.config_filename}` ({config_label}, {readable})"
        )


def empty_table(columns: list[str], caption: str) -> None:
    frame = pd.DataFrame(columns=columns)
    st.dataframe(frame, width="stretch", hide_index=True)
    st.caption(caption)


def empty_figure(message: str) -> go.Figure:
    figure = go.Figure()
    figure.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=340,
        margin=dict(l=24, r=24, t=36, b=24),
        xaxis={"visible": False},
        yaxis={"visible": False},
        annotations=[
            {
                "text": message,
                "showarrow": False,
                "font": {"size": 15, "color": "#9AABC4"},
                "xref": "paper",
                "yref": "paper",
                "x": 0.5,
                "y": 0.5,
            }
        ],
    )
    return figure


def show_chart(message: str) -> None:
    st.plotly_chart(empty_figure(message), width="stretch")


def spec_by_key(key: str) -> ModuleSpec:
    for spec in MODULE_SPECS:
        if spec.key == key:
            return spec
    raise KeyError(key)
