## 0. Prerequisite

- [x] 0.1 Confirm `add-backend-platform` is applied and archived; verify `openspec list` does not show it as active and `openspec/specs/` contains `catalog-api`, `preference-profiles` and `dev-environment`

## 1. Vocabulary and curation files

- [x] 1.1 Extend `scripts/build-vocabulary.py` with `offIds`, `offAllergenIds`, a taxonomy stop list, and uniqueness checks; verify that a test with a duplicated OFF id fails and the rebuilt `vocabulary.json` passes validation
- [x] 1.2 Add the diet groups (meat, fish-and-seafood, egg, gelatin, honey, root-vegetables), each with a rationale, and confirm the dairy group; verify the shared test vectors for diet flags (vegetarian, eggetarian, vegan, Jain, including the onion and milk-solids scenarios) pass in pytest
- [x] 1.3 Add `src/data/curation/off-category-map.json` covering the app's categories with priorities; verify a pytest that picks "biscuits" over "snacks" and gives "Other" for unmapped tags
- [x] 1.4 Convert the 35 sample products' curated fields into `src/data/curation/overrides/<gtin>.json`; verify that applying the overrides to their raw snapshots reproduces the curated ingredient text and categories

## 2. Export extraction

- [x] 2.1 Implement `python -m app.ingest.off_export download` (resumable, skipped when the remote ETag is unchanged, into the `offdata` volume); verify a second run makes no full download
- [x] 2.2 Implement `extract` (DuckDB India + not-obsolete filter, selected columns, `india.parquet` and `meta.json` with source, revision, export date, ODbL, counts) and save the OFF ingredient taxonomy beside it; verify with a pytest on a small fixture Parquet (one India, one France, one obsolete row) and by running it on the real export, checking that the row count is close to the India count noted in design.md
- [x] 2.3 Add `extract --remote`; verify it gives the same row count as the downloaded path on the fixture

## 3. Mapping, resolution and derivation

- [x] 3.1 Implement the Python OFF row mapper (name and text language fallback, nutrients, sodium g→mg, basis, quantity, allergens, traces, NOVA, popularity, categories) with fixtures shared with the TypeScript importer; verify pytest and Vitest both pass `shared/test-vectors/off-map/`
- [x] 3.2 Implement resolution (override id → synonym → offIds → capped parent walk with stop list → unrecognised); verify pytest cases for "Palmolein Oil" → palm-oil, "vegetable oil" not generalised, a Hindi-only entry resolved through its taxonomy id, and "INS 476" kept as unrecognised
- [x] 3.3 Implement derivation of label status, nutrition completeness, composition, text_hits, allergens/traces, diet flags with the OFF cross-check, and goal states; verify pytest covers each label status, the "fractionated palm oil blend" text hit, traces kept out of composition, an OFF disagreement giving "unknown", and every row of the goal threshold table at its boundaries
- [x] 3.4 Implement override application and orphan reporting; verify a pytest where an "lodised salt" correction survives a refresh and an override with an unknown barcode appears in the summary

## 4. Database and loading

- [x] 4.1 Write the migration (new product columns, nullable brand/category/quantity, indexes, `product_features`); verify `alembic upgrade head` and `downgrade -1` both succeed on a database holding the sample
- [x] 4.2 Extend the loader with `--source off-india --snapshot <date>` (COPY to staging, one-transaction swap, deletions, term_count, product_features, catalog_load); verify pytest shows that loading the same fixture snapshot twice gives identical rows, a product absent from a newer snapshot is removed, a failure injected mid-load leaves the old catalog served, and profiles are unchanged
- [x] 4.3 Implement the run summary and the coverage report (unrecognised text and unmapped OFF ids by product count, recognised-entry share, label status counts, OFF diet disagreements, orphan overrides); verify on the fixture that "INS 471" with more products ranks above "kokum"
- [x] 4.4 Reload the sample through the new pipeline; verify a test asserts that all 35 sample products are "complete" and that the existing parity test still passes

## 5. Search API and engine updates

- [x] 5.1 Update the SQL filter for missing/partial labels, text_hits and `complete=1`, and return `label_status` on items; verify pytest covers the missing-label, partial-label, unrecognised-text and complete-only scenarios
- [x] 5.2 Update the TypeScript `filterProducts`, the URL state (`complete=1`) and the shared filter vectors to the same rules; verify Vitest and the API/browser parity test pass

## 6. Recommendation engine

- [x] 6.1 Implement the eligibility clause and the score expression builder with weights in `app/recommend/weights.py`; verify ranking tests on a fixture catalog for prefer, limit, each goal, unknown-nutrient neutrality, the tie-break order, and identical results on repeat
- [x] 6.2 Implement reasons (diet fit, prefer/limit, goals with values, "not listed on the label" wording for avoided terms); verify pytest asserts reason structures and that no reason text says "free of"
- [x] 6.3 Add `order=recommended` to `GET /products` with `total` and `left_out`, the 409 `preferences-required` problem, and `Cache-Control: private, no-store`; verify pytest covers the hidden-count scenario (40 matches, 15 left out), traces of an avoided allergen, an unknown diet, a partial label, and a request with no profile
- [x] 6.4 Implement `GET /products/{id}/alternatives` and `fit` on product detail; verify pytest covers same-category-only results, strictly higher scores, comparison reasons with both values, the "no alternatives" case, and broken-rule wording
- [x] 6.5 Verify with a pytest that recommendations are identical before and after a series of search and detail requests made with the same token

## 7. Frontend

- [x] 7.1 Regenerate API types; add the profile client (create on first save, localStorage, bearer header, clear on 401); verify Vitest covers first save, reload, and the lost-profile scenario
- [x] 7.2 Build the preferences screen (diet radios, Avoid/Limit/Prefer chips via `IngredientCombobox` with move-not-duplicate, goals, delete with confirmation, anonymity note); verify App tests for the preferences-screen scenarios and keyboard-only operation
- [x] 7.3 Add "Show more" paging, label-status badges, the partial-label notice and the "Only fully recognised labels" toggle to the results; verify App tests for show more (count stays total, scroll kept), the partial notice, and the toggle restored from the URL
- [x] 7.4 Add the "Recommended for you" order with reasons, the left-out count with a preferences link, and the invitation when there are no preferences; verify App tests for both states
- [x] 7.5 Update product detail (unrecognised entries in place, "May contain", diet badges, fit statement, Better choices with links); verify App tests for each product-detail and better-choices scenario
- [x] 7.6 Update the footer to the crowdsourced-data disclaimer with ODbL attribution on every view, including preferences; verify the footer test

## 8. Full catalog, curation and performance

- [x] 8.1 Run download → extract → load on the real export; verify the run summary and that the API's total matches the extracted named-product count
- [x] 8.2 Curate in rounds from the coverage report (synonyms, offIds, stop list, overrides, category map) until at least 65% of ingredient entries in products with ingredient lists are recognised (lowered from 85%: additive codes stay unrecognised, see design.md › Risks); verify by recording each round's coverage figures in `src/data/README.md`
- [x] 8.3 Spot-check 30 random products (10 complete, 10 partial, 10 with diet "yes") against their OFF pages; verify that none is wrongly "yes" for a diet and that excluded palm oil and peanut never appear in recognised ingredients, and record the results
- [x] 8.4 Measure p95 latency for 200 mixed search, recommended-order and alternatives requests on the compose stack; verify it is under 300 ms, or add indexes until it is, and record the numbers
- [x] 8.5 Update `src/data/README.md` (snapshots, licence and share-alike note, refresh and curation commands, coverage history) and the main README; verify by following the refresh steps from a clean volume with an existing snapshot and no network
- [x] 8.6 End-to-end check in the browser on the full catalog: set a vegetarian, peanut-avoiding, low-sugar profile; search excluding palm oil; switch to recommended order; open a product that breaks a rule and follow a better choice; delete the preferences
