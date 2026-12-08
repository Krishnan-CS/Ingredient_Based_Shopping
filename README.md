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
2. runs the one-off `migrate` service, which applies the database migrations and loads the sample catalog (35 products),
3. starts the API on http://localhost:8000 (interactive docs at http://localhost:8000/api/v1/docs),
4. starts the Vite dev server, which forwards `/api` to the API.

Restarting is safe. Reloading the catalog is idempotent and never touches preference profiles. To start from an empty database, run `docker compose down -v`. That deletes the volumes, including every profile.

If ports 5173, 8000 or 5432 are taken, change `WEB_PORT`, `API_PORT` or `POSTGRES_PORT` in `.env`.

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
| `WEB_PORT`, `API_PORT` | compose | Host ports |
| `HOST_UID`, `HOST_GID` | compose | Run backend containers as you, so files they write stay yours |

## How data is stored

| Layer | Where | What |
|---|---|---|
| Raw snapshots | `data/raw/<source>/<fetch-date>/` | Source responses exactly as received, never edited. The 35 sample products' Open Food Facts records are committed. Bulk exports (`*.parquet`, `*.jsonl`, `*.gz`) are git-ignored. |
| Curation | `src/data/` (git) | The ingredient vocabulary and the curated sample catalog: the human-edited layer. See `src/data/README.md`. |
| Serving | PostgreSQL schema `catalog` | Products, vocabulary, offers and term counts. Rebuilt by the loader in one transaction; read-only to the API. |
| User data | PostgreSQL schema `userdata` | Anonymous preference profiles. Never touched by the loader. |

The catalog can always be rebuilt offline from the snapshots and curation files.

## Preference profiles

Profiles are anonymous: `POST /api/v1/profiles` returns an id and a secret token (shown once). The server stores only a hash of the token. Profiles store only what the user enters: diet, ingredients to avoid, limit and prefer, and nutrition goals. Browsing is never recorded. `DELETE /api/v1/profiles/me` removes a profile completely.

## Data licence

Product data comes from [Open Food Facts](https://world.openfoodfacts.org) contributors, under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). See `src/data/README.md`.
