"""Visual theme for the RansomChain dashboard."""

from __future__ import annotations

import streamlit as st

CSS = """
<style>
    .stApp {
        background:
            radial-gradient(900px 420px at 8% -10%, rgba(46, 230, 166, 0.08), transparent 55%),
            radial-gradient(700px 380px at 100% 0%, rgba(122, 162, 255, 0.08), transparent 50%),
            #0B1220;
    }
    section[data-testid="stSidebar"] {
        background: #0E1626;
        border-right: 1px solid #243049;
    }
    section[data-testid="stSidebar"] .rc-brand {
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: -0.03em;
        margin-bottom: 0.15rem;
    }
    .rc-kicker {
        color: #2EE6A6;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        margin-bottom: 0.35rem;
    }
    .rc-subtitle {
        color: #9AABC4;
        font-size: 1.05rem;
        line-height: 1.45;
        margin-top: -0.35rem;
        margin-bottom: 0.8rem;
    }
    .rc-note {
        color: #9AABC4;
        font-size: 0.92rem;
        line-height: 1.5;
    }
    div[data-testid="stMetric"] {
        background: #141C2F;
        border: 1px solid #243049;
        border-radius: 12px;
        padding: 0.85rem 1rem;
    }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(20, 28, 47, 0.88);
        border-color: #243049 !important;
    }
    h1, h2, h3 {
        letter-spacing: -0.03em;
    }
</style>
"""


def inject_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
