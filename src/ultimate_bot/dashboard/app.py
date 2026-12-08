"""Streamlit entry script (run by `python -m ultimate_bot.dashboard`)."""

import streamlit as st

from ultimate_bot.dashboard.views import main

st.set_page_config(page_title="Statistiche presenze", page_icon="🥏", layout="wide")
main()
