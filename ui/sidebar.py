"""Sidebar: app title and current (read-only) configuration."""

import streamlit as st

from config import Settings
from utils.constraints import ALLERGIES, ALLERGIES_KEY, DIETS, DIETS_KEY, OTHER_KEY
from utils.emissions import TOTAL_KEY, format_emissions


def render_sidebar(settings: Settings) -> None:
    """Render the sidebar with the app title and active configuration."""
    # Everything inside this block goes into the left side panel.
    with st.sidebar:
        st.title("🥖 Cooked Crouton")
        st.caption("Local, private recipe assistant")
        st.divider()
        st.subheader("Preferences")
        # With a `key`, each widget's value is kept in st.session_state[key], so the recipe
        # and chat tabs can read it (see utils/constraints.py).
        st.multiselect("Allergies / intolerances", ALLERGIES, key=ALLERGIES_KEY)
        st.multiselect("Diet", DIETS, key=DIETS_KEY)
        st.text_input(
            "Other constraints",
            key=OTHER_KEY,
            max_chars=200,
            placeholder="e.g. no pork, spicy",
            help="Separate constraints with commas.",
        )
        st.caption("Used for the next recipe generation and in the chat.")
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
