## 1. Project setup

- [x] 1.1 Scaffold a Vite + React + TypeScript app at the repo root (strict TS) and verify `npm run dev` serves the default page and `npm run build` succeeds
- [x] 1.2 Add Vitest, React Testing Library, jsdom, Zod, and tsx; add `test`, `lint`, `typecheck`, and `import:off` npm scripts; verify `npm test` runs a placeholder test green
- [x] 1.3 Create the `src/domain`, `src/sources`, `src/data`, `src/ui` layout from design.md and verify `src/domain` has no React imports (lint rule or a test that greps imports)

## 2. Domain model and validation

- [x] 2.1 Define types in `domain/types.ts` (Product with optional `gtin` and `provenance`, IngredientEntry with nested `contains`, Nutrition with basis, Offer, Vocabulary, IngredientGroup, Term) and verify `npm run typecheck` passes
- [x] 2.2 Implement `normalize()` and verify unit tests cover case, surrounding whitespace, hyphens/punctuation, and diacritics ("  PALM OIL ", "Palm-Oil" → same)
- [x] 2.3 Implement the vocabulary builder (normalized name/synonym → id, shared slug namespace for ingredients and groups) and verify tests for synonym lookup ("Maida" → refined-wheat-flour), ambiguous-synonym error, and duplicate-slug error
- [x] 2.4 Implement the Zod catalog schemas and `validateCatalog()` returning valid products plus errors, and verify tests for: empty ingredients, duplicate product id, unresolved ingredient text, missing required nutrient, optional nutrient left unknown (not 0), product with no offers accepted
- [x] 2.5 Implement composition indexing (flatten `contains` recursively, add group slugs) and verify tests for sub-ingredient containment and group membership (jaggery → added-sugars)
- [x] 2.6 Implement the include/exclude predicate as composable predicates, and verify tests for every ingredient-search › Include and exclude filtering scenario (no filters, include-all, exclude-any, combined, sub-ingredient exclude, synonym exclude, no matches)
- [x] 2.7 Implement filter-list operations (add to include/exclude with move-between-lists, dedupe, remove one, clear all) and verify tests for the ingredient-search › Terms cannot be in both lists and Clear filters scenarios
- [x] 2.8 Implement `suggest()` (prefix-of-any-word over names and synonyms, dedupe to canonical term, ranking per design, limit 8, group flag, current include/exclude state) and verify tests for "maid", "sug", "palm" with palm oil already excluded, and "unobtainium"
- [x] 2.9 Implement `urlState` parse/serialize (`in=`, `ex=` comma-separated slugs, unknown slugs dropped, a slug in both lists resolved to one) and verify round-trip and unknown-term tests

## 3. Sample catalog data

- [x] 3.1 Author `data/vocabulary.json`: canonical ingredients with Indian and English synonyms (maida, atta, palmolein, jaggery, etc.) and groups (Added sugars, Palm oil and derivatives, Milk and dairy, Millets, Refined flours) with rationale notes; verify the vocabulary tests from 2.3 pass on it
- [x] 3.2 Write `scripts/import-off.ts` per design decision 11 (barcode list in, product endpoint only, polite User-Agent, ≤1 request/s, skip-and-log incomplete records, field mapping incl. sodium g → mg, ingredient text split with bracketed `contains`, provenance, merge that keeps curated fields); verify unit tests for the mapping and ingredient splitting using saved OFF JSON fixtures (no network in tests)
- [x] 3.3 Choose ~40–50 candidate Indian barcodes across ≥5 categories (biscuits, breakfast cereals, snacks, spreads, beverages, instant foods), run `npm run import:off`, and keep 25–40 complete products, including at least one per-100 ml beverage and one with unknown fibre; verify the import log and the product count
- [x] 3.4 Curate `data/products.json` (categories, OCR fixes, explicit ids) and extend `vocabulary.json` until `validateCatalog` reports zero errors; write `src/data/README.md` (source, ODbL licence, fetch date, how to re-run)
- [x] 3.5 Add a catalog test that runs `validateCatalog` on the bundled data and asserts zero errors, ≥5 categories, 25–40 products, every product has a `gtin` and OFF provenance, and that excluding palm oil, added sugars, refined wheat flour, and milk each leaves some products in and filters some out (and that including millets matches at least one); verify `npm test` passes
- [x] 3.6 Implement the `ProductSource` interface and `sampleSource`, plus a test that a stub source with different conforming data yields correct filter results; verify the test passes

## 4. UI: app shell, routing, and state

- [x] 4.1 Set up hash routing (`#/` results, `#/p/:id` detail) and a catalog provider that loads the source, validates it, indexes products, and logs dropped records; verify in the browser that both routes render placeholder content
- [x] 4.2 Implement a filter-state hook that reads and writes the hash query string (with `replace` on edits) and verify a component test: changing filters updates the URL, and loading a URL restores filters with unknown terms ignored
- [x] 4.3 Add base CSS (custom properties, mobile-first breakpoints at 768/1200 px, 44 px minimum touch targets, footer with sample-data disclaimer and Open Food Facts/ODbL credit link) and verify at 320 px in browser devtools that there is no horizontal scroll

## 5. UI: filter builder

- [x] 5.1 Build the ingredient combobox (ARIA combobox pattern, arrow keys and Enter, group badge, matched-synonym hint, included/excluded state, "no matching ingredient" message) and verify component tests for keyboard-only selection and the unknown-term message
- [x] 5.2 Add the Include/Exclude segmented control (default Exclude) wired to the filter operations, and verify a test where picking "Palm oil" with Exclude adds an exclude chip and updates the results
- [x] 5.3 Build the chip lists (Include "+" and Exclude "−" glyphs plus color, accessible remove buttons, "Clear all") and verify tests for removing one chip and clearing all; check the chips are still distinguishable in grayscale

## 6. UI: results and product detail

- [x] 6.1 Build the results view: `aria-live` count, product cards (name, brand, net quantity, lowest available price or "Price unavailable", "No <term> listed" badges when the exclude list is not empty), responsive 1/2/3-column grid; verify component tests for the count text and the "No palm oil listed" badge
- [x] 6.2 Build the empty state that names the active filters and has a clear-all action, and verify a test with filters that match nothing
- [x] 6.3 Build the product detail view: header info, offers (or "Price unavailable"), barcode and "View on Open Food Facts" link, ingredient list in label order with nested sub-ingredients, included-term highlighting; links carry the current query string; verify tests for highlighting and for back navigation keeping the filters
- [x] 6.4 Build the nutrition table ("per 100 g"/"per 100 ml" header, units, "—" for unknown) and verify tests for a beverage basis and an unknown-fibre product
- [x] 6.5 Add the "Product not found" view for unknown ids with a link back to search, and verify with a test

## 7. Verification

- [x] 7.1 Run `npm run typecheck`, `npm run lint`, `npm test`, and `npm run build`, and verify all pass
- [x] 7.2 Manual mobile check in browser devtools at 320, 375, and 1280 px: build an include+exclude search with keyboard only, share the URL in a new tab and confirm the same results, open a detail view and go back; record the results in the change notes
- [x] 7.3 Run `openspec validate add-ingredient-based-search --strict` and verify it passes

## Verification notes

Recorded 2026-12-01 against the production build (`npm run build` + `vite preview`), headless Chromium:

| Check | 320 px | 375 px | 1280 px |
|---|---|---|---|
| Horizontal overflow (results, detail) | none | none | none |
| Keyboard only: exclude "palm" → Enter, Tab to Include, "mille" → Enter | 4 products, `#/?in=millets&ex=palm-oil` | same | same |
| Same URL opened in a new tab | 4 products | 4 products | 4 products |
| Open detail, then browser Back | filters and 4 results kept | same | same |
| Controls smaller than 44 × 44 px | none | none | none |
| Console errors | none | none | none |

- `npm run typecheck`, `npm run lint`, `npm test` (107 tests), `npm run build`: all pass.
- `openspec validate add-ingredient-based-search --strict`: valid.
- Sample catalog: 35 Open Food Facts products in 9 categories, 0 validation errors. 11 products needed hand fixes, mostly explicit ids for compound entries such as "Millets [Ragi, Jowar]". The 4 whose OFF text was truncated or OCR-damaged (Lotte Choco Pie, Kurkure Bikaneri Bhujia, Eat Better Co Millet Bhujia, Maaza) explain the fix in `notes`.
