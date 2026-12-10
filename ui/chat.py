"""Area 3: contextual chat about the displayed recipe, with sourced answers."""

import streamlit as st

from config import settings
from contracts import ChatData, ChatMessage, RagLlmError, Role
from services.factory import get_services
from utils.chat import build_request, recipe_context, sources_markdown
from utils.constraints import selected_constraints
from utils.emissions import add_emissions, format_emissions
from utils.streaming import stream_text

SUGGESTIONS = [
    "How can I replace the butter?",
    "How can I make it lower in carbs?",
    "What can I serve with it?",
]


def render_chat() -> None:
    st.header("Chat")
    # The conversation lives in the session (created empty the first time), because
    # Streamlit does not remember what was displayed during the previous run.
    history: list[dict] = st.session_state.setdefault("chat_history", [])
    recipe = st.session_state.get("recipe")
    if recipe is not None:
        st.caption(f"Asking about: **{recipe.title}**")
    else:
        st.caption("Generate a recipe to ask questions about it, or ask a general question.")

    # Reserve a block above the input box. A new question is added into it later, so it
    # appears above the input even though the code runs after it.
    messages = st.container()
    with messages:
        # Redraw the whole conversation on each run.
        for turn in history:
            _render_turn(turn)

    prompt = None
    if not history:
        columns = st.columns(len(SUGGESTIONS))
        for column, suggestion in zip(columns, SUGGESTIONS):
            if column.button(suggestion, key=f"suggestion_{suggestion}"):
                prompt = suggestion
    elif st.button("Clear conversation"):
        history.clear()
        st.rerun()
    # Returns the typed message once, on the run where it is sent; otherwise None.
    prompt = st.chat_input("Ask about your recipe...") or prompt

    if prompt:
        with messages:
            _answer(prompt, history)


def _render_turn(turn: dict) -> None:
    # Chat bubble; the role ("user" or "assistant") picks the avatar.
    with st.chat_message(turn["role"]):
        st.markdown(turn["content"])
        if turn.get("sources"):
            _render_sources(turn["sources"])
        if turn.get("emissions") is not None:
            st.caption(f"🌱 {format_emissions(turn['emissions'])}")


def _render_sources(sources) -> None:
    with st.expander(f"Sources ({len(sources)})"):
        st.markdown(sources_markdown(sources))


def _answer(prompt: str, history: list[dict]) -> None:
    """Show the question, ask the chat service and stream its sourced answer."""
    with st.chat_message("user"):
        st.markdown(prompt)
    context = recipe_context(
        st.session_state.get("recipe"),
        st.session_state.get("analysis"),
        selected_constraints(st.session_state),
    )
    turns = [ChatMessage(role=Role(t["role"]), content=t["content"]) for t in history]
    with st.chat_message("assistant"):
        try:
            with st.spinner("Thinking..."):
                data: ChatData = get_services(settings).chat.ask(
                    build_request(prompt, turns, context)
                )
        except RagLlmError as error:
            st.error(f"No sourced answer could be obtained. {error}")
            return
        except Exception:  # noqa: BLE001 - shown to the user, never a traceback
            st.error(
                "No sourced answer could be obtained. Check that the chat service is running."
            )
            return
        st.write_stream(stream_text(data.response))
        _render_sources(data.sources)
    history.append({"role": "user", "content": prompt})
    history.append(
        {
            "role": "assistant",
            "content": data.response,
            "sources": data.sources,
            "emissions": data.emissions_kgco2eq,
        }
    )
    add_emissions(st.session_state, data.emissions_kgco2eq)
    st.rerun()  # redraw the history statically (hides the suggestions)
