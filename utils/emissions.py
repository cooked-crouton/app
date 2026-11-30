"""CodeCarbon emissions reported by Rag_llm: format them and keep a session total."""

from collections.abc import MutableMapping

TOTAL_KEY = "emissions_kgco2eq"


def format_emissions(kg: float) -> str:
    """Emissions in grams of CO2 equivalent, 3 significant digits (LLM calls are tiny)."""
    return f"{kg * 1000:.3g} g CO₂eq"


def add_emissions(state: MutableMapping, kg: float | None) -> None:
    """Add one measured call to the session total; unknown emissions are skipped."""
    if kg is not None:
        state[TOTAL_KEY] = state.get(TOTAL_KEY, 0.0) + kg
