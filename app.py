"""Streamlit entry point: `streamlit run app.py`."""

# How Streamlit works, in short:
# - This file is a plain script, run from top to bottom to draw the page.
# - On EVERY user interaction (click, upload, typing...) the whole script runs again.
# - Local variables are therefore lost between runs. Whatever must survive is stored in
#   `st.session_state`, a dictionary kept for the lifetime of one browser tab.
# - Each `st.xxx(...)` call adds an element to the page, in the order of the calls.
import streamlit as st

from config import settings
from ui.chat import render_chat
from ui.recipe_dashboard import render_recipe_dashboard
from ui.sidebar import render_sidebar
from ui.upload_analysis import render_upload_analysis

# Browser tab title and icon, full-width layout.
st.set_page_config(page_title="Cooked Crouton", page_icon="🥖", layout="wide")

render_sidebar(settings)

# Three tabs; what is drawn inside a `with tab:` block goes into that tab.
# All three functions run on each rerun, even for the tabs that are not visible.
upload_tab, recipe_tab, chat_tab = st.tabs(
    ["Upload & Analysis", "Recipe & Dashboard", "Chat"]
)
with upload_tab:
    render_upload_analysis()
with recipe_tab:
    render_recipe_dashboard()
with chat_tab:
    render_chat()
