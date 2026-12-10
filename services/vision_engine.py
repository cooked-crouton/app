"""`VisionService` backed by vision_engine (D2), imported as a Python module.

vision_engine returns plain dicts with its own field names (`estimated_weight_g`, `kcal`,
`carbohydrate_g`, `state` + `cooking_method`...): they are converted to the app contracts
here, and its exceptions to the ones the UI knows how to explain.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

from config import Settings
from contracts import (
    AnalyzeIngredientsRequest,
    CookingState,
    DetectedIngredient,
    Macros,
    NutritionAnalysis,
    VisionModelNotFoundError,
    VisionUnavailableError,
)


@lru_cache(maxsize=1)
def _load_analyzer(csv_path: Path, model: str, base_url: str, timeout_s: float) -> Any:
    """Build vision_engine's `FoodAnalyzer` once (reading the nutrition CSV is not free)."""
    from vision_engine import FoodAnalyzer, NutritionDatabase, OllamaVisionAnalyzer

    nutrition = NutritionDatabase.from_csv(csv_path)
    vision = OllamaVisionAnalyzer(
        model=model,
        base_url=base_url,
        timeout=timeout_s,
        ingredient_catalog=nutrition.food_names,  # the model picks names the CSV knows
    )
    return FoodAnalyzer(nutrition=nutrition, vision=vision)


class VisionEngineService:
    """Real `VisionService`. `analyzer` is only given by tests; otherwise it is built
    from the settings on first use, inside the call, so setup errors reach the UI."""

    def __init__(self, settings: Settings, analyzer: Any = None) -> None:
        self._settings = settings
        self._analyzer = analyzer

    def analyze_image(self, image: bytes, portions: int = 1) -> NutritionAnalysis:
        if not image:
            raise ValueError("Empty image.")
        result = self._call(lambda a: a.analyze_image(image, servings=portions))
        if not result["ingredients"]:
            raise ValueError("No food was recognised in this photo. Try another one.")
        return to_analysis(result, portions)

    def analyze_ingredients(self, request: AnalyzeIngredientsRequest) -> NutritionAnalysis:
        items = []
        for ingredient in request.ingredients:
            if ingredient.grams is None:
                raise ValueError(f"Give a weight for '{ingredient.name}'.")
            state, method = _to_engine_state(ingredient.cooking_state)
            items.append(
                {
                    "name": ingredient.name,
                    "estimated_weight_g": ingredient.grams,
                    "state": state,
                    "cooking_method": method,
                }
            )
        result = self._call(lambda a: a.analyze_ingredients(items, servings=request.portions))
        return to_analysis(result, request.portions)

    def _call(self, func) -> dict:
        """Run `func(analyzer)`, translating vision_engine errors for the UI."""
        try:
            analyzer = self._analyzer or self._build()
            return func(analyzer)
        except ConnectionError:
            raise VisionUnavailableError() from None
        except RuntimeError as exc:
            # vision_engine wraps Ollama's HTTP errors; 404 means the model is not pulled.
            cause = exc.__cause__
            if isinstance(cause, HTTPError) and cause.code == 404:
                raise VisionModelNotFoundError() from None
            raise
        except KeyError as exc:  # food missing from the nutrition CSV
            raise ValueError(exc.args[0] if exc.args else str(exc)) from None

    def _build(self) -> Any:
        s = self._settings
        if not s.nutrition_csv.is_file():
            raise ValueError(
                f"Nutrition CSV not found: {s.nutrition_csv}. Set NUTRITION_CSV in .env."
            )
        return _load_analyzer(s.nutrition_csv, s.vision_model, s.ollama_url, s.vision_timeout_s)


def _macros(values: dict) -> Macros:
    return Macros(
        protein_g=values["protein_g"],
        carbs_g=values["carbohydrate_g"],
        fat_g=values["fat_g"],
        calories_kcal=values["kcal"],
    )


def _to_state(state: str, method: str) -> CookingState:
    """vision_engine `state` + `cooking_method` -> app `CookingState`."""
    if state == "raw":
        return CookingState.RAW
    if state != "cooked":
        return CookingState.UNKNOWN
    if method in ("boiled", "steamed", "fried", "grilled", "roasted", "baked"):
        return CookingState(method)
    return CookingState.COOKED  # sauteed, other, unknown


def _to_engine_state(state: CookingState) -> tuple[str, str]:
    """App `CookingState` -> vision_engine (`state`, `cooking_method`)."""
    if state == CookingState.RAW:
        return "raw", "none"
    if state == CookingState.UNKNOWN:
        return "unknown", "unknown"
    if state == CookingState.COOKED:
        return "cooked", "unknown"
    return "cooked", state.value


def to_analysis(result: dict, portions: int) -> NutritionAnalysis:
    """Convert a vision_engine result dict to the app's `NutritionAnalysis`."""
    return NutritionAnalysis(
        ingredients=[
            DetectedIngredient(
                name=item["name"].strip().lower(),
                estimated_grams=item["estimated_weight_g"],
                cooking_state=_to_state(item["state"], item["cooking_method"]),
                confidence=item.get("confidence"),
                macros=_macros(item["nutrition"]),
            )
            for item in result["ingredients"]
        ],
        total_macros=_macros(result["total"]),
        portions=portions,
        macros_per_portion=_macros(result["per_serving"]),
    )
