"""Sidebar: app title and current (read-only) configuration."""

import streamlit as st

from config import Settings
from utils.emissions import TOTAL_KEY, format_emissions


def render_sidebar(settings: Settings) -> None:
    """Render the sidebar with the app title and active configuration."""
    # Everything inside this block goes into the left side panel.
    with st.sidebar:
        st.title("🥖 Cooked Crouton")
        st.caption("Local, private recipe assistant")
        st.divider()
        st.subheader("Configuration")
        st.text(f"Ollama: {settings.ollama_url}")
        st.text(f"Vision model: {settings.vision_model}")
        st.text(f"Chat model: {settings.chat_model}")
        st.text(f"Services: {'mock' if settings.use_mocks else 'real'}")
        st.divider()
        st.subheader("Environmental impact")
        # `st.metric` shows a label with a large value under it.
        st.metric("Session emissions (CodeCarbon)", format_emissions(st.session_state.get(TOTAL_KEY, 0.0)))
        st.caption("Recipe and chat calls measured by Rag_llm. Image analysis is not measured yet.")
