import json

import pytest
import requests

import services.rag_llm as rag_llm
from config import load_settings
from contracts import ChatRequest, RagLlmError, RecipeRequest
from services.factory import get_services
from services.vision_engine import VisionEngineService

BASE = "http://127.0.0.1:8080"

RECIPE = {
    "status": "success",
    "recipe": {
        "title": "Chicken rice",
        "cook_time": "20 min",
        "used_ingredients": ["chicken", "rice"],
        "steps": ["Cook the rice.", "Fry the chicken."],
        "emissions_kgco2eq": 0.00004,
    },
}
CHAT = {
    "status": "success",
    "data": {
        "response": "Use olive oil.",
        "sources": [{"title": "Gratin", "url": ""}],
        "emissions_kgco2eq": 0.00002,
    },
}


def _reply(status: int, body) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response._content = (body if isinstance(body, str) else json.dumps(body)).encode()
    return response


@pytest.fixture
def post(monkeypatch):
    """Replace `requests.post`; set `post.result` (a Response or an exception) per test."""

    def fake(url, json, timeout):
        fake.calls.append((url, json, timeout))
        if isinstance(fake.result, Exception):
            raise fake.result
        return fake.result

    fake.calls = []
    monkeypatch.setattr(rag_llm.requests, "post", fake)
    return fake


def test_generate_posts_the_request_and_parses_the_recipe(post):
    post.result = _reply(200, RECIPE)
    request = RecipeRequest(ingredients=["chicken", "rice"], dietary_constraints=["halal"])
    recipe = rag_llm.RagLlmRecipeService(BASE + "/").generate(request).recipe
    assert recipe.steps == ["Cook the rice.", "Fry the chicken."]
    url, body, timeout = post.calls[0]
    assert url == f"{BASE}/api/v1/generate"
    assert body == {"ingredients": ["chicken", "rice"], "dietary_constraints": ["halal"]}
    assert timeout == rag_llm.TIMEOUT_S


def test_chat_returns_the_sourced_answer(post):
    post.result = _reply(200, CHAT)
    data = rag_llm.RagLlmChatService(BASE).ask(ChatRequest(message="Oil?"))
    assert data.response == "Use olive oil."
    assert data.sources[0].title == "Gratin"
    assert post.calls[0][0] == f"{BASE}/api/v1/chat"
    assert post.calls[0][1] == {"message": "Oil?", "history": []}


@pytest.mark.parametrize(
    "result,message",
    [
        (requests.ConnectionError(), "not reachable at http://127.0.0.1:8080"),
        (requests.ReadTimeout(), "took too long"),
        (_reply(500, {"detail": "Erreur RAG : boom"}), "failed: Erreur RAG : boom"),
        (_reply(502, "Bad gateway"), "failed: HTTP 502"),
        # /generate fallback when the LLM did not return valid JSON
        (_reply(200, {"status": "success", "recipe": {"title": "X", "raw_text": "..."}}), "invalid"),
    ],
)
def test_generate_failures_become_a_clear_error(post, result, message):
    post.result = result
    with pytest.raises(RagLlmError, match=message):
        rag_llm.RagLlmRecipeService(BASE).generate(RecipeRequest(ingredients=["egg"]))


def test_unsourced_chat_answer_is_rejected(post):
    post.result = _reply(200, {"status": "success", "data": {"response": "Hi", "sources": []}})
    with pytest.raises(RagLlmError, match="invalid"):
        rag_llm.RagLlmChatService(BASE).ask(ChatRequest(message="Hi"))


def test_factory_returns_the_real_clients_without_mocks(monkeypatch):
    monkeypatch.setenv("USE_MOCKS", "false")
    monkeypatch.setenv("RECIPE_API_URL", "http://localhost:9000")
    services = get_services(load_settings())
    assert isinstance(services.recipe, rag_llm.RagLlmRecipeService)
    assert isinstance(services.chat, rag_llm.RagLlmChatService)
    assert isinstance(services.vision, VisionEngineService)
