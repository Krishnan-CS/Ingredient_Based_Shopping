## 1. Additives in the vocabulary

- [x] 1.1 Add `src/data/curation/additives.json` (name, class and diet-origin overrides; curated "artificial colours" and "artificial sweeteners" membership; known OFF errors such as E441, E120, E904, E901, E913, E920 and E500ii). Verify it parses and every listed code exists in the snapshot's taxonomy
- [x] 1.2 Generate additive terms in `scripts/build-vocabulary.py` from the snapshot taxonomy:
  - only additives used in the India snapshot;
  - synonyms for the E number, INS, bare number and sub-letter forms;
  - `offIds`, class groups and general class terms ("emulsifier");
  - `dietOrigin` with curated overrides.

  Regenerate `src/data/vocabulary.json`. Verify:
  - the build passes its uniqueness checks;
  - shared vocabulary vectors resolve "E322", "INS 322" and "lecithin" to the same term in the emulsifier additives group; "soy lecithin" to soy lecithin, in both the emulsifier and soy groups; and "E500ii", "INS 500(ii)" and "sodium bicarbonate" to one term in the raising agent additives group.
- [x] 1.3 Make sure the TS and Python vocabulary loaders accept the new term fields (`dietOrigin`) and the larger vocabulary. Verify `npx vitest run` and `pytest tests/test_vectors.py` pass

## 2. Pack diet marks and diet rules

- [x] 2.1 Add `labels_tags` to `off_export.COLUMNS`, then re-extract snapshot `2026-12-08` from `data/off-export/food.parquet`. Verify:
  - `meta.json` lists the column and the same export revision;
  - the extract still has 25,841 rows;
  - `test_off_export.py` passes with a fixture containing label tags.
- [x] 2.2 Map the diet marks (green dot / vegetarian, non-vegetarian / brown dot, vegan) in `off_map.py`. Verify an off-map vector where `en:green-dot-india` gives `dietMarks: ["vegetarian"]`
- [x] 2.3 Extend `diet.py` with the evaluation order in design §2:
  - a non-vegetarian mark gives "no";
  - a `maybe` additive gives "unknown", unless the entry names a plant source, or a vegetarian mark applies for vegetarian and eggetarian.

  Add shared diet vectors for these scenarios: carmine, E471 unknown for vegan, stated plant source, green dot resolving E471, brown dot, green dot with gelatin, green dot on a partial label. Verify they pass in pytest (and in vitest, if the TS side reads them)

## 3. Shelves

- [x] 3.1 Add `src/data/curation/shelves.json` with the shelves listed in the shelves spec (ids, labels, OFF tags, name patterns). Verify the file parses and ids are unique
- [x] 3.2 Assign shelves in `derive.py` (tags or name match, minus exclusions). Verify the shared vectors `shared/test-vectors/shelves.json` cover these cases: by tag, by name, several shelves, no shelf

## 4. Database and loading

- [x] 4.1 Add migration `0005`:
  - `catalog.product.shelves text[]` with a GIN index;
  - `diet_marks text[]`;
  - downgrade drops both.

  Update `app/db/tables.py`. Verify `test_schema.py` passes, and that upgrade, then downgrade, then upgrade works on the test database
- [x] 4.2 Load `shelves` and `diet_marks`, and print and record per-shelf product and complete-label counts in the load output and coverage report. Verify `test_load.py`/`test_load_india.py` assert the counts on the fixture

## 5. Filters in the API

- [x] 5.1 Refactor `filter_clause` to take a `Filters` value (include, exclude, completeOnly, shelf, nutrient bounds), used by search, the recommended order, left-out counts and alternatives. Verify the existing API tests still pass unchanged
- [x] 5.2 Add the `shelf`, `protein_min`, `fibre_min`, `sugar_max`, `added_sugar_max`, `sodium_max` and `satfat_max` query parameters. The response gains `ignoredShelf` and `leftOutNutrition`, and negative values get a 422. Verify API tests for:
  - shelf with exclusion;
  - an unknown shelf;
  - a protein minimum;
  - an unknown nutrient that doesn't pass;
  - the missing-nutrition count;
  - an invalid threshold.
- [x] 5.3 Add `GET /api/v1/shelves` (id, name, count, complete count, curated order, cached per load). Verify an API test on the fixture catalog
- [x] 5.4 Add the nutrient rule to `app/domain/match.py` and `src/domain/match.ts`, with `shared/test-vectors/nutrient-filters.json`. Verify the vectors pass in pytest and vitest, and that the SQL parity test (as in `test_api_labels.py`) agrees
- [x] 5.5 Regenerate the API types (`npm run api:types`). Verify the drift tests pass on both sides

## 6. Web app

- [x] 6.1 Add navigation (Browse, Ask "coming soon", Your preferences) to `App.tsx`, with the current page marked. Verify a test that navigates between the three pages
- [x] 6.2 URL state: `shelf` and the nutrient bounds, kept in `urlState.ts`; invalid values are ignored; `clearAll` clears the shelf and bounds but keeps the order. Verify `urlState.test.ts` for a round-trip, an invalid value and clear-all
- [x] 6.3 Shelf grid (shown when no shelf and no filters are active) and a removable shelf chip. Verify a test for choosing a shelf and for removing the chip while keeping an exclusion
- [x] 6.4 Quick-exclusion chips and the "Fewer additives" preset from `quick-exclusions.json`, as toggle buttons with `aria-pressed` that reflect `ex` however a term got there. Verify tests for switching on, reflecting the exclude list, and the preset adding and removing four groups
- [x] 6.5 "Nutrition" disclosure with presets and custom values; active bounds show as chips ("Protein ≥ 10 g"); the results header shows the missing-nutrition left-out count. Verify tests for a preset, a custom value, removing a chip, and the left-out note
- [x] 6.6 The product detail shows "Vegetarian mark on pack" (or the non-vegetarian or vegan mark) when one is recorded. Verify a `Detail.test.tsx` case
- [x] 6.7 Styles for the nav, shelf grid, toggle chips and nutrition section; check the mobile layout at 360 px. Verify `npm run lint`, `npm run typecheck` and `npm run build` pass

## 7. Data, checks and docs

- [x] 7.1 Reload the India catalog. Record coverage round 5 and per-shelf complete counts in `src/data/README.md`. Verify complete labels for muesli, protein bars and cookies rose, and record the before and after numbers
- [x] 7.2 Spot-check additives and diets:
  - no product that passes "Fewer additives" lists a recognised artificial colour, sweetener, preservative or flavour enhancer;
  - no vegetarian "yes" contains an additive whose origin is "no";
  - 20 random newly complete products checked by hand against their labels.

  Record the results in `src/data/README.md`
- [x] 7.3 Measure p95 latency for 200 mixed requests that include shelf and nutrient filters, on the compose stack. Verify it is under 300 ms and record the numbers in the README
- [x] 7.4 Update the README (browsing features, the green-dot rule) and `src/data/README.md` (additives curation, shelves curation). Run the full checks: `npm run check:backend`, `npx vitest run`, lint, typecheck, build
- [x] 7.5 Browser end-to-end check on the full catalog:
  - open "Protein bars";
  - switch on "Fewer additives";
  - set "Protein 10 g or more";
  - check the results and the left-out counts;
  - switch to the recommended order;
  - check that a product page shows its pack mark;
  - clear all.
