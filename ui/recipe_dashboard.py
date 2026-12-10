"""Area 2: Recipe & Dashboard."""

import streamlit as st

from components.macros import (
    render_ingredient_bars,
    render_macros_pie,
    render_metrics,
    selected_portions,
)
from config import settings
from contracts import NutritionAnalysis, RagLlmError, Recipe, RecipeRequest
from services.factory import get_services
from utils.constraints import selected_constraints
from utils.emissions import add_emissions, format_emissions
from utils.nutrition import per_portion, recipe_ingredient_lines
from utils.streaming import stream_text


def render_recipe_dashboard() -> None:
    st.header("Recipe & Dashboard")
    # Written to the session by the Upload tab: this is how the tabs share data.
    analysis: NutritionAnalysis | None = st.session_state.get("analysis")
    if analysis is None:
        st.info("Analyze a photo in the Upload & Analysis tab to see the nutrition dashboard.")
        return
    _render_recipe(analysis)
    portions = selected_portions(analysis)
    # Radio buttons: returns the selected label.
    scope = st.radio(
        "Show", ["Per portion", "Whole dish"], horizontal=True, key="dashboard_scope"
    )
    macros = (
        per_portion(analysis.total_macros, portions)
        if scope == "Per portion"
        else analysis.total_macros
    )
    st.subheader("Macros")
    if scope == "Per portion":
        st.caption(f"{portions} portion{'s' if portions > 1 else ''}")
    render_metrics(macros)
    render_macros_pie(macros)
    st.subheader("Contribution of each ingredient (whole dish)")
    render_ingredient_bars(analysis)


def _render_recipe(analysis: NutritionAnalysis) -> None:
    """Generate button, then the recipe (title, ingredients, numbered steps)."""
    recipe: Recipe | None = st.session_state.get("recipe")
    if st.button("Regenerate recipe" if recipe else "Generate recipe", type="primary"):
        _generate(analysis)
    # True only on the first display of a new recipe, to animate the steps once.
    fresh = st.session_state.pop("recipe_fresh", False)
    if recipe is None:
        st.caption("Generate a recipe from the ingredients of the analysis.")
        return
    st.subheader(recipe.title)
    if recipe.cook_time:
        st.caption(f"Cooking time: {recipe.cook_time}")
    if recipe.emissions_kgco2eq is not None:
        st.caption(f"🌱 Generation footprint: {format_emissions(recipe.emissions_kgco2eq)}")
    st.markdown("**Ingredients**")
    st.markdown("\n".join(f"- {line}" for line in recipe_ingredient_lines(recipe, analysis)))
    st.markdown("**Steps**")
    for number, step in enumerate(recipe.steps, start=1):
        text = f"{number}. {step}"
        if fresh:
            # Displays the text progressively, "typewriter" style.
            st.write_stream(stream_text(text))
        else:
            st.markdown(text)


def _generate(analysis: NutritionAnalysis) -> None:
    recipes = get_services(settings).recipe
    request = RecipeRequest.from_analysis(analysis, selected_constraints(st.session_state))
    try:
        # Loading animation shown while the code inside the block runs.
        with st.spinner("Generating the recipe..."):
            response = recipes.generate(request)
    except RagLlmError as error:
        st.error(f"The recipe could not be generated. {error}")
        return
    except Exception:  # noqa: BLE001 - shown to the user, never a traceback
        st.error("The recipe could not be generated. Check that the recipe service is running.")
        return
    # Save first, then rerun: the page is redrawn from the session state, including the
    # sidebar total that was already drawn during this run.
    st.session_state["recipe"] = response.recipe
    add_emissions(st.session_state, response.recipe.emissions_kgco2eq)
    st.session_state["recipe_fresh"] = True  # stream it on the next run
    st.session_state["chat_history"] = []  # a new recipe starts a new conversation
    st.rerun()
