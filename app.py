"""Streamlit-Einstiegspunkt mit Menüzeile für Einzelanalyse und Übersicht.

Start:  uv run --locked streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from views.detail import render_detail
from views.overview import render_overview

st.set_page_config(page_title="Trailing-Stop-Analyse", page_icon="📉", layout="wide")

navigation = st.navigation(
    [
        st.Page(render_detail, title="Einzelanalyse", icon=":material/analytics:",
                url_path="detail", default=True),
        st.Page(render_overview, title="Übersicht", icon=":material/table:",
                url_path="uebersicht"),
    ],
    position="top",
)
navigation.run()
