"""RansomChain light workspace: package checks, endpoint analysis, and investigations.

Launch locally with:

    streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from dashboard.components import render_sidebar
from dashboard.pages import PAGES
from dashboard.theme import inject_theme

st.set_page_config(
    page_title="RansomChain",
    page_icon=":shield:",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_theme()

_PAGE_NAMES = [name for name, _render in PAGES]
_RENDERERS = {name: render for name, render in PAGES}

selected = render_sidebar(_PAGE_NAMES)
_RENDERERS[selected]()
