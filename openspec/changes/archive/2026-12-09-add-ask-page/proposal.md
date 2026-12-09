## Why

Some people know what they want but not how to express it as filters: "muesli with low added sugars, high protein and clean ingredients". After `improve-browsing`, the app has every filter that sentence needs (a shelf, nutrient thresholds, quick exclusions, "Fewer additives"), but the user has to find and set each one. An "Ask" page that turns a sentence into those filters makes the catalog usable for them.

The model only interprets the request. Products are still found and ranked by the existing filters and recommendation engine, so results keep reasons the user can check against the label, and a misunderstanding shows up as an editable filter rather than a made-up product. The model is a free local Ollama model (about 8B parameters) while the project is experimental.

This change depends on `improve-browsing`, which must be applied and archived first.

## What Changes

- **Ask page.** A new Ask page (`#/ask`) replaces the "coming soon" placeholder:
  - The user writes a request in plain language (up to 500 characters).
  - The app shows "Here's what I understood" as editable filter chips, plus anything it couldn't use.
  - The app lists matching products in recommended order, with reasons.
  - "Open in Browse" carries the filters to the browse page.
- **Interpretation API.** `POST /api/v1/ask` sends the request to a local language model:
  - The model is constrained to a fixed output schema (shelf, ingredients to include, avoid, prefer or limit, nutrient thresholds, diet, "Fewer additives").
  - Ingredient names are resolved through the vocabulary, and unknown ones are reported, never guessed.
  - The response gives the interpretation and the first page of results.
- **One-off preferences.** The interpretation acts as a temporary set of preferences for this request only. It is never saved. When the user has a saved profile, its diet and avoided ingredients still apply as hard rules.
- **Graceful degradation.** When the model isn't running, the Ask page says AI search is off and points to Browse. Nothing else depends on the model.
- **Optional local model service.** The compose stack gains an optional Ollama service (with GPU), enabled on demand. Its settings are the model name, the URL and on/off.
- **Model quality.** An evaluation set of about 40 example requests (including Indian product names and Hinglish) measures interpretation accuracy, and the default model is chosen by score.
- **Privacy.** Request text is neither stored nor logged.

## Capabilities

### New Capabilities
- `ask`: turning a plain-language request into filters with a local model, showing the interpretation, the results, the "Open in Browse" hand-off, privacy, and behaviour when the model is unavailable.

### Modified Capabilities
- `recommendations`: recommendations can be computed from one-off preferences in a request, merged with the saved profile's hard rules, without saving anything.
- `dev-environment`: an optional local AI service in the compose stack, configured through environment variables.

## Impact

- **Backend:**
  - New `backend/app/ask/` (schema, prompt, model client, name resolution, evaluation script).
  - New endpoint in `app/api/`.
  - `app/recommend/` accepts a transient profile.
  - New settings `ASK_ENABLED`, `OLLAMA_URL` and `ASK_MODEL`.
  - The model is called over HTTP with the existing `httpx`; no new dependencies.
- **Web:** `src/ui/AskView.tsx`, `src/sources/apiSource.ts` (`ask()`), result-card reuse from `ResultsView.tsx`, and URL hand-off to Browse.
- **Infrastructure:**
  - `compose.yaml` gains an `ollama` service under an `ai` profile, with the NVIDIA GPU and a `ollama` volume for models.
  - About 5 GB of disk per 8B model.
  - The NVIDIA Container Toolkit is required for GPU use; without it Ollama falls back to the CPU, which is slower.
- **Tests:** model calls are stubbed in unit tests. The evaluation script runs only against a real model, on demand.
