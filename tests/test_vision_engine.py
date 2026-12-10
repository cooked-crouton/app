"""VisionEngineService with a fake vision_engine analyzer (vision_engine need not be installed)."""

from email.message import Message
from urllib.error import HTTPError

import pytest

import config
from contracts import (
    AnalyzeIngredientsRequest,
    CookingState,
    IngredientInput,
    VisionModelNotFoundError,
    VisionUnavailableError,
)
from services.analysis import describe_error
from services.vision_engine import VisionEngineService, to_analysis


def _nutrition(kcal, protein, carbs, fat):
    return {"kcal": kcal, "protein_g": protein, "carbohydrate_g": carbs, "fat_g": fat}


RESULT = {
    "ingredients": [
        {
            "name": "Tomato",
            "estimated_weight_g": 150.0,
            "state": "raw",
            "cooking_method": "none",
            "confidence": 0.8,
            "nutrition": _nutrition(27.0, 1.32, 5.84, 0.3),
        },
        {
            "name": "chicken",
            "estimated_weight_g": 100.0,
            "state": "cooked",
            "cooking_method": "grilled",
            "confidence": 0.6,
            "nutrition": _nutrition(165.0, 27.0, 0.0, 7.0),
        },
    ],
    "total": _nutrition(192.0, 28.32, 5.84, 7.3),
    "per_serving": _nutrition(96.0, 14.16, 2.92, 3.65),
    "servings": 2.0,
}


class FakeAnalyzer:
    """Records the calls; returns `result` or raises `error`."""

    def __init__(self, result=RESULT, error=None):
        self.result, self.error, self.calls = result, error, []

    def analyze_image(self, image, servings=1):
        self.calls.append(("image", image, servings))
        if self.error:
            raise self.error
        return self.result

    def analyze_ingredients(self, ingredients, servings=1):
        self.calls.append(("ingredients", ingredients, servings))
        if self.error:
            raise self.error
        return self.result


def _service(analyzer=None):
    return VisionEngineService(config.load_settings(), analyzer or FakeAnalyzer())


def test_result_is_converted_to_the_app_contract():
    a = to_analysis(RESULT, portions=2)
    tomato, chicken = a.ingredients
    assert (tomato.name, tomato.estimated_grams, tomato.cooking_state) == ("tomato", 150.0, CookingState.RAW)
    assert tomato.macros.carbs_g == 5.84 and tomato.macros.calories_kcal == 27.0
    assert chicken.cooking_state == CookingState.GRILLED
    assert a.total_macros.protein_g == 28.32
    assert a.macros_per_portion.fat_g == 3.65
    assert a.portions == 2


@pytest.mark.parametrize(
    "state,method,expected",
    [
        ("cooked", "steamed", CookingState.STEAMED),
        ("cooked", "sauteed", CookingState.COOKED),
        ("cooked", "unknown", CookingState.COOKED),
        ("unknown", "unknown", CookingState.UNKNOWN),
    ],
)
def test_cooking_state_mapping(state, method, expected):
    item = dict(RESULT["ingredients"][0], state=state, cooking_method=method)
    assert to_analysis(dict(RESULT, ingredients=[item]), 1).ingredients[0].cooking_state == expected


def test_analyze_image_passes_bytes_and_portions():
    fake = FakeAnalyzer()
    a = _service(fake).analyze_image(b"jpeg", portions=2)
    assert fake.calls == [("image", b"jpeg", 2)]
    assert [i.name for i in a.ingredients] == ["tomato", "chicken"]


def test_photo_without_food_is_a_readable_error():
    fake = FakeAnalyzer(result=dict(RESULT, ingredients=[]))
    with pytest.raises(ValueError, match="No food was recognised"):
        _service(fake).analyze_image(b"jpeg")


def test_analyze_ingredients_sends_engine_fields():
    fake = FakeAnalyzer()
    request = AnalyzeIngredientsRequest(
        ingredients=[
            IngredientInput(name="tomato", grams=150, cooking_state=CookingState.RAW),
            IngredientInput(name="chicken", grams=100, cooking_state=CookingState.GRILLED),
            IngredientInput(name="rice", grams=80, cooking_state=CookingState.COOKED),
        ],
        portions=3,
    )
    _service(fake).analyze_ingredients(request)
    kind, items, servings = fake.calls[0]
    assert (kind, servings) == ("ingredients", 3)
    assert [(i["state"], i["cooking_method"]) for i in items] == [
        ("raw", "none"),
        ("cooked", "grilled"),
        ("cooked", "unknown"),
    ]
    assert items[0]["estimated_weight_g"] == 150


def test_missing_weight_is_asked_for():
    request = AnalyzeIngredientsRequest(ingredients=[IngredientInput(name="rice")])
    with pytest.raises(ValueError, match="Give a weight for 'rice'"):
        _service().analyze_ingredients(request)


def _http_error(code):
    return HTTPError("http://127.0.0.1:11434/api/chat", code, "error", Message(), None)


def _wrapped(code):
    """vision_engine raises RuntimeError from the HTTPError."""
    try:
        raise RuntimeError(f"Ollama returned HTTP {code}") from _http_error(code)
    except RuntimeError as exc:
        return exc


@pytest.mark.parametrize(
    "error,expected",
    [
        (ConnectionError("Cannot reach local Ollama"), VisionUnavailableError),
        (_wrapped(404), VisionModelNotFoundError),
        (_wrapped(500), RuntimeError),
        (KeyError("No nutrition data for 'kale'. Add it to the CSV."), ValueError),
        (ValueError("Image bytes are empty"), ValueError),
    ],
)
def test_engine_errors_are_translated(error, expected):
    with pytest.raises(expected):
        _service(FakeAnalyzer(error=error)).analyze_image(b"jpeg")


def test_unknown_food_message_is_shown_to_the_user():
    error = KeyError("No nutrition data for 'kale'. Add it to the CSV.")
    with pytest.raises(ValueError) as caught:
        _service(FakeAnalyzer(error=error)).analyze_image(b"jpeg")
    message = describe_error(caught.value, config.load_settings())
    assert message == "No nutrition data for 'kale'. Add it to the CSV."


def test_missing_nutrition_csv_is_a_readable_error(monkeypatch, tmp_path):
    monkeypatch.setenv("NUTRITION_CSV", str(tmp_path / "missing.csv"))
    service = VisionEngineService(config.load_settings())
    with pytest.raises(ValueError, match="NUTRITION_CSV"):
        service.analyze_image(b"jpeg")
