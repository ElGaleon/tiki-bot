"""Streamlit entry script (run by `python -m ultimate_bot.dashboard`)."""

import streamlit as st

from ultimate_bot.dashboard.views import PAGES

st.set_page_config(page_title="Squadra · presenze", page_icon="🥏", layout="wide")
pages = [
    st.Page(fn, title=title, url_path=path, default=i == 0)
    for i, (title, fn, path) in enumerate(PAGES)
]
st.navigation(pages, position="top").run()
