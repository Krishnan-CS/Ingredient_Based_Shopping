## Context

This change builds on `add-backend-platform`, which must be applied and archived first. It assumes:
- The conda environment, the compose stack and PostgreSQL 18.
- The `catalog` and `userdata` schemas.
- The transactional loader, the `/api/v1` routes, and anonymous preference profiles with token access.
- The three storage layers: raw snapshots, curation in git, and serving tables.

Facts about the data that shape this design (checked against Open Food Facts on 2026-12-08):
- About 26,600 products carry the `en:india` country tag. About 9,000 have ingredients marked complete, and about 7,400 have both ingredients and nutrition complete.
- OFF publishes a full Parquet export (`food.parquet`, about 7.8 GB) on Hugging Face (`openfoodfacts/product-database`). Its columns include:
  - `countries_tags`, `obsolete`
  - `product_name` and `ingredients_text` (lists of `{lang, text}`)
  - `ingredients`: a JSON string holding a parsed tree with taxonomy ids such as `en:palm-oil`
  - `ingredients_tags`, `allergens_tags`, `traces_tags`, `ingredients_analysis_tags`
  - `nutriments` (a list of `{name, 100g, unit…}`), `nutrition_data_per`
  - `nova_group`, `categories_tags`, `brands`, `quantity`, `product_quantity`, `unique_scans_n`, `last_modified_t`
- OFF also publishes its ingredient taxonomy, which records each ingredient's parent concepts.

Motivation is in proposal.md. Behaviour is in this change's specs.

## Goals / Non-Goals

**Goals:**
- Load every named India-tagged product, without losing any of them to strict validation, while staying honest about what is unknown.
- Make the cleaned catalog rebuildable offline from snapshots and curation files.
- Keep ingredient matching and recommendations explainable and deterministic.
- Keep search and recommendation requests fast at this scale: p95 under 300 ms on a laptop for a filtered page.

**Non-Goals:**
- Product name or brand text search, category filters, and nutrient range filters in the UI. These are natural next changes.
- Learned models, collaborative filtering, embeddings, or any use of behaviour data.
- Retailer prices and offers.
- Automatic scheduled refreshes. A refresh is a documented manual command.
- Product images (OFF images have separate licences).

## Decisions

### 1. Source: the Parquet export, extracted with DuckDB
`python -m app.ingest.off_export download` fetches `food.parquet` into the git-ignored `offdata` volume (resumable, and skipped when the remote ETag hasn't changed). `extract` runs one DuckDB query:
- **Filter:** `list_contains(countries_tags, 'en:india') AND NOT coalesce(obsolete, false)`.
- **Columns:** only the ones listed in the Context.
- **Output:** `data/raw/openfoodfacts/<export-date>/india.parquet` plus `meta.json` with the source URL, the Hugging Face revision, the export's last-modified date, the licence (ODbL) and row counts.

The India extract is the snapshot that's kept (catalog-ingestion › Dated snapshot), and it's tens of MB rather than GB. The OFF ingredient taxonomy (`ingredients.json`) is saved next to it, so parent lookups are reproducible offline.
- *Alternatives:*
  - The per-product API at 1 request/s would take more than 7 hours, and OFF asks bulk users to use the exports.
  - The JSONL dump is larger and slower to parse.
  - DuckDB reading the remote Parquet directly over HTTP avoids the full download, but its speed depends on row-group layout. It's offered as `extract --remote` and isn't the default.

### 2. Pipeline stages
```
extract (DuckDB) → map (pure Python) → resolve → apply overrides → derive → validate → load (one transaction)
```
- **map:** turns one export row into our product record. Name and ingredient text use English first, then the product's main language. Sodium g→mg. Nutrition basis comes from `nutrition_data_per` and the product's category. Net quantity comes from `product_quantity` and its unit, and is left unknown when it can't be parsed. It's tested with fixture rows taken from real records.
- **resolve:** see decision 3.
- **apply overrides:** see decision 5.
- **derive:** label status, nutrition completeness, composition, text hits, allergens and traces, diet flags, and goal states (decisions 4, 6 and 8).
- **validate:** only the structural rules: an id, a name, no duplicate ids, and an unambiguous vocabulary. Failing records are counted in the summary and skipped. A broken vocabulary stops the run.
- **load:** `COPY` into staging tables, then in one transaction upsert into `catalog.product`, delete ids no longer present, refresh `term_count` and `product_features`, and write `catalog_load`. Ingestion never touches `userdata`.
- The Python mapper replaces `scripts/import-off.ts` for bulk work. The TypeScript importer stays only for refreshing the 35-product sample, and both share the mapping test fixtures in `shared/test-vectors/off-map/`.

### 3. Ingredient resolution: our vocabulary first, then the OFF taxonomy
For each entry of OFF's parsed `ingredients` tree, in order:
1. An explicit term id from a curated override.
2. Our synonym lookup on the normalised entry text.
3. The entry's OFF taxonomy id looked up in the vocabulary's `offIds`. Each term may list OFF ids, such as `palm-oil: ["en:palm-oil", "en:palm-olein"]`.
4. Walk the OFF taxonomy parents of the id (nearest first, at most 3 levels) until one is in `offIds`.
   - Broad parents such as `en:vegetable-oil` or `en:flavouring` are on a curated **stop list**, so the walk never generalises "vegetable oil" into a specific oil.
5. Otherwise the entry is unrecognised. Its text is kept, and it's counted in the coverage report.

`offIds` are added to `scripts/build-vocabulary.py`'s tables and validated for uniqueness (product-catalog › Ambiguous taxonomy mapping).
- *Alternative:* use OFF's `ingredients_tags` wholesale as our vocabulary. That was rejected: their granularity and naming aren't ours, groups like "Added sugars" carry our own documented judgement, and the existing UI and URLs use our slugs.

### 4. Search on incomplete labels
Two columns are stored per product: `composition text[]` (recognised ids plus their groups) and `text_hits text[]`.
- `text_hits` holds the term ids (and their groups) whose display name or a synonym appears as a whole-word phrase in the normalised text of the product's **unrecognised** entries. It's computed at load time with one compiled regex per term.
- The filter in SQL (both arrays have GIN indexes):
  ```
  label_status <> 'missing' OR (cardinality(:in) = 0 AND cardinality(:ex) = 0)
  AND composition @> :in
  AND NOT (composition && :ex OR text_hits && :ex)
  AND (:complete_only = false OR label_status = 'complete')
  ```
  Includes deliberately use only `composition`. Text hits are a safety net for excludes, not evidence of an ingredient.
- `GET /products` gains `complete=1`. Each item carries `label_status`, so the UI can show the partial-label notice.
- The TypeScript `filterProducts` and the shared test vectors gain the same rules, so the parity test from `add-backend-platform` keeps passing.

### 5. Curation that survives refreshes
Curation lives in `src/data/curation/` (reviewed in git):
- `vocabulary` tables in `scripts/build-vocabulary.py`: synonyms, `offIds`, stop list, and the new diet groups.
- `off-category-map.json`: OFF category tag → `{category, priority}`. The mapped tag with the highest priority wins (catalog-ingestion › Specific category wins). Unmapped products get "Other".
- `overrides/<gtin>.json`: patches to name, brand, category, quantity, or ingredient entries (text and/or explicit id), applied after mapping. The 35 sample products' curated fields are converted into overrides once, so their corrections also apply in the India catalog.
- The run summary lists orphan overrides (barcode not in the extract) and doesn't apply them.

### 6. Allergens, traces and diets
- **Allergens and traces:** OFF `allergens_tags` and `traces_tags` are mapped to our terms through `offAllergenIds` on vocabulary terms and groups (for example `en:peanuts → peanut`, `en:milk → milk-and-dairy`, `en:gluten → gluten-cereals`). They're stored as `allergens text[]` and `traces text[]`, kept separate from `composition`.
- **Diet groups:** new vocabulary groups, each with a rationale: `meat`, `fish-and-seafood`, `egg`, `gelatin`, `honey`, `root-vegetables`, plus the existing dairy group. Each diet is defined by the groups it rules out (product-catalog › Diet compatibility).
- **Diet flags:** each product gets `diet_vegetarian`, `diet_eggetarian`, `diet_vegan` and `diet_jain` columns with the values `yes`, `no` or `unknown`.
  - The value is "no" if `composition` intersects a ruled-out group.
  - Otherwise it is "yes" if the label is complete.
  - Otherwise it is "unknown".
- **Cross-check with OFF:** if OFF's `ingredients_analysis_tags` says `en:non-vegetarian` or `en:non-vegan` where we'd say "yes", we set "unknown" and list the product in the coverage report. Disagreement makes us more cautious, never less.
- FSSAI's green/brown dot isn't reliably present in OFF data, so it isn't used.

### 7. Database changes (one migration)
- `catalog.product` adds:
  - `label_status` (enum: complete, partial, missing), `nutrition_complete bool`
  - `text_hits text[]`, `allergens text[]`, `traces text[]`
  - the four diet columns, `nova_group smallint NULL`, `popularity int NULL`
  - `off_categories text[]`, `unrecognised jsonb` (the label positions and text of unrecognised entries, for display)
- `brand`, `category` and the net quantity columns become nullable, with defaults applied in the API layer ("Unknown brand", "Other").
- Indexes: GIN on `text_hits`, `allergens` and `traces`; B-tree on `(category)` and `(label_status)`.
- `catalog.product_features(product_id PK, eligible_base bool, goal_low_sugar smallint, goal_low_sodium smallint, goal_low_sat_fat smallint, goal_high_protein smallint, goal_high_fibre smallint)`. Each goal value is +1 for good, −1 for poor, 0 for neither, and NULL for unknown. They're precomputed at load because they depend only on the product.

### 8. Recommendation engine: a transparent additive score in SQL
- **Eligibility** (recommendations › Hard rules) as a `WHERE` clause:
  ```
  eligible_base                        -- label_status = 'complete'
  AND diet_<profile diet> = 'yes'      -- when a diet is set
  AND NOT (composition && :avoid OR text_hits && :avoid OR allergens && :avoid OR traces && :avoid)
  ```
- **Score:** an integer, built as a SQL expression from the profile:
  - +3 for each Prefer term in `composition`
  - −3 for each Limit term in `composition`
  - +2 for each goal at +1, and −2 for each goal at −1
  - 0 for unknown values

  Order: `score DESC, nova_group ASC NULLS LAST, popularity DESC NULLS LAST, name, id`, which is deterministic. The weights live in one module (`app/recommend/weights.py`), and tests fix the ranking of a small fixture catalog. Integers keep each reason's contribution easy to state.
- **Goal thresholds** per 100 g (drinks per 100 ml). "Good" follows FSSAI "low/high" claim levels and "poor" follows UK front-of-pack "high" levels. Checked during implementation: the high-fibre claim level is 6 g per 100 g or 3 g per 100 kcal (the earlier "3 g for drinks" was a misreading); the other values stand. The FSSAI low-saturated-fat claim also caps saturated plus trans fat at 10 % of energy; that extra condition isn't applied.

  | Goal | Good (solid / drink) | Poor (solid / drink) |
  |---|---|---|
  | Low sugar (total sugars) | ≤ 5 g / ≤ 2.5 g | > 22.5 g / > 11.25 g |
  | Low sodium | ≤ 120 mg / ≤ 120 mg | > 600 mg / > 300 mg |
  | Low saturated fat | ≤ 1.5 g / ≤ 0.75 g | > 5 g / > 2.5 g |
  | High protein | ≥ 20 % of energy from protein | (none) |
  | High fibre | ≥ 6 g per 100 g (or ml), or ≥ 3 g per 100 kcal | (none) |

- **Search in recommended order:** `GET /products?…&order=recommended` with the profile's bearer token. The query computes `count(*)` over the search matches and `count(*) FILTER (WHERE eligible)` in the same statement, giving `total` and `left_out`. Without a token, or with empty preferences, it returns a 409 problem (`preferences-required`), and the UI then shows the invitation.
- **Reasons** are computed in Python for the returned page only, from the same features: diet fit, preferred/limited terms present, goals met or missed with values, and avoided terms "not listed on the label". Each reason is `{kind, term_id?, goal?, value?, other_value?, text}`, so the UI can format it and tests can assert on its structure.
- **Alternatives:** `GET /products/{id}/alternatives` (token required) runs the same eligibility and score, restricted to the same category and excluding the product itself, with `score > viewed_score` when the viewed product is eligible. It returns at most 5, with comparison reasons from both products' values.
- **Fit on detail:** `GET /products/{id}` with a token adds `fit: {eligible, broken_rules[]}`.
- Responses that depend on a token send `Cache-Control: private, no-store`.
- *Alternatives considered:*
  - Scoring in Python over all candidates: simple, but it moves 7,000+ rows per request, whereas SQL returns only the page.
  - Learned ranking or collaborative filtering: no behaviour data by decision, and it can't be explained.
  - pgvector similarity for alternatives: not needed while "better" means preferences and goals. It could later rank among equal scores.

### 9. Frontend
- **Routes:** `#/preferences`. The results URL gains `complete=1` and `order=rec`.
- **Profile client** (`src/profile/`):
  - Creates the profile on the first save, and stores `{id, token}` in `localStorage` (`ibs.profile`).
  - Sends the bearer token on requests that depend on the profile.
  - On a 401 it clears the stored profile (product-browsing › Lost profile).
- **Preferences screen:** reuses `IngredientCombobox` for Avoid/Limit/Prefer chips. A term moves between lists instead of being duplicated. Diet is a radio group. Goals are checkboxes. It has a delete button with a confirmation and an "anonymous" explanation.
- **Results:** a "Show more" button appends pages (offset paging), keeps the scroll position, and announces the count. Label-status badges appear on cards, plus the partial-label notice. The order switch appears only when preferences exist. In recommended order, cards show up to three reasons, and the list shows the left-out count with a link to preferences.
- **Detail:** shows unrecognised entries in place with a "not recognised" marker, a "May contain" line, diet badges, a fit statement, and a "Better choices" list.

## Risks / Trade-offs

- [Vocabulary coverage starts low, so many products are "partial"] → The coverage report ranks gaps by product count, and the taxonomy walk adds coverage. The task list sets a coverage target (at least 65 % of ingredient entries recognised among products with ingredient lists) before the change is considered done.
  - The target was first 85 %. On the real export (2026-12-08) about 12,000 unrecognised entries are additive codes (e330, INS 471, 500(ii)). The vocabulary deliberately has no individual additives: additive codes stay unrecognised, as resolution's "INS 476" case expects. Without them 85 % would need roughly 800 more distinct ingredient texts curated, so the target was lowered to what curating the most frequent ingredient texts reaches. Adding an additive vocabulary later is the way to raise it.
  - Parser fragments (roman-numeral suffixes, one- and two-letter scraps, section headers) are dropped at mapping. Advisory, nutrition and packaging text ("may contain", "total fat", "MRP") is dropped with everything beneath it, so traces never join the composition.
- [The taxonomy parent walk over-generalises (e.g. a specific oil becomes "vegetable oil")] → The walk is capped at 3 levels, broad parents are on a stop list, and tests cover known traps.
- [Crowdsourced errors, such as a meat ingredient missing from a label] → The UI never claims "free of". Diets are "yes" only for complete labels. Disagreement with OFF's analysis downgrades to "unknown". The disclaimer says to check the pack.
- [Strict profiles see few recommendations, because only complete labels are eligible] → The left-out count is shown with the reason. Coverage work raises the eligible pool over time.
- [The Jain root-vegetable list and similar group definitions are judgement calls] → Each group has a written rationale and the detail view shows its members. The definitions are easy to adjust in one table.
- [The 7.8 GB download] → One-off and resumable, in a volume rather than git. Snapshots are small, and `--remote` is an alternative.
- [The large ODbL derived database] → Licence and attribution travel with every snapshot and in `src/data/README.md`, and the app links to them. If the app is published publicly, the derived database must also be offered under ODbL (noted in the README).
- [Spec dependency on `add-backend-platform`] → The deltas here assume that change's specs are already archived. Apply and archive in order.

## Migration Plan

1. Apply and archive `add-backend-platform`.
2. Apply this change's migration (`alembic upgrade head`).
   - The sample catalog reloads with the new columns.
   - Every sample product must come out "complete", which a test checks.
3. Run `off_export download` and then `extract`, then load with `python -m app.ingest.load --source off-india --snapshot <date>`.
4. Curate in rounds: read the coverage report, add synonyms/offIds/overrides, rebuild the vocabulary, reload from the same snapshot. Stop when the coverage target is met.
5. Rollback: `--source sample` restores the 35-product catalog, and `alembic downgrade` reverts the schema. Profiles are untouched throughout.

## Open Questions

- The final recommendation weights. The ranking tests fix the relative order, and the exact numbers can be tuned later without changing the specs.
- The refresh cadence (monthly is the suggested default) and whether to automate it later.
