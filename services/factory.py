"""Single place deciding which implementation the UI gets (`USE_MOCKS`)."""

from dataclasses import dataclass

from config import Settings
from services.interfaces import ChatService, RecipeService, VisionService
from services.mocks import MockChatService, MockRecipeService, MockVisionService
from services.rag_llm import RagLlmChatService, RagLlmRecipeService


@dataclass(frozen=True)
class Services:
    vision: VisionService
    recipe: RecipeService
    chat: ChatService


# The UI only asks for "a vision / recipe / chat service". Switching between fake and
# real ones is decided here, with USE_MOCKS in the `.env` file.
def get_services(settings: Settings) -> Services:
    """Return mock services when `settings.use_mocks`, the real clients otherwise."""
    if settings.use_mocks:
        # Small delays make spinners and streaming visible while developing the UI.
        return Services(
            vision=MockVisionService(delay=1.0),
            recipe=MockRecipeService(delay=0.5),
            chat=MockChatService(delay=0.3),
        )
    return Services(
        # vision_engine has no code to call yet: keep the mock until it ships.
        vision=MockVisionService(),
        recipe=RagLlmRecipeService(settings.recipe_api_url),
        chat=RagLlmChatService(settings.recipe_api_url),
    )
