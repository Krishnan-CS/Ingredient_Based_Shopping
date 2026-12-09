## 0. Prerequisite

- [x] 0.1 Confirm `improve-browsing` is applied and archived. Verify `openspec list` doesn't show it, and `openspec/specs/shelves/spec.md` exists

## 1. Local model service

- [x] 1.1 Add the `ollama` service to `compose.yaml` under the `ai` profile, with the NVIDIA GPU reservation, an `ollama` volume and `extra_hosts` for a host install. Add `ASK_ENABLED`, `OLLAMA_URL` and `ASK_MODEL` to `.env.example` and `app/settings.py`. Verify:
  - `docker compose config` is valid with and without `--profile ai`;
  - `docker compose up` without the profile starts as before.
- [x] 1.2 Start the AI profile and pull `qwen3:8b` and `llama3.1:8b`. Verify `curl $OLLAMA_URL/api/tags` lists both and `nvidia-smi` shows the model on the GPU during a request

## 2. Interpretation

- [x] 2.1 `app/ask/schema.py`: the `Interpretation` model (enums for shelves, nutrient keys, diets and quick exclusions; name lists; `not_understood`), built from the curation files. Verify a test that the JSON schema lists every shelf id and rejects an unknown one
- [x] 2.2 `app/ask/prompt.py`: the system prompt from the curation files, with about 6 worked examples. Verify a snapshot-style test that the prompt contains every shelf and preset and stays under 2,000 tokens (counted with a character heuristic)
- [x] 2.3 `app/ask/ollama.py`: the `Interpreter` protocol and the Ollama client (`format`, `temperature 0`, `think false`, `keep_alive`, 20 s timeout, one retry with the validation error). Verify tests with an `httpx.MockTransport` for:
  - a valid reply;
  - invalid then valid;
  - invalid twice;
  - a timeout;
  - connection refused.
- [x] 2.4 `app/ask/resolve.py`: names → term ids through the vocabulary lookup, unknown names → `not_understood`, and include/avoid conflicts → avoid. Verify tests for "maida", "xanthophyllum" and a conflict

## 3. Results

- [x] 3.1 `RecProfile.merge(saved, one_off)` following the one-off preferences requirement. Verify the tests "One-off only" and "Saved hard rules kept", and that nothing is written to `userdata`
- [x] 3.2 Endpoints `POST /api/v1/ask`, `POST /api/v1/ask/results` and `GET /api/v1/ask/status`; 422 for length, 503 `ask-unavailable`, and the `Cache-Control` private header. Verify API tests with the fake interpreter, including "Same results as Browse" (results equal `GET /products?order=recommended` with the same filters and preferences)
- [x] 3.3 Request privacy: the body is never logged. Verify a test that captures DEBUG logs during `/ask` and finds no request text
- [x] 3.4 Regenerate the API types. Verify the drift tests pass

## 4. Ask page

- [x] 4.1 `apiSource.ask()`, `askResults()` and `askStatus()`, using the existing request helpers and the profile token. Verify `apiSource.test.ts` cases for success, 422 and 503
- [x] 4.2 `AskView.tsx` at `#/ask`, replacing the placeholder:
  - a prompt box with a 500-character counter and example prompts;
  - a loading state;
  - "Here's what I understood" chips by kind, with not-understood text and the saved-preferences note;
  - results reusing the result card, with "Show more".

  Verify tests for submitting, showing the chips, and the results list
- [x] 4.3 Chip removal re-runs `/ask/results` without the model, and "Open in Browse" builds the browse URL (with the note about Prefer and Limit). Verify tests that removing a chip makes no `/ask` call and that the browse URL contains the shelf, exclusions and bounds
- [x] 4.4 Unavailable state from `/ask/status` or a 503: the page says AI search is off and links to Browse. Verify a test
- [x] 4.5 Styles and the mobile layout at 360 px. Verify lint, typecheck and build pass

## 5. Evaluation and docs

- [x] 5.1 `app/ask/eval_set.json` with at least 40 requests and expected interpretations, covering shelves, nutrients, exclusions, diets, Hinglish, vague wording and an unknown ingredient. Verify the file validates against the schema
- [x] 5.2 `python -m app.ask.eval --model <name>`: per-field precision and recall, exact-match, and median and p95 latency. Run it for `qwen3:8b` and `llama3.1:8b`, set the `ASK_MODEL` default to the winner, and record both results in the README
- [x] 5.3 Tune the prompt and examples against the eval: train on 30 requests, report on the other 10, so the examples don't overfit. Verify the held-out score is recorded alongside the full one
- [x] 5.4 README: the Ask page, starting the AI profile, pulling the model, a host Ollama alternative, the GPU toolkit note, and privacy. Run the full checks (`npm run check:backend`, `npx vitest run`, lint, typecheck, build)
- [x] 5.5 Browser end-to-end check:
  - ask "muesli with low added sugars, high protein and clean ingredients";
  - check the chips and the results with reasons;
  - remove one chip;
  - "Open in Browse" reproduces the results;
  - stop the `ollama` service, and the page says AI search is off.
