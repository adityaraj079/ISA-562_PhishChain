"""Light visual theme for the RansomChain workspace."""
import streamlit as st

CSS = """
<style>
    .stApp { background: #F6F8FC; }
    .stMainBlockContainer { max-width: 1240px; padding-top: 2.5rem; padding-bottom: 4rem; }
    section[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E4E9F2; }
    .rc-brand { font-size: 1.5rem; font-weight: 750; letter-spacing: -.05em; color: #173661; }
    .rc-kicker { color: #3161BC; font-size: .72rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; margin-bottom: .5rem; }
    .rc-subtitle { color: #53657E; font-size: 1.05rem; line-height: 1.6; margin-bottom: 1.75rem; max-width: 760px; }
    .rc-note { color: #53657E; line-height: 1.6; }
    h1, h2, h3 { color: #162C48; letter-spacing: -.035em; }
    h1 { font-weight: 750 !important; }
    div[data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #E4E9F2; border-radius: 14px; padding: 1.1rem 1.2rem; }
    div[data-testid="stVerticalBlockBorderWrapper"] { border-color: #E4E9F2 !important; border-radius: 14px; }
    [data-testid="stExpander"] { background: #FFFFFF; border-radius: 12px; }
    div[data-testid="stButton"] button { border-radius: 9px; min-height: 2.65rem; font-weight: 600; }
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: #53657E !important; opacity: 1; }
    @media (max-width: 640px) { .stMainBlockContainer { padding-top: 1.5rem; } }
</style>
"""


def inject_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
