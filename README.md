# Cooked Crouton

Local Streamlit app (Ollama-powered). 100% local.

## Run

Requires Python 3 (tested with 3.14). In mock mode (the default) nothing else is needed:
no Ollama, no Docker.

Linux / macOS:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt   # add requirements-dev.txt for tests (then: pytest)
cp .env.example .env
streamlit run app.py
```

Windows (PowerShell):

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt   # add requirements-dev.txt for tests (then: pytest)
copy .env.example .env
streamlit run app.py
```

The app opens at http://localhost:8501.

## Mock mode

`USE_MOCKS=true` (default in `.env.example`) runs the app with fake vision, recipe and
chat services, so Ollama and the other modules are not needed. See `docs/integration.md`.

## Real services

Set `USE_MOCKS=false` to use Rag_llm (`../rag_llm`) for recipes and chat. Start it first
(see its README: Ollama with `qwen2:1.5b` or `phi3`, API on port 8080), then point
`RECIPE_API_URL` to it (default `http://127.0.0.1:8080`; only localhost URLs are accepted,
the app never calls a remote service). A call times out after 180 s; if Rag_llm is down,
slow or returns an invalid answer, the app shows a short message instead of a traceback.
The vision service stays mocked until vision_engine is available.

## Photo upload

JPG, PNG or WebP up to 10 MB. The image is validated by content, resized (max 1024 px),
re-encoded as JPEG without metadata, and kept in memory only (nothing is written to disk).

## Image analysis

The "Analyze image" button runs the vision service in the background (cancellable,
`VISION_TIMEOUT_S` timeout) and lists the detected ingredients with cooking state and
estimated weight. The list is an editable table (rename, change a weight, add or remove a
row): the nutrition is recomputed after every edit. A nutrition summary shows calories and macros per portion and for the whole dish (the
portion selector only changes the division), with the contribution of each ingredient.
Failures (Ollama down, model missing, timeout) show what to do next.

## Nutrition dashboard

The "Recipe & Dashboard" tab shows the macros of the current analysis, per portion or for
the whole dish: metric cards, a donut of proteins / carbs / fats (grams) and a bar chart of
each ingredient's contribution. It follows every edit of the ingredient list.

Above the charts, "Generate recipe" asks the recipe service for a recipe built from the
detected ingredients and shows its title, ingredients (with the weights from the analysis)
and numbered steps, revealed progressively. "Regenerate recipe" asks again. The recipe is
kept in the session and dropped when the image changes.

## Environmental impact (CodeCarbon)

Rag_llm measures every LLM call with [CodeCarbon](https://codecarbon.io) (energy used by
CPU/GPU/RAM times the carbon intensity of the local grid) and returns the estimate as
`emissions_kgco2eq`. The app shows it in grams of CO2 equivalent:

- under the generated recipe ("Generation footprint") and under each chat answer;
- as a running total for the session in the sidebar ("Environmental impact").

The detailed log of every measured call (duration, energy in kWh, emissions, hardware,
country) is written by Rag_llm to `emissions.csv` in the directory it is started from
(e.g. `../rag_llm/emissions.csv`). Open it with any spreadsheet and sum `emissions` and
`energy_consumed` per `project_name` to compare recipe generation (`recipe_generation`)
and chat (`rag_chat`). Mock mode shows fixed sample values.

Not measured yet: the image analysis (vision_engine does not report emissions), the
scraping and embedding of D1 (a one-off offline step, outside the app) and the app
itself (Streamlit, negligible next to the models).

## Layout

- `app.py` entry point; `config.py` settings from `.env`
- `ui/` sidebar + the 3 areas (Upload & Analysis, Recipe & Dashboard, Chat)
- `contracts/` shared schemas; `services/` service interfaces, mocks and factory
- `components/` reusable widgets (image upload, macros charts); `utils/` helpers (image processing, streaming)
- `assets/` static files
