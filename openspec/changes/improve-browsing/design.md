## Context

The current state: see `proposal.md` (Why). Constraints that shape the approach:

- **Vocabulary.** It is hand-written in `scripts/build-vocabulary.py` (223 ingredients, 17 groups) and generated into `src/data/vocabulary.json`, which both the TypeScript and Python engines read. Ingredients resolve by synonym first, then by Open Food Facts taxonomy id.
- **The OFF taxonomy in the snapshot** (`ingredients-taxonomy.json.gz`) already describes 725 E-number additives, with `vegan`/`vegetarian` (yes/no/maybe) and `additives_classes`. It is wrong in places: E441 (gelatin) is marked vegan, and E500ii (baking soda) is classed as a thickener.
- **Additive entries already carry `en:eNNN` ids.** The top unrecognised entries in the coverage report are additives that OFF has already parsed to those ids (`en:e500ii`, `en:e322`, `en:e471`).
- **Label tags.** The snapshot does not keep OFF's `labels_tags`. The full export in `data/off-export/food.parquet` does: 5,777 India products are tagged `en:green-dot-india`, 6,035 `en:vegetarian` and 104 `en:non-vegetarian`.
- **Diets.** `backend/app/domain/diet.py` decides diets from vocabulary groups. A product is "yes" only with a complete label, and OFF's `ingredients_analysis_tags` act as a cross-check that can only lower a "yes" to "unknown".
- **Search filters.** `filter_clause()` in `backend/app/api/catalog.py` builds the search conditions for search, the recommended order and alternatives. The web app calls the API; the TS engine in `src/domain/match.ts` serves the sample catalog and the shared test vectors.
- **Nutrition columns.** Nutrients are stored per 100 g/ml in fixed units: `protein_g`, `fibre_g`, `total_sugars_g`, `added_sugars_g`, `sodium_mg`, `sat_fat_g`. NULL means unknown.

## Goals / Non-Goals

**Goals:**
- Recognise the additives that actually appear in India products, without hand-writing hundreds of terms.
- Keep diet answers conservative. A wrong "yes" is worse than an "unknown".
- One definition of each filter, shared by search, the recommended order, the left-out counts and the TS mirror.

**Non-Goals:**
- Health scoring of additives (for example "harmful" ratings). Classes are factual; the user decides what to avoid.
- Shelf-specific nutrient thresholds (for example drinks per 100 ml vs solids). Thresholds apply to the product's stated basis.
- The Ask page (`add-ask-page`).

## Decisions

### 1. Additive terms are generated from the OFF taxonomy, then curated
`build-vocabulary.py` reads the snapshot's taxonomy and generates one term for each E-number additive that appears in the India snapshot's `ingredients_tags`, rather than for all 725.
- **Id and name:** the id is `e322`; the display name is "E322 Lecithins" (the E number plus the English name).
- **Synonyms:** `e322`, `ins 322`, the bare number `322`, sub-letter forms (`500ii`, `500 ii`, `500(ii)`), and the taxonomy's English synonyms.
- **OFF id:** `offIds: ["en:e322"]`.
- **Curation file:** a new `src/data/curation/additives.json` holds:
  - corrections to names and diet origin (E441 → animal; E120, E542, E904, E901, E913 and others);
  - class overrides (E500ii → raising agents);
  - membership of the curated classes "artificial colours" and "artificial sweeteners". OFF's classes don't separate synthetic from natural colours, or non-sugar sweeteners from polyols.
- **Class groups:** groups map from OFF `additives_classes` (`en:emulsifier` → emulsifiers; `en:thickener`, `en:stabiliser` and `en:gelling-agent` → thickeners and stabilisers, …), plus a general class term per group ("emulsifier") so that unnumbered class names resolve.
- **Collisions:** a generated synonym that collides with an existing hand-written synonym fails the build (the existing uniqueness check), and the collision is resolved in the curation file.

*Alternative:* hand-write each additive in the existing table. Rejected: about 300 entries would drift from OFF and are mostly mechanical.

### 2. Diet origin: "no" | "maybe" per diet, on the term
Each additive term carries `dietOrigin: {vegetarian, vegan}`, with values `no` or `maybe` (absent means no concern). These values come from the taxonomy's `yes/no/maybe`, with curated overrides winning. Eggetarian follows vegetarian, and Jain follows vegetarian.

`diet.py` evaluates in this order. The rule is mirrored in TS only if the TS engine needs diets (today only the shared vectors check diets).
1. Any "no" ingredient or group, or a non-vegetarian mark → "no".
2. Label not complete → "unknown".
3. Any `maybe` entry for the diet → "unknown", unless one of these applies:
   - the entry's own text or sub-entries name a plant source (`vegetable`, `plant`, `soy`, `sunflower`, `palm`, `rapeseed`, …);
   - the diet is vegetarian or eggetarian and the pack has a vegetarian mark.
4. Otherwise "yes". OFF's analysis-tag cross-check stays, and it can only lower a "yes".

### 3. Pack diet marks: a new extract column and a product column
- `off_export.COLUMNS` gains `labels_tags`.
- The snapshot `2026-12-08` is re-extracted from the same export, so its revision is unchanged. `india.parquet` is replaced and `meta.json` lists the new column. It is still the unmodified extract of that export, now with one more column.
- Mapping keeps only the diet marks:
  - `en:green-dot-india` or `en:vegetarian` → `vegetarian`
  - `en:non-vegetarian` (and `en:brown-dot-india` if present) → `non-vegetarian`
  - `en:vegan` → `vegan`
- These are stored in `catalog.product.diet_marks text[]`.
- The `en:vegan` mark is recorded and shown but does not resolve `maybe` for vegan. This is conservative, and the spec scopes resolution to vegetarian and eggetarian.

### 4. Shelves: curated rules evaluated at load, stored as `text[]`
- `src/data/curation/shelves.json` is an ordered list of `{id, label, offTags[], nameMatch?, excludeNameMatch?}`. `nameMatch` is a case-insensitive whole-word regex on the product name.
- `derive.py` computes `shelves` for each product. They are stored in `catalog.product.shelves text[]` with a GIN index, so `shelf = ANY(shelves)` is an index lookup.
- The sample catalog gets shelves from names only.
- `GET /api/v1/shelves` computes counts with one grouped query over `unnest(shelves)`. It is cached like the vocabulary (public, revalidated per load).

*Alternative:* re-map the single `category` column to finer categories. Rejected: products legitimately sit on several shelves (oats are also breakfast cereals), and `category` drives "better choices", which should stay broad.

### 5. One filter helper with shelf and nutrients
`filter_clause()` becomes `filter_clause(f: Filters)`, where `Filters` holds include, exclude, completeOnly, shelf and nutrient bounds.
- A nutrient bound becomes `col IS NOT NULL AND col >= x` (or `<=`).
- The missing-nutrition left-out count reuses the same helper with the nutrient bounds replaced by `col IS NULL` for any bounded column. That is one extra `count(*)`, run only when bounds are present.
- API parameters: `shelf`, `protein_min`, `fibre_min`, `sugar_max`, `added_sugar_max`, `sodium_max`, `satfat_max` (non-negative floats; FastAPI validation gives the 422 error shape the API already uses). The response gains `ignoredShelf` and `leftOutNutrition`.
- The URL uses the same names as the API (`#/?shelf=muesli-granola&protein_min=10`).
- The Python `passes_filters` and the TS `match.ts` gain the nutrient rule, and `shared/test-vectors/nutrient-filters.json` keeps all three in step with SQL (the existing parity test pattern in `test_api_labels.py`).

### 6. Quick exclusions are data; "Fewer additives" is a named set
- `src/data/curation/quick-exclusions.json` lists `{id, termId, label, reason}` in display order, plus `presets: {"fewer-additives": [four group ids]}`. Both the web app (bundled) and the docs read it, so no API is needed.
- A chip is on when its term is in `ex`.
- The preset is on when all four groups are in `ex`. Switching it off removes all four.

### 7. Frontend structure
- `App.tsx` gets a nav bar: Browse `#/`, Ask `#/ask` (coming soon), and Your preferences.
- The Browse view is laid out as: search and filter bar → quick-exclusion chips → "Nutrition" disclosure (`<details>`) → shelf grid (only when no shelf and no text filters are set) → results.
- `useProducts` passes the new parameters through. The results header shows `leftOutNutrition` next to the existing left-out count.

## Risks / Trade-offs

- **Generated synonyms can mis-resolve.** Bare numbers like `330` could also be a quantity fragment. → Only 3–4 digit numbers with optional sub-letters are generated, and fragments of 1–2 digits are already dropped. The 8.3-style spot-check is repeated on additives specifically.
- **OFF taxonomy errors in diet origin.** → Curated overrides win. Any additive that is `yes` in OFF but animal-derived by common knowledge (gelatin, carmine, shellac, beeswax, lanolin-derived E913, L-cysteine E920) is listed in `additives.json` and covered by diet vectors.
- **Trusting the green dot.** Pack marks are manufacturer declarations under FSSAI rules, and OFF contributors can mis-tag. → The mark resolves only "maybe" additives for vegetarian and eggetarian. It never overrides a definite animal ingredient, and it never completes a partial label. The detail page says "Vegetarian mark on pack", so its source is visible.
- **More complete labels change recommendations.** Products move from partial to complete, so more become eligible. That is intended; the coverage history and per-shelf complete counts make the shift visible.
- **Re-extracting rewrites the committed snapshot file.** → Same export revision and a superset of columns; `meta.json` records the columns and extraction time. A reload from the new snapshot is verified to reproduce the old catalog apart from the new fields.
- **Nutrient thresholds ignore the per-100 g vs per-100 ml basis.** "Sodium ≤ 120 mg" compares drinks per 100 ml with solids per 100 g. → Accepted for now. The chips show the basis-neutral wording "per 100 g/ml".

## Migration Plan

1. Migration `0005`:
   - `shelves text[] not null default '{}'` with a GIN index;
   - `diet_marks text[] not null default '{}'`.
   Downgrade drops both.
2. Re-extract the snapshot (`off_export extract`), rebuild the vocabulary, reload the India catalog, then re-run the coverage, exclusion and diet checks.
3. Regenerate the API types.
4. Rollback: `alembic downgrade 0004`, restore the previous snapshot and vocabulary from git, and reload. Profiles are untouched throughout. A profile that avoids a new additive class keeps its ids; after a rollback those ids are unknown and ignored.

## Open Questions

- Exact shelf rules (which OFF tags and name patterns) are tuned against the data during implementation. Per-shelf counts are recorded in `src/data/README.md`.
