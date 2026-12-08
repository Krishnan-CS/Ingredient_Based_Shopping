## Why

The India catalog works, but finding good products in it is hard:

- **Categories are too coarse.** 12,707 of 22,527 products are "Other". There are no shelves people shop by, such as protein bars, muesli or cookies.
- **No shortcuts.** There are no quick picks for common exclusions, and no nutrient thresholds while browsing. Nutrition only counts through preference goals.
- **Few labels are complete where it matters.** Complete labels are scarce in the shelves people care about most: protein bars 6 of 99, muesli 9 of 151, cookies 8 of 375. The main cause is additive codes (E500ii, E322, E471…), which we left unrecognised during `add-india-catalog-and-recommendations`. Additives are also what most people mean by "clean ingredients".

This change makes browsing the main way to find products. It is also the base for the AI "Ask" page (`add-ask-page`), which will produce these same filters from a free-text prompt.

## What Changes

- **Additives in the vocabulary.**
  - Recognise additive codes and names (E322, INS 322, lecithin; E500ii, sodium bicarbonate…).
  - Group them into classes (emulsifiers, raising agents, preservatives, artificial colours, artificial sweeteners, flavour enhancers, and others).
  - Additives whose source may be animal make a diet "unknown" instead of "yes". This reverses the earlier "additives stay unrecognised" decision; the coverage target is re-measured.
- **Shelves.**
  - A curated list of shop-by shelves (breakfast cereals, muesli and granola, oats, protein bars, cookies, namkeen, chips, instant noodles, chocolates, and more), assigned to products from Open Food Facts category tags and product names.
  - A product can be on more than one shelf.
  - The browse page shows the shelves with product counts. Choosing one limits the search to that shelf.
- **Quick exclusions.**
  - A curated set of one-tap exclusions (palm oil, added sugars, refined flour, hydrogenated fats, artificial colours, artificial sweeteners, flavour enhancers, preservatives), each with a one-line reason.
  - A "Fewer additives" preset excludes the additive classes people most often want to avoid. It is never called "clean".
- **Nutrient filters.**
  - Minimum or maximum thresholds per 100 g (or 100 ml) for protein, fibre, total sugars, added sugars, sodium and saturated fat, with presets (for example "Protein 10 g or more", "Sodium 120 mg or less") and custom values.
  - A product whose label doesn't state a filtered nutrient doesn't pass that filter, and the results say how many were left out for that reason.
- **Search, recommendations and the URL.** Shelf, quick exclusions and nutrient filters work in search, in the recommended order and in the API, and are kept in the page URL.
- **Navigation** gains Browse, Ask and Your preferences. Ask is a placeholder until `add-ask-page`.

## Capabilities

### New Capabilities
- `shelves`: the curated shelf list, how products are assigned to shelves, shelf counts, and searching within a shelf.

### Modified Capabilities
- `product-catalog`: additives and additive classes join the vocabulary, and diet compatibility accounts for additives of possibly animal origin.
- `catalog-ingestion`: each load assigns shelves and reports shelf counts and complete-label counts per shelf.
- `ingredient-search`: nutrient filters, quick exclusions and the "Fewer additives" preset. Shelf and nutrient filters are kept in the URL, and clearing filters covers them.
- `catalog-api`: search accepts a shelf and nutrient thresholds, and a shelves endpoint lists shelves with counts.
- `product-browsing`: navigation, the shelf grid, quick-exclusion chips, the nutrition filter controls, and the count of products left out for missing nutrition.

## Impact

- **Vocabulary:**
  - `scripts/build-vocabulary.py` gains additive terms, classes and per-term diet-origin flags taken from the OFF additives taxonomy.
  - `src/data/vocabulary.json` is regenerated.
  - Shared diet test vectors are extended.
- **Curation:** new `src/data/curation/shelves.json` and `src/data/curation/quick-exclusions.json`.
- **Database:** migration `0005` adds `shelves text[]` (GIN index) to `catalog.product`.
- **Backend:**
  - `app/ingest/derive.py` assigns shelves.
  - `app/domain/diet.py` handles uncertain origin.
  - `app/api/catalog.py` gains the shelf and nutrient parameters and a shelves endpoint; a shared SQL helper serves search, recommended order and alternatives.
  - `app/domain/match.py` gains the nutrient rule.
- **Web:**
  - `src/domain/urlState.ts`, `filters.ts` and `match.ts` (the TS mirror of the nutrient rule).
  - `FilterBar.tsx`, `ResultsView.tsx` and `App.tsx` (navigation).
  - A new shelf grid component.
- **Shared test vectors:** nutrient filters, additive diets, shelf assignment.
- **API types:** regenerated (`npm run api:types`).
- **Data:** the India catalog is reloaded. Coverage history gains a round in `src/data/README.md`.
- **No new dependencies.**
