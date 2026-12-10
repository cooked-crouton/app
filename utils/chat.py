"""Pure helpers for the chat: build the Rag_llm request and present the sources."""

from contracts import ChatMessage, ChatRequest, NutritionAnalysis, Recipe, Role, Source
from utils.nutrition import recipe_ingredient_lines

MAX_HISTORY = 50  # ChatRequest.history max_length
MAX_CONTENT = 4000  # ChatMessage.content max_length


def recipe_context(
    recipe: Recipe | None,
    analysis: NutritionAnalysis | None,
    constraints: list[str] | None = None,
) -> str | None:
    """Describe the displayed recipe (or the detected ingredients) and the user's dietary
    constraints for the LLM, if any."""
    if recipe is not None:
        lines = (
            recipe_ingredient_lines(recipe, analysis)
            if analysis is not None
            else recipe.used_ingredients
        )
        steps = "\n".join(f"{n}. {s}" for n, s in enumerate(recipe.steps, start=1))
        text = (
            f"I am looking at this recipe: {recipe.title}.\n"
            f"Ingredients:\n" + "\n".join(f"- {line}" for line in lines) + f"\nSteps:\n{steps}"
        )
    elif analysis is not None:
        names = ", ".join(i.name for i in analysis.ingredients)
        text = f"I have these ingredients: {names}."
    else:
        text = ""
    if constraints:  # first, so a long recipe cannot truncate it
        text = f"My dietary constraints: {', '.join(constraints)}.\n{text}"
    return text.strip()[:MAX_CONTENT] or None


def build_request(
    message: str, turns: list[ChatMessage], context: str | None
) -> ChatRequest:
    """`message` plus the prior turns; the recipe context goes first as a user turn.

    Rag_llm has no context field (see docs/integration.md), so the context is sent in
    `history`. The oldest turns are dropped to respect the history limit.
    """
    prefix = [ChatMessage(role=Role.USER, content=context)] if context else []
    kept = turns[-(MAX_HISTORY - len(prefix)):]
    return ChatRequest(message=message, history=prefix + kept)


def sources_markdown(sources: list[Source]) -> str:
    """One bullet per source, as a link when the source has a URL."""
    return "\n".join(
        f"- [{s.title}]({s.url})" if s.url else f"- {s.title}" for s in sources
    )
