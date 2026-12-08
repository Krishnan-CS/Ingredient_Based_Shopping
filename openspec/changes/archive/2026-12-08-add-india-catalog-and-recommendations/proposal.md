## Why

Thirty-five products show the idea works, but nobody can shop from them. Open Food Facts lists about 26,600 products sold in India. Once `add-backend-platform` provides a database and preference profiles, the app can serve that catalog and use each user's stated preferences to suggest what to buy. This change depends on `add-backend-platform` and must be applied after it.

## What Changes

- Import every Open Food Facts product tagged as sold in India (about 26,600) from OFF's bulk Parquet export into the catalog database. Keep each extract as a dated raw snapshot, and make refreshes repeatable.
- Accept products with incomplete labels instead of rejecting them. Each product gets a label status: **complete** (every ingredient recognised), **partial** (some ingredient text not recognised), or **missing** (no ingredient list). About 7,400 products also have complete nutrition.
- **BREAKING (catalog rules):** a product no longer needs to have every ingredient resolved, every required nutrient, a category or a net quantity to be listed. Unrecognised ingredient text is kept and shown instead of failing validation.
- Resolve ingredients using our vocabulary first and Open Food Facts' own ingredient taxonomy second. Grow the vocabulary from a coverage report that ranks unrecognised ingredients by how many products use them.
- Import allergen and "may contain" (traces) information, the NOVA processing group, Open Food Facts categories (mapped to our categories), and popularity.
- Derive diet compatibility for each product (vegetarian, eggetarian, vegan, Jain) from its ingredients. A diet is "unknown" when the label isn't complete enough to tell.
- Ingredient search on incomplete labels: a product with no ingredient list never passes an include or exclude filter. A partial label passes an exclude filter only with a visible "some ingredients not recognised" warning. A new "Only fully recognised labels" option hides partial labels.
- Results are paged in the UI ("Show more"). The footer and disclaimer change from "sample data" to crowdsourced data.
- Add a preferences screen where users set their diet, ingredients to avoid, limit and prefer, and nutrition goals. It saves to the anonymous profile from `add-backend-platform`.
- Add explicit-preference recommendations:
  - A "Recommended for you" order for search results.
  - "Better choices" alternatives on the product detail page.
  - A plain-language reason shown with every recommendation.
  - Avoided ingredients, allergens and diet are hard rules that are never broken. Preferred ingredients, limited ingredients and nutrition goals adjust the ranking.

## Capabilities

### New Capabilities
- `catalog-ingestion`: building the Indian catalog from the Open Food Facts export, including the India filter, mapping, snapshots, refreshes, curation overrides, the coverage report and attribution.
- `recommendations`: ranking and alternatives from explicit preferences: hard rules, scoring, reasons, determinism, and behaviour when there is no profile.

### Modified Capabilities
- `product-catalog`: product records allow incomplete labels and carry a label status. Ingredient entries may stay unrecognised. Nutrition may be incomplete. Allergens, traces, diet compatibility and processing level are added. An Indian-market catalog requirement is added alongside the sample catalog.
- `ingredient-search`: the include/exclude rules for partial and missing labels, and the "Only fully recognised labels" option.
- `product-browsing`: paged results, label-status and diet badges, recommendation order and reasons, unrecognised ingredients and "may contain" on the detail page, better-choices alternatives, the preferences screen, and updated disclaimer wording.

## Impact

- **New code:** `backend/app/ingest/off_export.py` (DuckDB extraction from Parquet), the OFF mapping in Python (replacing the TypeScript importer for bulk imports), `backend/app/recommend/`, a coverage report command, curation files for OFF-taxonomy→term and OFF-category→category mappings, and UI for preferences, recommendations and paging.
- **Database:** new migration for label status, unrecognised ingredient text, allergens/traces, diet flags, NOVA, popularity and OFF category, plus a `product_features` table with precomputed scoring inputs.
- **Data volume:** a one-off ~7.8 GB download of `food.parquet` into a git-ignored volume. The India extract kept as a snapshot is far smaller. The database grows to roughly 26,600 products.
- **Vocabulary:** substantial growth, curated from the coverage report. New groups for diet rules (meat, fish and seafood, egg, gelatin, honey, root vegetables, and others).
- **Licence:** the catalog becomes a substantial ODbL derived database. Attribution and share-alike terms are documented and linked from the app.
- **Scripts:** `scripts/import-off.ts` stays only for refreshing the 35-product sample.
