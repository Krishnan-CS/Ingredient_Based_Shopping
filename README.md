# Ingredient-Based Shopping

Find packaged foods sold in India by what's in them: include the ingredients you want, exclude the ones you don't.

The stack has three parts:

- **Web app:** Vite + React + TypeScript in `src/`.
- **API:** FastAPI in `backend/`.
- **Database:** PostgreSQL 18, which holds the catalog and anonymous preference profiles.

## Quick start (Docker)

You only need Docker.

```sh
cp .env.example .env
docker compose up
```

Then open http://localhost:5173. On first start the stack:

1. starts PostgreSQL (data is kept in the `pgdata` volume),
2. runs the one-off `migrate` service, which applies the database migrations and loads the catalog: the 35-product sample by default, or every Open Food Facts product tagged for India with `CATALOG_SOURCE=off-india` in `.env` (see [Full India catalog](#full-india-catalog)),
3. starts the API on http://localhost:8000 (interactive docs at http://localhost:8000/api/v1/docs),
4. starts the Vite dev server, which forwards `/api` to the API.

Restarting is safe. Reloading the catalog is idempotent and never touches preference profiles. To start from an empty database, run `docker compose down -v`. That deletes the volumes, including every profile.

If ports 5173, 8000 or 5432 are taken, change `WEB_PORT`, `API_PORT` or `POSTGRES_PORT` in `.env`.

## Full India catalog

The full catalog is about 22,500 products tagged for India on [Open Food Facts](https://world.openfoodfacts.org), loaded from a dated snapshot in `data/raw/openfoodfacts/<export-date>/`. Snapshots are committed, so loading needs no network:

```sh
# in .env
CATALOG_SOURCE=off-india
# then
docker compose up        # or, while the stack runs: docker compose run --rm migrate
```

Making a new snapshot downloads OFF's 7.8 GB export once, into the `offdata` volume:

```sh
docker compose run --rm migrate python -m app.ingest.off_export download
docker compose run --rm migrate python -m app.ingest.off_export extract
```

About two thirds of India products have no ingredient list on Open Food Facts, and some list ingredients the vocabulary doesn't recognise. Every product therefore has a label status, "complete", "partial" or "missing", and the app says which. `src/data/README.md` covers snapshots, curation, coverage figures and the spot-check.

## Browsing

The browse page (`#/`) starts from the whole catalog:
- **Shelves:** "Shop by shelf" lists shelves such as Breakfast cereals, Muesli and granola, Protein bars and
  Namkeen, with how many products have fully recognised labels. Choosing one searches within it; its chip
  removes it and keeps the other filters. Shelves come from OFF categories and product names
  (`src/data/curation/shelves.json`).
- **Commonly avoided:** one-tap exclusions for palm oil, added sugars, refined flour, hydrogenated fats,
  artificial colours, artificial sweeteners, flavour enhancers and preservatives, each with its reason. "Fewer
  additives" excludes the last four together; other additives, such as emulsifiers, stay allowed.
- **Nutrition:** thresholds per 100 g (100 ml for drinks): protein and fibre minimums; sugar, added sugars,
  sodium and saturated fat maximums. A product whose label doesn't state a filtered nutrient doesn't pass, and
  the results say how many were left out for that reason.
- **Diet marks:** product pages show the FSSAI green or brown dot ("Vegetarian mark on pack"). The green dot
  settles additives of uncertain origin (E471, E631) for vegetarians; it never outweighs an animal ingredient
  on the label.

Every filter is in the URL, with the API's parameter names (`#/?shelf=muesli-granola&protein_min=10`).

## Recommendations

With preferences saved (`#/preferences`), results can be shown in "Recommended for you" order, and product pages show "Better choices". Hard rules decide which products can be recommended:
- complete label;
- "yes" for the chosen diet;
- nothing to avoid in the ingredients, unrecognised text, declared allergens or "may contain".

Eligible products are then scored on preferred and limited ingredients and nutrition goals, and every result comes with the reasons for its place. Weights are in `backend/app/recommend/weights.py`. Products that break a hard rule are counted as "left out", never silently dropped.

Measured on the compose stack with the full catalog (200 mixed requests, one at a time):

| Requests | Median | p95 |
|---|---:|---:|
| Search (80) | 11.4 ms | 19.6 ms |
| Recommended order (70) | 17.6 ms | 39.0 ms |
| Better choices (50) | 18.2 ms | 26.0 ms |
| All (200) | 16.5 ms | 34.6 ms |

With shelves, nutrient thresholds and additives (200 mixed requests, one at a time):

| Requests | Median | p95 |
|---|---:|---:|
| Search, ingredient filters only (40) | 13.4 ms | 17.0 ms |
| Search with shelf and nutrient thresholds (70) | 7.4 ms | 11.8 ms |
| Recommended order with shelf and nutrient thresholds (60) | 10.1 ms | 15.7 ms |
| Shelves (30) | 1.2 ms | 1.8 ms |
| All (200) | 9.0 ms | 16.1 ms |

## Ask (AI search)

The Ask page (`#/ask`) turns a request such as "muesli with low added sugars, high protein and clean ingredients"
into the browse page's filters. A local language model only interprets the request: it picks a shelf, ingredients
to include, avoid, prefer or limit, nutrient thresholds, a diet and "Fewer additives", all from closed lists.
Ingredient names are resolved through the vocabulary, and a name it doesn't know is shown as "not understood",
never guessed. Products, their order and their reasons come from the catalog filters and the recommendation
engine, exactly as on the browse page. The interpretation is shown as chips; removing one re-runs the search
without the model, and "Open in Browse" carries the filters over. Your saved diet and avoided ingredients still
apply. Prefer, Limit and a diet from the request have no browse filter, so they stay on the Ask page.

AI search is off unless you start the model service, and nothing else depends on it:

```sh
# in .env
ASK_ENABLED=true
# then
docker compose --profile ai up -d
docker compose exec ollama ollama pull qwen3:8b     # once, about 5 GB in the ollama volume
```

- **GPU:** the `ollama` service reserves the NVIDIA GPU, which needs the
  [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
  An 8B model at 4-bit uses about 5.5 GB of GPU memory. Without the toolkit, remove the `deploy` block from the
  `ollama` service to run on the CPU, which is much slower (10–30 s a request).
- **Ollama on the host instead:** install Ollama, run `ollama pull qwen3:8b`, set
  `OLLAMA_URL=http://host.docker.internal:11434` in `.env` and start the stack without `--profile ai`.
- **Privacy:** the request goes to the model service and nowhere else. It is not saved and not logged (the API
  logs method, path and status only), and the interpretation is never saved to your profile.

### Choosing the model

`python -m app.ask.eval --model <name> [--model <other>]` (in `backend/`, with `--url http://localhost:11434` from
the host) scores a model against `backend/app/ask/eval_set.json`: 42 requests with their expected filters,
including Indian product names, Hinglish, vague wording and unknown ingredients. The prompt was tuned on the 32
"train" requests only; the 10 "held-out" requests measure it. Results on an RTX 5070 Ti laptop GPU (precision /
recall per field; exact match means every field right):

| Field | qwen3:8b | held-out | llama3.1:8b | held-out |
|---|---|---|---|---|
| Shelf | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 0.93 | 1.00 / 0.90 |
| Include | 1.00 / 0.88 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| Avoid | 1.00 / 1.00 | 1.00 / 1.00 | 0.96 / 1.00 | 0.83 / 1.00 |
| Prefer | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| Limit | 0.67 / 1.00 | 1.00 / 1.00 | 0.25 / 0.50 | 0.00 / 0.00 |
| Nutrients | 1.00 / 1.00 | 1.00 / 1.00 | 0.68 / 0.93 | 1.00 / 1.00 |
| Diet | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| Fewer additives | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| Not understood (recall) | 0.83 | 1.00 | 0.67 | 1.00 |
| **Exact match** | **0.95** | **1.00** | 0.81 | 0.70 |
| Latency, median / p95 | 2.2 s / 2.7 s | | 2.1 s / 2.7 s | |

Before tuning, qwen3:8b scored 0.71 exact match overall and 0.50 held-out. `qwen3:8b` is the default
(`ASK_MODEL`). To try another model, pull it and run the evaluation with its name.

## Local development without containers (conda)

`environment.yml` is the only place backend and dev-tool dependencies are declared. It also provides Node.

```sh
conda env create -f environment.yml     # once
conda activate ibs
pip install -e backend --no-deps        # the backend package itself; dependencies come from conda
npm install                             # web app (also installs tools/openapi)
cp .env.example .env

docker compose up -d db                 # just the database
set -a; . ./.env; set +a                # load settings into this shell
(cd backend && alembic upgrade head && python -m app.ingest.load --source sample)
(cd backend && uvicorn app.main:app --reload)   # API on :8000
npm run dev                             # web app on :5173, /api proxied to :8000
```

### Updating the conda environment

`conda-lock.yml` pins exact builds for linux-64 and osx-arm64, and the backend Docker image installs from it. After changing `environment.yml`, regenerate the lock file and update your env:

```sh
conda-lock -f environment.yml -p linux-64 -p osx-arm64
conda env update -f environment.yml --prune
```

## Checks

| What | Command |
|---|---|
| Web tests | `npm test` |
| Web lint and types | `npm run lint`, `npm run typecheck` |
| Backend (Ruff, format, Pyright, pytest) | `npm run check:backend` (in the `ibs` env, with `docker compose up -d db` running) |

Backend tests use a separate `ibs_test` database (`DATABASE_URL_TEST`). The tests create it if it's missing and empty it before each test, so it never shares data with your dev database.

Rules that exist in both TypeScript and Python (normalisation, ingredient lookup, composition, filtering, validation) are checked by the cases in `shared/test-vectors/`, which both test suites read.

## API types

The web app's API types (`src/api/schema.ts`) are generated from the backend's OpenAPI document. After changing an API model, run this in the `ibs` env:

```sh
npm run api:types
```

The command writes `src/api/openapi.json` and `src/api/schema.ts`; commit both. Tests on both sides fail if either is out of date. The generator, openapi-typescript, needs TypeScript 5, so it has its own install in `tools/openapi/`, separate from the app's TypeScript 7.

## Configuration

All settings come from environment variables; `.env.example` lists them with safe local defaults.

| Variable | Used by | Meaning |
|---|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT` | db | Local database superuser and port |
| `LOADER_DATABASE_URL` | migrations, catalog loading | Connects as the catalog owner |
| `DATABASE_URL` | API | Connects as `ibs_api`: read-only on the catalog, read/write on profiles |
| `API_DB_PASSWORD` | migrations | Password set for the `ibs_api` role |
| `DATABASE_URL_TEST` | backend tests | Test database, wiped by the tests |
| `API_LOG_LEVEL` | API | Log level |
| `CATALOG_SOURCE` | compose `migrate` | Catalog loaded on start: `sample` (default) or `off-india` |
| `OFF_EXPORT_DIR` | `off_export` | Where the full OFF export is downloaded (`data/off-export`, or the `offdata` volume in compose) |
| `RAW_DATA_DIR`, `REPORT_DIR` | ingestion | Snapshot and coverage-report folders (default `data/raw/openfoodfacts`, `data/reports`) |
| `WEB_PORT`, `API_PORT` | compose | Host ports |
| `HOST_UID`, `HOST_GID` | compose | Run backend containers as you, so files they write stay yours |
| `ASK_ENABLED` | API | AI search on the Ask page: `false` (default) or `true` |
| `OLLAMA_URL` | API | Model service (`http://ollama:11434` in compose; `http://host.docker.internal:11434` for a host install) |
| `ASK_MODEL` | API | Model used by the Ask page (default `qwen3:8b`, chosen by the evaluation) |
| `OLLAMA_PORT` | compose | Host port of the optional `ollama` service |

## How data is stored

| Layer | Where | What |
|---|---|---|
| Raw snapshots | `data/raw/<source>/<fetch-date>/` | Source data exactly as received, never edited. Committed: the 35 sample products' Open Food Facts records, and each India extract snapshot (`india.parquet`, the OFF ingredient taxonomy and `meta.json`, a few MB). The full export and other bulk files are git-ignored. |
| Curation | `src/data/` (git) | The ingredient vocabulary, the curated sample catalog, and India curation (per-product overrides and the category map): the human-edited layer. See `src/data/README.md`. |
| Serving | PostgreSQL schema `catalog` | Products (with label status, diets and allergens), vocabulary, offers, term counts and recommendation features. Rebuilt by the loader in one transaction; read-only to the API. |
| User data | PostgreSQL schema `userdata` | Anonymous preference profiles. Never touched by the loader. |

The catalog can always be rebuilt offline from the snapshots and curation files.

## Preference profiles

Profiles are anonymous: `POST /api/v1/profiles` returns an id and a secret token (shown once). The server stores only a hash of the token. Profiles store only what the user enters: diet, ingredients to avoid, limit and prefer, and nutrition goals. Browsing is never recorded. `DELETE /api/v1/profiles/me` removes a profile completely.

## Data licence

Product data comes from [Open Food Facts](https://world.openfoodfacts.org) contributors, under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). The snapshots and the loaded catalog are derived databases under the same licence. If the app is offered publicly, the derived database must also be offered under the ODbL. See `src/data/README.md`.
