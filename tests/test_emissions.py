from pathlib import Path

from streamlit.testing.v1 import AppTest

from services.mocks import MockVisionService
from utils.emissions import TOTAL_KEY, add_emissions, format_emissions

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_format_emissions_in_grams():
    assert format_emissions(0.0000385) == "0.0385 g CO₂eq"
    assert format_emissions(0.0) == "0 g CO₂eq"
    assert format_emissions(0.0123456) == "12.3 g CO₂eq"


def test_add_emissions_sums_and_skips_unknown():
    state = {}
    add_emissions(state, 0.001)
    add_emissions(state, None)
    add_emissions(state, 0.002)
    assert state[TOTAL_KEY] == 0.003


def _sidebar_total(at: AppTest) -> str:
    return next(m.value for m in at.sidebar.metric if "Session emissions" in m.label)


def test_sidebar_starts_at_zero():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert _sidebar_total(at) == "0 g CO₂eq"


def test_recipe_and_chat_emissions_are_shown_and_summed():
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["analysis"] = MockVisionService().analyze_image(b"x")
    at = at.run()
    next(b for b in at.tabs[1].button if b.label == "Generate recipe").click().run()
    assert any("Generation footprint: 0.0385 g" in c.value for c in at.tabs[1].caption)
    at.tabs[2].chat_input[0].set_value("Butter?")
    at = at.run()
    assert not at.exception
    assert any(c.value == "🌱 0.0215 g CO₂eq" for c in at.tabs[2].caption)
    assert at.session_state[TOTAL_KEY] == 0.0000385 + 0.0000215
    assert _sidebar_total(at) == "0.06 g CO₂eq"
