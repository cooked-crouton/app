from pathlib import Path

from streamlit.testing.v1 import AppTest

from contracts import ChatMessage, RecipeRequest, Role, Source
from services.factory import Services
from services.mocks import MockChatService, MockRecipeService, MockVisionService
from utils.chat import MAX_HISTORY, build_request, recipe_context, sources_markdown

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _analysis():
    return MockVisionService().analyze_image(b"x")


def _recipe(analysis):
    return MockRecipeService().generate(RecipeRequest.from_analysis(analysis)).recipe


# --- pure helpers ---------------------------------------------------------------------


def test_recipe_context_describes_the_displayed_recipe():
    analysis = _analysis()
    recipe = _recipe(analysis)
    context = recipe_context(recipe, analysis)
    assert recipe.title in context
    assert "- Chicken : 150 g" in context
    assert f"1. {recipe.steps[0]}" in context


def test_recipe_context_falls_back_to_ingredients_then_none():
    assert "chicken" in recipe_context(None, _analysis())
    assert recipe_context(None, None) is None



def test_recipe_context_starts_with_the_dietary_constraints():
    analysis = _analysis()
    context = recipe_context(_recipe(analysis), analysis, ["no gluten", "vegan"])
    assert context.startswith("My dietary constraints: no gluten, vegan.\nI am looking at")
    assert recipe_context(None, None, ["vegan"]) == "My dietary constraints: vegan."
    assert recipe_context(None, None, []) is None

def test_build_request_puts_the_context_first_and_keeps_the_turns():
    turns = [
        ChatMessage(role=Role.USER, content="Hi"),
        ChatMessage(role=Role.ASSISTANT, content="Hello"),
    ]
    request = build_request("Question?", turns, "Context")
    assert request.message == "Question?"
    assert [m.content for m in request.history] == ["Context", "Hi", "Hello"]
    assert build_request("Q", turns, None).history == turns


def test_build_request_drops_the_oldest_turns_beyond_the_limit():
    turns = [ChatMessage(role=Role.USER, content=str(n)) for n in range(80)]
    request = build_request("Q", turns, "Context")
    assert len(request.history) == MAX_HISTORY
    assert request.history[0].content == "Context"
    assert request.history[-1].content == "79"


def test_sources_markdown_links_only_when_a_url_exists():
    text = sources_markdown([Source(title="A", url="http://a"), Source(title="B")])
    assert text == "- [A](http://a)\n- B"


# --- UI ---------------------------------------------------------------------------------


def _chat(**state) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    for key, value in state.items():
        at.session_state[key] = value
    return at.run()


def _ask(at: AppTest, text: str) -> AppTest:
    at.tabs[2].chat_input[0].set_value(text)
    return at.run()


def test_question_gets_an_answer_with_its_sources():
    at = _ask(_chat(), "Can I use olive oil?")
    assert not at.exception
    history = at.session_state["chat_history"]
    assert [t["role"] for t in history] == ["user", "assistant"]
    assert history[0]["content"] == "Can I use olive oil?"
    assert history[1]["sources"]
    sources = "\n".join(m.value for m in at.tabs[2].expander[0].markdown)
    assert "[Pasta Carbonara Traditionnelles](https://www.marmiton.org" in sources


def test_history_and_recipe_context_are_sent_to_the_service(monkeypatch):
    import ui.chat as panel

    requests = []

    class Spy(MockChatService):
        def ask(self, request):
            requests.append(request)
            return super().ask(request)

    services = Services(vision=MockVisionService(), recipe=MockRecipeService(), chat=Spy())
    monkeypatch.setattr(panel, "get_services", lambda _settings: services)
    analysis = _analysis()
    at = _chat(analysis=analysis, recipe=_recipe(analysis))
    at = _ask(_ask(at, "First?"), "Second?")
    assert not at.exception
    assert len(at.session_state["chat_history"]) == 4
    last = requests[-1]
    assert last.message == "Second?"
    assert last.history[0].content.startswith("I am looking at this recipe")
    assert [m.content for m in last.history[1:2]] == ["First?"]
    assert last.history[2].role == Role.ASSISTANT



def test_sidebar_constraints_are_sent_with_the_question(monkeypatch):
    import ui.chat as panel

    requests = []

    class Spy(MockChatService):
        def ask(self, request):
            requests.append(request)
            return super().ask(request)

    services = Services(vision=MockVisionService(), recipe=MockRecipeService(), chat=Spy())
    monkeypatch.setattr(panel, "get_services", lambda _settings: services)
    at = _chat()
    at.sidebar.multiselect(key="diets").set_value(["vegan"]).run()
    at = _ask(at, "Ideas?")
    assert not at.exception
    assert requests[-1].history[0].content == "My dietary constraints: vegan."

def test_suggestion_button_asks_the_question():
    at = _chat()
    next(b for b in at.tabs[2].button if b.label.startswith("How can I replace")).click().run()
    assert not at.exception
    assert at.session_state["chat_history"][0]["content"] == "How can I replace the butter?"


def test_clear_conversation_empties_the_history():
    at = _ask(_chat(), "Hello?")
    next(b for b in at.tabs[2].button if b.label == "Clear conversation").click().run()
    assert not at.exception
    assert at.session_state["chat_history"] == []


def test_chat_failure_shows_a_message_not_a_traceback(monkeypatch):
    import ui.chat as panel

    class Broken(MockChatService):
        def ask(self, request):
            raise ConnectionError("refused")

    services = Services(vision=MockVisionService(), recipe=MockRecipeService(), chat=Broken())
    monkeypatch.setattr(panel, "get_services", lambda _settings: services)
    at = _ask(_chat(), "Hello?")
    assert not at.exception
    assert any("No sourced answer" in e.value for e in at.error)
    assert at.session_state["chat_history"] == []
