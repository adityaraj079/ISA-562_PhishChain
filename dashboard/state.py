"""Session-only assessment history; never a device monitor or incident database."""
from __future__ import annotations

import streamlit as st


def remember(kind: str, key: str, result: dict) -> None:
    records = dict(st.session_state.get(f"{kind}_results", {}))
    records[key] = result
    st.session_state[f"{kind}_results"] = records
    st.session_state[f"latest_{kind}_result"] = result


def records(kind: str) -> list[dict]:
    return list(st.session_state.get(f"{kind}_results", {}).values())
