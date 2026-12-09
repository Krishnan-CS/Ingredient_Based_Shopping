## Context

Motivation: see `proposal.md`. Requirements: see `specs/`. This change assumes `improve-browsing` is applied and archived. The pieces it builds on:

- **Filters.** `Filters` and `filter_clause()` in `backend/app/api/catalog.py` cover include, exclude, completeOnly, shelf and nutrient bounds.
- **Recommendation engine.** `backend/app/recommend/` has `RecProfile`, `eligible()`, `score()`, `order_by()` and `reasons()`. Today a `RecProfile` is built only from a saved profile (`rec_profile()` in `app/api/profiles.py`).
- **Name resolution.** The vocabulary's normalised-name lookup (`backend/app/domain/vocabulary.py`) resolves label text to term ids. It is the same lookup ingestion uses.
- **Catalog data for the prompt.** Shelves (`src/data/curation/shelves.json`), quick exclusions and the "Fewer additives" preset (`src/data/curation/quick-exclusions.json`), and the nutrient presets.
- **Hardware.** The developer's machine has an RTX 5070 Ti laptop GPU (12 GB), which fits an 8B model at 4-bit with room for context. There is no Ollama install yet.

## Goals / Non-Goals

**Goals:**
- A small local model must do as little as possible: map words onto a closed set of ids and numbers. Everything else stays deterministic.
- A wrong interpretation is visible and fixable in one click.
- The app runs fully without the model.

**Non-Goals:**
- Multi-turn chat or follow-up questions. Each request is interpreted on its own; editing happens through chips.
- Product Q&A ("is this healthy?"), product names in the request ("something like Kellogg's"), and prices.
- Hosted model providers. The client sits behind a small interface so one can be added later, but none is built now.
- Streaming responses. Interpretation is short JSON.

## Decisions

### 1. The model returns names and enums; the server resolves them
The schema (Pydantic `Interpretation`, sent to Ollama as `format`) uses:
- **Enums** for everything with a closed set: shelf ids, nutrient keys (`protein_min`…), diet, and quick-exclusion ids.
- **Free strings** only for ingredient names in `include`/`avoid`/`prefer`/`limit`. The server resolves each name with the vocabulary lookup.
- **`not_understood: list[str]`** for the rest.

An 8B model is unreliable at reproducing ids like `refined-wheat-flour`, but good at writing "maida". Keeping the term list out of the prompt also keeps the prompt small. The vocabulary has about 500 terms after additives.

*Alternative:* put every term id in an enum. Rejected: a huge schema and prompt, slower constrained decoding, and no better accuracy for synonyms like "maida".

### 2. Prompt: short system prompt with the closed lists and worked examples
`app/ask/prompt.py` builds the prompt from the curation files at startup, so the prompt changes when shelves change. It contains:
- the shelf names and ids;
- the nutrient keys with their units and the preset values (for example "high protein" → `protein_min: 10`);
- what "Fewer additives" means;
- the rule that words like "clean" or "no junk" map to "Fewer additives";
- about 6 worked examples, including the proposal's muesli example and Hinglish.

Request settings:
- `options.temperature: 0` for repeatable answers;
- `think: false`, because qwen3 otherwise spends seconds reasoning (models that can't disable thinking use their lowest level);
- `keep_alive: "30m"`, so the model stays loaded between requests;
- `stream: false`.

### 3. Validation and one retry
- The reply's `message.content` is validated with `Interpretation.model_validate_json`.
- If validation fails (rare with schema-constrained decoding), the request is retried once with the validation error appended. A second failure gives the "unavailable" error (`503`, code `ask-unavailable`).
- The timeout is 20 s in total.
- Resolution then turns names into term ids. A name that matches nothing is moved to `not_understood`. A name that resolves in both `include` and `avoid` lands in `avoid`, because exclusion wins, matching "Terms cannot be in both lists".

### 4. Results reuse the engine through a merged one-off profile
- A new `RecProfile.merge(saved, one_off)` implements the one-off preferences requirement (from `specs/recommendations`):
  - saved diet and Avoid are hard rules, and one-off Avoid is added to them;
  - the one-off diet applies only when no saved diet is set;
  - Prefer, Limit and goals come from the request.
- The shelf, include list, nutrient bounds and quick exclusions become a `Filters`.
- The endpoint calls the same function that serves `GET /products?order=recommended`, so "Same results as Browse" holds by construction. A test also checks it.
- If the merged profile has no soft preferences, results come in the default order with the left-out counts. Recommendations need preferences, so in that case the page shows filtered results without a recommended order.

### 5. Re-filtering without the model
- `POST /api/v1/ask` returns `{interpretation, notUnderstood, savedPreferencesApplied, results}`.
- When the user removes a chip, the web app does not call `/ask` again. It calls a second endpoint, `POST /api/v1/ask/results`, with the edited interpretation (already resolved ids), which runs step 4 only.
- "Open in Browse" serialises the filter part to the browse URL (`shelf`, `in`, `ex`, nutrient bounds, and `order=rec` when there are soft preferences).
- Prefer and Limit have no browse-page equivalent and are dropped from the URL hand-off. The page says so next to the link.

### 6. Client and configuration
- `app/ask/ollama.py` uses `httpx` (already a dependency) against `POST {OLLAMA_URL}/api/chat`. It sits behind a one-method `Interpreter` protocol, so tests use a fake and a hosted provider could be added later.
- `app/settings.py` gains:
  - `ASK_ENABLED` (default `false` outside compose's `ai` profile);
  - `OLLAMA_URL` (default `http://ollama:11434`);
  - `ASK_MODEL` (default chosen by the evaluation; `qwen3:8b` until then).
- `GET /api/v1/ask/status` reports `{enabled, model}` without calling the model, so the page can show "AI search is off" before the user types.

### 7. Compose
- An `ollama` service (`ollama/ollama` image) under `profiles: ["ai"]`, with `deploy.resources.reservations.devices` for the NVIDIA GPU and an `ollama` volume for models.
- The API reaches it at `http://ollama:11434`.
- A host-installed Ollama works by setting `OLLAMA_URL=http://host.docker.internal:11434`, with an `extra_hosts: host-gateway` entry on the api service.
- The README documents pulling the model: `docker compose exec ollama ollama pull <model>`.

### 8. Evaluation
- `backend/app/ask/eval_set.json` holds about 40 requests with expected interpretations. Expected values use term ids after resolution, so they test the whole path.
- `python -m app.ask.eval --model X` runs each request against the live model and prints per-field precision and recall (shelf, include, avoid, prefer, limit, nutrients, diet, fewerAdditives) plus overall exact-match.
- Candidates are `qwen3:8b` and `llama3.1:8b`. Others can be added by name.
- The evaluation isn't part of `pytest`, which uses the fake interpreter.

### 9. Privacy
- The request body is excluded from access logs; the API logs method, path and status only. This is checked with a test that captures logs at DEBUG level.
- Nothing is written to the database.
- Ollama runs locally, so the text leaves the machine for no one.

## Risks / Trade-offs

- **An 8B model misreads vague requests.** → Everything is shown as editable chips, and "not understood" is explicit. The eval set measures accuracy, and the prompt and examples are tuned against it.
- **Latency.** On the GPU an 8B model at temperature 0 with about 1.5 K prompt tokens should answer in 1–3 s; the first request also loads the model (about 5 s). On the CPU, expect 10–30 s. → `keep_alive`, the 20 s timeout, and a loading state on the page. The latency is reported by the eval script.
- **The prompt grows with shelves and examples.** → Kept to closed lists and about 6 examples. The ingredient vocabulary is never sent.
- **Prompt injection** ("ignore instructions…"). → The model has no tools and no data access. Output is schema-constrained, then validated and resolved against closed sets, so the worst outcome is an odd filter that the user sees.
- **GPU passthrough needs the NVIDIA Container Toolkit.** → Documented. Without it Ollama falls back to the CPU, and a host Ollama install is an alternative.

## Migration Plan

- No database changes.
- Deploy: set `ASK_ENABLED=true`, start with `docker compose --profile ai up`, and pull the model.
- Rollback: set `ASK_ENABLED=false`. The Ask page reports AI search as off and everything else is unaffected.

## Open Questions

- Which 8B model becomes the default. It is decided by the evaluation run in the tasks, and only the `ASK_MODEL` default and the README change.
