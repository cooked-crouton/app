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

## Deployment with the real services

Everything runs on your machine. Internet is only needed **once**, to download the Docker
images and model weights and to scrape the recipes; after that the app works offline.

### Prerequisites

- Python 3 (see [Run](#run)) and the app installed as above.
- Docker with Docker Compose (Docker Desktop on Windows / macOS).
- The sibling repositories next to this one:

```
cooked-crouton/
├── app/            # this repo (D4)
├── rag_llm/        # D3: FastAPI + ChromaDB + Ollama (recipes and chat)
├── scraper/        # D1: recipe scraping + embeddings
└── vision_engine/  # D2: image analysis + nutrition (imported by the app)
```

### What gets downloaded (once)

| What | Size (approx.) | Downloaded by |
|---|---|---|
| Docker images `ollama/ollama`, `chromadb/chroma`, `python:3.11-slim` | ~3 GB | `docker compose up --build` |
| LLM `qwen2:1.5b` (recipes and chat) | ~1 GB | `ollama pull` (step 2) |
| Vision model `qwen2.5vl:7b` (image analysis) | ~6 GB | `ollama pull` (step 2) |
| Embedding model `all-minilm` (chat queries) | ~50 MB | `ollama pull` (step 2) |
| `paraphrase-multilingual-MiniLM-L12-v2` (recipe embeddings) | ~0.5 GB | scraper, first run (step 3) |

Ollama weights are kept in the `ollama_data` Docker volume and the recipes in
`chroma_data`, so steps 2 and 3 are not repeated on the next start.

### Start order

**1. Start the Rag_llm stack** (ChromaDB on port 8000, Ollama on 11434, API on 8080):

```
cd ../rag_llm
docker compose up -d --build
```

This stack ships its own Ollama. Stop any Ollama already running on the host (port 11434)
or the container will not start.

**2. Pull the models** into that Ollama:

```
docker exec -it recipe_ollama ollama pull qwen2:1.5b
docker exec -it recipe_ollama ollama pull all-minilm
docker exec -it recipe_ollama ollama pull qwen2.5vl:7b
docker exec -it recipe_ollama ollama list
```

Rag_llm uses `qwen2:1.5b` for both generation and chat (set in its code), and `all-minilm`
to embed chat questions. vision_engine uses `qwen2.5vl:7b` (`OLLAMA_VISION_MODEL`) through
the same Ollama (`OLLAMA_HOST` / `OLLAMA_PORT`, port 11434 by default).

**3. Fill the recipe store** (needed for sourced chat answers). The scraper prints the
recipes as JSON objects with their embeddings; `jq -s .` turns them into the list that
`POST /api/v1/ingest` expects:

```
cd ../scraper
python3 -m venv .venv && source .venv/bin/activate   # Windows: see Run above
pip install -e .
python3 -m cc_scraper > recipes.json
jq -s . recipes.json | curl -X POST http://localhost:8080/api/v1/ingest \
     -H "Content-Type: application/json" --data-binary @-
```

`jq` is a small JSON tool (`winget install jqlang.jq`, `brew install jq` or your Linux
package manager). On Windows, run these lines in Git Bash or WSL (PowerShell's `curl` is a
different command). Keep `recipes.json` to re-ingest without scraping again.

**4. Install vision_engine and its nutrition table.** The app imports vision_engine as a
Python module (it needs Python >= 3.14, like the app). With the app's virtual environment
active:

```
pip install -e ../vision_engine
```

vision_engine computes the macros from a **local** CSV (values per 100 g, `;` separated,
English food names; aliases separated by `|`):

```
food_name;aliases;kcal_per_100g;protein_g_per_100g;carbohydrate_g_per_100g;fat_g_per_100g
tomato;tomatoes;18;0.88;3.89;0.2
```

Put it at `data/nutrition.csv` (not committed) or point `NUTRITION_CSV` to it. For a quick
test, `../vision_engine/tests/fixtures/nutrition_smoke.csv` works but only knows tomatoes.
A food missing from the CSV makes the analysis fail with a message naming it.

**5. Start the app** against the real services. In `.env`:

```
USE_MOCKS=false
RECIPE_API_URL=http://127.0.0.1:8080
NUTRITION_CSV=data/nutrition.csv
```

then `streamlit run app.py`. `RECIPE_API_URL` must be a localhost URL (checked at start-up):
the app never calls a remote service.

### Check that it works

- `http://localhost:8080/` answers `{"status": "online", ...}` and
  `http://localhost:8080/docs` shows the Rag_llm API.
- `docker logs recipe_rag_api` shows "Connexion réussie" for Ollama and ChromaDB.
- In the app sidebar, "Services: real". Analyze a photo (the first analysis loads the
  vision model and can take a few minutes; later ones are faster). Generate a recipe, then ask a question in the Chat
  tab: the answer has a "Sources" expander and an emissions caption.

### Troubleshooting

| Symptom in the app | Cause and fix |
|---|---|
| "The recipe service is not reachable" | Rag_llm is not running: step 1, `docker compose ps` in `../rag_llm`. |
| "The recipe service failed: ..." mentioning a model not found | Model not pulled: step 2. |
| "The recipe service took too long to answer" | First call loads the model (can take a minute on CPU); retry. Calls time out after 180 s. |
| "returned an invalid answer" on a recipe | The small LLM did not produce valid JSON; click "Regenerate recipe". |
| Chat: "No sourced answer could be obtained. ... invalid answer" | Rag_llm found no source, the recipe store is probably empty: step 3. |
| "Cannot reach Ollama at ..." on an analysis | Ollama is not running, or `OLLAMA_HOST` / `OLLAMA_PORT` are wrong: step 1. |
| "The vision model 'qwen2.5vl:7b' is not installed" | Step 2. |
| "Nutrition CSV not found" | `NUTRITION_CSV` points to a missing file: step 4. |
| "No nutrition data for '...'" | That food is not in the nutrition CSV: add it (or an alias). |
| "No answer after 300 s" | CPU-only machines can be slower: raise `VISION_TIMEOUT_S`. |
| "The analysis failed unexpectedly" | Any other error, e.g. `ModuleNotFoundError: vision_engine` in the terminal: step 4. |

### Known limitations (to verify)

- **Nutrition data**: vision_engine ships only a one-line demo CSV. A complete local table
  (e.g. an English export of Ciqual) still has to be provided; it is not committed.
- **Vision on a real photo**: the integration is tested with a fake analyzer and the real
  vision_engine text path, not yet end to end with Ollama and `qwen2.5vl:7b`.
- **Embeddings**: recipes are embedded with `paraphrase-multilingual-MiniLM-L12-v2`
  (scraper) but questions with `all-minilm` (Rag_llm). Both give 384-dim vectors, so it
  runs, but retrieval quality suffers until both sides use the same model.
- **Language**: Rag_llm prompts are French, so recipes and answers may come out in French.

## Photo upload

JPG, PNG or WebP up to 10 MB. The image is validated by content, resized (max 1024 px),
re-encoded as JPEG without metadata, and kept in memory only (nothing is written to disk).

## Image analysis

The "Analyze image" button runs the vision service in the background (cancellable,
`VISION_TIMEOUT_S` timeout) and lists the detected ingredients with cooking state and
estimated weight. The list is an editable table (rename, change a weight, add or remove a
row; a weight is required): the nutrition is recomputed after every edit. A nutrition summary shows calories and macros per portion and for the whole dish (the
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

## Dietary preferences

The sidebar "Preferences" section takes allergies (sent as "no gluten", "no nuts"...), a
diet (vegetarian, vegan, low-carb, halal) and free-text constraints separated by commas
(at most 20 in all). They are sent as `dietary_constraints` with the next recipe
generation and added to the context of every chat question. Changing them does not
regenerate the recipe already displayed: click "Regenerate recipe".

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
