## 1. Environment and repository layout

- [x] 1.1 Add `environment.yml` (conda-forge; Python 3.13, FastAPI, Uvicorn, Pydantic 2, SQLAlchemy 2, psycopg 3, Alembic, pytest, Ruff, Pyright, DuckDB, conda-lock, nodejs LTS); verify `conda env create -f environment.yml` succeeds and `python -c "import fastapi, sqlalchemy, psycopg, alembic"` runs in `ibs`
- [x] 1.2 Generate `conda-lock.yml` for linux-64 and osx-arm64 and document regeneration in README; verify `conda-lock install -n ibs-lock conda-lock.yml` creates an environment that runs the same import check
- [x] 1.3 Create `backend/` package (`pyproject.toml` with tool config and no dependencies, `app/__init__.py`, `app/settings.py` reading env vars) and install with `pip install -e backend --no-deps`; verify `python -c "import app"` works
- [x] 1.4 Add `.env.example` (POSTGRES_*, DATABASE_URL, DATABASE_URL_TEST, API_LOG_LEVEL, UID, GID) and git-ignore `.env` and `data/raw/**` except the committed sample snapshots; verify `git status` shows no secrets or large files

## 2. Shared domain rules

- [x] 2.1 Extract `shared/test-vectors/` (normalisation, name resolution, composition, filter cases over a fixture catalog) from the existing Vitest cases and make Vitest read them; verify `npm test` still passes
- [x] 2.2 Port `normalize`, vocabulary building and ingredient resolution to `backend/app/domain/`; verify pytest passes every normalisation and resolution vector
- [x] 2.3 Port composition, the filter predicate and catalog validation (duplicate ids, ambiguous synonyms, unresolved text, required nutrients, empty ingredient list); verify pytest passes the composition and filter vectors and a validation test with one broken product per rule

## 3. Database schema

- [x] 3.1 Set up Alembic and SQLAlchemy models for schema `catalog` (term, term_synonym, group_member, product with nutrient columns, ingredients JSONB and composition text[] + GIN index, offer, term_count, catalog_load); verify `alembic upgrade head` on an empty database creates them and a second run is a no-op
- [x] 3.2 Add schema `userdata` (profile, profile_preference, profile_term with the (profile_id, term_id) primary key and list check, cascading deletes) in a second migration; verify with a pytest that inserting a term into two lists for one profile fails
- [x] 3.3 Create roles `ibs_api` (SELECT on catalog, read/write on userdata) and `ibs_loader` (owner of catalog) in a migration; verify with a pytest that an `INSERT` into `catalog.product` as `ibs_api` is refused

## 4. Raw snapshots and catalog loading

- [x] 4.1 Change `scripts/import-off.ts` to save each OFF response under `data/raw/openfoodfacts/<date>/<barcode>.json` before mapping, and commit snapshots for the 35 sample products; verify re-running for one barcode writes its snapshot and `products.json` is unchanged
- [x] 4.2 Implement `python -m app.ingest.load --source sample` (validate first, then one transaction: replace vocabulary, upsert/delete products, recompute composition and term_count, write catalog_load); verify pytest shows running it twice gives 35 products, and a duplicated product id makes it exit non-zero with the catalog unchanged
- [x] 4.3 Verify with a pytest that loading the catalog leaves an existing profile's rows unchanged, and that a vocabulary synonym added before a reload changes the affected product's composition

## 5. Catalog API

- [x] 5.1 Create the FastAPI app with RFC 9457 problem-detail handlers (validation errors name the parameter; the catch-all returns a generic 500 and logs details) and `GET /api/v1/health` with a database check; verify pytest covers a bad `limit`, a forced internal error with no stack trace in the body, and health reporting the database as down
- [x] 5.2 Implement `GET /api/v1/products` (in/ex ids, ignored_terms, limit default 50 max 100, offset, total, next_offset, order name+id) using the composition array operators; verify pytest covers exclude, include+exclude, unknown term, the last page and an oversized limit
- [x] 5.3 Implement `GET /api/v1/products/{id}` (full record, nulls kept for unknown nutrients) and a problem-detail 404; verify with pytest
- [x] 5.4 Implement `GET /api/v1/vocabulary` with term counts and an ETag set to the latest catalog_load id; verify pytest checks "maida" → refined wheat flour, Added sugars members, the palm-oil count, and a 304 on matching If-None-Match
- [x] 5.5 Confirm there are no write routes for catalog data; verify a pytest sending POST/PUT/DELETE to the product routes gets 404 or 405
- [x] 5.6 Add the parity test: load the sample, run a fixed set of include/exclude lists through the API and through the shared filter vectors' engine, and verify both give identical id sets

## 6. Preference profiles API

- [x] 6.1 Implement `POST /api/v1/profiles` (uuid + 32-byte secret token, SHA-256 hash stored, empty preferences returned); verify pytest checks the token is returned once and not stored in plain form
- [x] 6.2 Implement bearer-token auth for `/profiles/me` with constant-time comparison and the same 401 for a missing profile and a wrong secret; verify with pytest
- [x] 6.3 Implement `GET` and `PUT /profiles/me` (diet enum, avoid/limit/prefer term ids, nutrition goals; whole replacement in one transaction; updated_at set); verify pytest covers a valid save, an unknown term, a term in two lists, an unknown diet, and unchanged data after each rejected update
- [x] 6.4 Implement `DELETE /profiles/me`; verify pytest checks that afterwards the token gets 401 and no rows remain for the profile
- [x] 6.5 Verify with a pytest that search and detail requests sent with a profile token leave its rows and updated_at unchanged, and that no preference values appear in captured logs

## 7. Containers

- [x] 7.1 Write `docker/backend.Dockerfile` (micromamba base, install from conda-lock.yml, `dev` and non-root `prod` targets); verify `docker build --target prod` succeeds and the image runs `python -c "import app"`
- [x] 7.2 Write `docker/web.Dockerfile` (`dev` target running Vite; `prod` target building the SPA into nginx that proxies `/api` and sends a Content-Security-Policy); verify `docker build --target prod` succeeds
- [x] 7.3 Write `compose.yaml` (db with healthcheck and volume, one-shot migrate that upgrades and seeds, api after migrate succeeds, web with the /api proxy, host UID/GID); verify on a clean checkout that `docker compose up` shows the 35 products at http://localhost:5173
- [x] 7.4 Verify that after `docker compose down` and `up` again, a profile created earlier still reads back and the catalog still has 35 products

## 8. Frontend on the API

- [x] 8.1 Add `npm run api:types` (openapi-typescript against the running API) and commit the generated types; verify a Vitest test fails when the committed file differs from a fresh generation
- [x] 8.2 Add `src/sources/apiSource.ts` and the `/api` proxy in `vite.config.ts`; switch vocabulary loading and suggestions to the API's vocabulary and counts; verify the existing suggestion tests pass against a mocked API
- [x] 8.3 Add `useProducts(filters)` with abort-on-change, loading/error/retry states, and switch the results and detail views to the API; verify new App tests cover loading, a service-down message with retry that keeps chips, recovery, and out-of-order responses
- [x] 8.4 Keep `sampleSource` and the in-browser engine for tests; verify `npm test`, `npm run lint` and `npm run typecheck` pass

## 9. Tooling and docs

- [x] 9.1 Add `npm run check:backend` (ruff check, ruff format --check, pyright, pytest against `ibs_test`); verify it passes from the `ibs` env with `docker compose up db` running
- [x] 9.2 Update README (setup with conda and with Docker, the start command, env vars, the storage layers, regenerating the lock file and API types) and `src/data/README.md` (snapshots, loading into Postgres); verify by following the README on a clean clone
- [x] 9.3 End-to-end check in the browser on the compose stack: exclude palm oil, include millets, open a detail, go back, stop the api container to see the unavailable state, and restart it and retry
