"""Dietary constraints chosen in the sidebar, turned into the list sent to Rag_llm."""

from collections.abc import Mapping

ALLERGIES = ("gluten", "lactose", "nuts", "eggs", "shellfish")
DIETS = ("vegetarian", "vegan", "low-carb", "halal")
MAX_CONSTRAINTS = 20  # RecipeRequest.dietary_constraints max_length

# st.session_state keys of the sidebar widgets
ALLERGIES_KEY, DIETS_KEY, OTHER_KEY = "allergies", "diets", "other_constraints"


def selected_constraints(state: Mapping) -> list[str]:
    """Allergies as "no <x>", then diets, then the comma-separated free text, deduplicated."""
    items = [f"no {a}" for a in state.get(ALLERGIES_KEY, [])]
    items += list(state.get(DIETS_KEY, []))
    items += [c.strip().lower() for c in state.get(OTHER_KEY, "").split(",")]
    return list(dict.fromkeys(c for c in items if c))[:MAX_CONSTRAINTS]
