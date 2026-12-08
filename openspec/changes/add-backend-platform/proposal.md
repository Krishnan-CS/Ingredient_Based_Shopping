## Why

The app is a static page that bundles 35 products and filters them in the browser. The next two goals don't fit that: about 26,600 Indian products from Open Food Facts are too many to ship to a phone, and recommendations need each user's preferences stored somewhere. This change builds the foundation both goals need: a reproducible Python environment, a containerised stack, a database, and a clear plan for how data is stored. It ships with the current 35 products, so the platform can be proven before the data grows.

## What Changes

- Add a Python backend (FastAPI) that serves the catalog, the ingredient vocabulary, and server-side include/exclude filtering. Filtering behaves exactly as it does today.
- Add PostgreSQL as the system of record for products, ingredient vocabulary, and preference profiles, with schema migrations.
- Define three storage layers: raw source snapshots (immutable files), normalised serving tables (Postgres), and user data (Postgres, kept separate from catalog data).
- Add a conda environment (`environment.yml`) as the single definition of the Python toolchain. The same file builds the backend Docker image.
- Add Docker Compose so one command starts the database, the API, and the web app, runs migrations, and loads the sample catalog.
- Add anonymous preference profiles. A browser gets a profile ID and a secret token without signing up. The profile stores explicit preferences: diet, allergens and ingredients to avoid, ingredients to prefer, and nutrition goals. Users can read, update and delete their profile. This change adds the storage and the API only. The profile screen and recommendations come in the next change.
- Port the ingredient domain core (normalisation, vocabulary lookup, composition) to Python, with shared test cases that keep the TypeScript and Python versions in agreement.
- **BREAKING**: the web app loads products from the API instead of the bundled JSON, so it can no longer be deployed as static files alone. The bundled source stays for tests.

## Capabilities

### New Capabilities
- `catalog-api`: HTTP API for products, product detail, vocabulary, ingredient-term counts and filtered search, including paging and error responses.
- `preference-profiles`: anonymous profiles holding explicit user preferences, with create, read, update and delete, token-based access, and validation against the vocabulary.
- `dev-environment`: conda environment, Docker Compose stack, migrations, seeding, and the commands a developer uses to run and test everything.

### Modified Capabilities
- `product-catalog`: the catalog is stored in and served from the database instead of being bundled in the app. The sample catalog is loaded into the database by a seed step. The source boundary now covers both the bundled source and the API.
- `product-browsing`: the interface needs loading and "service unavailable" states, because products now arrive over the network.

## Impact

- **New code:** `backend/` (FastAPI app, domain port, SQLAlchemy models, Alembic migrations, seed command, pytest suite), `environment.yml`, `docker/` (Dockerfiles), `compose.yaml`, `.env.example`.
- **Changed code:** `src/sources/` gains an API source. The UI reads filtered results and term counts from the API instead of filtering locally. The Vite dev server proxies `/api` to the backend.
- **Dependencies:** Python 3.13, FastAPI, Uvicorn, SQLAlchemy 2, psycopg 3, Alembic, Pydantic 2, pytest, Ruff (all via conda-forge); PostgreSQL 18 container image.
- **Deployment:** hosting now needs a container host and a Postgres database instead of a static host. This settles the open "hosting target" question in a different way than before.
- **Privacy:** preference profiles can reveal health information (allergies, diet). They are anonymous, deletable, and kept separate from catalog tables.
