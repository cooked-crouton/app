"""HTTP clients for Rag_llm (`POST /api/v1/generate` and `POST /api/v1/chat`)."""

from typing import TypeVar

import requests
from pydantic import BaseModel, ValidationError

from contracts import (
    ChatData,
    ChatRequest,
    ChatResponse,
    ErrorResponse,
    RagLlmError,
    RecipeRequest,
    RecipeResponse,
)

TIMEOUT_S = 180.0  # a small local LLM on CPU can take a couple of minutes

T = TypeVar("T", bound=BaseModel)


def _post(base_url: str, path: str, body: BaseModel, model: type[T]) -> T:
    """POST `body` as JSON and validate the reply with `model`; any failure -> RagLlmError."""
    url = f"{base_url.rstrip('/')}/api/v1{path}"
    try:
        response = requests.post(url, json=body.model_dump(mode="json"), timeout=TIMEOUT_S)
    except requests.Timeout:
        raise RagLlmError("The recipe service took too long to answer.") from None
    except requests.ConnectionError:
        raise RagLlmError(
            f"The recipe service is not reachable at {base_url}. Is Rag_llm running?"
        ) from None
    if not response.ok:
        try:
            detail = ErrorResponse.model_validate_json(response.text).detail
        except ValidationError:
            detail = f"HTTP {response.status_code}"
        raise RagLlmError(f"The recipe service failed: {detail}")
    try:
        return model.model_validate_json(response.text)
    except ValidationError:
        raise RagLlmError("The recipe service returned an invalid answer. Try again.") from None


class RagLlmRecipeService:
    """`RecipeService` backed by Rag_llm."""

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url

    def generate(self, request: RecipeRequest) -> RecipeResponse:
        return _post(self._base_url, "/generate", request, RecipeResponse)


class RagLlmChatService:
    """`ChatService` backed by Rag_llm. An unsourced answer is rejected as invalid."""

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url

    def ask(self, request: ChatRequest) -> ChatData:
        return _post(self._base_url, "/chat", request, ChatResponse).data
